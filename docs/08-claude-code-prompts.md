# 08: Claude Code implementation prompts

This document has one focused prompt per backlog task. Copy a prompt into Claude Code, opened in this repository.

As of 2026-12-23. Prompts for Phases 0-3 are ready to use. Prompts for Phases 4-7 are drafts: refine them at the start of the phase, because earlier implementation will change details.

## How to use these prompts

- One prompt per session, one task per prompt. Don't combine tasks.
- `CLAUDE.md` already tells Claude Code to read the docs, respect `[YOU]` parts, explain decisions and run only relevant tests. The prompts repeat only what is task-specific.
- For a `[YOU]` part, either write it before sending the prompt (and ask for a review), or ask Claude Code to explain the approach first, then write it yourself.
- End every session with the closing prompt at the bottom.

## Prompt template (for tasks you add later)

```text
Task <ID>: <title>.
First read docs/progress.md, task <ID> in docs/07-backlog.md, and <guide>. Tell me what you read and summarise the task in 3 sentences.
Then explain the design: the key decision, one alternative, and why.
Implement only the [CC] parts. For the [YOU] parts: <"explain the approach and wait for my code" | "review my implementation in <file>">.
Add the tests from the acceptance criteria. Run only: <test selection>.
Afterwards, walk me through the important code and the Python concepts that appeared. Update docs/progress.md.
Do not start any other task.
```

---

## Phase 0

### P-T0.1 Project setup

```text
Task T0.1: project setup.
Read docs/progress.md, task T0.1 in docs/07-backlog.md, docs/setup.md and docs/02-technology-selection.md sections 3-5. Summarise what you will create.
uv is installed and `uv python install 3.13` has run (I will confirm). Create pyproject.toml with the dependencies listed in 02 (latest compatible versions; show me the versions you resolved), the src/ layout, .python-version, .env.example with placeholders only, pytest config with markers `sandbox` and `live` excluded by default, ruff config and pyright in standard mode. Add one trivial test.
Explain every section of pyproject.toml briefly, comparing with package.json where useful. Explain what uv.lock contains and why it is committed.
Run: uv sync, uv run pytest, uv run ruff check, uv run pyright.
Do not create any application code beyond __init__.py.
```

### P-T0.2 Fixture repository

```text
Task T0.2: fixture repository and first task file.
Read docs/progress.md, task T0.2 in docs/07-backlog.md, docs/01-architecture.md sections 6-7 and docs/05-testing-and-evaluation.md section 6.
Create targets/inventory_service/ as a small, readable pure-Python package (items, pricing, stock, reports) with its own tests, all passing. Leave a clear gap for an "add percentage discount" feature. Create evals/tasks/add-discount.toml with an issue text and hidden tests, and show that the hidden tests fail on the unmodified fixture. Create the canary file described in the task.
Keep the fixture small (under 300 lines of code in total). I will write fix-negative-stock.toml myself; afterwards, review it.
Run only the fixture's tests and the hidden-test check.
```

---

## Phase 1

### P-T1.1 Domain contracts

```text
Task T1.1: domain contracts.
Read docs/progress.md, T1.1 in the backlog, and guides/G02-model-layer-and-providers.md sections "Concepts" and "Code examples".
I will write ModelRequest, ModelResponse, ToolCall and Usage myself in src/orchestrator_lab/domain/. First, explain what fields the OpenAI-compatible chat format needs for tool calling (assistant message with tool_calls, tool message with tool_call_id) and how Usage.combine will be used as a LangGraph reducer later. Then wait for my code.
After I share it: review it, write the remaining message types and validation tests ([CC]). Run only tests/unit/test_domain*.py.
```

### P-T1.2 ModelClient Protocol and FakeModel

```text
Task T1.2: ModelClient Protocol and FakeModel.
Read docs/progress.md, T1.2 in the backlog and G02.
Explain typing.Protocol versus an abstract base class and versus a TypeScript interface, in a few sentences. I will write the Protocol and the FakeModel core; review my version in src/orchestrator_lab/models/.
Then add helper builders (tool_call, final_json, text) and tests: scripted order, recorded requests, a loud failure when the script runs out. Run only the model tests.
```

### P-T1.3 Budgets and GuardedModel

```text
Task T1.3: budgets and the guarded model.
Read docs/progress.md, T1.3 in the backlog, docs/03-providers-and-cost-control.md section 4, and G02 "Budgets".
I will write BudgetLedger and the order of operations in GuardedModel (check budget -> rate limit -> call -> record usage -> audit). Before I start, explain why the ledger belongs in runtime context rather than graph state, and what changes when parallel branches share one ledger (asyncio and locks).
Then implement the typed errors, the audit event model (prompt hash, model, tokens, no prompt text) and the tests from the acceptance criteria, including a never-ending fake halted by the call budget. Run only these tests.
```

