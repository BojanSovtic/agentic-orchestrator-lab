# 01: Architecture

This document covers the components, the workflow graph, state, trust boundaries and the directory layout.

As of 2026-12-29. Status: planned (no code yet). This is the target after Stage 6, built up in small steps (`06-roadmap.md`). The coordinator is plain Python; LangGraph is added only in Stage 8 as a comparison (ADR-008). Update this document and `decision-log.md` whenever implementation changes a decision.

## 1. Component overview

```mermaid
flowchart TB
  subgraph host[Host process: trusted code]
    cli[CLI: run / resume / approve / eval]
    graph[Coordinator: plain Python state machine]
    subgraph rt[Runtime context: not checkpointed]
      models[Model clients: fake / replay / OpenAI-compatible]
      ledger[Budget ledger + rate limiter]
      policy[Capability policy]
      audit[Audit log writer]
    end
    ckpt[(SQLite journal)]
    jail[Read-only file tools with path check]
  end
  subgraph sbx[Docker container: untrusted code]
    pytest[pytest on patched copy]
  end
  providers[(LLM providers: untrusted output)]
  ws[(runs/RUN_ID/workspace: copy of fixture repo)]

  cli --> graph
  graph --> rt
  graph <--> ckpt
  graph -- tool calls, allowed by policy --> jail
  jail --> ws
  graph -- run_tests, fixed command --> sbx
  sbx -- read-only mount --> ws
  models <--> providers
```

### Where trust changes

| Boundary | Untrusted side | Control at the boundary |
| --- | --- | --- |
| Issue file -> graph | Issue text (may contain injected instructions) | Validated into `Issue` model, size-limited, marked untrusted, never executed or followed as instructions |
| Provider -> graph | Every model output | Parsed into Pydantic contracts; tool calls checked by policy before execution; budgets checked before each call |
| Coordinator -> file tools | Tool arguments chosen by a model | Capability check per role, then the path check. The tools run in our own process; a separate MCP server process is optional (ADR-010) |
| File tools -> coordinator | File contents (may contain injected instructions) | Size-limited, wrapped as data, logged by hash. Cannot grant capabilities |
| Graph -> sandbox | Agent-proposed code and tests | Patch validator, then a container with no network, read-only mount, limits and timeout |
| Sandbox -> coordinator | Test output **and the test result**. Patched code runs inside the test process and can forge a pass | Treated as a claim. It can trigger a revision or a stop, but never authorizes applying a patch (ADR-013) |
| Graph -> "apply" | The final patch | Human approval bound to the exact diff hash |

## 2. The workflow graph

```mermaid
flowchart TD
  S([START]) --> intake
  intake[intake: validate issue, create run workspace] --> plan
  plan[planner agent: tool-loop subgraph] --> check_plan{plan valid?}
  check_plan -- invalid, retry left --> plan
  check_plan -- invalid, no retry --> report
  check_plan -- valid --> gate_plan[[approve_plan: human, optional]]
  gate_plan -- rejected --> report
  gate_plan -- approved --> dispatch{{dispatch: one worker per open subtask}}
  dispatch --> impl[implementer agent x N, parallel]
  impl --> merge[merge_patches: validate, detect conflicts]
  merge -- conflict or invalid --> coordinator
  merge -- ok --> tests[run_tests: Docker sandbox]
  tests --> review[reviewer agent]
  review --> coordinator{coordinator: route}
  coordinator -- revise, budget left --> dispatch
  coordinator -- pass --> gate_apply[[approve_apply: human]]
  coordinator -- stop: budget, repeated issues, error --> report
  gate_apply -- approved, hash matches --> apply[apply: commit to branch in run copy]
  gate_apply -- rejected --> report
  apply --> report[report: deterministic]
  report --> E([END])
```

### Node responsibilities

