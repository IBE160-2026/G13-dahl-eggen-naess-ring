"""The content models' defaults are pinned (AD-7, NFR-4, Story 10.3, #178).

The fingerprint leaves out a field whose value equals its default, so a field can be
added with a default without moving a frozen fingerprint. The price is that a frozen
version which leaves a field out plays whatever the default is. So the default of an
existing field must never change once a version is frozen: this test compares every
default of every content model and every effect kind's params with the checked-in
snapshot `content_defaults.json`, and fails on a changed or removed default.

The models are found, never listed by hand: every subclass of `ContentModel` in `app`
(the effect params, `EffectParams`, are one) once the kernel has imported every slice,
and every `param_model` in the kernel's effect table. A new model or field fails too,
until `uv run python -m tests.test_content_defaults` adds it to the snapshot; that
command only adds entries and never changes or removes one.
"""

import json
import sys
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from app.registry import build_kernel
from app.shared.content.fingerprint import canonical
from app.shared.engine.content_model import ContentModel, EffectParams

SNAPSHOT = Path(__file__).with_name("content_defaults.json")


def _subclasses(base: type[BaseModel]) -> Iterable[type[BaseModel]]:
    for sub in base.__subclasses__():
        yield sub
        yield from _subclasses(sub)


def content_models() -> list[type[BaseModel]]:
    """Every content model in `app`, found from `ContentModel` and the effect table."""
    kernel = build_kernel()  # imports every slice, so their params exist
    found: set[type[BaseModel]] = set(_subclasses(ContentModel))
    found |= {handler.param_model for handler in kernel.effect_table.values()}
    return sorted(
        (
            model
            for model in found
            if model.__module__.startswith("app.") and ".tests" not in model.__module__
        ),
        key=lambda model: (model.__module__, model.__qualname__),
    )


def current_defaults() -> dict[str, Any]:
    """`module.Class.field` → the default's canonical form, for each field with one."""
    defaults: dict[str, Any] = {}
    for model in content_models():
        for name, info in model.model_fields.items():
            if info.is_required():
                continue
            default = info.get_default(call_default_factory=True)
            defaults[f"{model.__module__}.{model.__qualname__}.{name}"] = canonical(default)
    return defaults


def load_snapshot() -> dict[str, Any]:
    return json.loads(SNAPSHOT.read_text(encoding="utf-8")) if SNAPSHOT.is_file() else {}


def defaults_problems(snapshot: Mapping[str, Any], current: Mapping[str, Any]) -> list[str]:
    """What the snapshot doesn't allow: a changed or removed default, or a new field."""
    problems = []
    for key in sorted(snapshot):
        if key not in current:
            problems.append(
                f"{key}: the default is gone (the field was removed, renamed, made required "
                "or moved); a frozen version that leaves it out relied on it"
            )
        elif current[key] != snapshot[key]:
            problems.append(
                f"{key}: the default changed from {json.dumps(snapshot[key])} to "
                f"{json.dumps(current[key])}. A frozen version that leaves the field out "
                "would play the new default under an unchanged fingerprint (AD-7, NFR-4): "
                "keep the default and add a new field, or make a new version folder. Only "
                "while no version is frozen may the snapshot entry be edited by hand."
            )
    new = sorted(set(current) - set(snapshot))
    if new:
        problems.append(
            f"{len(new)} default(s) not in tests/content_defaults.json ({', '.join(new)}); "
            "add them with `uv run python -m tests.test_content_defaults`"
        )
    return problems


def test_no_content_default_changes() -> None:
    problems = defaults_problems(load_snapshot(), current_defaults())
    assert not problems, "\n".join(problems)


def test_the_models_are_found_without_a_list() -> None:
    """Every effect kind's params and the slices' own `EffectParams` are found."""
    models = content_models()
    kernel = build_kernel()
    assert {h.param_model for h in kernel.effect_table.values()} <= set(models)
    slices = [m for m in models if issubclass(m, EffectParams) and ".features." in m.__module__]
    assert slices
    assert "app.features.life.engine.effects.MoneyParams.card_payable" in current_defaults()


def test_a_changed_default_fails_with_why() -> None:
    """The review's case: `card_payable` turned from False to True after the freeze."""
    current = current_defaults()
    key = "app.features.life.engine.effects.MoneyParams.card_payable"
    changed = {**current, key: True}
    [problem] = defaults_problems(current, changed)
    assert problem.startswith(f"{key}: the default changed from false to true.")
    assert "unchanged fingerprint" in problem
    [gone] = defaults_problems(current, {k: v for k, v in current.items() if k != key})
    assert gone.startswith(f"{key}: the default is gone")
    [new] = defaults_problems({k: v for k, v in current.items() if k != key}, current)
    assert key in new and "python -m tests.test_content_defaults" in new


def add_new_defaults() -> int:
    """Add the defaults the snapshot lacks; never change or remove an entry."""
    snapshot = load_snapshot()
    current = current_defaults()
    added = {key: value for key, value in current.items() if key not in snapshot}
    SNAPSHOT.write_text(
        json.dumps({**snapshot, **added}, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"added {len(added)} default(s) to {SNAPSHOT.name}")
    refused = defaults_problems({**snapshot, **added}, current)
    for problem in refused:
        print(f"REFUSED {problem}", file=sys.stderr)
    return 1 if refused else 0


if __name__ == "__main__":
    sys.exit(add_new_defaults())
