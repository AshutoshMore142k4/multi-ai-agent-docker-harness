import threading

import pytest

from brain import _main
from DB._projects import _text
from guardrails import BudgetExceeded
from harness import StepLimitReached


class FakeSandbox:
    destroyed = False

    def export_zip(self):
        return b"zip"

    def destroy(self):
        FakeSandbox.destroyed = True


@pytest.fixture
def finished(monkeypatch):
    saved = []
    monkeypatch.setattr(_main.DB, "set_status", lambda *a: None)
    monkeypatch.setattr(_main.DB, "upload_zip", lambda pid, data: "key")
    monkeypatch.setattr(_main.DB, "finish_project", lambda *a: saved.append(a))
    monkeypatch.setattr(_main.Sandbox, "create", classmethod(lambda cls: FakeSandbox()))
    return saved


def test_step_limit_is_a_failure_but_files_are_kept(finished, monkeypatch):
    def run(*a, **k):
        raise StepLimitReached("Stopped: hit the 25-step limit.")

    monkeypatch.setattr(_main, "run_pipeline", run)
    _main._run("p1", "task")
    assert finished == [("p1", "failed", "Stopped: hit the 25-step limit.", "key", 0, 0, None)]
    assert FakeSandbox.destroyed


def test_internal_errors_are_not_shown_to_the_user(finished, monkeypatch):
    def run(*a, **k):
        raise RuntimeError("password=hunter2")

    monkeypatch.setattr(_main, "run_pipeline", run)
    _main._run("p2", "task")
    ((_, status, answer, key, _tokens),) = finished
    assert status == "failed" and key is None and "hunter2" not in answer and "p2" in answer


def test_budget_stop_has_its_own_status(finished, monkeypatch):
    def run(*a, **k):
        raise BudgetExceeded("Stopped: too many tokens.")

    monkeypatch.setattr(_main, "run_pipeline", run)
    _main._run("p3", "task")
    assert finished == [("p3", "budget_exceeded", "Stopped: too many tokens.", "key", 0, 0, None)]


def test_a_run_cancelled_while_queued_never_starts(finished, monkeypatch):
    event = threading.Event()
    event.set()
    monkeypatch.setitem(_main._cancels, "p4", event)
    monkeypatch.setattr(_main, "run_pipeline", lambda *a, **k: pytest.fail("must not run"))
    _main._run("p4", "task")
    assert finished == [("p4", "cancelled", "Cancelled by user.", None)]
    assert "p4" not in _main._cancels


def test_cancel_is_owner_only(monkeypatch):
    status = {"p5": "running", "finished": "done"}
    monkeypatch.setattr(_main.DB, "get_project", lambda user, pid: {"status": status[pid]} if user == "alice" else None)
    event = threading.Event()
    monkeypatch.setitem(_main._cancels, "p5", event)
    assert _main.cancel_project("bob", "p5") is None and not event.is_set()
    assert _main.cancel_project("alice", "p5") is True and event.is_set()
    assert _main.cancel_project("alice", "finished") is False


def test_text_is_made_safe_for_postgres():
    assert _text("a\x00b\ud800") == "ab?"
