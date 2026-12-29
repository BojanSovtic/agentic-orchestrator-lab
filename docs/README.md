# Documentation index

As of 2026-12-29. Planning is complete; S1.1 is implemented.

## What to read

**Every session:** [progress.md](progress.md), then the current item in [07-backlog.md](07-backlog.md), then the newest document in `learning/`.

Everything else is reference. Read it when a session points to it.

| Document | What it gives you |
| --- | --- |
| [progress.md](progress.md) | Where we stopped, next step, open questions |
| [06-roadmap.md](06-roadmap.md) | Stages, session shape, stopping points, how to pause |
| [07-backlog.md](07-backlog.md) | One item per session |
| [decision-log.md](decision-log.md) | Architecture decision records (ADRs) |
| [00-project-brief.md](00-project-brief.md) | The concept, the critique of the original idea, scope |
| [01-architecture.md](01-architecture.md) | Roles, workflow, coordinator rules, state, trust boundaries |
| [04-security-and-threat-model.md](04-security-and-threat-model.md) | Threats, controls, and the stage that builds each one |
| [05-testing-and-evaluation.md](05-testing-and-evaluation.md) | Test layers, fakes and replay, security tests, evaluation |
| [02-technology-selection.md](02-technology-selection.md) | Why each dependency, and when it is added |
| [03-providers-and-cost-control.md](03-providers-and-cost-control.md) | Free tiers, budgets, quota exhaustion. Needed from Stage 7 |
| [setup.md](setup.md) | Environment and commands |
| [09-career-relevance.md](09-career-relevance.md) | Why employers care, what to explain |
| [10-postponed-topics.md](10-postponed-topics.md) | What to ignore for now, and when to revisit |
| [CONVENTIONS.md](CONVENTIONS.md) | Document types and the learning document format |

`learning/` holds one document per feature that already works. The first is [01: the agent loop](learning/01-agent-loop.md).

`archive/` holds the first plan, the old prompts and the guides G01 to G08. You don't need to read it. See [archive/README.md](archive/README.md).

## Working with Claude Code

Claude implements, tests and explains. The owner reviews, questions and decides. The rules are in `CLAUDE.md` at the repository root; the session shape and the learning levels (Own, Follow, Skim) are in [06-roadmap.md](06-roadmap.md).
