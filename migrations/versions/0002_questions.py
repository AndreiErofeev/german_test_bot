"""questions table (catalog content)

Revision ID: 0002
Revises: 0001
Create Date: 2026-07-04

Holds the ingested BAMF catalog (issue #3). See backend/core/models.Question
and content/README.md for the schema rationale.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "questions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("catalog_number", sa.Integer(), nullable=False),
        sa.Column("scope", sa.String(length=16), nullable=False),
        sa.Column("text_de", sa.Text(), nullable=False),
        sa.Column("options", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("correct_index", sa.Integer(), nullable=False),
        sa.Column("topic", sa.String(length=64), nullable=True),
        sa.Column("image_path", sa.String(length=128), nullable=True),
        sa.Column("image_credit", sa.String(length=256), nullable=True),
        sa.Column("catalog_version", sa.String(length=32), nullable=False),
        sa.UniqueConstraint("scope", "catalog_number", name="uq_questions_scope_number"),
    )
    op.create_index("ix_questions_scope", "questions", ["scope"])


def downgrade() -> None:
    op.drop_index("ix_questions_scope", table_name="questions")
    op.drop_table("questions")
