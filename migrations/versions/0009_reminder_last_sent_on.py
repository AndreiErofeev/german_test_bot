"""users.reminder_last_sent_on column

Revision ID: 0009
Revises: 0008
Create Date: 2026-07-12

Adds backend.core.models.User.reminder_last_sent_on (issue #13): the Berlin
calendar date the daily reminder last actually sent on, NULL = never sent.
`users.reminder_time` already exists (added in 0003) - nullable, NULL means
opted out. Together the two columns make the reminder scheduler restart-safe
without any in-memory schedule (backend.core.reminders / backend.bot.scheduler).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("reminder_last_sent_on", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "reminder_last_sent_on")
