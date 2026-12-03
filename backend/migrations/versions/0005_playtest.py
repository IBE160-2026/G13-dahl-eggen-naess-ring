"""Playtest: tester_codes with RLS, and users.is_test (FR-50, FR-44, AD-3, AD-15).

`tester_codes` has no link to `users` by design. Its UNIQUE on `code` is deferred
to commit, so a reload can move a code to another address or swap two.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from migrations.rls import enable_rls

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("is_test", sa.Boolean(), server_default=sa.false(), nullable=False),
    )

    op.create_table(
        "tester_codes",
        sa.Column("normalized_address", sa.Text(), nullable=False),
        sa.Column("code", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("normalized_address", name=op.f("pk_tester_codes")),
        sa.UniqueConstraint(
            "code",
            name=op.f("uq_tester_codes_code"),
            deferrable=True,
            initially="DEFERRED",
        ),
    )
    enable_rls("tester_codes")


def downgrade() -> None:
    op.drop_table("tester_codes")
    op.drop_column("users", "is_test")
