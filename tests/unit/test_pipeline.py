import json
from types import SimpleNamespace

import pytest

from guardrails import BudgetExceeded, RunBudget
from harness import Limits, StepLimitReached, _agent_loop, _orchestrator, run_pipeline
from harness._schemas import Plan, parse

PLAN = json.dumps({"steps": ["do it"], "acceptance_checks": ["it works"]})
APPROVE = json.dumps({"verdict": "approve", "reasons": []})
REVISE = json.dumps({"verdict": "revise", "reasons": ["add a test"]})


def say(text):
    return SimpleNamespace(content=text, tool_calls=None)


def use(name, arguments="{}"):
    call = SimpleNamespace(id="c1", function=SimpleNamespace(name=name, arguments=arguments))
    return SimpleNamespace(content=None, tool_calls=[call])


class Model:
    """Plays back one script per role and remembers what it was sent."""

    def __init__(self, planner=(PLAN,), coder=(), reviewer=(), tokens=10):
        self.scripts = {"planner": list(planner), "coder": list(coder), "reviewer": list(reviewer)}
        self.seen, self.tokens = [], tokens

    def __call__(self, messages, tools=None, model=None):
        role = messages[0]["content"].split()[3].rstrip(".")
        self.seen.append((role, [dict(m) for m in messages], tools))
        reply = self.scripts[role].pop(0)
        return (say(reply) if isinstance(reply, str) else reply), self.tokens


@pytest.fixture
def run(monkeypatch):
    def _run(model, sandbox=None, budget=None, **limits):
        for module in (_agent_loop, _orchestrator):
            monkeypatch.setattr(module, "chat", model)
        steps = []
        box = sandbox or SimpleNamespace(list_files=lambda path: "a.py")
        result = run_pipeline("task", box, budget or RunBudget(100_000, 60), lambda *a: steps.append(a),
                              limits=Limits(**limits))
        return result, steps

    return _run


def test_plan_code_review(run):
    model = Model(coder=[use("list_files"), "done"], reviewer=[APPROVE])
    result, steps = run(model)
    assert (result.status, result.verdict, result.revisions) == ("done", "approve", 0)
    assert [(s[0], s[1]) for s in steps] == [("planner", "plan"), ("coder", "list_files"), ("reviewer", "verdict")]
    assert model.seen[0][2] is None, "the planner is offered no tools"
    assert {t["function"]["name"] for t in model.seen[-1][2]} == {"list_files", "read_file", "run_command"}


def test_reviewer_feedback_reaches_the_coder(run):
    model = Model(coder=["v1", "v2"], reviewer=[REVISE, APPROVE])
    result, _ = run(model)
    assert (result.status, result.revisions, result.answer) == ("done", 1, "v2")
    second_coder_call = [m for role, m, _ in model.seen if role == "coder"][1]
    assert "add a test" in second_coder_call[-1]["content"]


def test_revisions_are_limited(run):
    model = Model(coder=["v1", "v2"], reviewer=[REVISE, REVISE])
    result, _ = run(model, max_revisions=1)
    assert result.status == "needs_review" and "add a test" in result.answer


def test_reviewer_cannot_write_files(run):
    model = Model(coder=["done"], reviewer=[use("write_file", '{"path": "a", "content": "b"}'), APPROVE])
    box = SimpleNamespace(write_file=lambda *a: pytest.fail("reviewer must not write"))
    _, steps = run(model, sandbox=box)
    assert any("may not use write_file" in s[3] for s in steps)


def test_invalid_json_is_repaired_once(run):
    model = Model(planner=["sure!", PLAN], coder=["done"], reviewer=["looks good", APPROVE])
    result, steps = run(model)
    assert result.status == "done" and '"do it"' in steps[0][3]


def test_unusable_plan_and_verdict_fail_safe(run):
    model = Model(planner=["no", "still no"], coder=["done"], reviewer=["no", "no"])
    result, steps = run(model)
    assert result.status == "needs_review" and result.verdict is None
    assert "task" in steps[0][3]  # fell back to the task itself


def test_step_limit(run):
    model = Model(coder=[use("list_files")] * 2)
    with pytest.raises(StepLimitReached):
        run(model, max_steps=2)


def test_token_budget_stops_the_run(run):
    budget = RunBudget(max_tokens=1000, max_seconds=60)
    with pytest.raises(BudgetExceeded):
        run(Model(coder=[use("list_files")] * 5, tokens=600), budget=budget)
    assert budget.tokens == 1200


def test_secrets_never_reach_the_model_or_the_step_log(run):
    key = "AKIA" + "A" * 16
    model = Model(coder=[use("list_files"), f"found {key}"], reviewer=[APPROVE])
    result, steps = run(model, sandbox=SimpleNamespace(list_files=lambda path: f"key={key}"))
    assert key not in result.answer + str(steps) + str([m for _, m, _ in model.seen])
    assert [m for role, m, _ in model.seen if role == "coder"][-1][-1]["content"].startswith("<tool_output>")


def test_json_wrapped_in_prose_is_accepted():
    plan, error = parse(Plan, f"Here you go:\n```json\n{PLAN}\n```")
    assert plan and not error
