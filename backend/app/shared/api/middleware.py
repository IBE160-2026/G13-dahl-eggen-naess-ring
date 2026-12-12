"""The access middleware (AD-12, AD-13, NFR-3). Pure ASGI.

For every HTTP request it writes exactly one JSON access line (server request id,
method, path without the query string, status, `duration_ms`; never the client
address). On `POST /api/game/actions` it also carries `action`, the validated action's
`type`, and `replayed` once the pipeline answered, both set on the request state by the
route (#485), so the month p90 can be read from real traffic (NFR-9). It adds
`Cache-Control: no-store` to every `/api` response, and turns an unhandled exception
into the `500 internal_error` envelope with one traceback line. A `ContentIdMissing`
gets the same answer, and its one log line names the id and the command that clears
the game data (#123). It sits inside Starlette's ServerErrorMiddleware, so that never
sees the exception and nothing logs the traceback twice.
"""

import json
import logging
import time
import uuid

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.shared.api.errors import ErrorCode, envelope
from app.shared.engine.content_model import ContentIdMissing

access_logger = logging.getLogger("app.access")
error_logger = logging.getLogger("app.errors")

# What the game action route puts on the request state for the access line (#485).
ACTION_FIELDS = ("action", "replayed")


def _is_api(path: str) -> bool:
    return path == "/api" or path.startswith("/api/")


class AccessMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid.uuid4().hex
        state = scope.setdefault("state", {})
        state["request_id"] = request_id
        path: str = scope["path"]
        no_store = _is_api(path)
        started = time.perf_counter()
        status = 500
        response_started = False

        async def send_wrapper(message: Message) -> None:
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                status = message["status"]
                response_started = True
                if no_store:
                    MutableHeaders(scope=message)["Cache-Control"] = "no-store"
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        except Exception as exc:
            if isinstance(exc, ContentIdMissing):
                error_logger.exception(
                    str(exc),
                    extra={
                        "request_id": request_id,
                        "path": path,
                        "code": "content_id_missing",
                        "kind": exc.kind,
                        "content_id": exc.id,
                        "version": exc.version,
                    },
                )
            else:
                error_logger.exception(
                    "unhandled exception", extra={"request_id": request_id, "path": path}
                )
            if not response_started:
                await self._send_internal_error(send_wrapper)
            status = 500
        finally:
            extra: dict[str, object] = {
                "request_id": request_id,
                "method": scope["method"],
                "path": path,
                "status": status,
                "duration_ms": round((time.perf_counter() - started) * 1000, 1),
            }
            # Only where the game action route set them (#485).
            for name in ACTION_FIELDS:
                if name in state:
                    extra[name] = state[name]
            access_logger.info("request", extra=extra)

    @staticmethod
    async def _send_internal_error(send: Send) -> None:
        body = json.dumps(envelope(ErrorCode.internal_error), ensure_ascii=False).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 500,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                    (b"cache-control", b"no-store"),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
