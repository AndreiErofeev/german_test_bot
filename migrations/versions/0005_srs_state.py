"""srs_state table

Revision ID: 0005
Revises: 0004
Create Date: 2026-07-09

Adds backend.core.models.SrsState (issue #7): per-(user, question) SM-2-lite
spaced-repetition state, written by backend.core.srs.record_review and read
by backend.core.practice_selection's due-review query.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "srs_state",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "question_id",
            sa.Integer(),
            sa.ForeignKey("questions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("ease", sa.Float(), nullable=False, server_default="2.5"),
        sa.Column("interval_days", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("reps", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("user_id", "question_id", name="uq_srs_state_user_question"),
    )
    op.create_index("ix_srs_state_user_id", "srs_state", ["user_id"])
    op.create_index("ix_srs_state_question_id", "srs_state", ["question_id"])
    op.create_index("ix_srs_state_due_at", "srs_state", ["due_at"])


def downgrade() -> None:
    op.drop_index("ix_srs_state_due_at", table_name="srs_state")
    op.drop_index("ix_srs_state_question_id", table_name="srs_state")
    op.drop_index("ix_srs_state_user_id", table_name="srs_state")
    op.drop_table("srs_state")
