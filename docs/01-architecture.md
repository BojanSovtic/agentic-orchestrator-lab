# 01: Architecture

This document covers the components, the workflow graph, state, trust boundaries and the directory layout.

As of 2026-12-23. Status: planned (no code yet). Update this document and `decision-log.md` whenever implementation changes a decision.

## 1. Component overview

```mermaid
flowchart TB
  subgraph host[Host process: trusted code]
    cli[CLI: run / resume / approve / eval]
    graph[LangGraph workflow]
    subgraph rt[Runtime context: not checkpointed]
      models[Model clients: fake / replay / OpenAI-compatible]
      ledger[Budget ledger + rate limiter]
      policy[Capability policy]
      audit[Audit log writer]
    end
    ckpt[(SQLite checkpointer)]
  end
  subgraph mcp[MCP server process: workspace-tools, stdio]
    jail[Path jail, read-only tools]
  end
  subgraph sbx[Docker container: untrusted code]
    pytest[pytest on patched copy]
  end
  providers[(LLM providers: untrusted output)]
  ws[(runs/RUN_ID/workspace: copy of fixture repo)]

  cli --> graph
  graph --> rt
  graph <--> ckpt
  graph -- tool calls, allowed by policy --> mcp
  mcp --> ws
  graph -- run_tests, fixed command --> sbx
  sbx -- read-only mount --> ws
  models <--> providers
```

### Where trust changes

| Boundary | Untrusted side | Control at the boundary |
| --- | --- | --- |
| Issue file -> graph | Issue text (may contain injected instructions) | Validated into `Issue` model, size-limited, marked untrusted, never executed or followed as instructions |
| Provider -> graph | Every model output | Parsed into Pydantic contracts; tool calls checked by policy before execution; budgets checked before each call |
| Graph -> MCP server | Tool arguments chosen by a model | Client-side capability check per role, then server-side path jail. Two independent layers |
| MCP server -> graph | File contents (may contain injected instructions) | Size-limited, wrapped as data, logged by hash. Cannot grant capabilities |
| Graph -> sandbox | Agent-proposed code and tests | Patch validator, then a container with no network, read-only mount, limits and timeout |
| Graph -> "apply" | The final patch | Human approval bound to the exact diff hash |

## 2. The workflow graph

