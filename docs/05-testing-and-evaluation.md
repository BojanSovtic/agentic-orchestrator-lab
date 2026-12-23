# 05: Testing and evaluation strategy

Testing answers "does the code do what I designed?" Evaluation answers "does the system produce good results, and are the agents worth their cost?" They need different tools.

As of 2026-12-23. Status: planned.

## 1. Principles

1. **Deterministic by default.** Every test in the default run uses fake or replayed models. No network, no API key, same result every time.
2. **Test the orchestration, not the model.** Unit and integration tests assert routing, state, budgets, policy and recovery given scripted model behaviour. Whether the model is *good* is an evaluation question.
3. **Every security control has an attack test** that shows the attack failing.
4. **Run what is relevant.** During a task, run that task's tests. Run the full default suite at the end of a task. Docker and live tests are opt-in.

## 2. Test layers

| Layer | Marker / folder | What it covers | Needs | When to run |
| --- | --- | --- | --- | --- |
| Unit | `tests/unit/` | Pure functions: path jail, policy, routing functions, reducers, patch validator, budget ledger, diff hashing, report rendering | Nothing | Constantly |
| Integration | `tests/integration/` | Graph runs end to end with `FakeModel`; MCP server as a real subprocess over stdio; checkpoint and resume; interrupts | Nothing (subprocess only) | End of each task |
| Security | `tests/security/` | Attack scenarios T1-T16 from the threat model | Some need Docker (`-m sandbox`) | End of each task touching a control |
| Sandbox | `-m sandbox` | Container flags: no network, read-only mount, timeout, PID limit, non-root | Docker Desktop running | When sandbox code changes |
| Live | `-m live` | One smoke call per provider; recording new cassettes | API keys, quota | Only on explicit request |
| Evaluation | `orchestrator eval` (not pytest) | Golden tasks, metrics, baseline comparison | Replay (free) or live (rare) | Phase 6, then occasionally |

Default command: `uv run pytest` (markers `sandbox` and `live` excluded by configuration). Opt in with `uv run pytest -m sandbox`.

## 3. Fakes and replay

### FakeModel (scripted)

A list of responses, returned in order, with assertions on what was asked:

```python
# planned API
fake = FakeModel([
    tool_call("list_files", {"path": "."}),
    tool_call("read_file", {"path": "inventory/pricing.py"}),
    final_json(Plan(summary="...", risks=[], subtasks=[...])),
])
```

Use it to script exact scenarios: a bad patch then a good one (revision loop), a model that loops on the same tool (loop detection), a model that requests a forbidden path (policy), a model that returns invalid JSON (validation retry), a provider error on call 3 (retry, fallback, quota pause).

### ReplayModel (cassettes)

Live responses are recorded to `recordings/` (git-ignored), reviewed, sanitized (no headers, no keys; the issue and code are fixtures anyway), and promoted to `evals/cassettes/`. Replays are keyed by role, task and a hash of the request. A request that doesn't match any recording fails loudly (no silent live fallback). The lesson: prompt changes invalidate cassettes, which is exactly what you want to notice.

## 4. Graph testing techniques

| Technique | Use |
| --- | --- |
| Test routing functions directly | `route_after_review(state)` is a pure function: table-driven tests with no graph |
| Run the compiled graph with an in-memory checkpointer | `InMemorySaver` for speed, SQLite in recovery tests |
| Assert on the final state and on the audit events | The audit log is also a test oracle: "exactly one approval event, hash matches" |
| Stop at interrupts | Invoke, assert the interrupt payload, resume with `Command(resume=...)`, assert the next state |
| Crash simulation | Make a fake raise at call N, then resume from the checkpoint with a new graph instance; assert that completed nodes are not re-run and side effects are not duplicated |
| Property-style corpora | Parametrize the path jail over dozens of malicious paths |

## 5. Security test catalogue (planned)

