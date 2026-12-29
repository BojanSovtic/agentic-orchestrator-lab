# 06: Learning roadmap

This document covers the stages, the shape of a session, stopping points, and how to pause.

As of 2026-12-29. Replaces the first roadmap, archived in `archive/06-roadmap-v1.md` (see ADR-008 to ADR-010).

## 1. Pacing

- **Budget:** about 2 hours a week, sometimes less. It is a budget, not a quota.
- **The limit is review, not typing.** Claude implements. A session adds at most about 150 lines of non-test code, so that the owner can read and understand it.
- **Every session ends with passing tests and a clear next step.** Pausing costs nothing.
- **Low-energy week:** do only the recap or read one learning document. A session can be split over several weeks.

## 2. A typical session

| Step | Time | What happens |
| --- | --- | --- |
| Recap | 10 min | Where we are, and one question from last time |
| Decide | 15 min | The problem and one real design choice |
| Build | | Claude implements and tests |
| Review | 60 min | The owner reads the learning document beside the code and asks questions |
| Predict and break | 25 min | The owner predicts a test result; then a control is removed to see what fails |
| Close | 10 min | Progress and open questions are recorded |

## 3. Learning levels

| Level | Meaning |
| --- | --- |
| **Own** | Can explain it, its alternatives and how it fails, in their own words |
| **Follow** | Can follow it with the document open |
| **Skim** | Knows what it is for |

At most three parts per session are marked Own. Implementation responsibility is separate: it is Claude's by default.

## 4. Stages

Every stage includes security and reliability work. Only Stage 7 uses a real model.

| Stage | Sessions | Built by Claude | Decided together | The owner can explain | What we break |
| --- | --- | --- | --- | --- | --- |
| 1. Agent loop | 2 | Loop, two tools, output validation, event log, scripted model | What happens at the turn limit (decided: ADR-014) | Who controls each stop condition | Remove the turn limit |
| 2. Trust boundaries | 3 | Short threat model, safe file access, default-deny policy, injection tests | What each role may do | Why permissions protect and prompts do not | Remove the policy check and watch the canary leak |
| 3. Reliable calls and side effects | 4 | Timeouts, cancellation, retries, shared budget, idempotent write tool | Which failures are safe to retry | Why a timeout does not mean "nothing happened" | Lose a reply after the write succeeded |
| 4. Coordinator | 3 | Single-agent baseline, then a hand-written coordinator with planner, implementer and reviewer | Whether each role earns its place | How state, transitions and partial failure work | Fail one worker mid-run |
| 5. Recovery and approval | 4 | SQLite journal, resume, hash-bound single-use approval, idempotent apply | What needs approval, and how long it stays valid | How a run survives a crash without repeating an effect | Crash at each step; change a patch after approval |
| 6. Untrusted code | 2 | Patch validator, locked-down Docker runner | Which files a patch may never touch | What a sandbox does and does not protect | Forge a passing test result |
| 7. Evidence | 3 | Traces, replay, repeated evaluation on unseen tasks, one provider adapter | What "good" means, and which metrics count | What the results prove, and what they do not | Change a prompt and watch replay fail |
| 8. LangGraph | 2 | A port of the coordinator, run against the same behaviour tests | When we would choose the framework | What it replaces, and what stays our job | Interrupt and resume in both versions |

Total: 23 sessions. At one a week that is about six months; longer with breaks is fine.

### A stage is complete when

- its tests pass, and the key ones fail when their control is removed;
- its learning documents match the code;
- the owner and Claude have talked through the Own items.

Wrong or partial answers never block progress. The topic is noted in `progress.md` and revisited later.

## 5. Good stopping points

| After | What exists |
| --- | --- |
| Stage 3 | A tested agent loop with real permissions, attack tests, and safe retries and side effects |
| Stage 5 | A hand-written coordinator that survives crashes and needs human approval |
| Stage 7 | Sandboxed execution and an honest comparison with a single agent |

## 6. Resuming after a pause

1. Read `progress.md`.
2. Run the default tests. Green confirms that the environment still works.
3. Re-read the latest learning document.
4. Start the next step.

After a pause of months, re-check provider quotas (`03`) and library versions (`02`) before the stages that use them.
