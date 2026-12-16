"""One connection pool for the process."""
from contextlib import contextmanager
from functools import lru_cache

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from config import get_settings


@lru_cache(maxsize=1)
def _pool():
    return ConnectionPool(
        str(get_settings().database_url),
        min_size=1,
        max_size=10,
        # prepare_threshold=None: safe behind a transaction-mode pooler such as Neon's
        kwargs={"autocommit": True, "row_factory": dict_row, "prepare_threshold": None},
        check=ConnectionPool.check_connection,  # Neon closes idle connections
        open=True,
    )


@contextmanager
def connection():
    with _pool().connection(timeout=15) as conn:
        yield conn
