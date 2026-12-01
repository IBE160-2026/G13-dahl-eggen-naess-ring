"""Helpers the account tests share: unique addresses and networks, a sign-up body,
and readers for the cookie, the user row, its sessions and a refusal envelope."""

import uuid
from typing import Any

from app.shared.api.auth import SESSION_COOKIE
from app.shared.api.errors import MESSAGES, ErrorCode
from tests.conftest import SqlRunner

PASSWORD = "riktig hest batteri"
NICKNAME = "Mak"


def unique_email() -> str:
    return f"ola.nord+{uuid.uuid4().hex[:10]}@eksempel.no"


def unique_ip() -> str:
    raw = uuid.uuid4().int
    return f"10.{raw % 250}.{(raw >> 8) % 250}.{(raw >> 16) % 250 + 1}"


def sign_up_body(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "email": unique_email(),
        "password": PASSWORD,
        "nickname": NICKNAME,
        "stay_logged_in": False,
    }
    body.update(overrides)
    return body


def set_cookie(response: Any) -> str:
    cookies = [v for k, v in response.headers.multi_items() if k == "set-cookie"]
    assert len(cookies) == 1, cookies
    assert cookies[0].startswith(f"{SESSION_COOKIE}=")
    return cookies[0]


def cookie_attributes(header: str) -> dict[str, str]:
    parts = [part.strip() for part in header.split(";")[1:]]
    return {
        name.lower(): value for name, _, value in (part.partition("=") for part in parts) if name
    }


def user_row(sql: SqlRunner, email: str) -> Any:
    rows = sql("SELECT * FROM users WHERE email = :email", email=email)
    assert len(rows) == 1
    return rows[0]


def sessions_of(sql: SqlRunner, user_id: uuid.UUID) -> list[Any]:
    return list(sql("SELECT * FROM sessions WHERE user_id = :id", id=user_id))


def assert_refusal(response: Any, status: int, code: ErrorCode, fields: list[dict[str, str]]):
    assert response.status_code == status
    body = response.json()
    assert body == {"code": code.value, "message": MESSAGES[code], "state": None, "fields": fields}
    assert "set-cookie" not in response.headers
