---
title: 'Story 8.2: Take the moped licence'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_revision: 'd1b5e42a07f3544339a6704265e071361d0b0971'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-8-context.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** From month 13 the player can see the moped licence in the teaser and the FR-18 table, but can't take it: there is no open option, no offer message, no owner of the fact `has_moped_licence`, and the room's licence layer can only be shown with prepared flags (FR-28, FR-48, FR-18, FR-34, NFR-7; AD-9, AD-16, AD-21; UX-DR8). The 8.1 review also left open how a typed belonging effect tells the room which derived flag it changes, since the content check refuses a derived flag in `changed_flag()`.

**Approach:** The `belongings` slice gets its own state section and the effect kind `licence`. Taking the option `moped_licence` through `phone`'s existing `take_option` pays the FR-18 row's price, and the effect stores the month the licence was got. `belongings` provides `has_moped_licence` from that section, so the licence layer, the option's status and the offer all follow it. The price is three sourced config parts (driving lessons, the mandatory course, the licence and fees) that must add up to the row's total. `EffectParams` gets a second hook, `derived_flags_changed()`, which the room reads next to `changed_flag()`. The content check accepts only derived flags in it.

## Boundaries & Constraints

**Always:** money only through `take_option`'s `ledger.pay(row="choice")` under the choice's cause (savings cover the rest, never the card); `belongings` imports no slice and writes only its own section; every refusal comes before any write (NFR-7); the option's texts carry no amount or placeholder; prices are config figures with a source and a date; new figure keys go right after `price_moped_drive_belt` in both `figures.yaml` files; `kernel_order.txt` and `state_schema.json` are rewritten.

**Never:** the driving game (V2); buying, owning or selling a moped (8.3), the gift moped (8.4) or the car licence (8.5); any change to `content/library/test-v1`, credit, `ledger.py` or `work/`; a `STATE_SCHEMA` bump (a new defaulted section needs none, `tests/test_kernel.py`); letting content set a derived flag through `flag_set` or `changed_flag()`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Buy | month 13, 20 000 kr, licence not held | 12 000 kr paid (current, then savings) under `choice:<seq>`; `has_moped_licence` true; licence layer `moped`; option gone from the bank's list; thread reads «Kjøpt.» | N/A |
| Offer | month 13 opens, licence not held | M-080 from Mamma arrives with the option card | N/A |
| Too early | month 12 | listed `locked`, «fra 16 år» | `take_option` refused (`invalid_option`), state unchanged |
| Can't pay | month 13, 8 000 kr in all | `missing_money`, «Mangler 4 000 kr», stays listed | refused, state unchanged |
| Twice | licence already held | `taken`; no offer proposed again | refused, state unchanged |
| Parts don't add up | config parts ≠ `price_moped_licence` | config fails to load and names the figure | load fails |
| Derived hook in content | an effect whose `derived_flags_changed()` names a non-derived or unknown flag | content check error on that effect | check fails |
| Result with a typed effect | a result line from an effect whose `derived_flags_changed()` names a layer's flag | the room lists that layer's `changed` text | N/A |

</intent-contract>

## Code Map

