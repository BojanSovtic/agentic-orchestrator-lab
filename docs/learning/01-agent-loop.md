# 01: The agent loop
As of 2026-12-29. Backlog item: S1.1. Own: who controls each stop condition; why an unknown tool is an error message and not a crash.

## Problem

A model can only produce text or structured data. To do anything, it needs a program that calls it, performs the actions it asks for, and shows it the results. That program is the agent loop. The loop must stay in charge: it decides what may run and when to stop, even if the model misbehaves.

## Concepts

- **Turn:** one model call, plus the tool it requested, if any.
- **Tool request:** a tool name and arguments. It is data, and it has no effect by itself.
- **Allowlist:** the tools given to this run. Anything else cannot run through the loop.
- **Outcome:** how the run ended. There are three:

| Status | Meaning | Who caused it | `answer` |
| --- | --- | --- | --- |
| `completed` | The model gave a final answer. The answer can still be wrong | Model | text |
| `stopped` | The turn limit was reached. The loop worked as designed | Application | `None` |
| `failed` | The model call raised an exception | Model client or provider | `None` |

A tool that fails is not a `failed` run. The model is told and can try something else.

## Architecture and responsibilities

```text
caller --(model, tools, task, max_turns)--> run_agent --> AgentResult
                                             |     ^
                                    messages |     | ToolCall or FinalAnswer
                                             v     |
                                              Model        run_agent --> _execute --> tool
```

| Part | Responsibility | Level |
| --- | --- | --- |
| `run_agent` in `agents/tool_loop.py` | Calls the model, keeps the history, decides when to stop | Own |
| `_execute` in the same file | The only place where a tool runs | Own |
| `models/base.py` | Message types and the `Model` contract | Follow |
| `ScriptedModel` in `models/fake.py` | Replays fixed replies and records what it received | Skim |

## Decisions and alternatives

- **`stopped` is a result, not an exception; an unknown tool is a message** (ADR-014).
- **A model error returns `failed`.** The alternative was to let the exception reach the caller, which would lose the event log.
- **Tool errors give only the exception type to the model.** The full text would help the model more, but it can contain paths, data or secrets, and later the model will be an external provider.
- **The registry is a plain mapping from name to function.** A registry class would add nothing yet.

## Code walkthrough

`run_agent` repeats these steps, at most `max_turns` times:

1. Call `model.reply(...)` with a copy of the history. An exception ends the run as `failed`.
2. If the reply is a `FinalAnswer`, return `completed`.
3. Otherwise pass the request to `_execute`. It looks up the name, and runs the function only if it is registered.
4. Add the request and its result to the history, so the next model call sees both.

If the `for` loop runs out, the code after it returns `stopped`. The model has no way to reach or change `max_turns`.

Python compared with TypeScript:

| Python | TypeScript | Difference to remember |
| --- | --- | --- |
| `@dataclass(frozen=True)` | A class with `readonly` fields | Generates the constructor and compares by value, so `==` works on two equal calls. Assignment fails at runtime. It is shallow: a dict inside can still change |
| `Protocol` | `interface` | Both match by shape. `ScriptedModel` never mentions `Model`; pyright checks that it fits |
| `ToolCall \| FinalAnswer` with `isinstance` | Union narrowed with `instanceof` | The type checker narrows it in the same way |
| `Literal["stopped", ...]` | `"stopped" \| ...` | Checked by pyright, not at runtime |
| `tool(**call.args)` | No direct equivalent | Spreads a dict into named arguments. Wrong names raise `TypeError` |

As in TypeScript, type hints do not check values at runtime. That is the gap S1.2 closes.

## Security

**Worst case with a hostile model:** it can call any registered tool, with any arguments, up to `max_turns` times. So the registered tools define the possible damage. A prompt that says "do not delete files" is a request; leaving `delete_files` out of the mapping is a control.

This code does **not** protect against:

- Dangerous arguments to an allowed tool. Paths are checked from S2.1, permissions per role from S2.2.
- Malformed model output, such as a reply of the wrong type. It can still crash the loop (S1.2).
- Malicious instructions inside a tool result. They reach the model unchanged.
- Secrets or very large text returned by a tool. Results are not filtered or limited in size.
- A harmful tool function. Tools run in our own process, without a sandbox.

Events leave out arguments, results and answers. They do record the requested tool name, and for an unknown tool that is text chosen by the model. S1.2 decides how to limit it.

## Reliability

| Situation | What happens now |
| --- | --- |
| Model or tool hangs | The loop waits forever. The turn limit counts turns, not time |
| Model call fails | `failed`, with no retry |
| Tool fails halfway | Reported to the model. Changes already made stay in place |
| Model repeats a request | The tool runs again. There is no duplicate detection |
| Process crashes | The run and its events are lost, because they are only in memory |
| Tool requested on the last turn | It runs, but the model never sees the result |

These are acceptable while tools are harmless and in memory. They matter once a tool writes or a real provider is used.

## Tests

In `tests/unit/test_tool_loop.py`:

| Test | Shows | Does not prove |
| --- | --- | --- |
| Direct final answer | The answer is returned and the task reaches the model | That a real model's answer is right |
| Tool result reaches the next call | The request and its result are in the history | That a real model uses the result well |
| Unknown tool | An unregistered name runs nothing and the model is told | That registered tools are safe |
| Tool raises | The run continues; exception text reaches neither the model nor the events | That side effects are undone, or that a hang is handled |
| Never finishes | Exactly three model calls, then `stopped` | Any limit on time or cost |
| Model error | `failed` with an event | That retrying would work |

**Controls removed, on a temporary copy.** Each change made exactly one test fail, the one written for it: no turn limit; an unknown name falling back to a registered tool; tool exceptions not caught; exception text sent to the model.

## Questions and small experiments (optional)

- Predict: with `max_turns=3` and a model that always requests `add`, how many times does `add` run, and how many of its results does the model see?
- Failure scenario: a `send_email` tool sends the email and then raises a timeout error. What does the model see, what might it do next, and who should prevent the problem?
