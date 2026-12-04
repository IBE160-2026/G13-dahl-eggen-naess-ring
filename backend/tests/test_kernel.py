"""The built kernel against its golden files (AD-21, AD-5).

- `kernel_order.txt` lists every registration with its order and owner. A PR that
  adds a registration updates it: `uv run python -m tests.test_kernel` rewrites both.
- `state_schema.json` is the composed state document's JSON schema with its
  `STATE_SCHEMA`. A new field with a default reads every stored document as before, so
  it needs no `STATE_SCHEMA` step: rewrite the file (AD-21). Any other change to the
  composed shape (a renamed, removed or retyped field, or a new one with no default)
  needs `STATE_SCHEMA` raised and an upgrade step in `shared/engine/state.py`, then the
  file rewritten.
"""

import dataclasses
import json
import uuid
from pathlib import Path

from app.registry import build_kernel
from app.shared.engine.actions import StartAction
from app.shared.engine.context import KernelContext
from app.shared.engine.draws import Draws
from app.shared.engine.facts import merged_facts
from app.shared.engine.kernel import Kernel
from app.shared.engine.ledger import open_month
from app.shared.engine.pipeline import apply, check_sections
from app.shared.engine.state import STATE_SCHEMA, UPGRADES, new_state
from app.shared.tests.engine_fixtures import content_set

HERE = Path(__file__).resolve().parent
ORDER = HERE / "kernel_order.txt"
SCHEMA = HERE / "state_schema.json"


def order_text(kernel: Kernel) -> str:
    return "\n".join(kernel.order_lines()) + "\n"


def schema_text(kernel: Kernel) -> str:
    data = {"state_schema": STATE_SCHEMA, "schema": kernel.state_type.model_json_schema()}
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def test_kernel_order_matches_the_golden_file() -> None:
    assert ORDER.read_text(encoding="utf-8") == order_text(build_kernel()), (
        "kernel_order.txt is stale: run `uv run python -m tests.test_kernel`"
    )


def test_every_ordered_registration_point_is_in_the_golden_listing() -> None:
    """A new kernel field whose entries carry an `order` must be added to `order_lines()`,
    or its run order would change unseen (AD-21; carried over from Story 1.7's check)."""
    kernel = build_kernel()
    listed = {
        "sections",
        "start_hooks",
        "facts",
        "on_account_deleted",
        "daily_jobs",
        "sign_up_guards",
    }
    ordered = {
        field.name
        for field in dataclasses.fields(kernel)
        if isinstance(getattr(kernel, field.name), tuple)
        and any(hasattr(entry, "order") for entry in getattr(kernel, field.name))
    }
    assert ordered <= listed


def test_state_schema_matches_the_golden_file() -> None:
    golden = json.loads(SCHEMA.read_text(encoding="utf-8"))
    current = json.loads(schema_text(build_kernel()))
    assert golden["schema"] == current["schema"] or golden["state_schema"] < STATE_SCHEMA, (
        "the composed state changed: a new field with a default needs no STATE_SCHEMA step, "
        "so run `uv run python -m tests.test_kernel`; any other shape change needs "
        "STATE_SCHEMA raised and an upgrade in shared/engine/state.py first"
    )
    assert golden == current, "state_schema.json is stale: run `uv run python -m tests.test_kernel`"


def test_one_upgrade_step_per_schema_version() -> None:
    assert len(UPGRADES) == STATE_SCHEMA - 1


def test_every_start_hook_writes_only_its_owners_section() -> None:
    kernel = build_kernel()
    content = content_set()
    action = StartAction(type="start", life_goal="save_big", library_version="v1")
    state = new_state(
        kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
    )
    state = open_month(state, 1)  # as the pipeline does before the hooks (AD-9)
    for hook in kernel.start_hooks:
        ctx = KernelContext(
            content=content.libraries["v1"],
            config=content.configs["v1"],
            facts=merged_facts(state, kernel),
            draws=Draws(seed=7),
        )
        after = hook.on_start(state, action, ctx)
        check_sections(kernel, state, after, hook.owner)
        state = after


# One valid action per slice member, applied to a started state (AD-21), after the
# actions listed before it: the gift comes after the look (Story 2.4).
LOOK = {"type": "avatar_choice", "look": "look-1"}
HANDLER_ACTIONS: dict[str, tuple[list[dict[str, object]], dict[str, object]]] = {
    "avatar_choice": ([], LOOK),
    "gift_choice": ([LOOK], {"type": "gift_choice", "option": 0}),
}


def test_every_action_handler_writes_only_its_owners_section() -> None:
    kernel = build_kernel()
    content = content_set()
    start = StartAction(type="start", life_goal="save_big", library_version="v1")
    handled = [a for a in kernel.actions if a.handler is not None]
    assert sorted(a.type for a in handled) == sorted(HANDLER_ACTIONS)
    for registration in handled:
        state = new_state(
            kernel, playthrough_id=uuid.uuid4(), config_version="v1", library_version="v1"
        )
        state = apply(state, start, content, 7, kernel)
        before, member = HANDLER_ACTIONS[registration.type]
        for earlier in before:
            model = next(a.model for a in kernel.actions if a.type == earlier["type"])
            state = apply(state, model.model_validate(earlier), content, 7, kernel)
        action = registration.model.model_validate(member)
        ctx = KernelContext(
            content=content.libraries["v1"],
            config=content.configs["v1"],
            facts=merged_facts(state, kernel),
            draws=Draws(seed=7),
        )
        assert registration.handler is not None
        after = registration.handler(state, action, ctx)
        check_sections(kernel, state, after, registration.owner)
        assert after != state


if __name__ == "__main__":
    kernel = build_kernel()
    ORDER.write_text(order_text(kernel), encoding="utf-8")
    SCHEMA.write_text(schema_text(kernel), encoding="utf-8")
    print(f"wrote {ORDER.name} and {SCHEMA.name}")
