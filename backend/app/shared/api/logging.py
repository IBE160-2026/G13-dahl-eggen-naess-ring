"""JSON log lines through stdlib `logging` (Observability convention, NFR-3).

One line per record. Structured fields are passed with `extra=`; only the names
in `FIELDS` are written, so a stray attribute never leaks into the log. A
traceback goes into the same line as `traceback`.
"""

import json
import logging
import sys
from datetime import UTC, datetime

FIELDS = (
    "request_id",
    "method",
    "path",
    "status",
    "duration_ms",
    "user_id",
    "code",
    "error",
    "template",
    # A missing content id (ContentIdMissing, #123).
    "kind",
    "content_id",
    "version",
    # The daily job runner's job name (Story 1.7).
    "job",
    # The game action's type and whether it was a replay, on its access line (#485).
    "action",
    "replayed",
)

# Uvicorn's own loggers log through ours. Its access log stays off: our middleware
# writes the access line, without the client address that Uvicorn's line carries.
UVICORN_LOGGERS = ("uvicorn", "uvicorn.error")
UVICORN_ACCESS_LOGGER = "uvicorn.access"


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        line: dict[str, object] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname.lower(),
            "logger": record.name,
            "msg": record.getMessage(),
        }
        for name in FIELDS:
            if name in record.__dict__:
                line[name] = record.__dict__[name]
        if record.exc_info:
            line["traceback"] = self.formatException(record.exc_info)
        return json.dumps(line, ensure_ascii=False, default=str)


class _JsonHandler(logging.StreamHandler):  # type: ignore[type-arg]
    """Marks our handler so reconfiguring replaces it and leaves others alone."""


def configure_logging(level: str) -> None:
    root = logging.getLogger()
    for handler in list(root.handlers):
        if isinstance(handler, _JsonHandler):
            root.removeHandler(handler)
    handler = _JsonHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root.addHandler(handler)
    root.setLevel(level)
    # The access line is written at every LOG_LEVEL (one line per request).
    logging.getLogger("app.access").setLevel(logging.INFO)
    for name in UVICORN_LOGGERS:
        uvicorn_logger = logging.getLogger(name)
        uvicorn_logger.handlers.clear()
        uvicorn_logger.propagate = True
    access = logging.getLogger(UVICORN_ACCESS_LOGGER)
    access.handlers.clear()
    access.propagate = False
    access.disabled = True
