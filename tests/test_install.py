import contextlib
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('swe_installer', Path(__file__).resolve().parents[1] / 'install.py')
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name) / 'home with spaces'
        self.home.mkdir()
        self.env = patch.dict(os.environ, {k: '' for k in ('CODEX_HOME', 'CLAUDE_CONFIG_DIR', 'COPILOT_HOME')})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.quiet = contextlib.redirect_stdout(io.StringIO())
        self.quiet.__enter__()
        self.addCleanup(self.quiet.__exit__, None, None, None)

    def test_all_agents_idempotent_and_detach(self):
        original = b'Existing guidance.\r\n'
        for agent in installer.AGENTS:
            file, _ = installer.locations(agent, self.home)
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(original)
        installer.install(installer.AGENTS, self.home)
        installer.install(installer.AGENTS, self.home)
        central = self.home / '.swe-harness'
        self.assertEqual((central / 'DESIGN.md').read_bytes(), (installer.ROOT / 'DESIGN.md').read_bytes())
        for agent in installer.AGENTS:
            file, skills = installer.locations(agent, self.home)
            self.assertTrue(file.read_bytes().startswith(original))
            self.assertEqual(file.read_bytes().count(installer.BEGIN.encode()), 1)
            for name in installer.SKILLS:
                self.assertTrue((skills / name / 'SKILL.md').is_file())
                self.assertEqual((skills / name).resolve(), (central / 'skills' / name).resolve())
        installer.uninstall(('codex',), self.home)
        file, skills = installer.locations('codex', self.home)
        self.assertEqual(file.read_bytes(), original)
        self.assertFalse(os.path.lexists(skills / 'swe-plan'))
        self.assertTrue((central / 'skills/swe-plan/SKILL.md').is_file())
        self.assertTrue((self.home / '.claude/skills/swe-plan/SKILL.md').is_file())

    def test_upgrade_retires_only_managed_aligner_links(self):
        installer.install(installer.AGENTS, self.home)
        central = self.home / '.swe-harness'
        old = central / 'skills/swe-align'
        old.mkdir()
        (old / 'SKILL.md').write_text('old skill with local edits')
        _, codex = installer.locations('codex', self.home)
        _, claude = installer.locations('claude-code', self.home)
        _, copilot = installer.locations('copilot', self.home)
        installer.make_link(codex / 'swe-align', old)
        installer.make_link(claude / 'swe-align', old)
        (copilot / 'swe-align').mkdir()
        (copilot / 'swe-align/SKILL.md').write_text('unrelated skill')
        installer.install(installer.AGENTS, self.home, update=True)
        self.assertFalse(os.path.lexists(codex / 'swe-align'))
        self.assertFalse(os.path.lexists(claude / 'swe-align'))
        self.assertEqual((copilot / 'swe-align/SKILL.md').read_text(), 'unrelated skill')
        self.assertEqual((central / 'retired-skills/swe-align/SKILL.md').read_text(), 'old skill with local edits')
        self.assertTrue((codex / 'swe-review-plan/SKILL.md').is_file())

    def test_conflicting_skill_is_not_overwritten(self):
        file, skills = installer.locations('codex', self.home)
        (skills / 'swe-plan').mkdir(parents=True)
        (skills / 'swe-plan/SKILL.md').write_text('Unrelated')
        with self.assertRaises(ValueError):
            installer.install(('codex',), self.home)
        self.assertEqual((skills / 'swe-plan/SKILL.md').read_text(), 'Unrelated')
        self.assertFalse(file.exists())
        self.assertFalse((self.home / '.swe-harness').exists())

    def test_conflicting_package_requires_update(self):
        installer.install(('codex',), self.home)
        central = self.home / '.swe-harness'
        (central / 'AGENTS.md').write_text('Local edits')
        with self.assertRaises(ValueError):
            installer.install(('codex',), self.home)
        self.assertEqual((central / 'AGENTS.md').read_text(), 'Local edits')
        installer.install(('codex',), self.home, update=True)
        self.assertEqual((central / 'AGENTS.md').read_bytes(), (installer.ROOT / 'AGENTS.md').read_bytes())

    def test_override_and_config_home(self):
        custom = self.home / 'other codex'
        custom.mkdir()
        (custom / 'AGENTS.override.md').write_text('Override\n')
        with patch.dict(os.environ, {'CODEX_HOME': str(custom)}):
            installer.install(('codex',), self.home)
            self.assertIn(installer.BEGIN, (custom / 'AGENTS.override.md').read_text())
            self.assertFalse((custom / 'AGENTS.md').exists())

    def test_malformed_markers_are_rejected(self):
        file, _ = installer.locations('copilot', self.home)
        file.parent.mkdir()
        file.write_text(installer.BEGIN + '\n')
        with self.assertRaises(ValueError):
            installer.install(('copilot',), self.home)
        self.assertEqual(file.read_text(), installer.BEGIN + '\n')

    def repo(self):
        root = Path(self.temp.name) / 'repo with spaces'
        root.mkdir()
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        return root

    def test_git_local_ignore(self):
        root = self.repo()
        sub = root / 'sub'
        sub.mkdir()
        installer.init_project(sub)
        installer.init_project(root)
        self.assertFalse((root / '.gitignore').exists())
        self.assertFalse((root / '.swe').exists())
        self.assertEqual((root / '.git/info/exclude').read_bytes().splitlines().count(b'/.swe/'), 1)
        task = root / '.swe/tasks/sample'
        task.mkdir(parents=True)
        (task / 'INTENT.md').write_text('Intent')
        status = installer.git(root, 'status', '--porcelain').stdout
        self.assertNotIn(b'.swe', status)

    def test_tracked_task_is_rejected(self):
        root = self.repo()
        (root / '.swe').mkdir()
        (root / '.swe/file').write_text('Already tracked')
        installer.git(root, 'add', '.swe/file')
        with self.assertRaises(ValueError):
            installer.init_project(root)
        self.assertIn(b'.swe/file', installer.git(root, 'ls-files').stdout)

    def test_ignore_override_is_reported(self):
        root = self.repo()
        (root / '.gitignore').write_text('!/.swe/\n')
        with self.assertRaises(ValueError):
            installer.init_project(root)
        self.assertEqual((root / '.gitignore').read_text(), '!/.swe/\n')

    def test_git_worktree(self):
        root = self.repo()
        installer.git(root, '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '--allow-empty', '-m', 'initial')
        worktree = Path(self.temp.name) / 'linked worktree'
        installer.git(root, 'worktree', 'add', '-b', 'test-worktree', str(worktree))
        installer.init_project(worktree)
        self.assertIn(b'/.swe/', (root / '.git/info/exclude').read_bytes())
        self.assertEqual(installer.git(worktree, 'check-ignore', '-q', '.swe/tasks/a/INTENT.md').returncode, 0)


if __name__ == '__main__':
    unittest.main()
