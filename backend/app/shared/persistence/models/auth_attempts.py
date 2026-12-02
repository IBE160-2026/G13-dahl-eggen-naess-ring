"""`auth_attempts`: counted attempts for the auth limits (AD-10).

No link to `users`, so unknown addresses are counted the same way. The keys are
HMAC-SHA256 under `HASH_SECRET` (`shared.api.auth.hmac_key`); no raw address or
IP is ever stored (NFR-3).
"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Identity, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.persistence.base import Base


class AuthAttempt(Base):
    __tablename__ = "auth_attempts"
    __table_args__ = (
        Index("ix_auth_attempts_kind_network_key_created_at", "kind", "network_key", "created_at"),
        Index("ix_auth_attempts_kind_address_key_created_at", "kind", "address_key", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    # `sign_up` (Story 1.3, per network), `login_failed` (Story 1.4, per address and
    # network), `reset_requested` (Story 1.5, a reset request that passed the per-address
    # limits) and `reset_sent` (Story 1.5, a reset email Resend accepted; the daily cap
    # counts them across addresses). Later stories add their own kinds.
    kind: Mapped[str] = mapped_column(Text)
    address_key: Mapped[str | None] = mapped_column(Text)
    network_key: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
