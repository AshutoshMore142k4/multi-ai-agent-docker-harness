"""Apply migrations/*.sql once each, in name order."""
import logging
from pathlib import Path

from ._pool import connection

log = logging.getLogger(__name__)
MIGRATIONS = Path(__file__).parent / "migrations"


def migrate():
    with connection() as db, db.transaction():
        db.execute("SELECT pg_advisory_xact_lock(hashtext('forge-migrations'))")  # one process at a time
        db.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations "
            "(version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
        )
        done = {row["version"] for row in db.execute("SELECT version FROM schema_migrations").fetchall()}
        for path in sorted(MIGRATIONS.glob("*.sql")):
            if path.stem not in done:
                db.execute(path.read_text(encoding="utf-8").encode())
                db.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (path.stem,))
                log.info("applied migration %s", path.stem)
