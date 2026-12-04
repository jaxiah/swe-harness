# SWE Harness: Design Overview

## 1. Rationale

The aim is reliable autonomous software engineering at reasonable total cost, not compliance with a ritual. Humans retain final control over intent and design; agents perform the technical thinking and execution. Design with humans, execute autonomously, verify independently. Strong models already know standard engineering practices. Use concise role contracts rather than tutorials, but require concrete design, actionable plans and objective verification. A lightweight human workflow must not imply shallow agent reasoning.

Intent is neither necessarily complete nor feasible. Challenge contradictions, investigate independently, and ask the human only about consequential decisions outside delegated authority. Preserve intent and technical design as distinct artifacts even when the same agent produces both. Alignment and design are mutually dependent; keeping them in one context reduces repeated investigation and loss of discussion context. Independent review is valuable where judgment needs a second perspective, not as a mandatory ceremony for every task.

## 2. Two engineering loops

The following architecture diagram shows roles and their relationships, not a chronological workflow. The same Planner owns both intent alignment and technical design.

```mermaid
flowchart TD
    subgraph DL[Design Loop - Human controlled]
        H[Human] <-->|Intent and technical discussion| P[Planner]
        P <-->|Optional independent review| R[Plan Reviewer]
        R -->|Advice| H
        P -->|Authors both artifacts| A[INTENT.md and PLAN.md]
        A -->|Submit for approval| H
        H -->|Explicit approval of both current revisions| G[Approved design]
    end
    subgraph EL[Execution Loop - Agent autonomous]
        I[Implementor] -->|Code and EXECUTION.md| V[Verifier]
        V -->|Implementation feedback| I
    end
    G --> I
    I -->|Intent or design feedback| P
    V -->|Intent or design feedback| P
    V -->|Verified| D[Delivery]
```

| Role | Responsibility | Successful handoff |
|---|---|---|
| Planner | Align with human, investigate, design, plan verification; coordinate only in native-subagent mode | NEEDS_HUMAN at each draft; ALIGNMENT_READY after human intent approval; PLAN_READY after human plan approval |
| Plan Reviewer (optional) | Independently inspect the plan, intent and repository | PLAN_REVIEWED (advice only) |
| Implementor | Implement or explore within the plan; produce actual evidence | READY_FOR_VERIFICATION |
| Verifier | Independently inspect actual results and evidence | VERIFIED |

Human participates in both intent and technical design, and is the **sole final approver** of both artifacts. Planner owns alignment and technical design in a single context, but cannot approve its own work. Other roles are independent sessions or subagents. Reviewer is an optional, independent technical advisor, never an approval authority. Verifier checks actual delivery. Independent review is requested by the human, not imposed by default.

### Two mandatory human checkpoints

1. **Intent:** Planner investigates feasibility and discusses consequential decisions. When the human authorizes drafting, Planner writes INTENT.md as DRAFT, presents the on-disk file and revision, and ends the turn. The discussion and draft request grant no approval of the file. Explicit human approval in a later message authorizes marking that revision READY and preparing formal PLAN.md. Read-only investigation and comparison of technical alternatives are available during alignment.
2. **Plan:** Planner develops a concrete design or bounded search strategy, writes PLAN.md as DRAFT, presents the on-disk file and revision, and ends the turn. Human can discuss details, request changes or independent advice, or approve in a subsequent message. If review is requested, Reviewer may inspect the unapproved draft. Findings return to Human and Planner, followed by a separate final human approval. Material changes reopen the applicable checkpoint.

The sequence below shows the order of the two approvals. Every drafting and design activity belongs to the same Planner; the Reviewer only supplies advice. The implementation handoff is permitted only after both current human approvals and the plan validation gate pass.

```mermaid
sequenceDiagram
    participant H as Human
    participant P as Planner
    participant R as Optional Plan Reviewer
    participant I as Implementor
    loop Until the current intent is explicitly approved
        H->>P: Discuss intent and authorize drafting
        P->>P: Investigate feasibility and write draft
        P-->>H: On-disk INTENT.md draft and revision
        Note over H,P: End drafting turn
        H->>P: Review the file, then request changes or approve the revision
    end
    loop Until the current plan is explicitly approved
        P->>P: Technical design and actionable planning
        P-->>H: PLAN.md draft and revision
        Note over H,P: Stop for human decision
        opt Human requests independent advice
            H->>R: Authorize advisory review
            R-->>P: Findings and recommendations
            R-->>H: Advisory findings
            Note over H,P: Stop again for human decision
        end
        H->>P: Request changes or approve current plan
    end
    P->>P: Validate both current approvals and plan gate
    P-->>I: Approved intent and plan handoff
```

