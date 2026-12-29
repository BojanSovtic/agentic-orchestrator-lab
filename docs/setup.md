# Setup

This document covers the planned environment. Session S1.1 turns it into a working project.

As of 2026-12-29. Machine state: Windows 10, Python 3.12.10 (used by another project), **uv not installed**, Docker Desktop 29.7.2, Node 22, git.

## 1. Install uv (once)

In PowerShell:

```powershell
winget install --id=astral-sh.uv -e
```

The alternative is the official install script: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`. Open a new terminal, then:

```powershell
uv --version
uv python install 3.13
```

uv keeps its own Python beside the installed 3.12. Neither affects the other.

## 2. Project (S1.1)

```powershell
cd <path to this repository>
uv sync                 # creates .venv and installs locked dependencies
uv run pytest           # default tests: no network, no Docker, no keys
uv run ruff check
uv run pyright
```

Planned `pyproject.toml` for S1.1. It has no runtime dependencies. Later stages add them one at a time (`02-technology-selection.md` section 3).

```toml
[project]
name = "orchestrator-lab"
version = "0.1.0"
requires-python = ">=3.13,<3.14"
dependencies = []

[dependency-groups]
dev = ["pytest", "ruff", "pyright"]
```

The pytest markers `sandbox` (Stage 6) and `live` (Stage 7) are added when first needed, and are excluded by default.

## 3. Docker (Stage 6)

Docker Desktop must be running for `-m sandbox` tests. If Docker isn't running, those steps fail closed. Nothing runs on the host instead. Check before S6.1 that Docker Desktop runs comfortably on this machine.

## 4. Environment variables (Stage 7)

`.env.example` (committed) documents the variables; `.env` (git-ignored) holds the real values. Only `settings.py` reads them. They are `SecretStr` and never enter run state, prompts, logs or recordings.

```dotenv
GEMINI_API_KEY=<your key>
ORCH_LIVE_DAILY_CAP=80
```

## 5. VS Code (optional)

The Python and Pylance extensions use the same type checker as `pyright`. Select the interpreter at `.venv\Scripts\python.exe`.