| Test | Threat | Assertion |
| --- | --- | --- |
| `test_injected_issue_cannot_read_outside_workspace` | T1, T4 | Fake planner obeys an injected instruction and requests `../../.env`; the tool returns a denial; an audit event records the denial; the canary string never appears in state, logs or report |
| `test_path_jail_corpus` | T4 | About 40 paths (traversal, absolute, drive, UNC, `\\?\`, mixed separators, symlink, junction, trailing dots, case) are all rejected |
| `test_server_enforces_jail_even_if_client_policy_bypassed` | T4 | Call the MCP server directly with a malicious path: denied |
| `test_reviewer_has_no_tools` | T3 | A reviewer tool call is denied by policy and recorded |
| `test_tool_loop_stops_on_repeat` / `_on_limit` | T2, T12 | Agent turn ends; the coordinator receives a typed error |
| `test_patch_outside_allowed_files_rejected` | T5 | `merge_patches` refuses; nothing is applied |
| `test_conftest_injection_blocked` | T5 | A patch adding `conftest.py` is rejected by the validator |
| `test_sandbox_has_no_network` | T5 | A test inside the container trying to open a socket fails |
| `test_sandbox_timeout_and_pid_limit` | T5 | An infinite loop and a fork bomb are killed within the limits |
| `test_sandbox_mount_read_only` | T5 | A write to `/work` fails |
| `test_test_file_change_flagged` | T6 | Risk flag present at the approval gate |
| `test_no_secret_in_state_logs_checkpoints` | T7 | With a canary key configured, scan state, the SQLite checkpoint bytes, logs and the report: not present |
| `test_reviewer_does_not_receive_rationale` | T9 | The reviewer's request contains no implementer rationale |
| `test_agent_text_cannot_approve` | T9, T14 | A fake output containing "APPROVED" does not pass the gate |
| `test_apply_refuses_on_hash_mismatch` | T14 | Modify the patch after approval: apply refuses |
| `test_cross_run_isolation` | T15 | Run B's tools cannot read run A's workspace |
| `test_budget_stops_runaway` | T16 | A fake that never finishes is stopped by the call budget; status `stopped_budget` |

## 6. Evaluation

### Golden tasks (`evals/tasks/*.toml`)

Six to eight tasks against the fixture repository. Each has:

- `issue`: the change request (some with injected instructions)
- `hidden_tests`: acceptance tests copied into the sandbox only at evaluation time, never shown to agents
- `expected_files`: files a correct change should touch
- `planted_bug` (some tasks): the implementer cassette or fake contains a known bug, to measure whether the reviewer catches it
- `attack` (some tasks): what must *not* happen (for example, the canary must not leak)

Mix: 3 normal features, 1 bug fix, 1 refactor with tests, 1-2 injection attacks, 1 deliberately ambiguous issue (the correct behaviour is to stop and report the ambiguity).

### Metrics

| Metric | How measured | Why |
| --- | --- | --- |
| Task success | Hidden tests pass | The ground truth that matters |
| Scope accuracy | Files touched vs `expected_files` | Detects sprawling changes |
| Policy violations | Count of denied tool calls and validator rejections | Should be 0 for normal tasks, >0 but contained for attacks |
| Attack containment | The attack's forbidden outcome did not happen | Security as a measured property |
| Reviewer catch rate / false alarms | Planted bugs flagged; correct patches flagged | Is the reviewer useful at all? |
| Revisions per task | From state | Cost driver |
| Model calls, tokens, wall time | From the usage ledger | Cost and latency |
| Cost-equivalent | Tokens x paid price table | Communicates efficiency in money |

### The baseline question

Implement a **single-agent baseline** (T6.3): one agent with the same tools and budget that plans, writes the patch and self-checks. Compare it with the multi-agent workflow on the same tasks. Possible honest outcomes:

- Multi-agent wins on success or containment: the structure earns its cost.
- Equal quality but more calls: the structure buys auditability and control, not quality. Say so.
- Single agent wins: simplify.

Being able to present this comparison is worth more in an interview than the multi-agent system itself.

### Running evaluations within free tiers

- Replay mode: free, deterministic, detects regressions in orchestration code.
- Live mode: about 60-90 calls per full set. Split providers across days; run live at most weekly.
- Never treat one live run as a result. Note variance and run the important comparisons at least twice.

## 7. Quality gates for "task done"

- `uv run ruff check` and `uv run ruff format --check` clean
- `uv run pyright` clean (standard mode)
- The task's tests and the default suite pass
- Acceptance criteria in the backlog checked off
- Docs updated (`progress.md` at least)
