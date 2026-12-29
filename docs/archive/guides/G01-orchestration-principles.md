# G01: Orchestration principles

> **Archived 2026-12-29.** Reference only; the current plan is in `docs/06-roadmap.md`. See `docs/archive/README.md`.

This guide covers what orchestration actually is, who should own control flow, and why a bounded workflow beats an autonomous swarm for most real systems. It is framework-neutral; later guides map these ideas onto LangGraph.

As of 2026-12-23. Status: planned. Related tasks: Phase 0 review. See also: G04 (the LangGraph mapping).

## Learning objectives

- Distinguish workflows, agents and multi-agent systems by **who decides what happens next**.
- Explain orchestration as a state machine with LLM-powered transitions in specific places.
- Compare coordination patterns (orchestrator-workers, supervisor, handoffs, blackboard, message passing, A2A) and their failure modes.
- Justify each agent in a design by responsibility, context and capability, not by headcount.
- Explain why the coordinator in this project is code.

## Prerequisites

- The course's Week 1 workflow patterns and Week 4 LangGraph basics.
- `00-project-brief.md` and `01-architecture.md`.

## Concepts

### 1. The one question: who owns control flow?

| System | Who decides the next step | Example |
| --- | --- | --- |
| Program | Code | A normal backend |
| Workflow with LLM steps | Code; the LLM fills in content | "Summarise, then classify, then route by class" |
| Agent | The LLM, in a loop with tools, until it stops | A tool-calling loop |
| Multi-agent system | Several LLM loops plus *something* coordinating them | Our orchestrator |

Every agentic design is a decision about **where to hand control to a model and where to take it back**. Hand control over where judgment is needed and errors are cheap. Take it back where correctness, safety or cost matter.

In this project:

- The model decides *which files to read* (planner), *what code to write* (implementer) and *whether the result is acceptable* (reviewer).
- Code decides *what happens next*, *when to stop* and *what is allowed*.

### 2. Orchestration is a state machine

Strip away the framework and an orchestrator is:

- **State:** everything known about the run (issue, plan, patches, reviews, budget).
- **Steps:** functions that read state and return updates.
- **Transitions:** rules choosing the next step from the current state.
- **Persistence:** saving state between steps, so the run survives crashes and pauses.

You built this before. Pet Adoption's adoption workflow is a state machine with guarded transitions and transactions. The difference here is that some steps are non-deterministic (LLM calls), so the transitions must be robust to bad step output: validate, retry with a bound, or stop.

### 3. Coordination patterns

| Pattern | How it works | Strength | Failure mode |
| --- | --- | --- | --- |
| **Prompt chaining** | Fixed sequence of LLM steps | Simple, predictable | No adaptivity |
| **Routing** | A classifier step picks a branch | Cheap specialization | Misroutes |
| **Orchestrator-workers** | A coordinator splits work and dispatches workers, then merges | Parallelism, narrow worker context | Bad splits; merge conflicts |
| **Evaluator-optimizer** | Generate, critique, revise | Quality improvement | Endless loops, sycophantic critics |
| **LLM supervisor** | A model chooses which agent runs next | Flexible | Runaway loops, budget burn, hard to test |
| **Handoffs** | Agents transfer control to each other (OpenAI Agents SDK) | Natural for conversations | Control flow emerges from prompts; hard to bound |
| **Agents as tools** | One agent calls another as a tool | Hierarchy, encapsulation | Nested budgets, hidden depth |
| **Blackboard / shared state** | Agents read and write typed artifacts on shared state; a controller schedules them | Auditable, testable | Requires upfront contracts |
| **Message passing** (AutoGen Core) | Agents exchange messages through a runtime | Decoupled, distributable | Hard to see global state; message injection |
| **A2A protocol** | Standard for agents across services or organisations to discover each other and exchange tasks | Interoperability | Trust between organisations; out of scope here |

**Our design** combines orchestrator-workers (planner -> implementers), evaluator-optimizer (reviewer -> revision) and a blackboard (typed state), with a **code coordinator** instead of an LLM supervisor.

### 4. Justifying an agent

A separate agent is justified when at least one of these holds:

1. **Different capabilities.** It needs tools others must not have, or must lack tools others have (the reviewer has none).
2. **Different context.** It works better with a narrower or fresher context (an implementer sees one subtask; the reviewer doesn't see the implementer's reasoning).
3. **Independence.** Its value comes from not sharing the producer's biases (review).
4. **Parallelism.** Independent work can run concurrently.

If none holds, it is a prompt section, not an agent. That is why the "architect" became part of the planner's output.

### 5. Bounded autonomy

Autonomy is a dial, not a switch. Bound it along these axes:

| Axis | Our bound |
| --- | --- |
| Iterations | Max tool calls per turn; max revisions |
| Delegation depth | 1 (workers cannot dispatch) |
| Capabilities | Read-only tools; no shell; sandboxed tests |
| Resources | Calls, tokens and time per run; daily cap |
| Irreversible actions | Human approval bound to a hash |

### 6. Why not a swarm

