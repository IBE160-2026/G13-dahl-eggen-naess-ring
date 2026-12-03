"""`tester_codes`: the invited testers' addresses and codes (FR-50, AD-15).

No link to `users`: an address is listed before it has a user, and stays listed
after its user is deleted. Replaced as a whole by `python -m app.cli playtest
load-codes`. The UNIQUE on `code` is deferred to commit, so a reload can move a
code to another address or swap two in one transaction.
"""

from sqlalchemy import Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.persistence.base import Base


class TesterCode(Base):
    __tablename__ = "tester_codes"
    __table_args__ = (UniqueConstraint("code", deferrable=True, initially="DEFERRED"),)

    # Normalized by the one `normalize_email` (FR-1), as `users.email` is.
    normalized_address: Mapped[str] = mapped_column(Text, primary_key=True)
    code: Mapped[str] = mapped_column(Text)
