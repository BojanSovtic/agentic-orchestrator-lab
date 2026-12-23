# Decision log

One entry per significant decision. Format: context, decision, alternatives, consequences. Add entries when implementation changes or confirms a decision. Never delete an entry: supersede it.

---

## ADR-001: Bounded workflow with three LLM roles (2026-12-23, accepted)

- **Context:** the original concept listed planner, architect, implementers, tester, reviewer and coordinator agents. Free tiers allow tens to a few hundred calls a day.
- **Decision:** a deterministic coordinator in code; LLM roles only for planner, implementer and reviewer; test runner and reporter are code; the architect folds into the planner's required "risks" section.
- **Alternatives:** an LLM supervisor (rejected: non-deterministic, runaway risk); a full swarm (rejected: cost, untestable).
- **Consequences:** fewer calls per run; routing is unit-testable; any additional agent must be justified with evaluation evidence (T8.4).

## ADR-002: LangGraph as the only orchestration framework (2026-12-23, accepted)

- **Context:** Python ecosystem options: LangGraph, Pydantic AI, OpenAI Agents SDK, Google ADK, Microsoft Agent Framework, CrewAI.
- **Decision:** LangGraph 1.3.x, without prebuilt agents or LangChain model wrappers.
- **Alternatives:** Pydantic AI (runner-up: better typing; durable execution needs Temporal or DBOS); no framework (too much to rebuild).
- **Consequences:** explicit orchestration primitives; we write our own tool loop and model client; we must handle `interrupt()` re-execution carefully.

## ADR-003: Own model client over OpenAI-compatible endpoints (2026-12-23, accepted, to verify in T1.4)

- **Decision:** one `ModelClient` Protocol; `openai` SDK with a configurable base URL for Gemini, Groq and OpenRouter; SDK retries disabled.
- **Alternatives:** LangChain chat models; provider-native SDKs.
- **Consequences:** one place for budgets, retries and audit. Risk: Gemini's compatibility layer and tool-call signatures; fallback is `google-genai` for Gemini only.

## ADR-004: Agents communicate through typed artifacts on shared state (2026-12-23, accepted)

- **Decision:** no free-form agent chat; Pydantic contracts (Plan, Patch, Review) on graph state; the reviewer never sees implementer rationale.
- **Consequences:** testable, auditable, smaller injection surface between agents (ASI07). Less "emergent" behaviour, which is intended.

## ADR-005: No shell tool; tests run only through a fixed Docker runner (2026-12-23, accepted)

- **Decision:** agents propose diffs as text; a deterministic node validates and applies them to a scratch copy; pytest runs in a locked-down container; if Docker is unavailable the run fails closed.
- **Consequences:** eliminates arbitrary command execution on the host; Docker Desktop becomes a requirement for Phase 4 and later.

## ADR-006: Fake and replay models are the default (2026-12-23, accepted)

- **Decision:** default tests use no network; live calls need `--live` or `-m live`; recordings are sanitized and replayed.
- **Consequences:** the project stays usable when all quotas are exhausted; prompt changes require re-recording cassettes.

## ADR-007: Python 3.13 managed by uv (2026-12-23, accepted)

- **Decision:** Python 3.13 (inside LangGraph's declared 3.11-3.13 range), installed and managed by uv.
- **Consequences:** revisit 3.14 when LangGraph declares support.