The arrows describe logical communication; actual activation follows the chosen dispatch mode. If planning reveals a material intent change, return to the intent checkpoint before revising the formal plan. If either approval is missing or stale, stop rather than proceeding.

Neither dispatch mode nor a generic request for autonomous execution waives these checkpoints. Once the current intent and plan are approved, the Execution Loop proceeds autonomously within their boundaries. Normal debugging, experimental failures and local decisions do not need additional approval. A material replan returns to the human plan checkpoint; a material intent change reopens both checkpoints.

## 3. Three artifacts

```text
.swe/tasks/<task>/
  INTENT.md
  PLAN.md
  EXECUTION.md
```

INTENT.md records goals, non-goals, constraints, high-level acceptance criteria and delegated authority, plus unresolved human decisions. It is the human's main review surface. PLAN.md records the concrete technical specification or bounded exploration strategy, task dependencies, completion checks, AC coverage and verification methods/pass conditions. A new Implementor must be able to act without guessing consequential decisions. The optional reviewer owns its review, history and feedback sections in PLAN.md, while Planner owns the rest. EXECUTION.md records task and acceptance checklists, evidence, deviations, relevant experiment logs and the independent verification section. Implementor and Verifier maintain their own sections.

Both INTENT.md and PLAN.md carry `Revision`, `Status`, and `Human approved revision` metadata. A complete but unapproved draft remains DRAFT with `Human approved revision: None`. READY requires explicit human approval of the current revision, after requested review for the plan. Only Planner records actual human approval. An approval record is a declaration, not an authenticated human signature.

Use stable IDs, revision numbers and current evidence. Material intent changes invalidate dependent plans; material plan changes invalidate approval and dependent implementation evidence. Reassess affected results rather than blindly redoing everything. Clear prior approval, increment the revision, and repeat the relevant checkpoint. `Plan review: REQUIRED` records the human's request for independent advice; only the human can withdraw it. Current review findings must be addressed before implementation. A favorable review is `NO_BLOCKING_FINDINGS` (legacy `APPROVED` is interpreted only as advice). If the human explicitly accepts an adverse finding rather than changing the plan, record the specific decision in the feedback resolution and current-revision risk acceptance metadata. Unperformed or blocked review does not count as completed review.

Every AC is an outcome Implementor can demonstrate before handing off. Verifier independently checks those outcomes and evidence afterward. Any extra sign-off is assigned separately to its owner and time, never a circular prerequisite of implementation handoff. Checks are structural: accurate revisions, true approval records, actual evidence and sound technical judgment remain role obligations.

## 4. Planning and feedback

Prescriptive plans specify a known solution and actionable steps. Exploratory plans specify a bounded search strategy: baseline or reproduction, initial hypotheses, experiment protocol, decision rules, search boundaries/budget, and exit/escalation conditions. Hybrid plans combine these. For debugging and optimization the Implementor proposes and tests candidate solutions within that envelope; failed experiments are not plan failures. Checklist items represent required outcomes, not every attempt. Budget exhaustion is not acceptance.

```mermaid
flowchart LR
    A[Planner] --> P[Human-approved actionable plan]
    P --> I[Implementor]
    I --> E[Experiment or implement]
    E -->|In-scope iteration| E
    E -->|Material design issue| A
    E -->|Evidence satisfies ACs| V[Verifier]
    V -->|Implementation defect| I
    V -->|Design or intent issue| A
```

All roles investigate independently and challenge contradictions. Reviewer and Implementor route design/intent feedback to Planner; Verifier routes implementation feedback to Implementor and design/intent feedback to Planner. Sender owns the record, recipient owns the resolution. Planner consults the human when a decision exceeds authority. An unresolved blocking feedback record invalidates successful handoff for its recipient and dependent stages; resolution records do not replace actual reassessment. Feedback lives in the existing artifacts, not a separate queue. Every role discovers incoming feedback at activation/resume. Every role reports its own handoff and next action. Who schedules the next activation depends exclusively on the task dispatch policy below. No concurrent writers, background polling or automatic wake-up.

