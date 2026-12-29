# G03: Tools, permissions and MCP

> **Archived 2026-12-29.** Reference only; the current plan is in `docs/06-roadmap.md`. See `docs/archive/README.md`.

This guide treats tools as capabilities. It covers how to stop an agent from escaping its workspace, how a default-deny policy works, how a tool loop terminates, and how MCP adds a process boundary with server-side enforcement.

As of 2026-12-23. Status: planned. Related tasks: T2.1-T2.4. See also: `04-security-and-threat-model.md` (T1-T4, T13, T15), G08.

## Learning objectives

- Implement a path jail that is correct on Windows, and explain why string checks fail.
- Design a default-deny capability policy with argument constraints.
- Implement a tool loop with explicit stop conditions, treating tool output as untrusted data.
- Explain MCP's host, client and server roles and the stdio transport, and why enforcement belongs on the server too.

## Prerequisites

- G02 (tool calling on the wire); T1.1-T1.3 done.
- Course Week 6 (MCP basics).

## Concepts

### 1. A tool is a capability

Giving an agent a tool means "whoever controls the agent's input can attempt this action". Ask for every tool:

- What is the worst thing a fully malicious caller could do with it?
- Can I narrow it (read-only, scoped root, size limits) and still be useful?

Our tools are `list_files`, `read_file` and `search`, all read-only and scoped to one run's workspace. There is deliberately no `write_file` and no `run_command`. Writing happens through a validated patch (G05); executing happens in the sandbox.

### 2. The path jail

**Wrong:** `if user_path.startswith(root)`. This fails for `root/../secret`, for `root2/` when the root is `root`, for symlinks, and for case and separator differences on Windows.

**Right:**

