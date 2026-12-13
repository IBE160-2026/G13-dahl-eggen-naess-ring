"""Small content trees written to a temporary folder (AD-7).

Tests never read `content/config/v1` or `content/library/v1`, so each test writes
the tree it needs: config `v1` and `test-v1`, and library `v1` with the gift event
`E-000` (as in the engine fixtures), three regular events (a free-standing event and a
boomerang pair), the six looks, the effect kinds, the texts of kinds `start`, `gift`,
`event`, `result`, `avatar`, `hub`, `wellbeing`, `money`, `year_end`, `teaser`, `recap`,
`phone`, `explain`, `work`, `ending` and `disclosure` (with `disclosure_groups`), a room
with one layer, `moped`, in two states (Story 8.1),
and one info message from Emma (Story 5.1) with the bank messages every library needs
(Story 5.2). Like
test-v1 it has no unexpected expenses; a test that needs v1's five adds `expenses()` (Story
3.5), and no open options; a test that needs one adds `open_options(...)` (Story 5.4). Like
v1 and test-v1 it has the seven basic activities with their kinds and prices (Story 6.1).
It has no crisis event; a test that needs them adds `crisis_events()` (Story 7.7, 10.3).
Edit the dicts before `write()` to plant a problem; `freeze()` freezes library v1 and its
config as the freeze PR does (Story 10.3).

The loader needs the kernel's effect table; `EFFECTS` is the real kernel's.
"""

from collections.abc import Sequence
from copy import deepcopy
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from app.registry import build_kernel
from app.shared.content.loader import collect_content
from app.shared.engine.content_model import OPTION_RULES, ConfigFigures
from app.shared.tests.engine_fixtures import (
    ACTIVITIES,
    ACTIVITY_KINDS,
    ACTIVITY_PRICES,
    AVATAR_TEXTS,
    BELONGINGS_TEXTS,
    CREDIT_TEXTS,
    CRISIS_EVENTS,
    CRISIS_TEXTS,
    DISCLOSURE_GROUPS,
    DISCLOSURE_TEXTS,
    EFFECT_KINDS,
    ENDING_TEXTS,
    EVENT_TEXTS,
    EXPENSE_KINDS,
    EXPENSES,
    EXPLAIN_TEXTS,
    GIFT_TEXTS,
    HUB_TEXTS,
    INVITATION_PRICES,
    LICENCE_PRICES,
    LOOKS,
    MONEY_TEXTS,
    MOPED_VALUES,
    PHONE_TEXTS,
    PRICES,
    RECAP_TEXTS,
    SAVINGS_TARGET_MESSAGES,
    UNLOCK_TABLE,
    WELLBEING_TEXTS,
    WORK_TEXTS,
    WORK_VALUES,
    YEAR_END_TEXTS,
    flag_clear,
    flag_set,
    gift_event,
    money,
    open_option,
    placeholders_in,
)

# The real kernel's effect handlers, for `load_content` and `collect_content`.
EFFECTS = build_kernel().effect_table

SEEN = date(2026, 11, 29)

_VALUES: dict[str, Any] = {
    **PRICES,
    **LICENCE_PRICES,
    **MOPED_VALUES,
    **ACTIVITY_PRICES,
    **INVITATION_PRICES,
    "start_year": 2026,
    "active_months": [1, 4, 7, 10],
    # Story 8.5 (review): the tree has no family gift message (M-181), so, as in test-v1,
    # the car licence gift never comes; the content check refuses a chance above 0 without it.
    "car_licence_gift_chance": "0",
    "pengegave_min": 10000,
    "pengegave_max": 30000,
    "pengegave_step": 1000,
    "wellbeing_start_stress": 20,
    "wellbeing_start_social": 60,
    "wellbeing_weights": {
        "save_big": {"calm": "0.40", "free_time": "0.30", "social": "0.30"},
        "debt_free": {"calm": "0.50", "free_time": "0.25", "social": "0.25"},
        "experience": {"calm": "0.30", "free_time": "0.30", "social": "0.40"},
    },
    "wellbeing_threshold": 50,
    "wellbeing_band_offset": 10,
    "wellbeing_changes": {
        "rise": 5,
        "rise_stop": 50,
        "crisis_rise": 10,
        "fall": 5,
        "fall_floor": 20,
        "spending_social": 2,
        "free_time_low": 50,
        "free_time_social": 5,
        "social_low": 20,
    },
    "wellbeing_activity_limits": {"each": 10, "total": 15},
    "goal_target_save_big": 100000,
    "goal_buffer_debt_free": 30000,
    "experience_price": 60000,
    "savings_interest_rate": "0.0287",
    "bsu_interest_rate": "0.0561",
    "bsu_yearly_cap": 27500,
    "bsu_deduction_rate": "0.10",
    "own_bills_age": 18,
    "cost_mobile": 299,
    "cost_transport_ticket": 238,
    "spending_shares": {"low": "0.60", "normal": "0.75", "high": "0.95"},
    "unlock_table": UNLOCK_TABLE,
    "messages_per_month": 3,
    "info_messages_per_month": 1,
    "interest_message_threshold": 50,
    "invitations_per_month": 2,
    "unexpected_expenses_per_year": 1,
    **WORK_VALUES,
    "check_min_invitations_per_year": 1,
    "check_min_regular_events": 2,
    "check_min_events_per_year": 1,
    "check_min_boomerang_pairs": 1,
}