| Node | Kind | Reads | Writes | Side effects |
| --- | --- | --- | --- | --- |
| `intake` | code | CLI input | `issue`, `run` | Creates `runs/<run_id>/workspace` by allowlist copy (idempotent) |
| `plan` | LLM subgraph | `issue`, tool results | `plan`, `usage` | Read-only tool calls |
| `check_plan` | code (router) | `plan` | `errors` | None |
| `approve_plan` | pause for human | `plan` | `approvals` | None |
| `dispatch` | code: starts one worker per open subtask | `plan`, `reviews` | none | None |
| `implement` | LLM subgraph, parallel | one `Subtask`, its review issues | `patches[subtask_id]`, `usage` | Read-only tool calls |
| `merge_patches` | code | `patches`, `plan` | `combined_patch`, `errors` | None (pure) |
| `run_tests` | code | `combined_patch` | `test_result` | Creates a fresh scratch copy, runs a container |
| `review` | LLM, no tools | `issue`, `plan`, `combined_patch`, `test_result` | `reviews` (append), `usage` | None |
| `coordinator` | code (router) | `reviews`, `iteration`, budget snapshot | `decision`, `iteration` | None |
| `approve_apply` | pause for human | `combined_patch`, risk flags | `approvals` | None |
| `apply` | code | approved hash, patch | `applied` | Git commit on a run branch. Idempotent: checks whether already applied |
| `report` | code | everything | `report_path` | Writes `runs/<run_id>/report.md` |

### Coordinator rules (deterministic)

Evaluated in order:

1. Reviewer verdict `pass` and tests reported green -> `approve_apply`. This comes first because approval needs no further model call, so a finished change is not lost when it used the last of the budget.
2. Budget exhausted (calls, tokens, time) -> `stop` with reason.
3. No progress since the previous attempt -> `stop`. Either the combined patch is identical (same hash), or both the failing tests and the review issue keys are unchanged. An issue key is `(subtask_id, file, category)`; the issue's wording is never compared.
4. `iteration >= max_revisions` -> `stop`. This is the hard bound: rule 3 uses untrusted values and only saves calls.
5. Otherwise -> `revise`, dispatching only the subtasks that have open issues.

Rule 1 only opens the human approval gate. Neither the reviewer nor the test result can apply a patch (ADR-011, ADR-013).

The coordinator never asks a model what to do next. Model output is evidence; the routing function decides.

## 3. State vs runtime context

A key design rule: **state holds facts about this run that must survive a crash. Runtime context holds dependencies that are recreated at startup.**

| Belongs in state (checkpointed, serializable) | Belongs in runtime context (not checkpointed) |
| --- | --- |
| `run_id`, `issue`, `plan`, `patches`, `combined_patch`, `test_result`, `reviews`, `iteration`, `approvals`, `usage` totals, `errors`, `status` | Model clients, budget ledger, rate limiter, capability policy, audit writer, settings |

Why: clients and sessions can't be serialized, and secrets must never be checkpointed. In Stage 8, LangGraph's `context_schema` expresses the same split.

### State sketch (planned)

The `Annotated[...]` merge functions are LangGraph's notation (Stage 8). The hand-written coordinator uses the same fields and merge rules in plain Python.

```python
# src/orchestrator_lab/graph/state.py (planned)
from typing import Annotated, TypedDict
from operator import add

from orchestrator_lab.domain import (
    Issue, Plan, Patch, TestResult, Review, Attempt, Approval, Usage, RunError,
)

def merge_patches(old: dict[str, Patch], new: dict[str, Patch]) -> dict[str, Patch]:
    """Reducer: parallel implementers each return {subtask_id: patch}."""
    return {**old, **new}

class OrchestratorState(TypedDict, total=False):
    run_id: str
    issue: Issue
    plan: Plan | None
    patches: Annotated[dict[str, Patch], merge_patches]
    combined_patch: Patch | None
    test_result: TestResult | None
    reviews: Annotated[list[Review], add]
    attempts: Annotated[list[Attempt], add]   # patch hash, failing tests, issue keys per attempt
    iteration: int
    approvals: Annotated[list[Approval], add]
    usage: Annotated[Usage, Usage.combine]   # summed across parallel branches
    errors: Annotated[list[RunError], add]
    status: str
```

## 4. Contracts between roles (Pydantic, planned)

| Model | Producer | Key fields | Validation beyond types |
| --- | --- | --- | --- |
| `Issue` | intake | `id`, `title`, `body`, `source`, `trust="untrusted"` | Max length, no control characters |
| `Plan` | planner | `summary`, `risks`, `subtasks: list[Subtask]` (1 to 3) | Every file exists in workspace; `allowed_files` non-empty; no forbidden paths |
| `Subtask` | planner | `id`, `goal`, `allowed_files`, `acceptance_criteria`, `depends_on` | Unique ids; no dependency cycles |
| `Patch` | implementer | `subtask_id`, `diff` (unified), `rationale` | Parses as a unified diff; touches only `allowed_files` (checked in `merge_patches`) |
| `TestResult` | run_tests | `passed`, `failed`, `errors`, `duration_s`, `output_tail`, `timed_out` | Output truncated. The whole result is untrusted, `passed` included |
| `Review` | reviewer | `verdict: "pass" \| "revise"`, `issues: list[ReviewIssue]` | `revise` requires at least one issue; each issue names a subtask, a file and a category from a fixed list |
| `Approval` | human via CLI | `gate`, `decision`, `approver`, `artifact_sha256`, `at` | Hash must match the artifact at apply time |

