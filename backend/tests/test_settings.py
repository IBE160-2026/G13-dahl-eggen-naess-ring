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
        ("postgres://u:p@h/db?ssl=require", "postgresql+asyncpg://u:p@h/db?ssl=require"),
        ("postgresql://u:p@h/db?sslmode=disable", "postgresql+asyncpg://u:p@h/db?ssl=disable"),
        ("postgresql://u:p@h/db?ssl=verify-full", "postgresql+asyncpg://u:p@h/db?ssl=verify-full"),
    ],
)
def test_database_url_is_normalized(
    clean_env: pytest.MonkeyPatch, given: str, expected: str
) -> None:
    clean_env.setenv("APP_ENV", "ci")
    clean_env.setenv("DATABASE_URL", given)
    assert get_settings().database_url == expected


@pytest.mark.parametrize(
    ("query", "message"),
    [
        # libpq-only parameters SQLAlchemy would pass to asyncpg (#169).
        ("channel_binding=require", "'channel_binding'"),
        ("connect_timeout=5", "'connect_timeout'"),
        ("options=-c%20search_path%3Dx", "'options'"),
        ("ssl=require&x=1", "'x'"),
        ("sslmode=require&ssl=require", "not both or twice"),
        ("ssl=require&ssl=require", "not both or twice"),
        ("sslmode=yes", "one of disable allow prefer require verify-ca verify-full"),
        ("ssl=", "one of disable"),
    ],
)
def test_database_url_refuses_what_asyncpg_cant_take(
    clean_env: pytest.MonkeyPatch, query: str, message: str
) -> None:
    clean_env.setenv("APP_ENV", "ci")
    clean_env.setenv("DATABASE_URL", f"postgresql://u:hemmelig@h/db?{query}")
    with pytest.raises(ValidationError, match="DATABASE_URL") as refused:
        get_settings()
    assert message in str(refused.value)
    # The refusal never echoes the URL, which holds the password (NFR-3).
    assert "hemmelig" not in str(refused.value)


@pytest.mark.parametrize("url", ["https://lifemode.example", "https://lm-1.h.example:8443"])
def test_playtest_accepts_an_https_origin(clean_env: pytest.MonkeyPatch, url: str) -> None:
    playtest_env(clean_env, PUBLIC_BASE_URL=url)
    assert get_settings().public_base_url == url


@pytest.mark.parametrize(
    "url",
    [
        "http://lifemode.example",
        "https://lifemode.example/",
        "https://lifemode.example/app",
        "https://lifemode.example?x=1",
        "https://lifemode.example#top",
        "https://u@lifemode.example",
        "https://",
        "https://lifemode.example:",
        "https://lifemode.example:70000",
        "https://LifeMode.example",
        "https://lifemode.example\n",
        "lifemode.example",
    ],
)
def test_playtest_refuses_a_public_base_url_that_isnt_an_origin(
    clean_env: pytest.MonkeyPatch, url: str
) -> None:
    playtest_env(clean_env, PUBLIC_BASE_URL=url)
    with pytest.raises(ValidationError, match=r"PUBLIC_BASE_URL must be an origin"):
        get_settings()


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


def test_month_p90_bound_defaults_to_200(clean_env: pytest.MonkeyPatch) -> None:
    clean_env.setenv("APP_ENV", "ci")
    clean_env.setenv("DATABASE_URL", DB)
    assert get_settings().month_p90_bound_ms == 200


@pytest.mark.parametrize("value", ["0", "300"])
def test_month_p90_bound_stays_below_the_nfr_9_budget(
    clean_env: pytest.MonkeyPatch, value: str
) -> None:
    # NFR-9's budget is 300 ms; the CI bound sits below it, so it has headroom.
    clean_env.setenv("APP_ENV", "ci")
    clean_env.setenv("DATABASE_URL", DB)
    clean_env.setenv("MONTH_P90_BOUND_MS", value)
    with pytest.raises(ValidationError, match="month_p90_bound_ms"):
        get_settings()
