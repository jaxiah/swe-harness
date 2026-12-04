# SWE Harness

A lightweight workflow for coding-agent tasks with open requirements, changes that span several parts of a codebase, or work that needs to survive a session handoff.

You work with one Planner to clarify the goal and design the change. You approve the written intent and plan separately. An Implementor then works within that scope, and an independent Verifier checks the actual result against the acceptance criteria. You can ask for an independent Plan Reviewer before deciding whether to approve the plan.

Run each role in a session you start yourself, or let the Planner coordinate native subagents. You keep both approval decisions in either mode. For small, well-defined changes, work directly with your coding agent.

## Two engineering loops

```mermaid
flowchart TB
    subgraph Design["Design loop"]
        direction LR
        Human["Human"] <-->|Discuss and revise| Planner["Planner"]
        Reviewer["Optional Plan Reviewer"] -.->|Advises| Human
    end
    subgraph Execution["Execution loop"]
        direction LR
        Implementor["Implementor"] -->|Code and evidence| Verifier["Independent Verifier"]
        Verifier -->|Implementation feedback| Implementor
    end
    Design -->|Human approves intent, then plan| Execution
    Execution -->|Verification passes| Delivery["Delivery"]
```

Feedback on the intent or design goes back to the Planner. See the [full architecture and approval sequence](DESIGN.md#2-two-engineering-loops).

## Quickstart

### 1. Install for your coding agent

Requires Python 3.9+ and Git. Clone this repository or download and extract its source ZIP. From the directory containing `install.py`, run the command for your client. This example installs the Codex integration.

```sh
python install.py install --agent codex
```

Use `claude-code` or `copilot` in place of `codex` for those integrations. The installer adds a managed reference to your user-level agent instructions and links four skills to `~/.swe-harness/`. Start a fresh agent session after installation. See [installation reference](DESIGN.md#installation-reference) for paths, upgrade, and uninstall.

### 2. Start a task in your project

Open the target Git repository in your coding agent and send the Planner a prompt like this. Replace the example goal with your own.

```text
Use swe-plan.
Task: json-export
Goal: Add JSON export to the existing report command while preserving
its default text output and compatibility with current scripts.
Dispatch mode: INDEPENDENT_SESSIONS
Discuss intent and open questions with me first.
```

### 3. Review the written intent and plan

1. When you have agreed on the goal and boundaries, ask the Planner to write an `INTENT.md` draft and stop. Review the saved file, then reply in a separate turn with the actual revision, for example `Approve INTENT.md revision 1. Proceed to planning.`
2. The Planner writes `PLAN.md` and stops again. Review it in the same conversation. You can request changes or ask for an independent Plan Reviewer to examine the draft. Once you are satisfied, reply with the current revision, for example `Approve PLAN.md revision 1. Proceed to implementation.`

Approval applies to the presented file revision. Drafting permission and reviewer findings are inputs to your decision. A material revision reopens the relevant approval checkpoint. See the [approval sequence](DESIGN.md#two-mandatory-human-checkpoints) for the detailed flow.

### 4. Follow the handoffs through verification

| Dispatch mode | Who starts each role |
|---|---|
| `INDEPENDENT_SESSIONS` | You start each role in a fresh session in the same worktree. Start a Plan Reviewer if you request one, then return to the Planner for final plan approval. After approval, follow the handoff prompts to start the Implementor and then the independent Verifier. |
| `NATIVE_SUBAGENTS` | The Planner starts and coordinates downstream roles in the same worktree using the client's native subagent tools. It starts a Plan Reviewer on your request and starts implementation after your plan approval and the validation gate. You stay in the Planner conversation. |

To use native subagents, set `Dispatch mode: NATIVE_SUBAGENTS` in the initial prompt. That mode requires native delegation and access to the same worktree. Choose one mode for the task and keep it through handoffs and replanning. See [dispatch details](DESIGN.md#5-runtime-architecture-fixed-dispatch-mode).

The Verifier records its result in `EXECUTION.md`. If a role finds an issue, follow its handoff. Implementation defects return to the Implementor. Issues with the design or agreed intent return to the Planner.

## Where task decisions and evidence live

| File under `.swe/tasks/<task>/` | Contents |
|---|---|
| `INTENT.md` | Goals, constraints, acceptance criteria, and the human-approved intent revision. |
| `PLAN.md` | Technical design or bounded investigation, implementable steps, verification checks, and optional independent review findings. |
| `EXECUTION.md` | Implementation progress, evidence for the acceptance criteria, and the independent Verifier's verdict. |

The Planner adds `/.swe/` to Git's local exclude when starting a structured task. Each role reads the same task files in the same worktree. From the project directory, check the recorded handoff status with this command.

```sh
python "$HOME/.swe-harness/scripts/validate.py" .swe/tasks/json-export --status
```

The validator checks the structure and consistency of the saved records. The Verifier checks the actual work and evidence. See the [validator reference](DESIGN.md#validator-reference) and [migration notes](DESIGN.md#resuming-existing-tasks).

## Client support

The installer provides user-level integrations for Codex, Claude Code, and GitHub Copilot CLI. The Qwen CPU inference task ran end to end with Codex on Windows using native subagents. The local client determines skill discovery, subagent availability, and filesystem permissions. Start with independent sessions if you want to control each role or your client lacks native delegation.

See [DESIGN.md](DESIGN.md) for the architecture and reference, and [AGENTS.md](AGENTS.md) for the shared role and handoff rules.
