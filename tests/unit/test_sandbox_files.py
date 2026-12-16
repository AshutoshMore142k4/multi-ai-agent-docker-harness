import io
import tarfile
import zipfile

import pytest

from sandbox._sandbox_executor import MAX_OUTPUT, _truncate, export_zip, safe_path


@pytest.mark.parametrize("path", ["a.py", "./src/a.py", ".", "/workspace/a.py"])
def test_paths_inside_the_workspace_are_allowed(path):
    assert safe_path(path).startswith("/workspace")


@pytest.mark.parametrize("path", ["../etc/passwd", "/etc/passwd", "a/../../x", "/workspace-evil/x"])
def test_paths_outside_the_workspace_are_blocked(path):
    with pytest.raises(ValueError):
        safe_path(path)


def test_long_output_keeps_the_tail():
    out = _truncate("x" * MAX_OUTPUT + "END")
    assert out.endswith("END") and "truncated" in out


def test_export_zip_drops_the_workspace_prefix():
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        info = tarfile.TarInfo("workspace/app/a.py")
        info.size = 2
        tar.addfile(info, io.BytesIO(b"hi"))

    class Container:
        def get_archive(self, path):
            return [buf.getvalue()], {}

    with zipfile.ZipFile(io.BytesIO(export_zip(Container()))) as zf:
        assert zf.namelist() == ["app/a.py"]
