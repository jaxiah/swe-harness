"""Structural feedback and readiness tests; no LLM or agent runtime required."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_validate import validate, INTENT, PLAN, EXECUTION, ROOT


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for name, text in [('INTENT.md', INTENT), ('PLAN.md', PLAN), ('EXECUTION.md', EXECUTION)]:
            (self.root / name).write_text(text, encoding='utf-8')

    def append(self, file, text):
        with (self.root / file).open('a', encoding='utf-8') as stream:
            stream.write('\n' + text + '\n')

    def change(self, file, old, new):
        path = self.root / file
        text = path.read_text(encoding='utf-8')
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1), encoding='utf-8')

    def feedback(self, sender='implementor', target='planner', severity='BLOCKING', number='01'):
        id_ = f'FB-{sender}-{number}'
        self.append(validate.ROLE_FILES[sender], f'''## Feedback ({sender.title()})
- {id_} -> {target} [{severity}]: Existing design conflicts with ownership.
  - Affected: AC-01, T-01, plan revision 2
  - Evidence: Test observes a dangling buffer.
  - Recommendation: Use request-owned buffers.
''')
        return id_

    def resolve(self, id_, role):
        self.append(validate.ROLE_FILES[role], f'''## Resolutions ({role.title()})
- {id_}: RESOLVED - Corrected ownership and identified the checks to repeat.
''')

    def cli(self, *args):
        return subprocess.run([sys.executable, str(ROOT / 'scripts/validate.py'), str(self.root), *args],
                              capture_output=True, text=True, check=False)

    def check(self, stage):
        return validate.Check(self.root).run(stage)

    def test_discovery_is_read_only_and_open_is_not_an_error(self):
        id_ = self.feedback()
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        result = self.cli('--entry', 'planner')
        self.assertEqual(result.returncode, 0, result.stdout)
        for item in (id_, 'EXECUTION.md', 'Affected:', 'Evidence:', 'Recommendation:'):
            self.assertIn(item, result.stdout)
        self.assertNotIn(id_, self.cli('--entry', 'reviewer').stdout)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})

    def test_blocking_feedback_reopens_recipient_and_downstream(self):
        id_ = self.feedback()
        self.assertEqual(self.check('intent'), [])
        for stage in ('plan', 'implementation', 'complete'):
            self.assertTrue(any(id_ in e and 'unresolved blocking' in e for e in self.check(stage)))
        result = self.cli('--status')
        self.assertEqual(result.returncode, 0)
        self.assertIn('reviewer: NOT_REQUIRED', result.stdout)
        self.assertIn('planner: NEEDS_WORK', result.stdout)
        self.assertIn('Next role: planner', result.stdout)

    def test_replan_resolution_and_reverify(self):
        id_ = self.feedback()
        self.change('EXECUTION.md', 'Status: READY_FOR_VERIFICATION', 'Status: NEEDS_REPLAN')
        self.resolve(id_, 'planner')
        self.change('PLAN.md', 'Revision: 2', 'Revision: 3')
        self.assertIn('Next role: human', self.cli('--status').stdout)
        self.change('PLAN.md', 'Human approved revision: 2', 'Human approved revision: 3')
        self.assertEqual(self.check('plan'), [])
        self.assertIn('No unresolved feedback', self.cli('--entry', 'planner').stdout)
        self.assertIn('Next role: implementor', self.cli('--status').stdout)
        self.assertTrue(any('stale Plan revision' in e for e in self.check('implementation')))
        self.change('EXECUTION.md', 'Plan revision: 2', 'Plan revision: 3')
        self.change('EXECUTION.md', 'Status: NEEDS_REPLAN', 'Status: READY_FOR_VERIFICATION')
        self.assertEqual(self.check('implementation'), [])
        self.assertIn('Next role: verifier', self.cli('--status').stdout)
        self.change('EXECUTION.md', 'Plan revision: 2', 'Plan revision: 3')
        self.assertEqual(self.check('complete'), [])
        self.assertIn('Next role: none', self.cli('--status').stdout)

    def test_rejected_blocker_still_requires_sender_to_resume(self):
        id_ = self.feedback()
        self.change('EXECUTION.md', 'Status: READY_FOR_VERIFICATION', 'Status: NEEDS_REPLAN')
        self.resolve(id_, 'planner')
        self.assertEqual(self.check('plan'), [])
        self.assertIn('Next role: implementor', self.cli('--status').stdout)

    def test_intent_conflict_returns_to_planner(self):
        id_ = self.feedback('implementor', 'planner')
        self.change('INTENT.md', 'Status: READY', 'Status: DRAFT')
        self.assertIn('Next role: planner', self.cli('--status').stdout)
        self.assertIn(id_, self.cli('--entry', 'planner').stdout)
        self.change('INTENT.md', 'Status: DRAFT', 'Status: READY')
        self.resolve(id_, 'planner')
        self.assertEqual(self.check('plan'), [])

    def test_verifier_feedback_reopens_implementation_only(self):
        id_ = self.feedback('verifier', 'implementor')
        self.change('EXECUTION.md', 'Verdict: VERIFIED', 'Verdict: NEEDS_IMPLEMENTATION')
        self.assertEqual(self.check('plan'), [])
        self.assertIn(id_, self.cli('--entry', 'implementor').stdout)
        self.assertIn('Next role: implementor', self.cli('--status').stdout)
        self.resolve(id_, 'implementor')
        self.assertEqual(self.check('implementation'), [])
        self.assertIn('Next role: verifier', self.cli('--status').stdout)

    def test_advisory_feedback_does_not_block(self):
        id_ = self.feedback(severity='ADVISORY')
        self.assertEqual(self.check('complete'), [])
        self.assertIn(id_, self.cli('--entry', 'planner').stdout)

    def test_wrong_owner_resolution_fails(self):
        id_ = self.feedback()
        self.resolve(id_, 'implementor')
        self.assertTrue(any('resolution must be owned by recipient' in e for e in self.check('intent')))
        self.assertEqual(self.cli('--entry', 'planner').returncode, 1)

    def test_unknown_resolution_fails(self):
        self.resolve('FB-implementor-99', 'planner')
        self.assertTrue(any('Unknown feedback resolution' in e for e in self.check('plan')))

    def test_duplicate_feedback_section_fails(self):
        self.feedback()
        self.feedback(number='02')
        self.assertTrue(any('misplaced or duplicate' in e for e in self.check('plan')))

    def test_duplicate_feedback_id_fails(self):
        self.feedback()
        self.append('EXECUTION.md', '''- FB-implementor-01 -> planner [BLOCKING]: Another issue.
  - Affected: AC-02
  - Evidence: Specific failure.
  - Recommendation: Investigate.
''')
        self.assertTrue(any('duplicate feedback ID' in e for e in self.check('plan')))

    def test_missing_evidence_fails_discovery(self):
        self.feedback()
        self.change('EXECUTION.md', 'Evidence: Test observes a dangling buffer.', 'Evidence: <evidence>')
        result = self.cli('--entry', 'planner')
        self.assertEqual(result.returncode, 1)
        self.assertIn('missing issue or feedback details', result.stdout)
        self.assertEqual(self.cli('--status').returncode, 1)

    def test_downstream_target_fails(self):
        self.feedback('reviewer', 'implementor')
        self.assertTrue(any('must target an authorized upstream role' in e for e in self.check('plan')))

    def test_sender_id_mismatch_fails(self):
        self.feedback()
        self.change('EXECUTION.md', 'FB-implementor-01', 'FB-verifier-01')
        self.assertTrue(any('sender ID must match owner' in e for e in self.check('plan')))

    def test_history_and_examples_are_ignored(self):
        self.append('EXECUTION.md', '''## Verification history
```markdown
## Feedback (Verifier)
- FB-verifier-01 -> planner [BLOCKING]: Historical example
```
<!--
## Feedback (Verifier)
- FB-verifier-99 -> planner [BLOCKING]: Commented example
-->
''')
        self.assertEqual(self.check('complete'), [])
        self.assertIn('No unresolved feedback', self.cli('--entry', 'planner').stdout)

    def test_new_task_directory_needs_alignment(self):
        for path in self.root.iterdir():
            path.unlink()
        self.assertEqual(self.cli('--entry', 'reviewer').returncode, 0)
        self.assertIn('Next role: planner', self.cli('--status').stdout)

    def test_missing_task_directory_is_error(self):
        self.root = self.root / 'typo'
        self.assertEqual(self.cli('--entry', 'reviewer').returncode, 1)
        self.assertEqual(self.cli('--status').returncode, 1)

    def test_empty_optional_sections_remain_compatible(self):
        self.append('PLAN.md', '## Feedback (Planner)\nNone\n\n## Resolutions (Planner)\n')
        self.assertEqual(self.check('complete'), [])


if __name__ == '__main__':
    unittest.main()
