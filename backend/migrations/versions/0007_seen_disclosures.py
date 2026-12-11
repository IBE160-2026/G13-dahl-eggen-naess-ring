"""seen_disclosures, with RLS (FR-40, FR-43, AD-3, AD-5).

One row per account and «Forenklet» disclosure seen. Keyed by `user_id` so it survives
a new life, and it cascades when the account is deleted.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from migrations.rls import enable_rls

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "seen_disclosures",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("disclosure_id", sa.String(length=3), nullable=False),
        sa.Column(
            "seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_seen_disclosures_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "disclosure_id", name=op.f("pk_seen_disclosures")),
    )
    enable_rls("seen_disclosures")


def downgrade() -> None:
    op.drop_table("seen_disclosures")