def figures() -> dict[str, Any]:
    """One entry per config field; prices are 100 except the pengegave's, the licences' and
    the activities'."""
    out: dict[str, Any] = {}
    for name in ConfigFigures.model_fields:
        out[name] = {
            "value": deepcopy(_VALUES.get(name, 100)),
            "rule_set_row": "Test row",
            "source": "Test source",
            "seen": SEEN,
            "status": "tuning",
        }
    return out


def lists() -> dict[str, Any]:
    return {
        "flags": [
            {"name": "owns_moped", "derived": True},
            {"name": "lent_money", "derived": False},
            {"name": "other_flag", "derived": False},
        ],
        "mechanisms": ["everyday_spending", "fixed_costs"],
        "senders": [{"id": "emma", "kind": "friend", "name": "Emma"}],
        "lk20_codes": ["MAT01-06", "SAF01-05"],
        "placeholders": [
            "month",
            "nickname",
            "amount",
            "before",
            "after",
            "marker",
            "points",
            "threshold",
            "average",
            "rate",
            "year",
            "min",
            "max",
            "cap_left",
            "accepted",
            "left",
            "bsu_rate",
            "savings_rate",
            "option",
            "goal",
            "percent",
            "wage",
            "limit",
            "tax",
            "hours",
            "weekly",
            "start",
            "months",
            "owed",
            "step",
            "target",
            "current",
            "savings",
        ],
        "looks": deepcopy(LOOKS),
        "effect_kinds": deepcopy(EFFECT_KINDS),
        "room_layers": ["moped"],
        "expense_kinds": deepcopy(EXPENSE_KINDS),
        "activity_kinds": deepcopy(ACTIVITY_KINDS),
        "disclosure_groups": deepcopy(DISCLOSURE_GROUPS),
    }


def option(text: str, *effects: dict[str, Any], **extra: Any) -> dict[str, Any]:
    """A regular option with its effects in order, a wellbeing effect and result texts."""
    base: dict[str, Any] = {
        "text": text,
        "effects": list(effects),
        "stress": 0,
        "social": 1,
        "result": f"Du valgte: {text}.",
        "marker": text[:16],
    }
    return base | extra


def event(id: str, **extra: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": id,
        "version": 1,
        "type": "regular",
        "title": "En hendelse",
        "text": "Noe skjer.",
        "mechanisms": ["everyday_spending"],
        "age": {"from": "15y0m", "to": "19y11m"},
        "teaching_point": "Et poeng.",
        "lk20": ["MAT01-06"],
        "source": [{"param": "price_cinema"}],
        "options": [option("Betale", money(-100, card_payable=True)), option("La være")],
    }
    return base | extra


FAMILY_HELP_KIND = {"kind": "family_help", "owner": "credit"}


def family_event() -> dict[str, Any]:
    """Story 7.4: E-090, asking family for a cited price (4 120 kr over 6 months) beside a
    free option. It needs a flag no option sets, so it is never drawn and the other tests'
    draws don't change; a test stores it as the month's event. The API's tree adds it with
    the effect kind `FAMILY_HELP_KIND`."""
    return event(
        "E-090",
        requires_flags=["other_flag"],
        source=[{"param": "price_clothes_wardrobe"}],
        options=[
            option("La være"),
            option("Spør mamma", {"kind": "family_help", "amount": 4120, "months": 6}),
        ],
    )