## 5. Limits (defaults in `config/models.toml`, planned)

| Limit | Default | Why |
| --- | --- | --- |
| Subtasks per plan | 3 | Keeps fan-out within free-tier RPM |
| Parallel implementers | 2 | Groq allows 10 requests a minute |
| Revisions per run | 2 | Diminishing returns; budget protection |
| Model calls per run (retries included) | 30 | About 3 to 6 live runs a day across providers |
| Tool calls per agent turn | 8 | Stops exploration loops |
| Tokens per run | 60,000 | Denial-of-wallet protection, even on free tiers |
| Input tokens per call (soft) | 6,000 | Groq free plan: 8,000 tokens per minute |
| Output tokens per call | 2,000 | Bounds cost and latency |
| Delegation depth | 1 | Only the coordinator dispatches. Workers cannot spawn workers (by construction: they have no dispatch tool) |
| Model call timeout | 60 s | |
| Sandbox timeout | 120 s | |
| Run wall time | 15 min | |
| Live calls per day (local ledger) | 80 | Your own cap below provider limits |

## 6. Directory structure (target)

Folders are created only when a stage needs them. The layout may change as the code grows.

```text
agentic-orchestrator-lab/
  README.md  CLAUDE.md  .gitignore  .env.example  .python-version
  pyproject.toml  uv.lock
  config/
    models.toml                 role -> provider/model, limits, rate limits
  src/orchestrator_lab/
    cli.py                      argparse: run, resume, approve, eval
    settings.py                 pydantic-settings; SecretStr keys from .env
    domain/                     Pydantic contracts (issue, plan, patch, review, approval, usage, events)
    models/                     ModelClient Protocol, fake.py, replay.py, openai_compat.py,
                                budget.py, ratelimit.py, retry.py, errors.py
    tools/                      workspace.py (path check), policy.py (capabilities),
                                untrusted.py (wrapping, limits)
    agents/                     planner.py, implementer.py, reviewer.py, tool_loop.py
      prompts/                  planner.md, implementer.md, reviewer.md (versioned)
    coordinator/                state.py, context.py, transitions.py, journal.py
      steps/                    intake.py, merge.py, run_tests.py, approval.py, apply.py, report.py
    langgraph_port/             Stage 8 only
    sandbox/                    patch_validator.py, docker_runner.py
    observability/              events.py, usage.py
    evals/                      runner.py, metrics.py, baseline.py
  sandbox/
    Dockerfile                  pinned test-runner image (python + pytest, non-root)
  targets/
    inventory_service/          fixture repository the agents work on (own tests)
  evals/
    tasks/*.toml                golden tasks: issue, hidden tests, expectations, attack cases
    cassettes/                  sanitized recorded model responses for replay
  tests/
    unit/  integration/  sandbox/  security/  live/
  docs/
    learning/                   one document per feature, written after the code works
    archive/                    the first plan and its guides
  runs/                         git-ignored: workspaces, journal, audit logs, reports
```

## 7. Run lifecycle

1. `orchestrator run evals/tasks/add-discount.toml` creates `run_id`, copies the fixture repo into `runs/<run_id>/workspace` (allowlist copy: no `.env`, no `.git`), initialises a git repository there, and starts the coordinator.
2. The run continues until the first approval gate (the plan). The CLI prints the plan and exits. State is in SQLite.
3. `orchestrator approve <run_id> --gate plan --yes` records the decision and resumes the run.
4. At `approve_apply`, the CLI shows the full diff, the test summary (labelled as reported by the sandbox), the reviewer verdict and deterministic risk flags (files touched, tests modified, dependencies changed). Approval records the diff's SHA-256.
5. `apply` commits to branch `orchestrator/<run_id>` in the run's own repository copy. Nothing outside `runs/<run_id>` changes.
6. `report` writes `runs/<run_id>/report.md`. The audit log is `runs/<run_id>/audit.jsonl`.

`orchestrator resume <run_id>` continues any run from its last completed step, for example after a crash or a quota error.
