# 07: Implementation backlog

One item per session. Claude implements and tests; the owner reviews and decides (see `06-roadmap.md`).

As of 2026-12-29. Status legend: `todo`, `doing`, `done`. Later items are deliberately short and are refined when their stage starts. The first backlog is archived in `archive/07-backlog-v1.md`.

**Done, for every item:** the relevant tests, `ruff` and `pyright` pass; the key test fails when its control is removed; the learning document is written if the feature is substantial; `progress.md` is updated.

IDs start with `S` so that they are not confused with threat IDs (`T1` to `T17`) in `04`.

---

## Stage 1: Agent loop

### S1.1 The loop `done`
- **Build:** minimal project setup (pytest, ruff, pyright), a `ScriptedModel`, the loop (about 60 lines) with a minimal in-memory event log, the five tests below plus one for a model error, `docs/learning/01-agent-loop.md`.
- **Already decided (ADR-014):** turn-limit exhaustion returns a typed `stopped` result. An unknown tool returns an error to the model and executes nothing.
- **Tests:** a direct final answer is returned; a tool result reaches the next model call; an unknown tool runs nothing; a tool that raises does not crash the loop; a model that never finishes is stopped.
- **Own:** who controls each stop condition; why an unknown tool is an error message and not a crash.
- **Break:** remove the turn limit.

### S1.2 Output validation and event log `todo`
- **Build:** Pydantic validation of model output with one repair attempt, a second tool, a review of what the event log from S1.1 records.
- **Decide:** what the event log must never contain.
- **Own:** why model output is validated like user input.

---

## Stage 2: Trust boundaries

### S2.1 Threat model and safe file access `todo`
- **Build:** a one-page threat model for the system as it exists then; read-only file tools limited to a workspace; the malicious path corpus.
- **Decide:** check paths on each call, or look them up in a prebuilt index (ADR-012).
- **Tests:** the cases in `05` section 5, including a link that stays inside the workspace. Use Windows junctions, which need no special rights, so that link tests are not skipped.
- **Own:** why the link check comes before `resolve()`; what can still change between check and open.

### S2.2 Default-deny policy `todo`
- **Build:** `authorize(role, tool, args)`, with every decision logged.
- **Decide:** what each role may do.
- **Own:** permissions compared with prompts.

### S2.3 Injection tests `todo`
- **Build:** an obedient fake model, canary scanning over everything the run writes, several injection carriers.
- **Note:** `.gitignore` excludes `.env.*`, so a committed `.env.canary` would silently be missing from a clone. The tests create the canary at run time.
- **Break:** remove the policy check and watch the canary leak.

---

## Stage 3: Reliable calls and side effects

### S3.1 Timeouts and cancellation `todo`
- **Build:** async model calls with timeouts; cancelling one call and a group of calls cleanly.
- **Own:** what a timeout does and does not tell us.

### S3.2 Retries `todo`
- **Build:** retry with backoff and jitter in one layer; a fault-injecting fake and a fake clock.
- **Decide:** which failures are safe to retry.

### S3.3 Shared budget `todo`
- **Build:** a budget that reserves before a call and settles after it, shared by parallel calls.
- **Own:** why checking without reserving fails under concurrency.

### S3.4 Idempotent write tool `todo`
- **Build:** the first tool with a side effect, with an idempotency key.
- **Break:** lose the reply after the write succeeded, then retry. Exactly one effect must exist.

---

## Stage 4: Coordinator

### S4.1 Fixture repository and single-agent baseline `todo`
- **Build:** a small `targets/inventory_service/`, one task file, one agent that proposes a patch. Test results are scripted until Stage 6.

### S4.2 State and transitions `todo`
- **Build:** typed run state and a pure transition function following `01` section 2 (ADR-011).
- **Tests:** a table of transitions, including a passing change on the last budgeted call, reworded review issues, and an identical patch submitted twice.
- **Own:** why the coordinator is code; the order of its rules.

### S4.3 Planner, implementers and reviewer `todo`
- **Build:** the three roles with typed handoffs, parallel implementers, and typed failures from a worker.
- **Decide:** whether each role earns its place compared with S4.1.
- **Tests:** one worker fails mid-run; an implementer tries to influence the reviewer.

---

## Stage 5: Recovery and approval

### S5.1 Journal `todo`
- **Build:** a SQLite journal of completed steps.
- **Own:** what must be written before an action, and what after.

### S5.2 Resume `todo`
- **Build:** continue a run in a new process.
- **Break:** crash at every step boundary.

### S5.3 Approval `todo`
- **Build:** pause for a human; approval bound to the hash of the exact patch, usable once.
- **Decide:** what needs approval, and how long it stays valid.
- **Tests:** agent text cannot approve; a changed patch is refused; test results are shown as reported by the sandbox, not as proof (ADR-013).

### S5.4 Idempotent apply `todo`
- **Build:** apply the approved patch to a branch in the run's own copy.
- **Break:** crash after the effect but before the journal entry, then resume.

---

## Stage 6: Untrusted code

### S6.1 Patch validator `todo`
- **Build:** validation of paths, forbidden files, size and binary content; risk flags; apply to a scratch copy.
- **Decide:** which files a patch may never touch.

### S6.2 Docker runner `todo`
- **Before starting:** check that Docker Desktop runs comfortably on this machine.
- **Build:** a locked-down container with a pinned image; it fails closed when Docker is missing.
- **Tests:** network, host environment, infinite loop, process limit, read-only mount, and a forged passing result.
- **Own:** what the sandbox does not protect against.

---

## Stage 7: Evidence

### S7.1 Traces and replay `todo`
- **Build:** events correlated by run, step and call; recorded responses replayed by request hash, with a loud failure on a miss.

### S7.2 Provider adapter and evaluation runner `todo`
- **Before starting:** re-check the free-tier limits in `03`.
- **Build:** one free-tier adapter behind the `live` marker; golden tasks with hidden tests; deterministic metrics.
- **Verify:** tool calls survive a round trip through the provider's OpenAI-compatible endpoint (ADR-003). The key never appears in logs or recordings.
- **Decide:** what "good" means.

### S7.3 Comparison `todo`
- **Build:** repeated runs of the baseline and the multi-agent version on tasks not used for tuning; `docs/evaluation-results.md`.
- **Own:** what the results prove, and what they do not.

---

## Stage 8: LangGraph

### S8.1 Port the coordinator `todo`
- **Build:** the same coordinator in LangGraph, run against the same behaviour tests.

### S8.2 Interrupt, resume and compare `todo`
- **Build:** approval and resume in the LangGraph version, and a one-page comparison.
- **Decide:** when we would choose the framework.

---

## Optional extensions (not planned; pick at most one at a time)

| ID | Extension | Prerequisite |
| --- | --- | --- |
| O1 | GitHub issues, read-only, against a throwaway repository | Stage 5 |
| O2 | FastAPI wrapper: API keys, per-user isolation, rate limiting | Stage 5 |
| O3 | OpenTelemetry traces exported locally | S7.1 |
| O4 | Plan-critic agent, measured with the evaluation set | S7.3 |
| O5 | MCP over HTTP with OAuth 2.1 | O9 |
| O6 | Rebuild one agent with LangGraph prebuilt components | S8.1 |
| O7 | Second provider and fallback | S7.2 |
| O8 | Hash-chained audit log | S7.1 |
| O9 | Move the file tools behind our own MCP server process | S2.3 |
| O10 | Secret-pattern scanning of outputs, and `pip-audit` | Stage 6 |
