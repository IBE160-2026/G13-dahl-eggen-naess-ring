"""RLS on alembic_version, the only table so far (AD-3).

Revision ID: 0001
Revises:
Create Date: 2026-11-30
"""

from collections.abc import Sequence

from migrations.rls import disable_rls, enable_rls

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    enable_rls("alembic_version")


def downgrade() -> None:
    disable_rls("alembic_version")
