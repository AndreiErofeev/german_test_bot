"""users.show_translations column

Revision ID: 0007
Revises: 0006
Create Date: 2026-07-09

Adds backend.core.models.User.show_translations (issue #6): per-user on/off
toggle for the practice question's translation blockquote, defaulted on.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "show_translations", sa.Boolean(), nullable=False, server_default=sa.true()
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "show_translations")
