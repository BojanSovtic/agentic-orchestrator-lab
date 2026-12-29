# 00: Project brief

This brief covers what we are building, why it is scoped the way it is, and what v1 contains.

As of 2026-12-29. The concept is unchanged; the order of work, the scope and the way of working were revised (ADR-008 to ADR-010).

## 1. Starting point

### What already exists

| Material | Where | Relevance |
| --- | --- | --- |
| Previous research: "Learning agent orchestration in TypeScript for free" (2026-12-18) | Claude Doc in the owner's claude.ai account | Provider quotas (still mostly valid, re-verified in `03`), the recommendation to keep the coordinator in code, budgets, the evaluation idea. Its TypeScript and "skip MCP / no code execution" scope is replaced here |
| Udemy "AI Engineer Agentic Track: The Complete Agent & MCP Course" (6 weeks) | Owner's Desktop | Introductory material already covered (table below) |
| Pet Adoption learning notes | `pet-adoption-system/docs/learning/` (read only, not modified) | Documentation style: as-of dates, decisions and trade-offs, interview Q&A, glossary, plain English without em dashes. Also relevant knowledge to reuse: RBAC vs ownership vs business rules, the hash-chained audit log, rate limits |

### Already covered (don't repeat, build on it)

| Topic | Covered in the course | What this project adds |
| --- | --- | --- |
| Tool calling basics, chat loop | Week 1 | The wire protocol in detail, budgets, loop termination, untrusted tool output |
| Workflow patterns (chaining, routing, parallelization, orchestrator-workers, evaluator-optimizer) | Week 1 Day 2 | Implementing them with real state, persistence, failure handling and tests |
| Async Python, `asyncio.gather` | Week 2 | Structured concurrency inside a graph, rate limits across parallel branches |
| OpenAI Agents SDK: handoffs vs agents-as-tools, guardrails | Week 2 | Why we keep the coordinator in code instead, and why guardrails are not a security boundary |
| Pydantic structured outputs | Weeks 2-3 | Pydantic models as contracts at every trust and agent boundary, validation failures as routing signals |
| CrewAI roles, tasks, memory, code execution | Week 3 | Why a high-level role abstraction hides the orchestration you want to learn. Safe code execution |
| LangGraph state, reducers, nodes, edges, super-steps, checkpointing (SQLite), tool nodes, worker-evaluator loop, LangSmith | Week 4 | Runtime context vs state, `Send` fan-out, subgraphs, `interrupt()` with idempotent side effects, crash recovery, retry layering, testing graphs deterministically |
| AutoGen Core message passing, distributed runtime | Week 5 | Agent communication through typed contracts on a shared state, and its security implications (insecure inter-agent communication) |
| MCP hosts, clients, servers, building a server, marketplace security warning | Week 6 | Least-privilege file tools, a capability policy, and attack tests against them. Our own MCP server is optional (O9) |

The course gave breadth across five frameworks. This project gives depth by building the orchestration by hand first and then comparing it with LangGraph, plus the engineering the course mostly skipped: security, testing, recovery, evaluation and cost control.

## 2. The original concept, assessed critically

The requested concept was an "Agentic Software Engineering Orchestrator": it receives a GitHub issue, then a planner, architect, implementers, tester and reviewer coordinate to change code, with human approval and a final report.

The concept is good for learning, because it needs every capability on the wish list: delegation, parallelism, tools, state, approval, retries, evaluation and security. But in its full form it is too ambitious and partly unsafe:

| Problem | Why it matters | What we do instead |
| --- | --- | --- |
| **Free-tier throughput.** Groq's free plan allows 100 requests a day per model, OpenRouter's free models 50 a day, and Gemini's free figures are no longer published. A realistic multi-agent run needs 10 to 30 model calls | Only a handful of live runs per day are possible. Development cannot depend on live calls | Fake and replayed models are the default. Live runs are rare, budgeted events. Small context per call |
| **Real repositories and GitHub credentials** | One prompt injection in an issue could make an agent leak a token or push malicious code. That is a real attack class, not a hypothetical one | A fixture repository inside this project. GitHub only later, read-only first, against a throwaway repository |
| **Agents that run commands** | Arbitrary command execution on your Windows host is the worst-case vulnerability | No shell tool at all. Tests run only through a fixed, deterministic sandbox runner in Docker |
| **Too many LLM agents** (planner, architect, several implementers, tester, reviewer, coordinator) | Every extra LLM role costs calls, adds failure modes and makes evaluation harder. Several roles need no judgment at all | Three LLM roles. The coordinator, test runner and reporter are ordinary code |
| **"Autonomous" coordination** (an LLM supervisor decides what happens next) | LLM supervisors are how loops run away and budgets burn. They are also hard to test | The coordinator is a deterministic routing function over typed results and remaining budget |

