# G02: The model layer, providers, budgets and retries

> **Archived 2026-12-29.** Reference only; the current plan is in `docs/06-roadmap.md`. See `docs/archive/README.md`.

This guide covers how tool calling looks on the wire, how to abstract providers without leaking their quirks, and how to make every model call budgeted, rate-limited, retried safely and audited.

As of 2026-12-23. Status: planned. Related tasks: T1.1-T1.5. See also: `03-providers-and-cost-control.md`, G06 (failure handling).

## Learning objectives

- Describe the request/response cycle of a tool call in the OpenAI-compatible chat format.
- Design a `ModelClient` Protocol that fakes, replays and real providers all satisfy.
- Implement budget checks that run before calls, and explain denial of wallet.
- Choose which errors to retry, and explain retry multiplication and idempotency.
- Explain structural typing in Python (`Protocol`) and Pydantic validation at boundaries.

## Prerequisites

- Course Week 1 Day 5 (tool calls demystified) and Week 2 (async Python).
- T0.1 done.

## Concepts

### 1. Tool calling on the wire

A model never executes anything. It returns a *request* to call a tool; your code decides whether and how to run it.

```mermaid
sequenceDiagram
  participant C as Our code
  participant M as Model API
  C->>M: messages [system, user] + tools [JSON Schemas]
  M-->>C: assistant message with tool_calls [{id, name, arguments (JSON string)}]
  Note over C: validate args, authorize, execute
  C->>M: messages + assistant(tool_calls) + tool(tool_call_id, content)
  M-->>C: assistant message with final content (or more tool_calls)
```

Key details:

- `arguments` is a **string** containing JSON. It may be invalid JSON or the wrong shape: validate it.
- Each result message references the `tool_call_id`. Send the assistant message back **exactly** as received (some providers, including Gemini, attach signatures to tool calls; dropping them causes errors).
- Several tool calls may come in one response (parallel tool calls). Decide whether to allow that (we cap the count).
- `usage` (prompt, completion, total tokens) may be missing or approximate on some providers.

### 2. Structured output

