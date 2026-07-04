"""baseline (no schema yet)

Revision ID: 0001
Revises:
Create Date: 2026-07-04

Proves the Alembic wiring works end to end (creates alembic_version and
stamps it) without inventing schema ahead of the issues that actually need
it — real tables (users, questions, ...) arrive as their own migrations.
"""

from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
