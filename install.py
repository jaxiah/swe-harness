#!/usr/bin/env python3
"""Install user-level SWE Harness links, or initialize local Git task storage."""
import argparse
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
AGENTS = ('codex', 'claude-code', 'copilot')
SKILLS = ('swe-plan', 'swe-review-plan', 'swe-implement', 'swe-verify')
RETIRED_SKILLS = ('swe-align',)
BEGIN = '<!-- SWE-HARNESS:BEGIN -->'
END = '<!-- SWE-HARNESS:END -->'
BLOCK = re.compile(rb'(?m)^' + re.escape(BEGIN.encode()) + rb'\r?\n.*?^' + re.escape(END.encode()) + rb'(?:\r?\n|$)', re.S | re.M)


def locations(agent, home):
    if agent == 'codex':
        config = Path(os.environ.get('CODEX_HOME') or home / '.codex').expanduser()
        override = config / 'AGENTS.override.md'
        instructions = override if override.is_file() and override.read_bytes().strip() else config / 'AGENTS.md'
        return instructions, home / '.agents/skills'
    if agent == 'claude-code':
        config = Path(os.environ.get('CLAUDE_CONFIG_DIR') or home / '.claude').expanduser()
        return config / 'CLAUDE.md', config / 'skills'
    config = Path(os.environ.get('COPILOT_HOME') or home / '.copilot').expanduser()
    return config / 'copilot-instructions.md', config / 'skills'


def link_kind(path):
    if path.is_symlink():
        return 'symlink'
    try:
        if getattr(path.lstat(), 'st_reparse_tag', None) == getattr(stat, 'IO_REPARSE_TAG_MOUNT_POINT', -1):
            return 'junction'
    except FileNotFoundError:
        pass
    return None


def check_link(path, target):
    if os.path.lexists(path):
        if not link_kind(path) or path.resolve() != target.resolve():
            raise ValueError(f'Conflicting skill path (not changed): {path}; move/remove it manually first.')
        return True
    return False


def unlink_managed(path, target):
    if os.path.lexists(path) and link_kind(path) and path.resolve() == target.resolve():
        if link_kind(path) == 'junction':
            os.rmdir(path)
        else:
            path.unlink()
        print(f'Unlinked {path}')
        return True
    return False


def make_link(path, target):
    if check_link(path, target):
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.symlink_to(target, target_is_directory=True)
    except OSError as exc:
        if os.name != 'nt':
            raise
        # Junctions normally require no administrator or Developer Mode on local NTFS.
        try:
            import _winapi
            _winapi.CreateJunction(str(target), str(path))
        except (OSError, AttributeError, ImportError) as second:
            raise OSError(f'Cannot link {path}: {exc}; junction fallback: {second}') from second
    print(f'Linked {path} -> {target}')


def read_instruction(path):
    if path.exists() or os.path.lexists(path):
        if not path.is_file():
            raise ValueError(f'Not a readable instruction file: {path}')
        data = path.read_bytes()
        data.decode('utf-8-sig')  # Fail rather than corrupt a non-UTF-8 file.
    else:
        data = b''
    matches = list(BLOCK.finditer(data))
    if data.count(BEGIN.encode()) != len(matches) or data.count(END.encode()) != len(matches) or len(matches) > 1:
        raise ValueError(f'Malformed SWE Harness markers: {path}; repair manually.')
    return data


def bootstrap(central):
    # Plain explicit read instruction, not an assumed recursive Markdown import.
    path = (central / 'AGENTS.md').as_posix()
    return (f'{BEGIN}\n# SWE Harness\n'
            f'For software engineering tasks, read and follow the shared instructions at `{path}` '
            'before acting. For an explicitly assigned SWE role, also load its skill. '
            'Respect existing project instructions. Do not start a structured workflow unless assigned.\n'
            f'{END}\n').encode('utf-8')


def update_instruction(path, central, remove=False):
    data = read_instruction(path)
    # Preserve existing bytes, including UTF-8 BOM and line endings.
    if remove:
        new = BLOCK.sub(b'', data)
    else:
        block = bootstrap(central)
        if b'\r\n' in data:
            block = block.replace(b'\n', b'\r\n')
        if BLOCK.search(data):
            new = BLOCK.sub(lambda _: block, data)
        else:
            sep = b'' if not data or data.endswith(b'\n') else (b'\r\n' if b'\r\n' in data else b'\n')
            new = data + sep + block
    if new != data:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(new)
        print(f'Updated {path}')


def payload():
    files = [ROOT / n for n in ('AGENTS.md', 'README.md', 'DESIGN.md', 'install.py')]
    for folder in ('skills', 'scripts', 'tests'):
        files += sorted(p for p in (ROOT / folder).rglob('*')
                        if p.is_file() and '__pycache__' not in p.parts and p.suffix in ('.md', '.py'))
    return files


