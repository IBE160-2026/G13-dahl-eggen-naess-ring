"""JSON log lines and Uvicorn's loggers (Observability convention, NFR-3)."""

import json
import logging
import sys

from app.shared.api.logging import JsonFormatter, configure_logging


def _record(**extra: object) -> logging.LogRecord:
    record = logging.LogRecord("app.test", logging.INFO, __file__, 1, "hello %s", ("x",), None)
    record.__dict__.update(extra)
    return record


def test_formatter_writes_one_json_line_with_known_fields_only() -> None:
    line = JsonFormatter().format(_record(status=200, email="someone@example.com"))
    assert "\n" not in line
    data = json.loads(line)
    assert data["msg"] == "hello x"
    assert data["level"] == "info"
    assert data["status"] == 200
    assert "email" not in data


def test_traceback_stays_on_the_same_line() -> None:
    try:
        raise ValueError("bad")
    except ValueError:
        record = logging.LogRecord(
            "app.test", logging.ERROR, __file__, 1, "failed", (), exc_info=sys.exc_info()
        )
    line = JsonFormatter().format(record)
    assert "\n" not in line
    assert "ValueError: bad" in json.loads(line)["traceback"]


def test_uvicorn_loggers_use_ours_and_its_access_log_is_off() -> None:
    logging.getLogger("uvicorn.error").addHandler(logging.StreamHandler())
    configure_logging("INFO")
    error = logging.getLogger("uvicorn.error")
    assert error.handlers == [] and error.propagate
    access = logging.getLogger("uvicorn.access")
    assert access.disabled and not access.propagate and access.handlers == []
    root_json = [h for h in logging.getLogger().handlers if isinstance(h.formatter, JsonFormatter)]
    assert len(root_json) == 1
    configure_logging("INFO")  # reconfiguring replaces our handler, never doubles it
    root_json = [h for h in logging.getLogger().handlers if isinstance(h.formatter, JsonFormatter)]
    assert len(root_json) == 1


def test_access_line_is_kept_above_info() -> None:
    configure_logging("WARNING")
    try:
        assert logging.getLogger().getEffectiveLevel() == logging.WARNING
        assert logging.getLogger("app.access").isEnabledFor(logging.INFO)
        assert not logging.getLogger("app.health").isEnabledFor(logging.INFO)
    finally:
        configure_logging("INFO")
