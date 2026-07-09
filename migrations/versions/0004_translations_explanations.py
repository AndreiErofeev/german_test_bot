"""question_translations and explanations tables

Revision ID: 0004
Revises: 0003
Create Date: 2026-07-09

Adds backend.core.models.QuestionTranslation and Explanation (issue #4b).
Sourced from content/translations.json and content/explanations.json; seeded
by pipelines/seed_content.py after pipelines/seed.py has loaded questions.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "question_translations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "question_id",
            sa.Integer(),
            sa.ForeignKey("questions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("lang", sa.String(length=8), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("options", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.UniqueConstraint("question_id", "lang", name="uq_question_translations_question_lang"),
    )
    op.create_index(
        "ix_question_translations_question_id",
        "question_translations",
        ["question_id"],
    )

    op.create_table(
        "explanations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "question_id",
            sa.Integer(),
            sa.ForeignKey("questions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("lang", sa.String(length=8), nullable=False),
        sa.Column("why", sa.Text(), nullable=False),
        sa.Column("hint", sa.Text(), nullable=False),
        sa.UniqueConstraint("question_id", "lang", name="uq_explanations_question_lang"),
    )
    op.create_index("ix_explanations_question_id", "explanations", ["question_id"])


def downgrade() -> None:
    op.drop_index("ix_explanations_question_id", table_name="explanations")
    op.drop_table("explanations")
    op.drop_index("ix_question_translations_question_id", table_name="question_translations")
    op.drop_table("question_translations")
