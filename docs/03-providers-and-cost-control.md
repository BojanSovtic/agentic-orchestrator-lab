# 03: Free-tier provider strategy and cost control

This document covers which inference providers to use, how to stay at $0, and how the system behaves when every quota is exhausted.

As of 2026-12-23, with stage references updated 2026-12-29. **Not needed before Stage 7.** Quotas change often (Groq cut its free plan on 2026-12-14): re-check the official pages before S7.2. The plan now has one provider adapter; a second provider and fallback are optional (O7).

## 1. Libraries are free; inference is not

LangGraph, the MCP SDK, Pydantic and pytest are open source and cost nothing to run. **Model inference is the scarce resource.** Free tiers are rate-limited, can change without notice, and may use your prompts for training. Design for this:

- The system must be fully testable with **zero** live calls (fakes and replays).
- Live calls are an explicit, budgeted event (`--live`).
- No billing account is attached anywhere, so running out of quota produces an error, not an invoice.

## 2. Providers (verified 2026-12-23 unless marked)

| Provider | Free limits | Card | Tool calling | Role in this project |
| --- | --- | --- | --- | --- |
| **Google Gemini API** (Flash-Lite and Flash models) | Google no longer publishes free-tier figures for Flash models; the official page shows them only in your AI Studio dashboard. Earlier research (2026-12-18) found developer reports of about 10-15 RPM and about 500 RPD for Flash-Lite and 20 RPD for Flash. **Unverified: check AI Studio.** Limits apply per project, and RPD resets at midnight Pacific | No | Yes, about 1M-token context | **Primary** for planner and implementers |
| **Groq** (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`) | 10 RPM, 100 RPD, 8K TPM, 200K TPD, per model (shown on the official page; the page has Free and Developer tabs, so confirm the Free tab in your console) | No | Yes | **Reviewer** (a different provider from the implementer) and fallback |
| **OpenRouter** `:free` models | 20 RPM, 50 RPD; 1,000 RPD once you have bought at least 10 credits (one-time, optional) | No | Varies by model: check each model's page | Second fallback; trying other open models |
| NVIDIA API Catalog | About 40 RPM reported; testing only, not production; SMS verification reported to fail for some non-US numbers | No | Varies | Optional, only if sign-up works |
| Cloudflare Workers AI | 10,000 Neurons a day | No | Some models | Not planned |

**Not free any more** (from earlier research): Cerebras (expiring trial credit with a card), Mistral (free mode excludes the API), GitHub Models (shut down 2026-07-30).

### Privacy

| Provider | What happens to prompts |
| --- | --- |
| Gemini free tier | Used to improve Google products; human reviewers may read them |
| Groq | Not retained by default; abuse logs up to 30 days; zero data retention can be enabled |
| OpenRouter | Depends on the underlying provider; some free models may train on data |

**Rule:** only the fixture repository and invented issues are ever sent. No employer code, no personal data, no real secrets.

### Throughput reality

A typical live run is 10-15 model calls; the hard cap is 30. A golden-set evaluation of 6 tasks is about 60-90 calls. So:

- Gemini Flash-Lite (if about 500 RPD): a handful of evaluations a day.
- Groq: about 100 calls per model per day, and the 8K TPM ceiling, not RPM, will throttle you. Keep each request under about 6K tokens.
- OpenRouter without credits: about 3 runs a day.

This is why the default for development and tests is **fake and replay**, and live runs are rare.

## 3. Provider abstraction

```mermaid
flowchart LR
  node[Agent node] --> mc[ModelClient Protocol]
  mc --> fake[FakeModel: scripted responses]
  mc --> replay[ReplayModel: cassettes from disk]
  mc --> oai[OpenAICompatModel: base_url + key + model]
  oai --> gem[Gemini]
  oai --> groq[Groq]
  oai --> orr[OpenRouter]
  mc -. wrapped by .-> guard[GuardedModel: budget check, rate limit, retry, usage, audit]
```

- One `ModelClient` Protocol: `async def complete(request: ModelRequest) -> ModelResponse`.
- `GuardedModel` wraps any client: it checks the budget *before* the call, waits on the rate limiter, retries only retryable errors, records usage and writes an audit event. Fakes go through the same wrapper, so budget logic is tested without the network.
- Role-to-model mapping lives in `config/models.toml`, so switching providers is a config change:

```toml
# config/models.toml (planned)
[roles.planner]
provider = "gemini"
model = "<flash-lite model id from AI Studio>"

[roles.implementer]
provider = "gemini"
model = "<flash-lite model id>"

[roles.reviewer]
provider = "groq"
model = "openai/gpt-oss-120b"

[fallbacks]
gemini = ["openrouter"]
groq = ["openrouter"]

[providers.groq]
base_url = "https://api.groq.com/openai/v1"
rpm = 10
tpm = 8000
```

## 4. Cost and quota controls

| Control | Where | Behaviour |
| --- | --- | --- |
| Per-run call, token and time budget | `BudgetLedger` (runtime context) | Checked before every call; raises `BudgetExceeded`; the coordinator routes to `report` with a partial result |
| Per-call output cap | Request builder | `max_tokens` on every request |
| Per-call input soft cap | Context packing | Files truncated or summarized; implementers receive only their subtask's files |
| Daily live-call cap | SQLite usage ledger | Refuses live calls past your own daily limit |
| Client-side rate limiter | Per provider (RPM and TPM token bucket) | Waits instead of hitting 429 |
| Retries | `GuardedModel` only | 429 and 5xx only, honouring `Retry-After`, exponential backoff with jitter, max 2. Each retry counts against the budget. No other layer retries model errors, so retries never multiply |
| Loop detection | Tool loop | Same tool with same arguments twice -> stop that agent turn |
| Revision limit and "no progress" stop | Coordinator | See architecture section 2 |
| Response cache | `ReplayModel` and recordings | Re-running the same task in development costs nothing |
| Plan approval gate | Graph | Reject a bad plan before spending implementer and reviewer calls |
| Fallback provider | `GuardedModel` | On `QuotaExhausted` (daily limits), switch to the configured fallback **once**, record it in the audit log and the report |

### Quota exhaustion is a normal path

When every configured provider is exhausted, the run must:

1. Keep its progress in the journal (Stage 5).
2. Stop with status `paused_quota`, not crash.
3. Write a partial report: what completed, what is missing, how to resume.
4. Resume tomorrow with `orchestrator resume <run_id>`, continuing from the last completed step.

This is tested with fakes that raise `QuotaExhausted` at a chosen call (S5.2).

### Prompt-prefix stability (provider-side caching)

Some providers cache repeated prompt prefixes implicitly (Gemini does on recent models). Keep the stable parts first (system prompt, role instructions, tool schemas) and the variable parts last (subtask, files). This costs nothing and reduces latency where it is supported. Don't depend on it.

## 5. If you ever paid (for perspective)

Interview-relevant cost reasoning. Earlier research assumed 20 runs a month, 7 calls each, about 4K input and 1K output tokens per call:

| Model | Price per 1M tokens (in / out) | Per run | Per month |
| --- | --- | --- | --- |
| Free tiers | $0 | $0 | $0 |
| Gemini Flash-Lite (paid tier) | $0.25 / $1.50 (reported 2026-12-18) | about $0.02 | about $0.35 |

Reasoning models bill thinking tokens as output, so real costs can be 2-3 times higher. The engineering lesson: in agent systems, **calls multiply** (agents x tool turns x revisions x retries). Budget architecture matters more than per-token price.

## 6. Account safeguards (do once, in S7.2)

- Separate Google Cloud project for this lab; never link billing.
- Groq: stay on the Free plan.
- OpenRouter: if you ever buy credits, set a key credit limit and leave auto top-up off.
- Keys only in `.env` (git-ignored). `.env.example` contains placeholders only.
- One key per provider, used only by this project, revocable.
