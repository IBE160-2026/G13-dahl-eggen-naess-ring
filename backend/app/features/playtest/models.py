"""The `playtest` slice's tables (FR-50, AD-15). Imported by `registry.py`, so Alembic
sees them. None of them links to `users`.

- `tester_codes`: the invited testers' addresses and codes (Story 1.8).
- `playtest_records`: one record per account (Story 10.1).
- `playtest_counters`: the one row with `testers_left` (Story 10.1).

`tester_codes` has no link to `users`: an address is listed before it has a user, and stays listed
after its user is deleted. Replaced as a whole by `python -m app.cli playtest
load-codes`. The UNIQUE on `code` is deferred to commit, so a reload can move a
code to another address or swap two in one transaction.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, Integer, Text, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.persistence.base import Base


class TesterCode(Base):
    __tablename__ = "tester_codes"
    __table_args__ = (UniqueConstraint("code", deferrable=True, initially="DEFERRED"),)

    # Normalized by the one `normalize_email` (FR-1), as `users.email` is.
    normalized_address: Mapped[str] = mapped_column(Text, primary_key=True)
    code: Mapped[str] = mapped_column(Text)


class PlaytestRecord(Base):
    """What one account did in the playtest, kept only for the success metrics (FR-50).

    Written only by `records.on_action` while PLAYTEST_RECORDS is on, never rebuilt from
    `action_log`, and deleted with the account by `records.on_account_deleted`. It holds
    no choices, game content, email address, nickname or tester code (NFR-3). No foreign
    key: the record outlives every playthrough (FR-43), and the deletion hook removes it.
    """

    __tablename__ = "playtest_records"

    account_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    # Seconds from `users.created_at` to the first confirmed real choice (SM-10).
    first_choice_s: Mapped[int | None] = mapped_column(Integer)
    # The Europe/Oslo dates the account played on, sorted ISO strings (SM-6).
    play_days: Mapped[list[str]] = mapped_column(JSONB)
    # The previous confirmed action's server time and month, for the session gaps.
    last_action_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_month: Mapped[int | None] = mapped_column(Integer)
    # One entry per playthrough, in order (`records.PlaythroughEntry`).
    playthroughs: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)


class PlaytestCounter(Base):
    """The one counter row, made by its migration (AD-15).

    `testers_left` counts account deletions of recorded testers, with no link to anyone:
    a tester who comes back stays in it once per deletion (FR-50).
    """

    __tablename__ = "playtest_counters"
    __table_args__ = (CheckConstraint("id = 1", name="one_row"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    testers_left: Mapped[int] = mapped_column(Integer)