Ask for JSON matching a schema (Pydantic's `model_json_schema()`), then **validate** with `Model.model_validate_json(...)`. Providers' "JSON mode" or schema enforcement reduces but doesn't eliminate failures. A validation failure is a normal outcome: retry once with the error message, then fail typed.

### 3. Structural typing with `Protocol`

```python
from typing import Protocol

class ModelClient(Protocol):
    async def complete(self, request: ModelRequest) -> ModelResponse: ...
```

Any class with a matching `complete` method satisfies `ModelClient`. No inheritance is needed, just like a TypeScript interface. Pyright checks it statically; at runtime nothing is enforced. Use it because fakes, replays and real clients share no implementation, only a shape.

### 4. Budgets: check before, record after

```mermaid
flowchart LR
  req[request] --> chk{budget allows?}
  chk -- no --> err[BudgetExceeded]
  chk -- yes --> rl[rate limiter wait] --> call[provider call] --> rec[record usage] --> aud[audit event] --> resp[response]
  call -- retryable error --> retry{attempts left and budget?} -- yes --> rl
```

- Check **before** the call: after it, the money or quota is already spent.
- Estimate tokens when needed (characters / 4 is a rough, documented estimate) and reconcile with reported usage.
- The ledger lives in **runtime context**, shared by all parallel branches, protected by an `asyncio.Lock`. It is not graph state, because state is merged after a super-step, too late to stop parallel overspending.

### 5. Retries done right

| Error | Retry? | Why |
| --- | --- | --- |
| 429 rate limit (per minute) | Yes, honour `Retry-After` | Transient |
| 429 daily quota exhausted | No: raise `QuotaExhausted`, maybe fall back | Won't recover today |
| 5xx, timeouts, connection reset | Yes, with backoff and jitter | Transient |
| 400, 401, 403, 404, 422 | No | Retrying the same bad request gives the same answer |
| Invalid JSON or schema | Once, with the validation error fed back | A different prompt, not a retry |

**Retry multiplication.** If the SDK retries 2 times, your client 2 times and the graph node 2 times, one failure becomes 27 calls. Retry in exactly one layer (`GuardedModel`) and disable SDK retries (`max_retries=0`).

**Idempotency.** Model calls have no side effects on our side, so retrying them is safe. Retrying a node that writes files or commits is not (G06).

### 6. Provider differences to absorb

Different limits (RPM, RPD, TPM), different tool-call quirks, different usage reporting, different error bodies for quota exhaustion, and different model ids. Absorb these in the provider adapter and config, never in agent code.

## Architecture

```mermaid
classDiagram
  class ModelClient { <<Protocol>> +complete(request) ModelResponse }
  class FakeModel
  class ReplayModel
  class OpenAICompatModel
  class GuardedModel { -inner: ModelClient -ledger -limiter -audit +complete() }
  ModelClient <|.. FakeModel
  ModelClient <|.. ReplayModel
  ModelClient <|.. OpenAICompatModel
  ModelClient <|.. GuardedModel
  GuardedModel o-- ModelClient
```

`GuardedModel` is a decorator: it wraps any client, so fakes exercise the same budget and audit code as real calls.

## Implementation tasks

T1.1 contracts, T1.2 Protocol and fake, T1.3 budgets, T1.4 Gemini and retries, T1.5 Groq and replay.

## Code examples

```python
# planned: domain/model_io.py
from pydantic import BaseModel, Field

class ToolCall(BaseModel):
    id: str
    name: str
    arguments: dict[str, object]          # parsed and validated from the JSON string

class Usage(BaseModel):
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0

    @staticmethod
    def combine(a: "Usage", b: "Usage") -> "Usage":   # used as a LangGraph reducer
        return Usage(calls=a.calls + b.calls,
                     input_tokens=a.input_tokens + b.input_tokens,
                     output_tokens=a.output_tokens + b.output_tokens)

class ModelResponse(BaseModel):
    text: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    usage: Usage
    raw_assistant_message: dict[str, object]   # sent back verbatim (signatures)
```

```python
# planned: models/guarded.py (order of operations is the [YOU] part)
class GuardedModel:
    def __init__(self, inner: ModelClient, ledger: BudgetLedger, limiter: RateLimiter,
                 audit: AuditWriter, retry: RetryPolicy) -> None: ...

    async def complete(self, request: ModelRequest) -> ModelResponse:
        for attempt in self._retry.attempts():
            await self._ledger.reserve(estimate_tokens(request))   # raises BudgetExceeded
            await self._limiter.acquire(request)
            try:
                response = await self._inner.complete(request)
            except RetryableProviderError as e:
                self._ledger.record_failed_attempt()
                await self._retry.sleep(attempt, e.retry_after)
                continue
            self._ledger.record(response.usage)
            self._audit.model_call(request, response)              # hashes, not text
            return response
        raise ProviderUnavailable(...)
```

## Design decisions, alternatives and trade-offs

| Decision | Alternatives | Trade-off |
| --- | --- | --- |
| Own Protocol + OpenAI-compatible SDK | LangChain chat models; native SDKs | More code to own; full control of retries, budgets, audit; no framework lock-in |
| Decorator (`GuardedModel`) | Checks inside each client | One place for cross-cutting concerns; fakes are covered too |
| Ledger in runtime context | Usage only in state | State merges too late for parallel enforcement; state still holds totals for reporting |
| Retry only in one layer | Default SDK retries | Must disable SDK retries explicitly |

## Common mistakes

- Trusting `arguments` without validation.
- Dropping or re-serializing the assistant message and losing provider metadata.
- Retrying 400s, or retrying daily-quota 429s all day.
- Counting tokens only after the call.
- Putting the API key in a model object that is logged or checkpointed.
- Writing provider-specific `if` statements in agent code.

## Security considerations

- Keys: `SecretStr`, read only in the provider client, redacted in logs, stripped from recordings (T7 in the threat model).
- Model output is untrusted input to the rest of the system: validate everything.
- Budgets are a security control against denial of wallet (T16) and runaway agents (T12).
- Prompts sent to free tiers may be stored and read by the provider: send only fixture data.

## Testing requirements

Unit tests for contracts, the fake, the ledger and the retry policy (with a fake HTTP layer). One live smoke test per provider, marked `live`. A canary-key leak test.

## Acceptance criteria

See T1.1-T1.5 in the backlog. In summary: deterministic tests with no network; one recorded live call per provider; budgets halt runaway fakes; keys never leak.

## Review questions

1. Why is `arguments` a string, and what can go wrong with it?
2. Why must the assistant message be sent back unchanged?
3. What is retry multiplication, and how do we prevent it?
4. Which errors are retried, and why not 400?
5. Why does the ledger live in runtime context rather than graph state?
6. How does `Protocol` differ from an abstract base class?

## Practical exercises

1. Capture one real request/response pair (sanitized) and annotate every field.
2. Calculate the worst-case calls for one run with your limits, including retries. Is the call cap right?
3. Make the fake return invalid JSON twice. What does the system do? Is that what you want?

## Interview questions

**Q: How do you make LLM calls reliable?**
Validate every output against a schema, retry only transient errors in one layer with backoff and jitter, cap attempts and charge them to a budget, fall back to another provider for quota exhaustion, and design the workflow to pause rather than crash.
- Follow-up: *How do you test that without paying?* A fake client behind the same Protocol, plus a fake HTTP layer that returns 429s and 500s.

**Q: How do you control LLM costs in an agent system?**
Calls multiply across agents, tool turns, revisions and retries, so budgets must be enforced before each call, shared across parallel branches, with per-call output caps and narrow context. Then measure tokens per node and per task.
- Follow-up: *Where would you cache?* Replays for development; provider prefix caching by keeping stable prompt parts first.

**Q: Why not use a framework's model wrappers?**
I wanted one place for budgets, retries and audit, and to understand the protocol. The Protocol keeps that swap cheap later.
- Follow-up: *What would change in a larger team?* Probably adopt a maintained gateway or SDK and keep the guard layer.
