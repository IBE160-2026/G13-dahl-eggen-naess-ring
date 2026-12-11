"""The boundary self-test (AD-1, AD-21): the lint gates really catch violations.

It copies `app/`, `pyproject.toml` and the nested `ruff.toml` files to a temporary
folder and checks that the copy lints clean. In a second copy it creates the slice
modules the contracts name but no slice has yet, plants one violation per
forbidden target of each import-linter contract plus the banned dynamic imports,
clock calls, random-id calls and file opens, and asserts that each one is reported under
its own contract, or as ruff's TID251. Ruff cannot ban a bare builtin by name, so AST
checks here cover the bare `__import__` in all of `app/`, and the bare `open` and
`__builtins__` in the engine packages, on `app/` and on the planted copy.
"""

import ast
import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
BIN = Path(sys.executable).parent
SLICES = ("account", "belongings", "life", "money", "phone", "playtest")
SLICE_SHELL_MODULES = ("api", "models", "jobs", "cli")

KERNEL_SHELL_TARGETS = (
    "app.settings",
    "app.main",
    "app.cli",
    "app.registry",
    "app.shared.content",
    "app.shared.persistence",
    "app.shared.api",
    "app.shared.jobs",
)
EXTERNAL_TARGETS = (
    "sqlalchemy",
    "asyncpg",
    "alembic",
    "fastapi",
    "starlette",
    "httpx",
    "pydantic_settings",
    "random",
    "secrets",
    "time",
    "os",
    "subprocess",
    "socket",
    "threading",
    "asyncio",
    "pathlib",
    "shutil",
    "tempfile",
    "urllib",
    "http",
    "logging",
    "io",
    "multiprocessing",
    "concurrent",
    "_thread",
    "ssl",
    "resend",
    "uvicorn",
    "jinja2",
    # Files without `open`, `builtins.open` by another route, dynamic imports (#219).
    "builtins",
    "codecs",
    "gzip",
    "bz2",
    "lzma",
    "zipfile",
    "tarfile",
    "fileinput",
    "mmap",
    "sqlite3",
    "dbm",
    "shelve",
    "tokenize",
    "linecache",
    "glob",
    "importlib",
    "pkgutil",
)

# Banned under app/ (app/ruff.toml), and so also in every engine's ruff.toml.
APP_BANNED = {
    "importlib.import_module": "import importlib\n\nimportlib.import_module('json')\n",
    "importlib.util.spec_from_file_location": (
        "import importlib.util\n\nimportlib.util.spec_from_file_location('x', 'x.py')\n"
    ),
    "builtins.__import__": "import builtins\n\nbuiltins.__import__('json')\n",
    "pkgutil.iter_modules": "import pkgutil\n\npkgutil.iter_modules()\n",
    "runpy": "import runpy\n",
    "sys.modules": "import sys\n\nsys.modules.get('json')\n",
}
# Banned only in the engines: the clock, random ids and files.
ENGINE_BANNED = {
    "datetime.datetime.now": "import datetime\n\ndatetime.datetime.now()\n",
    "datetime.datetime.today": "import datetime\n\ndatetime.datetime.today()\n",
    "datetime.datetime.utcnow": "import datetime\n\ndatetime.datetime.utcnow()\n",
    "datetime.date.today": "import datetime\n\ndatetime.date.today()\n",
    # Random ids: `uuid` itself stays allowed, for its `UUID` type (#168).
    "uuid.uuid1": "import uuid\n\nuuid.uuid1()\n",
    "uuid.uuid4": "from uuid import uuid4\n\nuuid4()\n",
    # Ruff catches `builtins.open` but not the bare name; `bare_opens` covers that (#216).
    "builtins.open": "import builtins\n\nbuiltins.open('x')\n",
}
ENGINE_PACKAGES = ("app.shared.engine", *(f"app.features.{s}.engine" for s in SLICES))
# The dynamic-import bans: in every engine, and in app.shared as the non-engine case.
BANNED_PACKAGES = ("app.shared", *ENGINE_PACKAGES)
# The clock bans: in every engine.
CLOCK_PACKAGES = ENGINE_PACKAGES
BARE_IMPORT_MODULE = "app.features.account.engine.planted_bare_import"
# A bare `open` read in each engine is reported; in a slice's shell code, as an attribute or
# a method, or as a field name being declared, it isn't.
BARE_OPEN_MODULES = tuple(f"{package}.planted_bare_open" for package in ENGINE_PACKAGES)
# `__builtins__` reaches `open` with no import, so import-linter can't see it (#219).
BARE_BUILTINS_MODULES = tuple(f"{package}.planted_bare_builtins" for package in ENGINE_PACKAGES)
NOT_BARE_BUILTINS = {
    "app.features.account.planted_shell_builtins": "__builtins__\n",
}
NOT_BARE_OPEN = {
    "app.features.account.planted_shell_open": "open('x')\n",
    "app.features.life.engine.planted_open_attribute": (
        "class Door:\n    def open(self) -> None:\n        pass\n\n\nDoor().open()\n"
    ),
    "app.features.life.engine.planted_open_field": "class Month:\n    open: bool\n",
}

