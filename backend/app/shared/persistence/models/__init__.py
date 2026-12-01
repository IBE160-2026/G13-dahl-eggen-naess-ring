"""The kernel's tables (AD-3, AD-10, AD-21). Imported by `registry.py`, so Alembic sees them."""

from app.shared.persistence.models.auth_attempts import AuthAttempt
from app.shared.persistence.models.sessions import UserSession
from app.shared.persistence.models.users import User

__all__ = ["AuthAttempt", "User", "UserSession"]
