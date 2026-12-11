---
title: 'Story 8.8: Play the events of year 3 (age 17)'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_revision: 'a7966c59c464fab41b1eab307f42220332123762'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/planning-artifacts/prds/prd-IBE160-G13-2026-10-22/addendum.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** Year 3 (months 25-36, age 17) is covered only by the starter events written for every age: 9 regular, flag-free, non-follow-up events and none written for 17-year-olds. The content check reports «drawn events left at 17: 0», no event before 18 uses wages, tax, saving or the moped (`mechanisms_around_18`), the library has too few boomerang pairs (#386), and too few events before 18 have two free options (#446).

**Approach:** Write 11 draft events for age 17 in `content/library/v1/events/` (E-280-E-290): 7 regular flag-free ones, two of them boomerang openers, their 2 follow-ups, and 2 that need a derived flag (`has_job`, `owns_moped`). Every one has at least two free options. Four new prices go into config v1 and test-v1 with source and date (AD-7), and a story test pins the acceptance criteria.

Cites: FR-17, FR-19 (tips, Extension), FR-58 (content check); NFR-7 (sourced figures), NFR-8 (texts); AD-6, AD-7, AD-13, AD-16, AD-21. No UX-DR: no screen changes.

## Boundaries & Constraints

**Always:** Content ids only from #294's 8.8 row: T-860-T-869, E-280-E-319 (used E-280-E-290), M-240-M-259, A-140-A-159, U-140-U-159 (none of these four used). Every text is a draft (NFR-8): plain Norwegian, options as actions, nothing scolds, no tobacco or alcohol, no brand, no year, month name or typed amount. Each event has LK20 codes from `lists.yaml`, a teaching point, `source` params whose values equal every amount, and each follow-up's age covers every month its opener can make it due. In each opener the flag-setting option is free and comes first, so the seeded reference runs meet the follow-up (8.9's pattern). New figures sit next to related keys in both configs with source, date and status, and get a typed field in `ConfigFigures`. New content flags go in their own `# Story 8.8` block in `lists.yaml`.

**Never:** Touch `kernel.py`, the `credit` slice, `explain`, the `belongings` slice code, year-4 content, other stories' events, or `content/library/test-v1`. No crisis events (Story 7.7 isn't merged; noted for 8.10). No car events (the car licence comes in month 37). No new invitations, offer messages, texts or unlock rows (year 3 already has 13 invitations, minimum 6). No e2e file. No new effect kinds or engine code.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Pair met | E-280 «Si ja og sette av datoen» (sets `amusement_park_planned`) in month 25 or 28 | E-281 arrives 3-6 months later (months 28, 31 or 34) | Dropped if pushed past 18y3m (check NOTE) |
| Pair, free way out | E-281 «Foreslå en gratis badetur i stedet» | Flag cleared, no money | — |
| Money in | E-288 «Ta imot pengene» | +`pay_chores_deal`, flag `chores_deal_running` cleared | — |
| Flagged | No job / no moped | E-289 / E-290 never drawn | — |

</intent-contract>

## Code Map

