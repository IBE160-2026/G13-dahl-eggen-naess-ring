"""Content built in code for engine unit tests (AD-7): no YAML, no content folder.

The gift event mirrors v1's E-000 (same options, ranges and real prices), so the
option-list tests check the table the spec fixes; its texts are test wording.
`tests/content_fixtures.py` writes the same event and texts as YAML.

The regular events (Story 2.5) keep their effects' params as written: shared tests
can't import a slice's `ParamModel`s, and the kernel's effect dispatcher types them
when it runs them, as it does for any content built in code.

The room (Story 8.1) mirrors v1's `room/`: the layers moped, licence and phone with their
eight states and v1's texts, and the flags they read.

The phone (Story 5.1) has v1's senders, the inbox's two headings and messages in test
wording (`MESSAGES`): two drawn ones, the bank's savings-interest and four goal 1
threshold messages with an amount parameter, which the message stores when it arrives,
and one drawn from 18 (Story 5.2).

The open options (Story 5.4) mirror v1's `options/`: the experience (`OPEN_OPTIONS`), with
no offer message, as the offer messages above (a test adds M-040 or another it needs);
`open_option` builds a prepared one, and the phone's option statuses are test wording.

The activities (Story 6.1) mirror v1's `activities/` (`ACTIVITIES`, A-001-A-007 with v1's
prices in `ACTIVITY_PRICES` and kinds in `ACTIVITY_KINDS`); `library()` has them unless a
test passes others.

The unexpected expenses (Story 3.5) mirror v1's `expenses/` (`EXPENSES`, with v1's prices in
`EXPENSE_PRICES`), but `library()` has none unless a test passes them, as test-v1 has none:
the engine then plans and charges no expense.

The disclosures (Story 9.3) have test wording (`DISCLOSURE_TEXTS`: «Forenklet D26.») and
two groups that list all 26 (`DISCLOSURE_GROUPS`, titles «Tittel D26»).
"""

import re
from copy import deepcopy
from datetime import date
from typing import Any

from pydantic import BaseModel, TypeAdapter

from app.shared.engine.content_model import (
    CREDIT_FAMILY_PLACEHOLDERS,
    CREDIT_TEXT_KEYS,
    CRISIS_PLACEHOLDERS,
    DISCLOSURE_IDS,
    DISCLOSURE_TEXT_KEYS,
    ENDING_RULE_ROWS,
    ENDING_TIP_KEYS,
    EXPLAIN_SHARE_KEYS,
    EXPLAIN_SYSTEM_KEYS,
    MONEY_ENTRY_KINDS,
    SHIFT_IDS,
    UNLOCK_OPTIONS,
    WORK_OPTIONS,
    Activity,
    AnyEvent,
    ConfigFigures,
    ConfigManifest,
    ConfigVersion,
    ContentSet,
    DisclosureGroup,
    Expense,
    LibraryManifest,
    LibraryVersion,
    ListedActivityKind,
    Lists,
    Message,
    OpenOption,
    RoomState,
    TextItem,
)
from app.shared.engine.selection import SelectionSection, StoredItem
from app.shared.engine.state import GameCore, section, with_section

START_TEXTS: dict[str, str] = {
    "heading": "Hei, {nickname}",
    "question": "Hva er målet?",
    "goal_name.save_big": "Spare stort",
    "goal_meaning.save_big": "Spart ved 20",
    "goal_name.debt_free": "Uten gjeld",
    "goal_meaning.debt_free": "Buffer og ingen gjeld",
    "goal_name.experience": "Opplevelse",
    "goal_meaning.experience": "En lang tur",
}

# The pengegave's purchase prices, as in config v1.
PRICES: dict[str, int] = {
    "price_phone_new": 9490,
    "price_phone_newest": 15990,
    "price_clothes_wardrobe": 4120,
    "price_language_trip": 12800,
    "price_gaming_pc": 18495,
}

# The licence prices the FR-18 table cites, as in config v1 (Story 4.1), and the moped
# licence's three parts, which must add up to its price (Story 8.2).
LICENCE_PRICES: dict[str, int] = {
    "price_moped_licence": 12000,
    "price_car_licence": 32500,
    "price_moped_licence_lessons": 5400,
    "price_moped_licence_course": 5400,
    "price_moped_licence_fees": 1200,
}

# The moped's figures, as in config v1 (Story 8.3, rule 14).
MOPED_VALUES: dict[str, Any] = {
    "price_moped_new": 29000,
    "price_moped_used": 11645,
    "cost_moped_insurance_year": 3000,
    "cost_moped_fuel": 186,
    "moped_fuel_months": [4, 5, 6, 7, 8, 9, 10],
    "moped_depreciation_rate": "0.15",
    "moped_value_floor": "0.20",
    # #423: the loss on a bought moped sold in its buying month.
    "moped_same_month_loss_min": "0.10",
    "moped_same_month_loss_max": "0.20",
    "moped_parents_insurance_chance": "0.50",
    "moped_parents_insurance_share": "0.50",
    # The gift moped's chance per year (Story 8.4).
    "gift_moped_chance": "0.25",
    # The car's fuel a borrowed month and the car licence gift's chance (Story 8.5).
    "cost_car_fuel": 658,
    "car_licence_gift_chance": "0.50",
}

# The basic activities' prices, as in config v1 (Story 6.1).
ACTIVITY_PRICES: dict[str, int] = {
    "price_swimming_pool": 40,
    "price_cafe": 129,
    "price_gym_month": 349,
    "price_football_training": 142,
}

# The invitation activities' prices the tests use, as in config v1 (Story 6.2): the six new
# ones and the arena concert's (the events cite the cinema's, so it keeps the default). The
# engine fixtures have no invitation activity or message (a test builds a library variant
# with the ones it needs), so the seeded draws don't move.
INVITATION_PRICES: dict[str, int] = {
    "price_arena_concert": 750,
    "price_club_concert": 400,
    "price_pizza_evening": 169,
    "price_burger": 172,
    "price_football_match": 200,
    "price_escape_room": 395,
    "price_cabin_trip": 445,
}

# The unexpected expenses' prices, as in config v1 (Story 3.5).
EXPENSE_PRICES: dict[str, int] = {
    "price_phone_screen": 2500,
    "price_moped_service": 2900,
    "price_moped_tyre": 1700,
    "price_moped_brake_pads": 800,
    "price_moped_drive_belt": 800,
}


def _gift_option(text: str, stress: int, social: int, result: str, marker: str, **kind: Any):
    return {
        "text": text,
        **kind,
        "stress": stress,
        "social": social,
        "result": result,
        "marker": marker,
    }


GIFT_EVENT: dict[str, Any] = {
    "id": "E-000",
    "version": 1,
    "type": "gift",
    "title": "Hva gjør du med pengegaven?",
    "text": "Du har fått {amount}",
    "mechanisms": ["everyday_spending"],
    "teaching_point": "Et poeng.",
    "lk20": ["SAF01-05"],
    "source": [{"param": name} for name in PRICES],
    "options": [
        _gift_option("Spar alt", -2, -2, "Du sparte alt.", "Spart", save_pct=100),
        _gift_option(
            "Spar halvparten",
            0,
            2,
            "Du sparte halvparten.",
            "Litt av begge",
            save_pct=50,
            spend_pct=50,
        ),
        _gift_option(
            "Ny mobil",
            0,
            3,
            "Ny mobil.",
            "Ny mobil",
            price=9490,
            shown_from=10000,
            shown_to=15000,
        ),
        _gift_option(
            "Nyeste mobil",
            0,
            5,
            "Nyeste mobil.",
            "Ny mobil!",
            price=15990,
            shown_from=16000,
            shown_to=19000,
        ),
        _gift_option(
            "Klær",
            0,
            4,
            "Nye klær.",
            "Nye klær",
            price=4120,
            shown_from=10000,
            shown_to=15000,
        ),
        _gift_option(
            "Språkreise",
            -2,
            6,
            "Språkreise.",
            "England!",
            price=12800,
            shown_from=16000,
            shown_to=30000,
        ),
        _gift_option(
            "Gaming-PC",
            0,
            4,
            "Gaming-PC.",
            "Ny PC",
            price=18495,
            shown_from=20000,
            shown_to=30000,
        ),
    ],
}

