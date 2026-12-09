"""All settings (AD-14). A leaf: imports nothing from `app`.

Every field is read from an environment variable of the same name in upper case
and is listed in the repo-root `.env.example`. There is no module-level instance;
the composition roots call `get_settings()` once.
"""

import re
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# The same value stands in `.env.example`. Allowed in `local` and `ci` only.
PLACEHOLDER_SECRET = "change-me-placeholder-not-a-real-secret-0000"

MIN_SECRET_BYTES = 32
LOCAL_ORIGIN = re.compile(r"^http://localhost:[0-9]{1,5}$")
# A browser origin (AD-12): lower-case host, optional port, no path, query or user.
_LABEL = r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?"
HTTPS_ORIGIN = re.compile(rf"https://{_LABEL}(?:\.{_LABEL})*(?::(?P<port>[0-9]{{1,5}}))?")

_ASYNC_SCHEME = "postgresql+asyncpg"
_ACCEPTED_SCHEMES = {"postgres", "postgresql", _ASYNC_SCHEME}
# libpq's sslmode values, which asyncpg's `ssl` also takes.
SSL_MODES = ("disable", "allow", "prefer", "require", "verify-ca", "verify-full")


def normalize_database_url(url: str) -> str:
    """Return the URL with the asyncpg driver and asyncpg's `ssl=` parameter name.

    SQLAlchemy hands every query parameter to asyncpg as an argument, so a libpq-only one
    (`channel_binding`, `connect_timeout`, `options` …) would stop the startup with a
    driver error. Only `sslmode` or `ssl` is accepted, once, with a libpq sslmode value.
    """
    parts = urlsplit(url)
    if parts.scheme not in _ACCEPTED_SCHEMES:
        raise ValueError(f"DATABASE_URL must be a PostgreSQL URL, not {parts.scheme!r}")
    params = parse_qsl(parts.query, keep_blank_values=True)
    names = [key for key, _ in params]
    for key in names:
        if key not in ("sslmode", "ssl"):
            raise ValueError(
                f"DATABASE_URL has the parameter {key!r}; only sslmode or ssl is accepted"
            )
    if len(names) > 1:
        raise ValueError("DATABASE_URL may give sslmode or ssl once, not both or twice")
    query = []
    for _, value in params:
        if value not in SSL_MODES:
            raise ValueError(f"DATABASE_URL's sslmode or ssl must be one of {' '.join(SSL_MODES)}")
        query.append(("ssl", value))
    return urlunsplit((_ASYNC_SCHEME, parts.netloc, parts.path, urlencode(query), parts.fragment))


def is_https_origin(url: str) -> bool:
    """`https://host[:port]` exactly as a browser sends it in `Origin` (AD-12)."""
    match = HTTPS_ORIGIN.fullmatch(url)
    if match is None:
        return False
    port = match.group("port")
    return port is None or 1 <= int(port) <= 65535


