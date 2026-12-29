# Decision log

One entry per significant decision. Format: context, decision, alternatives, consequences. Add entries when implementation changes or confirms a decision. Never delete an entry: supersede it. The original text of a superseded or amended entry stays unchanged below its status line; its task IDs belong to the first plan (`archive/07-backlog-v1.md`).

---

## ADR-001: Bounded workflow with three LLM roles (2026-12-23, accepted)

> **Note 2026-12-29:** still valid. The three roles are now tested against a single-agent baseline built first (S4.1), and may be reduced. The plan-critic experiment (T8.4) is now O4.

- **Context:** the original concept listed planner, architect, implementers, tester, reviewer and coordinator agents. Free tiers allow tens to a few hundred calls a day.
- **Decision:** a deterministic coordinator in code; LLM roles only for planner, implementer and reviewer; test runner and reporter are code; the architect folds into the planner's required "risks" section.
- **Alternatives:** an LLM supervisor (rejected: non-deterministic, runaway risk); a full swarm (rejected: cost, untestable).
- **Consequences:** fewer calls per run; routing is unit-testable; any additional agent must be justified with evaluation evidence (T8.4).

## ADR-002: LangGraph as the only orchestration framework (2026-12-23, superseded by ADR-008)

- **Context:** Python ecosystem options: LangGraph, Pydantic AI, OpenAI Agents SDK, Google ADK, Microsoft Agent Framework, CrewAI.
- **Decision:** LangGraph 1.3.x, without prebuilt agents or LangChain model wrappers.
- **Alternatives:** Pydantic AI (runner-up: better typing; durable execution needs Temporal or DBOS); no framework (too much to rebuild).
- **Consequences:** explicit orchestration primitives; we write our own tool loop and model client; we must handle `interrupt()` re-execution carefully.

## ADR-003: Own model client over OpenAI-compatible endpoints (2026-12-23, accepted, amended by ADR-010, to verify in S7.2)

> **Amended 2026-12-29:** one provider adapter, built in Stage 7. A second provider is optional (O7).

- **Decision:** one `ModelClient` Protocol; `openai` SDK with a configurable base URL for Gemini, Groq and OpenRouter; SDK retries disabled.
- **Alternatives:** LangChain chat models; provider-native SDKs.
- **Consequences:** one place for budgets, retries and audit. Risk: Gemini's compatibility layer and tool-call signatures; fallback is `google-genai` for Gemini only.

## ADR-004: Agents communicate through typed artifacts on shared state (2026-12-23, accepted)

> **Note 2026-12-29:** still valid. "Graph state" now means the coordinator's run state (ADR-008).

- **Decision:** no free-form agent chat; Pydantic contracts (Plan, Patch, Review) on graph state; the reviewer never sees implementer rationale.
- **Consequences:** testable, auditable, smaller injection surface between agents (ASI07). Less "emergent" behaviour, which is intended.

## ADR-005: No shell tool; tests run only through a fixed Docker runner (2026-12-23, accepted, extended by ADR-013)

> **Note 2026-12-29:** still valid. Docker is needed from Stage 6.

- **Decision:** agents propose diffs as text; a deterministic node validates and applies them to a scratch copy; pytest runs in a locked-down container; if Docker is unavailable the run fails closed.
- **Consequences:** eliminates arbitrary command execution on the host; Docker Desktop becomes a requirement for Phase 4 and later.

## ADR-006: Fake and replay models are the default (2026-12-23, accepted)

> **Note 2026-12-29:** still valid. Scripted fakes start in Stage 1; replay arrives in Stage 7.

- **Decision:** default tests use no network; live calls need `--live` or `-m live`; recordings are sanitized and replayed.
- **Consequences:** the project stays usable when all quotas are exhausted; prompt changes require re-recording cassettes.

## ADR-007: Python 3.13 managed by uv (2026-12-23, accepted)

> **Note 2026-12-29:** still valid, because the Stage 8 port must run in the same project. Python 3.12 is now installed on the machine for another project; uv is not installed yet.