### P-T1.4 First live provider with retries

```text
Task T1.4: Gemini via the OpenAI-compatible client, with retries.
Read docs/progress.md, T1.4 in the backlog, docs/03 (all) and G02 "Retries".
I have created a Google Cloud project without billing and put GEMINI_API_KEY in .env, and I will tell you the model id from AI Studio.
First explain retryable vs non-retryable errors, backoff with jitter and Retry-After. I will write the retry policy; review it.
Then implement OpenAICompatModel (SDK retries disabled, timeout set), settings with SecretStr, the recorder (writes to recordings/, strips headers), the daily live-call ledger, and retry tests with a fake HTTP layer. Add a test with a canary key proving the key never appears in logs, reprs or recordings.
Verify whether tool calls round-trip correctly through Gemini's compatibility endpoint; report what you found and propose a decision-log entry if it fails.
Do not run the live test; I will run `uv run pytest -m live -k gemini` myself.
```

### P-T1.5 Second provider and ReplayModel

```text
Task T1.5: Groq by configuration, plus ReplayModel.
Read docs/progress.md, T1.5 in the backlog and docs/03 section 3.
I will write the loading of config/models.toml into typed settings and the role -> client factory. Explain how you would structure it (tomllib + Pydantic), then review my code.
Implement ReplayModel (lookup by role, task id and request hash; loud failure on a miss), a script to promote a sanitized recording into evals/cassettes/, and tests including offline replay of the T1.4 cassette.
Do not run live tests.
```

### P-Review (use at the end of every phase)

```text
Phase <N> review. Don't write code.
Read docs/progress.md, the guide for this phase, and the code written in this phase.
1. Ask me the guide's review questions one at a time; wait for my answer; correct me briefly.
2. Ask me 3 interview questions from the guide, playing the interviewer, with one follow-up each.
3. Check whether docs/04-security-and-threat-model.md status and docs/01-architecture.md still match the code; list the differences.
4. Mark the guide as "verified against code" if its examples now match the code, otherwise list the needed updates.
```

---

## Phase 2

### P-T2.1 Path jail

```text
Task T2.1: workspace and path jail.
Read docs/progress.md, T2.1 in the backlog, G03 sections "Concepts" and "Common mistakes", and T4 in docs/04.
I will write resolve_in_workspace(root, user_path). Before that, explain: why a string prefix check fails, what Path.resolve() does with symlinks and junctions on Windows, and how to reject absolute paths, drive letters, UNC and \\?\ prefixes.
Then write the malicious path corpus (about 40 cases, parametrized), the allowlist copy function for workspaces, and tests. Mark any case that only applies to POSIX. Run only tests/unit/test_workspace.py and tests/security/test_path_jail*.py.
```

### P-T2.2 Capability policy

```text
Task T2.2: capability policy.
Read docs/progress.md, T2.2 in the backlog, G03 "Capability policy" and docs/04 section 7.
I will write authorize(role, tool_name, args) -> Decision and the policy table. Explain first how argument constraints (for example, path within the root) combine with the role allowlist, and compare it with requireAuth -> requireAdmin -> ownership in a typical Express app.
Then add decision audit events and tests per role (planner, implementer, reviewer, unknown). Run only the policy tests.
```

### P-T2.3 Tool loop

```text
Task T2.3: tool loop with in-process tools.
Read docs/progress.md, T2.3 in the backlog, G03 "Tool loop" and "Untrusted output", and G02 "Tool calling on the wire".
I will write the loop. First, show me a sequence diagram of one loop turn and list the stop conditions; wait for my code.
Then implement list_files, read_file and search (using the T2.1 jail and T2.2 policy), untrusted-output wrapping and truncation, and the tests from the acceptance criteria, including test_injected_issue_cannot_read_outside_workspace. Run only those tests.
```

### P-T2.4 MCP server

```text
Task T2.4: move the tools behind our own MCP server.
Read docs/progress.md, T2.4 in the backlog, G03 "MCP", and the README of the installed mcp 2.x SDK (check the current server class and stdio client API; tell me what you found).
I will write the server-side checks. Explain how the server receives its workspace root and why the server must enforce the jail independently.
Implement the server, the client adapter used by the tool loop, and an integration test that starts the server as a subprocess with a minimal environment (no API keys). Re-run the T2.3 tests against MCP-backed tools.
```

---

## Phase 3

### P-T3.1 State and empty graph

