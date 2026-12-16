"""Plan, code, review. The reviewer can send the work back a limited number of times."""
import logging
from dataclasses import dataclass

from guardrails import RunBudget, redact, wrap_tool_output
from observability import span

from ._agent_loop import StepLimitReached, run_tools
from ._LLM_client import chat
from ._roles import CODER, PLANNER, REVIEWER
from ._schemas import Plan, Verdict, parse

log = logging.getLogger(__name__)
REVIEWER_STEPS = 10


@dataclass
class Result:
    status: str  # done | needs_review
    answer: str
    revisions: int = 0
    verdict: str | None = None


@dataclass
class Limits:
    max_steps: int = 25
    max_revisions: int = 2


def _bullets(items):
    return "\n".join(f"- {item}" for item in items)


def _reply_as(schema, messages, first, budget, model):
    """Validate a JSON reply, asking once for a repair. Returns None if it is still invalid."""
    text = first
    for attempt in range(2):
        value, error = parse(schema, text)
        if value or attempt:
            return value
        log.warning("invalid %s from the model: %s", schema.__name__, error)
        messages += [
            {"role": "assistant", "content": text},
            {"role": "user", "content": f"That reply was invalid ({error}). Reply with only the JSON object."},
        ]
        budget.check()
        reply, tokens = chat(messages, None, model)
        budget.add_tokens(tokens)
        text = reply.content


def _plan(task, budget, model):
    messages = [{"role": "system", "content": PLANNER.prompt}, {"role": "user", "content": task}]
    with span("agent planner", {"gen_ai.agent.name": "planner"}):
        budget.check()
        reply, tokens = chat(messages, None, model)
        budget.add_tokens(tokens)
        plan = _reply_as(Plan, messages, reply.content, budget, model)
    # a bad plan should not sink the run: the task itself is still a plan
    return plan or Plan(steps=[task[:500]], acceptance_checks=["The task as written is satisfied."])


def _review(task, plan, summary, sandbox, budget, on_step, model):
    request = (
        f"Task:\n{task}\n\nAcceptance checks:\n{_bullets(plan.acceptance_checks)}\n\n"
        f"The coder reports:\n{wrap_tool_output(summary)}"
    )
    messages = [{"role": "system", "content": REVIEWER.prompt}, {"role": "user", "content": request}]
    try:
        reply = run_tools(REVIEWER, messages, sandbox, budget, on_step, model, REVIEWER_STEPS)
    except StepLimitReached:
        return None
    return _reply_as(Verdict, messages, reply, budget, model)


def run_pipeline(task, sandbox, budget: RunBudget, on_step, models=None, limits=None) -> Result:
    """on_step(agent, tool, args, result) is called for the plan, every tool call and every verdict."""
    models, limits = models or {}, limits or Limits()

    plan = _plan(task, budget, models.get("planner"))
    on_step("planner", "plan", "", redact(plan.model_dump_json()))

    coder = [
        {"role": "system", "content": CODER.prompt},
        {"role": "user", "content": f"Task:\n{task}\n\nPlan:\n{_bullets(plan.steps)}\n\n"
                                    f"Acceptance checks:\n{_bullets(plan.acceptance_checks)}"},
    ]
    for revision in range(limits.max_revisions + 1):
        summary = run_tools(CODER, coder, sandbox, budget, on_step, models.get("coder"), limits.max_steps)
        verdict = _review(task, plan, summary, sandbox, budget, on_step, models.get("reviewer"))
        if not verdict:
            note = "The reviewer did not return a usable verdict."
            return Result("needs_review", f"{summary}\n\n{note}", revision, None)
        on_step("reviewer", "verdict", "", redact(verdict.model_dump_json()))
        if verdict.verdict == "approve":
            return Result("done", summary, revision, "approve")
        feedback = redact(_bullets(verdict.reasons) or "- (no reason given)")
        coder += [
            {"role": "assistant", "content": summary},
            {"role": "user", "content": f"The reviewer asks for changes:\n{feedback}"},
        ]
    answer = f"{summary}\n\nThe reviewer still has concerns:\n{feedback}"
    return Result("needs_review", answer, limits.max_revisions, "revise")