def events() -> dict[str, dict[str, Any]]:
    return {
        "E-000": gift_event(),
        "E-001": event("E-001"),
        "E-002": event(
            "E-002",
            sender={"id": "emma", "text": "Kan du låne meg litt?"},
            boomerang={"pair": "lending", "role": "opener", "delay": {"min": 2, "max": 4}},
            options=[
                option(
                    "Låne bort",
                    money(-100),
                    flag_set("lent_money", "Emma skylder deg penger."),
                ),
                option("Si nei"),
            ],
        ),
        "E-003": event(
            "E-003",
            requires_flags=["lent_money"],
            boomerang={"pair": "lending", "role": "follow_up"},
            options=[
                option(
                    "Ta imot pengene",
                    money(100),
                    flag_clear("lent_money", "Emma har betalt."),
                ),
                option("La henne beholde dem"),
            ],
        ),
    }


# The start texts (kind, key, text), test wording so no test depends on the play library.
START_TEXTS: list[tuple[str, str]] = [
    ("heading", "Hei, {nickname}"),
    ("question", "Hva er målet?"),
    ("goal_name.save_big", "Spare stort"),
    ("goal_meaning.save_big", "Spart ved 20"),
    ("goal_name.debt_free", "Uten gjeld"),
    ("goal_meaning.debt_free", "Buffer og ingen gjeld"),
    ("goal_name.experience", "Opplevelse"),
    ("goal_meaning.experience", "En lang tur"),
]


def text(id: str, key: str, value: str, kind: str = "start", **extra: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": id,
        "version": 1,
        "kind": kind,
        "key": key,
        "placeholders": placeholders_in(value),
        "text": value,
    }
    return base | extra


def texts() -> dict[str, dict[str, Any]]:
    rows = [("start", key, value) for key, value in START_TEXTS]
    rows += GIFT_TEXTS + AVATAR_TEXTS + EVENT_TEXTS + HUB_TEXTS + WELLBEING_TEXTS + MONEY_TEXTS
    rows += YEAR_END_TEXTS + RECAP_TEXTS + PHONE_TEXTS + EXPLAIN_TEXTS + WORK_TEXTS + ENDING_TEXTS
    rows += BELONGINGS_TEXTS
    rows += DISCLOSURE_TEXTS
    rows += CREDIT_TEXTS
    rows += CRISIS_TEXTS
    return {
        f"T-{index:03d}": text(f"T-{index:03d}", key, value, kind)
        for index, (kind, key, value) in enumerate(rows, start=1)
    }


def message(id: str, text: str, arrival: dict[str, Any], sender: str = "emma") -> dict[str, Any]:
    return {"id": id, "version": 1, "kind": "info", "sender": sender, "text": text} | {
        "arrival": arrival
    }


def messages() -> dict[str, dict[str, Any]]:
    """One drawn info message (Story 5.1), and the bank messages every library needs
    (Story 5.2): one per goal 1 threshold and the savings-interest one, and one per savings
    target threshold (Story 9.5). Test wording."""
    drawn = {"type": "drawn", "age": {"from": "15y0m", "to": "19y11m"}, "once": True}
    bank = {
        f"M-00{index}": message(
            f"M-00{index}",
            f"{threshold} % av {{amount}}.",
            {"type": "goal_threshold", "threshold": threshold},
        )
        for index, threshold in ((2, 25), (3, 50), (4, 75), (5, 100))
    }
    return {
        "M-001": message("M-001", "Hei {nickname}!", drawn),
        **bank,
        "M-006": message("M-006", "Du har fått {amount} i rente.", {"type": "savings_interest"}),
        **{
            id: message(
                id,
                f"{threshold} % av {{target}} til {{amount}}.",
                {"type": "savings_target", "threshold": threshold},
            )
            for id, threshold in SAVINGS_TARGET_MESSAGES
        },
    }


# A test state's picture: a key the scene draws (`ROOM_PICTURES`, #288), by state name.
_STATE_PICTURES = {
    "owned": "moped",
    "whole": "phone",
    "cracked": "phone_cracked",
    "used": "phone_used",
}


def room_state(
    id: str,
    layer: str,
    state: str,
    *,
    requires: Sequence[str] = (),
    blocks: Sequence[str] = (),
    **extra: Any,
) -> dict[str, Any]:
    """A room state (Story 8.1), test wording."""
    base: dict[str, Any] = {
        "id": id,
        "version": 1,
        "layer": layer,
        "state": state,
        "requires": list(requires),
        "blocks": list(blocks),
        "picture": _STATE_PICTURES.get(state, "none"),
        "text": f"Rommet: {layer} {state}.",
        "changed": f"Nå: {layer} {state}.",
    }
    return base | extra