- `content/library/v1/events/E-001..E-010.yaml` -- the starter events; 9 of them cover age 17. Style to follow, never edit.
- `origin/story/8.6-hendelser-aar-1` (E-200-E-208) and `origin/main` (Story 8.9, E-320-E-335) -- sibling stories' patterns; themes not to repeat (8.6: phone crack, free trial, old console, babysitting, dugnad, game skins; 8.7 (E-240-E-247): ticket scam from a stranger, saving for a new phone, Amir's birthday at 16, selling clothes, an influencer's discount code, a cash job without contract; 8.9: skattekort, pay later, data plan, selling, cabin trip, driving lesson, Amir's birthday, russedress).
- `backend/app/shared/engine/content_model.py:396-422` `ConfigFigures` price fields; `:527-528` family figures -- add typed fields.
- `content/config/v1/figures.yaml` and `content/config/test-v1/figures.yaml` -- prices block (`price_canteen_lunch` ~l.580, `price_cabin_trip` ~l.710), family block (`family_loan_months` ~l.500).
- `content/library/v1/lists.yaml` flags block -- add `# Story 8.8` block after the phone flags.
- `backend/app/shared/content/check.py` `_effect_rule_errors`, `_amount_errors`, `_boomerang_errors`, `_follow_up_reach_errors`, `_text_errors` -- the rules the events must pass.
- `backend/app/shared/content/check_runner.py:262` `_drawable_in_year` -- what the year gate counts.
- `backend/app/features/life/engine/effects.py` -- the event effect kinds: `money`, `monthly_cost`, `flag_set`, `flag_clear` (plus `extra_shifts`, `family_help`, unused here).
- `origin/main:backend/tests/test_year_4_content.py` -- the story-test pattern to copy as `test_year_3_content.py`.
- `backend/app/shared/tests/engine_fixtures.py` -- figures not listed take a default; no change needed.

## Tasks & Acceptance

**Execution:**
- `content/library/v1/events/E-280..E-290.yaml` -- write the events in Design Notes -- FR-17/FR-19 year-3 content.
- `content/library/v1/lists.yaml` -- `# Story 8.8` block with `amusement_park_planned`, `chores_deal_running` -- the pairs' flags.
- `content/config/v1/figures.yaml`, `content/config/test-v1/figures.yaml`, `content_model.py` -- `price_graphing_calculator` (1 500, after `price_canteen_lunch`), `price_amusement_park_online` (409) and `price_amusement_park_gate` (619, after `price_cabin_trip`), `pay_chores_deal` (500, after `family_loan_months`) -- amounts trace to figures (AD-7, NFR-7).
- `backend/tests/test_year_3_content.py` -- pin: ≥6 own events counted at 17 (the year has ≥8), a free option and LK20 on each, ≥2 free options on each, both pairs met by the reference runs' option with a free way out, the story's events give `saving_and_bsu`, `wages_and_hours`, `tax` and `moped_and_licences` an event before 18.
- `.docs/planning-artifacts/epics.md` (8.8 «As built»), `.docs/implementation-artifacts/sprint-status.yaml` (8.8 line only: review) -- trace.

**Acceptance Criteria:**
- Given `python -m app.cli content check`, when it runs, then 0 schema errors, `events at age 17` ≥ 8 (expected 15), `boomerang pairs` 3 on this branch, and no new ERROR.
- Given the v1 library, when an event from this story is read, then it has at least two options with no cost and every option a wellbeing effect.
- Given `pytest tests/test_year_3_content.py tests/test_content_check.py tests/test_content_loader.py tests/test_seeded_runs.py tests/test_seed.py`, when it runs, then all pass.

## Spec Change Log

### 2026-12-11 — review pass (no loopback)
- Trigger: the review found E-281 and E-288 could be due in month 28 and take E-289's only month, and E-281 could land in April before the park opens.
- Amended (outside the intent contract): Design Notes and choice 2 — E-280 delay 4-6, E-287 delay 4-5, E-281 age 17y6m-17y11m (taken in months 31/34). The I/O matrix's «Pair met» row (inside the intent contract, not edited) still says months 28/31/34 and «past 18y3m»: it is superseded by this entry; the story test pins [31, 34].
- KEEP: openers set their flag from the first free option; ≥2 free options per event; figures next to related keys.

## Review Triage Log

