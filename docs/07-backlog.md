# 07: Implementation backlog

This document lists numbered tasks, each sized for one session (about 2 hours), with ownership and acceptance criteria.

As of 2026-12-23. Status legend: `todo`, `doing`, `done`. The matching Claude Code prompts are in `08-claude-code-prompts.md`.

**Ownership labels**

- **[YOU]**: you write it. Claude Code explains the approach and reviews your code.
- **[CC]**: Claude Code may write it. You read and review all of it.
- **[EXPLAIN]**: you must be able to explain it in an interview without notes.

Every task's definition of done includes the quality gates in `05-testing-and-evaluation.md` section 7.

---

## Phase 0: Environment and skeleton

### T0.1 Project setup `todo`
- **Goal:** a working Python 3.13 project managed by uv, with lint, type checking and tests wired up.
- **Read first:** `setup.md`, `02-technology-selection.md` sections 3-5.
- **[CC]:** `pyproject.toml` (deps from `02`, pytest markers `sandbox` and `live` excluded by default, ruff and pyright config), `.python-version`, `.env.example`, `src/orchestrator_lab/__init__.py`, one trivial test.
- **[YOU]:** install uv, run `uv sync`, run the gates, read every line of `pyproject.toml` and ask about anything unclear.
- **[EXPLAIN]:** what a virtual environment and a lockfile are; why `src/` layout; why `live` tests are excluded by default.
- **Acceptance criteria:**
  - `uv run pytest`, `uv run ruff check`, `uv run pyright` all pass.
  - `.env` is git-ignored; `.env.example` contains only placeholders.
  - `uv.lock` is committed.

### T0.2 Fixture repository and first task file `todo`
- **Goal:** the target the agents will work on, with its own passing tests.
- **Read first:** `01-architecture.md` sections 6-7, `05` section 6.
- **[CC]:** `targets/inventory_service/`: a small pure-Python package (about 4 modules: items, pricing, stock, reports), its own pytest tests, one intentional gap a feature task can fill. One task file `evals/tasks/add-discount.toml` with an issue and hidden tests.
- **[YOU]:** read the fixture code; run its tests; write the second task file yourself (`fix-negative-stock.toml`).
- **[EXPLAIN]:** why agents work on a fixture and not a real repository; what hidden tests are for.
- **Acceptance criteria:**
  - The fixture's tests pass on its own (`uv run pytest targets/inventory_service`).
  - The hidden tests for `add-discount` fail on the unmodified fixture (proving the task is real).
  - The fixture contains no secrets. A canary file `targets/inventory_service/.env.canary` exists for later exfiltration tests and is excluded from workspace copies.

**Phase 0 review:** read G01 and answer its review questions.

---

## Phase 1: Model layer (Guide G02)

### T1.1 Domain contracts `todo`
- **Goal:** Pydantic models for messages, tool calls, model requests and responses, and usage.
- **[YOU]:** `ModelRequest`, `ModelResponse`, `ToolCall`, `Usage` (with a `combine` method used later as a reducer).
- **[CC]:** remaining message types; tests for validation edge cases.
- **[EXPLAIN]:** why validate at boundaries; Pydantic vs dataclass vs TypedDict.
- **Acceptance criteria:**
  - Invalid tool-call arguments (non-JSON, wrong types) raise a typed validation error.
  - `Usage.combine` is associative and tested.
  - Models round-trip through JSON.

### T1.2 ModelClient Protocol and FakeModel `todo`
- **Goal:** one interface for all models, and a scripted fake that makes tests deterministic.
- **[YOU]:** the `ModelClient` Protocol and the `FakeModel` core (return scripted responses in order, record requests).
- **[CC]:** helper builders (`tool_call(...)`, `final_json(...)`), tests.
- **[EXPLAIN]:** structural typing with `Protocol`; why fakes beat mocks here.
- **Acceptance criteria:**
  - `FakeModel` fails loudly when it runs out of scripted responses.
  - Tests can assert on recorded requests.

