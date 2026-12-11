"""`seen_disclosures`: the «Forenklet» notes an account has seen (FR-40, FR-43, AD-5).

One row per account and disclosure (`D1`-`D26`). Keyed by `user_id`, not by a
playthrough, so the record survives a new life and holds on every device; it cascades
when the account is deleted. Written only by the disclosure endpoint's idempotent upsert
(`shared/api/disclosures.py`), outside the game pipeline, and read once per game request
into the view's `seen_disclosure_ids`.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.persistence.base import Base


class SeenDisclosure(Base):
    __tablename__ = "seen_disclosures"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    # The D-number, `D1`-`D26` (the brief's addendum); its meaning holds across versions.
    disclosure_id: Mapped[str] = mapped_column(String(3), primary_key=True)
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
