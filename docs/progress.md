# Progress

Updated at the end of every session.

## Current state

- **Stage:** 1. S1.1 is implemented: a bounded agent loop with a scripted fake model. No real model, no real tools.
- **Last session:** 2026-12-29: S1.1. uv 0.14.0 and Python 3.13.18 installed; loop, tests and `learning/01-agent-loop.md` written.
- **Checks:** 6 tests pass, none skipped; `ruff check`, `ruff format --check` and `pyright` (strict) pass. Four controls were removed one at a time on a temporary copy, and each time the matching test failed.
- **To understand (Own):** who controls each stop condition; why an unknown tool is an error message and not a crash.
- **Next step:** S1.2, output validation and event log (`07-backlog.md`). It adds Pydantic, the first runtime dependency.

## Open questions

- S1.1: the owner's answers to the two questions at the end of the learning document.
- S1.2: what must the event log never contain? The name of an unknown tool is text chosen by the model, and it is logged without a size limit.
- Before the first tool with side effects: should a tool requested on the last turn still run, although the model never sees the result?
- S2.1: check paths on each call, or use a prebuilt index? (ADR-012)
- S6.2: does Docker Desktop run comfortably on this machine?
- S7.2: current free-tier limits; can keys be created from the owner's country; do tool calls survive the provider's compatibility endpoint?
- S7.2: read the "Unpaid Services" section of Google's Gemini API terms before sending any code.

## Topics to revisit

None yet. Wrong or partial answers to questions are noted here and never block progress.

## Log

| Date | Item | Note |
| --- | --- | --- |
| 2026-12-23 | Planning | Project created as a sibling of Pet Adoption; docs, backlog and guides written; local git initialised |
| 2026-12-29 | Review | Reviewed the plan and an earlier reference project; new ownership model and curriculum (ADR-008 to ADR-014); old guides, prompts, roadmap and backlog archived |
| 2026-12-29 | S1.1 | Project setup, bounded loop, scripted model, minimal event log, six tests |
