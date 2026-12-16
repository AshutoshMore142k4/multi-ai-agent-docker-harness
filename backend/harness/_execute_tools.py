"""Turn one tool call from the LLM into one sandbox call. Errors go back to the LLM as text."""
import json


def execute(sandbox, name, raw_args):
    try:
        args = json.loads(raw_args or "{}")
    except json.JSONDecodeError:
        return "error: arguments were not valid JSON"
    try:
        if name == "list_files":
            return sandbox.list_files(args.get("path", "."))
        if name == "read_file":
            return sandbox.read_file(args["path"])
        if name == "write_file":
            return sandbox.write_file(args["path"], args["content"])
        if name == "run_command":
            code, output = sandbox.exec(args["command"])
            return f"exit code {code}\n{output}"
        return f"error: unknown tool {name}"
    except KeyError as e:
        return f"error: missing argument {e}"
    except Exception as e:  # the model sees the failure and can try again
        return f"error: {type(e).__name__}: {e}"
