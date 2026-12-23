# Setup

This document covers the planned environment and setup steps. Task T0.1 turns them into a working project.

As of 2026-12-23. Machine state checked that day: Windows 10, **no Python installed**, no uv, Docker Desktop 29.7.2, Node 22, git.

## 1. Install uv (once)

In PowerShell:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Or `winget install --id=astral-sh.uv -e`. Open a new terminal, then:

```powershell
uv --version
uv python install 3.13
```

uv installs its own Python; you don't need the python.org installer. The Windows "python" Store alias (which printed "Python was not found") can stay. uv doesn't use it.

## 2. Create the project (T0.1, with Claude Code)

```powershell
cd "C:\Users\Bojan Sovtic\Desktop\Projekti\My Projects\agentic-orchestrator-lab"
uv sync                 # creates .venv and installs locked dependencies
uv run pytest           # default suite: no network, no Docker, no keys
uv run ruff check
uv run pyright
```

Planned `pyproject.toml` essentials (Claude Code writes the real file in T0.1):

```toml
[project]
name = "orchestrator-lab"
requires-python = ">=3.13,<3.14"
dependencies = [
  "langgraph>=1.3",
  "langgraph-checkpoint-sqlite>=3.2",
  "pydantic>=2",
  "pydantic-settings>=2",
  "openai",
  "mcp>=2.4",
  "structlog",
]

[project.scripts]
orchestrator = "orchestrator_lab.cli:main"

[dependency-groups]
dev = ["pytest", "ruff", "pyright"]

[tool.pytest.ini_options]
markers = [
  "sandbox: needs Docker Desktop running",
  "live: makes real model calls (needs API keys and quota)",
]
addopts = "-m 'not sandbox and not live'"
```

## 3. Environment variables (Phase 1)

`.env.example` (committed) documents the variables; `.env` (git-ignored) holds the real values:

```dotenv
GEMINI_API_KEY=<your key>
GROQ_API_KEY=<your key>
OPENROUTER_API_KEY=<optional>
ORCH_LIVE_DAILY_CAP=80
```

Only `settings.py` reads these. They are `SecretStr` and never enter graph state, prompts, logs or recordings.

## 4. Docker (Phase 4)

Docker Desktop must be running for `-m sandbox` tests and for live runs that execute tests. The sandbox image is built from `sandbox/Dockerfile` (T4.2). If Docker isn't running, those steps fail closed. Nothing runs on the host instead.

## 5. VS Code (optional)

The Python and Pylance extensions use the same type checker as `pyright`. Select the interpreter at `.venv\Scripts\python.exe`.

## 6. Everyday commands (after Phase 1)

```powershell
uv run pytest tests/unit/test_workspace.py      # one file
uv run pytest -m sandbox                        # Docker tests
uv run pytest -m live -k gemini                 # one live smoke test, deliberately
uv run orchestrator run evals/tasks/add-discount.toml            # fake models
uv run orchestrator run evals/tasks/add-discount.toml --live     # real models, budgeted
uv run orchestrator approve <run_id> --gate apply
uv run orchestrator resume <run_id>
uv run orchestrator eval --replay
uvx pip-audit                                   # dependency vulnerability check
```
