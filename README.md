# SWE Harness

A lightweight instruction-driven SWE harness with two loops: Human + Planner + optional independent Plan Reviewer, and Implementor + independent Verifier. Read [DESIGN.md](DESIGN.md) for rationale and architecture. Human is the sole final approver of both INTENT.md and PLAN.md. Independent plan review is advisory. No custom orchestrator or hooks.

## Install / upgrade

Requires Python 3.9+ and Git. Extract the ZIP and run from its `swe-harness` directory:

```bash
python install.py install --agent codex claude-code copilot
# Upgrade an existing installation (select every agent you use):
python install.py install --agent all --update
```

Central files live under `~/.swe-harness/`. The installer adds a managed reference to shared AGENTS.md to the selected agents' global instructions and links their four skill directories. It preserves unrelated instructions, rejects conflicting skill paths and attempts a directory junction on Windows if symlink creation fails. Restart sessions after upgrade. If an installation contains retired role links, the installer detaches only managed links and archives the retired central skill outside `skills/` (unrelated same-name skills are left alone, with a warning). Update every installed agent together, since the central package is shared. The installer does not modify existing task artifacts.

| Agent | Instruction path (default) | Skills path (default) |
|---|---|---|
| Codex | `~/.codex/AGENTS.md` | `~/.agents/skills/` |
| Claude Code | `~/.claude/CLAUDE.md` | `~/.claude/skills/` |
| Copilot | `~/.copilot/copilot-instructions.md` | `~/.copilot/skills/` |

The installer respects supported config-home environment variables and Codex's existing nonempty AGENTS.override.md. Skill loading, native subagent support and filesystem permissions depend on the local agent runtime. Windows junctions and actual agent integration require local verification.

Detach selected integrations without deleting task data or the central package:

```bash
python install.py uninstall --agent codex
```

## Use: choose one dispatch mode per task

Start in the project repository with Planner. Choose the scheduling policy before starting. The selected mode is recorded in INTENT.md and remains fixed throughout the task, including replanning. No mixed mode or automatic fallback.

### Mode A: Independent Sessions

```text
Use swe-plan.
Task: async-inference
Goal: Add asynchronous inference without breaking synchronous callers.
Dispatch mode: INDEPENDENT_SESSIONS
Discuss intent with me first.
```

You own scheduling. Planner presents INTENT.md and stops for your explicit approval. After you approve, it creates PLAN.md and stops again. If you request independent review, start Reviewer in a fresh session; return to Planner for your final plan approval afterward. Only after both current approvals and the plan gate pass, start Implementor and then Verifier in independent sessions in the same repository/worktree:

```text
Use swe-review-plan for .swe/tasks/async-inference.
Use swe-implement for .swe/tasks/async-inference.
Use swe-verify for .swe/tasks/async-inference.
```

Each role discovers its own feedback, validates its own work and reports the next role and activation prompt. Follow the handoff; do not manually inspect or relay feedback. Return to Planner only for intent/design work or feedback requiring Planner. Planner does not monitor, launch, wait for or wake other roles. Do not run concurrent writers.

### Mode B: Native Subagents

```text
Use swe-plan.
Task: async-inference
Goal: Add asynchronous inference without breaking synchronous callers.
Dispatch mode: NATIVE_SUBAGENTS
After I approve intent and plan, coordinate execution using independent subagents.
```

Planner owns scheduling using the coding agent's native subagent tools. It dispatches one necessary role at a time, reads the handoff/status, and coordinates feedback and retries. All agents must share the exact same worktree and task directory. Do not manually start downstream roles. If native delegation or shared workspace access is unavailable, Planner reports BLOCKED rather than switching modes. Selecting this mode does not authorize either design approval. Planner can dispatch Reviewer on your request, but must wait for your final plan approval before dispatching Implementor.

## Human approval (both modes)

Both checkpoints are mandatory. Discuss the requirements and authorize Planner to write INTENT.md when ready. Planner shows the on-disk draft and revision and ends the turn. Review the file and explicitly approve it in a later reply before Planner writes PLAN.md. Planner presents the plan draft in the same way. You can discuss changes or request independent review before approving the plan. After any requested review, only you may approve the final plan. Example messages, sent at the corresponding steps:

```text
Write INTENT.md as a draft for me to review, then stop.
Approve INTENT.md revision 1. Proceed to planning.
Request independent plan review of PLAN.md revision 1.
Approve PLAN.md revision 1. Proceed to implementation.
```

Use the actual current revision. The review request is optional, not an approval. Material revisions require new approval; in-scope execution iterations do not. Planner records `Human approved revision` only after actual explicit approval. A draft can pass draft validation but cannot authorize implementation.

Planner initializes the local Git exclude automatically for new structured tasks. To do it yourself:

```powershell
python "$HOME/.swe-harness/install.py" init-project .
```

Only `.git/info/exclude` receives `/.swe/`; existing tracked files and `.gitignore` are not modified. Tasks remain local to the worktree. Keep copies if you need to move them. Verify that actual task files are ignored before writing them.

## Validator

Use the actual absolute installed path. PowerShell example:

```powershell
$v = "$HOME/.swe-harness/scripts/validate.py"
$t = ".swe/tasks/async-inference"
python $v $t --entry planner
python $v $t --status
python $v $t --stage intent-draft
python $v $t --stage intent
python $v $t --stage plan-draft
python $v $t --stage review-input
python $v $t --stage review
python $v $t --stage plan
python $v $t --stage implementation
python $v $t --stage complete
```

`--entry` accepts planner, reviewer, implementor, verifier. `intent-draft` and `plan-draft` check complete drafts; `review-input` checks eligibility for human-requested advisory review without requiring plan approval; `review` checks favorable review, not approval. `intent` requires current explicit human intent approval; `plan`, `implementation` and `complete` require both current human approvals and any requested advisory review conditions. `--status` reports the declared dispatch mode and next action; `Next role: human` means stop for explicit approval, not dispatch. Use `--status --details` for full diagnostic output. The validator never executes tests or modifies artifacts; it cannot authenticate human approval or determine live sessions. Entry/status exit 0 means the query succeeded, not task acceptance.

See AGENTS.md for exact feedback syntax and role skills for responsibilities. Preserve revision numbers, canonical headings, task/AC IDs and checklist syntax. Do not lower criteria or skip required review to obtain a passing gate.

## Resuming existing tasks

Stop active agents and back up task artifacts before adapting an existing task to the current contracts. The installer never changes task records.

- Obtain explicit human approval of the current intent and plan; never infer approval from READY or a favorable reviewer verdict. Record `Human approved revision: <n>` for each approved artifact. Missing or stale approval fails closed.
- If dispatch policy is missing, have the human select one mode and record it in INTENT.md. Adding that policy alone does not require a new engineering revision or invalidate evidence.
- Preserve all historical feedback and resolutions. If a retired role owns active feedback, migrate those records explicitly rather than deleting them. Missing plan-review policy means NOT_REQUIRED; an older `APPROVED` reviewer verdict means favorable advice only, never human approval.

## Tests

```bash
python -m unittest discover -s tests -v
```

These tests cover program contracts and installation behavior, not model self-discipline or real SWE task results. Use the actual engineering evaluation suite to assess the latter.
