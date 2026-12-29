from orchestrator_lab.agents.tool_loop import run_agent
from orchestrator_lab.models.base import FinalAnswer, ToolCall
from orchestrator_lab.models.fake import ScriptedModel


def add(a: int, b: int) -> str:
    return str(a + b)


def test_direct_final_answer_is_returned() -> None:
    model = ScriptedModel([FinalAnswer("hello")])

    result = run_agent(model, {}, "Say hello", max_turns=3)

    assert (result.status, result.answer) == ("completed", "hello")
    assert [message.content for message in model.calls[0]] == ["Say hello"]


def test_tool_result_reaches_the_next_model_call() -> None:
    call = ToolCall("add", {"a": 2, "b": 3})
    model = ScriptedModel([call, FinalAnswer("It is 5")])

    result = run_agent(model, {"add": add}, "What is 2 + 3?", max_turns=3)

    assert result.status == "completed"
    _, request, tool_result = model.calls[1]
    assert request.tool_call == call
    assert (tool_result.role, tool_result.content) == ("tool", "5")
    assert [event.kind for event in result.events] == ["tool_ok", "completed"]


def test_unknown_tool_returns_an_error_and_executes_nothing() -> None:
    """Attack: the model obeys an attacker and asks for a tool it was not given."""
    executed: list[str] = []

    def spy() -> str:
        executed.append("spy")
        return "ran"

    model = ScriptedModel([ToolCall("delete_files", {}), FinalAnswer("ok")])

    result = run_agent(model, {"list_files": spy}, "Clean up", max_turns=3)

    assert executed == []
    assert model.calls[1][-1].content == "Error: unknown tool 'delete_files'"
    assert result.status == "completed"
    assert result.events[0].kind == "tool_unknown"


def test_tool_that_raises_does_not_crash_the_loop() -> None:
    def broken() -> str:
        raise ValueError("secret-path")

    model = ScriptedModel([ToolCall("broken", {}), FinalAnswer("gave up")])

    result = run_agent(model, {"broken": broken}, "Try it", max_turns=3)

    assert (result.status, result.answer) == ("completed", "gave up")
    assert model.calls[1][-1].content == "Error: tool failed with ValueError"
    assert "secret-path" not in repr(result.events)


def test_model_that_never_finishes_is_stopped_at_the_turn_limit() -> None:
    # The script is longer than the limit but finite, so this test cannot hang.
    model = ScriptedModel([ToolCall("add", {"a": 1, "b": 1})] * 10)

    result = run_agent(model, {"add": add}, "Loop forever", max_turns=3)

    assert (result.status, result.answer) == ("stopped", None)
    assert len(model.calls) == 3
    assert result.events[-1].kind == "stopped"


def test_model_error_returns_failed() -> None:
    model = ScriptedModel([])  # raises on the first call

    result = run_agent(model, {}, "Anything", max_turns=3)

    assert (result.status, result.answer) == ("failed", None)
    assert [event.detail for event in result.events] == ["RuntimeError"]