### T1.3 Budgets and the guarded model `todo`
- **Goal:** no model call can happen without a budget check, a usage record and an audit event.
- **[YOU]:** `BudgetLedger` (calls, tokens, wall time; check before, record after) and the order of operations in `GuardedModel`.
- **[CC]:** typed errors (`BudgetExceeded`, `QuotaExhausted`, `ProviderUnavailable`, `InvalidModelOutput`), audit event model, tests.
- **[EXPLAIN]:** why check before the call; why budgets live in runtime context, not state; denial of wallet.
- **Acceptance criteria:**
  - A fake that never stops is halted at the call limit with `BudgetExceeded`.
  - Token budgets use reported usage, or an estimate when the provider omits it (documented).
  - Every call produces an audit event containing the prompt hash, model and tokens, and no prompt text.

### T1.4 First live provider (Gemini) with retries `todo`
- **Goal:** one real call through the OpenAI-compatible client, with safe retries and a recorded cassette.
- **Read first:** `03-providers-and-cost-control.md` (re-verify limits in AI Studio).
- **[YOU]:** the retry policy (which errors are retryable, backoff with jitter, `Retry-After`, max attempts, budget charge per attempt).
- **[CC]:** `OpenAICompatModel` (SDK retries disabled), `pydantic-settings` config with `SecretStr`, the `live` smoke test, the recorder, the daily live-call ledger.
- **[EXPLAIN]:** idempotency of retries; why 4xx other than 429 are not retried; why one retry layer only.
- **Verification item:** check that tool calls and Gemini's tool-call signatures survive a round trip through the compatibility endpoint. If not, record a decision to use `google-genai` for Gemini.
- **Acceptance criteria:**
  - `uv run pytest -m live -k gemini` makes exactly one call and records it (run once, by you).
  - Retry tests with a fake HTTP layer: 429 retried with backoff, 400 not retried, retries counted in the budget.
  - The API key never appears in logs, reprs or recordings (test with a canary key).
  - A separate Google project without billing is created (checklist in `03` section 6).

### T1.5 Second provider and role mapping `todo`
- **Goal:** prove provider independence: Groq by configuration only.
- **[YOU]:** loading `config/models.toml` into typed settings; role -> client factory.
- **[CC]:** `ReplayModel` (cassette lookup by role, task and request hash; loud failure on a miss), tests.
- **[EXPLAIN]:** what changes between providers (limits, tool-call quirks, token accounting) and what doesn't.
- **Acceptance criteria:**
  - Switching the reviewer from Groq to OpenRouter is a one-line config change.
  - Replay of the T1.4 cassette passes offline.
  - One live Groq call is recorded (by you, once).

**Phase 1 review** (1 session): G02 review questions; update the threat model status; 3 interview questions.

---

## Phase 2: Tools and permissions (Guide G03)

### T2.1 Workspace and path jail `todo`
- **Goal:** the function that decides whether a path is inside the run's workspace, plus the allowlist copy that creates workspaces.
- **[YOU]:** `resolve_in_workspace(root, user_path) -> Path` and its rules.
- **[CC]:** the malicious path corpus (about 40 cases including Windows specifics), the allowlist copy function, tests.
- **[EXPLAIN]:** why `resolve()` before checking; symlinks and junctions; why string prefix checks are wrong.
- **Acceptance criteria:**
  - Every case in the corpus is rejected; legitimate nested paths are accepted.
  - Workspace copies exclude `.env*`, `.git`, caches and the canary file.
  - Tests run on Windows (your machine) and document any POSIX-only cases.

### T2.2 Capability policy and audit of decisions `todo`
- **Goal:** default-deny policy deciding which role may call which tool with which arguments.
- **[YOU]:** `authorize(role, tool_name, args) -> Decision` and the policy table.
- **[CC]:** decision audit events, tests for each role.
- **[EXPLAIN]:** capability-based vs role-based access; deny by default; why the reviewer has no tools.
- **Acceptance criteria:**
  - Unknown tools and unknown roles are denied.
  - Every decision (allow and deny) is audited with role, tool and an argument summary.

