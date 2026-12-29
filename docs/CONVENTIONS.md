# Documentation conventions

## Document types

| Type | Location | Purpose |
| --- | --- | --- |
| Progress | `docs/progress.md` | Where we stopped. The only document updated every session |
| Backlog | `docs/07-backlog.md` | One item per session |
| Decision records | `docs/decision-log.md` | One short entry per decision: context, decision, alternatives, consequences |
| Learning documents | `docs/learning/NN-topic.md` | One per substantial feature, written after the code works |
| Design documents | `docs/00-...` to `docs/10-...` | What the system is and why. Updated when a decision changes |
| Archive | `docs/archive/` | The first plan and its guides. Not maintained |

## Learning document format

Aim for two pages. Each document covers these nine points, in this order, about the actual code:

```md
# NN: <Topic>
As of <YYYY-MM-DD>. Backlog item: <ID>. Own: <at most three parts>.

## Problem
## Concepts
## Architecture and responsibilities
## Decisions and alternatives
## Code walkthrough      (real files and functions; Python concepts compared with TypeScript)
## Security              (what a hostile model could attempt)
## Reliability           (timeout, retry, duplicate, crash, where relevant)
## Tests                 (what they prove, and what they do not)
## Questions and small experiments (optional)
```

## Rules

- **Planned vs verified.** Design documents describe plans until a stage implements them. Learning documents describe only code that exists, with real file paths and function names. Update them when that code changes.
- **Facts with dates.** Provider quotas, library versions and prices carry an "as of" date and a source. They change often.
- **Plain, direct English.** No em dashes or en dashes: use commas, colons, parentheses or a plain hyphen.
- **No secrets.** Use `<placeholders>`.
- **No repetition of introductory material** the owner already covered (see the "Already covered" table in `00-project-brief.md`). Link instead.