# (kind, key, text) of the texts the gift and the result read, test wording.
GIFT_TEXTS: list[tuple[str, str, str]] = [
    ("gift", "option_saved", "{amount} spart"),
    ("gift", "scene_alt", "Speil: {nickname}"),
    ("result", "chip.saved", "{amount} spart"),
    ("result", "chip.spent", "{amount} brukt"),
    ("result", "outcome.current", "Bruk: {before} → {after}"),
    ("result", "outcome.savings", "Spar: {before} → {after}"),
    ("result", "outcome.room_same", "Rommet er likt."),
    ("result", "scene_alt", "Smil: {marker}"),
]


# (kind, key, text) of the event screen's texts (surface 12) and the result keys
# Story 2.5 adds, test wording.
EVENT_TEXTS: list[tuple[str, str, str]] = [
    ("event", "heading", "Hva nå?"),
    ("event", "scene_alt", "Speil i skygge: {nickname}"),
    ("event", "fact.current", "Bruk"),
    ("event", "fact.savings", "Spar"),
    ("event", "fact.debt", "Gjeld"),
    ("event", "fact.fixed", "Faste"),
    ("event", "missing", "Mangler {amount}"),
    ("event", "per_month", "{amount} i mnd."),
    ("result", "chip.received", "{amount} inn"),
    ("result", "outcome.fixed_costs", "Faste: {amount} i mnd."),
]

# (kind, key, text) of the hub's texts (surface 08, Story 2.6), test wording.
HUB_TEXTS: list[tuple[str, str, str]] = [
    ("hub", "scene_alt", "Selfie: {nickname}"),
    ("hub", "summary_none", "Ingen lønn."),
    ("hub", "summary_first", "Første valg."),
    ("hub", "summary_last", "Siste måned."),
    ("hub", "completed", "Livet er ferdig."),
]

# (kind, key, text) of the wellbeing chips and the hub's wellbeing tile (Story 2.7), test
# wording.
WELLBEING_TEXTS: list[tuple[str, str, str]] = [
    ("result", "chip.stress", "Stress {points}"),
    ("result", "chip.social", "Sosialt {points}"),
    ("wellbeing", "label", "Trivsel"),
    ("wellbeing", "info_label", "Hva er trivselsmålet?"),
    ("wellbeing", "info_title", "Trivselsmålet"),
    ("wellbeing", "info_body", "Målet er {threshold}."),
    ("wellbeing", "part.stress", "Stress"),
    ("wellbeing", "part.free_time", "Fritid"),
    ("wellbeing", "part.social", "Sosialt"),
    ("wellbeing", "score.good", "Det går bra"),
    ("wellbeing", "score.warn", "Helt ok"),
    ("wellbeing", "score.bad", "Tungt nå"),
    ("wellbeing", "level.good", "bra"),
    ("wellbeing", "level.warn", "ok"),
    ("wellbeing", "level.bad", "lite"),
    ("wellbeing", "stress.good", "lavt"),
    ("wellbeing", "stress.warn", "middels"),
    ("wellbeing", "stress.bad", "høyt"),
    ("wellbeing", "footer.threshold", "Trivselsmålet er {threshold}."),
    ("wellbeing", "footer.average", "Snittet ditt er {average}."),
]

# (kind, key, text) of the bank and the interest chip and sheet (Story 3.1), test wording.
MONEY_TEXTS: list[tuple[str, str, str]] = [
    ("money", "account.current", "Brukskonto"),
    ("money", "account.current_sub", "Til hverdagen"),
    ("money", "account.savings", "Sparekonto"),
    ("money", "account.savings_sub", "{rate} rente i året"),
    ("money", "entries_empty", "Ingenting ennå."),
    *(("money", f"entry.{kind}", f"Post {kind}") for kind in MONEY_ENTRY_KINDS),
    ("money", "chip.interest", "rente"),
    ("money", "sheet.title", "Rente"),
    ("money", "sheet.intro", "Banken betaler deg."),
    ("money", "sheet.pointer", "Spar mer."),
    ("money", "sheet.bsu", "BSU gir {rate} rente."),
    # A paid purchase's confirm sheet (#382), in v1's wording.
    ("money", "purchase.heading", "Vil du kjøpe dette?"),
    ("money", "purchase.price", "{option} koster {amount}."),
    ("money", "purchase.from_current", "Pengene tas fra brukskontoen."),
    (
        "money",
        "purchase.from_both",
        "{current} tas fra brukskontoen og {savings} fra sparekontoen.",
    ),
    ("money", "purchase.from_savings", "Pengene tas fra sparekontoen."),
    ("money", "purchase.final", "Kjøpet kan ikke angres."),
    # The BSU (Story 3.2).
    ("money", "account.bsu", "BSU"),
    ("money", "account.bsu_sub", "{rate} rente i året"),
    ("money", "account.bsu_closed_sub", "Avsluttet"),
    ("money", "bsu.range_hint", "Fra {min} til {max}. Igjen av årets BSU-tak: {cap_left}."),
    ("money", "bsu.locked_closed", "BSU-en er avsluttet."),
    ("money", "bsu.locked_cap", "Årets BSU-tak er brukt opp."),
    ("money", "bsu.locked_empty", "Du har ingen penger å sette inn."),
    (
        "money",
        "bsu.note",
        "Bare {accepted} fikk plass under årets BSU-tak. {left} ble igjen på brukskontoen.",
    ),
    ("money", "bsu.withdraw_sentence", "BSU-en avsluttes for resten av spillet."),
    ("money", "deduction.no_tax", "Fradrag {amount}. Ingen skatt. {bsu_rate} mot {savings_rate}."),
    ("money", "deduction.no_deposits", "Fradrag {amount}. Ingen innskudd i år."),
    ("money", "deduction.amount", "Fradrag {amount}. Kommer når du fortsetter."),
    # The deduction rounded to 0 kr and cut to the year's tax (Story 6.5, #306).
    ("money", "deduction.rounded", "Fradrag {amount}. For lite satt inn."),
    ("money", "deduction.limited", "Fradrag {amount}. Ikke over skatten, {tax}."),
    # The spending level and the bills line (Story 3.3).
    ("money", "spending.low", "Lite"),
    ("money", "spending.normal", "Vanlig"),
    ("money", "spending.high", "Mye"),
    *(
        ("money", f"examples.{level}_{age}", f"Eksempler {level} {age}")
        for level in ("low", "normal", "high")
        for age in ("young", "adult")
    ),
    ("money", "summary.bills", "Nå betaler du regningene selv."),
    ("money", "summary.bills_moped", "Nå betaler du mobilen selv."),
    # The automatic transfer's summary line (Story 3.4).
    ("money", "summary.cover", "Brukskontoen hadde ikke nok."),
    ("money", "summary.on_card", "på kortet"),
    # The unexpected expense's summary line (Story 3.5).
    ("money", "summary.unexpected", "Slikt skjer."),
    # The life-goal card (Story 3.6).
    ("money", "goal.heading", "Livsmål: {goal}"),
    ("money", "goal.saved", "Spart"),
    ("money", "goal.available", "Tilgjengelig"),
    ("money", "goal.lowest", "Lavest fra {month}"),
    ("money", "goal.target", "Målet"),
    ("money", "goal.debt", "Gjeld"),
    ("money", "goal.buffer_rule", "Fra {month} teller den laveste summen."),
    ("money", "goal.bought", "Opplevelsen er kjøpt."),
    ("money", "goal.after_plan", "Etter planlagte aktiviteter"),
    ("money", "goal.before_plan", "Før planen: {percent}."),
    # The spending chip's word (Story 6.3).
    ("money", "chip.spending", "brukt"),
]

