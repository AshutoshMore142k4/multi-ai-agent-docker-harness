"""Queries: one row per project (a prompt + its run), one row per agent step."""
from ._pool import connection as _db


def _text(value):
    """Postgres rejects NUL bytes and lone surrogates; model and command output can contain both."""
    return value.encode("utf-8", "replace").decode("utf-8").replace("\x00", "")


class RateLimited(Exception):
    pass


def create_project(user_id, prompt, max_active, max_per_hour):
    """Insert a run unless the user is over a limit. The lock stops two requests slipping past together."""
    with _db() as db, db.transaction():
        db.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (user_id,))
        used = db.execute(
            "SELECT count(*) FILTER (WHERE status IN ('queued', 'running')) AS active, "
            "count(*) FILTER (WHERE created_at > now() - interval '1 hour') AS recent "
            "FROM projects WHERE user_id = %s",
            (user_id,),
        ).fetchone()
        if used["active"] >= max_active:
            raise RateLimited(f"You already have {used['active']} runs in progress. Wait for one to finish.")
        if used["recent"] >= max_per_hour:
            raise RateLimited(f"Limit of {max_per_hour} runs per hour reached. Try again later.")
        row = db.execute(
            "INSERT INTO projects (user_id, prompt) VALUES (%s, %s) RETURNING id", (user_id, _text(prompt))
        ).fetchone()
    return str(row["id"])


def ping():
    with _db() as db:
        db.execute("SELECT 1")


def set_status(project_id, status, trace_id=None):
    with _db() as db:
        db.execute(
            "UPDATE projects SET status = %s, trace_id = COALESCE(%s, trace_id), updated_at = now() WHERE id = %s",
            (status, trace_id, project_id),
        )


def save_step(project_id, n, agent, tool, args, result):
    with _db() as db:
        db.execute(
            "INSERT INTO steps (project_id, n, agent, tool, args, result) VALUES (%s, %s, %s, %s, %s, %s)",
            (project_id, n, agent, _text(tool), _text(args), _text(result)),
        )


def finish_project(project_id, status, answer, zip_key, tokens=0, revisions=0, verdict=None):
    with _db() as db:
        db.execute(
            "UPDATE projects SET status = %s, answer = %s, zip_key = %s, tokens = %s, revisions = %s, "
            "verdict = %s, updated_at = now() WHERE id = %s",
            (status, _text(answer), zip_key, tokens, revisions, verdict, project_id),
        )


def get_project(user_id, project_id):
    """Returns the project and its steps, or None if it doesn't exist or isn't this user's."""
    with _db() as db:
        project = db.execute(
            "SELECT id::text, prompt, status, answer, zip_key, tokens, revisions, verdict, trace_id, created_at "
            "FROM projects "
            "WHERE id = %s AND user_id = %s",
            (project_id, user_id),
        ).fetchone()
        if not project:
            return None
        project["steps"] = db.execute(
            "SELECT id, n, agent, tool, args, result FROM steps WHERE project_id = %s ORDER BY n", (project_id,)
        ).fetchall()
    return project


def list_projects(user_id):
    with _db() as db:
        return db.execute(
            "SELECT id::text, prompt, status, created_at FROM projects "
            "WHERE user_id = %s ORDER BY created_at DESC LIMIT 50",
            (user_id,),
        ).fetchall()


def fail_stuck_projects():
    """On server start, anything still queued/running died with the old process."""
    with _db() as db:
        db.execute(
            "UPDATE projects SET status = 'failed', answer = 'server restarted mid-run', updated_at = now() "
            "WHERE status IN ('queued', 'running')"
        )
