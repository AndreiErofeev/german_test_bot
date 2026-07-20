"""question_marks table + users auto-mark columns

Revision ID: 0011
Revises: 0010
Create Date: 2026-07-21

Adds backend.core.models.QuestionMark (issue #32): a user-owned bookmark per
(user, question), parallel to but independent of SrsState - never read by
backend.core.practice_selection.pick_next_question. Also adds
users.auto_mark_wrong/auto_unmark_correct (both default on - see the ticket's
Status log for the reasoning), read by backend.core.marks.apply_auto_mark
after a practice answer.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "question_marks",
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
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("user_id", "question_id", name="uq_question_marks_user_question"),
    )
    op.create_index("ix_question_marks_user_id", "question_marks", ["user_id"])
    op.create_index("ix_question_marks_question_id", "question_marks", ["question_id"])

    op.add_column(
        "users",
        sa.Column("auto_mark_wrong", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "users",
        sa.Column("auto_unmark_correct", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade() -> None:
    op.drop_column("users", "auto_unmark_correct")
    op.drop_column("users", "auto_mark_wrong")

    op.drop_index("ix_question_marks_question_id", table_name="question_marks")
    op.drop_index("ix_question_marks_user_id", table_name="question_marks")
    op.drop_table("question_marks")
