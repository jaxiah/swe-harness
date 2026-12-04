"""Task dispatch policy: structural checks, not runtime enforcement."""
import unittest
import test_feedback


class DispatchTests(unittest.TestCase):
    setUp = test_feedback.FeedbackTests.setUp
    change = test_feedback.FeedbackTests.change
    append = test_feedback.FeedbackTests.append
    cli = test_feedback.FeedbackTests.cli
    check = test_feedback.FeedbackTests.check
    feedback = test_feedback.FeedbackTests.feedback

    def mode(self, value):
        self.change('INTENT.md', '- Dispatch mode: INDEPENDENT_SESSIONS', '- Dispatch mode: ' + value)

    def test_manual_all_gates_and_human_scheduling(self):
        for stage in ('intent', 'plan', 'implementation', 'complete'):
            self.assertEqual(self.check(stage), [])
        self.feedback()
        result = self.cli('--status')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('Scheduling owner: Human', result.stdout)
        self.assertIn('Next role: planner', result.stdout)
        self.assertIn('Planner does not schedule', result.stdout)

    def test_native_all_gates_and_planner_scheduling(self):
        self.mode('NATIVE_SUBAGENTS')
        for stage in ('intent', 'plan', 'implementation', 'complete'):
            self.assertEqual(self.check(stage), [])
        self.feedback()
        result = self.cli('--status')
        self.assertIn('Scheduling owner: Planner', result.stdout)
        self.assertIn('Next role: planner', result.stdout)
        self.assertIn('no manual downstream dispatch', result.stdout)
        self.assertIn('Dispatch mode: NATIVE_SUBAGENTS', self.cli('--entry', 'planner').stdout)

    def test_legacy_requires_selection_before_success(self):
        self.change('INTENT.md', '- Dispatch mode: INDEPENDENT_SESSIONS\n', '')
        for stage in ('intent', 'plan', 'implementation', 'complete'):
            self.assertTrue(any('Dispatch mode' in e for e in self.check(stage)))
        self.assertIn('UNSELECTED', self.cli('--entry', 'planner').stdout)
        status = self.cli('--status')
        self.assertIn('Next role: planner', status.stdout)
        self.assertIn('blocked until the human selects', status.stdout)

    def test_fresh_task_discovery(self):
        for file in self.root.iterdir():
            file.unlink()
        result = self.cli('--entry', 'planner')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('UNSELECTED', result.stdout)
        self.assertIn('No unresolved feedback', result.stdout)

    def test_mixed_or_invalid_policy_rejected(self):
        self.mode('MIXED')
        self.assertTrue(any('Dispatch mode' in e for e in self.check('intent')))
        for args in (('--entry', 'planner'), ('--status',)):
            self.assertNotEqual(self.cli(*args).returncode, 0)

    def test_duplicate_modes_rejected(self):
        self.mode('INDEPENDENT_SESSIONS\n- Dispatch mode: NATIVE_SUBAGENTS')
        self.assertTrue(any('Dispatch mode' in e for e in self.check('intent')))

    def test_mode_in_body_not_metadata(self):
        self.change('INTENT.md', '- Dispatch mode: INDEPENDENT_SESSIONS\n', '')
        self.append('INTENT.md', '- Dispatch mode: NATIVE_SUBAGENTS')
        self.assertTrue(any('Dispatch mode' in e for e in self.check('intent')))

    def test_both_modes_preserve_feedback_and_are_read_only(self):
        id_ = self.feedback()
        for value in ('INDEPENDENT_SESSIONS', 'NATIVE_SUBAGENTS'):
            if value == 'NATIVE_SUBAGENTS':
                self.mode(value)
            before = {p.name: p.read_bytes() for p in self.root.iterdir()}
            result = self.cli('--entry', 'planner')
            self.assertEqual(result.returncode, 0)
            self.assertIn(id_, result.stdout)
            self.assertTrue(any(id_ in e for e in self.check('plan')))
            self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})
