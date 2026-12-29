"""A deterministic model for tests: it replays a fixed list of replies."""

from collections.abc import Sequence

from orchestrator_lab.models.base import FinalAnswer, Message, ToolCall


class ScriptedModel:
    def __init__(self, replies: Sequence[ToolCall | FinalAnswer]) -> None:
        self._replies = list(replies)
        self.calls: list[tuple[Message, ...]] = []
        """The messages received in each call, so tests can check what the model saw."""

    def reply(self, messages: Sequence[Message]) -> ToolCall | FinalAnswer:
        self.calls.append(tuple(messages))
        if len(self.calls) > len(self._replies):
            raise RuntimeError("ScriptedModel has no replies left")
        return self._replies[len(self.calls) - 1]
