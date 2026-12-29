# 02: Technology selection

This document explains which framework we use and when, and why each dependency is needed.

As of 2026-12-29. Versions were checked on PyPI on 2026-12-23; check again before the stage that adds a dependency.

## 1. The rule

Every technology must answer "what problem would I have without it?" If the honest answer is "none yet", it goes into `10-postponed-topics.md`.

## 2. Orchestration framework: none until Stage 8, then LangGraph

**Changed 2026-12-29 (ADR-008):** Stages 1 to 7 use plain Python, so that state, transitions, persistence and pausing are understood before a framework hides them. The comparison below explains why LangGraph is the framework used in Stage 8.

### Candidates

| Framework | What it is | Strengths for this project | Weaknesses for this project |
| --- | --- | --- | --- |
| **LangGraph** (1.3.6, 2026-12-22) | Low-level graph runtime: typed state, reducers, nodes, conditional edges, `Send`, subgraphs, checkpointers, `interrupt()` | Every orchestration concept on the wish list is an explicit primitive. Durable checkpoints and human-in-the-loop are first class. You already know the basics from the course, so you can go deep. Model-agnostic: nodes can call our own model client | Verbose. Docs mix in LangChain and LangSmith products. API churn (for example, v3 event streaming was deprecated in 1.3.3). `interrupt()` re-executes the node on resume, a subtle trap. State typing is looser than in Pydantic AI |
| **Pydantic AI** (2.84.0, 2026-12-23) | Type-safe agent framework, with `pydantic-graph` for workflows and durable execution through Temporal, DBOS or Prefect integrations | Best typing in the ecosystem. MCP support built in. Clean testing with `TestModel` and `FunctionModel` | Its center is the agent, not the graph. Durable execution means learning a second system (Temporal or DBOS). Fewer orchestration primitives are explicit |
| **OpenAI Agents SDK** | Agents, handoffs, guardrails, tracing | Simple; already covered in the course | Control flow lives in handoffs chosen by models, the opposite of what we want to study. Weaker persistence story |
| **Google ADK** | Code-first agents with workflow agents (sequential, parallel, loop) and A2A | Gemini native, good local dev UI | Gemini-centric. Workflow agents are less flexible than a graph. Couples learning to Google's stack |
| **Microsoft Agent Framework** | Successor to AutoGen and Semantic Kernel: agents plus graph workflows | Graph workflows with checkpointing; enterprise backing | Young merged codebase. Fewer independent learning resources. The Python examples lag .NET |
| **CrewAI** | Role/task abstraction, crews and flows | Fast to demo; already covered | Hides orchestration behind roles, exactly what we want to see |
| **No framework** | Our own loop and state machine | Maximum understanding | Persistence, interrupts and parallel super-steps would take weeks to rebuild. The previous TypeScript research recommended this for a 12-hour experiment; this project is larger |

### Decision

**LangGraph** is the framework for Stage 8, compared criterion by criterion:

| Criterion | LangGraph | Runner-up (Pydantic AI) |
| --- | --- | --- |
| Orchestration capabilities | Explicit graph, `Send`, subgraphs, `Command` | Agent-first; graph in a separate library |
| Stateful workflows | Typed state with reducers, checkpointed every super-step | Run state, plus graph state in `pydantic-graph` |
| Conditional routing | Conditional edges and `Command(goto=...)` | Graph nodes return the next node |
| Persistence and recovery | Built-in checkpointers (SQLite, Postgres), resume by `thread_id` | Through Temporal, DBOS or Prefect (a second system to learn) |
| Human-in-the-loop | `interrupt()` + `Command(resume=...)` | Deferred tools, or durable workflow signals |
| Tool integration and MCP | Any Python function; official `langchain-mcp-adapters` | Native MCP client |
| Testing and debugging | Nodes are plain functions; graph runs in-process with fakes; time travel over checkpoints | Excellent: `TestModel`, `FunctionModel` |
| Documentation and maturity | Large, widely used, docs sometimes noisy | Good, fast-moving |
| Free-tier compatibility | Neutral (no hosted dependency) | Neutral |
| Job-market relevance | The orchestration framework most often named in postings | Growing |

The two decisive reasons: (1) LangGraph's primitives *are* the orchestration concepts, so learning it means learning the concepts. (2) You already paid the entry cost in the course.

### How we use LangGraph in Stage 8 (and what we avoid)

- **Use:** `StateGraph`, `TypedDict` state with reducers, `context_schema` / `Runtime`, conditional edges, `Send`, subgraphs, `RetryPolicy`, `interrupt()`, `Command(resume=...)`, `AsyncSqliteSaver`.
- **Avoid at first:** prebuilt agents (`create_agent`, `ToolNode`), LangChain chat model wrappers, LangSmith, LangGraph Platform and Server. The prebuilt pieces hide the tool loop and policy enforcement that this project is about. Note that LangGraph pulls in `langchain-core` as a dependency; we use few of its types.
- **Revisit later (optional):** rebuild one agent with prebuilt components and compare (O6).

## 3. Dependencies and why each is needed