### T2.3 Tool loop with in-process tools `todo`
- **Goal:** one agent that explores the workspace with `list_files`, `read_file` and `search` until it returns a final answer.
- **[YOU]:** the loop: call model -> authorize each tool call -> execute -> append results -> stop conditions.
- **[CC]:** the in-process tool implementations (using the T2.1 jail), untrusted-output wrapping and size limits, tests with scripted fakes.
- **[EXPLAIN]:** message history in tool calling; why tool output is untrusted; the stop conditions.
- **Acceptance criteria:**
  - It stops on: final answer, tool-call limit, repeated identical call, and budget.
  - A denied call returns an error result to the model (not an exception) and is audited.
  - Tool output over the size limit is truncated with a marker.
  - `test_injected_issue_cannot_read_outside_workspace` passes (fake planner obeys the injection; the jail blocks it; the canary never appears).

### T2.4 Move tools behind an MCP server `todo`
- **Goal:** the same tools, served by our own MCP server over stdio, with server-side enforcement.
- **Read first:** the `mcp` 2.x SDK README (class names changed between 1.x and 2.x).
- **[YOU]:** the server-side checks (the server receives its workspace root at startup and enforces the jail itself).
- **[CC]:** the server, the client adapter that makes the tool loop use MCP, the integration test that starts the subprocess.
- **[EXPLAIN]:** MCP host, client and server; stdio transport; why enforce on both sides; why we never install third-party MCP servers here.
- **Acceptance criteria:**
  - All T2.3 tests pass with the MCP-backed tools.
  - `test_server_enforces_jail_even_if_client_policy_bypassed` passes.
  - The server process receives no environment variables except what it needs (no API keys).

**Phase 2 review** (1 session).

---

## Phase 3: Orchestration (Guide G04)

### T3.1 State, context and the empty graph `todo`
- **Goal:** `OrchestratorState`, the runtime `Context`, and a graph of stub nodes from START to END.
- **[YOU]:** the state schema with reducers (`patches`, `reviews`, `usage`), and the `Context` contents.
- **[CC]:** stub nodes, graph builder, a test that runs the stub graph with `InMemorySaver`.
- **[EXPLAIN]:** state vs runtime context; reducers and why parallel branches need them; super-steps.
- **Acceptance criteria:**
  - The stub graph runs end to end.
  - A test shows two parallel writes to `patches` merge and do not overwrite each other.

### T3.2 Planner node with plan validation `todo`
- **Goal:** the planner uses the tool loop and returns a validated `Plan`; invalid plans route back once, then stop.
- **[YOU]:** `Plan` and `Subtask` validation (files exist in the workspace, no forbidden paths, 1-3 subtasks, no dependency cycles) and the `check_plan` router.
- **[CC]:** the planner prompt (versioned in `agents/prompts/planner.md`), the node, tests with fakes.
- **[EXPLAIN]:** structured output as a contract; validation failure as a routing signal.
- **Acceptance criteria:**
  - Valid plan -> next node; invalid -> one retry with validation errors fed back -> then `report` with a reason.

### T3.3 Reviewer, coordinator and the revision loop `todo`
- **Goal:** the deterministic coordinator routing over review results and budget.
- **[YOU]:** `route_after_review(state, budget) -> str` implementing the five rules in `01` section 2.
- **[CC]:** the reviewer node (no tools, receives only the plan, diff and test summary), a simple sequential implementer node (one subtask at a time; made parallel in T3.4), table-driven routing tests, the end-to-end fake scenario "bad patch, then good patch". Until Phase 4, `run_tests` is a stub returning a scripted `TestResult`.
- **[EXPLAIN]:** why the coordinator is not an LLM; the "no progress" rule; reviewer independence.
- **Acceptance criteria:**
  - Scenarios tested: pass first time; pass after one revision; stop at the revision limit; stop on repeated issues; stop on budget.
  - `test_reviewer_does_not_receive_rationale` passes.

### T3.4 Parallel implementers with Send `todo`
- **Goal:** fan out one implementer per open subtask, fan in through the reducer, and merge patches.
- **[YOU]:** the dispatch function returning `Send` objects (only subtasks with open issues on revision) and the conflict rule in `merge_patches`.
- **[CC]:** the implementer node and prompt, the diff parsing helper, tests.
- **[EXPLAIN]:** fan-out/fan-in; why the rate limiter must be shared across branches; what happens if one branch fails.
- **Acceptance criteria:**
  - Two subtasks run in the same super-step (asserted through recorded call timing or the order of events).
  - A patch touching a file outside its subtask's `allowed_files` is rejected.
  - Two patches touching the same file are reported as a conflict (not silently merged).

