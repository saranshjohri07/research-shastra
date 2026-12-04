"""Add source chunk reference to notes.

Revision ID: f1a2b3c4d5e6
Revises: e2f3a4b5c6d7
Create Date: 2026-11-25
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "f1a2b3c4d5e6"
down_revision: Union[str, Sequence[str], None] = "e2f3a4b5c6d7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("notes", sa.Column("chunk_id", sa.Uuid(as_uuid=False), nullable=True))
    op.create_foreign_key(
        "fk_notes_chunk_id_chunks",
        "notes",
        "chunks",
        ["chunk_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_notes_chunk_id", "notes", ["chunk_id"])


def downgrade() -> None:
    op.drop_index("ix_notes_chunk_id", table_name="notes")
    op.drop_constraint("fk_notes_chunk_id_chunks", "notes", type_="foreignkey")
    op.drop_column("notes", "chunk_id")
