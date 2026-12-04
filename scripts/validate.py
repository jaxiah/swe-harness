#!/usr/bin/env python3
"""Check SWE task artifact contracts. No execution, orchestration, or dependencies."""
import argparse
from pathlib import Path
import re
import sys

STAGES = ('intent-draft', 'intent', 'plan-draft', 'review-input', 'review', 'plan', 'implementation', 'complete')
ROLES = ('planner', 'reviewer', 'implementor', 'verifier')
ROLE_FILES = dict(zip(ROLES, ('PLAN.md', 'PLAN.md', 'EXECUTION.md', 'EXECUTION.md')))
ROLE_STAGES = dict(zip(ROLES, ('plan', 'review', 'implementation', 'complete')))
FB = r'FB-(?:planner|reviewer|implementor|verifier)-\d{2,}'
FEEDBACK_TARGETS = {'planner': set(), 'reviewer': {'planner'}, 'implementor': {'planner'}, 'verifier': {'planner', 'implementor'}}
AC = r'AC-\d{2,}'
TASK = r'T-\d{2,}'
PLAN_MODES = {'PRESCRIPTIVE', 'EXPLORATORY', 'HYBRID'}
DISPATCH_MODES = {'INDEPENDENT_SESSIONS', 'NATIVE_SUBAGENTS'}
DISPATCH_OWNERS = {'INDEPENDENT_SESSIONS': 'Human', 'NATIVE_SUBAGENTS': 'Planner'}
EXPLORATION_FIELDS = (
    'Baseline / observations', 'Hypotheses / candidates', 'Experiment protocol',
    'Decision rules', 'Exploration boundaries and budget', 'Exit / escalation conditions',
)


def clean(text):
    text = re.sub(r'<!--.*?-->', '', text, flags=re.S)
    # Ignore examples inside fenced blocks (including unclosed fences).
    out, fence = [], None
    for line in text.splitlines():
        m = re.match(r'^\s{0,3}(`{3,}|~{3,})(.*)$', line)
        if fence:
            if m and m[1][0] == fence[0] and len(m[1]) >= len(fence) and not m[2].strip():
                fence = None
        elif m:
            fence = m[1]
        else:
            out.append(line)
    return '\n'.join(out)


def meaningful(value):
    s = value.strip().strip('`').strip().rstrip('.').strip()
    return bool(s and not re.fullmatch(r'<[^>]*>|\.{3}|[-–—]+|TBD|TODO|PLACEHOLDER|N/A|None|UNVERIFIED|Not run|Not yet performed', s, re.I))


