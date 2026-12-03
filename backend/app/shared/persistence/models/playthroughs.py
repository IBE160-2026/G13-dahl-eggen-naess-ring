"""`playthroughs` and `action_log` (AD-4, AD-5).

One `playthroughs` row per user. The whole engine state is the `state` JSONB
document, and the document is the authority: the indexed columns are copied from it
by the one function `indexed_columns` in `shared/persistence/game.py`, and no game
logic reads them. `action_log` rows are appended by the pipeline and never updated or
deleted while their playthrough exists; they store the action and its result, never
the whole state. Only the pipeline writes either table.
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.persistence.base import Base


class Playthrough(Base):
    __tablename__ = "playthroughs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    # `active`, `completed` or `ended` (AD-5).
    status: Mapped[str] = mapped_column(Text)
    current_month: Mapped[int] = mapped_column(Integer)
    state_version: Mapped[int] = mapped_column(Integer)
    # From `secrets` in the shell (AD-6); never in the state or the view.
    seed: Mapped[int] = mapped_column(BigInteger)
    config_version: Mapped[str] = mapped_column(Text)
    library_version: Mapped[str] = mapped_column(Text)
    state_schema: Mapped[int] = mapped_column(Integer)
    last_played_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    state: Mapped[dict[str, Any]] = mapped_column(JSONB)


class ActionLog(Base):
    __tablename__ = "action_log"
    __table_args__ = (UniqueConstraint("playthrough_id", "request_id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    playthrough_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("playthroughs.id", ondelete="CASCADE")
    )
    request_id: Mapped[uuid.UUID] = mapped_column(Uuid)
    month: Mapped[int] = mapped_column(Integer)
    action: Mapped[dict[str, Any]] = mapped_column(JSONB)
    # The structured result (AD-13); null until Story 2.3's results.
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    state_version: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
