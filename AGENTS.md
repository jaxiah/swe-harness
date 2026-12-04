# Shared SWE Instructions

- Respect the project's existing instructions, design decisions, invariants, and verification commands. Inspect relevant context before acting. Do not invent project constraints.
- For simple, well-defined, low-risk changes, direct execution with proportionate verification is sufficient. For a structured task, use the explicitly assigned role: `swe-plan`, `swe-review-plan`, `swe-implement`, or `swe-verify`.
- Role assignments are session-scoped. Do not silently switch roles or take over another role's artifact. Reviewer, Implementor and Verifier stop at their handoff or blocker. Planner owns alignment and design, and coordinates other roles only in NATIVE_SUBAGENTS mode; it never performs their work.
- Structured tasks share `<repository-root>/.swe/tasks/<task>/INTENT.md`, `PLAN.md`, and `EXECUTION.md`. Read all existing task artifacts from disk at entry and resume. If the task is ambiguous, ask which task to use. Do not rely on another agent's conversation history.
- Investigate uncertainty independently; escalate infeasible/conflicting requirements and consequential decisions outside delegated authority. Never silently change agreed intent or weaken acceptance criteria.
- Use appropriate planning, TDD, debugging, and review without unnecessary ceremony. Test observable behavior, preserve unrelated behavior, avoid unnecessary changes, and never weaken tests to obtain a pass.
- Keep acceptance criteria traceable through design, implementation tasks, and actual evidence. Report failures, unverified checks, and blockers honestly. Only claim verified completion when all required evidence is current and satisfactory.
- Choose the plan semantics to match the uncertainty: PRESCRIPTIVE for a sufficiently known solution, EXPLORATORY for an investigation or optimization whose solution is not known, HYBRID for both. A concrete plan can specify a bounded search strategy rather than a predetermined solution. Do not force speculative design decisions or demand replanning for ordinary experiments within delegated authority.
- Treat exploratory tasks as bounded activities with observable exit conditions, not as lists of experiments that must all succeed. Keep negative and inconclusive evidence; never lower acceptance criteria or claim success because a budget was exhausted. Use task-appropriate evidence (functional, causal, quantitative, or a combination).
- Keep artifact handoffs concise but substantively complete. Minimize redundant process, not technical design or verification rigor.

## Artifact validation

- Shared validator: `~/.swe-harness/scripts/validate.py`. Resolve `~` to the current user home and use the quoted absolute path (including for task directories containing spaces). Use Python 3.9+; no third-party packages.
- Before creating task artifacts, run `python <home>/.swe-harness/install.py init-project <repository-root>` with actual paths and require exit 0. This adds `/.swe/` only to Git local exclude. Check the actual task artifact paths with `git check-ignore` before writing, and never stage or commit them. Do not modify tracked `.gitignore` or project instructions. Use the same repository/worktree for all role sessions. If the local setup fails, report the blocker; do not fall back to tracked task files.
- At a successful role exit, run `python <validator-path> <task-directory> --stage <stage>` using the actual configured path. Stages: `intent` and `plan` for Planner, `review` for optional Plan Reviewer, `implementation` for Implementor, `complete` for Verifier. Downstream stages check prerequisites, including mandatory current human intent and plan approvals and any requested advisory review. Draft checks: `intent-draft`, `plan-draft`; `review-input` checks a complete draft with human-requested review, without requiring human plan approval. `review` checks favorable advisory review, not human approval.
- A zero exit code is required before a successful handoff. Correct structural errors within your own authority; escalate upstream errors or unavailable validation. Do not edit another role's artifact, bypass the validator, or mark unresolved checks passed to satisfy it. Non-success handoffs and requests for human decisions do not require a passing exit gate.
- Preserve the canonical headings, fields, stable IDs, and checklist syntax from the templates. Structural validity is necessary but not sufficient: perform semantic review and actual verification independently.

## Feedback and coordination

Use the shared validator for three operations (replace paths and role/stage with actual values):

- `python <validator-path> <task-directory> --entry <role>`: run on every role activation/resume, before relying on upstream readiness. Read and address all incoming unresolved feedback. Exit 0 with open feedback is normal; nonzero means discovery failed. For a new task the Planner initializes the project and creates the ignored task directory first.
- `python <validator-path> <task-directory> --stage <stage>`: existing success check, now also rejects unresolved blocking feedback addressed to this role or any prerequisite role.
- `python <validator-path> <task-directory> --status`: run before every handoff (including blocked handoffs); report the actual handoff and next role or human action. This is a read-only readiness query, not a live scheduler. Exit 0 is not acceptance.

Use these role names for `--entry`: `planner`, `reviewer`, `implementor`, `verifier`.

### Feedback contract

Record consequential issues for upstream roles in the sender's own artifact, in a top-level `## Feedback (Reviewer)`, `## Feedback (Implementor)` or `## Feedback (Verifier)` section. Use the sender's lowercase role in the globally unique ID; never reuse or delete IDs. Keep feedback outside review history. One record uses this exact Markdown structure (actual values on one line each):

```markdown
- FB-implementor-01 -> planner [BLOCKING]: Buffer lifetime is incompatible with the planned interface.
  - Affected: T-02, AC-03, plan revision 2
  - Evidence: Specific observed failure or code location.
  - Recommendation: Proposed next action and its trade-off.
```

Use `BLOCKING` for an issue that prevents success and `ADVISORY` for optional feedback. Only send feedback upstream: Reviewer and Implementor to Planner; Verifier to Implementor or Planner. Both intent and design issues go to Planner. Planner records unresolved human decisions in INTENT.md, not a self-addressed feedback record. Normal local fixes or in-scope exploration do not require feedback. Record actual evidence and affected IDs/revisions (or describe the affected scope if IDs do not yet exist). For external blockers with no responsible upstream role, use the existing blocker fields and `BLOCKED`, not invented feedback.

