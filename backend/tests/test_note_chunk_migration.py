import importlib.util
from pathlib import Path
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

from backend.app.config import get_settings
from backend.app.db.session import engine as app_engine


pytestmark = pytest.mark.skipif(
    app_engine.dialect.name != "postgresql",
    reason="Migration upgrade integration requires PostgreSQL",
)


def test_note_chunk_reference_migration_upgrades_existing_notes():
    url = make_url(get_settings().database_url)
    if "test" not in (url.database or "").lower():
        pytest.skip("Set DATABASE_URL to a disposable PostgreSQL test database")
    schema = f"rs_note_migration_{uuid4().hex}"
    admin_engine = create_engine(
        url.set(drivername="postgresql+psycopg").update_query_dict(
            {"options": "-csearch_path=public"}
        )
    )
    with admin_engine.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))

    schema_engine = create_engine(
        url.set(drivername="postgresql+psycopg").update_query_dict(
            {"options": f"-csearch_path={schema}"}
        )
    )
    try:
        with schema_engine.begin() as connection:
            connection.execute(
                text("CREATE TABLE chunks (id UUID PRIMARY KEY)")
            )
            connection.execute(
                text(
                    "CREATE TABLE notes ("
                    "id UUID PRIMARY KEY, content TEXT NOT NULL, "
                    "paper_id UUID NULL, conversation_id UUID NULL, "
                    "research_run_id UUID NULL)"
                )
            )
            existing_note = str(uuid4())
            connection.execute(
                text("INSERT INTO notes (id, content) VALUES (:id, 'Existing note')"),
                {"id": existing_note},
            )

        migration_path = (
            Path(__file__).resolve().parents[1]
            / "alembic"
            / "versions"
            / "f1a2b3c4d5e6_add_note_chunk_reference.py"
        )
        spec = importlib.util.spec_from_file_location("note_chunk_migration", migration_path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        with schema_engine.begin() as connection:
            with Operations.context(MigrationContext.configure(connection)):
                migration.upgrade()

        inspector = inspect(schema_engine)
        columns = {column["name"] for column in inspector.get_columns("notes")}
        foreign_keys = inspector.get_foreign_keys("notes")
        indexes = {index["name"] for index in inspector.get_indexes("notes")}
        assert "chunk_id" in columns
        assert any(
            fk["constrained_columns"] == ["chunk_id"]
            and fk["referred_table"] == "chunks"
            and fk["options"].get("ondelete") == "SET NULL"
            for fk in foreign_keys
        )
        assert "ix_notes_chunk_id" in indexes
        with schema_engine.connect() as connection:
            assert connection.scalar(
                text("SELECT content FROM notes WHERE id = :id"),
                {"id": existing_note},
            ) == "Existing note"
    finally:
        schema_engine.dispose()
        with admin_engine.begin() as connection:
            connection.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        admin_engine.dispose()
