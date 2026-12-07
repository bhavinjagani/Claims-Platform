"""Brings the database schema up to date with Alembic. Runs when the app or a script starts.

Schema changes are migration files in backend/migrations/versions, written with:

    alembic revision --autogenerate -m "what changed"

then read and corrected by hand before committing. Running them at startup suits one app
instance on SQLite; with Postgres and several instances, run `alembic upgrade head` as a
deploy step instead.
"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, inspect

from .config import settings

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
# The first migration: the schema as it was when migrations were introduced.
BASELINE = "0001"


class OutdatedDatabase(RuntimeError):
    """The database was made by an older version of the app, before migrations, and can't be upgraded."""


def alembic_config(database_url: str | None = None) -> Config:
    config = Config()  # no alembic.ini: logging stays as the app set it up
    config.set_main_option("script_location", str(MIGRATIONS))
    config.set_main_option("sqlalchemy.url", database_url or settings.database_url)
    return config


def missing_columns(engine: Engine) -> list[str]:
    """Tables and columns the models have but the database doesn't, as "table" or "table.column"."""
    from .database import Base
    from . import models  # noqa: F401  (registers every table)

    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    missing = []
    for table in Base.metadata.sorted_tables:
        if table.name not in tables:
            missing.append(table.name)
            continue
        present = {column["name"] for column in inspector.get_columns(table.name)}
        missing += [f"{table.name}.{column.name}" for column in table.columns if column.name not in present]
    return missing


def upgrade_database(database_url: str | None = None) -> None:
    config = alembic_config(database_url)
    url = config.get_main_option("sqlalchemy.url")
    engine = create_engine(url)
    try:
        tables = set(inspect(engine).get_table_names())
        if "claims" in tables and "alembic_version" not in tables:
            # Created by the app before migrations existed. If it has the baseline's tables and
            # columns, record it as at the baseline instead of creating the tables again.
            _refuse_if_incomplete(engine, url)
            command.stamp(config, BASELINE)
        command.upgrade(config, "head")
        # Also catches a database wrongly recorded as current (e.g. stamped by an earlier version of this check).
        _refuse_if_incomplete(engine, url)
    finally:
        engine.dispose()


def _refuse_if_incomplete(engine: Engine, url: str) -> None:
    missing = missing_columns(engine)
    if not missing:
        return
    shown = ", ".join(missing[:6]) + (f" and {len(missing) - 6} more" if len(missing) > 6 else "")
    raise OutdatedDatabase(
        f"The database ({url}) was created by an older version of the app and is missing {shown}. "
        "It can't be upgraded automatically. Keep a copy if it has work you need, then remove it "
        "and start again: the app creates a new database (./start.sh also reloads the sample data)."
    )
