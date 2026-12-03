"""The one email normalizer and validity check (FR-1).

Shared because more than one slice matches addresses: `account` (sign-up, login,
reset) and `playtest` (the tester list and the sign-up guard, FR-50).
"""

import unicodedata

MAX_EMAIL_LENGTH = 254


def normalize_email(raw: str) -> str:
    """Outer whitespace stripped and lower-cased; dots and `+tags` are kept (FR-1)."""
    return raw.strip().lower()


def is_valid_email(email: str) -> bool:
    """For a normalized address: one `@`, a local part, a dotted domain, no whitespace
    and no control or other `C*` characters."""
    if len(email) > MAX_EMAIL_LENGTH or email.count("@") != 1:
        return False
    if any(char.isspace() for char in email):
        return False
    # Control, format, surrogate and unassigned characters (NUL can't be stored).
    if any(unicodedata.category(char).startswith("C") for char in email):
        return False
    local, domain = email.split("@")
    return bool(local) and "." in domain and not domain.startswith(".") and not domain.endswith(".")
