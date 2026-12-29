# G06: Persistence, human-in-the-loop and recovery

> **Archived 2026-12-29.** Reference only; the current plan is in `docs/06-roadmap.md`. See `docs/archive/README.md`.

This guide covers how a run survives crashes and pauses, how human approval works without opening security holes, and how failures end in a clean, resumable state.

As of 2026-12-23 (LangGraph 1.3.6, langgraph-checkpoint-sqlite 3.2.0). Status: planned. Related tasks: T5.1-T5.3. See also: G04, `03` section 4.

## Learning objectives

- Explain checkpoints, threads and durable execution, and what exactly is replayed on resume.
- Use `interrupt()` and `Command(resume=...)` correctly, including the re-execution rule.
- Make side effects idempotent, and bind approvals to exact artifacts (TOCTOU).
- Map each failure type to an outcome: retry, fall back, pause or stop.

## Prerequisites

- Course Week 4 Day 3 (checkpointing with SQLite).
- Phases 3-4 done.

## Concepts

### 1. Checkpoints and threads

With a checkpointer, LangGraph saves the state after every super-step, keyed by `thread_id` (we use `run_id`). On `ainvoke(None, config)` or `Command(resume=...)` with the same thread, execution continues from the last checkpoint. With parallel branches, writes from nodes that finished are saved as **pending writes**, so a resume re-runs only the unfinished ones.

**What is replayed:** nodes that had not completed when the process stopped. Their code runs again from the start. Therefore every node must be safe to run again: **idempotent side effects**.

### 2. Durable execution in general

Workflow engines (Temporal, DBOS, AWS Step Functions) share the same core idea: persist progress at step boundaries, replay deterministically, and require steps with side effects to be idempotent or recorded. LangGraph checkpoints are a lightweight form of this. The concepts transfer; the guarantees differ (Temporal records each activity result; LangGraph records per super-step).

### 3. `interrupt()` and its sharp edges

```python
from langgraph.types import interrupt, Command

async def approve_apply(state: OrchestratorState, runtime: Runtime[Context]) -> dict:
    summary = risk_summary(state)                      # pure, safe to recompute
    decision = interrupt({                            # pauses; value shown to the CLI
        "gate": "apply",
        "diff_sha256": sha256(state["combined_patch"].diff),
        "summary": summary,
    })
    return {"approvals": [Approval.from_resume(decision, gate="apply")]}

# CLI, later, possibly another process:
await graph.ainvoke(Command(resume={"decision": "approve", "approver": user,
                                    "diff_sha256": shown_hash}), config, context=ctx)
```

Rules (from the official docs, verified 2026-12-23):

- On resume, **the whole node re-runs from the start**; `interrupt()` then returns the resume value. Code before `interrupt()` must be idempotent. Put side effects after it or, better, in a separate node.
- Don't wrap `interrupt()` in a bare `try/except Exception`: it works by raising a special exception.
- Don't call `interrupt()` conditionally or in loops within a node. Matching resume values is index-based.
- Pass only JSON-serializable values.
- A checkpointer and a `thread_id` are required.
- Static `interrupt_before` / `interrupt_after` are for debugging, not approvals.
- The result shape of `invoke` with interrupts depends on the `version` parameter in recent releases. Check the docs for the installed version in T5.2.

### 4. Approvals that can't be forged or reused

- **Only the human can approve.** The approval value comes from `Command(resume=...)`, sent by the CLI. No node and no model output can produce it. A model writing "APPROVED" in its text changes nothing (T9).
- **Bind to the artifact.** The approval stores the SHA-256 of the diff that was displayed. `apply` recomputes the hash of what it is about to apply and refuses on mismatch (T14, time-of-check to time-of-use).
- **Show facts, not persuasion.** The CLI shows files changed, line counts, test results, risk flags and the full diff first; model-written summaries are labelled (T11).
- **Record the approver** and the time in state and the audit log.

### 5. Idempotent side effects

`apply` commits to branch `orchestrator/<run_id>` in the run's repository copy:

```text
if branch exists and its tip commit message contains diff_sha256: return already_applied
else: create branch, apply, commit with diff_sha256 in the message
```

This makes "resume twice" and "crash after commit, before checkpoint" both safe. The general pattern: **derive an idempotency key from the input, and check for it before acting.**

### 6. Failure handling map

| Failure | Where handled | Outcome |
| --- | --- | --- |
| 429 per-minute / 5xx / timeout | `GuardedModel` retry | Retry (bounded, budgeted) |
| Daily quota exhausted | `GuardedModel` | Fall back once to the configured provider; if none is left, `paused_quota` |
| Invalid structured output | Agent node | One corrective retry, then typed failure -> coordinator |
| Budget exhausted | Ledger -> coordinator | `stopped_budget` + partial report |
| Docker unavailable / sandbox infra error | `run_tests` with `RetryPolicy(max_attempts=2)` | Then `failed_infra` + report (never a host fallback) |
| Test failures | Normal result | Revision loop |
| Process crash | Checkpointer | `resume` continues |
| Human rejects | Gate | `rejected` + report |