def open_options(*names: str) -> dict[str, dict[str, Any]]:
    """An open option (Story 5.4) for each FR-18 option name, test wording, with FR-48's
    rule; a one-at-a-time option is held by the fixture lists' one derived flag."""
    out = {}
    for name in names:
        rule = OPTION_RULES[name]  # type: ignore[index]
        held = {"held_flag": "owns_moped"} if rule == "one_at_a_time" else {}
        out[name] = open_option(name, rule, **held)
    return out


def expenses() -> dict[str, dict[str, Any]]:
    """v1's unexpected expenses (Story 3.5): the general phone screen and the moped's four."""
    return deepcopy(EXPENSES)


def crisis_events() -> dict[str, dict[str, Any]]:
    """A crisis event for each rule 8 trigger and the `general` one (Story 7.7), each over
    every age its trigger can occur at, so the crisis gate passes (Story 10.3)."""
    return deepcopy(CRISIS_EVENTS)


def activities() -> dict[str, dict[str, Any]]:
    """v1's seven basic activities (Story 6.1), test descriptions."""
    return deepcopy(ACTIVITIES)


def room() -> dict[str, dict[str, Any]]:
    return {
        "R-001": room_state("R-001", "moped", "none", blocks=["owns_moped"]),
        "R-002": room_state("R-002", "moped", "owned", requires=["owns_moped"]),
    }


class Tree:
    """A content tree as plain data; `write()` puts it on disk under `root`."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.configs: dict[str, dict[str, Any]] = {
            name: {"manifest": {"frozen": False}, "figures": figures()}
            for name in ("v1", "test-v1")
        }
        self.libraries: dict[str, dict[str, Any]] = {
            "v1": {
                "manifest": {"config": "v1", "frozen": False},
                "lists": lists(),
                "events": events(),
                "texts": texts(),
                "room": room(),
                "messages": messages(),
                "activities": activities(),
            }
        }

    @property
    def library(self) -> dict[str, Any]:
        return self.libraries["v1"]

    def freeze(self, *waived: str) -> None:
        """Library v1 and its config frozen as the freeze PR does (AD-7, Story 10.3): the
        config too, since a frozen library needs a frozen config, `waived` in the library's
        `waived_gates`, and each manifest's fingerprint as the content then gives it."""
        config = self.configs[self.library["manifest"]["config"]]["manifest"]
        library = self.library["manifest"]
        for manifest in (config, library):
            manifest["frozen"] = True
            manifest.pop("fingerprint", None)
        library.pop("waived_gates", None)
        if waived:
            library["waived_gates"] = list(waived)
        result = collect_content(self.write(), EFFECTS)
        found = result.fingerprints
        wanted = (f"config/{library['config']}", "library/v1")
        assert all(name in found for name in wanted), (
            f"the tree can't be frozen; it has errors: {result.errors}"
        )
        config["fingerprint"] = found[wanted[0]]
        library["fingerprint"] = found["library/v1"]

    def write(self) -> Path:
        for name, config in self.configs.items():
            folder = self.root / "config" / name
            dump(folder / "manifest.yaml", config["manifest"])
            dump(folder / "figures.yaml", config["figures"])
        for name, library in self.libraries.items():
            folder = self.root / "library" / name
            dump(folder / "manifest.yaml", library["manifest"])
            dump(folder / "lists.yaml", library["lists"])
            (folder / "events").mkdir(parents=True, exist_ok=True)
            for stem, item in library["events"].items():
                dump(folder / "events" / f"{stem}.yaml", item)
            (folder / "texts").mkdir(parents=True, exist_ok=True)
            for stem, item in library.get("texts", {}).items():
                dump(folder / "texts" / f"{stem}.yaml", item)
            for stem, item in library.get("room", {}).items():
                dump(folder / "room" / f"{stem}.yaml", item)
            for stem, item in library.get("messages", {}).items():
                dump(folder / "messages" / f"{stem}.yaml", item)
            for stem, item in library.get("expenses", {}).items():
                dump(folder / "expenses" / f"{stem}.yaml", item)
            for stem, item in library.get("options", {}).items():
                dump(folder / "options" / f"{stem}.yaml", item)
            for stem, item in library.get("activities", {}).items():
                dump(folder / "activities" / f"{stem}.yaml", item)
        return self.root


def dump(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.dump(data, Dumper=_DUMPER, allow_unicode=True, sort_keys=False)
    path.write_text(text, encoding="utf-8")


# libyaml's C emitter when PyYAML has it: a test tree is 164 files.
_DUMPER = getattr(yaml, "CSafeDumper", yaml.SafeDumper)