## 5. Runtime architecture: fixed dispatch mode

The two engineering loops are logical responsibilities, independent of how agents are launched. Human chooses exactly one runtime mode before each task; Planner records it in INTENT.md metadata (`Dispatch mode`). It is fixed for that task. No mixed dispatch, silent fallback or extra scheduler. This is distinct from Plan mode (prescriptive/exploratory/hybrid) and optional plan review.

### Mode A: INDEPENDENT_SESSIONS

```mermaid
flowchart TD
    H[Human / Scheduler] <-->|Design discussion| P[Planner session]
    H <-->|Launch and handoff| R[Optional Reviewer session]
    H <-->|Launch and handoff| I[Implementor session]
    H <-->|Launch and handoff| V[Verifier session]
    P <--> F[Shared task artifacts]
    R <--> F
    I <--> F
    V <--> F
    F --> T[Validator]
```

Human starts and resumes every role, including returning to Planner for the two mandatory approvals and after independent plan review. The Planner owns only alignment/design and its incoming feedback, not monitoring or orchestration. Each role returns a handoff, next role and activation prompt directly to Human, who follows that recommendation. No requirement to return to Planner between ordinary execution handoffs; return to Planner for final human plan approval after requested review. If feedback needs Planner, restart Planner; it discovers the feedback programmatically. Human need not inspect or relay feedback. Independent sessions allow cross-runtime/model choice and direct access to each role.

### Mode B: NATIVE_SUBAGENTS

```mermaid
flowchart TD
    H[Human] <-->|Design discussion and decisions| P[Planner / Main agent]
    P <-->|Native dispatch and handoff| R[Optional Reviewer subagent]
    P <-->|Native dispatch and handoff| I[Implementor subagent]
    P <-->|Native dispatch and handoff| V[Verifier subagent]
    P <--> F[Shared task artifacts]
    R <--> F
    I <--> F
    V <--> F
    F --> T[Validator]
```

Planner owns scheduling after human authorization. It queries status on task-related turns, resume and subagent returns, starts only the next required independent role, waits for the result and handles feedback/retries. Human does not manually start downstream roles. If native delegation or shared worktree access is unavailable, stop with a blocker, not a fallback to manual mode. Both mandatory human checkpoints apply. Planner may dispatch Reviewer only on human request, and Implementor only after the human explicitly approves the current plan and validation passes. No custom orchestration program is needed.

In both modes all roles use the same artifacts, role contracts, feedback discovery and validation. Sequential handoffs, same worktree and task directory, and actual independence of review are required. Artifacts, not transient conversation, are authoritative. The validator checks the declared mode, but cannot prove actual session provenance, live runtime state, authorization, or that the mode was never edited. These remain instruction-level obligations. No autonomous wake-up after a session ends.

## 6. Deterministic validator and deployment

The shared Python validator checks canonical structure, declared dispatch mode, revisions, AC/task coverage, dependencies, checklist/evidence consistency, feedback ownership/resolutions, human approval records and requested advisory review. `--entry <role>` discovers feedback; `--status` reports the next action, including `Next role: human` at approval checkpoints (use `--details` for full diagnostics); `--stage <stage>` checks the relevant contract.

| Stage | Meaning |
|---|---|
| `intent-draft` | Intent structurally complete; not authorized for planning |
| `intent` | Current intent explicitly human-approved |
| `plan-draft` | Complete plan based on approved intent, not authorized for implementation |
| `review-input` | Human requested advice on a complete plan; plan approval not needed |
| `review` | Current favorable advisory review, not human approval |
| `plan` | Current human approvals and requested review conditions satisfied; implementation permitted under the protocol |
| `implementation` | Implementation evidence complete, with approved design prerequisites |
| `complete` | Independent verification complete, with all prior prerequisites |

Agents must call the tool; it cannot prove a human actually approved a revision, authenticate agent provenance, test code, verify claimed evidence, prevent direct file edits, or launch agents. No runtime enforcement is added.

The harness is globally installed in `~/.swe-harness/`, with managed instruction references and skill links for Codex, Claude Code and GitHub Copilot CLI. Task artifacts stay in the project-local ignored `.swe/` directory through Git local exclude, leaving tracked project files unchanged by installation. Reuse existing project knowledge, invariants, tests and benchmarks; no prescribed project structure. No custom orchestrator, hooks, database or runtime dependencies beyond Python and Git.

