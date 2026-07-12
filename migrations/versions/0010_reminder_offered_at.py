"""users.reminder_offered_at column

Revision ID: 0010
Revises: 0009
Create Date: 2026-07-12

Adds backend.core.models.User.reminder_offered_at (issue #20): the instant
the one-tap reminder offer (Stop / no-more-questions moments) was sent to
this user, NULL = never offered. Together with `users.reminder_time` (opted
out when NULL, added in 0003) this makes the offer a true once-ever nudge:
backend.core.reminders.should_offer_reminder reads both columns and the
handlers stamp this one the moment the offer message goes out.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users", sa.Column("reminder_offered_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("users", "reminder_offered_at")
