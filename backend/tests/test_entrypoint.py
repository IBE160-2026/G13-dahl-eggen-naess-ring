"""backend/entrypoint.sh (AD-14, Story 1.9): what it runs in each environment.

`python` and `uvicorn` are stubs first on PATH that append their arguments to a file, so
nothing touches a database or starts a server.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ENTRYPOINT = Path(__file__).resolve().parents[1] / "entrypoint.sh"
SH = shutil.which("sh")

pytestmark = pytest.mark.skipif(SH is None, reason="needs sh")

WAIT = "python -m app.cli schema wait"
UPGRADE = "python -m app.cli schema upgrade"
UVICORN = (
    "uvicorn --factory app.main:make_app --host 0.0.0.0 --port 8000 --workers 1 --no-access-log"
)


def _run(tmp_path: Path, app_env: str, *args: str) -> list[str]:
    log = tmp_path / "calls.log"
    for name in ("python", "uvicorn"):
        stub = tmp_path / name
        stub.write_bytes(f'#!/bin/sh\necho "{name} $*" >> "$CALLS"\n'.encode())
        stub.chmod(0o755)
    env = os.environ | {
        "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
        "CALLS": log.as_posix(),
        "APP_ENV": app_env,
    }
    assert SH is not None
    subprocess.run([SH, ENTRYPOINT.as_posix(), *args], env=env, check=True, timeout=30)
    return log.read_text("utf-8").splitlines() if log.exists() else []


def test_playtest_waits_but_doesnt_migrate(tmp_path: Path) -> None:
    # Railway's preDeploy migrates once per deploy; the overlapping instances don't.
    assert _run(tmp_path, "playtest") == [WAIT, UVICORN]


def test_local_waits_and_migrates(tmp_path: Path) -> None:
    assert _run(tmp_path, "local") == [WAIT, UPGRADE, UVICORN]


def test_arguments_run_as_given_and_nothing_else(tmp_path: Path) -> None:
    # A preDeploy command passed to the entrypoint must not start Uvicorn.
    assert _run(tmp_path, "playtest", "python", "-m", "app.cli", "schema", "upgrade") == [UPGRADE]
