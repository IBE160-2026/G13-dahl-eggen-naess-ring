"""`users`: one row per account (FR-1, AD-10). Every user-keyed table cascades from it."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Text, Uuid, false
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.persistence.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    # Normalized by the one `normalize_email` (FR-1); unique on that value.
    email: Mapped[str] = mapped_column(Text, unique=True)
    # bcrypt(base64(sha256(password))) (AD-10).
    password_hash: Mapped[str] = mapped_column(Text)
    # NFC and trimmed (FR-1). Shown only to the player, never logged (NFR-3).
    nickname: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Set to the creation time at sign-up; from Story 1.4 only the auth dependency writes it.
    last_active_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # The team's own accounts in the playtest (FR-44, FR-50), set by
    # `python -m app.cli playtest mark-test`. Read from Stories 10.1 and 10.2.
    is_test: Mapped[bool] = mapped_column(Boolean, server_default=false())
