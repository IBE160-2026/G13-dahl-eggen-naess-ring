"""Settings refusals, URL normalization and `.env.example` (AD-14)."""

import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.main import create_app, make_app
from app.registry import build_kernel
from app.settings import MIN_SECRET_BYTES, PLACEHOLDER_SECRET, Settings, get_settings
from app.shared.engine.content_model import ContentSet

ENV_EXAMPLE = Path(__file__).resolve().parents[2] / ".env.example"
DB = "postgresql://u:p@localhost:5432/lifemode"
STRONG = "s" * MIN_SECRET_BYTES


def playtest_env(env: pytest.MonkeyPatch, **overrides: str) -> None:
    values = {
        "APP_ENV": "playtest",
        "DATABASE_URL": DB,
        "PUBLIC_BASE_URL": "https://lifemode.example",
        "JWT_SECRET": STRONG,
        "HASH_SECRET": STRONG,
    } | overrides
    for name, value in values.items():
        env.setenv(name, value)


def test_missing_app_env_refuses_settings_and_app(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("DATABASE_URL", DB)
    with pytest.raises(ValidationError, match="app_env"):
        get_settings()
    with pytest.raises(ValidationError, match="app_env"):
        make_app()


@pytest.mark.parametrize("value", ["", "prod", "LOCAL"])
def test_bad_app_env_refuses(clean_env: pytest.MonkeyPatch, value: str) -> None:
    clean_env.setenv("APP_ENV", value)
    clean_env.setenv("DATABASE_URL", DB)
    with pytest.raises(ValidationError, match="app_env"):
        get_settings()


def test_playtest_with_strong_secrets_starts(clean_env: pytest.MonkeyPatch) -> None:
    playtest_env(clean_env)
    assert get_settings().app_env == "playtest"


@pytest.mark.parametrize("name", ["JWT_SECRET", "HASH_SECRET"])
@pytest.mark.parametrize("value", ["s" * (MIN_SECRET_BYTES - 1), PLACEHOLDER_SECRET, ""])
def test_playtest_refuses_weak_secret(clean_env: pytest.MonkeyPatch, name: str, value: str) -> None:
    playtest_env(clean_env, **{name: value})
    with pytest.raises(ValidationError, match=name):
        get_settings()


def test_secret_length_counts_bytes(clean_env: pytest.MonkeyPatch) -> None:
    # 16 two-byte characters are 32 bytes, so this passes; 31 bytes would not.
    playtest_env(clean_env, JWT_SECRET="ø" * 16)
    assert get_settings().jwt_secret == "ø" * 16


def test_playtest_requires_public_base_url(clean_env: pytest.MonkeyPatch) -> None:
    playtest_env(clean_env)
    clean_env.delenv("PUBLIC_BASE_URL")
    with pytest.raises(ValidationError, match="PUBLIC_BASE_URL"):
        get_settings()


@pytest.mark.parametrize("app_env", ["local", "ci"])
def test_local_and_ci_allow_placeholders(clean_env: pytest.MonkeyPatch, app_env: str) -> None:
    clean_env.setenv("APP_ENV", app_env)
    clean_env.setenv("DATABASE_URL", DB)
    clean_env.setenv("PUBLIC_BASE_URL", "http://localhost:8080")
    settings = get_settings()
    assert settings.jwt_secret == PLACEHOLDER_SECRET
    assert settings.db_pool_size == 5


@pytest.mark.parametrize(
    "url",
    [None, "https://localhost:8080", "http://127.0.0.1:8080", "http://localhost", "http://x:8080"],
)
def test_local_refuses_other_origins(clean_env: pytest.MonkeyPatch, url: str | None) -> None:
    clean_env.setenv("APP_ENV", "local")
    clean_env.setenv("DATABASE_URL", DB)
    if url is not None:
        clean_env.setenv("PUBLIC_BASE_URL", url)
    with pytest.raises(ValidationError, match="PUBLIC_BASE_URL"):
        get_settings()


def test_local_accepts_any_port(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("APP_ENV", "local")
    clean_env.setenv("DATABASE_URL", DB)
    clean_env.setenv("PUBLIC_BASE_URL", "http://localhost:9090")
    assert get_settings().public_base_url == "http://localhost:9090"


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("postgres://u:p@h:5432/db", "postgresql+asyncpg://u:p@h:5432/db"),
        ("postgresql://u:p@h:5432/db", "postgresql+asyncpg://u:p@h:5432/db"),
        ("postgresql+asyncpg://u:p@h/db", "postgresql+asyncpg://u:p@h/db"),
        ("postgresql://u:p@h/db?sslmode=require", "postgresql+asyncpg://u:p@h/db?ssl=require"),
        ("postgres://u:p@h/db?ssl=require&x=1", "postgresql+asyncpg://u:p@h/db?ssl=require&x=1"),
    ],
)
def test_database_url_is_normalized(
    clean_env: pytest.MonkeyPatch, given: str, expected: str
) -> None:
    clean_env.setenv("APP_ENV", "ci")
    clean_env.setenv("DATABASE_URL", given)
    assert get_settings().database_url == expected


