---
title: 'Story 8.6: Play the events of year 1 (age 15)'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_revision: 'e973951d9725c60fa792aebc34c94d65fcab468a'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/planning-artifacts/prds/prd-IBE160-G13-2026-10-22/addendum.md'
warnings: [oversized]
deferred:
  - summary: >-
      E-004 «Skjermen sprakk» sets no phone flag, so «Leve med sprekkene» shows the marker «Sprukket» while the room says «Mobilen er hel.».
    evidence: |-
      Pre-existing (Story 8.1 note). E-004 belongs to another story and the caller's rule forbids changing other stories' events; E-200/E-201 now set the phone flags. Fix: add `flag_set phone_cracked` to E-004's second option (version 2) in a story that owns it.
    location: >-
      content/library/v1/events/E-004.yaml:31
    severity: low
---

<intent-contract>

## Intent

**Problem:** Year 1 (months 1-12, age 15) has only 7 regular, flag-free, non-follow-up events that cover it (FR-17 wants 8), v1 has 1 boomerang pair (FR-17 wants 8, #386), only about a third of the events before 18 have two free options (FR-17 wants half), and nothing sets the room's phone flags `phone_cracked`/`phone_used`. The room also shows a layer's `changed` text whenever an effect names one of its flags, even when the layer's state didn't change, and two changes to one layer in a month both show the latest state (Story 8.1 note, PR #283 review).

**Approach:** Write 9 draft events for age 15 in `content/library/v1/events/` (6 regular flag-free ones, three of them boomerang openers, and their 3 follow-ups), each with at least two free options, two of them setting the phone flags. Store the playthrough's flags from before the choice on each result entry (`flags_before`, STATE_SCHEMA 2 → 3 with an upgrade step, AD-5), and let the room show a layer as changed only when its state before the result differs from its state after it.

Cites: FR-17, FR-19, FR-34 (room), FR-58 (content check); NFR-2, NFR-4, NFR-8; AD-5, AD-6, AD-7, AD-13, AD-16, AD-21; UX-DR7 (the scene's alt says what changed).

## Boundaries & Constraints

**Always:** Content ids only from #294's 8.6 row: E-200–E-239 (used E-200–E-208), M-200–M-219, A-100–A-119, U-100–U-119, T-840–T-849 (none of these four used). Every text is a draft (NFR-8): plain Norwegian, options as actions, nothing scolds, no tobacco/alcohol, no brand, no year, month name or typed amount. Each event has LK20 codes from `lists.yaml`, a teaching point, `source` params whose values equal every amount, and every follow-up's age covers every month its opener can make it due. New figures sit next to related keys in `figures.yaml` with source, date and status, and get a typed field in `ConfigFigures`. New content flags go in their own `# Story 8.6` block in `lists.yaml`. Generated files (`state_schema.json`) only by their generator.

**Never:** Touch `kernel.py`, the `credit` slice, `explain`, year-4 content, other stories' events (E-004 included), or `content/library/test-v1`. No crisis events (Story 7.7 isn't merged; noted for 8.10). No new invitation activities or messages (year 1 already has 12 invitations, minimum 6). No e2e file (see Design Notes).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Crack | Whole phone; E-200 «Leve med sprekken» (`flag_set phone_cracked`) | Room phone `cracked`; result line «Mobilen er sprukket nå.» | — |
| No-op | `phone_used` set (used wins); a result sets `phone_cracked` | Phone stays `used`; result says «Rommet er likt.» | — |
| Two changes in a month | Result 1 cracks, result 2 swaps to used | Result 1 shows «Mobilen er sprukket nå.», result 2 «Nå har du en brukt, grå mobil.» | — |
| Legacy entry | Entry with `flags_before: null` (stored before schema 3, or a `credit` family-help result) | Behaves as before: changed when an effect names a layer flag | — |
| Upgrade | Schema-2 document with result entries | Loads as schema 3, each entry `flags_before: null`; input dict untouched | Newer schema still refused |
| Follow-up | E-200 cracked → E-201 in 2-9 months | E-201 options: repair (clears), take mum's old phone (clears cracked, sets used), live with it | Dropped if the flag was cleared |

</intent-contract>

## Code Map

- `backend/app/shared/engine/results.py` -- `ResultEntry`/`append_result`: add `flags_before: list[str] | None = None` and a keyword arg.
- `backend/app/shared/engine/state.py` -- `STATE_SCHEMA`, `UPGRADES`, docstring list of steps: add `_upgrade_2_to_3`.
- `backend/app/features/life/engine/event.py`, `gift.py` -- the two `life` callers of `append_result`; pass `event_flags_set(ctx.facts)` (facts are merged before the action, `pipeline.py:95`). `credit/engine/family.py` stays untouched (entries `null`).
- `backend/app/features/belongings/engine/view.py` -- `build_room`, `changed_layers`, `current_states`: compare before/after per entry; update the «Known limits» docstring.
- `backend/app/features/belongings/tests/test_room.py` (`_with_result` helper), `backend/tests/test_room.py` (real kernel, fixtures' E-008), `backend/app/shared/tests/test_engine.py:313-345` (upgrade test, `STATE_SCHEMA == 2`), `backend/tests/test_game_api.py:196,1208,1367` (row `state_schema == 2`), `backend/tests/test_kernel.py` (golden `state_schema.json`, `python -m tests.test_kernel` regenerates).
- `backend/app/seeded_runs.py:354` `_event_option` -- random/first/last policies may pick E-004's family option (view `action: "ask_family"`, `life/engine/view.py:175`), which `event_choice` refuses; 6 of the 36 runs stop on main.
- `backend/app/shared/engine/content_model.py:~397` `ConfigFigures` -- one typed field per new figure.
- `content/config/v1/figures.yaml` (prices block ~l.566), `content/library/v1/lists.yaml` (flags block), `content/library/v1/events/E-001..E-010.yaml` (style to follow).
- `backend/app/shared/content/check.py` (`_amount_errors`, `_boomerang_errors`, `_follow_up_reach_errors`, `_text_errors`) and `check_runner.py:266` (year gate counts non-follow-ups without `requires_flags`).

## Tasks & Acceptance

**Execution:**
- `content/library/v1/events/E-200..E-208.yaml` -- write the events in Design Notes -- FR-17/FR-19 year-1 content.
- `content/library/v1/lists.yaml` -- a `# Story 8.6` block with the flags `free_trial_running`, `console_for_sale` -- the pairs' content flags (the phone pair uses `phone_cracked`).
- `content/config/v1/figures.yaml` + `content_model.py` -- `price_game_currency` (100), `pay_babysitting_evening` (300), `price_used_console_bid` (1000), `price_dugnad_buyout` (500) -- amounts trace to figures (AD-7).
- `results.py`, `state.py`, `life/engine/event.py`, `life/engine/gift.py` -- store `flags_before`; schema 3 upgrade -- AD-5.
- `belongings/engine/view.py` -- before/after comparison -- Story 8.1 note.
- `seeded_runs.py` -- skip options with an own action in `_event_option`; test in `tests/test_seeded_runs.py` -- the run gates must measure the content.
- Tests listed in the Code Map -- the matrix rows; regenerate `tests/state_schema.json`.
- `.docs/planning-artifacts/epics.md` (8.6 «As built»), `sprint-status.yaml` (8.6 line only) -- trace.

**Acceptance Criteria:**
- Given `python -m app.cli content check`, when it runs, then 0 schema errors, `events at age 15` ≥ 8 (expected 13), `boomerang pairs` 4, and the NOK 0 free-option share before 18 is at least half.
- Given the v1 library, when an event before 18 from this story is read, then it has at least two options with no cost and every option a wellbeing effect.
- Given the room tests and the upgrade test, when pytest runs, then every matrix row passes.

## Spec Change Log

- 2026-12-11, after /code-review of PR #448 (high): the Never line's «other stories' events (E-004 included)» is overridden by the main session's decision: E-004 is v1 baseline content from Epic 2, which the story's Note points at, not an event of the parallel package. Amended: choice 1 (Design Notes); E-004 and E-200 block `phone_cracked`, E-004's «Leve med sprekkene» sets it. Avoids: a 2 500 kr repair that leaves the room cracked, and E-201 following a repaired crack. KEEP: the rule still holds for every other story's event; no follow-up blocks its opener's flag.

## Review Triage Log

### 2026-12-11 — Review pass
- verdicts: 26 findings — high 0, medium 0, low 18, false 8, maybe-false 0
- findings:
  - intent-alignment:
    - `[low]` `[patch]` The FR-17 «half have two free options» criterion is reported as not met (36 %) — the story criterion is a library property and holds (12 of 19 regular events before 18, recounted); the 36 % is the check's report over one NOK 0 run. Rewrote the epics «As built» to say both.
    - `[false]` `[reject]` No test runs v1's E-200/E-201 through the room — tests may not load a play library (AD-7); the room logic is event-agnostic and tested on the fixtures' phone events, and the content check validates the v1 events.
    - `[false]` `[reject]` The spec and `state_schema.json` are missing from the diff — by design: the spec is the claims file and the schema file is generated; both are committed with the code.
    - `[low]` `[defer]` E-004 still sets no phone flag — pre-existing, another story's event; deferred (frontmatter).
    - `[low]` `[reject]` `belongings/engine/view.py` renames `changed_layers` instead of being purely additive — no other caller in the repo; Story 8.5's car licence adds room states, not this loop; not worth the churn.
    - `[low]` `[patch]` No tips written and the note doesn't say so — tips are Extension (FR-19) and the criterion is conditional; the rewritten «As built» states it.
  - blind hunter:
    - `[false]` `[reject]` «After» is inferred, so a `take_option` between results that changes a layer the result named breaks it — unreachable: results name only the phone layer (content flags), and every non-result action (`take_option`, buy/sell/gift moped) changes only derived flags; a derived-flag layer is named only by a typed belonging effect, which today only `take_option` applies (no result).
    - `[low]` `[patch]` `test_after_skips_a_later_entry_that_recorded_no_flags` can't catch the skip branch — rewritten with a recorded entry after the `None` one and the flags now different.
    - `[low]` `[patch]` `test_a_layer_no_effect_names_never_counts_even_if_its_state_differs` only reached the early return — now a phone-cracking result while the moped changed without a result; only the phone is reported.
    - `[low]` `[patch]` E-203's age (to 16y5m) drops it when pushed out past month 18, and the follow-up comments gave wrong due ranges — widened to 16y11m; comments now 7-19, 6-13, 6-16.
    - `[low]` `[patch]` Same as the intent-alignment FR-17 row (the note calls the criterion unmet) — fixed by the same rewrite.
    - `[low]` `[patch]` The «As built» note skips the invitations and tips criteria — rewritten note states 12 invitations (none added) and no tips.
    - `[low]` `[patch]` E-203, E-204, E-208 each had one free option that dominated another on stress and social — wellbeing numbers adjusted to trade-offs.
    - `[low]` `[patch]` E-206 says «lørdag ettermiddag» but the figure is an evening — text now «lørdag kveld».
    - `[low]` `[patch]` The STATE_SCHEMA step makes the deploy forward-only and nothing says so — the «As built» note states it (spine rollback rule).
    - `[low]` `[patch]` `_event_option`'s stop message says «locked» also for own-action options — reworded.
    - `[false]` `[reject]` Files missing from the diff — same refutation as the intent-alignment row.
    - `[low]` `[patch]` The «As built» note is one long paragraph and «flag-free» is confusing — split into content / engine change / open points; «need no flags».
  - verification gap:
    - `[low]` `[patch]` No test pins a legacy entry's «after» when a recorded entry follows — added `test_a_legacy_entry_shows_its_state_after_from_the_next_recorded_entry`.
  - edge-case hunter:
    - `[false]` `[reject]` `credit`'s family help stores no `flags_before`, so a preceding entry could be credited with its flag change — a family-help option's only effect is `family_help` (money), which changes no flag; `credit` is out of bounds anyway.
    - `[false]` `[reject]` A `take_option` after a result changes a layer it named — same refutation as the blind-hunter «after is inferred» row.
    - `[low]` `[patch]` A dropped follow-up leaves `free_trial_running`/`console_for_sale` set forever — same root as E-203's narrow age; widening E-203 (E-201/E-205 already to 16y11m) means a pushed-out follow-up still fits; nothing else reads those flags.
    - `[false]` `[reject]` E-002's and E-203's subscriptions can both run — two different services, realistic, and E-002's own teaching point is that small subscriptions add up.
    - `[low]` `[patch]` Misleading stop message — same as the blind-hunter row.
    - `[low]` `[patch]` The skip branch of `flags_after` is never exercised — same as the blind-hunter test row.
    - `[false]` `[reject]` The spec's AC (NOK 0 share ≥ half) reads as met when it isn't — its fix is an edit of this spec; the story criterion itself is met (12 of 19) and the 36 % is recorded below.

### 2026-12-11 — /code-review of PR #448
- verdicts: 1 finding — high 1
- findings:
  - `[high]` `[patch]` E-004 (age 15-19, no blocks) can be drawn after E-200 set `phone_cracked`; its repair costs 2 500 kr but clears no flag, so the room stays cracked, and E-201 later follows a crack just repaired — fixed: E-004 version 2 with `blocks_flags: [phone_cracked]` and `flag_set phone_cracked` on «Leve med sprekkene»; E-200 also blocks `phone_cracked`. Resolves the deferred E-004 item and #445. Content check unchanged (age 15: 13 events, 4 pairs, 0 errors); targeted tests green.

## Design Notes

Events (all `type: regular`, drafts; age 15y0m-15y11m unless noted):
- E-200 «Tråkket på mobilen» (opener `cracked_phone`, delay 3-9; `unexpected_expenses`; SAF01-05): repair (−`price_phone_screen`), live with the crack (`flag_set phone_cracked`), use the old phone from the drawer (`flag_set phone_used`).
- E-201 «Sprekken vokser» (follow-up, requires `phone_cracked`, 15y3m-16y11m; `unexpected_expenses, family_help`): repair (−2 500, clear), take mum's old phone (clear cracked, set used), live with it.
- E-202 «Gratis prøvemåned» (opener `free_trial`, delay 2-3; `fixed_costs`; MAT01-06): start it (`flag_set free_trial_running`), start and cancel at once, skip.
- E-203 «Prøvemåneden er over» (follow-up, 15y3m-16y11m, widened in review so a pushed-out follow-up still fits): keep it (`monthly_cost` `price_video_streaming`), cancel, cancel and watch at a friend's — each clears the flag.
- E-204 «Gammel spillkonsoll» (opener `old_console`, delay 2-6; `everyday_spending`; MAT01-06): put it up for sale (`flag_set console_for_sale`), give it to a younger cousin, keep it.
- E-205 «Bud på konsollen» (follow-up, 15y3m-16y11m): sell for the bid (+`price_used_console_bid`), say no and take the ad down — both clear the flag.
- E-206 «Barnevakt for naboen» (`wages_and_hours`; SAF01-05): say yes (+`pay_babysitting_evening`), say no (plans with friends).
- E-207 «Dugnad for klasseturen» (`everyday_spending`; SAF01-05): sell to the neighbours, sell only to family, pay instead (−`price_dugnad_buyout`).
- E-208 «Skins i spillet» (`everyday_spending`; SAF01-05): buy the smallest currency pack (−`price_game_currency`), play with what you have, earn free currency.

Choices made unattended (and why):
1. E-200/E-201 set the phone flags. E-004 was first left alone (the rule: don't change other stories' events), but /code-review of PR #448 showed it could be drawn after E-200 cracked the phone and charge a repair that left the room cracked (and E-201 then followed a repaired crack). The main session decided E-004 is Epic 2 baseline content the story's own Note points at, so it is fixed here (#445): E-004 (version 2) gets `blocks_flags: [phone_cracked]` and «Leve med sprekkene» sets `phone_cracked`; E-200 also blocks `phone_cracked`, so neither phone event charges a repair for a crack the room keeps. E-201 requires the flag and blocks nothing, so no follow-up is blocked by its opener's flag.
2. The STATE_SCHEMA bump is kept although a defaulted field needs none (`test_kernel.py`): the story and its note ask for it, and `null` documents "not recorded" explicitly. No branch on origin has schema 3 (checked 2026-12-11).
3. «After» for a result is the next recorded entry's `flags_before`, else the current flags; a layer counts only if one of the result's own effects names its flags AND its state differs — so a moped bought between results (no result) is never credited to an event.
4. No new invitations: year 1 has 12 (min 6). No texts or messages: nothing needs them.
5. `seeded_runs._event_option` skips options answered by their own action (asking family): the runs' policies are `event_choice` policies, and the refusal stopped 6 runs, so the year-1 gates weren't measured.
6. New prices: babysitting and console from web sources read 2026-12-11 (`partly_sourced`), game currency `partly_sourced`, dugnad buyout an `assumption` for the content lead (#249 left price policy open).
7. No e2e: content plus engine view logic, both covered by backend tests; the frontend renders the room unchanged.
8. No crisis events: Story 7.7 isn't merged — for Story 8.10.

## Verification

**Commands:**
- `cd backend && APP_ENV=ci uv run python -m app.cli content check` -- expected: passes, gates above.
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode_d2 uv run pytest app/features/belongings tests/test_room.py app/shared/tests/test_engine.py tests/test_kernel.py tests/test_content_check.py tests/test_seeded_runs.py tests/test_game_api.py tests/test_seed.py tests/test_savings_cover.py -q` -- expected: green.
- `uv run ruff check app tests && uv run mypy app` -- expected: clean.

## Auto Run Result

**Summary:** 9 draft events for age 15 (E-200–E-208: 6 regular events that need no flags, three of them boomerang openers, and their 3 follow-ups); E-200/E-201 set and clear `phone_cracked`/`phone_used`. Each result entry stores `flags_before` (STATE_SCHEMA 3, upgrade 2→3 sets `null`), and the room shows a layer as changed only when a result's own effect names it and its state before differs from its state after. The seeded runs' event policies skip own-action options (asking family), which had stopped 6 of 36 runs.

**Year 1 before → after:** regular, flag-free, non-follow-up events covering age 15: 7 → 13; invitations covering age 15: 12 → 12; boomerang pairs (library): 1 → 4 (3 for year 1); events before 18 with two free options: 3 of 10 → 12 of 19.

**Files:** `content/library/v1/events/E-200..E-208.yaml` (events); `content/library/v1/lists.yaml` (flags `free_trial_running`, `console_for_sale`); `content/config/v1/figures.yaml` and `content/config/test-v1/figures.yaml` (4 figures; test-v1 config because every `ConfigFigures` field is required, library test-v1 untouched); `backend/app/shared/engine/content_model.py` (their fields); `results.py`, `state.py` (flags_before, schema 3); `life/engine/event.py`, `gift.py` (record it); `belongings/engine/view.py` (before/after); `seeded_runs.py` (own-action options); tests in `belongings/tests/test_room.py`, `tests/test_room.py`, `shared/tests/test_engine.py`, `tests/test_game_api.py`, `tests/test_seeded_runs.py`; `tests/state_schema.json` (regenerated); `epics.md` (8.6 «As built»); `sprint-status.yaml` (8.6: review).

**Review:** 26 findings: 16 low patched (as 9 fixes), 1 low deferred (E-004), 1 low rejected (the `view.py` rename), 8 false rejected (one of them a spec edit); see the triage log. Patched by verdict: high 0, medium 0, low 16. Follow-up review: false (no high or medium patched).

**Verification:** `content check` passes (0 schema errors, 0 failed gates; age 15: 13 events, 12 invitations; 4 pairs; report: NOK 0 run free-option share 4 of 11, 36 %). Targeted pytest (belongings, room, engine, kernel, content check, seeded runs, game API, seed, savings cover, loader, replay): 794 passed. `ruff check`, `ruff format --check`: clean. The implementation subagent also ran the whole backend suite once (3,580 passed) against `lifemode_d2_test*`. No e2e (none written).

**Residual risks:** the spec's own AC on the NOK 0 report (≥ half) is not met (36 %): that run meets mostly the older single-free-option events; Stories 8.7/8.8 should add two-free-option events at 16-17. The schema step makes the deploy forward-only. Prices `price_dugnad_buyout` (assumption) and the three `partly_sourced` figures need the content lead. All texts are drafts (NFR-8). No crisis events (Story 8.10, after 7.7).