- `backend/app/shared/engine/content_model.py:845-895` -- `EffectParams` hooks; add `derived_flags_changed()` beside `changed_flag()`. `ConfigFigures:380` holds `price_moped_licence` (the FR-18 row's price, read by `unlock_price:606`); add the three parts there and a sum check in `_in_range`. `OPTION_RULES:1369` already has `moped_licence: once`.
- `backend/app/shared/content/check.py:445-470` (`_name_errors`, events) and `:900-925` (open options) -- where `changed_flag()` is checked. Add the check that each `derived_flags_changed()` name is a derived flag in `lists.yaml`.
- `backend/app/features/belongings/engine/view.py:93-101` -- `changed_layers` reads `changed_flag()`; add `derived_flags_changed()`; update the module docstring's «8.2 decides» sentence.
- `backend/app/features/belongings/` -- new `engine/section.py` (`BelongingsSection`), `engine/licences.py` (`LicenceParams`, `licence_possible`, `apply_licence`, `provide_has_moped_licence`), `contrib.py` (section order 70, fact order 90, handler `licence`), `__init__.py` docstring.
- `backend/app/features/phone/engine/options.py` -- read-only: `option_state`, `apply_take_option` already handle a `once` item with a `held_flag`, its price, and the effects through handlers.
- `backend/app/features/phone/engine/messages.py:137` -- read-only: `propose_offer_messages` sends an `offer` message whose `arrival.option` matches a row due this month.
- `content/library/v1/options/moped_licence.yaml` (new), `messages/M-080.yaml` (new), `lists.yaml` (`effect_kinds` + `licence`, owner `belongings`).
- `content/config/v1/figures.yaml:560,637` and `content/config/test-v1/figures.yaml` -- the three parts after `price_moped_drive_belt`, and the total's source names them.
- `backend/app/shared/tests/engine_fixtures.py:87` -- `LICENCE_PRICES` gets the parts (the fixture's default of 100 would break the sum).
- `backend/app/features/belongings/tests/test_room.py:45-58,130-150` -- the stub kernel registers `has_moped_licence` itself; once `belongings` provides it, the stub must not (duplicate fact), so the licence test sets the section.
- `backend/tests/kernel_order.txt`, `backend/tests/state_schema.json` -- rewrite with `uv run python -m tests.test_kernel`.
- Docs: `ARCHITECTURE-SPINE.md` (AD-16 note, the Effect handlers row), brief `addendum.md` (Rule Set rows for the three parts), `epics.md` Story 8.2 note.

## Tasks & Acceptance

**Execution:**
- [x] `content_model.py` -- `EffectParams.derived_flags_changed()` (default empty); `price_moped_licence_lessons`, `_course`, `_fees` fields; `_in_range` checks that the parts add up to `price_moped_licence` -- the hook and sourced parts.
- [x] `check.py` + `tests/test_content_check.py` -- each name from `derived_flags_changed()` must be a derived flag, for event and open-option effects -- catch typos in code.
- [x] `belongings/engine/section.py`, `licences.py`, `contrib.py`, `__init__.py` -- section, `licence` handler (possible while the licence isn't held; apply stores the month), `has_moped_licence` provider -- owner of the fact.
- [x] `belongings/engine/view.py` -- `changed_layers` reads both hooks; docstring.
- [x] `content/config/{v1,test-v1}/figures.yaml`, `engine_fixtures.py`, `tests/content_fixtures.py` if it lists figures -- the parts.
- [x] `content/library/v1/options/moped_licence.yaml`, `messages/M-080.yaml`, `lists.yaml` -- the item, the offer, the kind.
- [x] `belongings/tests/test_licence.py` (new), `test_room.py` -- handler, provider, hook, room change from a typed effect; adjust the stub kernel.
- [x] `backend/tests/test_moped_licence.py` (new) -- through `build_kernel()` with the real v1 content: the matrix rows Buy, Offer, Too early, Can't pay, Twice, and the room layer.
- [x] `kernel_order.txt`, `state_schema.json` -- rewritten.
- [x] `ARCHITECTURE-SPINE.md`, brief `addendum.md`, `epics.md`, `sprint-status.yaml` (8.2 → `review`) -- source updates.

**Acceptance Criteria:**
- Given v1 and a goal of any kind, when the bank is opened in month 1, then «Mopedlappen» is listed locked «fra 16 år» at 12 000 kr, and the recap's teaser keeps naming its cost.
- Given the content check on `content/`, when it runs, then it passes with the new item, message and kind.
- Given the API, when `openapi.json` is regenerated, then it is unchanged (no new view field or action).

## Spec Change Log

## Review Triage Log

### 2026-12-11 — Review pass
- verdicts: 27 findings — high 0, medium 1, low 17, false 9, maybe-false 0
- findings:
  - `[low]` `[reject]` (intent) No e2e checks the rendered moped licence; the room is tested at the view model — the frontend's `card` picture is unchanged and 8.1's `room.spec.ts` covers it; an e2e needs a v1 player in month 13 with 12 000 kr, far more than a direct fix, and the intent makes e2e optional («Én ny e2e-fil om e2e»).
  - `[low]` `[patch]` (intent) The `changed_flag()` decision is never reached by 8.2's own flow (take_option leaves no result) — same root as the Verification Gap finding below; patched there.
  - `[false]` `[reject]` (intent) The price parts aren't shown to the player — the story asks for each part with a source and a date in config, which they have; the player sees the total, as FR-28's teaser does.
  - `[low]` `[reject]` (intent) The month-12 refusal rewrites `current_month` on a month-13 state — the refusal reads only the month and the row; the real month-1 run for three goals covers the same path.
  - `[false]` `[reject]` (intent) `state_schema.json` is missing from the patch — left out of the review diff on purpose as a generated golden file; it is rewritten in the worktree and committed.
  - `[false]` `[reject]` (intent) Nothing is committed yet — the commit is this step's Finalize.
  - `[low]` `[patch]` (verification gap) The room's `derived_flags_changed()` path was tested only with a hand-built `ResultLine`; `LicenceParams.result_line()` was None, so a licence given by a choice left no line and the room said «Rommet er som før.» — `result_line()` now returns `("licence", 0)` (no amount, no text, so no outcome line), and the test takes E-090's effects through `apply_effects`.
  - `[low]` `[patch]` (verification gap, other) An event using `licence` today would flip the layer while its result says «Rommet er som før.» — same root; fixed by the result line above.
  - `[false]` `[reject]` (verification gap, other) `state_schema.json` left out of the review content — see above; the file is in the change set.
  - `[low]` `[patch]` (edge case) `{kind: licence}` in an event option leaves no result line — same root; fixed by the result line above.
  - `[low]` `[reject]` (edge case) The check lets an event give the licence with no price or once rule — no content does it, and a guard limiting the kind to `options/` adds a branch for a content-review matter; 8.4/8.5 may give licences from messages on purpose.
  - `[false]` `[reject]` (edge case) `apply_licence` overwrites the month when called while held — every apply path checks `option_possible` first (`life/engine/event.py:71`, `phone/engine/options.py:277`), and `licence_possible` is false while held.
  - `[low]` `[reject]` (edge case) The parts check compares with `price_moped_licence`, not the row's price key — the row names that figure; changing it is a config edit the content check and tests would show; a row lookup adds code for no reachable case.
  - `[false]` `[reject]` (blind) `state_schema.json` missing from the diff — see above.
  - `[low]` `[patch]` (blind) `epic-8-context.md` still listed «Open decision for 8.2» — the bullet now records the decision.
  - `[low]` `[patch]` (blind) `epic-8-context.md` said a new section needs a state upgrade step — now says a section with defaults needs no `STATE_SCHEMA` step.
  - `[medium]` `[patch]` (blind) The licence handler ignored `params.licence`, so 8.5 widening `Licence` would silently grant the moped licence — one map `LICENCES` (licence → section field and derived flag) now drives `derived_flags_changed()`, `licence_possible`, `apply_licence` and `holds()`. Its overwrite half is false, as the edge-case row above.
  - `[low]` `[reject]` (blind) The check doesn't compare an item's `held_flag` with its effects' derived flags — a new cross-check (more than a direct fix) for a mismatch no item has; the tests show the held flag works.
  - `[low]` `[reject]` (blind) `derived_flags_changed()` is per instance, so `build_kernel()` can't check fact ownership — a ClassVar and a build check add surface for a misuse code review catches; no effect claims another slice's flag.
  - `[false]` `[reject]` (blind) No test of the offer card after its month («Tilbudet varte ut januar.») — the row has no `closes`, so the option never turns `expired`; it stays available in the bank and the thread.
  - `[false]` `[reject]` (blind) The FR-55 cap could crowd out M-080 — offer messages don't count towards the cap (`messages_per_month`: «offers and the event copy don't count»); `blocks_flags` only filters a held licence.
  - `[low]` `[reject]` (blind) The teaser isn't tested against real v1 content — the teaser code and its texts (T-090, T-091) are unchanged; `test_year_end.py` and `e2e/year-end.spec.ts` («Mopedlappen», «fra 16 år») cover it.
  - `[false]` `[reject]` (blind) A licence held from the fact alone reads «Kjøpt.» though not bought — no MVP path gives the moped licence without buying it; 8.5 decides the car licence gift's held line.
  - `[low]` `[patch]` (blind) `EXPERIENCE.md`'s «Room layers» row didn't say how a bought licence changes the room — added: bought in the bank or a thread, the licence layer changes on the hub's mirror in the next view, announced by «… er kjøpt.», with no outcome line.
  - `[low]` `[patch]` (blind) The «licence and fees» part holds the eye test, helmet and equipment — `rule_set_row` and the addendum row now read «Moped licence, licence, fees and equipment» (the `epics.md` note too); name and value kept.
  - `[low]` `[patch]` (blind) The parts-sum error didn't give `price_moped_licence`'s value — it now ends «(parts N, price_moped_licence M)»; the negative-part ordering is left (a negative part still fails the load).
  - `[low]` `[patch]` (blind) Ragged docstrings in `belongings/engine/view.py` and `tests/test_room.py` — re-wrapped.

## Auto Run Result

**Summary.** The moped licence is an open option in v1 (`options/moped_licence.yaml`, once, held by `has_moped_licence`), offered by M-080 from Mamma in month 13 and taken with `phone`'s `take_option`, which pays the FR-18 row's 12 000 kr (savings cover the rest, never the card). `belongings` has its own state section (`moped_licence_month`), the effect kind `licence` and the fact `has_moped_licence`, so the room's licence layer, the option's status and the offer follow it. Config splits the price into three sourced parts that must add up to it. The `changed_flag()` question is decided as a separate hook, `EffectParams.derived_flags_changed()`, which the room reads and the content check validates (Design Notes).

**Files changed.**
- `backend/app/shared/engine/content_model.py` -- the hook, the three price parts and their sum check.
- `backend/app/shared/content/check.py` -- `derived_flags_changed()` names must be derived flags (events and open options).
- `backend/app/features/belongings/{__init__,contrib}.py`, `engine/section.py`, `engine/licences.py`, `engine/view.py` -- the section, the `licence` kind (map by licence, result line), the fact, the room reading both hooks.
- `content/library/v1/options/moped_licence.yaml`, `messages/M-080.yaml`, `lists.yaml` -- the item, the offer, the kind.
- `content/config/{v1,test-v1}/figures.yaml` -- the parts after `price_moped_drive_belt`; the total's source names them.
- Tests: `belongings/tests/test_licence.py` (new), `belongings/tests/test_room.py`, `tests/test_moped_licence.py` (new, whole kernel on real v1), `tests/test_content_check.py`, `tests/test_kernel.py`, `shared/tests/test_content_model.py`, `shared/tests/engine_fixtures.py`; golden `kernel_order.txt`, `state_schema.json`.
- Docs: `ARCHITECTURE-SPINE.md` (AD-16, Effect handlers, Facts), brief `addendum.md` (three Rule Set rows), `epics.md` (8.2 note), `EXPERIENCE.md` (Room layers), `epic-8-context.md` (recompiled), `sprint-status.yaml` (8.2 → review).

**Review.** 27 findings: 11 patched (1 medium, 10 low, in 8 fixes), 0 deferred, 16 rejected with reasons in the triage log (9 false, 7 low).

**Follow-up review recommended:** false. One medium entry was patched (the licence map), no high; its fix is covered by `test_licence.py` and the whole-kernel test.

**Verification.** Backend: belongings, phone, shared tests, `test_moped_licence`, `test_room`, `test_kernel`, `test_content_check`, `test_content_loader`, `test_year_end`, `test_year_months`, `test_seed`, `test_openapi`, `test_boundaries`, `test_explain`, `test_game_api`: 1324 passed (lifemode_b1). `ruff check`, `ruff format --check`, `lint-imports`: clean. `app.cli content check`: 0 errors, 0 failed gates. `openapi.json` regenerated: unchanged, so `schema.d.ts` too. Frontend untouched; no e2e added (optional per the intent, and the rendering path is 8.1's).

**Residual risks.** Pakke A (`credit`) adds its own section, facts and maybe effect kinds at the same time: `kernel_order.txt` and `state_schema.json` will conflict on merge and must be regenerated, not hand-merged; this story takes section order 70 and fact order 90. The v1 bank now lists «Mopedlappen» locked «fra 16 år» from month 1 for every goal, which e2e on v1 users will see (no existing e2e asserts the bank's option list).

## Design Notes

**`changed_flag()` decision: a separate hook, not a looser check.** `EffectParams.derived_flags_changed() -> frozenset[str]` names the derived flags an effect's handler changes by writing its owner's typed state. The room reads `changed_flag() | derived_flags_changed()` for each result line. `changed_flag()` stays the content flag's hook, and the check still refuses a derived flag there. Why:
- AD-16 says content never sets a derived flag. With the hook, content still names only a typed effect (`{kind: licence, licence: moped}`). The flag follows from the handler of the slice that owns the fact. A looser check would make `changed_flag()` mean two things, and the check would need to know which slice provides which fact, which it can't see.
- It returns a set. Selling a moped in 8.3 changes one flag, but a later effect may change two (for example a gift that brings a moped and its licence), and one `str` can't say that.
- The content check validates the names against `lists.yaml`'s derived flags, so a typo in code fails the check, as a content typo does.
- For 8.3–8.5: the room finds an effect through its result's lines, so a typed effect whose change should show in a result (8.3's sale as a crisis option, 8.4's gift, 8.5's car-licence gift) needs a `result_line()`; an effect applied by `take_option` leaves no result, and its layer simply follows the facts on the next view.

**Price split.** FR-28 and the story name three parts. The research (`prices-moped-and-licences-2026-11-05`, TeoriPortalen 2026-05-01) gives practical training 5 400, the basic traffic course 3 000, the basic moped course 2 400, state fees 850 and other costs 350. Lessons = 5 400; mandatory course = trafikalt grunnkurs + grunnkurs moped = 5 400; licence and fees = 850 + 350 = 1 200. They add up to the Rule Set total of 12 000, so worked example 22 and PRD FR-48's «can't pay yet» test (8 000 kr short by 4 000) stay as they are. `price_moped_licence` stays the FR-18 row's price (the teaser, `/aaret`, the savings target and `take_option` read it), and the config checks that the parts add up to it.

**Ownership and orders.** The fact lives in `belongings`' section (`moped_licence_month: int | None`), not in the choice records, because 8.4 and 8.5 bring licences and mopeds that don't come from a choice of kind `option`. Section order 70 and fact order 90 leave 50 and 75–89 to Pakke A's `credit`, which is being built at the same time. The item's `held_flag: has_moped_licence` makes the option `taken` from the fact itself, besides the `once` rule's choice record.

**IDs used.** M-080 (the offer). No new text item: the option's texts are in its item, and the room's licence state R-004 exists. T-600–T-609, E, U and A are not used.

**Offer text (draft, the group may polish).** M-080 from `family`: «Gratulerer med 16 år, {nickname}! Nå er du gammel nok til å ta mopedlappen, hvis du vil.» Item: name «Mopedlappen», description «Kjøretimer, obligatorisk kurs og selve lappen, så du kan kjøre moped.», action «Kjøp», tip «Med mopedlappen kan du kjøpe moped, men den koster forsikring og bensin hver måned.»

## Verification

**Commands:**
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode_b1 uv run pytest app/features/belongings app/features/phone app/shared/tests tests/test_moped_licence.py tests/test_room.py tests/test_kernel.py tests/test_content_check.py tests/test_content_loader.py tests/test_year_end.py tests/test_year_months.py tests/test_seed.py -n auto --dist load` -- expected: all pass.
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports` -- expected: clean.
- `cd backend && uv run python -m app.cli content check` -- expected: no errors.
- `cd backend && APP_ENV=ci DATABASE_URL=… uv run python -m app.cli openapi --output ../openapi.json && git diff --exit-code ../openapi.json` -- expected: unchanged.
