"""users.bg_color column

Revision ID: 0014
Revises: 0013
Create Date: 2026-10-16

Adds backend.core.models.User.bg_color: the Mini App background colour key,
NULL = the Telegram theme background.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("bg_color", sa.String(length=16), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "bg_color")
