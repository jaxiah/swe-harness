# Plan: <task>

- Revision: 1
- Based on intent revision: <n>
- Status: DRAFT
- Human approved revision: None
<!-- Keep None when presenting this draft. Set READY and record the current revision only after a later human message approves the presented plan, after any requested review. -->
<!-- Only if human explicitly accepts an adverse review: add the metadata list fields `- Human accepted review risks revision: <n>` and `- Human accepted review risks: <specific findings and rationale>`. -->
- Plan review: NOT_REQUIRED
<!-- Set REQUIRED only on human request; do not downgrade without human authorization. The reviewer advises; only human approves. -->
- Plan mode: <PRESCRIPTIVE or EXPLORATORY or HYBRID>

## Technical specification
<!-- Ground the design in the actual repository. Cover relevant behavior, interfaces, components, data/control flow, ownership, errors, edge cases, invariants and decisions. For exploratory work, state the known system and unknowns, not an invented final design. -->

## Exploration strategy
<!-- Required for EXPLORATORY or HYBRID; remove this entire section for PRESCRIPTIVE. Each field must have a concrete value on its own line; optional indented details can follow. -->
- Baseline / observations: <existing evidence, reproduction or baseline procedure>
- Hypotheses / candidates: <initial plausible directions and unknowns>
- Experiment protocol: <methods, controlled variables, measurements or diagnostic checks>
- Decision rules: <interpretation, next experiment, accept/revert or fix-selection criteria>
- Exploration boundaries and budget: <delegated scope, limits, resource budget>
- Exit / escalation conditions: <success, stopping and handoff conditions; budget exhaustion is not acceptance>

## Implementation plan

### T-01: <task title>
- Scope / relevant code: <...>
- Outcome: <...>
- Dependencies: <None or comma-separated T-IDs>
- Covers: <comma-separated AC-IDs or Supporting: rationale>
- Completion check: <observable result; for exploratory activities define the required evidence or bounded milestone outcome, not success of every experiment>
<!-- For HYBRID, identify exploratory versus prescriptive tasks in the title or scope and how evidence selects the next action. All listed tasks are required outcomes; express alternative branches within a task's decision rule, not as mutually exclusive mandatory tasks. -->

<!-- Repeat for additional tasks. Add milestones only when useful. -->

## Verification plan

| Criterion | Related tasks | Check / procedure | Pass condition |
|---|---|---|---|
| AC-01 | T-01 | <concrete check> | <explicit expected result> |

<!-- Exactly one row per AC; comma-separated related T-IDs, with at least one covering task. Escape literal pipes as \|. Document additional project checks, prerequisites and limitations below the table in prose. -->

## Open issues and assumptions
- Blocking issues: <unresolved issues or None>
<!-- Record material assumptions separately. -->

## Revision notes
Initial revision.
<!-- Reasons for changes, affected task/check IDs, rework and invalidated evidence. -->

## Resolutions (Planner)
<!-- Decisions resolving feedback addressed to Planner, including intent decisions. -->

## Independent plan review (Reviewer)
<!-- Reserved for the optional independent Reviewer; see swe-review-plan. Keep empty until reviewed. Archive previous reviews as fenced text under Plan review history. -->
<!--
- Intent revision: <n>
- Plan revision: <n>
- Verdict: <NO_BLOCKING_FINDINGS or NEEDS_REPLAN or BLOCKED>
- Evidence: <specific repository evidence and review rationale>

### Findings
- Blocking issues: <None or issues>
-->

## Feedback (Reviewer)
<!-- Reviewer only: feedback to Planner. Preserve outside archived reviews. -->
