"""Database migrations. DECISIONS.md, "Running it and changing the database"."""

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text

from app.database import Base
import pytest
from alembic import command

from app.migrate import OutdatedDatabase, alembic_config, upgrade_database


def url(tmp_path, name="claims.db") -> str:
    return f"sqlite:///{tmp_path / name}"


def version(database_url: str) -> str:
    engine = create_engine(database_url)
    with engine.connect() as connection:
        current = MigrationContext.configure(connection).get_current_revision()
    engine.dispose()
    return current


def head() -> str:
    return ScriptDirectory.from_config(alembic_config()).get_current_head()


def test_migrations_match_the_models(tmp_path):
    """Fails when a model changes without a migration: run `alembic revision --autogenerate`."""
    database_url = url(tmp_path)
    upgrade_database(database_url)
    engine = create_engine(database_url)
    with engine.connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection, opts={"compare_type": True}), Base.metadata)
    engine.dispose()
    assert differences == []


def test_an_empty_database_is_brought_to_the_latest_version_and_a_rerun_changes_nothing(tmp_path):
    database_url = url(tmp_path)
    upgrade_database(database_url)
    upgrade_database(database_url)
    assert version(database_url) == head()


def test_a_database_from_before_migrations_keeps_its_data(tmp_path):
    database_url = url(tmp_path)
    engine = create_engine(database_url)
    Base.metadata.create_all(engine)  # how the app created databases before migrations
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO accounts (account_id, hospital_name) VALUES ('H01', 'Prairie View')"))
    engine.dispose()

    upgrade_database(database_url)

    assert version(database_url) == head()
    engine = create_engine(database_url)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT hospital_name FROM accounts")).scalar_one() == "Prairie View"
    assert "alembic_version" in inspect(engine).get_table_names()
    engine.dispose()


def old_database(database_url: str) -> None:
    """A database from an early version of the app: claims without a column added later."""
    engine = create_engine(database_url)
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE claims DROP COLUMN file_status"))
    engine.dispose()


def test_an_older_incomplete_database_is_refused_with_an_explanation_and_left_alone(tmp_path):
    database_url = url(tmp_path)
    old_database(database_url)
    with pytest.raises(OutdatedDatabase, match="missing claims.file_status"):
        upgrade_database(database_url)
    assert version(database_url) is None  # not marked as up to date


def test_an_incomplete_database_already_marked_current_is_refused(tmp_path):
    database_url = url(tmp_path)
    old_database(database_url)
    command.stamp(alembic_config(database_url), "head")  # what the first version of this check did
    with pytest.raises(OutdatedDatabase, match="claims.file_status"):
        upgrade_database(database_url)