class Settings(BaseSettings):
    # A refusal never echoes its input: DATABASE_URL holds a password, and the secrets are
    # secrets (NFR-3).
    model_config = SettingsConfigDict(extra="ignore", frozen=True, hide_input_in_errors=True)

    # No default: startup refuses without it (AD-14).
    app_env: Literal["local", "ci", "playtest"]
    database_url: str
    # The browser origin. Required outside `ci`; in `local` it must be Caddy's origin.
    public_base_url: str | None = None
    jwt_secret: str = PLACEHOLDER_SECRET
    hash_secret: str = PLACEHOLDER_SECRET
    # One Uvicorn worker per instance, so this is the app's whole pool (AD-14).
    db_pool_size: int = Field(default=5, ge=1)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # Sign-ups counted per network in a rolling hour (FR-1, AD-10).
    sign_up_limit_per_hour: int = Field(default=60, ge=1)
    # Lengths in Unicode code points (FR-1). The password is never trimmed.
    password_min_length: int = Field(default=8, ge=1)
    password_max_length: int = Field(default=128, ge=1)
    nickname_min_length: int = Field(default=2, ge=1)
    nickname_max_length: int = Field(default=16, ge=1)
    # Session lifetimes (FR-5, AD-10): idle without «Forbli innlogget», else days.
    session_idle_minutes: int = Field(default=30, ge=1)
    session_stay_days: int = Field(default=30, ge=1)
    # Login failures per (address, network) (FR-2, AD-10): at the limit within the window,
    # logins from that pair pause for the pause length after the failure that reached it.
    login_failure_limit: int = Field(default=10, ge=1)
    login_failure_window_minutes: int = Field(default=15, ge=1)
    login_pause_minutes: int = Field(default=15, ge=1)
    # Game client times (AD-13, AD-18), sent in every game response: the gap since the
    # last action that shows the recap (FR-16), when «Prøver fortsatt …» shows (FR-6),
    # and the idle time after which the client fetches before the next input (FR-8).
    recap_threshold_s: int = Field(default=3600, ge=1)
    saving_notice_s: int = Field(default=5, ge=1)
    idle_refetch_s: int = Field(default=300, ge=1)
    # Reset links (FR-3, AD-10): how long a link lives, and the requests that pass per
    # address in the last minute and the last rolling 24 hours. More are held back.
    reset_link_minutes: int = Field(default=60, ge=1)
    reset_per_address_per_minute: int = Field(default=1, ge=1)
    reset_per_address_per_day: int = Field(default=5, ge=1)
    # Reset emails Resend may accept per UTC day, for all addresses together (AD-10).
    reset_daily_cap: int = Field(default=80, ge=1)
    # Email (AD-11): set, it sends through Resend; unset, local and ci log the email as
    # `[email:mock]` and the playtest sends nothing.
    resend_api_key: str | None = None
    email_from: str = "LifeMode <ikke-svar@lifemode.invalid>"
    # The daily jobs (AD-21, Story 1.7): on or off, and the UTC hour they run at. The tests
    # turn them off and run them by hand.
    # Turning them off, or changing the months, makes the player information false (NFR-3):
    # change frontend/src/features/account/privacy.ts with them.
    jobs_enabled: bool = True
    jobs_hour_utc: int = Field(default=3, ge=0, le=23)
    # Accounts with no activity for this many months are deleted by a daily job (NFR-3).
    # At most 100 years, so the job's date arithmetic can't overflow.
    account_inactive_months: int = Field(default=12, ge=1, le=1200)
    # The CI regression bound on the month's p90 server time, in ms (NFR-9, the spine's
    # Performance row): below the 300 ms budget, so the bound has headroom. Only the CI
    # timing gate (tests/test_month_p90.py) reads it; the app never does.
    month_p90_bound_ms: int = Field(default=200, ge=1, le=299)

    @field_validator("resend_api_key")
    @classmethod
    def _empty_key_is_unset(cls, value: str | None) -> str | None:
        # compose passes RESEND_API_KEY through as "" when the host has none; a key of
        # only whitespace is a typo, not a key.
        return (value or "").strip() or None

    # The one playtest switch (AD-15, FR-50): the sign-up guard, the tester-code list and
    # its CLI, the records hook and its lock, and the testers_left count. Off by default
    # and everywhere but the playtest; APP_ENV never gates these.
    playtest_records: bool = False

    @field_validator("database_url")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        return normalize_database_url(value)

    @model_validator(mode="after")
    def _check_environment(self) -> "Settings":
        if self.app_env == "local":
            if self.public_base_url is None or not LOCAL_ORIGIN.match(self.public_base_url):
                raise ValueError("PUBLIC_BASE_URL must be http://localhost:<port> in local")
        if self.app_env not in ("local", "ci"):
            if not self.public_base_url:
                raise ValueError(f"PUBLIC_BASE_URL is required in {self.app_env}")
            if not is_https_origin(self.public_base_url):
                raise ValueError(
                    f"PUBLIC_BASE_URL must be an origin, https://host[:port] with no path, "
                    f"in {self.app_env}"
                )
            for name in ("jwt_secret", "hash_secret"):
                secret: str = getattr(self, name)
                if secret == PLACEHOLDER_SECRET:
                    raise ValueError(f"{name.upper()} is the placeholder in {self.app_env}")
                if len(secret.encode()) < MIN_SECRET_BYTES:
                    raise ValueError(f"{name.upper()} is shorter than {MIN_SECRET_BYTES} bytes")
        return self

    @property
    def docs_enabled(self) -> bool:
        """Swagger loads third-party assets (NFR-3), so only local and CI serve it."""
        return self.app_env in ("local", "ci")


def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # fields come from the environment