# (kind, key, text) of the job view and the wage chip (Story 6.3), test wording.
WORK_TEXTS: list[tuple[str, str, str]] = [
    *(("work", f"workplace.{option}", f"Sted {option}") for option in WORK_OPTIONS),
    *(("work", f"role.{option}", f"Rolle {option}") for option in WORK_OPTIONS),
    ("work", "chip.wage", "lønn"),
    # Tax (Story 6.5): the year end's line and the month summary's row.
    ("work", "tax.year", "Skatt {amount} av {wage}."),
    ("work", "tax.none", "Ingen skatt: {wage} under {limit}."),
    ("work", "tax.no_wage", "Ingen skatt: ingen lønn."),
    ("work", "summary.tax", "Skatt"),
    ("work", "summary.tax_meta", "Årets økning."),
    # The summer job (Story 6.4): the offer locked by the cap, cut, cancelled.
    ("work", "summer.cap_full", "Fullt: {limit}."),
    ("work", "summer.cut", "Kortet ned til {hours} av {limit}."),
    ("work", "summer.cancelled", "Avlyst: {limit} fullt."),
    # One-off shifts (Story 6.7): each shift's name.
    *(("work", f"shift.{id}", f"Vakt {id}") for id in SHIFT_IDS),
]

# (kind, key, text) of the year end and the teaser (Story 4.1), test wording.
YEAR_END_TEXTS: list[tuple[str, str, str]] = [
    ("year_end", "heading", "{year} er over"),
    ("year_end", "scene_alt", "Glad: {nickname}"),
    ("year_end", "scene_marker", "Godt nytt år"),
    ("year_end", "chip.in", "{amount} inn"),
    ("year_end", "chip.out", "{amount} ut"),
    ("year_end", "chip.interest", "{amount} i rente"),
    ("year_end", "wellbeing", "Snitt {average}, mål {threshold}."),
    *(
        ("teaser", f"{part}.{option}", f"{part} {option}")
        for option in UNLOCK_OPTIONS
        for part in ("name", "sentence")
    ),
    # Story 5.5: the hint while a follow-up waits.
    ("teaser", "boomerang", "Noe kommer tilbake."),
    ("teaser", "ending", "Snart 20."),
]

# (kind, key, text) of the recap (surface 24, Story 4.3), test wording.
RECAP_TEXTS: list[tuple[str, str, str]] = [
    ("recap", "heading", "Hei, {nickname}"),
    ("recap", "lead", "Alt er likt."),
    ("recap", "scene_alt", "Speilet som før."),
    ("recap", "fact.where", "Her"),
    ("recap", "fact.current", "Bruk"),
    ("recap", "fact.messages", "Nye"),
    ("recap", "fact.planned", "Planlagt"),
    ("recap", "continue", "Videre i {month}"),
]

# (kind, key, text) of the ending (surface 25, Story 4.4), test wording.
# The card's texts (Story 7.1): no placeholders, every figure is a view field.
# Story 7.4: family's answers that name the kroner fill `{amount}`.
CREDIT_TEXTS: list[tuple[str, str, str]] = [
    (
        "credit",
        key,
        f"Kort {key} {{amount}}" if key in CREDIT_FAMILY_PLACEHOLDERS else f"Kort {key}",
    )
    for key in CREDIT_TEXT_KEYS
]

# Rule 8's crisis check (Story 7.5) and the crisis month (Story 7.7), test wording: each
# key's placeholders follow its key («Krise check.now {month}»).
CRISIS_TEXTS: list[tuple[str, str, str]] = [
    ("crisis", key, " ".join([f"Krise {key}", *(f"{{{name}}}" for name in sorted(keys))]))
    for key, keys in CRISIS_PLACEHOLDERS.items()
]

ENDING_TEXTS: list[tuple[str, str, str]] = [
    ("ending", "heading.loss", "Tap"),
    ("ending", "heading.real_win", "Ekte seier"),
    ("ending", "heading.hollow_win", "Hul seier"),
    ("ending", "heading.not_reached", "Ikke nådd"),
    ("ending", "lead.real_win", "Bra."),
    ("ending", "lead.hollow_win", "Kostet."),
    ("ending", "lead.not_reached", "Råd."),
    ("ending", "lead.loss_good", "Tap, men bra."),
    ("ending", "lead.loss_bad", "Tap, og tungt."),
    ("ending", "scene_alt.glad", "Glad"),
    ("ending", "scene_alt.serious", "Alvorlig"),
    ("ending", "fact.target", "Mål {amount}"),
    ("ending", "fact.bought", "Kjøpt"),
    ("ending", "fact.not_bought", "Ikke kjøpt"),
    ("ending", "fact.wellbeing", "Trivsel"),
    ("ending", "fact.threshold", "Mål {threshold}"),
    ("ending", "status.good", "Bra"),
    ("ending", "status.warn", "Ok"),
    ("ending", "status.bad", "Tungt"),
    ("ending", "note.below_zero", "Minus ved 20."),
    ("ending", "loss.below_zero", "Tap: minus."),
    ("ending", "loss.missed_minimum", "Tap: minstebeløp."),
    ("ending", "loss.debt", "Tap: gjeld."),
    # The three choices that mattered most (Story 4.5).
    ("ending", "choices.heading", "Valgene"),
    ("ending", "line.more", "Med «{option}»: {amount} mer."),
    ("ending", "line.less", "Med «{option}»: {amount} mindre."),
    ("ending", "line.skipped", "Uten «{option}»: {amount} mer."),
    ("ending", "line.group", "Uten {option}: {amount} mer."),
    ("ending", "line.debt", "Renter {amount}."),
    ("ending", "line.none", "Ingen pengeforskjell."),
    ("ending", "line.wellbeing", "Med «{option}»: trivsel {points}."),
    ("ending", "amount.wellbeing", "Trivsel {points}"),
    ("ending", "tip.wellbeing", "Tips trivsel."),
    ("ending", "tip.activities", "Tips aktiviteter."),
    ("ending", "tip.cost", "Tips kostnad."),
    ("ending", "tip.gain", "Tips gevinst."),
    *(("ending", f"rule_name.{row}", f"Regel {row}") for row in ENDING_RULE_ROWS),
    *(("ending", f"rule.{row}", f"Linje {row}.") for row in ENDING_RULE_ROWS),
    *(("ending", key, f"Tips {key}.") for key in ENDING_TIP_KEYS),
    ("ending", "line.hollow", "Hul {points}."),
    ("ending", "line.skipped_less", "Uten «{option}»: {amount} mindre."),
    ("ending", "line.group_less", "Uten {option}: {amount} mindre."),
    ("ending", "line.moped", "Uten mopeden: ingen pris, men bussen."),
    ("ending", "line.moped_gift", "Uten gavemopeden: ingen forsikring, men bussen."),
    ("ending", "line.sold", "Salget ga {amount}."),
    ("ending", "tip.moped_sold", "Selg tidlig."),
    # The Epic 4 retro (D1, D3).
    ("ending", "line.group_wellbeing_up", "Trivsel opp."),
    ("ending", "line.group_wellbeing_down", "Trivsel ned."),
    ("ending", "line.experience_goal", "Ikke målet."),
]

