---
title: 'Fiks: the room''s copies, alt and prop, the content check''s small slips (#289), and family help outside events (#419 item 1)'
type: 'chore'
created: '2026-12-12'
status: 'done'
baseline_revision: 'ea9c178441c342a082e55bb3ea3db495b2e9165b'
review_loop_iteration: 0
followup_review_recommended: true
context: []
warnings: ['multiple-goals', 'oversized']
deferred: []
---

<intent-contract>

## Intent

Two issues on one branch, no story of its own: #289 (the deferred findings of the bmad-review of PR #283, Story 8.1, listed in `deferred-work.md` «Deferred from: bmad-review of PR #283») and item 1 of #419 (deferred in Story 7.4, #409).

**Problem:** (#289) The room lives in three hand-kept copies (v1, test-v1, `engine_fixtures.ROOM_STATES`) that no test compares; `room.spec.ts` swaps the room's layers but not its alt and hard-codes the phone tokens' RGB values; `room` is an optional prop on the surfaces that already get `view.room`, so a forgotten prop is no type error; and the content check has four small slips: a room state with a typo'd flag also gives a coverage error for every combination, a file named `room` (or any optional item folder) is skipped silently, an unlisted placeholder in a room text gives two errors, and `sceneAlt` adds a full stop after an alt whose quote or bracket already closes a sentence («… «Hei!»»). (#419.1) Nothing in the content check stops an open option from carrying `family_help`, whose own action `ask_family` only a regular event's option can answer; `take_option` refuses it at play time instead.

**Approach:** A repo test compares the room's non-text fields across the three copies; the e2e swaps the alt too and reads the token colours from the page; `room` becomes a required `X | null` prop on the seven surfaces; the loader and `check_item` close the four slips; and `_open_option_errors` refuses an effect that names an own action, through `EffectParams.own_action()`, never by kind name.

IDs: FR-34 and AD-16 (the room), FR-58 and AD-7 (the content check), FR-27 and AD-21 (family help, effect handlers, `own_action`), FR-48 (open options), NFR-2 (the scene's text alternative), UX-DR6 and UX-DR7 (the scene). Story 8.1 and Story 7.4.

## Boundaries & Constraints

**Always:** v1 and test-v1 still pass `content check` with no new FAIL or schema error (compare with the run before, `ea9c1784`: 0 schema errors, 0 failed gates, 12 warnings); `check.py` never names an effect kind (the `EffectParams` rule); every new rule has a test that shows the message; a `Scene` with no room still works (it stays optional there).

**Never:** touch `kernel.py`, a `manifest.yaml`, tuning numbers, or any text or number in `content/library/v1`; weaken an assertion; hand-edit generated files; take #419's items 2-4 (they need UX and text IDs: the group's) or #288's picture-key check.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Typo'd flag in a room state | R-002 `requires: [owns_mopde]` | one error: `requires: 'owns_mopde' isn't a flag in lists.yaml`; no coverage errors | — |
| File in place of an optional folder | `library/v1/room` is a file | `library/v1/room: is a file; it must be a folder of <id>.yaml files` | the library doesn't load |
| File in place of a required folder | `library/v1/events` is a file | the same message, not «missing» | as above |
| Unlisted placeholder in a written-as-is text | room/expense/activity/open option text `{foo}` | only the «shown as written, so it can't use {foo}» error | — |
| Listed placeholder there | `{nickname}` | unchanged: one «shown as written» error | — |
| Alt closed inside a quote | `Hun sa: «Hei!»` + room alt | `Hun sa: «Hei!» <room alt>` | — |
| Alt with a quote and no closing mark | `Speilbildet smiler: «Kino»` | `… «Kino». <room alt>` (a full stop is right here) | — |
| Family help on an open option | `options/experience.yaml` `effects: [{kind: family_help, amount: 2500, months: 6}]` | `effects[0]: 'family_help' is answered by its own action ('ask_family') …` | the library doesn't load |
| Family help on a regular event | v1's E-004, the fixtures' E-090 | passes as before | — |

</intent-contract>

## Code Map

- `backend/app/shared/content/loader.py:313-315,366-369` -- room files read only when `room/` is a dir; `room_errors` fed from `_parsed` (schema pass), so a state that fails `check_item` still feeds it. `_item_files` (`:216`) says «missing» for a file in a folder's place. Same `is_dir()` pattern for `messages/`, `expenses/`, `options/`, `activities/`.
- `backend/app/shared/content/check.py:422` `_text_errors` -- reports an unlisted placeholder; the written-as-is kinds report every placeholder again: `_room_state_errors` `:856`, `_expense_errors` `:1136`, `_activity_errors` `:1184`, `_open_option_errors` `:1035` (effects loop `:1071` is where the own-action rule goes). `check_item` `:1343` calls both for each kind.
- `backend/app/shared/engine/content_model.py:1226` `EffectParams.own_action()`; `credit/engine/family.py:114` returns `ask_family`. Only `Option` (event) and `OpenOption` carry `effects`; messages and crisis events have none.
- `backend/app/shared/tests/engine_fixtures.py:1057-1169` -- `ROOM_LAYERS`, `ROOM_STATES`, `room_states()`.
- `backend/tests/test_content_check.py:433` -- the repo room test (reading `content/` is allowed here, AD-7); `backend/tests/test_content_loader.py:1299-1440` -- room tests with `errors_of(tree)`; open option tests in `test_content_check.py:593-790` (`_option_errors`, `open_options`), `FAMILY_HELP_KIND` in `tests/content_fixtures.py:236`.
- `frontend/src/shared/ui/Scene/Scene.tsx:98-105` `sceneAlt`; tests in `Scene.test.tsx`.
- `frontend/src/shared/ui/ResultView/ResultView.tsx:55`, `features/life/{AvatarScreen,GiftScreen,EventScreen}.tsx`, `features/credit/{CardWarning,CrisisStep,CrisisEnd}.tsx` -- `room?:`; the only route, `app/(start)/hjem/HjemStatus.tsx:320-360`, passes `view.room` to all seven.
- `frontend/e2e/room.spec.ts` -- `showRoom` swaps `body.state.room.layers`; RGB literals for `--sc-phone`, `--sc-phone-used`, `--sc-phone-used-shade` (`src/shared/styles/tokens.css:63-65`).
- `.docs/planning-artifacts/prds/prd-IBE160-G13-2026-10-22/addendum.md:248` -- «Open option schema»'s rule list; `ARCHITECTURE-SPINE.md:361` -- the effect handler row's `own_action` note.

## Tasks & Acceptance

**Execution:**
- `backend/app/shared/content/loader.py` -- `_item_files` says «is a file; it must be a folder of <id>.yaml files» for a non-dir that exists; the optional folders are read when they exist (not only when a dir); `room_errors` gets the states that passed `check_item` and runs only when all did -- slips 1 and 2.
- `backend/app/shared/content/check.py` -- `_text_errors(..., as_written=False)`: when true, skip the «isn't in lists.yaml» error, since the kind's own rule names every placeholder; `check_item` passes it for room, expense, activity and open option; `_open_option_errors` refuses an effect whose `own_action()` is set; docstring -- slip 3 and #419.1.
- `backend/tests/test_content_loader.py` -- tests for the typo'd flag, a file named `room` and `events`, and one error per unlisted placeholder in each written-as-is kind.
- `backend/tests/test_content_check.py` -- the three room copies agree (layers; id, version, layer, state, requires, blocks, picture); `family_help` on an open option fails, and v1/test-v1 still load.
- `frontend/src/shared/ui/Scene/Scene.tsx` + `Scene.test.tsx` -- `sceneAlt` treats `.!?…` followed by closing quotes or brackets as closed -- slip 4.
- the seven surfaces -- `room: X | null` (required); tests that leave it out pass `room={null}`.
- `frontend/e2e/room.spec.ts` -- swap `room.alt` with the layers and check the scene image's name ends with it; read the three colours from the tokens on the page.
- `frontend/src/features/year/YearEndScreen.tsx` + `HjemStatus.tsx` -- (added in review) the year end drew no room at all; it gets the same required `room` prop and the route passes `view.room`.
- PRD addendum «Open option schema» and the spine's effect handler row -- note the new rule.

**Acceptance Criteria:**
- Given the repo's content, when `content check` runs, then it passes with the same gates and warnings as at `ea9c1784`.
- Given v1's room changes in a non-text field, when pytest runs, then the room copy test fails naming the copy that differs.
- Given a surface that renders a scene from the view, when it is used without `room`, then `tsc` fails.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 30 findings — high 0, medium 6, low 18, false 6, maybe-false 0 (the intent audit's 7 descriptive points are counted as findings)
- findings:
  - Edge case hunter:
    - `[medium]` `[patch]` a file in place of `messages/` (or `activities/`, `options/`) still ran the folder's library rule on an empty set: every bank message reported missing — `loader.py` runs each folder's library rule only when the folder isn't a file (`messages_read` also gates `invitation_errors`).
    - `[low]` `[patch]` the file-in-place test asserted membership only — now the whole error list, for `events`, `messages`, `activities`, `expenses` and `options`.
    - `[low]` `[reject]` one failing room state hides coverage gaps in every other layer — by design: fix the state's own error first, the coverage shows on the next run; a per-layer split adds branches for a rare case.
    - `[false]` `[reject]` a dangling symlink in a folder's place is skipped — content is plain files in git; no symlinks exist or are supported.
    - `[low]` `[patch]` `›` and a straight `'` closer weren't in `SENTENCE_END` — added, with tests; trailing whitespace can't occur (the engine's texts are checked).
    - `[low]` `[patch]` an empty server alt makes the e2e's first `endsWith` vacuous — asserts it is non-empty first.
    - `[low]` `[patch]` equal tokens would make the used-phone check vacuous — asserts the used colour and shade differ from the whole phone's.
    - `[low]` `[reject]` the copy test fails on a reorder of `requires`/`blocks` — a reorder is a real content difference (it changes the fingerprint), and keeping the copies in the same order is cheap.
    - `[medium]` `[patch]` `YearEndScreen` renders the scene with no room (claim against the AC) — it gets the required `room` prop and `HjemStatus` passes `view.room`; Vitest checks the room's alt follows the scene's; `year-end.spec.ts` passes in Chromium.
    - `[low]` `[patch]` the copy test named only the first copy that differs — it now asserts a dict of the differing copies, so both are named.
  - Verification gap (no gaps; other findings):
    - `[low]` `[patch]` the copy test's docstring said Vitest's fixtures come from `room_states()` — corrected: they are dumped from the seed users, who play test-v1.
    - `[medium]` `[patch]` same root cause as the edge hunter's `messages/` cascade (shared route).
  - Blind hunter:
    - `[medium]` `[patch]` `YearEndScreen` drops the room — same as above. Making `Scene.room` itself required was rejected: the start page has no life and no room, and every surface that reads the view now passes it.
    - `[medium]` `[patch]` file in place of `messages/` cascades — same as above.
    - `[low]` `[patch]` the file-in-place test is too weak — same as above.
    - `[low]` `[patch]` `as_written` relied on hand-listed fields in the kinds' own rules — room, expense and activity now iterate `game_texts(item)`, as the open option did, so a new text field can't slip past.
    - `[low]` `[patch]` the e2e no longer proves the used phone is grey — same as the edge hunter's token row.
    - `[low]` `[patch]` the empty-alt vacuous match — same as above. Checking the scene alt's position too was rejected: `sceneAlt` is unit-tested.
    - `[low]` `[patch]` the docstring names the wrong source of Vitest's fixtures — same as above; the dumped `views/*.json` are generated (`dump-view-fixtures`), not a hand-kept copy, so no test is added for them.
    - `[false]` `[reject]` Story 7.4's own spec still lists the deferred item — a done spec is history; the trail is #419 («Delvis #419 (punkt 1)» in the PR), the PRD addendum and the spine. The new spec is committed with the code.
    - `[low]` `[patch]` the spine row said «crisis events have no effects» beside «crisis options» — reworded: no content message or crisis event names an effect; a crisis's options are the engine's own.
    - `[low]` `[patch]` the `resolved:` lines named a branch — they cite `spec-fiks-rom-og-sjekk.md`.
    - `[low]` `[patch]` `SENTENCE_END` cases cover part of the regex — added `…`, a nested `.»)` and a straight-quote case.
  - Intent alignment (descriptive):
    - `[medium]` `[patch]` C3: a surface rendering `Scene` from the view without a room (YearEndScreen) — same as above.
    - `[false]` `[reject]` B2: the e2e's alt strings are its own, not the server's — the e2e checks that the page names the image with the alt it receives (the gap #289 named); that the server's alt matches the layers is the backend's (`belongings` view tests) and is also checked here against the server's own alt before the swap.
    - `[false]` `[reject]` no Playwright run recorded — it ran: `room.spec.ts` 6/6 (three browsers, twice) and again after the patches 3/3, plus `year-end.spec.ts` in Chromium, on compose project `rom923` (taken down with `down -v`); the spec's Verification now lists it.
    - `[false]` `[reject]` messages and crisis events are protected by schema shape, not by the check — they have no `effects` field, so there is nothing to check; a field added later would be typed through `typed_effects` and would need its own rule then.
    - `[low]` `[reject]` the placeholder fix is broader than the room — the same double error in four kinds with one cause; recorded in Design Notes.
    - `[false]` `[reject]` the punctuation fix narrows #289's wording — a full stop after «Kino» is correct Norwegian; recorded in Design Notes.
    - `[low]` `[patch]` deferred-work called the room-prop item resolved while `YearEndScreen` drew none — now also resolved; the note says `Scene` stays optional for the start page.

## Design Notes

- **The full stop after » or ).** A full stop after a closing guillemet or bracket is right Norwegian when the quote holds no sentence end («Speilbildet smiler: «Kino».»), so the slip is only an alt whose sentence punctuation sits inside the closing mark («… «Hei!»» became «… «Hei!».»). The regex is `[.!?…]["»”’)\]]*$`.
- **Why all four written-as-is kinds, not only the room.** The double error comes from one shape (`_text_errors` plus the kind's own placeholder rule), and expense, activity and open option have it too; one keyword closes it for all.
- **Why `own_action()`, not the kind name.** The check never names a kind (`EffectParams`' docstring); any later effect with an own action is refused on an open option the same way, which matches `take_option`'s refusal.
- **Non-text fields only** in the room copy test: the texts are NFR-8-approved content in v1 and test wording elsewhere; the drawing and the coverage come from the non-text fields.
- **Eight surfaces, not four.** The deferred item names four; CardWarning, CrisisStep and CrisisEnd came later with the same optional prop and the same route, so the same risk, and the review found YearEndScreen drawing no room at all.

## Verification

**Commands:**
- `cd backend && uv run pytest tests/test_content_check.py tests/test_content_loader.py tests/test_family_help.py app/shared/tests -q` -- expected: pass
- `cd backend && uv run python -m app.cli content check` -- expected: 0 schema errors, 0 failed gates, 12 warnings, as before
- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run lint-imports` -- expected: clean
- `cd frontend && npx vitest run src/shared/ui/Scene src/shared/ui/ResultView src/features/life src/features/credit && npm run typecheck && npm run lint` -- expected: pass
- `cd frontend && E2E_BASE_URL=http://localhost:<port> npx playwright test e2e/room.spec.ts` against an own compose project -- expected: pass in all three browsers

## Auto Run Result

Status: done

- **Summary:** #289: a repo test compares the room's three hand-kept copies; `room.spec.ts` swaps the alt with the layers and reads the token colours; `room` is a required `X | null` prop on eight surfaces (the year end now shows the room too); the loader runs a folder's library rule only on items that passed their own check and never on a file in the folder's place, which it names; the written-as-is kinds name an unlisted placeholder once; `sceneAlt` adds no full stop after a closing mark with a sentence end inside it. #419 item 1: the content check refuses an open option effect answered by its own action (`family_help`), through `EffectParams.own_action()`.
- **Files:** `backend/app/shared/content/{loader,check}.py`; `backend/tests/test_content_{loader,check}.py`; `frontend/src/shared/ui/Scene/Scene.tsx` (+test); `ResultView`, `AvatarScreen`, `GiftScreen`, `EventScreen`, `CardWarning`, `CrisisStep`, `CrisisEnd`, `YearEndScreen` (+tests); `HjemStatus.tsx`; `frontend/e2e/room.spec.ts`; PRD addendum «Open option schema», the spine's effect handler row, `deferred-work.md`.
- **Review:** 30 findings; patched: 6 medium rows (two root causes: the folder cascade and the year end) and 15 low; 0 deferred; rejected: 6 false and 3 low, each with its reason in the triage log.
- **Follow-up review:** recommended (`true`): two medium entries were patched; the unverified risk is the year end's mirror with the room's layers, seen only in Vitest and one Chromium e2e run, not looked at by a person.
- **Verification:** pytest `test_content_check.py` + `test_content_loader.py` 329 passed (`test_missing_id_in_a_request_is_internal_error_with_one_log_line` needs `DATABASE_URL`, errors the same on `main`); the wider run (credit, belongings, shared tests, family help) 1510 passed before the review patches; `content check` before and after: identical output, 0 schema errors, 0 failed gates, 12 warnings; ruff, ruff format, lint-imports (5 kept); Vitest 1077 passed; typecheck and lint clean; Playwright `room.spec.ts` in Chromium, WebKit and Firefox, `year-end.spec.ts` in Chromium, against compose project `rom923` (down with `-v`). The new backend tests fail on the baseline code (checked with the old `loader.py` and `check.py`).
- **Residual risks:** `Scene` keeps `room` optional, so a new surface that renders `Scene` directly without going through a wrapper is not caught by the type check.

