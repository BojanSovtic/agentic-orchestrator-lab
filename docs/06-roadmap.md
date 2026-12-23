# 06: Learning roadmap

This document covers phases, pacing, cut lines, and how to pause without losing direction.

As of 2026-12-23.

## 1. Pacing model

- **Budget:** about 2 hours a week on average. One **session** is 1.5 to 2.5 hours. The plan assumes about one session a week.
- **One objective per session.** Every session ends with green tests and an updated `progress.md`, so you can stop at any point.
- **Skipping weeks is normal.** Nothing in the plan depends on a calendar. A two-week pause costs one 15-minute resume (section 5).
- **Spaced review.** Every phase ends with a short review session (about 1 hour): answer the guide's review questions from memory, re-explain the architecture diagram aloud, update the threat model status, and practise 3 interview questions. Every third phase review also revisits the questions from two phases earlier.
- **Live API work is rare.** Most sessions need no API key at all.

## 2. Phases

Session counts are estimates for someone new to Python. Faster is fine; slower is fine.

| Phase | Objective | Tasks | Sessions | Guide | Cumulative |
| --- | --- | --- | --- | --- | --- |
| 0 | Environment and skeleton; read the core docs | T0.1-T0.2 | 2 | G01 | 2 |
| 1 | Model layer: contracts, fake model, budgets, one real provider, a second provider | T1.1-T1.5 + review | 5 | G02 | 7 |
| 2 | Tools and permissions: path jail, capability policy, tool loop, then MCP server and client | T2.1-T2.4 + review | 5 | G03 | 12 |
| 3 | Orchestration: state, planner, coordinator, parallel implementers, report | T3.1-T3.5 + review | 6 | G04 | 18 |
| | **Milestone v0.1: walking skeleton.** The full workflow runs with fakes; no code execution yet | | | | |
| 4 | Sandboxed execution: patch validator, Docker runner, tests in the graph | T4.1-T4.3 + review | 4 | G05 | 22 |
| 5 | Persistence, human approval, recovery | T5.1-T5.3 + review | 4 | G06 | 26 |
| | **Milestone v0.2: safe, resumable orchestrator.** Live run on one task; crash and resume | | | | |
| 6 | Observability and evaluation: logs, audit chain, golden set, baseline | T6.1-T6.3 + review | 4 | G07 | 30 |
| 7 | Security hardening and red team | T7.1-T7.3 + review | 3 | G08 | 33 |
| | **Milestone v1.0: evaluated and red-teamed** | | | | |
| 8 | Optional extensions: pick at most one at a time | T8.x | 2-4 each | | |

At one session a week, v0.1 arrives after about 4 months, v0.2 after about 6, and v1.0 after about 8. Each milestone is a complete, presentable stopping point.

## 3. Cut lines (if time gets short)

| If you stop after | You can credibly show |
| --- | --- |
| Phase 2 | A provider-agnostic model layer with budgets and retries; a least-privilege MCP tool server with attack tests. Already a strong, discussable security artefact |
| v0.1 (Phase 3) | Real multi-agent orchestration: typed contracts, deterministic coordinator, parallel fan-out, revision loop, all deterministic in tests |
| v0.2 (Phase 5) | Production-relevant reliability: sandboxed execution, durable checkpoints, human approval with idempotency, quota-exhaustion recovery |
| v1.0 (Phase 7) | Evaluation evidence, a baseline comparison and a red-team report: the full story |

**Minimum valuable path** (about 13 sessions, if you want a faster result first): T0.1, T0.2, T1.1, T1.2, T1.3, T2.1, T2.2, T2.3, T3.1, T3.2, T3.3, T3.5, plus one review. This gives a fake-model orchestrator with policy-checked, in-process tools (no MCP, no parallelism, no live calls yet). Then continue with T1.4, T2.4, T3.4 and onward.

## 4. What to postpone without guilt

See `10-postponed-topics.md`. Short version: GitHub, web UI, HTTP API, multi-user auth, long-term memory, vector search, A2A, hosted tracing, CI, deployment, local models and a second framework. None of them is needed to understand orchestration, and each can be added later onto a sound core.

## 5. Pausing and resuming

### At the end of every session (5 minutes)

Update `docs/progress.md`:

- **Done:** task ID and one line.
- **Where I stopped:** file and function, if mid-task.
- **Next step:** the very next concrete action.
- **Open questions:** things you didn't understand yet.

Commit (locally) with a message naming the task.

### Resuming after a pause (15 minutes)

1. Read `progress.md`.
2. Run `uv run pytest` (green confirms the environment still works).
3. Re-read the current task in `07-backlog.md` and the "Concepts" section of its guide.
4. Answer two review questions from the previous guide without looking.
5. Start the next step.

### If a pause becomes months

Before resuming, re-verify provider quotas (`03`) and library versions (`02`); both change. Expect to update the cassettes if prompts or models changed.

## 6. Balance with the rest of life

This project competes with your job search, health, exercise and personal time. It should lose that competition when necessary. If a week is busy, skip it. If a phase drags, use the cut lines. The only commitment is to leave the repository in a green state with a note on what's next.