# (kind, key, text) of «Hvorfor?» (Story 9.1), test wording: one rule text per system cause.
EXPLAIN_TEXTS: list[tuple[str, str, str]] = [
    ("explain", "choice", "I {month}: «{option}»."),
    ("explain", "rest", "Resten"),
    ("explain", "account.current", "Bruk"),
    ("explain", "account.savings", "Spar"),
    ("explain", "wellbeing", "Valget endret trivselen."),
    ("explain", "earlier.label", "Tidligere valg"),
    ("explain", "earlier", "Du valgte «{option}» i {month}."),
    # «Hva kommer neste måned» (Story 9.4), in v1's wording.
    ("explain", "upcoming.total", "Sum neste måned"),
    ("explain", "upcoming.note", "Hverdagsforbruket kommer i tillegg. Det er en del av lønna di."),
    ("explain", "upcoming.empty", "Ingen kjente kostnader neste måned."),
    ("explain", "upcoming.last_month", "Dette er siste måned. Det kommer ingen flere kostnader."),
    ("explain", "upcoming.ended", "Livet er avsluttet, så det kommer ingen flere kostnader."),
    # The savings target and «Aktiviteter i år» (Story 9.5), in v1's wording.
    ("explain", "target.title", "Sparemål"),
    ("explain", "target.heading", "Sparemål: {target}"),
    ("explain", "target.none", "Velg noe du vil spare til, så ser du hvor langt du har kommet."),
    ("explain", "target.none_left", "Det er ikke noe mer å spare til nå."),
    ("explain", "target.price", "Pris"),
    ("explain", "target.have", "Brukskonto og sparekonto"),
    ("explain", "target.have_after_debt", "Brukskonto og sparekonto minus gjeld"),
    ("explain", "target.missing", "Mangler"),
    ("explain", "target.opens", "Kan kjøpes fra {month}."),
    ("explain", "target.open", "Kan kjøpes nå."),
    ("explain", "target.after_plan", "Etter planlagte aktiviteter"),
    ("explain", "target.before_plan", "Før planen: {percent}."),
    ("explain", "target.planned", "Planlagte aktiviteter"),
    ("explain", "target.cleared", "Du har {target} nå, så sparemålet er fjernet."),
    ("explain", "target.closed", "{target} kan ikke kjøpes lenger, så sparemålet er fjernet."),
    (
        "explain",
        "target.sheet_intro",
        "Sparemålet viser hvor langt du har kommet. Det flytter ingen penger.",
    ),
    ("explain", "activities.total", "Sum i år"),
    ("explain", "activities.empty", "Du har ikke betalt for noen aktiviteter i år ennå."),
    ("explain", "activities.note", "Aktivitetene i en måned kommer med når måneden er over."),
    ("explain", "activities.last_year", "I fjor brukte du {amount} på aktiviteter."),
    *(
        ("explain", key, "Regel {rate}." if key == "system.savings_interest" else f"Regel {key}.")
        for key in EXPLAIN_SYSTEM_KEYS
    ),
    *(("explain", key, f"Andel {key}.") for key in EXPLAIN_SHARE_KEYS),
]

# (kind, key, text) of the «Forenklet» disclosures (Story 9.3), test wording.
DISCLOSURE_TEXTS: list[tuple[str, str, str]] = [
    ("disclosure", key, "Forenklet" if key == "label" else f"Forenklet {key.upper()}.")
    for key in DISCLOSURE_TEXT_KEYS
]
# «Om tallene»'s groups (Story 9.3): two themes that list all 26 between them.
DISCLOSURE_GROUPS: list[dict[str, Any]] = [
    {
        "name": "Penger",
        "items": [{"id": id, "title": f"Tittel {id}"} for id in DISCLOSURE_IDS[:13]],
    },
    {
        "name": "Resten",
        "items": [{"id": id, "title": f"Tittel {id}"} for id in DISCLOSURE_IDS[13:]],
    },
]

# The FR-18 table as in config v1 (Story 4.1), with Story 5.3's offer months and the
# experience's last month.
UNLOCK_TABLE: list[dict[str, Any]] = [
    {"option": "savings_bsu", "month": 1, "age": 15},
    {"option": "part_time_job", "month": 3, "age": 15, "offers": [3]},
    {
        "option": "moped_licence",
        "month": 13,
        "age": 16,
        "price": "price_moped_licence",
        "offers": [13],
    },
    {"option": "moped", "month": 13, "age": 16},
    {"option": "summer_job", "month": 18, "age": 16, "offers": [18, 30, 42]},
    {"option": "part_time_job_after_school", "month": 19, "age": 16},
    {"option": "car_licence", "month": 37, "age": 18, "price": "price_car_licence", "offers": [37]},
    {"option": "credit_card", "month": 37, "age": 18, "offers": [39]},
    {"option": "consumer_loan", "month": 37, "age": 18, "offers": [49]},
    {
        "option": "experience",
        "month": 44,
        "age": 18,
        "price": "experience_price",
        "goal": "experience",
        "offers": [44],
        "closes": 56,
    },
    {"option": "full_time_job", "month": 55, "age": 19, "offers": [54]},
]

# (kind, key, text) of the inbox's headings (Story 5.1) and an open option's statuses
# (Story 5.4), test wording.
PHONE_TEXTS: list[tuple[str, str, str]] = [
    ("phone", "inbox.new", "Nye i {month}"),
    ("phone", "inbox.earlier", "Tidligere"),
    ("phone", "option.missing", "Mangler {amount}"),
    ("phone", "option.taken", "Kjøpt."),
    ("phone", "option.expired", "Tilbudet varte ut {month}."),
]

# The moped in the bank (Story 8.3), in v1's wording.
BELONGINGS_TEXTS: list[tuple[str, str, str]] = [
    ("belongings", "moped.used", "Brukt moped"),
    (
        "belongings",
        "moped.used_sub",
        "Rundt sju-åtte år gammel, fra en privat selger. Forsikring og bensin kommer i tillegg.",
    ),
    ("belongings", "moped.new", "Ny moped"),
    (
        "belongings",
        "moped.new_sub",
        "Helt ny, rett fra butikken. Forsikring og bensin kommer i tillegg.",
    ),
    ("belongings", "moped.missing", "Mangler {amount}"),
    ("belongings", "moped.owned", "Mopeden din"),
    ("belongings", "moped.value", "Verdi nå"),
    ("belongings", "moped.bought", "Kjøpt for {amount}."),
    ("belongings", "moped.costs", "Forsikring {amount} i måneden, og bensin deler av året."),
    (
        "belongings",
        "moped.costs_shared",
        "Forsikring {amount} i måneden, fordi foreldrene dine betaler en del. Bensin deler av "
        "året.",
    ),
    ("belongings", "moped.sell", "Selg"),
    ("belongings", "moped.used_buy", "Kjøp brukt moped"),
    ("belongings", "moped.new_buy", "Kjøp ny moped"),
    ("belongings", "sheet.heading", "Selge mopeden?"),
    ("belongings", "sheet.value", "Du får {amount} nå."),
    (
        "belongings",
        "sheet.changes",
        "Fra neste måned slipper du forsikring og bensin, og du tar bussen igjen. Mopeden "
        "forsvinner fra rommet ditt.",
    ),
    ("belongings", "sheet.confirm", "Selg mopeden"),
    ("belongings", "moped.sale", "Selge mopeden"),
    # The gift moped (Story 8.4).
    ("belongings", "moped.gift", "Fikk den i gave."),
    ("belongings", "gift.name", "Brukt moped i gave"),
    (
        "belongings",
        "gift.description",
        "Rundt sju-åtte år gammel. Den er gratis, men forsikring og bensin kommer i tillegg.",
    ),
    ("belongings", "gift.value", "Verdi {amount}"),
    ("belongings", "gift.take", "Ta imot"),
    ("belongings", "gift.taken", "Du tok imot mopeden."),
    ("belongings", "gift.expired", "Tilbudet varte ut {month}."),
    ("belongings", "gift.owned", "Du har allerede en moped."),
    ("belongings", "moped.sell_later", "Du kan selge gavemopeden fra neste måned."),
    # Next month's moped costs (Story 9.4).
    ("belongings", "upcoming.moped_insurance", "Mopedforsikring"),
    ("belongings", "upcoming.moped_fuel", "Bensin til mopeden"),
    # The car (Story 8.5), in v1's wording.
    ("belongings", "car.name", "Bilen til mamma og pappa"),
    (
        "belongings",
        "car.description",
        "Du betaler bensinen selv når du låner bilen. Den kommer i tillegg til bussbilletten "
        "eller mopeden.",
    ),
    ("belongings", "car.fuel", "Bensin i måneden"),
    ("belongings", "car.on", "Du låner bilen."),
    ("belongings", "car.off", "Du låner ikke bilen nå."),
    ("belongings", "car.starting", "Du låner bilen fra {month}."),
    ("belongings", "car.stopping", "Du slutter å låne bilen fra {month}."),
    ("belongings", "car.start", "Lån bilen"),
    ("belongings", "car.stop", "Slutt å låne"),
    (
        "belongings",
        "car.last_month",
        "Siste måned. Endringer her gjelder fra neste måned, så de får ingen virkning.",
    ),
    ("belongings", "upcoming.car_fuel", "Bensin til bilen"),
]

