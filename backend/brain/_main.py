"""Business logic: runs one project from start to finish. The only module that wires the others."""
import itertools
import logging
import threading
from functools import lru_cache

import DB
from config import get_settings
from guardrails import BudgetExceeded, Cancelled, RunBudget
from harness import Limits, StepLimitReached, run_pipeline
from sandbox import Sandbox, WorkspaceTooLarge

log = logging.getLogger(__name__)
# runs live in this process, so cancel only works with a single API instance
_cancels: dict[str, threading.Event] = {}


@lru_cache(maxsize=1)
def _slots():
    """Caps how many sandboxes run at once on this machine."""
    return threading.Semaphore(get_settings().forge_max_parallel)


def start_project(user_id, prompt):
    settings = get_settings()
    project_id = DB.create_project(
        user_id, prompt, settings.forge_max_active_runs, settings.forge_max_runs_per_hour
    )
    _cancels[project_id] = threading.Event()
    threading.Thread(target=_run, args=(project_id, prompt), daemon=True).start()
    return project_id


def cancel_project(user_id, project_id):
    """True if the run will stop, False if it already finished, None if it is not this user's."""
    if not DB.get_project(user_id, project_id):
        return None
    event = _cancels.get(project_id)
    if not event:
        return False
    event.set()  # honoured before the next model call or tool call
    return True


def _run(project_id, prompt):
    cancel = _cancels.setdefault(project_id, threading.Event())
    try:
        with _slots():
            if cancel.is_set():  # cancelled while queued
                DB.finish_project(project_id, "cancelled", "Cancelled by user.", None)
            else:
                _execute(project_id, prompt, cancel)
    finally:
        _cancels.pop(project_id, None)


def _execute(project_id, prompt, cancel):
    settings = get_settings()
    sandbox = None
    budget = RunBudget(settings.forge_max_tokens, settings.forge_max_seconds, cancel)
    numbers = itertools.count(1)

    def on_step(agent, tool, args, result):
        DB.save_step(project_id, next(numbers), agent, tool, args, result)

    try:
        DB.set_status(project_id, "running")
        sandbox = Sandbox.create()
        revisions, verdict = 0, None
        try:
            done = run_pipeline(
                prompt, sandbox, budget, on_step,
                models={role: settings.model_for(role) for role in ("planner", "coder", "reviewer")},
                limits=Limits(settings.forge_max_steps, settings.forge_max_revisions),
            )
            status, answer, revisions, verdict = done.status, done.answer, done.revisions, done.verdict
        except StepLimitReached as e:
            status, answer = "failed", str(e)
        except BudgetExceeded as e:
            status, answer = "budget_exceeded", str(e)
        except Cancelled as e:
            status, answer = "cancelled", str(e)
        try:
            key = DB.upload_zip(project_id, sandbox.export_zip())
        except WorkspaceTooLarge as e:
            key, answer = None, f"{answer}\n\nFiles were not saved: {e}."
        DB.finish_project(project_id, status, answer, key, budget.tokens, revisions, verdict)
    except Exception:
        # Details can hold connection strings or file paths: log them, show the user a reference.
        log.exception("run %s failed", project_id)
        message = f"The run failed with an internal error. Run id: {project_id}"
        DB.finish_project(project_id, "failed", message, None, budget.tokens)
    finally:
        if sandbox:
            sandbox.destroy()


def get_project(user_id, project_id):
    return DB.get_project(user_id, project_id)


def list_projects(user_id):
    return DB.list_projects(user_id)


def get_download_url(user_id, project_id):
    project = DB.get_project(user_id, project_id)
    if not project or not project["zip_key"]:
        return None
    return DB.signed_url(project["zip_key"])
