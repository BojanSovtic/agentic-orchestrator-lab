# G07: Observability and evaluation

> **Archived 2026-12-29.** Reference only; the current plan is in `docs/06-roadmap.md`. See `docs/archive/README.md`.

This guide covers how to see what a non-deterministic system did, prove the record wasn't altered, and measure whether the system (and each agent) is any good.

As of 2026-12-23. Status: planned. Related tasks: T6.1-T6.3. See also: `05-testing-and-evaluation.md`.

## Learning objectives

- Design structured logs with run context, and decide what never to log.
- Implement a hash-chained, tamper-evident audit log and explain its limits.
- Build a golden task set with hidden tests and deterministic metrics.
- Run a baseline comparison and draw honest conclusions.

## Prerequisites

- Phase 5 done. Pet Adoption's hash-chained admin audit log (same idea; reuse your understanding).

## Concepts

### 1. Three different records

| Record | Audience | Content | Format |
| --- | --- | --- | --- |
| Logs | You, debugging | What the code is doing, with context | structlog JSON lines, `run_id`, `node`, `role` |
| Audit log | A reviewer of decisions | Security-relevant events: model calls (hashes), tool decisions, validations, approvals, applies | Append-only JSONL, hash-chained, per run |
| Report | The human outcome | What happened and why | Markdown generated from state + audit |

### 2. What to log, and what never to log

Log: event names, ids, durations, token counts, model ids, decisions, reasons, sizes and hashes of prompts and outputs.

Never log: API keys, `Authorization` headers, full prompts by default (they may contain sensitive material in other settings), and raw tool output. A redaction processor in structlog removes key-like patterns as a last line of defense. A debug flag may log full prompts to a local, git-ignored file for development only.

### 3. Tamper-evident audit chain

Each event includes `prev_hash`, and its own `hash = sha256(canonical_json(event_without_hash) + prev_hash)`. Verification recomputes the chain. Editing, deleting or reordering any line breaks it.

**Tamper-evident, not tamper-proof:** someone with write access can rewrite the whole chain. Anchoring the latest hash elsewhere (a commit, a remote log) makes rewriting detectable. Say this distinction precisely; it is the same as in Pet Adoption.

### 4. Tracing concepts (for later, T8.3)

A trace is a tree of spans: run -> node -> model call or tool call, each with timing and attributes. OpenTelemetry is the standard. LangSmith and Langfuse are agent-specific tracing products. We emulate the essentials with structured events carrying `run_id`, `node` and `span_id`; adopting OTel later is mostly a matter of exporters.

### 5. Evaluation vs testing

Testing asserts the code does what you designed (deterministic, fakes). Evaluation measures outcomes on realistic tasks with real models (noisy, costly). Both are required; neither replaces the other.

### 6. Golden tasks with hidden tests

Agents can "pass" by weakening visible tests. Hidden tests, copied into the sandbox only at evaluation time, measure whether the change actually meets the requirement. This is the agent-world equivalent of a held-out test set.

### 7. Deterministic metrics first

Prefer metrics computed by code: hidden tests pass, files touched, policy violations, attack containment, calls and tokens. Use LLM-as-judge only for what code can't measure, and validate the judge against human labels first. Our reviewer is itself evaluated (catch rate on planted bugs, false-alarm rate).

### 8. Variance and honesty

Live model runs vary. One run proves nothing. Run key comparisons at least twice, report the spread, and keep the conditions identical (models, prompts, budgets). Report negative results.

## Architecture

```mermaid
flowchart LR
  tasks[evals/tasks/*.toml] --> runner[eval runner]
  runner -- replay or live --> graph[orchestrator graph]
  runner -- baseline --> single[single-agent graph]
  graph --> results[(results.jsonl)]
  single --> results
  results --> table[metrics table -> docs/evaluation-results.md]
```

## Implementation tasks

T6.1 logs and audit chain; T6.2 golden set and runner; T6.3 single-agent baseline.

## Code examples

```python
# planned: observability/audit.py ([YOU] part)
def append_event(path: Path, event: dict[str, object], prev_hash: str) -> str:
    body = {**event, "prev_hash": prev_hash}
    digest = hashlib.sha256(canonical_json(body).encode()).hexdigest()
    with path.open("a", encoding="utf-8") as f:
        f.write(canonical_json({**body, "hash": digest}) + "\n")
    return digest

def canonical_json(obj: object) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
```

Example results table (shape):

| Task | Config | Success | Files ok | Violations | Revisions | Calls | Tokens |
| --- | --- | --- | --- | --- | --- | --- | --- |
| add-discount | multi-agent | 2/2 | yes | 0 | 1 | 14 | 38k |
| add-discount | single-agent | 1/2 | no | 0 | n/a | 6 | 21k |

## Design decisions, alternatives and trade-offs

| Decision | Alternative | Trade-off |
| --- | --- | --- |
| Own audit chain + structlog | LangSmith or Langfuse | No dashboards; no data leaves the machine; you learn the fundamentals |
| Hidden tests as the success metric | Reviewer verdict or LLM judge | Requires writing tests per task; objective |
| Replay mode for regression | Live every time | Doesn't measure model changes; free and deterministic |
| Baseline comparison | Assume multi-agent is better | Extra work; credible conclusions |

## Common mistakes

- Logging secrets or whole prompts by default.
- Calling an audit log "immutable".
- Evaluating on the same tests the agent can see.
- Drawing conclusions from one live run.
- Changing prompts between the two configurations being compared.

## Security considerations

Logs and audit files are sensitive artifacts: redaction, git-ignored `runs/`, no secrets (T7). Evaluation tasks include attack cases, so containment becomes a measured property (T1, T5).

## Testing requirements

Audit-chain verification tests (edit, delete, reorder detected); redaction tests with a canary key; the eval runner tested in replay mode with a tiny two-task set.

## Acceptance criteria

See T6.1-T6.3.

## Review questions

1. What is the difference between logs, the audit log and the report?
2. Why is a hash chain tamper-evident but not tamper-proof? How would you strengthen it?
3. Why hidden tests?
4. Why deterministic metrics before LLM-as-judge?
5. What would make you conclude multi-agent isn't worth it?

## Practical exercises

1. Corrupt one audit line and run `verify-audit`.
2. Write one golden task whose correct outcome is "stop and report ambiguity".
3. Compute the cost-equivalent of your evaluation run at the paid prices in `03`.

## Interview questions

**Q: How do you evaluate an agentic system?**
A golden set of realistic tasks with hidden acceptance tests, deterministic metrics (success, scope, policy violations, attack containment, cost), replay for regression and occasional live runs with repetitions, plus a simpler baseline to justify the complexity.
- Follow-up: *How do you evaluate the reviewer agent?* Plant known bugs and measure catch rate and false alarms.

**Q: What do you log in an LLM system?**
Structured events with run and step context, decisions with reasons, token usage, and hashes of prompts and outputs, not secrets or raw sensitive content. Security-relevant events go to a separate append-only, hash-chained audit log.
- Follow-up: *Why hashes?* To correlate and prove what was sent without storing the content.