## 7. Practical evaluation

Use actual nontrivial feature, debugging, optimization, refactoring and migration tasks. Provide initial intent and a clean baseline, not a precomputed design. The human answers consequential questions and explicitly approves each current artifact. For a supervised evaluation only, a test agent may simulate the human role when explicitly designated by the test owner; this is not permission for a Planner or Reviewer to self-approve. Exercise both human approval checkpoints, rejection/revision, advisory review without final approval, and both independent-review and no-review paths, each fixed dispatch mode in separate tasks where supported. Evaluate actual correctness and regressions, alignment quality, concrete planning, useful independent findings, feedback recovery, autonomy, total tokens/time, repeated exploration and document/coordination overhead. A structural PASS is not evidence of an effective harness. Record failures without silently changing the harness or taking over a role. Unit tests validate the software contracts, not real coding-agent performance.

## Usage reference

### Installation reference

Run the installer from the source directory containing `install.py`. Select the integrations you want to configure. During an upgrade, list all clients you already use because they share the central package. Each command below is a separate example.

```sh
python install.py install --agent codex
python install.py install --agent codex claude-code --update
python install.py uninstall --agent codex
```

`--agent all` selects all three integrations. Start fresh sessions after installing or upgrading. Uninstall detaches the selected integrations and leaves the central package and task records on disk.

| Client | Instruction file (default) | Skills directory (default) |
|---|---|---|
| Codex | `~/.codex/AGENTS.md` | `~/.agents/skills/` |
| Claude Code | `~/.claude/CLAUDE.md` | `~/.claude/skills/` |
| [GitHub Copilot CLI](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-config-dir-reference) | `~/.copilot/copilot-instructions.md` | `~/.copilot/skills/` |

The installer preserves unrelated instructions and rejects conflicting skill paths. It uses a nonempty Codex `AGENTS.override.md` when present and honors `CODEX_HOME`, `CLAUDE_CONFIG_DIR`, and `COPILOT_HOME` for the corresponding config locations. On Windows it attempts a directory junction if symlink creation fails. Install and upgrade leave existing task artifacts in place. For older installations, the installer detaches managed retired-role links and archives retired central skills outside `skills/`. It leaves unrelated same-name skills in place and prints a warning.

For a new structured task, the Planner initializes Git's local exclude. You can also do that from the project repository.

```sh
python "$HOME/.swe-harness/install.py" init-project .
```

The installer adds `/.swe/` to the repository's local exclude and checks that the rule is effective. The files are local to their worktree. Keep a copy if you need to resume the task in a different checkout.

### Validator reference

Use the absolute path of the installed validator and the actual task directory. The examples below use PowerShell.

```powershell
$v = "$HOME/.swe-harness/scripts/validate.py"
$t = ".swe/tasks/json-export"
python $v $t --entry planner
python $v $t --status --details
```

`--entry` accepts `planner`, `reviewer`, `implementor`, and `verifier`. It reports incoming feedback for the selected role. `--status` reports the declared mode and next handoff. When it reports `Next role: human`, wait for the human's decision. An exit code of zero from either query means the query succeeded.

Run the stage check for the relevant handoff, for example `python $v $t --stage plan`. The [stage table](#6-deterministic-validator-and-deployment) lists all accepted stages and what they check. See [AGENTS.md](AGENTS.md) for feedback syntax and role obligations.

### Resuming existing tasks

Stop active roles and back up the task artifacts before adapting them to current contracts.

- Obtain explicit human approval of the current intent and plan revisions. Record `Human approved revision: <n>` for each approved artifact. A READY status or favorable review alone is insufficient.
- If dispatch mode is missing, have the human select one and record it in `INTENT.md`. Adding that field alone does not invalidate existing evidence or require a new engineering revision.
- Preserve historical feedback and resolutions. Migrate active feedback owned by retired roles explicitly. A missing plan-review policy means `NOT_REQUIRED`. The legacy `APPROVED` reviewer verdict records favorable advice only.

### Running tests

```sh
python -m unittest discover -s tests -v
```

The tests exercise installer behavior and artifact contracts. Use real tasks to evaluate agent behavior and delivery quality.
