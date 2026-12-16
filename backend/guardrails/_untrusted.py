"""Tool output is data. File contents and program output can try to instruct the model."""

_TAG = "tool_output"


def wrap_tool_output(text: str) -> str:
    # output must not be able to close its own wrapper
    safe = text.replace(f"</{_TAG}", f"<\\/{_TAG}")
    return f"<{_TAG}>\n{safe}\n</{_TAG}>"
