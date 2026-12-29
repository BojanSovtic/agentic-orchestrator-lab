"""A bounded agent loop. The model requests tools; only this code executes them."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Literal

from orchestrator_lab.models.base import FinalAnswer, Message, Model, ToolCall

type Tool = Callable[..., str]
type EventKind = Literal[
    "model_error",
    "tool_unknown",
    "tool_ok",
    "tool_error",
    "completed",
    "stopped",
]


@dataclass(frozen=True)
class Event:
    """One step of a run. It never holds tool arguments, tool results or answers."""

    turn: int
    kind: EventKind
    detail: str = ""


@dataclass(frozen=True)
class AgentResult:
    status: Literal["completed", "stopped", "failed"]
    answer: str | None
    events: tuple[Event, ...]


def run_agent(
    model: Model, tools: Mapping[str, Tool], task: str, max_turns: int
) -> AgentResult:
    """Run until a final answer, a model error or max_turns model calls."""
    messages = [Message("user", task)]
    events: list[Event] = []

    for turn in range(1, max_turns + 1):
        try:
            # A tuple, so the model cannot change the loop's own history.
            reply = model.reply(tuple(messages))
        except Exception as error:  # noqa: BLE001 - any model failure ends the run
            events.append(Event(turn, "model_error", type(error).__name__))
            return AgentResult("failed", None, tuple(events))

        if isinstance(reply, FinalAnswer):
            events.append(Event(turn, "completed"))
            return AgentResult("completed", reply.text, tuple(events))

        kind, content = _execute(reply, tools)
        events.append(Event(turn, kind, reply.name))
        messages.append(Message("assistant", "", tool_call=reply))
        messages.append(Message("tool", content))

    events.append(Event(max_turns, "stopped", "turn limit"))
    return AgentResult("stopped", None, tuple(events))


def _execute(call: ToolCall, tools: Mapping[str, Tool]) -> tuple[EventKind, str]:
    """Run one requested tool if it is registered. Failures become messages."""
    tool = tools.get(call.name)
    if tool is None:
        return "tool_unknown", f"Error: unknown tool {call.name!r}"
    try:
        return "tool_ok", tool(**call.args)
    except Exception as error:  # noqa: BLE001 - any tool failure is reported
        # Only the type: exception text can hold paths, data or secrets.
        return "tool_error", f"Error: tool failed with {type(error).__name__}"
