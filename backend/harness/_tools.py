"""Tool schemas sent to the LLM (OpenAI chat-completions format)."""


def _tool(name, description, properties, required):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required},
        },
    }


_PATH = {"type": "string", "description": "Path relative to /workspace"}

TOOLS = [
    _tool("list_files", "List files in the workspace.", {"path": _PATH}, []),
    _tool("read_file", "Read a text file.", {"path": _PATH}, ["path"]),
    _tool("write_file", "Create or overwrite a text file.",
          {"path": _PATH, "content": {"type": "string"}}, ["path", "content"]),
    _tool("run_command", "Run a shell command in /workspace. Returns exit code and output. No internet.",
          {"command": {"type": "string"}}, ["command"]),
]