# v1's senders (`lists.yaml`): the fictional names the phone shows.
SENDERS: list[dict[str, str]] = [
    {"id": "emma", "kind": "friend", "name": "Emma"},
    {"id": "jonas", "kind": "friend", "name": "Jonas"},
    {"id": "amir", "kind": "friend", "name": "Amir"},
    {"id": "ida", "kind": "friend", "name": "Ida"},
    {"id": "family", "kind": "family", "name": "Mamma"},
    {"id": "boss", "kind": "employer", "name": "Sjefen"},
    {"id": "bank", "kind": "bank", "name": "Banken"},
]

# Every age a message may be drawn at.
ALL_AGES: dict[str, str] = {"from": "15y0m", "to": "19y11m"}


def drawn(*, once: bool, age: dict[str, str] | None = None, **flags: list[str]) -> dict[str, Any]:
    """A drawn arrival (Story 5.2): every age unless given, and the flags it reads."""
    return {"type": "drawn", "age": dict(age or ALL_AGES), **flags, "once": once}


def offer(option: str, *blocks_flags: str) -> dict[str, Any]:
    """An offer arrival (Story 5.3): the FR-18 row's option and the flags that block it."""
    return {"type": "offer", "option": option, "blocks_flags": list(blocks_flags)}


def _message(id: str, sender: str, text: str, arrival: dict[str, Any]) -> dict[str, Any]:
    offers = {"offer", "employer", "drawn_offer", "family_gift"}
    kind = "offer" if arrival["type"] in offers else "info"
    return {"id": id, "version": 1, "kind": kind, "sender": sender, "text": text} | {
        "arrival": arrival
    }


def offer_message(id: str, option: str, *blocks_flags: str, sender: str = "bank") -> Message:
    """An offer message for `option` (Story 5.3), test wording. The fixture library has
    none, as v1 has none: a test adds the one it needs."""
    return Message.model_validate(
        _message(id, sender, f"Tilbud: {option}.", offer(option, *blocks_flags))
    )


# The employer's offers (Story 6.6), test wording: id, answer, text.
EMPLOYER_MESSAGES: tuple[tuple[str, str, str], ...] = (
    ("M-060", "hours_more", "Du kan få {hours} mer fra {start}: {weekly} i uka."),
    ("M-061", "hours_fewer", "Du kan få {hours} mindre fra {start}: {weekly} i uka."),
    ("M-062", "hours_at_limit", "Du har {weekly} i uka, så mye du kan jobbe."),
    ("M-063", "hours_at_floor", "Færre enn {weekly} i uka går ikke."),
    ("M-064", "extra_shifts", "Vil du ta {hours} ekstra i uka i {months} fra {start}?"),
)


def drawn_offer(
    offer: str = "gift_moped",
    chance: str = "gift_moped_chance",
    *,
    requires_flags: list[str] | None = None,
    blocks_flags: list[str] | None = None,
) -> dict[str, Any]:
    """A drawn offer's arrival (Story 8.4): what it offers, the figure its chance per year
    is, and its flags; by default the gift moped's (the licence, and no moped)."""
    return {
        "type": "drawn_offer",
        "offer": offer,
        "chance": chance,
        "requires_flags": ["has_moped_licence"] if requires_flags is None else requires_flags,
        "blocks_flags": ["owns_moped"] if blocks_flags is None else blocks_flags,
    }


def car_licence_gift_message(id: str = "M-181") -> Message:
    """The family's car licence gift (Story 8.5), test wording, from family. The fixture
    library has none: a test adds it."""
    return Message.model_validate(
        _message(
            id,
            "family",
            "{nickname}, du får billappen.",
            {"type": "family_gift", "gift": "car_licence"},
        )
    )


def gift_moped_message(id: str = "M-081", **arrival: Any) -> Message:
    """The gift moped's drawn offer (Story 8.4), test wording, from family. The fixture
    library has none: a test adds it."""
    return Message.model_validate(
        _message(id, "family", "{nickname}, du kan få en moped.", drawn_offer(**arrival))
    )


# The phone's messages, test wording. Story 5.1's three, with Story 5.2's arrivals: M-001
# from family (drawn once), M-002 from Emma with the nickname and the month (drawn, may
# repeat) and M-003 the bank's savings-interest message with its amount; Story 5.2 adds goal
# 1's four threshold messages (M-004 to M-007, the target as the amount) and M-008 from
# Jonas, drawn once from 18.
# The savings target's bank messages (Story 9.5): (id, threshold), as in v1.
SAVINGS_TARGET_MESSAGES: tuple[tuple[str, int], ...] = (
    ("M-170", 25),
    ("M-171", 50),
    ("M-172", 75),
    ("M-173", 100),
)
MESSAGES: dict[str, dict[str, Any]] = {
    "M-001": _message("M-001", "family", "Ring meg.", drawn(once=True)),
    "M-002": _message("M-002", "emma", "Hei {nickname}! Ses i {month}?", drawn(once=False)),
    "M-003": _message(
        "M-003", "bank", "Du har {amount} på sparekontoen.", {"type": "savings_interest"}
    ),
    **{
        f"M-00{index}": _message(
            f"M-00{index}",
            "bank",
            f"{threshold} % av {{amount}}.",
            {"type": "goal_threshold", "threshold": threshold},
        )
        for index, threshold in ((4, 25), (5, 50), (6, 75), (7, 100))
    },
    "M-008": _message(
        "M-008",
        "jonas",
        "Gratulerer med 18!",
        drawn(once=True, age={"from": "18y0m", "to": "19y11m"}),
    ),
}


def savings_target_messages() -> dict[str, Message]:
    """The savings target's four bank messages (Story 9.5), test wording, from the bank: the
    target's name and price. The fixture library has none (tests append messages with lower
    ids to it, and the library keeps them in id order): a test adds these last."""
    return {
        id: Message.model_validate(
            _message(
                id,
                "bank",
                f"{threshold} % av {{target}} til {{amount}}.",
                {"type": "savings_target", "threshold": threshold},
            )
        )
        for id, threshold in SAVINGS_TARGET_MESSAGES
    }


def employer_messages() -> dict[str, Message]:
    """The employer's offers (Story 6.6), as in v1: the answers to an hours request and the
    extra shifts, with the parameters the `work` slice stores. Not in `library()`'s
    messages (tests add messages with lower ids to them); a test adds these after."""
    return {
        id: Message.model_validate(
            _message(id, "boss", text, {"type": "employer", "answer": answer})
        )
        for id, answer, text in EMPLOYER_MESSAGES
    }


def open_option(option: str, rule: str = "once", **extra: Any) -> dict[str, Any]:
    """An open option (Story 5.4), test wording: no conditions or effects unless given."""
    return {
        "id": option,
        "version": 1,
        "rule": rule,
        "name": f"Valg {option}",
        "description": "Et valg som står åpent.",
        "action": "Kjøp",
        "tip": "Tenk deg om.",
    } | extra


# v1's open options (Story 5.4): goal 3's experience, once, with no condition or effect.
OPEN_OPTIONS: dict[str, dict[str, Any]] = {
    "experience": open_option("experience", name="Den store opplevelsen"),
}


def expense(
    id: str, kind: str, amount: str, text: str, *, age_from: str = "15y0m", **flags: list[str]
) -> dict[str, Any]:
    """An unexpected expense (Story 3.5) under `system:unexpected_expense`."""
    return {
        "id": id,
        "version": 1,
        "kind": kind,
        "amount": amount,
        "age": {"from": age_from, "to": "19y11m"},
        **flags,
        "cause": "unexpected_expense",
        "text": text,
    }