- **Decision:** Python 3.13 (inside LangGraph's declared 3.11-3.13 range), installed and managed by uv.
- **Consequences:** revisit 3.14 when LangGraph declares support.

## ADR-008: Hand-written coordinator first, LangGraph in Stage 8 (2026-12-29, accepted, supersedes ADR-002)

- **Context:** the goal is to understand orchestration at code level. Starting with LangGraph would hide the parts to be learned: state, transitions, merging, persistence and pausing.
- **Decision:** the coordinator, journal, resume and approval are plain Python (Stages 4 and 5). In Stage 8 the coordinator is ported to LangGraph and run against the same behaviour tests.
- **Alternatives:** LangGraph from the start (ADR-002; faster to features, less understanding); no framework at all (loses the comparison and a skill the job market asks for).
- **Consequences:** we write persistence and pausing ourselves, at a small scale. LangGraph is not a dependency before Stage 8. It remains the only framework planned.

## ADR-009: Claude implements, the owner reviews and decides (2026-12-29, accepted)

- **Context:** the owner has about 2 hours a week, sometimes less, and wants to understand the system without writing most of it.
- **Decision:** implementation responsibility and learning responsibility are separate. Claude writes code, tests and learning documents. The owner reviews, questions, and makes architectural decisions together with Claude. Parts are marked Own, Follow or Skim. This replaces the `[YOU]`, `[CC]` and `[EXPLAIN]` labels.
- **Alternatives:** the owner implements the key parts (more practice, not sustainable); Claude implements without structured review (fast, little learning).
- **Consequences:** review capacity is the limit, so a session adds at most about 150 lines of non-test code. The risk is mistaking a clear explanation for understanding; prediction questions and removing controls are the countermeasure.

## ADR-010: Smaller scope (2026-12-29, accepted, amends ADR-003)

- **Context:** the first plan had about 33 sessions and repeated work already done in an earlier project.
- **Decision:** 23 sessions in eight stages. Optional instead of planned: a second provider, the hash-chained audit log, our own MCP server, secret-pattern scanning and `pip-audit`.
- **Alternatives:** keep the full plan (too long for the time available).
- **Consequences:** the file tools run in our own process, so the process boundary that an MCP server would add is missing. A bug in a tool could reach the process environment. This is acceptable while only fakes are used and no secrets are loaded. **Reconsider O9 before S7.2, when a provider key first enters the process.**

## ADR-011: Coordinator rule order and progress check (2026-12-29, accepted)

- **Context:** a review of the design found two flaws. The budget rule came before the pass rule, so a passing change that used the last call was discarded. "No progress" compared issue texts written by a model, so rewording looked like progress.
- **Decision:** the pass rule comes first, because approval needs no model call. No progress means an identical patch hash, or unchanged failing tests and unchanged issue keys `(subtask_id, file, category)`. The revision limit stays the hard bound.
- **Alternatives:** reserve budget for approval (unnecessary, approval costs nothing); let a model judge progress (untestable, costs a call).
- **Consequences:** `ReviewIssue` needs a category from a fixed list, and the state keeps one small record per attempt. Partial progress that changes none of the compared values still stops early.
- **Evidence:** old and new rules were compared in a throwaway script. No project code exists; the tests belong to S4.2.

## ADR-012: Reject links before resolving paths (2026-12-29, accepted; mechanism open until S2.1)

- **Context:** the example in guide G03 looked for links after `resolve()`, which had already followed them. On Windows, a junction to another folder inside the workspace was accepted, although the design says links are rejected. An alternate data stream (`file.txt:hidden`) was accepted too. Paths that led outside the workspace were still blocked.
- **Decision:** reject streams, `..`, and trailing dots or spaces first, then check each component for links, and only then resolve and check containment.
- **Open:** whether to check paths on each call or look them up in an index of allowed files built at the start. An index avoids most path parsing, but a file swapped after indexing must still be handled. Decide in S2.1.
- **Consequences:** a gap remains between check and open. It relies on the workspace being a private copy.
- **Evidence:** the corrected example was run on Windows against good and bad paths in a throwaway script. The permanent tests belong to S2.1.

## ADR-013: Sandbox test results are untrusted (2026-12-29, accepted, extends ADR-005)

- **Context:** patched code runs inside the test process. It can print a passing summary and exit with code 0 before any assertion runs. The design treated the output as untrusted, but not the result.
- **Decision:** a test result is a claim. It can start a revision or stop a run. A green result only opens the human approval gate, where it is labelled as reported by the sandbox. It never authorizes applying a patch.
- **Alternatives:** parse the output more strictly (can still be forged); run every check from outside the process (stronger, but not possible for all tests).
- **Consequences:** a forged pass can still mislead the human, so the diff matters more than the result. Evaluations need at least some checks from outside the patched process (S7.2).
- **Evidence:** a throwaway script showed a forged pass with exit code 0. The permanent test belongs to S6.2.

## ADR-014: Agent loop outcomes (2026-12-29, accepted)

- **Decision:** when the turn limit is reached, the loop returns a typed `stopped` result. When the model requests an unknown tool, it receives an error message and nothing is executed.
- **Alternatives:** raise an exception at the limit (harder to ignore, but partial work is easily lost); stop the run on an unknown tool (a model often recovers after being told).
- **Consequences:** callers must handle `stopped` as a normal outcome. Repeated unknown requests are bounded by the turn limit.
