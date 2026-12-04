import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('validate', ROOT / 'scripts' / 'validate.py')
validate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validate)

INTENT = '''# Intent: demo
- Revision: 1
- Human approved revision: 1
- Status: READY
- Dispatch mode: INDEPENDENT_SESSIONS
## Goal
Return a sorted list.
## Non-goals
None
## Constraints
Preserve input.
## Acceptance criteria
- AC-01: Sorts ascending.
- AC-02: Input is unchanged.
## Decisions and delegated authority
Use a pure function; implementation delegated.
## Open questions
- Blocking issues: None
## Revision notes
Initial revision.
'''
PLAN = '''# Plan: demo
- Revision: 2
- Human approved revision: 2
- Based on intent revision: 1
- Status: READY
## Technical specification
Return a sorted copy in sort.py; do not mutate callers' lists.
## Implementation plan
### T-01: Sort copy
- Scope / relevant code: sort.py
- Outcome: Return sorted copy
- Dependencies: None
- Covers: AC-01
- Completion check: test_sort passes
### T-02: Preserve input
- Scope / relevant code: tests/test_sort.py
- Outcome: Exercise mutation cases
- Dependencies: T-01
- Covers: AC-02
- Completion check: test_unchanged passes
## Verification plan
| Criterion | Related tasks | Check / procedure | Pass condition |
|---|---|---|---|
| AC-01 | T-01 | test_sort | ascending |
| AC-02 | T-02 | test_unchanged | input equals original |
## Open issues and assumptions
- Blocking issues: None
## Revision notes
Initial plan.
'''
EXECUTION = '''# Execution: demo
## Implementation record (Implementor)
- Intent revision: 1
- Plan revision: 2
- Status: READY_FOR_VERIFICATION
- Code state tested: commit abc123
### Task progress
- [x] T-01 [DONE]: sort.py implemented; test_sort passed.
- [x] T-02 [DONE]: test_unchanged passed.
### Acceptance evidence
- [x] AC-01 [PASS]: test_sort passed.
- [x] AC-02 [PASS]: test_unchanged passed.
### Other required project checks
- Status: PASS
- Evidence: pytest, 2 passed.
### Deviations, blockers and revision history
- Blocking issues: None
## Independent verification (Verifier)
- Intent revision: 1
- Plan revision: 2
- Code state reviewed: commit abc123
- Verdict: VERIFIED
### Acceptance review
- [x] AC-01 [PASS]: independently ran test_sort, passed.
- [x] AC-02 [PASS]: independently ran test_unchanged, passed.
### Required project checks
- Status: PASS
- Evidence: pytest, 2 passed.
### Findings
- Blocking issues: None
'''


class ValidatorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        for name, contents in [('INTENT.md', INTENT), ('PLAN.md', PLAN), ('EXECUTION.md', EXECUTION)]:
            (self.path / name).write_text(contents, encoding='utf-8')

    def errors(self, stage='complete'):
        return validate.Check(self.path).run(stage)

    def change(self, file, old, new, count=1):
        p = self.path / file
        s = p.read_text(encoding='utf-8')
        self.assertIn(old, s)
        p.write_text(s.replace(old, new, count), encoding='utf-8')

    def reject(self, phrase, stage='complete'):
        errors = self.errors(stage)
        self.assertTrue(any(phrase in e for e in errors), errors)

    def test_all_valid_stages(self):
        for stage in ('intent', 'plan', 'implementation', 'complete'):
            with self.subTest(stage=stage):
                self.assertEqual(self.errors(stage), [])

    def test_intent_gate_without_downstream_files(self):
        (self.path / 'PLAN.md').unlink()
        (self.path / 'EXECUTION.md').unlink()
        self.assertEqual(self.errors('intent'), [])
        self.reject('cannot read', 'plan')

    def test_plan_gate_without_execution(self):
        (self.path / 'EXECUTION.md').unlink()
        self.assertEqual(self.errors('plan'), [])

    def test_draft_intent(self):
        self.change('INTENT.md', 'Status: READY', 'Status: DRAFT')
        self.reject('Status must be READY', 'intent')

    def test_duplicate_ac(self):
        self.change('INTENT.md', 'AC-02:', 'AC-01:')
        self.reject('duplicate IDs', 'intent')

    def test_blocker(self):
        self.change('INTENT.md', 'Blocking issues: None', 'Blocking issues: unresolved API decision')
        self.reject('must be explicitly None', 'intent')

    def test_stale_intent(self):
        self.change('INTENT.md', 'Revision: 1', 'Revision: 2')
        self.reject('stale intent revision', 'plan')

    def test_cycle(self):
        self.change('PLAN.md', 'Dependencies: None', 'Dependencies: T-02')
        self.reject('dependency cycle', 'plan')

    def test_unknown_dependency(self):
        self.change('PLAN.md', 'Dependencies: T-01', 'Dependencies: T-99')
        self.reject('unknown or self dependency', 'plan')

    def test_missing_plan_coverage(self):
        self.change('PLAN.md', 'Covers: AC-02', 'Covers: Supporting: mutation coverage')
        self.reject('task coverage: missing AC-02', 'plan')

    def test_missing_verification_row(self):
        self.change('PLAN.md', '| AC-02 | T-02 | test_unchanged | input equals original |', '')
        self.reject('verification coverage: missing AC-02', 'plan')

    def test_missing_pass_condition(self):
        self.change('PLAN.md', '| ascending |', '| <pass condition> |')
        self.reject('missing check or pass condition', 'plan')

    def test_incomplete_task(self):
        self.change('EXECUTION.md', '[x] T-01 [DONE]', '[ ] T-01 [TODO]')
        self.reject('not DONE', 'implementation')

    def test_checkbox_disagrees(self):
        self.change('EXECUTION.md', '[x] AC-01 [PASS]', '[ ] AC-01 [PASS]')
        self.reject('checkbox/status mismatch', 'implementation')

    def test_unverified_ac(self):
        self.change('EXECUTION.md', '[x] AC-01 [PASS]', '[ ] AC-01 [UNVERIFIED]')
        self.reject('not PASS', 'implementation')

    def test_placeholder_evidence(self):
        self.change('EXECUTION.md', 'AC-01 [PASS]: test_sort passed.', 'AC-01 [PASS]: <evidence>')
        self.reject('missing evidence', 'implementation')

    def test_missing_ac(self):
        self.change('EXECUTION.md', '- [x] AC-02 [PASS]: test_unchanged passed.', '')
        self.reject('acceptance evidence: missing AC-02', 'implementation')

    def test_stale_plan(self):
        self.change('PLAN.md', 'Revision: 2', 'Revision: 3')
        self.reject('stale Plan revision', 'implementation')

    def test_missing_review(self):
        self.change('EXECUTION.md', EXECUTION.split('## Independent verification (Verifier)')[1], '')
        self.assertEqual(self.errors('implementation'), [])
        self.reject('review', 'complete')

    def test_failed_review(self):
        self.change('EXECUTION.md', 'Verdict: VERIFIED', 'Verdict: NEEDS_IMPLEMENTATION')
        self.assertEqual(self.errors('implementation'), [])
        self.reject('Verdict must be VERIFIED')

    def test_stale_review_snapshot(self):
        self.change('EXECUTION.md', 'Code state reviewed: commit abc123', 'Code state reviewed: commit old')
        self.reject('review code state does not match')

    def test_failed_project_checks(self):
        self.change('EXECUTION.md', 'Status: PASS', 'Status: FAIL')
        self.reject('project checks must be PASS', 'implementation')

    def test_history_ignored(self):
        p = self.path / 'EXECUTION.md'
        p.write_text(EXECUTION + '\n## Verification history\n```markdown\n' + EXECUTION + '\n```\n', encoding='utf-8')
        self.assertEqual(self.errors(), [])

    def test_comments_cannot_supply_evidence(self):
        self.change('EXECUTION.md', '- [x] AC-01 [PASS]: test_sort passed.', '<!-- - [x] AC-01 [PASS]: test_sort passed. -->')
        self.reject('acceptance evidence: missing AC-01', 'implementation')

    def test_cli_exit_codes(self):
        cmd = [sys.executable, str(ROOT / 'scripts' / 'validate.py'), str(self.path), '--stage', 'complete']
        self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
        self.change('EXECUTION.md', '[x] T-01 [DONE]', '[ ] T-01 [TODO]')
        result = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn('T-01', result.stdout)


