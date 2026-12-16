"""Business logic: runs one project from start to finish. The only module that wires the others."""
import os
import threading

import DB
from harness import run_agent
from sandbox import Sandbox

# Cap how many sandboxes run at once on this machine
_slots = threading.Semaphore(int(os.getenv("FORGE_MAX_PARALLEL", "3")))


def start_project(user_id, prompt):
    project_id = DB.create_project(user_id, prompt)
    threading.Thread(target=_run, args=(project_id, prompt), daemon=True).start()
    return project_id


def _run(project_id, prompt):
    with _slots:
        DB.set_status(project_id, "running")
        sandbox = None
        try:
            sandbox = Sandbox.create()
            answer = run_agent(
                prompt, sandbox,
                on_step=lambda n, tool, args, result: DB.save_step(project_id, n, tool, args, result),
            )
            key = DB.upload_zip(project_id, sandbox.export_zip())
            DB.finish_project(project_id, "done", answer, key)
        except Exception as e:
            DB.finish_project(project_id, "failed", f"{type(e).__name__}: {e}", None)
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
