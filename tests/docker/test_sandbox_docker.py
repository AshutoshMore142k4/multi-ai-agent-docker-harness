"""Real containers. Run with: uv run pytest -m docker"""
import io
import time
import zipfile

import pytest

from sandbox import Sandbox, WorkspaceTooLarge

pytestmark = pytest.mark.docker


@pytest.fixture
def box():
    sandbox = Sandbox.create()
    yield sandbox
    sandbox.destroy()


def test_write_run_read_and_export(box):
    box.write_file("app/hello.py", "print('hello')\n")
    assert box.exec("python3 app/hello.py") == (0, "hello\n")
    assert "app/hello.py" in box.list_files()
    assert box.read_file("app/hello.py") == "print('hello')\n"
    with zipfile.ZipFile(io.BytesIO(box.export_zip())) as zf:
        assert "app/hello.py" in zf.namelist()


def test_no_network_and_not_root(box):
    code, _ = box.exec("python3 -c \"import socket; socket.create_connection(('1.1.1.1', 53), 2)\"")
    assert code != 0
    assert box.exec("id -u") == (0, "1000\n")


def test_commands_are_killed_at_the_timeout(box):
    code, output = box.exec("sleep 10", timeout=1)
    assert code == 124 and "killed" in output


def test_output_is_capped(box):
    code, output = box.exec("yes | head -c 5000000")
    assert code == 0 and len(output) < 9000 and "truncated" in output


def test_background_processes_do_not_block_the_call(box):
    start = time.monotonic()
    assert box.exec("sleep 60 & echo started") == (0, "started\n")
    assert time.monotonic() - start < 15


def test_huge_workspace_is_not_exported(box):
    box.exec("for i in 1 2; do head -c 40000000 /dev/zero > big$i; done")
    with pytest.raises(WorkspaceTooLarge):
        box.export_zip()
