"""The month timing gate (NFR-9, Story 2.6): a seeded life's month p90 stays under the bound.

A whole life is played over HTTP against Postgres on the play library, with a fixed seed:
the start, the first look, the first gift option the view shows, then 60 `continue`s,
answering each drawn event with its first option the view doesn't lock. Each `continue`'s
server time is read from its `app.access` record (`duration_ms`, the time the playtest
reads too), never timed around the client call. CI fails when the nearest-rank p90 of
the 60 samples is above `Settings.month_p90_bound_ms`, which sits below NFR-9's 300 ms.

AD-7 lets this gate load a play library: the month must be timed over the real library,
which grows in Epic 8. It asserts timing only, never content outcomes. No warm-up run and
no retry: a slow month must show.
"""

import logging
import math
from collections.abc import Sequence
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.registry import build_kernel
from app.settings import Settings
from tests.helpers import avatar_body, continue_body, event_body, gift_body, sign_up, start_body

ACTIONS = "/api/game/actions"
# The replay check's seed (test_replay.py), defined here too: test modules don't import
# each other.
SEED = 20_261_206
MONTHS = 60

Sample = tuple[int, float]  # (month, duration_ms)


def p90(durations: Sequence[float]) -> float:
    """The nearest-rank 90th percentile: the ceil(0.9 * n)-th smallest of n values, so
    the 54th of 60."""
    if not durations:
        raise ValueError("no durations")
    ordered = sorted(durations)
    return ordered[math.ceil(0.9 * len(ordered)) - 1]


def check_bound(samples: Sequence[Sample], bound: int) -> str:
    """Fails when the p90 is above `bound`; else the line the CI log prints."""
    value = p90([duration for _, duration in samples])
    slowest_month, slowest = max(samples, key=lambda sample: sample[1])
    line = (
        f"month p90 {value} ms, bound {bound} ms, max {slowest} ms (month {slowest_month}), "
        f"{len(samples)} samples"
    )
    if value > bound:
        pytest.fail(f"month p90 above the bound (NFR-9): {line}")
    return line


def pick_record(records: Sequence[logging.LogRecord], month: int) -> float:
    """The one new access record of a month's `continue`: its `duration_ms`."""
    access = [r for r in records if r.name == "app.access" and r.getMessage() == "request"]
    if len(access) != 1:
        found = [(getattr(r, "path", None), getattr(r, "status", None)) for r in access]
        pytest.fail(f"month {month}: expected one access record, found {len(access)}: {found}")
    record = access[0]
    path = getattr(record, "path", None)
    if path != ACTIONS:
        pytest.fail(f"month {month}: the access record is for {path}, not {ACTIONS}")
    status = getattr(record, "status", None)
    if status != 200:
        pytest.fail(f"month {month}: the access record has status {status}, not 200")
    duration: float = record.duration_ms  # type: ignore[attr-defined]
    return duration


def _post(client: TestClient, body: dict[str, Any]) -> dict[str, Any]:
    response = client.post(ACTIONS, json=body)
    assert response.status_code == 200, response.text
    state: dict[str, Any] = response.json()["state"]
    return state


def _play(client: TestClient, caplog: pytest.LogCaptureFixture) -> list[Sample]:
    """The seeded life to its end; the `continue` samples as (month, duration_ms)."""
    sign_up(client)
    shown = client.get("/api/game").json()["state"]["start"]["library_version"]
    state = _post(client, start_body(shown))
    playthrough = state["playthrough_id"]
    state = _post(client, avatar_body(playthrough, state["avatar"]["looks"][0]["id"]))
    state = _post(client, gift_body(playthrough, state["gift"]["options"][0]["option"]))

    samples: list[Sample] = []
    for _ in range(MONTHS):
        month = state["calendar"]["month"]
        if state["status"] != "active":
            pytest.fail(f"the life stopped in month {month} with status {state['status']}")
        if state["pending"] == "event":
            event = state["event"]
            option = next((o["option"] for o in event["options"] if not o["locked"]), None)
            if option is None:
                pytest.fail(f"month {month}: every option of event {event['event_id']} is locked")
            state = _post(client, event_body(playthrough, option, month=month))
        body = continue_body(playthrough, month, state["plan_version"])
        caplog.clear()
        response = client.post(ACTIONS, json=body)
        assert response.status_code == 200, f"month {month}: {response.text}"
        samples.append((month, pick_record(caplog.records, month)))
        state = response.json()["state"]
        after = state["calendar"]["month"]
        if month < MONTHS and after <= month:
            pytest.fail(
                f"month {month}: continue left the month at {after}, status {state['status']}"
            )
    return samples


def test_the_seeded_life_keeps_the_month_p90_under_the_bound(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch, settings: Settings
) -> None:
    # The start's seed is the only randomness that reaches the draws (game.py).
    monkeypatch.setattr("app.shared.persistence.game.secrets.randbits", lambda bits: SEED)
    caplog.set_level(logging.INFO)
    # No `content`: create_app loads the play library itself (AD-7's timing gate).
    with TestClient(create_app(build_kernel(), settings)) as client:
        samples = _play(client, caplog)

    assert [month for month, _ in samples] == list(range(1, MONTHS + 1))
    print(f"\n{check_bound(samples, settings.month_p90_bound_ms)}")


# --- the gate's own parts, on made-up data -------------------------------------------------


def _record(status: int = 200, duration_ms: float = 12.5, path: str = ACTIONS) -> Any:
    record = logging.LogRecord("app.access", logging.INFO, __file__, 0, "request", None, None)
    record.path = path
    record.status = status
    record.duration_ms = duration_ms
    return record


def test_p90_is_the_nearest_rank() -> None:
    assert p90([float(n) for n in range(60, 0, -1)]) == 54.0
    assert p90([float(n) for n in range(1, 11)]) == 9.0
    assert p90([7.0]) == 7.0


def test_a_fast_run_passes_with_the_p90_bound_and_max() -> None:
    samples = [(month, 10.0 + month) for month in range(1, MONTHS + 1)]
    line = check_bound(samples, 200)
    assert "p90 64.0 ms" in line
    assert "bound 200 ms" in line
    assert "max 70.0 ms (month 60)" in line


def test_a_p90_on_the_bound_passes() -> None:
    samples = [(month, float(month)) for month in range(1, MONTHS + 1)]
    check_bound(samples, 54)


def test_a_slow_run_fails_naming_the_p90_bound_max_and_slowest_month() -> None:
    samples = [(month, 250.0 if month > 50 else 20.0) for month in range(1, MONTHS + 1)]
    samples[30] = (31, 900.0)
    with pytest.raises(pytest.fail.Exception) as failed:
        check_bound(samples, 200)
    message = str(failed.value)
    assert "p90 250.0 ms" in message
    assert "bound 200 ms" in message
    assert "max 900.0 ms (month 31)" in message


def test_pick_record_takes_the_one_new_access_record() -> None:
    other = logging.LogRecord("app.game", logging.INFO, __file__, 0, "x", None, None)
    assert pick_record([other, _record(duration_ms=33.3)], 7) == 33.3


@pytest.mark.parametrize(
    ("records", "found"),
    [
        ([], "found 0"),
        ([_record(), _record()], "found 2"),
        ([_record(status=409)], "status 409"),
        ([_record(path="/api/game")], "for /api/game"),
    ],
)
def test_pick_record_fails_naming_the_month(records: list[Any], found: str) -> None:
    with pytest.raises(pytest.fail.Exception) as failed:
        pick_record(records, 42)
    assert "month 42" in str(failed.value)
    assert found in str(failed.value)