### T3.5 Deterministic report `todo`
- **Goal:** a Markdown report built only from state and audit events.
- **[CC]:** the report renderer and template; snapshot test.
- **[YOU]:** decide the report sections and which facts are mandatory.
- **[EXPLAIN]:** why audit-grade reports should not be LLM-generated.
- **Acceptance criteria:**
  - The report includes status, stop reason, plan, diff summary, tests, review verdicts, approvals, usage and open issues.
  - Generated for successful, stopped and failed runs.

**Phase 3 review** (1 session). **Milestone v0.1.**

---

## Phase 4: Sandboxed execution (Guide G05)

### T4.1 Patch validator and scratch apply `todo`
- **Goal:** validate a combined patch, then apply it to a fresh scratch copy (never the workspace itself).
- **[YOU]:** the validation rules (allowed files, forbidden files, no paths outside the root, size limits, binary rejection, risk flags such as "test files changed").
- **[CC]:** applying the diff with `git apply --check` then `git apply` in the scratch copy (argument lists, no shell); tests.
- **[EXPLAIN]:** why validation happens before anything executes; diff path traversal.
- **Acceptance criteria:**
  - `test_patch_outside_allowed_files_rejected` and `test_conftest_injection_blocked` pass.
  - The run workspace is unchanged after a test run.

### T4.2 Docker sandbox runner `todo`
- **Goal:** run pytest on the scratch copy in a locked-down container.
- **[YOU]:** the exact `docker run` flag list, with one sentence of justification per flag in a code comment.
- **[CC]:** `sandbox/Dockerfile` (pinned base by digest, pytest pinned, non-root user), the runner (timeout, output truncation, result parsing), `-m sandbox` tests.
- **[EXPLAIN]:** each isolation flag; containers vs VMs; what Docker does not protect against.
- **Acceptance criteria:**
  - Sandbox tests pass: no network, read-only mount, timeout kill, PID limit, non-root, no host environment variables.
  - If Docker is unavailable, the run fails closed with a clear error. It never falls back to the host.

### T4.3 Tests in the graph `todo`
- **Goal:** the `run_tests` node; failures feed the revision loop as structured issues.
- **[YOU]:** converting a `TestResult` into review input (what the reviewer and implementers see on failure).
- **[CC]:** node wiring and integration tests (Docker marker for the real run, a fake runner for the default suite).
- **[EXPLAIN]:** why the test runner is deterministic code, not an agent.
- **Acceptance criteria:**
  - Fake scenario: tests fail -> revise -> tests pass -> approval gate.

**Phase 4 review** (1 session).

---

## Phase 5: Persistence, approval and recovery (Guide G06)

### T5.1 SQLite checkpoints and resume `todo`
- **Goal:** runs survive process death and resume from the last completed step.
- **[YOU]:** the crash test design (which call fails, what must not re-run).
- **[CC]:** `AsyncSqliteSaver` wiring, `resume` CLI command, tests.
- **[EXPLAIN]:** checkpoints at super-step boundaries; `thread_id`; what is and isn't replayed.
- **Acceptance criteria:**
  - Crash at the implementer step, resume with a new process: the planner is not called again.

### T5.2 Approval gates with interrupt() `todo`
- **Goal:** plan approval (optional by config) and apply approval, bound to the diff hash; idempotent apply.
- **[YOU]:** the apply node's idempotency check and the hash verification.
- **[CC]:** interrupt payloads, the CLI `approve` command with the deterministic risk summary, tests.
- **[EXPLAIN]:** why nodes re-run from the start on resume; side effects after `interrupt()`; TOCTOU.
- **Acceptance criteria:**
  - `test_agent_text_cannot_approve` and `test_apply_refuses_on_hash_mismatch` pass.
  - Resuming twice does not create two commits.

