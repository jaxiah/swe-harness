"""Independent plan review is opt-in and cannot reuse stale approval."""
import unittest
import test_feedback


APPROVAL = '''## Independent plan review (Reviewer)
- Intent revision: 1
- Plan revision: 2
- Verdict: APPROVED
- Evidence: Inspected sort.py and tests; design preserves input and covers both ACs.
### Findings
- Blocking issues: None
'''

# Reuse fixtures/helpers, not inherited test cases.
class PlanReviewTests(unittest.TestCase):
    setUp = test_feedback.FeedbackTests.setUp
    append = test_feedback.FeedbackTests.append
    change = test_feedback.FeedbackTests.change
    feedback = test_feedback.FeedbackTests.feedback
    resolve = test_feedback.FeedbackTests.resolve
    cli = test_feedback.FeedbackTests.cli
    check = test_feedback.FeedbackTests.check

    def require(self):
        self.change('PLAN.md', '- Status: READY', '- Status: READY\n- Plan review: REQUIRED')

    def approve(self):
        self.append('PLAN.md', APPROVAL)

    def test_optional_review_skipped_by_default(self):
        self.assertEqual(self.check('complete'), [])
        self.assertTrue(self.check('review'))
        self.assertIn('reviewer: NOT_REQUIRED', self.cli('--status').stdout)

    def test_required_missing_review_blocks_downstream_not_planner(self):
        self.require()
        self.assertEqual(self.check('plan-draft'), [])
        self.assertTrue(self.check('plan'))
        for stage in ('review', 'implementation', 'complete'):
            self.assertTrue(self.check(stage), stage)
        self.assertIn('Next role: reviewer', self.cli('--status').stdout)

    def test_approval_allows_downstream(self):
        self.require()
        self.approve()
        for stage in ('review', 'implementation', 'complete'):
            self.assertEqual(self.check(stage), [])
        self.assertIn('Next role: none', self.cli('--status').stdout)

    def test_revision_change_invalidates_approval(self):
        self.require()
        self.approve()
        self.change('PLAN.md', '- Revision: 2', '- Revision: 3')
        self.assertTrue(any('stale Plan revision' in e for e in self.check('review')))
        self.assertIn('Next role: reviewer', self.cli('--status').stdout)
        self.change('PLAN.md', '- Plan revision: 2', '- Plan revision: 3')
        self.assertEqual(self.check('review'), [])
        self.assertIn('Next role: human', self.cli('--status').stdout)
        self.change('PLAN.md', 'Human approved revision: 2', 'Human approved revision: 3')
        self.assertIn('Next role: implementor', self.cli('--status').stdout)

    def test_intent_change_invalidates_review_even_after_plan_updated(self):
        self.require()
        self.approve()
        self.change('INTENT.md', '- Revision: 1', '- Revision: 2')
        self.change('PLAN.md', '- Based on intent revision: 1', '- Based on intent revision: 2')
        self.assertTrue(any('stale Intent revision' in e for e in self.check('review')))

    def test_reviewer_feedback_returns_to_planner_then_reviewer(self):
        self.require()
        self.approve()
        self.change('PLAN.md', 'Verdict: APPROVED', 'Verdict: NEEDS_REPLAN')
        id_ = self.feedback('reviewer', 'planner')
        self.assertIn(id_, self.cli('--entry', 'planner').stdout)
        self.assertIn('Next role: planner', self.cli('--status').stdout)
        self.resolve(id_, 'planner')
        self.change('PLAN.md', '- Revision: 2', '- Revision: 3')
        self.assertIn('Next role: reviewer', self.cli('--status').stdout)
        self.change('PLAN.md', 'Verdict: NEEDS_REPLAN', 'Verdict: APPROVED')
        self.change('PLAN.md', '- Plan revision: 2', '- Plan revision: 3')
        self.assertEqual(self.check('review'), [])
        self.assertIn('Next role: human', self.cli('--status').stdout)
        self.change('PLAN.md', 'Human approved revision: 2', 'Human approved revision: 3')
        self.assertIn('Next role: implementor', self.cli('--status').stdout)

    def test_optional_review_feedback_still_blocks(self):
        self.feedback('reviewer', 'planner')
        self.assertTrue(self.check('plan'))
        self.assertTrue(self.check('implementation'))

    def test_approval_needs_evidence(self):
        self.require()
        self.approve()
        self.change('PLAN.md', 'Evidence: Inspected sort.py and tests; design preserves input and covers both ACs.', 'Evidence: <evidence>')
        self.assertTrue(self.check('review'))

    def test_policy_duplicate_or_invalid_rejected(self):
        self.require()
        self.change('PLAN.md', 'Plan review: REQUIRED', 'Plan review: REQUIRED\n- Plan review: NOT_REQUIRED')
        self.assertTrue(self.check('plan'))
        self.assertTrue(self.check('implementation'))

    def test_old_aligner_history_fails_closed(self):
        self.append('INTENT.md', '## Resolutions (Aligner)\n- FB-planner-01: RESOLVED - Agreed.')
        self.assertTrue(any('retired Aligner' in e for e in self.check('complete')))

    def test_empty_old_aligner_section_allowed(self):
        self.append('INTENT.md', '## Resolutions (Aligner)\n')
        self.assertEqual(self.check('complete'), [])
