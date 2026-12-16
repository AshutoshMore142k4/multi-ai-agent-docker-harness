from evals import guardrail_cases
from evals.run import main
from evals.tasks import TASKS


def test_every_guardrail_case_behaves():
    assert [r for r in guardrail_cases.score() if not r["passed"]] == []


def test_task_names_are_unique():
    assert len({t.name for t in TASKS}) == len(TASKS) == 10


def test_guardrails_only_run_writes_a_report(tmp_path):
    assert main(["--guardrails-only", "--out", str(tmp_path)]) == 0
    assert "Guardrail cases" in (tmp_path / "latest.md").read_text(encoding="utf-8")
