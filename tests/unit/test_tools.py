import json

from harness._execute_tools import execute


class FakeSandbox:
    def exec(self, cmd, timeout):
        return 3, f"ran {cmd}"

    def read_file(self, path):
        raise FileNotFoundError(path)


def test_run_command_reports_exit_code():
    assert execute(FakeSandbox(), "run_command", json.dumps({"command": "ls"})) == "exit code 3\nran ls"


def test_bad_input_goes_back_to_the_model_as_text():
    box = FakeSandbox()
    assert "Invalid JSON" in execute(box, "run_command", "{")
    assert "command: Field required" in execute(box, "run_command", "{}")
    assert "valid string" in execute(box, "run_command", '{"command": 1}')
    assert "Extra inputs" in execute(box, "run_command", '{"command": "ls", "sudo": true}')
    assert "unknown tool" in execute(box, "rm_rf", "{}")
    assert execute(box, "read_file", '{"path": "nope"}').startswith("error: FileNotFoundError")