# v1's unexpected expenses (Story 3.5): the phone screen for every age with no flags, and the
# moped's service and three repairs from 16 while the player owns one.
EXPENSE_KINDS: list[str] = ["phone_screen", "moped_service", "moped_repair"]
_MOPED: dict[str, Any] = {"age_from": "16y0m", "requires_flags": ["owns_moped"]}
EXPENSES: dict[str, dict[str, Any]] = {
    "U-001": expense("U-001", "phone_screen", "price_phone_screen", "Mobilskjermen knuste"),
    "U-002": expense("U-002", "moped_service", "price_moped_service", "Mopedservice", **_MOPED),
    "U-003": expense("U-003", "moped_repair", "price_moped_tyre", "Nytt dekk på mopeden", **_MOPED),
    "U-004": expense(
        "U-004", "moped_repair", "price_moped_brake_pads", "Nye bremseklosser", **_MOPED
    ),
    "U-005": expense("U-005", "moped_repair", "price_moped_drive_belt", "Ny drivreim", **_MOPED),
}


def activity(
    id: str,
    name: str,
    kind: str,
    price: str | None,
    stress: int,
    social: int,
    *,
    age_to: str = "19y11m",
    **extra: Any,
) -> dict[str, Any]:
    """A basic activity (Story 6.1); free when `price` is None."""
    raw: dict[str, Any] = {
        "id": id,
        "version": 1,
        "availability": "basic",
        "kind": kind,
        "mechanism": "everyday_spending",
        "age": {"from": "15y0m", "to": age_to},
        "card_payable": price is not None,
        "stress": stress,
        "social": social,
        "name": name,
        "description": f"{name}, beskrevet.",
    }
    if price is not None:
        raw["price"] = price
    return raw | extra


# v1's activity kinds and basic activities (Story 6.1, activity catalogue v1, #57).
# Each kind's name is what the ending calls a group of them (Story 4.5).
ACTIVITY_KINDS: list[dict[str, str]] = [
    {"id": "friends", "name": "Venner"},
    {"id": "sport", "name": "Trening og sport"},
    {"id": "rest", "name": "Hvile"},
    {"id": "culture", "name": "Kultur"},
    {"id": "concerts", "name": "Konserter og arrangementer"},
    {"id": "trips", "name": "Turer og reiser"},
    {"id": "shopping", "name": "Shopping"},
]
ACTIVITIES: dict[str, dict[str, Any]] = {
    "A-001": activity("A-001", "Kveld med venner hjemme", "friends", None, 0, 4),
    "A-002": activity("A-002", "Tur eller trening ute", "sport", None, -3, 1),
    "A-003": activity("A-003", "Slappe av hjemme", "rest", None, -5, 0),
    "A-004": activity(
        "A-004", "Svømmehallen", "sport", "price_swimming_pool", -3, 2, age_to="17y11m"
    ),
    "A-005": activity("A-005", "Kafé med en venn", "friends", "price_cafe", -1, 4),
    "A-006": activity("A-006", "Treningssenter, én måned", "sport", "price_gym_month", -4, 1),
    "A-007": activity(
        "A-007", "Fotballtrening i idrettslaget", "sport", "price_football_training", -3, 3
    ),
}

# The option effect kinds of `lists.yaml`, each owned by the `life` slice (Story 2.5).
EFFECT_KINDS: list[dict[str, str]] = [
    {"kind": kind, "owner": "life"} for kind in ("money", "monthly_cost", "flag_set", "flag_clear")
]


def money(amount: int, **params: Any) -> dict[str, Any]:
    return {"kind": "money", "amount": amount, **params}


def monthly_cost(amount: int, **params: Any) -> dict[str, Any]:
    return {"kind": "monthly_cost", "amount": amount, **params}


def flag_set(flag: str, text: str) -> dict[str, Any]:
    return {"kind": "flag_set", "flag": flag, "text": text}


def flag_clear(flag: str, text: str) -> dict[str, Any]:
    return {"kind": "flag_clear", "flag": flag, "text": text}


def family_help(amount: int, months: int) -> dict[str, Any]:
    """Story 7.4: ask family for `amount` kroner, paid back over `months` if they lend it."""
    return {"kind": "family_help", "amount": amount, "months": months}


def regular_option(
    text: str, *effects: dict[str, Any], stress: int = 0, social: int = 0, **extra: Any
) -> dict[str, Any]:
    return {
        "text": text,
        "effects": list(effects),
        "stress": stress,
        "social": social,
        "result": f"Du valgte: {text}.",
        "marker": text[:16],
    } | extra


