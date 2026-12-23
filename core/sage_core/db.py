"""Database access shared by core-api and core-worker (PostgreSQL 16, SDD 2.3)."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from sage_core.config import DATABASE_URL


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 3},
    )


def new_session() -> Session:
    return Session(get_engine(), expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one database session per request. Endpoints commit themselves."""
    with new_session() as db:
        yield db


def database_is_reachable() -> bool:
    """Run SELECT 1 on the database. Returns False instead of raising."""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001 - any failure means "not reachable"
        return False