```mermaid
flowchart TD
  S([START]) --> intake
  intake[intake: validate issue, create run workspace] --> plan
  plan[planner agent: tool-loop subgraph] --> check_plan{plan valid?}
  check_plan -- invalid, retry left --> plan
  check_plan -- invalid, no retry --> report
  check_plan -- valid --> gate_plan[[approve_plan: interrupt, optional]]
  gate_plan -- rejected --> report
  gate_plan -- approved --> dispatch{{dispatch: one Send per open subtask}}
  dispatch --> impl[implementer agent x N, parallel]
  impl --> merge[merge_patches: validate, detect conflicts]
  merge -- conflict or invalid --> coordinator
  merge -- ok --> tests[run_tests: Docker sandbox]
  tests --> review[reviewer agent]
  review --> coordinator{coordinator: route}
  coordinator -- revise, budget left --> dispatch
  coordinator -- pass --> gate_apply[[approve_apply: interrupt]]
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
| `plan` | LLM subgraph | `issue`, tool results | `plan`, `usage` | Tool calls through MCP (read-only) |
| `check_plan` | code (router) | `plan` | `errors` | None |
| `approve_plan` | interrupt | `plan` | `approvals` | None before `interrupt()` |
| `dispatch` | code (router returning `Send`s) | `plan`, `reviews` | none | None |
| `implement` | LLM subgraph, parallel | one `Subtask`, its review issues | `patches[subtask_id]`, `usage` | Read-only tool calls |
| `merge_patches` | code | `patches`, `plan` | `combined_patch`, `errors` | None (pure) |
| `run_tests` | code | `combined_patch` | `test_result` | Creates a fresh scratch copy, runs a container |
| `review` | LLM, no tools | `issue`, `plan`, `combined_patch`, `test_result` | `reviews` (append), `usage` | None |
| `coordinator` | code (router) | `reviews`, `iteration`, budget snapshot | `decision`, `iteration` | None |
| `approve_apply` | interrupt | `combined_patch`, risk flags | `approvals` | None before `interrupt()` |
| `apply` | code | approved hash, patch | `applied` | Git commit on a run branch. Idempotent: checks whether already applied |
| `report` | code | everything | `report_path` | Writes `runs/<run_id>/report.md` |

### Coordinator rules (deterministic)

Evaluated in order:

1. Budget exhausted (calls, tokens, time) -> `stop` with reason.
2. Reviewer verdict `pass` and tests green -> `approve_apply`.
3. Same set of review issues as the previous iteration -> `stop` ("no progress").
4. `iteration >= max_revisions` -> `stop`.
5. Otherwise -> `revise`, dispatching only the subtasks that have open issues.

The coordinator never asks a model what to do next. Model output is evidence; the routing function decides.

## 3. State vs runtime context

A key design rule: **state holds facts about this run that must survive a crash. Runtime context holds dependencies that are recreated at startup.**

| Belongs in state (checkpointed, serializable) | Belongs in runtime context (not checkpointed) |
| --- | --- |
| `run_id`, `issue`, `plan`, `patches`, `combined_patch`, `test_result`, `reviews`, `iteration`, `approvals`, `usage` totals, `errors`, `status` | Model clients, budget ledger, rate limiter, capability policy, MCP session, audit writer, settings |

Why: clients and sessions can't be serialized, and secrets must never be checkpointed. LangGraph supports this split directly with `context_schema` and `Runtime[Context]` in node signatures (see G04).

### State sketch (planned)

```python
# src/orchestrator_lab/graph/state.py (planned)
from typing import Annotated, TypedDict
from operator import add

from orchestrator_lab.domain import (
    Issue, Plan, Patch, TestResult, Review, Approval, Usage, RunError,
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
| `TestResult` | run_tests | `passed`, `failed`, `errors`, `duration_s`, `output_tail`, `timed_out` | Output truncated and secret-scanned |
| `Review` | reviewer | `verdict: "pass" \| "revise"`, `issues: list[ReviewIssue]` | `revise` requires at least one issue; each issue names a subtask and a file |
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

## 6. Directory structure (planned)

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
    tools/                      workspace.py (path jail), policy.py (capabilities),
                                mcp_server.py, mcp_client.py, untrusted.py (wrapping, limits)
    agents/                     planner.py, implementer.py, reviewer.py, tool_loop.py
      prompts/                  planner.md, implementer.md, reviewer.md (versioned)
    graph/                      state.py, context.py, routing.py, build.py
      nodes/                    intake.py, merge.py, run_tests.py, approval.py, apply.py, report.py
    sandbox/                    patch_validator.py, docker_runner.py
    observability/              logging.py (structlog), audit.py (hash chain), usage.py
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
  runs/                         git-ignored: workspaces, checkpoints.sqlite, audit logs, reports
```

## 7. Run lifecycle

1. `orchestrator run evals/tasks/add-discount.toml` creates `run_id`, copies the fixture repo into `runs/<run_id>/workspace` (allowlist copy: no `.env`, no `.git`), initialises a git repository there, and starts the graph with `thread_id = run_id`.
2. The graph runs until the first `interrupt()` (plan approval) and the CLI prints the plan and exits. State is in SQLite.
3. `orchestrator approve <run_id> --gate plan --yes` resumes with `Command(resume=...)`.
4. At `approve_apply`, the CLI shows the full diff, the test summary, the reviewer verdict and deterministic risk flags (files touched, tests modified, dependencies changed). Approval records the diff's SHA-256.
5. `apply` commits to branch `orchestrator/<run_id>` in the run's own repository copy. Nothing outside `runs/<run_id>` changes.
6. `report` writes `runs/<run_id>/report.md`. The audit log is `runs/<run_id>/audit.jsonl`.

`orchestrator resume <run_id>` continues any run from its last checkpoint, for example after a crash or a quota error.