Swarms look impressive, but they multiply calls, make failures correlated and non-reproducible, and are almost impossible to evaluate or secure. Real systems tend to converge on workflows with a few agentic steps. The skill employers want is placing those steps well.

## Architecture

```mermaid
flowchart LR
  subgraph code[Code owns]
    route[Routing] --- stop[Stopping] --- perms[Permissions] --- budget[Budgets]
  end
  subgraph llm[Model owns]
    explore[Which files to read] --- write[What code to write] --- judge[Is it acceptable?]
  end
  llm -- typed artifacts --> code
  code -- narrow context + allowed tools --> llm
```

## Implementation tasks

None in this guide. It prepares Phase 3 (T3.1-T3.5) and is revisited at every phase review.

## Code examples

The whole coordinator, as a preview of T3.3, is a plain function:

```python
def route_after_review(state: OrchestratorState, budget: BudgetSnapshot) -> str:
    last = state["reviews"][-1]
    if last.verdict == "pass" and state["test_result"].passed:
        return "approve_apply"     # first: approval needs no further model call
    if budget.exhausted:
        return "report"
    if no_progress(state["attempts"]):
        return "report"
    if state["iteration"] >= budget.max_revisions:
        return "report"            # the hard bound
    return "dispatch"

def no_progress(attempts: list[Attempt]) -> bool:
    if len(attempts) < 2:
        return False
    prev, last = attempts[-2:]
    return last.patch_sha256 == prev.patch_sha256 or (
        last.failing_tests == prev.failing_tests and last.issue_keys == prev.issue_keys)
```

*Corrected 2026-12-29 (ADR-011).* The first version checked the budget first, which discarded a passing change that used the last call. It also compared the reviewer's issue texts, so a reworded issue looked like progress.

This is the entire "intelligence" of the coordinator, and that is the point. It is readable, testable in a table, and cannot be persuaded.

## Design decisions, alternatives and trade-offs

| Decision | Alternative | Trade-off |
| --- | --- | --- |
| Code coordinator | LLM supervisor | Lose flexibility for unforeseen situations; gain determinism, testability and budget safety. Unforeseen situations become "stop and report" |
| Typed blackboard | Agents chatting | Lose emergent collaboration; gain validation, audit and a smaller injection surface |
| Three LLM roles | Six or more | Fewer perspectives; far fewer calls and simpler evaluation |
| Revision loop with a "no progress" stop | Unlimited revisions | Some fixable tasks stop early; no runaway |

## Common mistakes

- Adding agents to look sophisticated rather than for capability, context, independence or parallelism.
- Letting the model decide when to stop without a hard limit.
- Passing whole conversation histories between agents (cost, leakage, injection carry-over).
- Treating "the reviewer said pass" as proof. It is evidence, weighed by code and by a human.
- Confusing a framework's agent abstraction with the underlying idea.

## Security considerations

Control flow owned by a model is control flow an attacker can influence through injected text. Every place where a model chooses the next step is an attack surface. Keeping routing in code shrinks the surface to "what content the model produces", which validation, sandboxing and review can contain. (OWASP ASI01 goal hijack, ASI10 rogue agents.)

## Testing requirements

Routing functions must be pure and table-tested (T3.3). Every coordination path needs a fake-model scenario.

## Acceptance criteria

You can draw the graph from memory and justify every LLM role with at least one of the four criteria.

## Review questions

1. What is the difference between a workflow and an agent, in terms of control flow?
2. Name the four reasons that justify a separate agent. Which applies to the reviewer?
3. Why is the coordinator not an LLM? What do we lose?
4. What is the blackboard pattern, and why does it help security?
5. What does "delegation depth 1" mean here, and how is it enforced?
6. When would an LLM supervisor be the right choice?

## Practical exercises

1. Draw the coordination pattern of the course's Week 6 trading floor and identify where an injection could change control flow.
2. Write the routing table for `route_after_review` as rows: inputs -> expected output. You will reuse it as tests in T3.3.
3. Argue for adding an "architect" agent. Then decide what evaluation result would convince you (this becomes T8.4).

## Interview questions

**Q: How do you decide whether a problem needs an agent?**
Start with the simplest thing: a single LLM call or a fixed workflow. Use an agent loop only where the steps can't be known in advance, and give it tools, bounds and an evaluation.
- Follow-up: *And multiple agents?* Only for different capabilities, different context, independence or parallelism. Otherwise it is one agent with a better prompt.

**Q: Why not let an LLM supervise the other agents?**
It turns control flow into something prompts can influence, makes runs non-reproducible and burns budget in loops. A code coordinator over typed results is testable and safe. Unforeseen cases stop and escalate to a human.
- Follow-up: *Isn't that less capable?* It is less flexible. For engineering tasks with approval requirements, predictability is worth more.

**Q: How do your agents communicate?**
Through validated, typed artifacts on shared state, not free-form chat. The reviewer only sees artifacts, never the implementer's reasoning, which preserves independence and limits inter-agent injection.
- Follow-up: *What does that cost?* Upfront contract design, and less emergent behaviour.
