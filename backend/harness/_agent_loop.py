"""The tool loop every role shares: an LLM call inside a for loop."""
from guardrails import RunBudget, redact, wrap_tool_output
from observability import metrics, span

from ._execute_tools import execute
from ._LLM_client import chat
from ._roles import Role
from ._tools import MODELS, TOOLS


class StepLimitReached(Exception):
    """The model was still calling tools when it ran out of turns."""


def run_tools(role: Role, messages, sandbox, budget: RunBudget, on_step, model=None, max_steps=25) -> str:
    """Run one role until it stops calling tools. Appends to `messages`; returns the final reply."""
    with span(f"agent {role.name}", {"gen_ai.agent.name": role.name}):
        return _loop(role, messages, sandbox, budget, on_step, model, max_steps)


def _call_tool(role, call, sandbox, budget):
    name = call.function.name
    label = name if name in MODELS else "unknown"  # the model chooses the name: keep labels bounded
    with span(f"execute_tool {label}", {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": label}):
        if name in role.tools:
            result = redact(execute(sandbox, name, call.function.arguments, budget.seconds_left()))
        else:  # never trust the model to stay within the tools it was offered
            metrics.BLOCKED.labels("tool_not_allowed").inc()
            result = f"error: the {role.name} may not use {name}"
    metrics.TOOL_CALLS.labels(label, "error" if result.startswith("error:") else "ok").inc()
    return result


def _loop(role, messages, sandbox, budget, on_step, model, max_steps):
    schemas = [t for t in TOOLS if t["function"]["name"] in role.tools]
    for _ in range(max_steps):
        budget.check()
        reply, tokens = chat(messages, schemas, model)
        budget.add_tokens(tokens)
        calls = reply.tool_calls or []
        if not calls:  # the model stopped asking for tools: done
            return redact(reply.content or "(no summary)")
        messages.append({
            "role": "assistant",
            "content": reply.content,
            "tool_calls": [
                {"id": c.id, "type": "function",
                 "function": {"name": c.function.name, "arguments": c.function.arguments}}
                for c in calls
            ],
        })
        for call in calls:
            budget.check()
            result = _call_tool(role, call, sandbox, budget)
            on_step(role.name, call.function.name, redact(call.function.arguments), result)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": wrap_tool_output(result)})
    raise StepLimitReached(f"Stopped: the {role.name} hit the {max_steps}-step limit.")
