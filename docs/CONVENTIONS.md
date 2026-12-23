# Documentation conventions

These conventions are adapted from the owner's Pet Adoption learning notes. One deliberate difference: those notes exclude exercises and study plans because they document an existing codebase. This project is learning-by-building, so guides do contain tasks, exercises and acceptance criteria. Tasks live in the backlog; guides link to them instead of repeating them.

## Document types

| Type | Location | Purpose |
| --- | --- | --- |
| Design documents | `docs/00-...` to `docs/10-...` | What the system is and why. Updated when a decision changes |
| Learning guides | `docs/guides/Gxx-...` | Concepts, framework mapping, exercises, interview preparation |
| Backlog and prompts | `docs/07-backlog.md`, `docs/08-claude-code-prompts.md` | What to do next and how to ask for help |
| Decision records | `docs/decision-log.md` | One short entry per decision: context, decision, alternatives, consequences |
| Progress | `docs/progress.md` | Where you stopped. The only document updated every session |

## Learning guide format

Every guide has these sections, in this order. A section may be short, but it is never missing.

```md
# Gxx: <Topic>
One-paragraph summary.
As of <YYYY-MM-DD>. Status: planned | verified against code. Related tasks: <IDs>. See also: <guides>.

## Learning objectives
## Prerequisites
## Concepts            (general principle first, then the framework mapping)
## Architecture        (diagram where useful)
## Implementation tasks (links to backlog IDs, not copies)
## Code examples
## Design decisions, alternatives and trade-offs
## Common mistakes
## Security considerations
## Testing requirements
## Acceptance criteria
## Review questions    (answer from memory at the phase review)
## Practical exercises
## Interview questions (Q, concise answer, one follow-up)
```

## Rules

- **Planned vs verified.** Before a phase is implemented, a guide's code examples are plans. After implementation, mark the guide "verified against code", update the examples to match the real code, and reference real file paths and function names.
- **Facts with dates.** Provider quotas, library versions and prices carry an "as of" date and a source. They change often.
- **Plain, direct English.** No em dashes or en dashes: use commas, colons, parentheses or a plain hyphen.
- **No secrets.** Use `<placeholders>`.
- **No repetition of introductory material** the owner already covered (see the "Already covered" table in `00-project-brief.md`). Link instead.
