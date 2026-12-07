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
from sqlalchemy import create_engine, inspect

from .config import settings

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
# The first migration: the schema as it was when migrations were introduced.
BASELINE = "0001"


def alembic_config(database_url: str | None = None) -> Config:
    config = Config()  # no alembic.ini: logging stays as the app set it up
    config.set_main_option("script_location", str(MIGRATIONS))
    config.set_main_option("sqlalchemy.url", database_url or settings.database_url)
    return config


def upgrade_database(database_url: str | None = None) -> None:
    config = alembic_config(database_url)
    engine = create_engine(config.get_main_option("sqlalchemy.url"))
    try:
        tables = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()
    if "claims" in tables and "alembic_version" not in tables:
        # Created by the app before migrations existed, with the same tables as the baseline:
        # record it as at the baseline rather than trying to create the tables again.
        command.stamp(config, BASELINE)
    command.upgrade(config, "head")