def regular_event(id: str, *options: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {
        "id": id,
        "version": 1,
        "type": "regular",
        "title": f"Hendelse {id}",
        "text": "Noe skjer.",
        "mechanisms": ["everyday_spending"],
        "age": {"from": "15y0m", "to": "19y11m"},
        "teaching_point": "Et poeng.",
        "lk20": ["SAF01-05"],
        "source": [{"param": "price_cinema"}],
        "options": list(options),
    } | extra


# The regular events of the engine tests: a one-off cost (E-004, as v1's phone screen),
# a monthly cost (E-001), several effects in one option (E-006, as v1's loan to Jonas,
# with a monthly cost added), money received (E-007) and a flag the room reads (E-008,
# Story 8.1: the phone cracks, a cover is bought, or the screen is replaced).
REGULAR_EVENTS: dict[str, dict[str, Any]] = {
    "E-001": regular_event(
        "E-001",
        regular_option("Ta Premium", monthly_cost(139, card_payable=True), stress=-2, social=2),
        regular_option("Beholde gratis", stress=2),
    ),
    "E-004": regular_event(
        "E-004",
        regular_option("Reparere", money(-2500, card_payable=True), stress=-3),
        regular_option("Leve med det", stress=4, social=-1),
        title="Skjermen sprakk",
    ),
    "E-006": regular_event(
        "E-006",
        regular_option(
            "Låne bort",
            money(-750),
            monthly_cost(100, binding_months=3),
            flag_set("lent_money", "Jonas skylder deg penger."),
            stress=2,
            social=5,
        ),
        regular_option("Si nei", stress=1, social=-3),
    ),
    "E-007": regular_event(
        "E-007",
        regular_option(
            "Ta imot",
            money(750),
            flag_clear("lent_money", "Jonas har betalt tilbake."),
            stress=-3,
            social=1,
        ),
        regular_option("La ham beholde dem", flag_clear("lent_money", "Du lot ham beholde dem.")),
    ),
    "E-008": regular_event(
        "E-008",
        regular_option("Mista mobilen", flag_set("phone_cracked", "Skjermen sprakk."), stress=3),
        regular_option("Kjøpe deksel", money(-100), stress=-1),
        regular_option("Bytte skjerm", flag_clear("phone_cracked", "Skjermen er hel igjen.")),
        title="Mobilen glapp",
    ),
}

# A boomerang pair (Story 5.5), as v1's E-006 and E-007 but apart from the drawn events
# the other tests count on, so a test adds it with `library(extra_events=FOLLOW_UP_PAIR)`:
# E-010 lends money (the follow-up comes 2-6 months later), E-011 is paid back.
FOLLOW_UP_PAIR: dict[str, dict[str, Any]] = {
    "E-010": regular_event(
        "E-010",
        regular_option(
            "Låne bort", money(-750), flag_set("lent_money", "Jonas skylder deg penger.")
        ),
        regular_option("Si nei", stress=1, social=-3),
        age={"from": "15y0m", "to": "19y5m"},
        boomerang={"pair": "lending", "role": "opener", "delay": {"min": 2, "max": 6}},
    ),
    "E-011": regular_event(
        "E-011",
        regular_option("Ta imot", money(750), flag_clear("lent_money", "Jonas har betalt.")),
        regular_option("La ham beholde dem", flag_clear("lent_money", "Du lot ham beholde dem.")),
        requires_flags=["lent_money"],
        boomerang={"pair": "lending", "role": "follow_up"},
    ),
}

# The room's layers and states (Story 8.1), as v1's `lists.yaml` and `room/`:
# (id, layer, state, requires, blocks, picture, text, changed).
ROOM_LAYERS: list[str] = ["moped", "licence", "phone"]
ROOM_STATES: list[tuple[str, str, str, list[str], list[str], str, str, str]] = [
    (
        "R-001",
        "moped",
        "none",
        [],
        ["owns_moped"],
        "none",
        "Det står ingen moped utenfor vinduet.",
        "Mopeden er borte fra vinduet.",
    ),
    (
        "R-002",
        "moped",
        "owned",
        ["owns_moped"],
        [],
        "moped",
        "Mopeden står utenfor vinduet, og hjelmen ligger på esken.",
        "Mopeden står nå utenfor vinduet.",
    ),
    (
        "R-003",
        "licence",
        "none",
        [],
        ["has_moped_licence", "has_car_licence"],
        "none",
        "Ingen lapp henger på speilet.",
        "Nå henger ingen lapp på speilet.",
    ),
    (
        "R-004",
        "licence",
        "moped",
        ["has_moped_licence"],
        ["has_car_licence"],
        "card",
        "Mopedlappen henger på speilet.",
        "Mopedlappen henger nå på speilet.",
    ),
    (
        "R-005",
        "licence",
        "car",
        ["has_car_licence"],
        [],
        "card",
        "Førerkortet henger på speilet.",
        "Førerkortet henger nå på speilet.",
    ),
    (
        "R-006",
        "phone",
        "whole",
        [],
        ["phone_cracked", "phone_used"],
        "phone",
        "Mobilen er hel.",
        "Mobilen er hel nå.",
    ),
    (
        "R-007",
        "phone",
        "cracked",
        ["phone_cracked"],
        ["phone_used"],
        "phone_cracked",
        "Mobilen er sprukket.",
        "Mobilen er sprukket nå.",
    ),
    (
        "R-008",
        "phone",
        "used",
        ["phone_used"],
        [],
        "phone_used",
        "Mobilen er en brukt, grå mobil.",
        "Nå har du en brukt, grå mobil.",
    ),
]
# The flags of the fixtures' `lists.yaml`: the room's derived and content flags.
FLAGS: list[dict[str, Any]] = [
    {"name": "lent_money", "derived": False},
    {"name": "phone_cracked", "derived": False},
    {"name": "phone_used", "derived": False},
    {"name": "owns_moped", "derived": True},
    {"name": "has_moped_licence", "derived": True},
    {"name": "has_car_licence", "derived": True},
    {"name": "borrows_car", "derived": True},
]


def room_states() -> dict[str, RoomState]:
    states = {}
    for id, layer, state, requires, blocks, picture, text, changed in ROOM_STATES:
        states[id] = RoomState(
            id=id,
            version=1,
            layer=layer,
            state=state,
            requires=requires,
            blocks=blocks,
            picture=picture,
            text=text,
            changed=changed,
        )
    return states


# (kind, key, text) of the avatar step's texts (surface 06), test wording.
AVATAR_TEXTS: list[tuple[str, str, str]] = [
    ("avatar", "heading", "Hvem er du?"),
    ("avatar", "scene_alt", "Speil av {nickname}"),
]

# The six preset looks of `lists.yaml`, test names.
LOOKS: list[dict[str, str]] = [
    {"id": f"look-{n}", "name": name}
    for n, name in enumerate(("Blå", "Gul", "Grønn", "Lilla", "Svart", "Rød"), start=1)
]


def expected_gift_options(amount: int) -> list[int]:
    """The option indexes a gift of `amount` shows: the Design Notes table of spec 2.3,
    for v1's E-000 and this fixture alike (save all, half, then two purchases)."""
    if amount <= 15000:
        return [0, 1, 2, 4]  # the new phone and clothes
    if amount <= 19000:
        return [0, 1, 3, 5]  # the newest phone and the language trip
    return [0, 1, 5, 6]  # the language trip and the gaming PC


def placeholders_in(text: str) -> list[str]:
    return sorted(set(re.findall(r"\{(\w+)\}", text)))


def gift_event(**extra: Any) -> dict[str, Any]:
    return deepcopy(GIFT_EVENT) | extra


# Rule 12's monthly changes as in v1 (FR-33, OQ-8; Story 2.7).
WELLBEING_CHANGES: dict[str, int] = {
    "rise": 5,
    "rise_stop": 50,
    "crisis_rise": 10,
    "fall": 5,
    "fall_floor": 20,
    "spending_social": 2,
    "free_time_low": 50,
    "free_time_social": 5,
    "social_low": 20,
}

# Rule 10's jobs, rates and limits and the evenings, as in config v1 (Story 6.3), and rule
# 3's tax figures (Story 6.5).
WORK_VALUES: dict[str, Any] = {
    "job_weekly_hours": {
        "part_time_job": "10",
        "part_time_job_after_school": "10",
        "full_time_job": "37.5",
    },
    "hourly_wage_rates": [
        {"from_age": 15, "rate": "136.41"},
        {"from_age": 16, "rate": "139.40"},
        {"from_age": 18, "rate": "195.04"},
    ],
    "weekly_hours_limit_school": 12,
    "weekly_hours_limit": 40,
    "evening_free_time_divisor": 20,
    "evenings_max": 4,
    # The summer job (Story 6.4).
    "summer_job_hours": "120",
    "trygdeavgift_rates": [
        {"from_age": 15, "rate": "0.051"},
        {"from_age": 17, "rate": "0.076"},
    ],
    "trygdeavgift_lower_limit": 99650,
    "trygdeavgift_cap_rate": "0.25",
    "minstefradrag_rate": "0.46",
    "minstefradrag_max": 95700,
    "personfradrag": 114540,
    # Rule 8's crisis (Story 7.5), as in config v1, and the one multiplier rule 8's debt
    # line and the consumer loan's cap share (Rule Set «Debt and loan multiplier», #433).
    "crisis_cooldown_months": 2,
    "crisis_debt_floor": 5000,
    "debt_and_loan_multiplier": 3,
    # Hours offers and extra shifts (Story 6.6).
    "hours_offer_step": "2",
    "hours_floor": "4",
    "extra_shift_hours": "4",
    "extra_shift_months": 3,
    "extra_shift_chance": "0.5",
    # One-off shifts (Story 6.7), as in config v1.
    "one_off_shifts": [
        {"id": "campaign_shift", "hours": "5", "from_age": 16, "to_age": 19},
        {"id": "evening_shift", "hours": "4", "from_age": 15, "to_age": 19},
        {"id": "restocking", "hours": "4", "from_age": 15, "to_age": 19},
        {"id": "stocktaking", "hours": "6.5", "from_age": 15, "to_age": 19},
    ],
    "one_off_shifts_per_month": 2,
    # The credit card (Story 7.1, rule 5), as in config v1.
    "card_limit": 10000,
    "card_interest_rate": "0.226",
    "card_minimum_rate": "0.035",
    "card_minimum_floor": 300,
    "card_fixed_step": 100,
    # The payment plan (Story 7.8, rule 15), as in config v1.
    "payment_plan_term": 12,
    # Family help (Story 7.4), as in config v1.
    "family_help_odds": {"lend_all": 25, "lend_part": 15, "gift": 10, "advice": 25, "no": 25},
    "family_help_part_share": "0.5",
    "family_loan_months": 6,
    # The consumer loan (Story 7.3), as in config v1.
    "consumer_loan_rate": "0.15",
    "consumer_loan_terms": [12, 24, 36],
    "consumer_loan_min": 5000,
    "consumer_loan_step": 1000,
    "income_tax_rate": "0.22",
    "trinnskatt_threshold": 226100,
    "trinnskatt_rate": "0.017",
}

_VALUES: dict[str, Any] = {
    **PRICES,
    **LICENCE_PRICES,
    **MOPED_VALUES,
    **EXPENSE_PRICES,
    **ACTIVITY_PRICES,
    **INVITATION_PRICES,
    "start_year": 2026,
    "active_months": [1, 4, 7, 10],
    "pengegave_min": 10000,
    "pengegave_max": 30000,
    "pengegave_step": 1000,
    "wellbeing_start_stress": 20,
    "wellbeing_start_social": 60,
    "wellbeing_weights": {
        goal: {"calm": "0.40", "free_time": "0.30", "social": "0.30"}
        for goal in ("save_big", "debt_free", "experience")
    },
    "wellbeing_threshold": 50,
    "wellbeing_band_offset": 10,
    "wellbeing_changes": WELLBEING_CHANGES,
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
}


def figures(**values: Any) -> ConfigFigures:
    merged = _VALUES | values
    return ConfigFigures.model_validate(
        {
            name: {
                "value": deepcopy(merged.get(name, 100)),
                "rule_set_row": "Row",
                "source": "Source",
                "seen": date(2026, 12, 2),
                "status": "tuning",
            }
            for name in ConfigFigures.model_fields
        }
    )


def config(name: str = "v1", **values: Any) -> ConfigVersion:
    return ConfigVersion(
        name=name,
        manifest=ConfigManifest(frozen=False),
        figures=figures(**values),
        fingerprint="0" * 64,
    )


_EVENT = TypeAdapter(AnyEvent)


def library(
    name: str = "v1",
    config_name: str = "v1",
    *,
    frozen: bool = False,
    gift: dict[str, Any] | None = None,
    expenses: dict[str, dict[str, Any]] | None = None,
    options: dict[str, dict[str, Any]] | None = None,
    activities: dict[str, dict[str, Any]] | None = None,
    extra_events: dict[str, dict[str, Any]] | None = None,
) -> LibraryVersion:
    rows = [("start", key, text) for key, text in START_TEXTS.items()]
    rows += GIFT_TEXTS + AVATAR_TEXTS + EVENT_TEXTS + HUB_TEXTS + WELLBEING_TEXTS + MONEY_TEXTS
    rows += YEAR_END_TEXTS + RECAP_TEXTS + PHONE_TEXTS + EXPLAIN_TEXTS + WORK_TEXTS + ENDING_TEXTS
    rows += BELONGINGS_TEXTS
    rows += DISCLOSURE_TEXTS
    rows += CREDIT_TEXTS
    rows += CRISIS_TEXTS
    texts = {}
    for index, (kind, key, text) in enumerate(rows, start=1):
        item = TextItem(
            id=f"T-{index:03d}",
            version=1,
            kind=kind,
            key=key,
            placeholders=placeholders_in(text),
            text=text,
        )
        texts[item.id] = item
    event = _EVENT.validate_python(gift if gift is not None else gift_event())
    raws = {**REGULAR_EVENTS, **(extra_events or {})}
    regular = [_EVENT.validate_python(deepcopy(raws[id])) for id in sorted(raws)]
    return LibraryVersion(
        name=name,
        manifest=LibraryManifest(config=config_name, frozen=frozen),
        lists=Lists(
            flags=deepcopy(FLAGS),
            mechanisms=["everyday_spending"],
            senders=deepcopy(SENDERS),
            lk20_codes=["SAF01-05"],
            placeholders=[
                "nickname",
                "month",
                "option",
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
            ],
            looks=deepcopy(LOOKS),
            effect_kinds=deepcopy(EFFECT_KINDS),
            room_layers=list(ROOM_LAYERS),
            expense_kinds=list(EXPENSE_KINDS),
            activity_kinds=[ListedActivityKind.model_validate(k) for k in ACTIVITY_KINDS],
            disclosure_groups=[DisclosureGroup.model_validate(g) for g in DISCLOSURE_GROUPS],
        ),
        events={event.id: event, **{item.id: item for item in regular}},
        texts=texts,
        room=room_states(),
        messages={id: Message.model_validate(raw) for id, raw in MESSAGES.items()},
        expenses={
            id: Expense.model_validate(deepcopy(raw)) for id, raw in (expenses or {}).items()
        },
        options={
            id: OpenOption.model_validate(deepcopy(raw))
            for id, raw in sorted((OPEN_OPTIONS if options is None else options).items())
        },
        activities={
            id: Activity.model_validate(deepcopy(raw))
            for id, raw in sorted((ACTIVITIES if activities is None else activities).items())
        },
        fingerprint="0" * 64,
    )


# Story 7.4: an event that offers asking family (2 500 kr over 6 months), beside a cost and a
# free option. Not in `REGULAR_EVENTS`, so the drawn events of other tests don't change; a
# test passes it as `extra_events`.
FAMILY_EVENT_ID = "E-090"
# The repair is card-payable, as v1's E-004 (#541: family's money pays it before the card).
FAMILY_EVENT: dict[str, Any] = regular_event(
    FAMILY_EVENT_ID,
    regular_option("Reparere", money(-2500, card_payable=True)),
    regular_option("Leve med det", stress=2),
    regular_option("Spør mamma", family_help(2500, 6), stress=-1),
    mechanisms=["everyday_spending"],
)


# Story 7.7: a crisis event for each of rule 8's triggers and the fallback, test wording.
# Not in `REGULAR_EVENTS`, so other tests' libraries don't change; a test passes them as
# `extra_events` (`crisis_content_set`).
CRISIS_OPTION_TEXTS: dict[str, str] = {
    "sell": "Selg",
    "extra_shifts": "Ekstravakter",
    "take_job": "Jobb",
    "lower_spending": "Mindre",
    "withdraw_bsu": "BSU ut",
    # Story 7.8: the payment plan.
    "payment_plan": "Del opp",
    "card_off": "Kort av",
    "ask_family": "Mamma",
    "ignore": "La være",
}


def crisis_event(
    id: str, trigger: str, *, age: dict[str, str] | None = None, **extra: Any
) -> dict[str, Any]:
    adult = trigger in ("missed_minimum", "debt")
    raw: dict[str, Any] = {
        "id": id,
        "version": 1,
        "type": "crisis",
        "trigger": trigger,
        "title": f"Krise {trigger}",
        "text": f"Teksten {trigger}.",
        "mechanisms": ["everyday_spending"],
        "age": age or {"from": "18y0m" if adult else "15y0m", "to": "19y11m"},
        "teaching_point": "Lær.",
        "lk20": ["SAF01-05"],
        "steps": ["Steg 1 {owed}", "Steg 2 {owed}", "Steg 3 {owed}"],
        "engine_options": dict(CRISIS_OPTION_TEXTS),
        "endings": {"solved": "Løst.", "ignored": "Latt være.", "used_up": "Brukt opp."},
    }
    raw.update(extra)
    return raw


CRISIS_EVENTS: dict[str, dict[str, Any]] = {
    "E-130": crisis_event("E-130", "below_zero"),
    "E-131": crisis_event("E-131", "missed_minimum"),
    "E-132": crisis_event("E-132", "debt"),
    "E-133": crisis_event("E-133", "general"),
}


def crisis_content_set(
    events: dict[str, dict[str, Any]] | None = None, **config_values: Any
) -> ContentSet:
    """`content_set` with crisis events in the library (Story 7.7)."""
    extra = CRISIS_EVENTS if events is None else events
    return ContentSet(
        configs={"v1": config(**config_values)},
        libraries={"v1": library(extra_events=extra)},
    )


def family_content_set() -> ContentSet:
    """`content_set` with the family event in the library (Story 7.4)."""
    return ContentSet(
        configs={"v1": config()},
        libraries={"v1": library(extra_events={FAMILY_EVENT_ID: FAMILY_EVENT})},
    )


def content_set() -> ContentSet:
    return ContentSet(configs={"v1": config()}, libraries={"v1": library()})


def with_event[S: BaseModel](state: S, event_id: str, *, version: int = 1) -> S:
    """The state with `event_id` stored as the current month's event, as Story 2.6's
    selection step will store it (tests prepare it until then)."""
    month = section(state, GameCore).current_month
    stored = StoredItem(id=event_id, version=version)
    return with_section(state, SelectionSection(month=month, event=stored))
