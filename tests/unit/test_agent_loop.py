from types import SimpleNamespace

import pytest

from harness import _agent_loop


def _call(name, arguments):
    return SimpleNamespace(id="c1", function=SimpleNamespace(name=name, arguments=arguments))


class FakeSandbox:
    def list_files(self, path="."):
        return "a.py"


def test_loop_runs_tools_then_returns_the_answer(monkeypatch):
    replies = [
        SimpleNamespace(content=None, tool_calls=[_call("list_files", "{}")]),
        SimpleNamespace(content="all done", tool_calls=None),
    ]
    monkeypatch.setattr(_agent_loop, "chat", lambda messages, tools: replies.pop(0))
    steps = []
    answer = _agent_loop.run_agent("task", FakeSandbox(), on_step=lambda *a: steps.append(a))
    assert answer == "all done"
    assert steps == [(1, "list_files", "{}", "a.py")]


def test_loop_stops_at_the_step_limit(monkeypatch):
    again = SimpleNamespace(content=None, tool_calls=[_call("list_files", "{}")])
    monkeypatch.setattr(_agent_loop, "chat", lambda messages, tools: again)
    with pytest.raises(_agent_loop.StepLimitReached):
        _agent_loop.run_agent("task", FakeSandbox(), max_steps=2)
