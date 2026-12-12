"""Database of the Reporting Service: its own PostgreSQL 16 (SDD 2.7)."""

from functools import lru_cache

from sqlalchemy import Engine, create_engine, text

from sage_reporting.config import DATABASE_URL


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 3},
    )


def database_is_reachable() -> bool:
    """Run SELECT 1 on the database. Returns False instead of raising."""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001 - any failure means "not reachable"
        return False
