"""Run with `alembic upgrade head`. The address of the database comes from DATABASE_URL."""

from alembic import context

from app.databases.postgres import Base, get_engine
from app.modules.books import models as books
from app.modules.jobs import models as jobs
from app.modules.reader import models as reader

TABLES = (books, jobs, reader)  # imported so that Base knows every table

with get_engine().connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()
