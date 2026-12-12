"""backend/entrypoint.sh (AD-14, Story 1.9): what it runs in each environment.

`python` and `uvicorn` are stubs first on PATH that append their arguments to a file, so
nothing touches a database or starts a server. A stub exits 1 when its arguments equal
FAIL_ON.
"""

import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

ENTRYPOINT = Path(__file__).resolve().parents[1] / "entrypoint.sh"
SH = shutil.which("sh")

pytestmark = pytest.mark.skipif(SH is None, reason="needs sh")

WAIT = "python -m app.cli schema wait"
UPGRADE = "python -m app.cli schema upgrade"
CHECK_HEAD = "python -m app.cli schema check-head"
SEED = "python -m app.cli seed --if-empty"
UVICORN = (
    "uvicorn --factory app.main:make_app --host 0.0.0.0 --port 8000 --workers 1 --no-access-log"
)


def _run(
    tmp_path: Path,
    app_env: str,
    *args: str,
    port: str | None = None,
    fail_on: str = "",
    expect_exit: int = 0,
) -> list[str]:
    log = tmp_path / "calls.log"
    for name in ("python", "uvicorn"):
        stub = tmp_path / name
        stub.write_bytes(
            f'#!/bin/sh\necho "{name} $*" >> "$CALLS"\n[ "{name} $*" != "$FAIL_ON" ]\n'.encode()
        )
        stub.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if k != "PORT"} | {
        "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
        "CALLS": log.as_posix(),
        "APP_ENV": app_env,
        "FAIL_ON": fail_on,
    }
    if port is not None:
        env["PORT"] = port
    assert SH is not None
    result = subprocess.run([SH, ENTRYPOINT.as_posix(), *args], env=env, timeout=30)
    assert result.returncode == expect_exit
    return _calls(log)


def _calls(log: Path) -> list[str]:
    return log.read_text("utf-8").splitlines() if log.exists() else []


def _with_background_seed(tmp_path: Path, calls: list[str]) -> list[str]:
    """The calls once the background seed has run: it may log after Uvicorn's stub exits."""
    deadline = time.monotonic() + 10
    while SEED not in calls and time.monotonic() < deadline:
        time.sleep(0.05)
        calls = _calls(tmp_path / "calls.log")
    return calls


def test_playtest_waits_and_checks_the_schema_but_doesnt_migrate(tmp_path: Path) -> None:
    # Railway's preDeploy migrates once per deploy; the overlapping instances don't.
    assert _run(tmp_path, "playtest") == [WAIT, CHECK_HEAD, UVICORN]


def test_playtest_refuses_to_start_when_the_schema_isnt_at_head(tmp_path: Path) -> None:
    # A skipped preDeploy: the deploy fails instead of running new code on an old schema.
    calls = _run(tmp_path, "playtest", fail_on=CHECK_HEAD, expect_exit=1)
    assert calls == [WAIT, CHECK_HEAD]


def test_local_waits_migrates_and_seeds_an_empty_database(tmp_path: Path) -> None:
    # Story 10.5: the seed runs in the background, so Uvicorn (and compose's health check)
    # doesn't wait for every seeded life; the two may log in either order.
    calls = _with_background_seed(tmp_path, _run(tmp_path, "local"))
    assert calls[:2] == [WAIT, UPGRADE]
    assert sorted(calls[2:]) == sorted([SEED, UVICORN])


def test_every_local_start_runs_the_seed_again(tmp_path: Path) -> None:
    # The seed itself decides what is missing or unfinished (`seed --if-empty`), so a seed
    # stopped with the stack is finished on the next start: nothing here skips it.
    for start in ("first", "second"):
        folder = tmp_path / start
        folder.mkdir()
        calls = _with_background_seed(folder, _run(folder, "local"))
        assert calls[:2] == [WAIT, UPGRADE]
        assert sorted(calls[2:]) == sorted([SEED, UVICORN])


def test_a_failing_local_seed_still_starts_uvicorn(tmp_path: Path) -> None:
    # An examiner's stack must start; pytest catches a broken seed before the merge.
    calls = _with_background_seed(tmp_path, _run(tmp_path, "local", fail_on=SEED))
    assert calls[:2] == [WAIT, UPGRADE]
    assert sorted(calls[2:]) == sorted([SEED, UVICORN])


def test_the_local_seed_runs_in_the_background_and_says_when_it_is_done() -> None:
    # Uvicorn must not wait for the seed (Story 10.5), and CI waits for the line instead.
    script = ENTRYPOINT.read_text("utf-8")
    assert "python -m app.cli seed --if-empty" in script
    assert ") &" in script
    assert 'echo "seed: finished in' in script


def test_ci_migrates_but_doesnt_seed(tmp_path: Path) -> None:
    assert _run(tmp_path, "ci") == [WAIT, UPGRADE, UVICORN]


def test_arguments_run_as_given_and_nothing_else(tmp_path: Path) -> None:
    # A preDeploy command passed to the entrypoint must not start Uvicorn.
    assert _run(tmp_path, "playtest", "python", "-m", "app.cli", "schema", "upgrade") == [UPGRADE]


def test_uvicorn_listens_on_port_when_set(tmp_path: Path) -> None:
    # Railway's healthcheck calls PORT (.railway/railway.ts), so Uvicorn must follow it.
    assert _run(tmp_path, "playtest", port="8123") == [
        WAIT,
        CHECK_HEAD,
        UVICORN.replace("8000", "8123"),
    ]
