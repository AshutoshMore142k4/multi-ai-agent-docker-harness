"""Turn one tool call from the LLM into one sandbox call. Errors go back to the LLM as text."""
from typing import Any

from pydantic import ValidationError

from ._tools import MODELS


def execute(sandbox, name, raw_args):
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
        code, output = sandbox.exec(args.command)
        return f"exit code {code}\n{output}"
    except Exception as e:  # the model sees the failure and can try again
        return f"error: {type(e).__name__}: {e}"
