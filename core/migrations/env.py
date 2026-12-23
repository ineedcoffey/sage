"""Alembic: creates and changes the tables from sage_core.models."""

from alembic import context

from sage_core.db import get_engine
from sage_core.models import Base

with get_engine().connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
