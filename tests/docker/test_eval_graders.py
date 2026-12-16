"""A grader must pass a correct solution and fail an empty workspace."""
import pytest
from evals.run import grade
from evals.tasks import TASKS

from sandbox import Sandbox

pytestmark = pytest.mark.docker


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.name)
def test_grader(task):
    box = Sandbox.create()
    try:
        for path, content in task.setup.items():
            box.write_file(path, content)
        assert not grade(box, task)[0], "passed before any work was done"
        for path, content in task.reference.items():
            box.write_file(path, content)
        passed, output = grade(box, task)
        assert passed, output
    finally:
        box.destroy()