class Check:
    def __init__(self, root):
        self.root = Path(root)
        self.errors = []

    def need(self, condition, message):
        if not condition:
            self.errors.append(message)
        return bool(condition)

    def read(self, name):
        try:
            return clean((self.root / name).read_text(encoding='utf-8-sig'))
        except (OSError, UnicodeError) as e:
            self.errors.append(f'{name}: cannot read: {e}')
            return ''

    def section(self, text, heading, label):
        pattern = re.compile(r'^(#{1,6})\s+' + re.escape(heading) + r'\s*$', re.M)
        matches = list(pattern.finditer(text))
        if not self.need(len(matches) == 1, f'{label}: expected exactly one heading {heading!r}'):
            return ''
        m = matches[0]
        rest = text[m.end():]
        end = re.search(r'^#{1,' + str(len(m[1])) + r'}\s+', rest, re.M)
        return rest[:end.start() if end else len(rest)].strip()

    def field(self, text, key, label):
        # Only accept canonical top-level metadata, not narrative or nested fields.
        matches = re.findall(r'^- ' + re.escape(key) + r':[ \t]*([^\n]*)$', text, re.M)
        if not self.need(len(matches) == 1 and meaningful(matches[0]), f'{label}: missing, duplicate or empty {key}'):
            return ''
        return matches[0].strip()

    def revision(self, text, key, label):
        value = self.field(text, key, label)
        if not self.need(bool(re.fullmatch(r'[1-9]\d*', value)), f'{label}: {key} must be a positive integer'):
            return ''
        return value

    def exact(self, text, key, expected, label):
        value = self.field(text, key, label)
        self.need(value == expected, f'{label}: {key} must be {expected}, got {value or "missing"}')

    def none(self, text, key, label):
        # None is deliberately a meaningful sentinel only for these fields.
        values = re.findall(r'^- ' + re.escape(key) + r':[ \t]*([^\n]*)$', text, re.M)
        self.need(values == ['None'], f'{label}: {key} must be explicitly None for handoff')

    def unique(self, ids, label):
        self.need(bool(ids), f'{label}: no IDs found')
        self.need(len(ids) == len(set(ids)), f'{label}: duplicate IDs')
        return set(ids)

    def coverage(self, actual, expected, label):
        for id_ in sorted(expected - actual):
            self.errors.append(f'{label}: missing {id_}')
        for id_ in sorted(actual - expected):
            self.errors.append(f'{label}: unknown {id_}')

    def dispatch_mode(self, text, required=True):
        meta = re.split(r'^##\s', text, maxsplit=1, flags=re.M)[0]
        values = re.findall(r'^- Dispatch mode:[ \t]*([^\n]*)$', meta, re.M)
        if not values and not required:
            return None  # Fresh task or legacy task awaiting explicit selection.
        if not self.need(len(values) == 1 and values[0] in DISPATCH_MODES,
                         'INTENT.md: Dispatch mode must be exactly one of INDEPENDENT_SESSIONS or NATIVE_SUBAGENTS'):
            return None
        return values[0]

    def approval(self, meta, rev, label):
        self.exact(meta, 'Status', 'READY', label)
        self.need(self.revision(meta, 'Human approved revision', label) == rev,
                  f'{label}: current revision requires explicit human approval')

    def draft_status(self, meta, label):
        status = self.field(meta, 'Status', label)
        self.need(status in {'DRAFT', 'READY'}, f'{label}: Status must be DRAFT or READY')

    def intent(self, approved=True):
        label = 'INTENT.md'
        text = self.read(label)
        meta = re.split(r'^##\s', text, maxsplit=1, flags=re.M)[0]
        rev = self.revision(meta, 'Revision', label)
        if approved:
            self.approval(meta, rev, label)
        else:
            self.draft_status(meta, label)
        self.dispatch_mode(text)
        for heading in ('Goal', 'Non-goals', 'Constraints', 'Decisions and delegated authority', 'Revision notes'):
            section = self.section(text, heading, label)
            self.need(bool(section.strip()), f'{label}: empty {heading} (use None if not applicable)')
            if heading == 'Goal':
                self.need(meaningful(section), f'{label}: missing goal')
        questions = self.section(text, 'Open questions', label)
        self.none(questions, 'Blocking issues', label)
        criteria = self.section(text, 'Acceptance criteria', label)
        ids = []
        for line in criteria.splitlines():
            if not line.strip():
                continue
            m = re.fullmatch(r'- (' + AC + r'): (.+)', line)
            if m:
                ids.append(m[1]); self.need(meaningful(m[2]), f'{label}: empty criterion {m[1]}')
            else:
                self.need(False, f'{label}: invalid acceptance criterion line: {line.strip()}')
        return rev, self.unique(ids, label + ' acceptance criteria')

    def review_policy(self, text):
        meta = re.split(r'^##\s', text, maxsplit=1, flags=re.M)[0]
        values = re.findall(r'^- Plan review:[ \t]*([^\n]*)$', meta, re.M)
        if not values:
            return 'NOT_REQUIRED'  # Legacy plans.
        if not self.need(len(values) == 1 and values[0] in {'REQUIRED', 'NOT_REQUIRED'},
                         'PLAN.md: Plan review must be REQUIRED or NOT_REQUIRED'):
            return 'REQUIRED'  # Fail closed on malformed policy.
        return values[0]

    def plan_review(self, text, intent_rev, plan_rev, findings_allowed=False, final=False):
        label = 'PLAN.md independent plan review'
        review = self.section(text, 'Independent plan review (Reviewer)', label)
        meta = re.split(r'^###\s', review, maxsplit=1, flags=re.M)[0]
        for key, expected in [('Intent revision', intent_rev), ('Plan revision', plan_rev)]:
            self.need(self.revision(meta, key, label) == expected, f'{label}: stale {key}')
        verdict = self.field(meta, 'Verdict', label)
        self.field(meta, 'Evidence', label)
        findings = self.section(review, 'Findings', label)
        if verdict in {'NO_BLOCKING_FINDINGS', 'APPROVED'}:  # legacy advisory verdict
            self.none(findings, 'Blocking issues', label)
        elif verdict == 'NEEDS_REPLAN' and findings_allowed:
            issue = self.field(findings, 'Blocking issues', label)
            self.need(meaningful(issue), f'{label}: adverse review requires concrete findings')
            if final:
                plan_meta = re.split(r'^##\s', text, maxsplit=1, flags=re.M)[0]
                self.need(self.revision(plan_meta, 'Human accepted review risks revision', 'PLAN.md') == plan_rev,
                          'PLAN.md: adverse review requires explicit human risk acceptance for current revision')
                self.field(plan_meta, 'Human accepted review risks', 'PLAN.md')
        else:
            self.errors.append(f'{label}: missing satisfactory advisory review (verdict {verdict or "missing"})')

    def plan(self, intent_rev, acs, approved=True):
        label = 'PLAN.md'
        text = self.read(label)
        meta = re.split(r'^##\s', text, maxsplit=1, flags=re.M)[0]
        rev = self.revision(meta, 'Revision', label)
        based = self.revision(meta, 'Based on intent revision', label)
        self.need(based == intent_rev, f'{label}: stale intent revision')
        if approved:
            self.approval(meta, rev, label)
        else:
            self.draft_status(meta, label)
        modes = re.findall(r'^- Plan mode:[ \t]*([^\n]*)$', meta, re.M)
        strategy_present = bool(re.search(r'^## Exploration strategy\s*$', text, re.M))
        # Old plans predate this field. Only default to prescriptive when no
        # exploration section is present; do not silently downgrade an exploration.
        mode = modes[0].strip() if len(modes) == 1 else 'PRESCRIPTIVE'
        if modes or strategy_present:
            self.need(len(modes) == 1 and mode in PLAN_MODES,
                      f'{label}: Plan mode must be one of PRESCRIPTIVE, EXPLORATORY, HYBRID')
        if mode in {'EXPLORATORY', 'HYBRID'}:
            strategy = self.section(text, 'Exploration strategy', label)
            for key in EXPLORATION_FIELDS:
                self.field(strategy, key, label + ' exploration strategy')
        elif strategy_present:
            self.need(False, f'{label}: Exploration strategy requires EXPLORATORY or HYBRID Plan mode')
        self.need(meaningful(self.section(text, 'Technical specification', label)), f'{label}: missing technical specification')
        self.need(bool(self.section(text, 'Revision notes', label)), f'{label}: missing revision notes')
        self.none(self.section(text, 'Open issues and assumptions', label), 'Blocking issues', label)
        body = self.section(text, 'Implementation plan', label)
        matches = list(re.finditer(r'^### (' + TASK + r'): (.+)$', body, re.M))
        ids = self.unique([m[1] for m in matches], label + ' tasks')
        deps, covered = {}, {}
        for i, m in enumerate(matches):
            task = m[1]; sub = body[m.end():matches[i+1].start() if i+1 < len(matches) else len(body)]
            # Optional milestone headings do not alter the task contract.
            sub = re.split(r'^###\s', sub, maxsplit=1, flags=re.M)[0]
            tag = f'{label} {task}'
            self.need(meaningful(m[2]), f'{tag}: empty title')
            for key in ('Scope / relevant code', 'Outcome', 'Completion check'):
                self.field(sub, key, tag)
            values = re.findall(r'^- Dependencies: (.+)$', sub, re.M)
            raw = values[0].strip() if len(values) == 1 else ''
            if raw == 'None':
                deps[task] = set()
            else:
                self.need(bool(re.fullmatch(TASK + r'(?:,\s*' + TASK + r')*', raw)), f'{tag}: invalid Dependencies (use None or comma-separated task IDs)')
                deps[task] = set(re.findall(TASK, raw))
            cov = self.field(sub, 'Covers', tag)
            if cov.startswith('Supporting: '):
                self.need(meaningful(cov[len('Supporting: '):]), f'{tag}: missing supporting rationale')
                covered[task] = set()
            else:
                self.need(bool(re.fullmatch(AC + r'(?:,\s*' + AC + r')*', cov)), f'{tag}: invalid Covers')
                covered[task] = set(re.findall(AC, cov))
            self.need(deps[task] <= ids and task not in deps[task], f'{tag}: unknown or self dependency')
            self.need(covered[task] <= acs, f'{tag}: unknown acceptance ID')
        # Kahn-style cycle detection, including long cycles without recursion.
        remaining = set(ids)
        while remaining:
            ready = {t for t in remaining if not (deps.get(t, set()) & remaining)}
            if not ready:
                self.errors.append(f'{label}: dependency cycle involving {", ".join(sorted(remaining))}')
                break
            remaining -= ready
        self.coverage(set().union(*covered.values()), acs, label + ' task coverage')
        body = self.section(text, 'Verification plan', label)
        rows = []
        for line in body.splitlines():
            if not line.strip().startswith('|'):
                continue
            cells = [x.strip().replace(r'\|', '|') for x in re.split(r'(?<!\\)\|', line.strip()[1:-1])]
            if cells[0] == 'Criterion' or re.fullmatch(r'[:\- ]+', cells[0]):
                continue
            if not self.need(len(cells) == 4 and bool(re.fullmatch(AC, cells[0])), f'{label}: malformed verification row {line}'):
                continue
            ac, related, check, condition = cells
            rows.append(ac)
            related_ids = set(re.findall(TASK, related))
            self.need(bool(re.fullmatch(TASK + r'(?:,\s*' + TASK + r')*', related)) and related_ids <= ids, f'{label} {ac}: invalid related tasks')
            self.need(any(ac in covered.get(t, set()) for t in related_ids), f'{label} {ac}: related tasks do not cover criterion')
            self.need(meaningful(check) and meaningful(condition), f'{label} {ac}: missing check or pass condition')
        self.coverage(self.unique(rows, label + ' verification rows'), acs, label + ' verification coverage')
        policy = self.review_policy(text)
        return rev, ids, mode, policy, text

    def checklist(self, text, pattern, allowed, success, expected, label):
        ids = []
        for line in text.splitlines():
            if not line.strip() or line.startswith(('  ', '\t')):
                continue
            m = re.fullmatch(r'- \[([ xX])\] (' + pattern + r') \[([A-Z_]+)\]: (.+)', line)
            if not self.need(bool(m), f'{label}: malformed checklist item {line.strip()}'):
                continue
            tick, id_, status, evidence = m.groups()
            ids.append(id_)
            self.need(status in allowed, f'{label} {id_}: invalid status {status}')
            self.need((tick.lower() == 'x') == (status == success), f'{label} {id_}: checkbox/status mismatch')
            self.need(status == success, f'{label} {id_}: not {success} ({status})')
            self.need(meaningful(evidence), f'{label} {id_}: missing evidence')
        self.coverage(self.unique(ids, label), expected, label)

    def execution(self, intent_rev, plan_rev, tasks, acs, complete, mode):
        label = 'EXECUTION.md'
        text = self.read(label)
        impl = self.section(text, 'Implementation record (Implementor)', label)
        meta = re.split(r'^###\s', impl, maxsplit=1, flags=re.M)[0]
        for key, expected in [('Intent revision', intent_rev), ('Plan revision', plan_rev)]:
            self.need(self.revision(meta, key, label) == expected, f'{label}: stale {key}')
        self.exact(meta, 'Status', 'READY_FOR_VERIFICATION', label)
        snapshot = self.field(meta, 'Code state tested', label)
        self.checklist(self.section(impl, 'Task progress', label), TASK, {'TODO', 'IN_PROGRESS', 'DONE', 'BLOCKED'}, 'DONE', tasks, label + ' task progress')
        self.checklist(self.section(impl, 'Acceptance evidence', label), AC, {'PASS', 'FAIL', 'UNVERIFIED'}, 'PASS', acs, label + ' acceptance evidence')
        project = self.section(impl, 'Other required project checks', label)
        self.project_checks(project, label + ' implementation')
        self.none(self.section(impl, 'Deviations, blockers and revision history', label), 'Blocking issues', label)
        if mode in {'EXPLORATORY', 'HYBRID'}:
            self.need(meaningful(self.section(impl, 'Experiment log', label)),
                      f'{label}: missing experiment log or investigation evidence')
        if complete:
            review = self.section(text, 'Independent verification (Verifier)', label)
            meta = re.split(r'^###\s', review, maxsplit=1, flags=re.M)[0]
            for key, expected in [('Intent revision', intent_rev), ('Plan revision', plan_rev)]:
                self.need(self.revision(meta, key, label + ' review') == expected, f'{label}: stale review {key}')
            self.need(self.field(meta, 'Code state reviewed', label + ' review') == snapshot, f'{label}: review code state does not match tested state')
            self.exact(meta, 'Verdict', 'VERIFIED', label + ' review')
            self.checklist(self.section(review, 'Acceptance review', label), AC, {'PASS', 'FAIL', 'UNVERIFIED'}, 'PASS', acs, label + ' independent review')
            self.project_checks(self.section(review, 'Required project checks', label), label + ' review')
            self.none(self.section(review, 'Findings', label), 'Blocking issues', label + ' review')

    def project_checks(self, text, label):
        values = re.findall(r'^- Status: ([^\n]*)$', text, re.M)
        self.need(len(values) == 1 and values[0] in {'PASS', 'NOT_APPLICABLE'}, f'{label}: project checks must be PASS or NOT_APPLICABLE')
        self.field(text, 'Evidence', label + ' project checks')

    def feedback(self):
        """Read optional role-owned sections across all artifacts, including drafts."""
        records, resolutions = {}, {}
        for name in ('INTENT.md', 'PLAN.md', 'EXECUTION.md'):
            path = self.root / name
            if not path.exists() and not path.is_symlink():
                continue
            text = self.read(name)
            # Canonical sections are top-level H2 sections, outside review history.
            headings = list(re.finditer(r'^##[ \t]+([^\n]+)$', text, re.M))
            seen = set()
            for i, heading in enumerate(headings):
                title = heading[1].strip()
                if not title.startswith(('Feedback (', 'Resolutions (')):
                    continue
                # Empty retired Aligner sections are harmless; active legacy records
                # require explicit migration rather than silently discarding them.
                body = text[heading.end():headings[i+1].start() if i+1 < len(headings) else len(text)]
                if title == 'Resolutions (Aligner)' and name == 'INTENT.md':
                    if body.strip() not in ('', 'None'):
                        self.errors.append('INTENT.md: active retired Aligner feedback history; migrate explicitly')
                    continue
                match = re.fullmatch(r'(Feedback|Resolutions) \((' + '|'.join(r.title() for r in ROLES) + r')\)', title)
                if not self.need(match is not None, f'{name}: invalid feedback heading {title}'):
                    continue
                kind, owner = match[1], match[2].lower()
                if not self.need(ROLE_FILES[owner] == name and title not in seen,
                                 f'{name}: misplaced or duplicate {title}'):
                    continue
                seen.add(title)
                body = text[heading.end():headings[i+1].start() if i+1 < len(headings) else len(text)]
                lines = [line for line in body.splitlines() if line.strip()]
                if lines == ['None'] or not lines:
                    continue
                if kind == 'Feedback':
                    j = 0
                    while j < len(lines):
                        line = lines[j]; j += 1
                        m = re.fullmatch(r'- (' + FB + r') -> (' + '|'.join(ROLES) + r') \[(BLOCKING|ADVISORY)\]: (.+)', line)
                        if not self.need(m is not None, f'{name}: invalid feedback record: {line}'):
                            continue
                        id_, target, severity, issue = m.groups()
                        fields = {}
                        while j < len(lines) and lines[j].startswith('  '):
                            sub = re.fullmatch(r'  - (Affected|Evidence|Recommendation): (.+)', lines[j]); j += 1
                            if self.need(sub is not None, f'{name} {id_}: invalid detail'):
                                self.need(sub[1] not in fields, f'{name} {id_}: duplicate {sub[1]}')
                                fields[sub[1]] = sub[2]
                        valid = self.need(id_.startswith(f'FB-{owner}-'), f'{name} {id_}: sender ID must match owner')
                        valid &= self.need(target in FEEDBACK_TARGETS[owner], f'{name} {id_}: feedback must target an authorized upstream role')
                        valid &= self.need(id_ not in records, f'{name}: duplicate feedback ID {id_}')
                        valid &= self.need(meaningful(issue) and all(meaningful(fields.get(k, '')) for k in ('Affected', 'Evidence', 'Recommendation')), f'{name} {id_}: missing issue or feedback details')
                        if valid:
                            records[id_] = dict(id=id_, sender=owner, target=target, severity=severity, issue=issue, source=name, **fields)
                else:
                    for line in lines:
                        m = re.fullmatch(r'- (' + FB + r'): RESOLVED - (.+)', line)
                        if not self.need(m is not None, f'{name}: invalid resolution record: {line}'):
                            continue
                        id_, decision = m.groups()
                        if self.need(id_ not in resolutions and meaningful(decision), f'{name} {id_}: duplicate or empty resolution'):
                            resolutions[id_] = (owner, decision)
        closed = set()
        for id_, (owner, _) in resolutions.items():
            if self.need(id_ in records, f'Unknown feedback resolution {id_}'):
                if self.need(records[id_]['target'] == owner, f'{id_}: resolution must be owned by recipient {records[id_]["target"]}'):
                    closed.add(id_)
        return [record for id_, record in records.items() if id_ not in closed]

    def run(self, stage, pending=None):
        if pending is None:
            pending = self.feedback()
        # Design feedback blocks the plan, not confirmation of an unrelated intent.
        if stage not in ('intent-draft', 'intent'):
            for record in pending:
                if record['severity'] == 'BLOCKING' and STAGES.index(ROLE_STAGES[record['target']]) <= STAGES.index('plan' if stage in ('plan-draft', 'review-input', 'review') else stage):
                    self.errors.append(f"{record['id']}: unresolved blocking feedback to {record['target']} ({record['source']})")
        intent_rev, acs = self.intent(approved=stage != 'intent-draft')
        if stage not in ('intent-draft', 'intent'):
            final = stage in ('plan', 'implementation', 'complete')
            plan_rev, tasks, mode, policy, text = self.plan(intent_rev, acs, approved=final)
            if stage in ('review-input', 'review'):
                self.need(policy == 'REQUIRED', 'PLAN.md: independent review must be requested by human (Plan review: REQUIRED)')
            if stage == 'review':
                self.plan_review(text, intent_rev, plan_rev)
            if final and policy == 'REQUIRED':
                self.plan_review(text, intent_rev, plan_rev, findings_allowed=True, final=True)
            if stage in ('implementation', 'complete'):
                self.execution(intent_rev, plan_rev, tasks, acs, stage == 'complete', mode)
        return self.errors

    def next_action(self, pending):
        """Infer the next action from files, never from live sessions."""
        def gate(stage):
            return Check(self.root).run(stage, pending)
        def missing(name):
            return not (self.root / name).is_file()
        if missing('INTENT.md'):
            return 'planner', 'Create INTENT.md draft.', []
        errors = gate('intent-draft')
        if errors:
            return 'planner', 'Resolve intent issues.', errors
        errors = gate('intent')
        if errors and any(r['target'] == 'planner' and r['severity'] == 'BLOCKING' for r in pending):
            return 'planner', 'Resolve incoming feedback and prepare intent for human confirmation.', errors
        if errors:
            return 'human', 'Review the on-disk INTENT.md draft, then explicitly approve the presented revision in a later reply.', errors
        if missing('PLAN.md'):
            return 'planner', 'Create PLAN.md from approved intent.', []
        errors = gate('plan-draft')
        if errors:
            return 'planner', 'Resolve plan issues or blocking feedback.', errors
        review_check = Check(self.root)
        plan_text = review_check.read('PLAN.md')
        policy = review_check.review_policy(plan_text)
        if policy == 'REQUIRED':
            intent_rev, acs = review_check.intent()
            plan_rev, _, _, _, _ = review_check.plan(intent_rev, acs, approved=False)
            review_check.plan_review(plan_text, intent_rev, plan_rev, findings_allowed=True)
            if review_check.errors:
                return 'reviewer', 'Run human-requested independent advisory review.', review_check.errors
        errors = gate('plan')
        if errors:
            return 'human', 'Review current PLAN.md with Planner and explicitly approve it (or request changes/review).', errors
        if missing('EXECUTION.md'):
            return 'implementor', 'Create EXECUTION.md and implement approved design.', []
        errors = gate('implementation')
        if errors:
            return 'implementor', 'Complete implementation and evidence.', errors
        errors = gate('complete')
        if errors:
            return 'verifier', 'Independently verify current implementation.', errors
        return None, 'All structural gates pass; confirm actual independent handoff.', []


