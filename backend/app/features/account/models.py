"""The `account` slice's tables (AD-3, AD-21). Imported by `registry.py`, so Alembic sees them."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.persistence.base import Base


class ResetLink(Base):
    """One unused reset link (FR-3, AD-10). A user has at most one: a new link deletes
    the older rows, and using a link deletes its row.

    Only the SHA-256 hex of the token is stored; the token itself lives only in the
    link's fragment (`/nytt-passord#token=…`).
    """

    __tablename__ = "reset_links"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