def install(agents, home, update=False):
    central = home / '.swe-harness'
    if link_kind(central):
        raise ValueError(f'Central install directory must not be a link: {central}')
    # Preflight conflicts before editing agent config or central payload.
    configs = [locations(agent, home) for agent in agents]
    for instructions, skills in configs:
        read_instruction(instructions)
        for name in SKILLS:
            check_link(skills / name, central / 'skills' / name)
    files = payload()
    for src in files:
        dst = central / src.relative_to(ROOT)
        if dst.resolve() == src.resolve():
            continue
        if os.path.lexists(dst) and (not dst.is_file() or link_kind(dst)):
            raise ValueError(f'Conflicting package file: {dst}')
        if dst.exists() and dst.read_bytes() != src.read_bytes() and not update:
            raise ValueError(f'Existing package file differs: {dst}; use --update to replace packaged files explicitly.')
    for src in files:
        dst = central / src.relative_to(ROOT)
        if dst.resolve() != src.resolve():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
    # Retire only links that actually point to our old central package. The
    # central payload is shared, so detach old links for all known agents.
    for agent in AGENTS:
        _, skills = locations(agent, home)
        for name in RETIRED_SKILLS:
            path = skills / name
            if os.path.lexists(path) and not unlink_managed(path, central / 'skills' / name):
                print(f'WARNING: unrelated retired-name skill retained: {path}')
    # Preserve the old central files (including local edits) outside skills/.
    for name in RETIRED_SKILLS:
        old = central / 'skills' / name
        if old.is_dir() and not link_kind(old):
            archive = central / 'retired-skills' / name
            archive.parent.mkdir(parents=True, exist_ok=True)
            if archive.exists():
                print(f'WARNING: retired archive already exists; old central directory retained: {old}')
            else:
                old.rename(archive)
    for instructions, skills in configs:
        for name in SKILLS:
            make_link(skills / name, central / 'skills' / name)
        update_instruction(instructions, central)
    print(f'Central package: {central}\nRestart selected agents. No project files were changed.')


def uninstall(agents, home):
    central = home / '.swe-harness'
    for agent in agents:
        instructions, skills = locations(agent, home)
        for name in SKILLS:
            path = skills / name
            if check_link(path, central / 'skills' / name):
                if link_kind(path) == 'junction':
                    os.rmdir(path)
                else:
                    path.unlink()
                print(f'Unlinked {path}')
        for name in RETIRED_SKILLS:
            unlink_managed(skills / name, central / 'skills' / name)
        candidates = [instructions]
        if agent == 'codex':
            candidates = [instructions.parent / 'AGENTS.md', instructions.parent / 'AGENTS.override.md']
        for file in candidates:
            update_instruction(file, central, remove=True)
    print('Agent integration detached; central package and project task data retained.')


def git(repo, *args, allowed=(0,)):
    result = subprocess.run(['git', '-C', str(repo), *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode not in allowed:
        raise ValueError(f'git {" ".join(args)} failed: {os.fsdecode(result.stderr).strip()}')
    return result


def init_project(repo):
    root = Path(os.fsdecode(git(repo, 'rev-parse', '--show-toplevel').stdout).rstrip('\r\n')).resolve()
    local = root / '.swe'
    if link_kind(local) or (local.exists() and not local.is_dir()):
        raise ValueError(f'Conflicting local task directory: {local}')
    if git(root, 'ls-files', '-z', '--', '.swe').stdout:
        raise ValueError('Some .swe paths are tracked. Resolve this manually; no files were untracked.')
    raw = os.fsdecode(git(root, 'rev-parse', '--git-path', 'info/exclude').stdout).rstrip('\r\n')
    exclude = (root / raw).resolve()
    old = exclude.read_bytes() if exclude.exists() else b''
    pattern = b'/.swe/'
    if pattern not in old.splitlines():
        exclude.parent.mkdir(parents=True, exist_ok=True)
        newline = b'\r\n' if b'\r\n' in old else b'\n'
        with exclude.open('ab') as f:
            f.write((newline if old and not old.endswith(b'\n') else b'') + pattern + newline)
    # Check effective precedence (tracked .gitignore may override info/exclude).
    for item in ('.swe/', '.swe/tasks/__swe_probe__/INTENT.md', '.swe/tasks/__swe_probe__/PLAN.md', '.swe/tasks/__swe_probe__/EXECUTION.md'):
        if git(root, 'check-ignore', '-q', '--', item, allowed=(0, 1)).returncode != 0:
            raise ValueError(f'{item} is not effectively ignored; inspect git ignore rules before writing task files. Local exclude entry remains.')
    print(f'Repository: {root}\nLocal ignore: {exclude}\nTask root: {local / "tasks"}')
    return root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    for action in ('install', 'uninstall'):
        p = sub.add_parser(action)
        p.add_argument('--agent', nargs='+', choices=(*AGENTS, 'all'), required=True)
        if action == 'install':
            p.add_argument('--update', action='store_true', help='Replace existing differing packaged files; leave other files alone.')
    p = sub.add_parser('init-project', help='Add /.swe/ to Git local exclude; no tracked changes.')
    p.add_argument('repo', nargs='?', default='.', type=Path)
    args = parser.parse_args()
    try:
        if args.action == 'init-project':
            init_project(args.repo)
        else:
            agents = AGENTS if 'all' in args.agent else tuple(dict.fromkeys(args.agent))
            if args.action == 'install':
                install(agents, Path.home(), args.update)
            else:
                uninstall(agents, Path.home())
        return 0
    except (OSError, ValueError, UnicodeError, RuntimeError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
