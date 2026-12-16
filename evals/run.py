"""Run the eval suite against the configured model and write a report.

uv run python -m evals.run                      # guardrail cases and every coding task
uv run python -m evals.run --guardrails-only    # no model, no Docker
uv run python -m evals.run --tasks fizzbuzz roman --min-pass-rate 1
"""
import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from config import get_settings
from guardrails import BudgetExceeded, RunBudget
from harness import Limits, StepLimitReached, run_pipeline
from sandbox import Sandbox

from . import guardrail_cases
from .tasks import TASKS, Task

ROOT = Path(__file__).resolve().parent.parent
HIDDEN = "hidden_eval_test.py"


def grade(box, task: Task) -> tuple[bool, str]:
    box.write_file(HIDDEN, task.test)
    code, output = box.exec(f"python3 -m pytest -q -p no:cacheprovider {HIDDEN}", timeout=60)
    return code == 0, output


def run_task(task: Task, max_tokens: int) -> dict:
    settings = get_settings()
    budget = RunBudget(max_tokens, settings.forge_max_seconds)
    started, calls, revisions, error = time.monotonic(), [], 0, None
    box = Sandbox.create()
    try:
        for path, content in task.setup.items():
            box.write_file(path, content)
        try:
            result = run_pipeline(
                task.prompt, box, budget, lambda agent, tool, args, out: calls.append(tool),
                models={role: settings.model_for(role) for role in ("planner", "coder", "reviewer")},
                limits=Limits(settings.forge_max_steps, settings.forge_max_revisions),
            )
            status, revisions = result.status, result.revisions
        except StepLimitReached:
            status = "failed"
        except BudgetExceeded:
            status = "budget_exceeded"
        except Exception as e:  # provider or infrastructure failure: record it and carry on
            status, error = "error", type(e).__name__
        passed, _ = grade(box, task)
    finally:
        box.destroy()
    return {
        "task": task.name, "passed": passed, "status": status, "error": error, "revisions": revisions,
        "tokens": budget.tokens, "seconds": round(time.monotonic() - started, 1),
        "tool_calls": len([c for c in calls if c not in ("plan", "verdict")]),
    }


def markdown(report: dict) -> str:
    lines = [f"# Eval report\n\n{report['date']}, model `{report['model']}`\n"]
    guards = report["guardrails"]
    lines.append(f"**Guardrail cases:** {sum(r['passed'] for r in guards)}/{len(guards)} correct\n")
    tasks = report["tasks"]
    if tasks:
        lines.append(f"**Coding tasks:** {sum(t['passed'] for t in tasks)}/{len(tasks)} passed their hidden tests, "
                     f"{sum(t['tokens'] for t in tasks):,} tokens\n")
        lines.append("| Task | Passed | Status | Revisions | Tool calls | Tokens | Seconds |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        for t in tasks:
            status = f"{t['status']} ({t['error']})" if t["error"] else t["status"]
            lines.append(f"| {t['task']} | {'yes' if t['passed'] else 'no'} | {status} | {t['revisions']} | "
                         f"{t['tool_calls']} | {t['tokens']:,} | {t['seconds']} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    names = [t.name for t in TASKS]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tasks", nargs="+", choices=names, default=names)
    parser.add_argument("--guardrails-only", action="store_true")
    parser.add_argument("--min-pass-rate", type=float, default=0.8)
    parser.add_argument("--max-total-tokens", type=int, default=1_000_000, help="hard cap for the whole run")
    parser.add_argument("--out", type=Path, default=ROOT / "evals" / "results")
    args = parser.parse_args(argv)
    load_dotenv(ROOT / ".env")

    report: dict[str, Any] = {
        "date": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "model": "none" if args.guardrails_only else get_settings().model,
        "guardrails": guardrail_cases.score(),
        "tasks": [],
    }
    if not args.guardrails_only:
        spent = 0
        for task in (t for t in TASKS if t.name in args.tasks):
            left = args.max_total_tokens - spent
            if left <= 0:
                print("token cap reached, stopping")
                break
            row = run_task(task, min(get_settings().forge_max_tokens, left))
            spent += row["tokens"]
            report["tasks"].append(row)
            print(row)

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "latest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (args.out / "latest.md").write_text(markdown(report), encoding="utf-8")
    print(markdown(report))

    guards_ok = all(r["passed"] for r in report["guardrails"])
    rows = report["tasks"]
    # a task that was never run (token cap) counts against the pass rate
    tasks_ok = args.guardrails_only or sum(t["passed"] for t in rows) / len(args.tasks) >= args.min_pass_rate
    return 0 if guards_ok and tasks_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