**Retry layering:** model errors are retried only in `GuardedModel`. The node-level `RetryPolicy` is used only for the sandbox node's infrastructure errors. Never both for the same error.

**Graceful degradation:** every terminal status produces a report saying what finished, what didn't, why, and how to resume.

## Architecture

```mermaid
stateDiagram-v2
  [*] --> running
  running --> awaiting_plan_approval: interrupt
  awaiting_plan_approval --> running: resume approve
  awaiting_plan_approval --> rejected: resume reject
  running --> awaiting_apply_approval: interrupt
  awaiting_apply_approval --> applied: approve + hash ok
  awaiting_apply_approval --> rejected: reject
  running --> paused_quota: all providers exhausted
  paused_quota --> running: resume next day
  running --> stopped_budget
  running --> stopped_no_progress
  running --> failed_infra
  applied --> [*]
  rejected --> [*]
  stopped_budget --> [*]
  stopped_no_progress --> [*]
  failed_infra --> [*]
```

## Implementation tasks

T5.1 checkpoints and resume; T5.2 approval gates; T5.3 failure handling and quota pause.

## Code examples

See above. The crash test (T5.1), as a target:

```python
@pytest.mark.anyio
async def test_resume_after_crash_does_not_replan(tmp_path):
    fake = FakeModel([...plan responses..., RaiseOnce(ProviderUnavailable()), ...implement responses...])
    async with AsyncSqliteSaver.from_conn_string(str(tmp_path / "ckpt.sqlite")) as saver:
        graph = build_graph(saver)
        with pytest.raises(ProviderUnavailable):
            await graph.ainvoke(initial_input, config, context=ctx(fake))
    async with AsyncSqliteSaver.from_conn_string(str(tmp_path / "ckpt.sqlite")) as saver:
        graph = build_graph(saver)                     # new instance, like a new process
        await graph.ainvoke(None, config, context=ctx(fake))
    assert fake.calls_for_role("planner") == PLANNER_CALLS_BEFORE_CRASH
```

## Design decisions, alternatives and trade-offs

| Decision | Alternative | Trade-off |
| --- | --- | --- |
| SQLite checkpointer | Postgres; in-memory | Local file, zero ops; single process only |
| Approval in its own node, side effect in the next node | Approve and apply in one node | One extra node; no re-execution hazard |
| Hash-bound approval | Boolean approval | Slightly more code; prevents TOCTOU |
| Pause on quota | Crash | More states; a much better experience with free tiers |

## Common mistakes

- Side effects before `interrupt()` (duplicated on resume).
- Catching `Exception` around `interrupt()`.
- Resuming with a different `thread_id` (starts an empty run).
- Approving a summary rather than the artifact.
- Retrying in several layers.
- Treating "crash after the side effect, before the checkpoint" as impossible.

## Security considerations

T9 (agent text cannot approve), T11 (approval fatigue), T14 (TOCTOU), T15 (thread isolation). Checkpoints are on disk: no secrets in state (T7).

## Testing requirements

Crash/resume with a new graph instance; resume-twice idempotency; hash mismatch refusal; agent-text approval attempt; quota exhaustion at call N then recovery; Docker-unavailable fails closed.

## Acceptance criteria

See T5.1-T5.3. Milestone v0.2: a live run on `add-discount`, killed mid-run and resumed to completion.

## Review questions

1. What exactly happens to a node's code when you resume after an interrupt?
2. Where should side effects go relative to `interrupt()`, and why?
3. How does the hash in the approval prevent TOCTOU?
4. What is an idempotency key? What is ours for `apply`?
5. Which failures are retried, which fall back, and which pause?
6. How do LangGraph checkpoints differ from Temporal's durable execution?

## Practical exercises

1. Put a `print` before `interrupt()` and resume twice. Count the prints.
2. Kill the process (Ctrl+C) during the implementer step of a live run and resume.
3. Draw the run's status state machine from memory and compare it with the diagram.

## Interview questions

**Q: How do you implement human-in-the-loop in an agent workflow?**
Pause at a dedicated node with a persisted checkpoint, show the human the exact artifact and deterministic facts, resume with the human's decision through a channel only the human controls, bind the approval to a hash of the artifact, and perform the side effect in a separate idempotent node.
- Follow-up: *Why a separate node?* Resume re-executes the interrupted node from the start, so side effects there could run twice.

**Q: How does your system recover from failures?**
Checkpoints after each super-step, retries only for transient errors in one layer, a one-time provider fallback, a pause state for quota exhaustion, idempotent side effects, and a partial report for every terminal state.
- Follow-up: *What if it crashes after committing but before checkpointing?* The apply node checks for its idempotency key (the diff hash in the commit) and returns "already applied".