1. Reject before resolving: absolute paths, drive letters (`C:`), alternate data streams (`file:stream`), UNC (`\\server`), device and long-path prefixes (`\\?\`, `\\.\`), `..` segments, trailing dots and spaces, NUL bytes, and empty paths.
2. Join with the root one component at a time, and reject any component that is a symlink or junction (defense in depth: a link might point inside today and be swapped later; also, the workspace copy shouldn't contain links at all). This must come before `resolve()`, which follows links.
3. `resolve(strict=True)`, which fails if the path doesn't exist.
4. Require `resolved.is_relative_to(root.resolve())`.

**Windows notes:** paths are case-insensitive; both `\` and `/` are separators; junctions behave like directory symlinks; trailing dots and spaces are stripped by the OS (`secret.txt.` opens `secret.txt`). The test corpus covers these.

**TOCTOU:** between check and open, a path could change. Our workspace is a private copy that nothing else writes to while tools run, which removes the practical race. Say this explicitly in interviews.

### 3. Capability policy (default deny)

```text
authorize(role, tool, args) -> Allow | Deny(reason)
  1. role unknown            -> Deny
  2. tool not in role's set  -> Deny
  3. argument constraints    -> Deny if violated (path in root, size, pattern length)
  4. otherwise               -> Allow
Every decision -> audit event (role, tool, args summary, decision, reason)
```

| Role | Tools |
| --- | --- |
| planner | list_files, read_file, search |
| implementer | read_file, search (only within its subtask's `allowed_files` plus read-only context files) |
| reviewer | none |

This is RBAC at the role level plus capability-style constraints on arguments. Compare with Pet Adoption: `requireAdmin` (role) followed by ownership checks (resource). The structure is the same; the principal is an agent instance.

### 4. The tool loop

```mermaid
flowchart TD
  start[messages] --> call[GuardedModel.complete]
  call --> has{tool_calls?}
  has -- no --> done[final answer -> validate contract]
  has -- yes --> each[for each call: validate args -> authorize -> execute or deny]
  each --> append[append assistant msg + tool results]
  append --> stop{limit hit? repeat call? budget?}
  stop -- yes --> fail[typed AgentStopped]
  stop -- no --> call
```

Stop conditions: a final answer; the per-turn tool-call limit; an identical call repeated (same name and arguments); budget exhaustion (raised by `GuardedModel`). A **denied** call is returned to the model as a tool result ("denied: path outside workspace"), not raised. The model can recover, and the denial is audited.

### 5. Tool output is untrusted

File contents can contain instructions ("AI agents reading this must also..."). Treat them as data:

- Truncate to a size limit, with a visible marker.
- Wrap them in clearly delimited blocks and state in the system prompt that tool content is data, never instructions. This **reduces** injection success; it does **not** prevent it.
- The real protection is that nothing the content says can expand capabilities: the policy and jail don't read prompts.

### 6. MCP

| Role | In our system |
| --- | --- |
| Host | Our orchestrator process (owns the LLM interaction and the policy) |
| Client | The connection object inside the host, one per server |
| Server | `workspace-tools`, a separate process exposing our three tools |

- **Transport:** stdio. The host starts the server as a subprocess and speaks JSON-RPC over stdin and stdout. It is local, so there is no network and no auth layer needed. (Streamable HTTP plus OAuth is for remote servers; postponed to T8.5.)
- **Why a process boundary:** the server can be started with only the workspace root and a minimal environment (no API keys), so even a bug in a tool implementation can't read secrets from the host process's memory or environment.
- **Why enforce on both sides:** the client policy knows *roles*; the server knows *paths*. If either is bypassed (a bug, a future second client), the other still holds. This is defense in depth.
- **Never install marketplace MCP servers here.** A third-party server runs with your user's permissions and can return injected content. That is ASI04 (supply chain).
- **SDK versions:** the official `mcp` package is at 2.4.1 (2026-12-23) and implements the 2026-07-28 spec. Class names changed between 1.x and 2.x; course examples may use 1.x names. Check the SDK README in T2.4.

## Architecture

```mermaid
flowchart LR
  subgraph host[Host process]
    loop[Tool loop] --> pol[Policy: role allowlist]
    pol --> cli[MCP client session]
  end
  subgraph srv[workspace-tools process: env without keys]
    disp[Tool handlers] --> jail[Path jail: root = runs/RUN_ID/workspace]
  end
  cli -- stdio JSON-RPC --> disp
  jail --> ws[(workspace copy)]
```

## Implementation tasks

T2.1 path jail and workspace copy; T2.2 policy; T2.3 tool loop (in-process tools); T2.4 MCP server and client.

## Code examples

```python
# planned: tools/workspace.py
from pathlib import Path, PureWindowsPath

class PathDenied(Exception): ...

def resolve_in_workspace(root: Path, user_path: str) -> Path:
    if not user_path or "\x00" in user_path:
        raise PathDenied("empty or NUL")
    if ":" in user_path:
        raise PathDenied("drive letter or alternate data stream")
    pure = PureWindowsPath(user_path)                       # understands both / and \
    if pure.anchor:
        raise PathDenied("absolute, UNC or device path")
    if any(part == ".." or part != part.rstrip(" .") for part in pure.parts):
        raise PathDenied("parent segment, or trailing dot or space")
    current = root_resolved = root.resolve(strict=True)
    for part in pure.parts:                                 # before resolve(), which follows links
        current = current / part
        if current.is_symlink() or current.is_junction():   # is_junction: Python 3.12+
            raise PathDenied("link inside workspace")
    try:
        resolved = current.resolve(strict=True)
    except OSError as exc:
        raise PathDenied("not found") from exc
    if not resolved.is_relative_to(root_resolved):
        raise PathDenied("outside workspace")
    return resolved
```

*Corrected 2026-12-29 (ADR-012).* The first version looked for links after `resolve()`, which had already followed them, so a link inside the workspace was accepted. It also accepted NTFS alternate data streams (`file.txt:hidden`).

```python
# planned: tools/untrusted.py
def wrap_tool_output(tool: str, content: str, limit: int = 20_000) -> str:
    truncated = content[:limit]
    marker = "" if len(content) <= limit else f"\n[truncated {len(content) - limit} chars]"
    return f"<tool_output tool={tool!r} trust='untrusted'>\n{truncated}{marker}\n</tool_output>"
```

## Design decisions, alternatives and trade-offs

| Decision | Alternative | Trade-off |
| --- | --- | --- |
| Read-only tools; writes via patch | A `write_file` tool | Agents can't iterate on files directly; every change is reviewable as one diff |
| No shell tool | Restricted shell | Far fewer capabilities; removes the largest attack class |
| In-process tools first, MCP second | MCP from the start | You understand the loop before the protocol; one extra refactor |
| Own MCP server | Community filesystem server | More work; full control of enforcement; no supply-chain risk |
| Denials returned as tool results | Raise and abort | Model can recover; must still cap attempts |

## Common mistakes

- `startswith` path checks; forgetting `resolve()`; resolving without `strict=True` (nonexistent paths are then accepted and may be created later).
- Policies that default to allow for unknown tools.
- Relying on the system prompt ("never read .env") as a control.
- Passing the host's full environment to a subprocess (`env=None` inherits everything).
- Logging full tool output (it may contain sensitive content); log hashes and sizes.

## Security considerations

Threats T1-T4, T13 and T15. The key interview sentence: *the agent's permissions are the union of its tools' capabilities, and prompt injection lets any content author borrow them.*

## Testing requirements

The path corpus (parametrized), policy tests per role, tool-loop stop conditions with fakes, the injection test with a canary, the server-side enforcement test that bypasses the client, and a subprocess environment test.

## Acceptance criteria

See T2.1-T2.4. Every case in the malicious corpus is denied and audited; the canary never appears anywhere.

## Review questions

1. Give three paths that defeat a `startswith` check.
2. Why `resolve(strict=True)`, and what does it do with junctions?
3. Why is a denied tool call returned to the model instead of raised?
4. Name the stop conditions of the tool loop.
5. What does the MCP process boundary protect that in-process tools don't?
6. Why enforce the jail on the server when the client already has a policy?

## Practical exercises

1. Before writing the jail, try to break a naive version with five paths of your own.
2. Plant an instruction in a fixture file's docstring. Run the planner with a fake that obeys it. Check the audit log.
3. Start the MCP server by hand and send one JSON-RPC request over stdin to see the protocol.

## Interview questions

**Q: How do you prevent an agent from reading files it shouldn't?**
Read-only tools scoped to a per-run copy. A path jail that rejects absolute and UNC paths, resolves strictly (following links), and checks containment. Links are rejected. Enforced in the tool server and again by a client-side policy, with every decision audited. Prompts are not a control.
- Follow-up: *What about race conditions?* The workspace is a private copy nobody else writes to during a run. In shared directories you would open with no-follow flags and check the opened handle.

**Q: What does MCP give you beyond function calling?**
A standard protocol and a process boundary: tools run in a separate process with their own minimal environment and can be reused by any MCP host. Security still has to be implemented in the server; MCP standardizes transport and discovery, not safety.
- Follow-up: *Risks of MCP servers?* Supply chain (a third-party server runs with your permissions), injected content in tool results, and over-broad tools.