### 2026-12-11 — Review pass
- verdicts: 36 findings — high 0, medium 3, low 28, false 5, maybe-false 0
- findings:
  - intent-alignment:
    - `[low]` `[reject]` Only 6 of the story's own events count at 17, not 8 — the AC counts the year's events in the library («have an age range that covers the year»), as the gate does; 8.6 read it the same way (6 own); the year has 15.
    - `[false]` `[reject]` No invitations added — the AC is met: 13 invitations cover 17 (minimum 6).
    - `[low]` `[reject]` The «half have two free options» ratio isn't gated library-wide — by design the content check reports it (55 % after review); every event of this story has two.
    - `[false]` `[reject]` LK20 validity date unchecked — `lists.yaml` lists only codes valid from 1 August 2026 and `check.py` rejects any other.
    - `[low]` `[reject]` Tests don't touch runtime; the reference policy is a copy — the content check plays 42 seeded runs on every PR; the copy is 8.9's merged pattern.
    - `[low]` `[patch]` E-289/E-290 reachability not shown — added `test_the_flagged_events_can_be_drawn_and_month_28_stays_free`.
    - `[low]` `[patch]` Follow-up ages reach past 17 — E-281 narrowed to 17y6m-17y11m; E-288 keeps 18y11m (a payment that may come at 18).
    - `[false]` `[reject]` Tips and language untested — the AC hands them to PR review («each event is approved by PR review»); all are drafts.
    - `[low]` `[reject]` E-282's tip and E-290's teaching point need editorial judgment — both general statements, no personal advice; drafts for review.
    - `[false]` `[reject]` «As built» records a reading without a source change — no PRD, spine or UX statement differs; the note is a trace.
  - blind hunter:
    - `[low]` `[patch]` E-285's `price_cafe` is one person but both go to the café — option and result now treat mum only.
    - `[low]` `[reject]` Mechanism tags (wages on a non-wage payment, saving without a deposit) — same tagging as merged 8.9 (cabin trip, `saving_and_bsu`) and 8.6 (babysitting, `wages_and_hours`): a tag names the money topic.
    - `[medium]` `[patch]` E-289 almost never met — E-281/E-288 could take month 28; delays now start at 4 (E-280, E-287), the test pins month 28 free. With the reference seed shared by the runs, month 28's draw index still lands on E-282 (23 of 42), so E-289 is met 0 times there; a real seed draws it with chance 1/N among month 28's eligible events.
    - `[low]` `[patch]` E-289's text claims wages and tax paid — now «hva du tjente i fjor og om det ble trukket skatt».
    - `[low]` `[patch]` Teaching points not backed — E-287 now offers a fixed sum (E-288's point holds); E-290 (lending is a free choice, no punishment needed) and E-289 (its tip covers checking) kept.
    - `[low]` `[patch]` E-281 in April / swim out of season — delay 4-6 lands it in July or October; the swim is now a games night at home.
    - `[low]` `[patch]` Amusement-park online price is the lowest dynamic one — status `partly_sourced`; the calculator was already `partly_sourced`; 2026 prices match `start_year` 2026.
    - `[low]` `[reject]` `_picked_by_reference` copies one policy — 8.9's merged pattern; the reference policy is the one the follow-up claim names, and the check plays all policies.
    - `[low]` `[patch]` Pair test checks only free options clear the flag — now every option of each follow-up must clear it.
    - `[low]` `[patch]` Matrix test hard-codes the age formula — uses `age_in_months`; flag-only rows backed by the new drawability test.
    - `[low]` `[patch]` E-286 volunteers at 17 — the text says the festival takes volunteers from 16.
    - `[low]` `[reject]` E-283/E-284 «free» options cost something — home food from the family's groceries is free in the game (as E-003's matpakke); a spare calculator from a friend is plausible.
    - `[low]` `[patch]` E-282 is a one-wrong-answer quiz without `card_payable` — the design is kept (choice 6: a scam lesson); the comment now says why there's no card and no wellbeing gain.
    - `[false]` `[reject]` Spec and context missing from the diff — the spec is the claims file; both are committed with the code.
    - `[low]` `[reject]` New figures have no Rule Set row — the established «None: … not yet a row» convention (E-008, 8.6); the group adds rows at the freeze.
    - `[low]` `[patch]` «As built» note hard to read — rewritten as a four-item list.
  - edge-case hunter:
    - `[low]` `[patch]` E-281 pushed out to January/April — age 17y6m-17y11m; a push-out drops it.
    - `[low]` `[reject]` A dropped follow-up leaves its flag set — nothing else reads `amusement_park_planned` or `chores_deal_running`; 8.6's same refutation.
    - `[low]` `[patch]` E-289 with a job begun this year — same fix as the blind-hunter text row.
    - `[medium]` `[patch]` E-281/E-288 due in month 28 crowd out E-289 — same fix as the blind-hunter E-289 row.
    - `[low]` `[patch]` `len(events) == 11` fails on later additions — now `>= 11`.
    - `[low]` `[patch]` «Months 28-34 while the park is open» claim — now months 31/34.
    - `[low]` `[reject]` Wages coverage rests on a non-wage payment — same as the blind-hunter mechanism row.
  - verification gap:
    - `[low]` `[patch]` E-289's window never checked for an active month — new test asserts an active month in E-289's and E-290's ranges.
    - `[medium]` `[patch]` E-289 met 0 of 42 runs (E-281 takes month 28) — same fix as the blind-hunter E-289 row.
    - `[low]` `[reject]` E-283/E-285/E-286 rarely met in the runs — the runs share one seed, so a month's draw index repeats; the year gate counts drawable events by design.

