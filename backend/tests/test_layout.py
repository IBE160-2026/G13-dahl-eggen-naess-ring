"""The slice layout (AD-21): every slice is wired in and has its engine's ruff config."""

import sys
from pathlib import Path

from app.registry import build_kernel

FEATURES = Path(__file__).resolve().parents[1] / "app" / "features"


def _slice_folders() -> set[str]:
    return {p.name for p in FEATURES.iterdir() if (p / "__init__.py").is_file()}


def test_every_slice_folder_is_registered() -> None:
    assert set(build_kernel().slices) == _slice_folders()


def test_every_slice_engine_has_its_ruff_config() -> None:
    engines = [p for p in FEATURES.glob("*/engine") if p.is_dir()]
    assert {p.parent.name for p in engines} == _slice_folders()
    for engine in engines:
        config = (engine / "ruff.toml").read_text(encoding="utf-8")
        assert 'extend = "../../../ruff.toml"' in config, engine
        assert '"datetime.datetime.now"' in config, engine
        assert '"importlib.import_module"' in config, engine


def test_every_slice_models_module_is_imported_by_the_registry() -> None:
    build_kernel()
    for models in sorted(FEATURES.glob("*/models.py")):
        module = f"app.features.{models.parent.name}.models"
        assert module in sys.modules, f"{module} is not imported by app/registry.py (AD-3)"
