# Agentic Orchestrator Lab

A learning project for designing, securing, testing and operating a multi-agent system in Python.

The system is a **bounded change orchestrator**. It takes a software change request (an "issue") for a small fixture repository and coordinates a few specialized agents:

- A planner investigates the code with read-only tools.
- Implementers propose patches in parallel.
- A Docker sandbox runs the tests.
- An independent reviewer judges the result.
- A human approves before anything is applied.

The output is an auditable report of decisions, changes, tests and unresolved issues.

It is deliberately **not** an autonomous coding agent loose on real repositories. The point is to learn how orchestration, permissions, sandboxing, recovery, evaluation and cost control work, and why each one is needed.

> Status: **Stage 1 in progress: the agent loop works with a fake model** (as of 2026-12-29). The system described above is the goal, not the current state. Start at [docs/progress.md](docs/progress.md).

## What this project is and is not

| It is | It is not |
| --- | --- |
| A bounded workflow: a deterministic coordinator and three LLM roles | An agent swarm or a self-directing "AI developer" |
| Runnable at $0 with free inference tiers, and fully testable with no API key at all | Dependent on paid APIs, a GPU, Ollama or local models |
| Run against a fixture repository inside this project | Connected to real repositories, credentials or production systems |
| Security-first: least-privilege tools, sandboxed execution, human approval, event log | A demo with security added at the end |
| Independent of every other project on this machine | Part of the Pet Adoption application |

## Stack (justified in [docs/02-technology-selection.md](docs/02-technology-selection.md))

Python 3.13, uv, Pydantic (contracts), SQLite (journal), Docker (sandbox), pytest, ruff and pyright. The orchestration is written by hand first; LangGraph is added in Stage 8 for comparison.

## Documentation

Start with [docs/README.md](docs/README.md). It gives the reading order, and how the owner and Claude Code work together.

Quick links:

- [Project brief](docs/00-project-brief.md): the concept, why it is scoped this way, and what v1 contains
- [Architecture](docs/01-architecture.md)
- [Roadmap](docs/06-roadmap.md) and [backlog](docs/07-backlog.md)
- [Security architecture and threat model](docs/04-security-and-threat-model.md)
- [Setup](docs/setup.md)

## Quick start

There is no application to run yet, only the tests. With uv installed ([docs/setup.md](docs/setup.md)):

```powershell
uv sync
uv run pytest
```
