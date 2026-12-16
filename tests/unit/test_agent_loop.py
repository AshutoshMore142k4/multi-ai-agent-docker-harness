from types import SimpleNamespace

import pytest

from guardrails import BudgetExceeded, RunBudget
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
    monkeypatch.setattr(_agent_loop, "chat", lambda messages, tools: (replies.pop(0), 10))
    steps = []
    answer = _agent_loop.run_agent("task", FakeSandbox(), RunBudget(1000, 60), on_step=lambda *a: steps.append(a))
    assert answer == "all done"
    assert steps == [(1, "list_files", "{}", "a.py")]


def test_loop_stops_at_the_step_limit(monkeypatch):
    again = SimpleNamespace(content=None, tool_calls=[_call("list_files", "{}")])
    monkeypatch.setattr(_agent_loop, "chat", lambda messages, tools: (again, 10))
    with pytest.raises(_agent_loop.StepLimitReached):
        _agent_loop.run_agent("task", FakeSandbox(), RunBudget(1000, 60), max_steps=2)


def test_token_budget_stops_the_run(monkeypatch):
    again = SimpleNamespace(content=None, tool_calls=[_call("list_files", "{}")])
    monkeypatch.setattr(_agent_loop, "chat", lambda messages, tools: (again, 600))
    budget = RunBudget(max_tokens=1000, max_seconds=60)
    with pytest.raises(BudgetExceeded):
        _agent_loop.run_agent("task", FakeSandbox(), budget)
    assert budget.tokens == 1200


def test_secrets_never_reach_the_model_or_the_step_log(monkeypatch):
    key = "AKIA" + "A" * 16
    replies = [
        SimpleNamespace(content=None, tool_calls=[_call("list_files", "{}")]),
        SimpleNamespace(content=f"found {key}", tool_calls=None),
    ]
    seen, steps = [], []

    def chat(messages, tools):
        seen.append(list(messages))
        return replies.pop(0), 1

    monkeypatch.setattr(_agent_loop, "chat", chat)
    box = SimpleNamespace(list_files=lambda path: f"key={key}")
    answer = _agent_loop.run_agent("task", box, RunBudget(1000, 60), on_step=lambda *a: steps.append(a))
    tool_message = seen[-1][-1]["content"]
    assert key not in answer + str(steps) + tool_message
    assert tool_message.startswith("<tool_output>")