Each one is added only in the stage that first needs it, with the owner's agreement:

| Stage | Added |
| --- | --- |
| 1 | `pytest`, `ruff`, `pyright` (S1.1); `pydantic` (S1.2) |
| 3 | An async test plugin, if needed (decide in S3.1) |
| 6 | Docker (already installed) |
| 7 | `openai`, `pydantic-settings` |
| 8 | `langgraph`, `langgraph-checkpoint-sqlite` |
| Optional | `mcp` (O9), `structlog` (only if the standard library is not enough) |

| Package | Role | Problem it solves | Alternative considered |
| --- | --- | --- | --- |
| `langgraph` | Orchestration | See above | |
| `langgraph-checkpoint-sqlite` (3.2.0) | Persistence | Durable checkpoints in one local file, no server | Postgres checkpointer: needs a server. Postpone |
| `pydantic` v2 | Contracts | Validating every artifact at trust and agent boundaries; JSON Schema for structured output | dataclasses (no validation) |
| `pydantic-settings` | Config | Typed settings from env and `.env`; `SecretStr` keeps keys out of reprs and logs | `os.environ` by hand: easy to leak or mistype |
| `openai` (Python SDK) | HTTP client for providers | Gemini, Groq, OpenRouter and NVIDIA all expose OpenAI-compatible chat endpoints. One client, configured base URL, built-in retries disabled (we own retries) | Raw `httpx`: more code; provider-native SDKs: one per provider. If Gemini's compatibility layer mishandles tool-call signatures, add `google-genai` for that provider only (verify in S7.2) |
| `mcp` (2.4.1, 2026-12-23) | Tool server and client | Standard protocol and process isolation for tools | Plain function calls: no process boundary, nothing transferable |
| `structlog` | Logging | JSON logs with bound context (`run_id`, `node`, `role`) through contextvars, including across async tasks | stdlib `logging` + a JSON formatter: workable, more boilerplate |
| Dev: `pytest` | Tests | Standard | |
| Dev: `ruff` | Lint + format | One fast tool instead of flake8, isort and black | |
| Dev: `pyright` | Type checking | Same engine as VS Code's Pylance, so editor and CLI agree | mypy: equally valid; one checker is enough |
| External: Docker Desktop (installed, 29.7.2) | Sandbox | Isolation for executing patched code | Subprocess on host: unacceptable |
| External: `uv` | Env + deps | Installs Python itself, creates the venv, locks dependencies with hashes, runs tools (`uvx`) | pip + venv + pip-tools: three tools |

**Async testing.** The first plan relied on the `anyio` pytest plugin that comes with the MCP SDK. The MCP SDK is now optional, so this is decided in S3.1.

**CLI without another dependency.** `argparse` from the standard library is enough for four subcommands.

**Task files without another dependency.** TOML, read with the standard library's `tomllib`.

### Deliberately not used in v1

FastAPI (no HTTP consumer yet), LangChain chat models, LangSmith and Langfuse (data leaves the machine, or extra infrastructure), vector databases, Redis, Celery, Temporal, Kubernetes, any web UI.

## 4. Python version

**Python 3.13.** LangGraph 1.3.6 declares 3.11 to 3.13 (no 3.14 classifier yet); `mcp` supports 3.11 to 3.15. 3.13 meets the 3.12+ requirement and is inside every library's tested range. Pin with `.python-version` and `requires-python = ">=3.13,<3.14"`. Python 3.12 is installed on this machine for another project; `uv` will install 3.13 beside it.

## 5. Python concepts you will meet (in order of appearance)

These are explained in the learning documents when they first appear. This list exists so you know what to expect.

| Concept | First appears | TypeScript / Java analogy |
| --- | --- | --- |
| Virtual environments, `pyproject.toml`, lockfile | S1.1 |
| `@dataclass` | S1.1 | A typed record: an interface plus a constructor | `node_modules`, `package.json`, `pnpm-lock.yaml` |
| Type hints, `X \| None`, generics `list[str]` | S1.1 | TS types, but not enforced at runtime |
| Pydantic `BaseModel`, validators | S1.2 | Zod schemas that are also classes |
| `typing.Protocol` (structural typing) | S1.1 | TS interfaces (structural), unlike Java interfaces |
| `async def` / `await`, event loop, `TaskGroup` | S3.1 | JS async/await, but you must start the loop explicitly |
| Context managers (`with`, `async with`) | S3.1 | try-with-resources in Java; `using` in TS 5.2 |
| `pathlib.Path`, `resolve()`, `is_relative_to()` | S2.1 | Node `path`, but object-oriented |
| Union types and `match` | S4.2 | Discriminated unions and `switch` |
| `TypedDict`, `Annotated[...]` | S8.1 | TS object types with metadata |
| Exceptions and exception groups (`except*`) | S3.1 | try/catch; `AggregateError` |
| `subprocess` with argument lists (never `shell=True`) | S6.2 | `child_process.spawn` without a shell |
| `sqlite3` and transactions | S5.1 | A database client with explicit commits |
