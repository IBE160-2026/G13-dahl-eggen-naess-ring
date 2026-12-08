"""Playtest records and the testers_left counter, with RLS (FR-50, AD-3, AD-15).

Neither table links to `users`: a record is deleted by the playtest's
on-account-deleted hook, and the counter has no link to anyone. The counter's one
row is made here.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migrations.rls import enable_rls

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "playtest_records",
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("first_choice_s", sa.Integer(), nullable=True),
        sa.Column("play_days", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("last_action_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_month", sa.Integer(), nullable=True),
        sa.Column("playthroughs", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.PrimaryKeyConstraint("account_id", name=op.f("pk_playtest_records")),
    )
    enable_rls("playtest_records")

    op.create_table(
        "playtest_counters",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("testers_left", sa.Integer(), nullable=False),
        sa.CheckConstraint("id = 1", name=op.f("ck_playtest_counters_one_row")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_playtest_counters")),
    )
    enable_rls("playtest_counters")
    op.execute("INSERT INTO playtest_counters (id, testers_left) VALUES (1, 0)")


def downgrade() -> None:
    op.drop_table("playtest_counters")
    op.drop_table("playtest_records")
