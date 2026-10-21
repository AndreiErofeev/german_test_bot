"""attempts.exam_session_id column

Revision ID: 0017
Revises: 0016
Create Date: 2026-10-21

Adds backend.core.models.Attempt.exam_session_id: the exam an exam attempt
belongs to, NULL for practice. A unique (exam_session_id, question_id) keeps
one attempt per exam question; a changed exam answer updates that row.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "attempts",
        sa.Column(
            "exam_session_id",
            sa.Integer(),
            sa.ForeignKey("exam_sessions.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_unique_constraint(
        "uq_attempts_exam_session_question", "attempts", ["exam_session_id", "question_id"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_attempts_exam_session_question", "attempts", type_="unique")
    op.drop_column("attempts", "exam_session_id")