class ExplorationTests(unittest.TestCase):
    setUp = ValidatorTests.setUp
    errors = ValidatorTests.errors
    change = ValidatorTests.change
    reject = ValidatorTests.reject

    def set_mode(self, mode='EXPLORATORY', strategy=True, log=True):
        self.change('PLAN.md', '- Status: READY', '- Status: READY\n- Plan mode: ' + mode)
        if strategy:
            fields = {
                'Baseline / observations': 'Measure current sort implementation.',
                'Hypotheses / candidates': 'Compare merge and insertion sort.',
                'Experiment protocol': 'Fixed seeded inputs; compare output and time.',
                'Decision rules': 'Reject incorrect candidates; keep faster correct implementation.',
                'Exploration boundaries and budget': 'Same API; at most five candidate trials.',
                'Exit / escalation conditions': 'Stop on acceptance or exhausted trials; block if unmet.',
            }
            section = '## Exploration strategy\n' + '\n'.join(f'- {k}: {v}' for k, v in fields.items()) + '\n'
            self.change('PLAN.md', '## Implementation plan', section + '## Implementation plan')
        if log:
            self.change('EXECUTION.md', '### Deviations, blockers and revision history',
                        '### Experiment log\nRejected insertion sort on large inputs; retained correct merge sort. T-01 completed.\n### Deviations, blockers and revision history')

    def test_explicit_prescriptive_without_strategy(self):
        self.set_mode('PRESCRIPTIVE', strategy=False, log=False)
        self.assertEqual(self.errors(), [])

    def test_exploratory_all_stages_negative_experiment_allowed(self):
        self.set_mode()
        for stage in ('intent', 'plan', 'implementation', 'complete'):
            with self.subTest(stage=stage):
                self.assertEqual(self.errors(stage), [])

    def test_hybrid_all_stages(self):
        self.set_mode('HYBRID')
        for stage in ('intent', 'plan', 'implementation', 'complete'):
            with self.subTest(stage=stage):
                self.assertEqual(self.errors(stage), [])

    def test_missing_strategy(self):
        self.set_mode(strategy=False)
        self.reject('Exploration strategy', 'plan')

    def test_missing_budget(self):
        self.set_mode()
        self.change('PLAN.md', 'Same API; at most five candidate trials.', '<budget>')
        self.reject('Exploration boundaries and budget', 'plan')

    def test_unknown_mode(self):
        self.set_mode('UNKNOWN', strategy=False)
        self.reject('Plan mode must be', 'plan')

    def test_duplicate_mode(self):
        self.set_mode()
        self.change('PLAN.md', '- Plan mode: EXPLORATORY', '- Plan mode: EXPLORATORY\n- Plan mode: HYBRID')
        self.reject('Plan mode must be', 'plan')

    def test_strategy_without_explicit_mode(self):
        self.set_mode()
        self.change('PLAN.md', '- Plan mode: EXPLORATORY\n', '')
        self.reject('Plan mode must be', 'plan')

    def test_prescriptive_with_strategy_rejected(self):
        self.set_mode('PRESCRIPTIVE')
        self.reject('Exploration strategy requires', 'plan')

    def test_missing_log_only_blocks_execution(self):
        self.set_mode(log=False)
        self.assertEqual(self.errors('plan'), [])
        self.reject('missing experiment log', 'implementation')
        self.reject('missing experiment log', 'complete')

    def test_placeholder_log(self):
        self.set_mode()
        self.change('EXECUTION.md', 'Rejected insertion sort on large inputs; retained correct merge sort. T-01 completed.', '<experiment log>')
        self.reject('missing experiment log', 'implementation')

    def test_budget_exhaustion_not_success(self):
        self.set_mode()
        self.change('EXECUTION.md', '[x] AC-01 [PASS]: test_sort passed.', '[ ] AC-01 [FAIL]: Budget exhausted; target not achieved.')
        self.reject('not PASS', 'implementation')

    def test_incomplete_milestone_not_success(self):
        self.set_mode()
        self.change('EXECUTION.md', '[x] T-01 [DONE]', '[ ] T-01 [BLOCKED]')
        self.reject('not DONE', 'implementation')



if __name__ == '__main__':
    unittest.main()