### 2026-12-11 — /code-review high on PR #456
- verdicts: 2 findings — high 0, medium 2, low 0, false 0, maybe-false 0
- findings:
  - `[medium]` `[patch]` E-282 «Billig billett på nett» nearly copies 8.7's E-240/E-241 (sold-out concert, buy-and-sell site, paying a stranger, `price_arena_concert`), and E-241 can arrive at 17 — E-282 is now «Gavekortet går snart ut» (gift card expiry, `price_shopping_trip`, two free options); E-286 moved from a festival (like E-005) to volunteering at the culture house (`price_cinema`).
  - `[medium]` `[patch]` E-289 only in month 28, which other stories' follow-ups (E-240 delay 2-4, E-242 4-8, E-006 2-6) can take first — window widened to 17y3m-17y9m (months 28, 31, 34) with text true in all; `test_the_flagged_events_can_be_drawn_and_the_tax_return_outlasts_any_follow_up` asserts that for every opener, month and delay, the follow-up's month leaves E-289 another month.

## Design Notes

Events (all `type: regular`, drafts; age 17y0m-17y11m unless noted; every one has ≥2 free options):
- E-280 «Fornøyelsespark med Amir» (opener `amusement_park`, delay 4-6 after review, age 17y0m-17y3m; `saving_and_bsu, everyday_spending`; SAK01-01): say yes and set the date (`flag_set amusement_park_planned`), say no and take a free walk instead.
- E-281 «Dagen i fornøyelsesparken» (follow-up, 17y6m-17y11m after review: taken in months 31 or 34): buy online first (−`price_amusement_park_online`), buy at the gate (−`price_amusement_park_gate`), a free games night at home instead, save the money — each clears the flag.
- E-282 «Gavekortet går snart ut» (`everyday_spending`; SAK01-01; replaced the ticket scam after /code-review on PR #456): buy a dearer jacket and pay the rest (−`price_shopping_trip`), use the card on something you need now, swap cards with Ida.
- E-283 «Pizza til klassefesten» (`everyday_spending`; SAK01-01): chip in (−`price_pizza_evening`), bring home-made food, eat at home and come later.
- E-284 «Ny kalkulator til matte» (`everyday_spending`; SAK01-01): buy a new one (−`price_graphing_calculator`), use the free PC program, borrow one from a friend.
- E-285 «Mamma har bursdag» (`everyday_spending`; SAK01-01): treat her at a café (−`price_cafe`), make breakfast, make a card and do the dishes.
- E-286 «Frivillig på kulturhuset» (`everyday_spending`; SAK01-01; moved from a festival after /code-review on PR #456): buy a cinema ticket (−`price_cinema`), volunteer with Ida and see the film free, stay home.
- E-287 «Ekstra jobb hjemme» (opener `chores_deal`, delay 4-5 after review, mum offers a fixed sum; `wages_and_hours`; SAK01-01): say yes (`flag_set chores_deal_running`), say no.
- E-288 «Mamma betaler for jobben» (follow-up, 17y3m-18y11m): take the money (+`pay_chores_deal`), say it was free this time — both clear the flag.
- E-289 «Skattemeldingen» (requires `has_job`, age 17y3m-17y9m = months 28, 31, 34, April-October, widened after /code-review on PR #456; `tax`; MAT05-04): check it yourself, look at it with mum, leave it as it is. No amounts; the text holds for the whole window (the return is online, counts as delivered if unchanged, and can still be corrected).
- E-290 «Jonas vil låne mopeden» (requires `owns_moped`; `moped_and_licences`; SAK01-01): lend it, say no.

Writing rules: within an event, no free option may be at least as good on both `stress` and `social` as another free option (8.6's review); paid options buy wellbeing; wellbeing values mostly within ±1-8. Markers ≤16 characters. Senders from `lists.yaml` (E-280/E-281 `amir`, E-283 `emma`, E-286 `ida`, E-287/E-288 `family`). Texts must not depend on the month they arrive in (follow-ups can be pushed out).

Choices made unattended (and why):
1. Year 3 already met the 8-event minimum (9 starter events cover 17), so the story adds 7 flag-free events (6 counted; E-280's narrow age keeps it out of the count) rather than 8: «a bit above the minimum, quality over quantity». The year gate goes 9 → 15.
2. E-280's age is 17y0m-17y3m and its delay 4-6, so its follow-up lands in months 31 or 34 (July, October), when an amusement park is open; a push-out into January drops it (nothing else reads its flag). E-289 runs months 28-34 (from when the tax return comes in the spring until autumn, while it can be corrected): other stories' openers (E-240, E-242, E-006) can have a follow-up taken in month 28, so one month was too fragile (/code-review on PR #456). E-280's and E-287's delays still start at 4. Both are extra events, not counted.
3. Prices as config figures (the caller's rule, 8.6's pattern), not 8.9's dated citations, so every amount traces to a figure the check reads. Amusement park: tusenfryd.no 2026 day ticket online from NOK 409 and NOK 619 at the gate (seen 2026-12-11; the online price `partly_sourced` as the lowest of dynamic prices, the gate price `sourced`). Calculator: finn.no ads giving a new graphing calculator's price as NOK 1,450-1,539 (`partly_sourced`). Chores: no Norwegian pocket-money survey for 16-17 found (searched 2026-12-11), so NOK 500 is an `assumption` for the content lead (#249). A train trip was dropped because no 2026 youth fare could be sourced.
4. LK20: SAK01-01 (samfunnskunnskap Vg1/Vg2: personal economy and consumption) fits 17-year-olds better than SAF01-05 (after 10th grade); E-289 takes MAT05-04 (2P: gross and net income), which no event covered.
5. Tips (FR-19, Extension) on four options only, where a general rule fits (online tickets, paying strangers, volunteering, checking the tax return); no game effect.
6. E-282 was first a ticket scam; 8.7's E-240/E-241 tell that story (and E-241 can arrive at 17), so it became a gift card that runs out: a different money lesson (a gift card is money with an expiry date), no scam. E-286 was a festival with a day pass at `price_festival_day`, which read like E-005 «Festival med Emma» (16y0m-19y11m, same price); it became volunteering at the culture house's cinema nights, so the lesson (time for a free ticket) stays and the theme differs. Blocking by flag wasn't possible: E-005 sets none.
7. Two pairs, not more: with 8.6's 3 and 8.9's 3 the library reaches 9 of 8 (#386) once main and 8.6 are merged; 8.7 may add more.
8. No crisis events (7.7 not merged) and no car events (month 37 is year 4): for 8.10 and 8.9/8.10.
9. `epic-8-context.md` was recompiled (Story 8.5 changed the planning docs after it); it is committed with this story.

## Verification

**Commands:**
- `cd backend && APP_ENV=ci uv run python -m app.cli content check` -- expected: passes, gates above.
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode_d3 uv run pytest tests/test_year_3_content.py tests/test_content_check.py tests/test_content_loader.py tests/test_seeded_runs.py tests/test_seed.py -q` -- expected: green.
- `cd backend && uv run ruff check app tests && uv run ruff format --check app tests` -- expected: clean.

## Auto Run Result

**Summary:** 11 draft events for age 17 (E-280-E-290): 7 flag-free ones (6 counted at 17), two of them boomerang openers (`amusement_park`, `chores_deal`), their 2 follow-ups, and 2 that need a derived flag (E-289 tax return with `has_job`, month 28; E-290 lending the moped with `owns_moped`). Every event has at least two free options. Four new figures in both configs; a story test.

**Year 3 before → after:** events at age 17 (flag-free, non-follow-up): 9 → 15; invitations at 17: 13 → 13; boomerang pairs (this branch): 1 → 3 (9 of 8 once 8.6 and 8.9 are merged); NOK 0 run free-option share before 18: 33 % → 55 %; drawn events left at 17: 0 → 4; LK20 codes covered: 3 → 4 of 4; follow-ups per run: 0.14 → 1.08; `mechanisms_around_18` before-18 side complete (saving, wages, tax, moped added).

**Files:** `content/library/v1/events/E-280..E-290.yaml` (events); `content/library/v1/lists.yaml` (flags `amusement_park_planned`, `chores_deal_running`); `content/config/v1/figures.yaml`, `content/config/test-v1/figures.yaml` (4 figures); `backend/app/shared/engine/content_model.py` (their fields); `backend/tests/test_year_3_content.py` (story test, 7 tests); `.docs/planning-artifacts/epics.md` (8.8 «As built»); `.docs/implementation-artifacts/sprint-status.yaml` (8.8: review); `.docs/implementation-artifacts/epic-8-context.md` (recompiled after 8.5).

**Review:** 36 findings: 3 medium patched (one root cause: month 28 crowding), 17 low patched (as 13 fixes), 11 low rejected, 5 false rejected; 0 deferred. Patched by verdict: high 0, medium 3 (1 entry), low 17. Follow-up review: false (no high, one medium entry).

**Verification:** `content check` passes (0 schema errors, 0 failed gates, 23 warnings as before). `pytest tests/test_year_3_content.py tests/test_content_check.py tests/test_content_loader.py tests/test_seeded_runs.py tests/test_seed.py`: 373 passed (before review also `app/shared/tests`: 1,167 passed). `ruff check`, `ruff format --check`: clean. Not run: the full backend suite, the p90 timing test, e2e (none written; no screen changes).

**After /code-review on PR #456 (main, 8.5-8.7 and 8.9 merged in):** E-282 and E-286 rewritten, E-289 widened to months 28-34. Content check: regular events 54, events at 17: 15, boomerang pairs 11 of 8, `mechanisms_around_18` 10 of 10, NOK 0 run free-option share before 18 73 %, 0 failed gates. pytest `test_year_3_content`, `test_seeded_runs`, `test_content_loader`, `test_content_check`: 355 passed.

**Residual risks:** in the seeded runs E-289 was met 0 times before the widening (the runs share one seed, #455); real seeds draw it. `pay_chores_deal` is an assumption and two prices are `partly_sourced` (content lead, #249). All texts are drafts (NFR-8). No crisis events (8.10, after 7.7). Merging main (8.9) and 8.6 will conflict trivially in `lists.yaml` (flag blocks after the phone flags) and `content_model.py`/`figures.yaml` near other stories' additions.