# Each contract id, with (importer, planted import, forbidden module reported). The
# importer's parent package is the contract's source module.
PLANTED: dict[str, list[tuple[str, str, str]]] = {
    "slices-independent": [
        ("app.features.account.planted_independence", "app.features.life", "app.features.life"),
    ],
    "shared-no-slices": [
        ("app.shared.planted_slice", "app.features.account", "app.features"),
    ],
    # The source is a module, not a package: the planting replaces it (Story 8.11).
    "seeded-runs-no-slices": [
        ("app.seeded_runs", "app.features.account", "app.features"),
    ],
    "engine-no-shell": [
        *[
            (f"app.shared.engine.planted_shell_{_t.replace('.', '_')}", _t, _t)
            for _t in KERNEL_SHELL_TARGETS
        ],
        *[
            (f"app.features.life.engine.planted_shell_{_m}", f"app.features.life.{_m}", "")
            for _m in SLICE_SHELL_MODULES
        ],
    ],
    "engine-pure": [
        *[(f"app.shared.engine.planted_{_t}", _t, _t) for _t in EXTERNAL_TARGETS],
        *[(f"app.features.account.engine.planted_{_t}", _t, _t) for _t in EXTERNAL_TARGETS],
    ],
}


# The contracts' source modules that are modules, not packages: a planting replaces the
# module itself, so the report names it, not its package.
SOURCE_MODULES = frozenset({"app.seeded_runs"})


def _reported(planted_import: str, reported: str) -> str:
    return reported or planted_import


def _slug(name: str) -> str:
    return name.replace(".", "_").strip("_")


def _copy_backend(dest: Path) -> Path:
    shutil.copytree(
        BACKEND / "app",
        dest / "app",
        ignore=shutil.ignore_patterns("__pycache__", ".ruff_cache", ".import_linter_cache"),
    )
    shutil.copy2(BACKEND / "pyproject.toml", dest / "pyproject.toml")
    return dest


def _run(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=cwd,
        env={"PATH": str(BIN), "PYTHONPATH": str(cwd), "NO_COLOR": "1", "TERM": "dumb"},
        capture_output=True,
        text=True,
        check=False,
    )


def _lint_imports(cwd: Path, contract: str | None = None) -> subprocess.CompletedProcess[str]:
    args = [str(BIN / "lint-imports"), "--no-cache"]
    if contract is not None:
        args += ["--contract", contract]
    return _run(args, cwd)


def _ruff(cwd: Path) -> subprocess.CompletedProcess[str]:
    return _run([str(BIN / "ruff"), "check", "--no-cache", "--output-format", "json", "app"], cwd)


def _write(root: Path, module: str, source: str) -> None:
    path = root.joinpath(*module.split(".")).with_suffix(".py")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")


