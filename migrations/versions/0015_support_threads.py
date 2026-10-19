"""support_threads table

Revision ID: 0015
Revises: 0014
Create Date: 2026-10-19

Adds backend.core.models.SupportThread: routing rows for support replies,
(chat_id, message_id) of a bot message -> the Telegram user it concerns.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "support_threads",
        sa.Column("chat_id", sa.BigInteger(), nullable=False),
        sa.Column("message_id", sa.BigInteger(), nullable=False),
        sa.Column("tg_user_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.PrimaryKeyConstraint("chat_id", "message_id"),
    )
    op.create_index("ix_support_threads_tg_user_id", "support_threads", ["tg_user_id"])


def downgrade() -> None:
    op.drop_index("ix_support_threads_tg_user_id", table_name="support_threads")
    op.drop_table("support_threads")
