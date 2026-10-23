"""users.auto_unmark_learned replaces users.auto_unmark_correct

Revision ID: 0018
Revises: 0017
Create Date: 2026-10-23

"Remove from Saved when learned": after a practice answer, a Learned question
is unsaved when the setting is on (backend.core.marks.apply_auto_mark). It
replaces auto_unmark_correct, which unsaved a question after any correct
answer. Every user gets the new setting on, whatever the old one was.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("auto_unmark_learned", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.drop_column("users", "auto_unmark_correct")


def downgrade() -> None:
    op.add_column(
        "users",
        sa.Column("auto_unmark_correct", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.drop_column("users", "auto_unmark_learned")
