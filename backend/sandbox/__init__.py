"""Public interface of the sandbox module. Swap Docker for E2B by rewriting the private files only."""
from ._sandbox_executor import WorkspaceTooLarge, exec_cmd, export_zip, list_files, read_file, write_file
from ._sandbox_setup import cleanup_leftovers, create_container, destroy_container, ping


class Sandbox:
    def __init__(self, container):
        self._c = container

    @classmethod
    def create(cls):
        return cls(create_container())

    def exec(self, cmd, timeout=30):
        return exec_cmd(self._c, cmd, timeout)

    def list_files(self, path="."):
        return list_files(self._c, path)

    def read_file(self, path):
        return read_file(self._c, path)

    def write_file(self, path, content):
        return write_file(self._c, path, content)

    def export_zip(self):
        return export_zip(self._c)

    def destroy(self):
        destroy_container(self._c)


__all__ = ["Sandbox", "WorkspaceTooLarge", "cleanup_leftovers", "ping"]
