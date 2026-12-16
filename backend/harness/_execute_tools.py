"""Turn one tool call from the LLM into one sandbox call. Errors go back to the LLM as text."""
import logging
from typing import Any

from pydantic import ValidationError

from guardrails import check_command
from observability import metrics

from ._tools import MODELS

log = logging.getLogger(__name__)


def execute(sandbox, name, raw_args, seconds_left: float = 30):
    if name not in MODELS:
        return f"error: unknown tool {name}"
    try:
        args: Any = MODELS[name].model_validate_json(raw_args or "{}")
    except ValidationError as e:
        details = "; ".join(f"{'.'.join(map(str, err['loc'])) or 'arguments'}: {err['msg']}" for err in e.errors())
        return f"error: invalid arguments: {details}"
    try:
        if name == "list_files":
            return sandbox.list_files(args.path)
        if name == "read_file":
            return sandbox.read_file(args.path)
        if name == "write_file":
            return sandbox.write_file(args.path, args.content)
        refused = check_command(args.command)
        if refused:
            log.warning("guardrail refused a command: %s", refused)
            metrics.BLOCKED.labels("command_policy").inc()
            return f"error: command refused by policy: {refused}"
        code, output = sandbox.exec(args.command, timeout=max(1, min(30, int(seconds_left))))
        return f"exit code {code}\n{output}"
    except Exception as e:  # the model sees the failure and can try again
        return f"error: {type(e).__name__}: {e}"