```text
Task T3.1: state, runtime context and the stub graph.
Read docs/progress.md, T3.1 in the backlog, docs/01 sections 2-3 and G04 "State and reducers".
I will write OrchestratorState and Context. Explain first: TypedDict vs Pydantic for LangGraph state and why we chose TypedDict; how reducers work in a super-step; how context_schema and Runtime pass dependencies to nodes.
Then create stub nodes following the graph in docs/01, the builder, and tests: the stub graph runs START to END with InMemorySaver, and parallel writes to `patches` merge.
```

### P-T3.2 Planner

```text
Task T3.2: planner node and plan validation.
Read docs/progress.md, T3.2 in the backlog, G04 "Conditional routing", and docs/01 section 4.
I will write the Plan/Subtask validation and the check_plan router. Review them.
Write agents/prompts/planner.md (versioned, with the untrusted-data rules from G08), the planner node using the tool loop, and fake-model tests: valid plan, invalid plan then retry with errors fed back, invalid twice then report.
```

### P-T3.3 Coordinator and revision loop

```text
Task T3.3: reviewer, coordinator and the revision loop.
Read docs/progress.md, T3.3 in the backlog, docs/01 "Coordinator rules" and G04.
I will write route_after_review. Review it against the five rules.
Implement the reviewer node (no tools; input: plan, diff, test summary only), a simple sequential implementer node, a stub run_tests node, table-driven routing tests, and the end-to-end fake scenarios listed in the acceptance criteria, including test_reviewer_does_not_receive_rationale.
```

### P-T3.4 Parallel implementers

```text
Task T3.4: parallel implementers with Send.
Read docs/progress.md, T3.4 in the backlog and G04 "Fan-out and fan-in".
I will write the dispatch function (Send per open subtask) and the conflict rule in merge_patches.
Make the implementer node parallel-safe (shared rate limiter and ledger from the context), add the diff parsing helper and the tests in the acceptance criteria. Explain what happens to the super-step if one branch raises.
```

### P-T3.5 Report

```text
Task T3.5: deterministic report.
Read docs/progress.md and T3.5 in the backlog. I will give you the list of mandatory report sections.
Implement the renderer from state plus audit events and snapshot tests for successful, stopped and failed runs. No LLM involvement.
After this task, run the full default test suite once (milestone v0.1) and update docs/01 if anything diverged.
```

---

## Phases 4-7 (drafts: refine at the start of each phase)

### P-T4.1 Patch validator

```text
Task T4.1. Read progress, T4.1 and G05. I write the validation rules; review them. Implement scratch-copy apply with `git apply --check` then `git apply` via argument lists (no shell), and the tests including test_conftest_injection_blocked. Prove the run workspace is unchanged.
```

### P-T4.2 Docker sandbox

```text
Task T4.2. Read progress, T4.2, G05 and docs/04 T5. I write the docker run flag list with a one-line justification each; review it critically. Implement sandbox/Dockerfile (base image pinned by digest, pytest pinned, non-root), the runner (timeout, truncation, parsing, fail closed without Docker) and the -m sandbox tests. Run `uv run pytest -m sandbox` only.
```

### P-T4.3 Tests in the graph

```text
Task T4.3. Read progress, T4.3, G05. I write the TestResult -> review input conversion. Wire run_tests into the graph with a fake runner for default tests and the real runner behind -m sandbox. Test: fail -> revise -> pass -> approval gate.
```

### P-T5.1 Checkpoints and resume

```text
Task T5.1. Read progress, T5.1, G06 "Checkpoints". I design the crash test; review it. Implement AsyncSqliteSaver wiring, the resume command and the crash/resume test proving the planner is not re-called.
```

### P-T5.2 Approval gates

```text
Task T5.2. Read progress, T5.2, G06 "interrupt()" and the LangGraph interrupts docs for the installed version (result shape and the version parameter). I write apply's idempotency and hash check. Implement interrupt payloads, the approve CLI with the deterministic risk summary, and the tests in the acceptance criteria.
```

### P-T5.3 Failure handling

```text
Task T5.3. Read progress, T5.3, G06 "Failure handling", docs/03 section 4. I write the error -> outcome table. Implement the fallback (once), the paused_quota status, the partial report and a RetryPolicy on the sandbox node only. Test quota exhaustion at call N and resume.
```

### P-T6.1 to P-T7.3

Use the template. Each task in the backlog states the `[YOU]` and `[CC]` parts and the acceptance criteria. Always include: "Read progress, the task, and G07/G08 first."

---

## Closing prompt (end of every session)

```text
We are stopping here. Update docs/progress.md: done (task ID + one line), where I stopped, next concrete step, open questions I raised today. Suggest a commit message naming the task. Don't commit unless I say so.
```