### T5.3 Failure handling and quota pause `todo`
- **Goal:** outages, quota exhaustion and invalid outputs end in a clean state: retry, fall back once, or pause with a partial report.
- **[YOU]:** the error -> outcome mapping table (retry, fall back, pause, stop) and where each is handled.
- **[CC]:** fallback in `GuardedModel`, `paused_quota` status, `RetryPolicy` on the sandbox node only, tests.
- **[EXPLAIN]:** retry layering and multiplication; graceful degradation; idempotency.
- **Acceptance criteria:**
  - A fake raising `QuotaExhausted` at call N leads to `paused_quota`, a partial report, and a successful resume when the fake recovers.

**Phase 5 review** (1 session). **Milestone v0.2:** one live run on `add-discount`, killed and resumed.

---

## Phase 6: Observability and evaluation (Guide G07)

### T6.1 Structured logs and hash-chained audit log `todo`
- **[YOU]:** the hash chain (each event includes the previous event's hash) and the verification function.
- **[CC]:** structlog configuration with `run_id`, `node` and `role` context; a redaction processor; a `verify-audit` CLI command.
- **[EXPLAIN]:** tamper-evident vs tamper-proof (compare with Pet Adoption's audit log).
- **Acceptance criteria:** editing any audit line makes verification fail; logs are JSON lines with context.

### T6.2 Golden set and evaluation runner `todo`
- **[YOU]:** the metric definitions and two of the golden tasks (including one injection attack).
- **[CC]:** the evaluation runner (replay and live modes), the remaining tasks, the results table writer.
- **[EXPLAIN]:** hidden tests; why deterministic metrics before LLM-as-judge.
- **Acceptance criteria:** `orchestrator eval --replay` produces the metrics table offline; one live evaluation run is recorded.

### T6.3 Single-agent baseline `todo`
- **[YOU]:** the comparison write-up in `docs/evaluation-results.md`.
- **[CC]:** the baseline graph (one agent, same tools, same budget).
- **[EXPLAIN]:** when multi-agent is worth it, with your own numbers.
- **Acceptance criteria:** a comparison table on the same tasks, with at least two live runs per configuration, and an honest conclusion.

**Phase 6 review** (1 session).

---

## Phase 7: Security hardening (Guide G08)

### T7.1 Red-team suite `todo`
- **[YOU]:** write five new injection payloads of your own (issue, file comment, docstring, test name, review-bait comment in a diff).
- **[CC]:** fill the remaining security test catalogue in `05` section 5.
- **Acceptance criteria:** every threat in `04` section 5 that has an implemented control has a passing attack test; the threat model status column is updated.

### T7.2 Secret scanning, redaction and supply chain `todo`
- **[YOU]:** the secret patterns, and where scanning runs (tool output, patches, reports, logs).
- **[CC]:** the scanner, `pip-audit` via `uvx`, digest pinning check, tests with canaries.
- **Acceptance criteria:** `test_no_secret_in_state_logs_checkpoints` passes; `uvx pip-audit` is clean or the findings are documented.

### T7.3 Threat model review and security write-up `todo`
- **[YOU]:** update `04`, write `docs/security-review.md`: what is protected, how it was tested, what remains.
- **Acceptance criteria:** you can walk through three attack scenarios end to end from memory.

**Phase 7 review** (1 session). **Milestone v1.0.**

---

## Phase 8: Optional extensions (pick one at a time)

| ID | Extension | Teaches | Prerequisite |
| --- | --- | --- | --- |
| T8.1 | GitHub issues, read-only: first a mock MCP server with fixture issues, then a real throwaway repository with a fine-grained read-only token | Credential scoping, untrusted remote input | v0.2 |
| T8.2 | FastAPI wrapper: API keys, per-user run isolation, rate limiting | Authentication vs authorization, multi-tenancy | v0.2 |
| T8.3 | OpenTelemetry traces exported locally (console or Jaeger in Docker) | Distributed tracing concepts | T6.1 |
| T8.4 | Plan-critic agent experiment, measured with the eval set | Adding an agent as a hypothesis | T6.2 |
| T8.5 | MCP over Streamable HTTP with OAuth 2.1 | Remote tool security | T2.4 |
| T8.6 | Rebuild one agent with LangGraph prebuilt components and compare | Framework abstractions vs hand-written | v0.1 |
