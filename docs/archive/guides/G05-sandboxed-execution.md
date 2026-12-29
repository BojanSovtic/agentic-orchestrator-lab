# G05: Sandboxed execution of untrusted code

> **Archived 2026-12-29.** Reference only; the current plan is in `docs/06-roadmap.md`. See `docs/archive/README.md`.

This guide covers how to run code that a model wrote without trusting it. It explains patch validation, scratch copies, container isolation flags and their limits, and why the test runner is deterministic code.

As of 2026-12-23. Status: planned. Related tasks: T4.1-T4.3. See also: `04-security-and-threat-model.md` (T5, T6), G08.

## Learning objectives

- Treat agent-produced code as attacker-controlled, and design validation before execution.
- Explain each Docker isolation flag, and what containers do not protect against.
- Run a subprocess safely in Python (argument lists, timeouts, environment control).
- Explain why "testing agent" became a deterministic node.

## Prerequisites

- Phase 3 done; Docker Desktop running.
- Basic Docker usage (you deployed with containers in Pet Adoption QA).

## Concepts

### 1. Threat: a patch is code that runs

Running `pytest` on a patched repository executes: the patched modules, the tests, any `conftest.py`, plugins declared in config, and `.pth` files in site-packages. A malicious or confused patch can read environment variables, open network connections, delete files, fork-bomb or loop forever. Assume all of that will be attempted (T5).

### 2. Layered defense

```mermaid
flowchart LR
  p[Patch text] --> v[1. Validate: paths, forbidden files, size, binary, risk flags]
  v --> s[2. Apply to a fresh scratch copy, never the workspace]
  s --> c[3. Container: no network, read-only, limits, non-root, no env]
  c --> t[4. Timeout and output truncation]
  t --> r[5. Parsed TestResult, secret-scanned]
```

Each layer assumes the previous one failed.

### 3. Patch validation (before anything runs)

- Every file path in the diff is relative, inside the root, and in the subtask's `allowed_files`.
- Forbidden unless the plan explicitly allows them: `conftest.py`, `pytest.ini`, `pyproject.toml`, `setup.py`, `setup.cfg`, `*.pth`, `.github/`, `Dockerfile`, files under `sandbox/`.
- No binary patches, symlink creation or mode changes.
- Size limits (lines and bytes).
- **Risk flags** (not rejections): test files modified or deleted, assertions removed, new imports of `os`, `subprocess`, `socket` or `ctypes`. Flags are shown at approval and given to the reviewer.

Apply with `git apply --check` then `git apply` in the scratch copy. Use argument lists (`["git", "apply", "--check", path]`), never `shell=True`.

### 4. Container flags and why

| Flag | Protects against |
| --- | --- |
| `--network none` | Exfiltration, downloading payloads, attacking your LAN |
| `--read-only` + `--tmpfs /tmp:rw,size=64m` | Persisting changes, filling the disk |
| `-v <scratch>:/work:ro` | Modifying the source under test after the fact; only the scratch copy is visible |
| `--user 10001:10001` (non-root in the image) | Root-only escape paths |
| `--cap-drop ALL` | Kernel capabilities (raw sockets, mounts, and so on) |
| `--security-opt no-new-privileges` | setuid escalation |
| `--memory 512m --memory-swap 512m` | Memory exhaustion |
| `--cpus 1` | CPU starvation of the host |
| `--pids-limit 128` | Fork bombs |
| `--rm` | Leftover containers holding data |
| No `-e` and no `--env-file` | Leaking host environment variables (API keys) |
| Image pinned by digest | Supply-chain substitution of the base image |
| Host-side timeout + `docker kill` | Infinite loops |

In the container, `PYTHONDONTWRITEBYTECODE=1` and `pytest -p no:cacheprovider` keep pytest from needing a writable source tree.

### 5. What containers don't protect against

Containers share the host kernel. A kernel or container-runtime vulnerability can allow escape. On Windows, Docker Desktop runs containers inside a lightweight Linux VM (WSL 2), which adds a layer between the container and Windows. For production code-execution services, use stronger isolation: gVisor (user-space kernel), Firecracker microVMs, or a remote ephemeral sandbox service. Know these names and the trade-off: stronger isolation costs startup time and complexity.

### 6. Why the test runner is not an agent

An LLM "testing agent" with a shell would need command execution, which is the capability we most want to avoid. Running a fixed command and parsing its output needs no judgment. Test *design* still happens: implementers must include tests in their patch, and the reviewer judges their adequacy. Determinism here also makes evaluation cleaner.

### 7. Safe subprocess in Python