def print_feedback(records):
    if not records:
        print('No unresolved feedback.')
    for r in records:
        print(f"{r['id']} [{r['severity']}] {r['sender']} -> {r['target']} ({r['source']})")
        print(f"  Issue: {r['issue']}")
        for k in ('Affected', 'Evidence', 'Recommendation'):
            print(f"  {k}: {r[k]}")


def report_errors(errors):
    for error in errors:
        print('[FAIL]', error)
    print(f'Structural validation failed: {len(errors)} error(s).')
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('task_dir', type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--stage', choices=STAGES)
    group.add_argument('--entry', choices=ROLES, help='Discover incoming unresolved feedback (open feedback is not an error).')
    group.add_argument('--status', action='store_true', help='Summarize declared readiness and suggest the next role; never dispatch.')
    parser.add_argument('--details', action='store_true', help='Show full status diagnostics.')
    args = parser.parse_args(argv)
    check = Check(args.task_dir)
    if not args.task_dir.is_dir():
        return report_errors([f'Task directory does not exist: {args.task_dir}'])
    if args.stage:
        errors = check.run(args.stage)
        if errors:
            return report_errors(errors)
        print(f'[PASS] {args.stage}: structural contract satisfied. Semantic and actual test results are not verified by this script.')
        return 0
    pending = check.feedback()
    if check.errors:
        return report_errors(check.errors)
    # Discovery remains usable before INTENT.md exists. An absent policy
    # is reported explicitly; malformed policy fails the query.
    mode = None
    if (args.task_dir / 'INTENT.md').is_file():
        mode = check.dispatch_mode(check.read('INTENT.md'), required=False)
    if check.errors:
        return report_errors(check.errors)
    print('Dispatch mode: ' + (mode or 'UNSELECTED (human must choose before handoff)'))
    print('Scheduling owner: ' + DISPATCH_OWNERS.get(mode, 'UNSELECTED'))
    if args.entry:
        print(f'Role: {args.entry}')
        print_feedback([r for r in pending if r['target'] == args.entry])
        return 0
    print('Task status (declared artifacts, not live agent state):')
    next_role, action, errors = check.next_action(pending)
    plan_path = args.task_dir / 'PLAN.md'
    if plan_path.is_file():
        policy_check = Check(args.task_dir)
        if policy_check.review_policy(policy_check.read('PLAN.md')) == 'NOT_REQUIRED' and not policy_check.errors:
            print('  reviewer: NOT_REQUIRED')
    if next_role in ROLES:
        print(f'  {next_role}: NEEDS_WORK')
    print('Next role: ' + (next_role or 'none (all structural gates pass)'))
    print('Next action: ' + action)
    if errors:
        for error in (errors if args.details else errors[:1]):
            print('  - ' + error)
        if len(errors) > 1 and not args.details:
            print(f'  ({len(errors)-1} more diagnostic(s); use --status --details)')
    print('Unresolved feedback:')
    print_feedback(pending)
    if next_role == 'human':
        print('Dispatch: PAUSED for explicit human approval; do not dispatch implementation.')
    elif next_role and mode == 'INDEPENDENT_SESSIONS':
        print('Dispatch: human activates the next role in an independent session; Planner does not schedule.')
    elif next_role and mode == 'NATIVE_SUBAGENTS':
        print('Dispatch: Planner coordinates native subagents when authorized; no manual downstream dispatch.')
    elif not mode:
        print('Dispatch: blocked until the human selects a mode and Planner records it.')
    print('Check actual handoff, human blockers, live sessions and dispatch authority before scheduling.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
