"""Business logic: runs one project from start to finish. The only module that wires the others."""
import logging
import threading
from functools import lru_cache

import DB
from config import get_settings
from guardrails import BudgetExceeded, RunBudget
from harness import StepLimitReached, run_agent
from sandbox import Sandbox, WorkspaceTooLarge

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _slots():
    """Caps how many sandboxes run at once on this machine."""
    return threading.Semaphore(get_settings().forge_max_parallel)


def start_project(user_id, prompt):
    settings = get_settings()
    project_id = DB.create_project(
        user_id, prompt, settings.forge_max_active_runs, settings.forge_max_runs_per_hour
    )
    threading.Thread(target=_run, args=(project_id, prompt), daemon=True).start()
    return project_id


def _run(project_id, prompt):
    with _slots():
        sandbox = None
        try:
            DB.set_status(project_id, "running")
            sandbox = Sandbox.create()
            settings = get_settings()
            budget = RunBudget(settings.forge_max_tokens, settings.forge_max_seconds)
            try:
                answer, status = run_agent(
                    prompt, sandbox, budget, max_steps=settings.forge_max_steps,
                    on_step=lambda n, tool, args, result: DB.save_step(project_id, n, tool, args, result),
                ), "done"
            except StepLimitReached as e:
                answer, status = str(e), "failed"
            except BudgetExceeded as e:
                answer, status = str(e), "budget_exceeded"
            try:
                key = DB.upload_zip(project_id, sandbox.export_zip())
            except WorkspaceTooLarge as e:
                key, answer = None, f"{answer}\n\nFiles were not saved: {e}."
            DB.finish_project(project_id, status, answer, key)
        except Exception:
            # Details can hold connection strings or file paths: log them, show the user a reference.
            log.exception("run %s failed", project_id)
            message = f"The run failed with an internal error. Run id: {project_id}"
            DB.finish_project(project_id, "failed", message, None)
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