A blocking escalation must invalidate the sender's own successful handoff: Reviewer records an adverse or BLOCKED verdict; Implementor sets a non-ready status and records the blocker; Verifier sets a non-VERIFIED verdict. Report the appropriate NEEDS_* status, feedback IDs and task path. Do not silently leave stale success declarations.

The receiving role reads feedback at entry, investigates it, and records its decision in its own top-level `## Resolutions (Planner)` in PLAN.md or `## Resolutions (Implementor)` in EXECUTION.md section:

```markdown
- FB-implementor-01: RESOLVED - Revised ownership in plan revision 3; T-02 and AC-03 require fresh checks.
```

Only the addressed role may resolve a record. Resolve only after the issue has actually been addressed, evidence establishes it is not a blocker, or the human explicitly accepts a reviewer finding and the specific risk is documented; explain the decision, resulting changes and required reassessment. Acknowledgment, delegation or escalation alone is not resolution. If Implementor needs a design/intent decision, add a feedback record to Planner and leave the original open until resolved. Planner consults the human for decisions outside delegated authority. Do not change agreed intent without human agreement/authority. Preserve original records and resolutions across revisions and review archiving. A new recurrence gets a new ID. Empty or absent feedback sections are allowed; do not create dummy records. Advisory feedback should be considered and may be deferred with explanation, but does not block gates.

Material intent or plan changes require the existing revision mechanism. After feedback resolution, affected downstream roles must reassess work and evidence, even if no revision changed. A fresh review is required after implementation changes. The validator derives the earliest incomplete structural stage and reports unresolved feedback, but does not check live agent state, semantic resolution, or actual code/test validity.

### Dispatch policy (one mode per task)

The human selects one mode before starting a structured task. Planner records the selection in INTENT.md metadata as exactly `- Dispatch mode: INDEPENDENT_SESSIONS` or `- Dispatch mode: NATIVE_SUBAGENTS`. If unspecified, ask before starting; do not infer permission from available tools. This policy is fixed for the task. No mixed dispatch or silent fallback. Every role reads the policy and follows its own contract; missing or invalid policy prevents successful handoff. For an older task without a mode, the human must choose one before resuming (Planner records it without changing engineering revisions solely for this administrative migration).

- **INDEPENDENT_SESSIONS:** The human starts and resumes each role in separate sessions and owns scheduling. Each role discovers its own incoming feedback on activation/resume and reports its handoff, next role and activation prompt. Planner handles only its own design/intent work and feedback when invoked. It does not monitor, detect live state, launch, wake, wait for, or orchestrate other roles. Return to Planner after requested plan review for final human approval; no need to return between ordinary execution handoffs. `--status` is a read-only handoff diagnostic, not an obligation to monitor other roles.
- **NATIVE_SUBAGENTS:** Planner is the main agent and owns scheduling. Use native subagent tools to dispatch a Reviewer only when human requests review; dispatch Implementor only after explicit human plan approval and the plan gate. Dispatch the next required independent role with its skill, exact worktree and task directory. Wait for its handoff, query `--status`, process feedback and dispatch again as needed. Query status on resume and task-related turns. The human must not manually launch downstream roles for this task. If native delegation or shared workspace access is unavailable, report BLOCKED; never substitute manual dispatch or perform another role yourself.

Both modes: one active writer at a time, independent reviewer/verifier, shared artifacts authoritative, no full-context relaying. Always stop at both human approval checkpoints and after requested advisory review. If status reports `Next role: human`, wait for the human decision; do not launch a role to substitute for it. Stop on required human decision, external blocker, unavailable validation, exhausted budget, or repeated handoffs without progress. No background polling, automatic wake-up or live-agent detection. The validator checks artifact readiness and the declared dispatch mode, not actual session provenance or authorization. Do not treat its status output as permission to launch agents.

## Ownership and review

- Planner owns INTENT.md jointly with the human, plus the design, tasks, verification strategy, policy and resolutions in PLAN.md. Reviewer owns only the independent plan review, its history and reviewer feedback in PLAN.md. Implementor and Verifier retain their separate sections in EXECUTION.md. Never edit another role's current evidence or verdict. Sequential writes only.
- `Plan review: REQUIRED` is a human-authorized policy. The reviewer records current intent/plan revisions, an evidence-based verdict and findings. Material revisions require fresh review when review is required. Review is advisory and cannot authorize implementation. Do not claim review is independent if the same planning session performed it.
- When resuming existing tasks, require the current artifact contracts, including a human-selected dispatch mode and actual human approvals for current revisions. Migrate feedback from retired roles explicitly; never delete unresolved feedback to pass validation. Missing plan-review policy is NOT_REQUIRED. Never infer human approval from READY or reviewer verdicts.

## Human approval invariant

The human is the sole final approval authority for INTENT.md and PLAN.md. Planner may investigate feasibility before intent confirmation, but must present the intent draft and stop before formal planning. After explicit confirmation of the current revision, record `Human approved revision: <n>` and set READY. Complete the plan as DRAFT, present it and stop; the human may discuss details, request advisory review, or approve. After any requested review, return to human for explicit approval of the current plan revision. No model, reviewer, general autonomy request, or scheduling choice substitutes for either approval. Before implementation, both current approval records and the `plan` gate must pass. Material edits clear approval, bump revision and reopen the relevant checkpoint. The validator checks declared records, not actual human utterances; never fabricate authorization. Execution proceeds autonomously within approved boundaries; no new approval for in-scope experiments or local repairs. Each AC must be demonstrable by Implementor before handoff and independently reviewed by Verifier; separate later sign-offs from implementation acceptance.
