"""The human is the only approval authority; review is advice."""
import unittest
import test_feedback

REVIEW = '''## Independent plan review (Reviewer)
- Intent revision: 1
- Plan revision: 2
- Verdict: NO_BLOCKING_FINDINGS
- Evidence: Inspected the implementation boundaries and the test strategy.
### Findings
- Blocking issues: None
'''


class HumanApprovalTests(unittest.TestCase):
    setUp = test_feedback.FeedbackTests.setUp
    append = test_feedback.FeedbackTests.append
    change = test_feedback.FeedbackTests.change
    feedback = test_feedback.FeedbackTests.feedback
    resolve = test_feedback.FeedbackTests.resolve
    cli = test_feedback.FeedbackTests.cli
    check = test_feedback.FeedbackTests.check

    def draft(self, name, rev):
        self.change(name, '- Status: READY', '- Status: DRAFT')
        self.change(name, f'- Human approved revision: {rev}', '- Human approved revision: None')

    def approve(self, name, rev):
        self.change(name, '- Status: DRAFT', '- Status: READY')
        self.change(name, '- Human approved revision: None', f'- Human approved revision: {rev}')

    def request_review(self):
        self.change('PLAN.md', '- Based on intent revision: 1', '- Based on intent revision: 1\n- Plan review: REQUIRED')

    def test_intent_checkpoint_precedes_plan_even_if_plan_exists(self):
        self.draft('INTENT.md', 1)
        self.assertEqual(self.check('intent-draft'), [])
        for stage in ('intent', 'plan-draft', 'review-input', 'review', 'plan', 'implementation', 'complete'):
            self.assertTrue(self.check(stage), stage)
        self.assertIn('Next role: human', self.cli('--status').stdout)

    def test_ready_without_approval_is_not_authorized(self):
        self.change('INTENT.md', '- Human approved revision: 1\n', '')
        self.assertTrue(any('human approval' in e for e in self.check('plan')))
        self.assertIn('Next role: human', self.cli('--status').stdout)

    def test_unapproved_plan_blocks_both_modes(self):
        self.draft('PLAN.md', 2)
        self.assertEqual(self.check('plan-draft'), [])
        for mode in ('INDEPENDENT_SESSIONS', 'NATIVE_SUBAGENTS'):
            if mode == 'NATIVE_SUBAGENTS':
                self.change('INTENT.md', 'INDEPENDENT_SESSIONS', mode)
            for stage in ('plan', 'implementation', 'complete'):
                self.assertTrue(self.check(stage), stage)
            result = self.cli('--status')
            self.assertEqual(result.returncode, 0)
            self.assertIn('Next role: human', result.stdout)
            self.assertIn('PAUSED', result.stdout)

    def test_review_does_not_require_plan_approval_or_replace_it(self):
        self.draft('PLAN.md', 2)
        self.request_review()
        self.assertEqual(self.check('review-input'), [])
        self.assertTrue(self.check('review'))
        self.assertIn('Next role: reviewer', self.cli('--status').stdout)
        self.append('PLAN.md', REVIEW)
        self.assertEqual(self.check('review'), [])
        self.assertIn('Next role: human', self.cli('--status').stdout)
        for stage in ('plan', 'implementation', 'complete'):
            self.assertTrue(self.check(stage), stage)
        self.approve('PLAN.md', 2)
        self.assertEqual(self.check('complete'), [])

    def test_review_must_be_requested(self):
        self.draft('PLAN.md', 2)
        self.append('PLAN.md', REVIEW)
        self.assertTrue(self.check('review-input'))
        self.assertTrue(self.check('review'))
        self.assertIn('Next role: human', self.cli('--status').stdout)

    def test_stale_human_plan_approval_even_without_review(self):
        self.change('PLAN.md', '- Revision: 2', '- Revision: 3')
        self.assertEqual(self.check('plan-draft'), [])
        self.assertTrue(any('human approval' in e for e in self.check('plan')))
        self.assertIn('Next role: human', self.cli('--status').stdout)

    def test_stale_human_intent_approval_blocks_replanning(self):
        self.change('INTENT.md', '- Revision: 1', '- Revision: 2')
        self.assertTrue(self.check('intent'))
        self.assertTrue(self.check('plan-draft'))
        self.assertIn('Next role: human', self.cli('--status').stdout)

    def test_duplicate_approval_is_invalid(self):
        self.change('PLAN.md', '- Human approved revision: 2', '- Human approved revision: 2\n- Human approved revision: 2')
        self.assertTrue(self.check('plan'))

    def test_human_approval_does_not_waive_requested_review(self):
        self.request_review()
        self.assertTrue(self.check('plan'))
        self.assertIn('Next role: reviewer', self.cli('--status').stdout)

    def test_adverse_review_can_only_be_accepted_with_explicit_current_risk_decision(self):
        self.draft('PLAN.md', 2)
        self.request_review()
        self.append('PLAN.md', REVIEW.replace('NO_BLOCKING_FINDINGS', 'NEEDS_REPLAN').replace('Blocking issues: None', 'Blocking issues: Potential memory overhead.'))
        id_ = self.feedback('reviewer', 'planner')
        self.assertIn('Next role: planner', self.cli('--status').stdout)
        self.resolve(id_, 'planner')
        self.assertIn('Next role: human', self.cli('--status').stdout)
        self.approve('PLAN.md', 2)
        self.assertTrue(any('risk acceptance' in e for e in self.check('plan')))
        self.change('PLAN.md', '- Human approved revision: 2', '- Human approved revision: 2\n- Human accepted review risks revision: 2\n- Human accepted review risks: Human accepts FB-reviewer-01 after discussing the measured memory cost.')
        self.assertEqual(self.check('plan'), [])
        self.assertTrue(self.check('review'))  # The adverse verdict is never rewritten as favorable.
        self.change('PLAN.md', '- Human accepted review risks revision: 2', '- Human accepted review risks revision: 1')
        self.assertTrue(self.check('plan'))

    def test_blocked_review_is_not_completed_review(self):
        self.request_review()
        self.append('PLAN.md', REVIEW.replace('NO_BLOCKING_FINDINGS', 'BLOCKED'))
        self.assertTrue(self.check('plan'))
        self.assertIn('Next role: reviewer', self.cli('--status').stdout)

    def test_status_draft_normal_next_file_and_details(self):
        (self.root / 'PLAN.md').unlink()
        result = self.cli('--status')
        self.assertIn('Create PLAN.md from approved intent', result.stdout)
        self.assertNotIn('cannot read', result.stdout)
        self.draft('INTENT.md', 1)
        default = self.cli('--status').stdout
        detailed = self.cli('--status', '--details').stdout
        self.assertIn('Next role: human', default)
        self.assertIn('Next role: human', detailed)
        self.assertIn('more diagnostic(s)', default)
        self.assertIn('current revision requires explicit human approval', detailed)

    def test_review_cannot_authorize_stale_plan_revision(self):
        self.request_review()
        self.append('PLAN.md', REVIEW)
        self.change('PLAN.md', '- Revision: 2', '- Revision: 3')
        self.change('PLAN.md', '- Human approved revision: 2', '- Human approved revision: 3')
        self.assertTrue(any('stale Plan revision' in e for e in self.check('plan')))
        self.assertIn('Next role: reviewer', self.cli('--status').stdout)


if __name__ == '__main__':
    unittest.main()
