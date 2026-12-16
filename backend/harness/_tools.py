"""The agent's tools. One Pydantic model per tool is both the schema the LLM sees and the validator."""
from pydantic import BaseModel, ConfigDict, Field


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ListFiles(_Args):
    """List files in the workspace."""

    path: str = Field(".", max_length=500, description="Path relative to /workspace")


class ReadFile(_Args):
    """Read a text file."""

    path: str = Field(min_length=1, max_length=500, description="Path relative to /workspace")


class WriteFile(_Args):
    """Create or overwrite a text file."""

    path: str = Field(min_length=1, max_length=500, description="Path relative to /workspace")
    content: str = Field(max_length=1_000_000)


class RunCommand(_Args):
    """Run a shell command in /workspace. Returns exit code and output. No internet."""

    command: str = Field(min_length=1, max_length=10_000)


MODELS: dict[str, type[_Args]] = {
    "list_files": ListFiles,
    "read_file": ReadFile,
    "write_file": WriteFile,
    "run_command": RunCommand,
}


def _schema(name, model):
    parameters = model.model_json_schema()
    return {
        "type": "function",
        "function": {"name": name, "description": parameters.pop("description"), "parameters": parameters},
    }


TOOLS = [_schema(name, model) for name, model in MODELS.items()]