```python
proc = await asyncio.create_subprocess_exec(
    *docker_args,                       # list, no shell
    stdout=asyncio.subprocess.PIPE,
    stderr=asyncio.subprocess.STDOUT,
    env=minimal_env,                    # not os.environ
)
try:
    out, _ = await asyncio.wait_for(proc.communicate(), timeout=settings.sandbox_timeout_s)
except TimeoutError:
    await kill_container(container_name)  # the client process dying does not stop the container
    raise
```

Note the last line: killing the `docker` CLI process doesn't necessarily stop the container. Name the container (`--name orch-<run_id>-<n>`) and kill it explicitly.

## Architecture

```mermaid
sequenceDiagram
  participant G as run_tests node
  participant V as patch_validator
  participant F as Filesystem
  participant D as Docker
  G->>V: validate(combined_patch, plan)
  V-->>G: ok + risk flags
  G->>F: copy workspace -> runs/RUN_ID/scratch/N (fresh)
  G->>F: git apply in scratch
  G->>D: docker run (flags) pytest
  D-->>G: exit code + output (truncated)
  G->>G: parse -> TestResult, secret-scan output
```

## Implementation tasks

T4.1 patch validator and scratch apply; T4.2 Docker runner; T4.3 tests in the graph.

## Code examples

```dockerfile
# planned: sandbox/Dockerfile
FROM python:3.13-slim@sha256:<digest pinned in T4.2>
RUN pip install --no-cache-dir pytest==<pinned>
RUN useradd --uid 10001 --create-home runner
USER 10001
WORKDIR /work
ENV PYTHONDONTWRITEBYTECODE=1
ENTRYPOINT ["python", "-m", "pytest", "-p", "no:cacheprovider", "-q"]
```

## Design decisions, alternatives and trade-offs

| Decision | Alternative | Trade-off |
| --- | --- | --- |
| Docker with strict flags | Host subprocess | Requires Docker; removes host exposure |
| Docker | gVisor or Firecracker | Weaker isolation; available on Windows today and easy |
| Fixed test command | Agent-chosen commands | Less flexibility; no command injection |
| Fresh scratch per run of tests | Reuse one copy | Slower; no contamination between iterations |
| Fail closed without Docker | Fall back to host | Can't run tests without Docker; never unsafe |

## Common mistakes

- `shell=True`, or building command strings with f-strings.
- Passing `os.environ` to the subprocess.
- Mounting the workspace (or the project root) read-write.
- Forgetting that `conftest.py` runs at collection, before any test.
- Relying on the CLI timeout to stop the container.
- Trusting the test result as proof. The patched code runs inside the pytest process, so it can print a passing summary and exit with code 0 before any assertion runs. Parsing the output helps with mistakes, not with a hostile patch. *Corrected 2026-12-29 (ADR-013).*

## Security considerations

Threats T5 (code execution), T6 (test tampering) and T7 (secrets in output). The sandbox output can itself contain injected text aimed at the reviewer, so it is truncated, scanned and wrapped as untrusted. The result itself (`passed`) is also untrusted: it can stop a run or start a revision, but it can never authorize applying a patch.

## Testing requirements

`-m sandbox` tests: no network (socket connect fails), read-only mount (write fails), timeout (infinite loop killed), PID limit (fork bomb contained), non-root (uid check), no environment variables (canary absent). Unit tests for the validator. The default suite uses a fake runner.

## Acceptance criteria

See T4.1-T4.3.

## Review questions

1. List everything that executes when pytest runs on a patched repository.
2. Which flag stops exfiltration? Which stops fork bombs?
3. Why a scratch copy instead of the workspace?
4. What is the difference between container and VM isolation?
5. Why doesn't killing the docker CLI process always stop the container?
6. Why are "test files changed" a flag and not a rejection?

## Practical exercises

1. Write a malicious `conftest.py` that tries to open a socket and read `os.environ`. Run it in the sandbox (bypassing the validator in a test) and observe it fail.
2. Remove one flag at a time in a throwaway test and see which attack starts succeeding.
3. Measure container startup time. What does it mean for revision loops?

## Interview questions

**Q: How would you safely execute code generated by an LLM?**
Validate before executing, run it in a fresh copy inside an isolated sandbox (no network, read-only source, non-root, dropped capabilities, resource limits, timeout, no secrets in the environment), then parse and scan the output. Containers for development; microVMs or gVisor for multi-tenant production.
- Follow-up: *What can still go wrong?* Kernel escapes, side channels, and correct-looking but wrong code. The latter is an evaluation problem.

**Q: Why didn't you give your testing agent a shell?**
Running tests needs no judgment, and a shell is the most dangerous capability an agent can have. A fixed command in a sandbox gives the same value without the risk.
- Follow-up: *What if tests need dependencies?* Pre-bake them into the pinned image; never install at test time with network on.
