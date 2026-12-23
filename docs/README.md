# Documentation index

As of 2026-12-23. Planning is complete; implementation has not started.

## Reading order

Read the first four documents before writing any code (about 2 hours in total). Read the rest when a task points to them.

| # | Document | What it gives you | When to read |
| --- | --- | --- | --- |
| 1 | [00-project-brief.md](00-project-brief.md) | The concept, the critique of the original idea, v1 scope | Now |
| 2 | [01-architecture.md](01-architecture.md) | Agents and their responsibilities, the graph, state, directory layout | Now |
| 3 | [06-roadmap.md](06-roadmap.md) | Phases, pacing, cut lines, how to pause | Now |
| 4 | [04-security-and-threat-model.md](04-security-and-threat-model.md) | Threats, trust boundaries, controls by milestone | Now, then again at every phase review |
| 5 | [02-technology-selection.md](02-technology-selection.md) | Why LangGraph, why each dependency, Python notes | Before T0.1 |
| 6 | [03-providers-and-cost-control.md](03-providers-and-cost-control.md) | Free tiers (verified 2026-12-23), budgets, caching, quota exhaustion | Before Phase 1 |
| 7 | [05-testing-and-evaluation.md](05-testing-and-evaluation.md) | Test layers, fakes and replay, the eval set | Before Phase 1 |
| 8 | [07-backlog.md](07-backlog.md) | Numbered tasks with acceptance criteria and ownership | Every session |
| 9 | [08-claude-code-prompts.md](08-claude-code-prompts.md) | One focused prompt per task | Every session |
| 10 | [09-career-relevance.md](09-career-relevance.md) | Why employers care, what to show, what to explain | At each phase review |
| 11 | [10-postponed-topics.md](10-postponed-topics.md) | What you can safely ignore for now, and when to revisit | When tempted to add scope |
| - | [setup.md](setup.md) | Planned environment and setup commands | T0.1 |
| - | [decision-log.md](decision-log.md) | Architecture decision records (ADRs) | When a decision changes |
| - | [progress.md](progress.md) | Where you stopped, next step, open questions | Start and end of every session |

## Learning guides

The guides teach the concepts behind each phase. Each starts from the general orchestration principle and then shows how LangGraph (or MCP, Docker, ...) implements it, so the knowledge transfers beyond one framework.

| Guide | Phase | Topic |
| --- | --- | --- |
| [G01](guides/G01-orchestration-principles.md) | Before Phase 1 | Workflows vs agents, who owns control flow, state machines, bounded autonomy |
| [G02](guides/G02-model-layer-and-providers.md) | 1 | The tool-calling protocol on the wire, structured output, provider abstraction, retries, budgets |
| [G03](guides/G03-tools-permissions-and-mcp.md) | 2 | Tools as capabilities, path jails, policy enforcement, MCP servers and clients |
| [G04](guides/G04-state-routing-and-parallelism.md) | 3 | Graph state, reducers, conditional routing, fan-out/fan-in with `Send`, subgraphs |
| [G05](guides/G05-sandboxed-execution.md) | 4 | Running untrusted code: containers, limits, patch validation |
| [G06](guides/G06-persistence-hitl-and-recovery.md) | 5 | Checkpoints, durable execution, `interrupt()`, idempotency, failure recovery |
| [G07](guides/G07-observability-and-evaluation.md) | 6 | Structured logs, audit trails, golden tasks, measuring whether agents help |
| [G08](guides/G08-agent-security-in-depth.md) | 7 (and throughout) | Prompt injection, attack scenarios as tests, red-teaming your own system |

## How the documents relate

```mermaid
flowchart LR
  brief[00 Brief] --> arch[01 Architecture]
  arch --> roadmap[06 Roadmap]
  roadmap --> backlog[07 Backlog]
  backlog --> prompts[08 Prompts]
  backlog --> guides[Guides G01-G08]
  threat[04 Threat model] --> backlog
  tech[02 Tech] --> arch
  prov[03 Providers + cost] --> arch
  test[05 Testing + eval] --> backlog
```

## Working with Claude Code

Claude Code is a tutor and assistant here. `CLAUDE.md` at the repository root encodes the rules: read the docs first, do one task per prompt, explain decisions, add tests with every task, and never execute generated code outside the sandbox. Each backlog task labels its parts:

- **[YOU]**: you write this part yourself. Claude Code explains and reviews.
- **[CC]**: Claude Code may write it (scaffolding, fixtures, boilerplate tests). You review it.
- **[EXPLAIN]**: you must be able to explain this in an interview without notes.
