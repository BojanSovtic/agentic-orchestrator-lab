"""The contract between the agent loop and any model, fake or real."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True)
class ToolCall:
    """A request from the model. It is data: nothing runs until the loop decides."""

    name: str
    args: Mapping[str, object]


@dataclass(frozen=True)
class FinalAnswer:
    text: str


@dataclass(frozen=True)
class Message:
    role: Literal["user", "assistant", "tool"]
    content: str
    tool_call: ToolCall | None = None


class Model(Protocol):
    def reply(self, messages: Sequence[Message]) -> ToolCall | FinalAnswer: ...
