"""The committed `openapi.json` is the contract and must not be stale (AD-13).

Regenerate with (from backend/):
`APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode \
uv run python -m app.cli openapi --output ../openapi.json`
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import create_app
from app.registry import build_kernel
from app.settings import Settings
from app.shared.api.schema import render_openapi
from app.shared.engine.content_model import ContentSet

COMMITTED = Path(__file__).resolve().parents[2] / "openapi.json"
STALE = (
    "openapi.json is stale: from backend/, run `APP_ENV=ci DATABASE_URL=postgresql://"
    "lifemode:lifemode@127.0.0.1:5432/lifemode uv run python -m app.cli openapi "
    "--output ../openapi.json`"
)


def test_committed_openapi_is_current(app: FastAPI) -> None:
    assert COMMITTED.read_text(encoding="utf-8") == render_openapi(app), STALE


def test_served_openapi_equals_the_committed_file(client: TestClient) -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.text == COMMITTED.read_text(encoding="utf-8")


def test_health_declares_its_503_with_the_envelope(app: FastAPI) -> None:
    responses = app.openapi()["paths"]["/api/health"]["get"]["responses"]
    schema = responses["503"]["content"]["application/json"]["schema"]
    assert schema == {"$ref": "#/components/schemas/ErrorEnvelope"}


def test_docs_are_served_in_ci(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200


def test_docs_are_off_outside_local_and_ci(database_url: str, content: ContentSet) -> None:
    settings = Settings(  # type: ignore[call-arg]
        app_env="playtest",
        database_url=database_url,
        public_base_url="https://lifemode.example",
        jwt_secret="j" * 32,
        hash_secret="h" * 32,
    )
    with TestClient(create_app(build_kernel(), settings, content)) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 200


def test_the_nickname_change_declares_its_errors_with_the_envelope(app: FastAPI) -> None:
    responses = app.openapi()["paths"]["/api/account"]["patch"]["responses"]
    for status in ("401", "422", "500"):
        schema = responses[status]["content"]["application/json"]["schema"]
        assert schema == {"$ref": "#/components/schemas/ErrorEnvelope"}, status