### Is a swarm better? No.

A bounded workflow is more reliable and teaches more. Most production agentic systems are workflows with LLM steps in specific places, not free-roaming swarms. You learn more from deciding exactly where judgment is needed than from adding agents.

## 3. Recommended concept: the bounded change orchestrator

The system takes a change request for the fixture repository and returns either an approved, tested patch on a branch of an isolated copy, or a clear explanation of why it stopped.

```mermaid
flowchart LR
  issue[Issue file, untrusted] --> orch[Orchestrator]
  repo[Fixture repo, copied per run] --> orch
  orch --> report[Report: plan, diff, tests, review, decisions, open issues]
  orch --> branch[Branch in the run's copy, only after human approval]
```

### Roles and why each exists

| Role | Kind | Responsibility | Why it is separate |
| --- | --- | --- | --- |
| **Coordinator** | Code (graph routing) | Owns control flow, budgets, stop conditions, revision decisions | Control flow must be deterministic, testable and impossible to talk out of its limits |
| **Planner** | LLM, read-only tools | Investigates the code, writes a typed plan: subtasks, files each may touch, acceptance criteria | Needs exploration tools and a broad view. Its output is a contract other roles depend on. Absorbs the "architecture agent" (see below) |
| **Implementer** (1 to 3 parallel instances) | LLM, read-only tools | Proposes a unified diff for one subtask, including tests | Narrow context per subtask saves tokens and teaches fan-out. Proposing text is safe; applying it is a separate, deterministic step |
| **Test runner** | Code + Docker | Applies the patch to an isolated copy, runs pytest in a locked-down container | Running tests needs no judgment. Making it an "agent" would add a command-execution risk for no benefit |
| **Reviewer** | LLM, no tools | Independently judges the diff against the issue, plan and test results. Returns pass or specific issues | Independence: it never sees the implementer's reasoning, only artifacts. It can use a different provider to reduce correlated errors |
| **Human** | Person | Approves the plan (optional) and approves applying the patch | Sensitive and externally visible actions need a human. The human is the only source of approval |
| **Reporter** | Code | Builds the final report from state and the audit log | A report used for audit must be factual. An LLM summary may be added but never replaces the facts |

**Why there is no separate architecture agent.** It would read the same files as the planner and produce an overlapping opinion, doubling calls. Architecture concerns become a required section of the planner's output (risks, affected modules, compatibility). An optional later experiment (O4) adds a "plan critic" and measures whether it improves results. That is the right way to add an agent: as a hypothesis you test.

**Agent-to-agent communication.** Agents do not chat with each other. They communicate through typed artifacts on shared state (plan, patches, test results, review issues). Each artifact is validated with Pydantic, attributed to its producer and checkpointed. This is the "blackboard" pattern. It is less flashy than free conversation, but you can test, secure and audit it. The archived guide G01 compares it with message passing, handoffs and A2A.

## 4. v1 scope

**In v1 (Stages 1 to 7; Stage 8 adds the LangGraph comparison):**

- CLI: `run`, `resume`, `approve`, `eval`
- Model layer: fake, replay and one OpenAI-compatible provider; budgets, retries
- Read-only workspace tools with a path check and a default-deny capability policy
- Hand-written coordinator: single-agent baseline first, then planner, parallel implementers, sandboxed tests, reviewer, revision loop, two approval gates, report
- SQLite journal, crash recovery, idempotent side effects
- Correlated event log and token accounting
- Golden evaluation set with hidden tests, a comparison with the baseline, and injection tests

**Out of v1 (see `10-postponed-topics.md` and the optional extensions in `07-backlog.md`):** a second provider, our own MCP server, a hash-chained audit log, real GitHub access, web UI, HTTP API and multi-user auth, long-term memory and vector stores, A2A protocol, hosted tracing, CI pipelines, deployment, local models.

## 5. Success definition

v1 is done when you can do all of these:

1. Run the full workflow end to end with fake models, with no network access, in under a minute, with deterministic results.
2. Run it live on one golden task within budget, and resume it after killing the process mid-run.
3. Show that every red-team scenario is blocked, and say which control blocks it.
4. Show an evaluation table comparing the multi-agent workflow with a single-agent baseline, and argue honestly whether the extra agents were worth it.
5. Explain every box in the architecture diagram, and what would change for production.