def _bare_names(root: Path, folders: list[Path], name: str) -> list[str]:
    """Reads of the bare name `name` in any module under `folders`, as `path:line`.

    Only loads count, so a field, variable or loop target named `name` isn't reported.
    """
    found = []
    for path in sorted(p for folder in folders for p in folder.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id == name and isinstance(node.ctx, ast.Load):
                found.append(f"{path.relative_to(root).as_posix()}:{node.lineno}")
    return found


def bare_dunder_imports(root: Path) -> list[str]:
    """Uses of the bare `__import__` builtin in any module under `root/app`."""
    return _bare_names(root, [root / "app"], "__import__")


def _engine_folders(root: Path) -> list[Path]:
    app = root / "app"
    return [app / "shared" / "engine", *sorted((app / "features").glob("*/engine"))]


def bare_opens(root: Path) -> list[str]:
    """Uses of the bare `open` builtin in the engine packages under `root/app` (AD-1)."""
    return _bare_names(root, _engine_folders(root), "open")


def bare_builtins(root: Path) -> list[str]:
    """Reads of `__builtins__` in the engine packages under `root/app` (AD-1, #219)."""
    return _bare_names(root, _engine_folders(root), "__builtins__")


def _contract_ids() -> set[str]:
    config = tomllib.loads((BACKEND / "pyproject.toml").read_text(encoding="utf-8"))
    return {c["id"] for c in config["tool"]["importlinter"]["contracts"]}


@pytest.fixture(scope="module")
def baseline(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _copy_backend(tmp_path_factory.mktemp("baseline"))


@pytest.fixture(scope="module")
def planted(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = _copy_backend(tmp_path_factory.mktemp("planted"))
    # The slice shell modules the contracts name, which no slice has yet.
    for slice_name in SLICES:
        for module in SLICE_SHELL_MODULES:
            _write(root, f"app.features.{slice_name}.{module}", "")
    for plantings in PLANTED.values():
        for importer, planted_import, _ in plantings:
            _write(root, importer, f"import {planted_import}\n")
    for name, source in APP_BANNED.items():
        for package in BANNED_PACKAGES:
            _write(root, f"{package}.planted_banned_{_slug(name)}", source)
    for name, source in ENGINE_BANNED.items():
        for package in CLOCK_PACKAGES:
            _write(root, f"{package}.planted_clock_{_slug(name)}", source)
    _write(root, BARE_IMPORT_MODULE, "__import__('json')\n")
    for module in BARE_OPEN_MODULES:
        _write(root, module, "open('x')\n")
    for module, source in NOT_BARE_OPEN.items():
        _write(root, module, source)
    for module in BARE_BUILTINS_MODULES:
        _write(root, module, "__builtins__['open']('x')\n")
    for module, source in NOT_BARE_BUILTINS.items():
        _write(root, module, source)
    return root


def test_every_contract_is_exercised() -> None:
    assert set(PLANTED) == _contract_ids()


def test_baseline_copy_lints_clean(baseline: Path) -> None:
    imports = _lint_imports(baseline)
    assert imports.returncode == 0, imports.stdout + imports.stderr
    ruff = _ruff(baseline)
    assert ruff.returncode == 0, ruff.stdout + ruff.stderr


@pytest.mark.parametrize("contract", sorted(PLANTED))
def test_each_planted_import_breaks_its_contract(planted: Path, contract: str) -> None:
    result = _lint_imports(planted, contract)
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "BROKEN" in output, output
    for importer, planted_import, reported in PLANTED[contract]:
        # Reported per (source package, forbidden module); the baseline run shows
        # nothing else breaks the contract, so each report comes from a planting.
        source = importer if importer in SOURCE_MODULES else importer.rsplit(".", 1)[0]
        expected = f"{source} is not allowed to import {_reported(planted_import, reported)}:"
        assert expected in output, f"{expected!r} not reported by {contract}:\n{output}"


def test_each_banned_call_is_tid251(planted: Path) -> None:
    result = _ruff(planted)
    assert result.returncode != 0, result.stderr
    found = {
        (Path(d["filename"]).relative_to(planted).as_posix(), d["message"])
        for d in json.loads(result.stdout)
        if d["code"] == "TID251"
    }

    def reported(module: str, name: str) -> bool:
        path = module.replace(".", "/") + ".py"
        return any(f == path and m.startswith(f"`{name}` is banned") for f, m in found)

    for name in APP_BANNED:
        for package in BANNED_PACKAGES:
            module = f"{package}.planted_banned_{_slug(name)}"
            assert reported(module, name), f"{name} not banned in {module}"
    for name in ENGINE_BANNED:
        for package in CLOCK_PACKAGES:
            module = f"{package}.planted_clock_{_slug(name)}"
            assert reported(module, name), f"{name} not banned in {module}"


def test_bare_dunder_import_check_catches_the_planting(planted: Path) -> None:
    expected = BARE_IMPORT_MODULE.replace(".", "/") + ".py:1"
    assert bare_dunder_imports(planted) == [expected]


def test_app_has_no_bare_dunder_import() -> None:
    assert bare_dunder_imports(BACKEND) == []


def test_bare_open_check_catches_the_plantings(planted: Path) -> None:
    expected = sorted(module.replace(".", "/") + ".py:1" for module in BARE_OPEN_MODULES)
    assert bare_opens(planted) == expected


def test_engines_have_no_bare_open() -> None:
    assert bare_opens(BACKEND) == []


def test_bare_builtins_check_catches_the_plantings(planted: Path) -> None:
    expected = sorted(module.replace(".", "/") + ".py:1" for module in BARE_BUILTINS_MODULES)
    assert bare_builtins(planted) == expected


def test_engines_have_no_bare_builtins() -> None:
    assert bare_builtins(BACKEND) == []