def test_database_url_must_be_postgres(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("APP_ENV", "ci")
    clean_env.setenv("DATABASE_URL", "sqlite:///x.db")
    with pytest.raises(ValidationError, match="PostgreSQL"):
        get_settings()


def test_pool_size_comes_from_settings(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("APP_ENV", "ci")
    clean_env.setenv("DATABASE_URL", DB)
    clean_env.setenv("DB_POOL_SIZE", "3")
    assert get_settings().db_pool_size == 3


def _env_example() -> dict[str, str]:
    pairs = {}
    for line in ENV_EXAMPLE.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"([A-Z][A-Z0-9_]*)=(.*)", line.strip())
        if match:
            pairs[match.group(1)] = match.group(2)
    return pairs


def test_env_example_lists_exactly_the_settings() -> None:
    assert set(_env_example()) == {name.upper() for name in Settings.model_fields}


def test_env_example_placeholders_equal_the_constant() -> None:
    pairs = _env_example()
    for name in ("JWT_SECRET", "HASH_SECRET"):
        assert pairs[name] == PLACEHOLDER_SECRET
    assert len(PLACEHOLDER_SECRET.encode()) >= MIN_SECRET_BYTES


def test_caddy_refuses_the_same_placeholder() -> None:
    # Caddy's entrypoint guard refuses the .env.example placeholder as ORIGIN_SECRET (AD-12).
    # CI's check script plants the same placeholder and expects the refusal.
    for script, pattern in (
        ("entrypoint.sh", r'^PLACEHOLDER="([^"]*)"$'),
        ("check-playtest-mode.sh", r"^PLACEHOLDER=(\S+)$"),
    ):
        text = (ENV_EXAMPLE.parent / "infra" / script).read_text("utf-8")
        match = re.search(pattern, text, re.MULTILINE)
        assert match, f"PLACEHOLDER not found in infra/{script}"
        assert match.group(1) == PLACEHOLDER_SECRET
    assert f"# ORIGIN_SECRET={PLACEHOLDER_SECRET}" in ENV_EXAMPLE.read_text("utf-8")


def test_app_pool_size_comes_from_settings_with_no_overflow(content: ContentSet) -> None:
    settings = Settings(app_env="ci", database_url=DB, db_pool_size=3)  # type: ignore[call-arg]
    app = create_app(build_kernel(), settings, content)
    pool = app.state.engine.pool
    assert pool.size() == 3
    assert pool._max_overflow == 0  # no public accessor for the configured overflow
    assert pool.overflow() == -3  # nothing checked out, and overflow can't go above 0


def test_job_settings_have_the_prd_defaults(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("APP_ENV", "ci")
    clean_env.setenv("DATABASE_URL", DB)
    settings = get_settings()
    assert (settings.jobs_enabled, settings.jobs_hour_utc) == (True, 3)
    assert settings.account_inactive_months == 12


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("JOBS_HOUR_UTC", "-1"),
        ("JOBS_HOUR_UTC", "24"),
        ("ACCOUNT_INACTIVE_MONTHS", "0"),
        ("ACCOUNT_INACTIVE_MONTHS", "1201"),
    ],
)
def test_job_settings_refuse_out_of_range_values(
    clean_env: pytest.MonkeyPatch, name: str, value: str
) -> None:
    clean_env.setenv("APP_ENV", "ci")
    clean_env.setenv("DATABASE_URL", DB)
    clean_env.setenv(name, value)
    with pytest.raises(ValidationError, match=name.lower()):
        get_settings()
