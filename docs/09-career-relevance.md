# 09: Career relevance

This document covers why employers care about each topic, what this project can prove, and what you must be able to explain.

As of 2026-12-23.

## 1. What the job market signals

A web search on 2026-12-23 found job postings and practitioner articles, not a rigorous survey. Treat the signals as indicative:

- **Evaluation** is repeatedly named as the most valuable and least developed skill: golden datasets, regression testing, tracking results over time.
- **Observability and evaluation appear together** in role descriptions ("owning work through observability, evaluation, and continuous improvement in production").
- **Agent-specific skills:** tool-calling agents, policy-enforced actions, MCP; "agent system design" is described as fast-growing.
- **Judgment:** knowing when *not* to use an agent; the role is described as closer to distributed-systems engineering with a probabilistic component than to ML research.
- **Applied, not research:** in one review of 31 postings, traditional ML training frameworks appeared in only 10-16% of roles.

That last point matters for you: the AI Engineer role builds on software engineering. Your existing experience (APIs, auth, state machines, transactions, audit logs, deployment, testing) is the foundation, not something to hide.

Sources (secondary; re-check when you start applying): [DZone: production-ready AI engineer skill stack](https://dzone.com/articles/production-ready-ai-engineer-skill-stack), [Scaler: AI engineer skills 2026 checklist](https://www.scaler.com/topics/ai-engineer-skills-2026-checklist-hiring-teams-want/), [Heavybit: So you want to be an AI engineer?](https://heavybit.com/library/article/so-you-want-to-be-an-ai-engineer), [OWASP Top 10 for Agentic Applications 2026](https://genai.owasp.org/top-10-for-agentic-applications-2026/).

## 2. Topic by topic

| Topic | Why employers care | Evidence this project produces | Explain in an interview | Show on GitHub |
| --- | --- | --- | --- | --- |
| **Secure system design** | Agents with tools are a new attack surface; few engineers can reason about it concretely | Threat model mapped to OWASP ASI01-10; controls with attack tests | "The LLM is an untrusted component; the boundary is capabilities, sandboxing and approval," with a concrete injection scenario | `docs/04`, `tests/security/`, `docs/security-review.md` |
| **API and tool integration** | Most agent work is integration | OpenAI-compatible multi-provider client; MCP server and client | Tool calling on the wire; MCP's host/client/server roles; why enforce on the server | `models/`, `tools/mcp_server.py` |
| **Python architecture and typing** | Most AI engineering is Python | Typed, layered codebase; Protocols; Pydantic contracts; pyright clean | Why Protocols for the model layer; TypedDict state vs Pydantic contracts | The code itself, CI badge if added |
| **Workflow orchestration** | Production agent systems are workflows | LangGraph graph with routing, fan-out, revision loop | State machines, reducers, super-steps, deterministic coordinator, delegation depth | `graph/`, architecture diagram |
| **Reliability and fault tolerance** | Providers fail, quotas run out, processes die | Crash/resume test; quota pause; retry layering; idempotent apply | Checkpointing, idempotency, retry multiplication, graceful degradation | `tests/integration/test_recovery*.py` |
| **Testing and evaluation** | The skill most often called underbuilt | Deterministic test suite with fakes; golden set with hidden tests; baseline comparison | Testing orchestration vs evaluating models; why hidden tests; your own baseline numbers | `docs/evaluation-results.md` |
| **Observability and debugging** | Non-deterministic systems need traces | Structured logs with run context; hash-chained audit log; per-node usage | What you log, what you never log, tamper evidence | `observability/`, a sample report |
| **AuthN, AuthZ and permissions** | Agents act on behalf of users | Capability policy, approval separation; optional API with keys and tenant isolation | Capability vs RBAC; who may approve; least privilege for agents | `tools/policy.py` |
| **Cost-aware architecture** | Agent calls multiply; bills surprise teams | Budgets, rate limiting, replay caching, cost-equivalent metrics | Why budget checks precede calls; calls multiply across agents, tools, revisions and retries | Usage tables in the eval results |
| **Responsible autonomy** | Teams need engineers who know when not to automate | Bounded workflow; human gates; the "agents worth it?" analysis | Why not a swarm; where human judgment is required | `docs/00`, `docs/decision-log.md` |

## 3. Who does what (the honest split)

| Area | You implement | Claude Code helps implement | You must explain in an interview |
| --- | --- | --- | --- |
| Model layer | Contracts, Protocol, fake core, budget ledger, retry policy | Provider client, recorder, replay, helpers | Tool-calling protocol, retries, budgets |
| Tools | Path jail, policy, tool loop, server-side checks | Tool implementations, MCP wiring, path corpus | Injection, least privilege, MCP security |
| Orchestration | State schema, routers, dispatch, merge rules | Node wiring, prompts, stub and fake scenarios | Graph semantics, coordinator design, why 3 LLM roles |
| Sandbox | Validation rules, docker flags | Dockerfile, runner, parsing | Isolation layers and their limits |
| Recovery | Crash test design, idempotency, error mapping | Checkpointer wiring, CLI | Durable execution, interrupts, idempotency |
| Evaluation | Metrics, some golden tasks, the write-up | Runner, remaining tasks | Your results and their limitations |
| Security | Payloads, patterns, threat model updates | Remaining tests, scanners | Three attack scenarios end to end |

Claiming only what you wrote and can explain is itself a professional signal. In interviews, say plainly that you used an AI assistant for scaffolding and tests, and show that you own the design.

## 4. Turning it into interview stories

Prepare four stories (situation, problem, decision, result), each backed by the repository:

1. **A security decision:** why the test runner is not an agent, and how the sandbox flags map to threats.
2. **A reliability decision:** retry layering, and the quota-exhaustion pause and resume.
3. **An evaluation result:** your baseline comparison, especially if the result surprised you.
4. **A simplification:** removing the architecture agent and LLM supervisor, and why fewer agents was the better design.

## 5. What not to overclaim

- This is a learning system on a fixture repository, not a production coding agent.
- Free-tier models are weaker than frontier models; your evaluation numbers reflect that.
- Docker isolation is adequate for the lab; say what production would add.
