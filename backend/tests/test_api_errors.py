"""The I/O matrix rows that run in-process: health, errors, no-store, access log, CORS."""

import asyncio
import json
import logging
import re
import time
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.main import create_app
from app.registry import build_kernel
from app.settings import Settings
from app.shared.api.errors import MESSAGES, ErrorCode
from app.shared.api.logging import JsonFormatter
from app.shared.engine.content_model import ContentSet


def access_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == "app.access"]


def assert_envelope(body: dict[str, object], code: ErrorCode) -> None:
    assert body["code"] == code.value
    assert body["message"] == MESSAGES[code]
    assert body["state"] is None


def test_health_ok(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["cache-control"] == "no-store"


def test_health_db_unreachable(
    caplog: pytest.LogCaptureFixture, database_url: str, content: ContentSet
) -> None:
    # Nothing listens on port 1, so the connection is refused at once.
    settings = Settings(  # type: ignore[call-arg]
        app_env="ci", database_url="postgresql://nobody:nothing@127.0.0.1:1/none"
    )
    caplog.set_level(logging.INFO)
    with TestClient(create_app(build_kernel(), settings, content)) as client:
        response = client.get("/api/health")
    assert response.status_code == 503
    assert_envelope(response.json(), ErrorCode.unavailable)
    assert response.headers["cache-control"] == "no-store"
    unreachable = [r for r in caplog.records if r.getMessage() == "database unreachable"]
    assert len(unreachable) == 1


class _HangingEngine:
    """Stands in for an engine whose database never answers."""

    @asynccontextmanager
    async def connect(self):  # type: ignore[no-untyped-def]
        await asyncio.sleep(30)
        yield None


def test_health_db_hangs_answers_within_about_two_seconds(app: FastAPI) -> None:
    with TestClient(app) as client:
        real_engine = app.state.engine
        app.state.engine = _HangingEngine()
        try:
            started = time.monotonic()
            response = client.get("/api/health")
            elapsed = time.monotonic() - started
        finally:
            app.state.engine = real_engine
    assert response.status_code == 503
    assert_envelope(response.json(), ErrorCode.unavailable)
    assert elapsed < 3.5


def test_unknown_api_path_is_not_found(client: TestClient) -> None:
    response = client.get("/api/nope")
    assert response.status_code == 404
    assert_envelope(response.json(), ErrorCode.not_found)
    assert response.headers["cache-control"] == "no-store"


def test_wrong_method_is_method_not_allowed(client: TestClient) -> None:
    response = client.post("/api/health")
    assert response.status_code == 405
    assert_envelope(response.json(), ErrorCode.method_not_allowed)
    assert response.headers["cache-control"] == "no-store"
    assert "GET" in response.headers["allow"]


def test_unhandled_exception_is_internal_error(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    async def boom() -> None:
        raise RuntimeError("boom")

    app.add_api_route("/api/test-boom", boom)
    caplog.set_level(logging.INFO)
    with TestClient(app, raise_server_exceptions=False) as client:
        caplog.clear()
        response = client.get("/api/test-boom")

    assert response.status_code == 500
    assert_envelope(response.json(), ErrorCode.internal_error)
    assert response.headers["cache-control"] == "no-store"

    tracebacks = [r for r in caplog.records if r.exc_info]
    assert len(tracebacks) == 1
    assert "RuntimeError: boom" in json.loads(JsonFormatter().format(tracebacks[0]))["traceback"]
    lines = access_records(caplog)
    assert len(lines) == 1
    assert lines[0].__dict__["status"] == 500


class _Body(BaseModel):
    count: int
    name: str


def test_validation_error_is_invalid_input_with_fields(app: FastAPI) -> None:
    async def echo(body: _Body) -> None:
        return None

    app.add_api_route("/api/test-echo", echo, methods=["POST"])
    with TestClient(app) as client:
        response = client.post("/api/test-echo", json={"count": "many"})
    assert response.status_code == 422
    body = response.json()
    assert_envelope(body, ErrorCode.invalid_input)
    assert body["fields"] == [
        {"field": "count", "code": "wrong_type"},
        {"field": "name", "code": "missing"},
    ]
    assert response.headers["cache-control"] == "no-store"


def test_null_and_omitted_fields_are_told_apart(app: FastAPI) -> None:
    async def echo(body: _Body) -> None:
        return None

    app.add_api_route("/api/test-echo", echo, methods=["POST"])
    with TestClient(app) as client:
        null = client.post("/api/test-echo", json={"count": None, "name": "x"})
        omitted = client.post("/api/test-echo", json={"name": "x"})
    assert null.json()["fields"] == [{"field": "count", "code": "wrong_type"}]
    assert omitted.json()["fields"] == [{"field": "count", "code": "missing"}]


def test_access_line_has_no_query_and_no_client_address(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    caplog.clear()
    client.get("/api/health?email=someone@example.com")
    lines = access_records(caplog)
    assert len(lines) == 1
    line = json.loads(JsonFormatter().format(lines[0]))
    assert line["method"] == "GET"
    assert line["path"] == "/api/health"
    assert line["status"] == 200
    assert isinstance(line["duration_ms"], float)
    assert len(line["request_id"]) == 32
    # Only the game action's line names an action (#485).
    assert "action" not in line
    assert "replayed" not in line
    text = json.dumps(line)
    assert "example.com" not in text
    assert "testclient" not in text  # TestClient's client host


def test_cors_probe_gets_no_cors_headers(client: TestClient) -> None:
    response = client.options(
        "/api/health",
        headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert not [h for h in response.headers if h.lower().startswith("access-control-")]


def test_malformed_json_is_invalid_input_on_body(app: FastAPI) -> None:
    async def echo(body: _Body) -> None:
        return None

    app.add_api_route("/api/test-echo", echo, methods=["POST"])
    with TestClient(app) as client:
        response = client.post(
            "/api/test-echo", content="{", headers={"Content-Type": "application/json"}
        )
    assert response.status_code == 422
    body = response.json()
    assert_envelope(body, ErrorCode.invalid_input)
    assert body["fields"] == [{"field": "body", "code": "wrong_type"}]


def test_caddy_unavailable_message_matches_the_backend() -> None:
    caddyfile = (Path(__file__).resolve().parents[2] / "infra" / "Caddyfile").read_text("utf-8")
    match = re.search(r"respond `(\{.*\})` 503", caddyfile)
    assert match, "Caddy's 503 body not found in infra/Caddyfile"
    body = json.loads(match.group(1))
    assert body["code"] == ErrorCode.unavailable.value
    assert body["message"] == MESSAGES[ErrorCode.unavailable]
    assert body["state"] is None


def test_caddy_origin_refused_message_matches_the_backend() -> None:
    playtest = Path(__file__).resolve().parents[2] / "infra" / "modes" / "playtest.caddy"
    match = re.search(r"respond `(\{.*\})` 403", playtest.read_text("utf-8"))
    assert match, "Caddy's 403 body not found in infra/modes/playtest.caddy"
    body = json.loads(match.group(1))
    assert body["code"] == ErrorCode.origin_refused.value
    assert body["message"] == MESSAGES[ErrorCode.origin_refused]
    assert body["state"] is None


def test_every_code_has_a_norwegian_message() -> None:
    assert set(MESSAGES) == set(ErrorCode)


def test_caddy_sets_the_client_address_from_the_peer() -> None:
    caddyfile = (Path(__file__).resolve().parents[2] / "infra" / "Caddyfile").read_text("utf-8")
    assert "header_up X-Client-IP {client_ip}" in caddyfile
