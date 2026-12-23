"""Alembic: creates and changes the tables from sage_reporting.db."""

from alembic import context

from sage_reporting.db import Base, get_engine

with get_engine().connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
