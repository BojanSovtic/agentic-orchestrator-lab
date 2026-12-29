# Setup

Sections 1 and 2 work today. Docker and environment variables are planned for later stages.

As of 2026-12-29. Machine state: Windows 10, Python 3.12.10 (used by another project), uv 0.14.0 with its own Python 3.13.18, Docker Desktop 29.7.2, Node 22, git.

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
uv run ruff format --check
uv run pyright
```

The configuration is in `pyproject.toml`. There are no runtime dependencies yet. Later stages add them one at a time (`02-technology-selection.md` section 3). `uv.lock` pins the exact versions of the development tools.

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
