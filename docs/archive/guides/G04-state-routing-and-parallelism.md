# G04: State, routing and parallelism in LangGraph

> **Archived 2026-12-29.** Reference only; the current plan is in `docs/06-roadmap.md`. See `docs/archive/README.md`.

This guide maps the orchestration principles from G01 onto LangGraph: typed state and reducers, the super-step execution model, conditional routing, runtime context, fan-out and fan-in with `Send`, and subgraphs.

As of 2026-12-23 (LangGraph 1.3.6). Status: planned. Related tasks: T3.1-T3.5. See also: G01, G06.

## Learning objectives

- Explain LangGraph's execution model (Pregel-style super-steps) and why reducers exist.
- Separate checkpointed state from runtime dependencies with `context_schema`.
- Write conditional routers as pure functions.
- Fan out with `Send`, fan in with a reducer, and handle conflicts and partial failures.
- Decide when a subgraph is worth it.

## Prerequisites

- G01; course Week 4 (state, reducers, nodes, edges, super-steps, checkpointing).
- Phases 1-2 done.

## Concepts

### 1. The execution model: super-steps

LangGraph runs a graph in **super-steps** (from Google's Pregel model):

1. Determine which nodes are active (triggered by edges from the last step, or by `Send`).
2. Run all active nodes **concurrently**, each receiving a snapshot of the state.
3. Collect their returned updates and apply them to the state through each key's **reducer**.
4. Save a checkpoint (if a checkpointer is configured). Repeat.

Consequences:

- Nodes in the same super-step can't see each other's updates.
- Two nodes writing the same key in one step need a reducer, or LangGraph raises an error (`InvalidUpdateError`). Without a reducer, the default is "last value wins", which is only allowed for single writers.
- A checkpoint is the state between super-steps, which is what makes resume possible (G06).

### 2. State and reducers

```python
patches: Annotated[dict[str, Patch], merge_patches]   # parallel implementers
reviews: Annotated[list[Review], operator.add]        # append history
usage:   Annotated[Usage, Usage.combine]              # sum across branches
```

A reducer is `(current, update) -> new`. It should be **pure** and, for parallel writes, **order-independent** (dict merge by unique key, addition). If two branches could produce the same key, decide explicitly: error, first wins, or merge.

**TypedDict vs Pydantic for state.** LangGraph accepts both. We use `TypedDict` for state (lightweight, partial updates are natural, no validation on every step) and Pydantic for the *values* (contracts validated when produced). Validation happens at production time, not on every state merge.

### 3. Runtime context vs state

```python
@dataclass
class Context:
    models: RoleModels          # GuardedModel per role
    ledger: BudgetLedger
    policy: Policy
    tools: ToolGateway          # MCP client
    audit: AuditWriter
    settings: Settings

builder = StateGraph(OrchestratorState, context_schema=Context)

async def plan_node(state: OrchestratorState, runtime: Runtime[Context]) -> dict:
    model = runtime.context.models.planner
    ...
```

Context is passed at invoke time (`graph.ainvoke(input, config, context=ctx)`) and is never checkpointed. Secrets and live connections stay out of the database.

### 4. Conditional routing

Routers are plain functions from state to a node name. Keep them **pure**: no I/O, no model calls. Then they can be tested with a table.

```python
builder.add_conditional_edges("review", route_after_review,
                              ["dispatch", "approve_apply", "report"])
```

Passing the list of possible targets makes the graph's structure explicit (and drawable). `Command(goto=..., update=...)` lets a node update state and route in one step. Use it sparingly: it moves routing into nodes, which makes the graph harder to read.

### 5. Fan-out and fan-in with `Send`

```python
def dispatch(state: OrchestratorState) -> list[Send]:
    open_ids = open_subtasks(state)            # all on first pass, only those with issues on revision
    return [Send("implement", {"subtask": s, "issues": issues_for(state, s.id)})
            for s in state["plan"].subtasks if s.id in open_ids]

builder.add_conditional_edges("approve_plan", dispatch, ["implement"])
builder.add_edge("implement", "merge_patches")   # waits for all implement branches
```

- `Send(node, payload)` runs `node` with a **private input** (the payload), not the full state. This gives implementers narrow context.
- All `Send` branches run in the same super-step. Their outputs merge via reducers. The next node runs once after all finish.
- **Shared rate limits:** branches run concurrently, so the rate limiter and ledger in context are shared and locked.
- **Partial failure:** if one branch raises, the super-step fails, and with a checkpointer, successful branches' writes are kept as pending writes, so on resume only the failed branch re-runs. Prefer that a branch catches expected errors and returns a typed failure (`Patch` with `status="failed"`) so the coordinator can decide.

### 6. Subgraphs

Each agent's tool loop (model -> tools -> model) can be a subgraph: its own small state (messages), compiled and used as a node. Benefits: a checkpoint per tool turn and reusable structure. Cost: state mapping between parent and child. We start with the tool loop as a function inside the node (T2.3) and promote it to a subgraph only if checkpoint granularity per tool call proves useful. Record that decision.

### 7. Principle-to-framework map

| Principle (G01) | LangGraph abstraction |
| --- | --- |
| State machine state | `StateGraph(State)` with TypedDict |
| Transition rules | Edges, conditional edges, `Command(goto=...)` |
| Merging concurrent results | Reducers via `Annotated` |
| Orchestrator-workers | `Send` fan-out + reducer fan-in |
| Dependency injection | `context_schema` + `Runtime` |
| Persistence | Checkpointer + `thread_id` (G06) |
| Human-in-the-loop | `interrupt()` + `Command(resume=...)` (G06) |
| Encapsulated sub-workflow | Subgraph |

## Architecture

See `01-architecture.md` section 2. Draw it again yourself after T3.4 from `graph.get_graph().draw_mermaid()` and compare.

## Implementation tasks

T3.1 state and stub graph; T3.2 planner; T3.3 reviewer, coordinator, revision loop; T3.4 parallel implementers; T3.5 report.

## Code examples

```python
# planned: graph/build.py (shape)
def build_graph(checkpointer) -> CompiledStateGraph:
    b = StateGraph(OrchestratorState, context_schema=Context)
    b.add_node("intake", intake)
    b.add_node("plan", plan_node)
    b.add_node("approve_plan", approve_plan)
    b.add_node("implement", implement_node)
    b.add_node("merge_patches", merge_patches_node)
    b.add_node("run_tests", run_tests_node)
    b.add_node("review", review_node)
    b.add_node("approve_apply", approve_apply)
    b.add_node("apply", apply_node)
    b.add_node("report", report_node)

    b.add_edge(START, "intake")
    b.add_edge("intake", "plan")
    b.add_conditional_edges("plan", check_plan, ["plan", "approve_plan", "report"])
    b.add_conditional_edges("approve_plan", after_plan_approval_or_dispatch, ["implement", "report"])
    b.add_edge("implement", "merge_patches")
    # merge failure (conflict, file outside allowed_files) is turned into review-style issues
    # and routed by the same coordinator rules: revise, or stop and report
    b.add_conditional_edges("merge_patches", after_merge, ["run_tests", "implement", "report"])
    b.add_edge("run_tests", "review")
    b.add_conditional_edges("review", route_after_review_node, ["implement", "approve_apply", "report"])
    b.add_conditional_edges("approve_apply", after_apply_approval, ["apply", "report"])
    b.add_edge("apply", "report")
    b.add_edge("report", END)
    return b.compile(checkpointer=checkpointer)
```

A conditional edge function can return either a node name or a list of `Send`. That is how `dispatch` routes on revision: `route_after_review_node` returns `dispatch(state)` when the decision is "revise". Verify the exact signatures against the installed version in T3.1.

## Design decisions, alternatives and trade-offs

| Decision | Alternative | Trade-off |
| --- | --- | --- |
| TypedDict state, Pydantic values | Pydantic state model | Less validation per step; simpler partial updates |
| Routers as pure functions | `Command` from nodes | Graph stays readable and table-testable |
| `Send` with private payloads | Implementers read full state | Narrow context, lower tokens; payloads must be designed |
| Typed failure values from branches | Let exceptions propagate | Coordinator sees partial results; more types to design |
| Tool loop inside node first | Subgraph from the start | Simpler; coarser checkpoints |

## Common mistakes

- Two parallel nodes writing a key without a reducer.
- Non-commutative reducers for parallel writes (list order depends on timing; fine for logs, wrong for logic).
- Doing I/O in routers.
- Putting clients or locks in state (not serializable; secrets in checkpoints).
- Assuming a node sees updates from a sibling in the same super-step.
- Mutating the state object in place instead of returning updates.

## Security considerations

- State is persisted in SQLite: never put secrets or raw provider responses with headers in it (T7).
- `Send` payloads are a least-privilege mechanism for context: give each implementer only its subtask and files (T8, T9).
- Routers must not trust free text from models. Route on validated enum fields (`verdict: Literal["pass", "revise"]`).

## Testing requirements

Table tests for every router; a reducer test with concurrent writes; fake end-to-end scenarios for every path in the graph; assert that a super-step runs implementers concurrently.

## Acceptance criteria

See T3.1-T3.5. The walking skeleton (v0.1) runs all paths deterministically with fakes.

## Review questions

1. What happens in one super-step? Why can't siblings see each other's writes?
2. When is a reducer required? What happens without one?
3. Why is the ledger in context and the usage totals in state?
4. What does a `Send` payload contain, and why not the full state?
5. What happens on resume if one of two parallel branches failed?
6. When would you promote the tool loop to a subgraph?

## Practical exercises

1. Remove the reducer from `patches` and run two implementers. Read the error.
2. Print the state after each super-step with `graph.astream(..., stream_mode="updates")` and annotate it.
3. Rebuild the planner with LangGraph's prebuilt agent (T8.6 preview) and list what it hid from you.

## Interview questions

**Q: How does LangGraph execute a graph?**
In super-steps: active nodes run concurrently on a state snapshot, their updates are merged through per-key reducers, then a checkpoint is saved. Edges and `Send` decide the next active set.
- Follow-up: *Why reducers?* Concurrent writers to the same key need a deterministic merge; otherwise the update is ambiguous.

**Q: How do you run agents in parallel safely?**
Fan out with private payloads, share rate limiters and budgets through injected context with locks, merge results with order-independent reducers, return typed failures instead of raising, and let a coordinator decide what to do with partial results.
- Follow-up: *What limits parallelism here?* Free-tier RPM and TPM, so the parallel width is configured at 2.

**Q: What belongs in graph state?**
Serializable facts needed to resume and audit the run. Clients, sessions, locks and secrets go in runtime context.
- Follow-up: *Why does that matter for security?* Checkpoints are files on disk; anything in state is persisted.
