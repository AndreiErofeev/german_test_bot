"""exam_sessions.question_message_id column

Revision ID: 0013
Revises: 0012
Create Date: 2026-10-03

Adds backend.core.models.ExamSession.question_message_id (QA 2026-10-02
#6c): the message id of the exam's newest bot question, NULL = none sent.
A resend on /exam resume removes that message's buttons first, so only one
copy of the question is live.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("exam_sessions", sa.Column("question_message_id", sa.BigInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column("exam_sessions", "question_message_id")
