---
title: 'Story 8.9: Play the events of year 4 (age 18)'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_revision: 'e973951d9725c60fa792aebc34c94d65fcab468a'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/.docs/implementation-artifacts/epic-8-context.md'
warnings: ['oversized']
deferred:
  - summary: >-
      AC 3 (the reference runs keep their goals, the careless runs miss theirs) is checked only by run gates that warn while v1 is unfrozen; no pytest plays v1.
    evidence: |-
      `GateResult.blocking` is true only for `open_option` or a frozen manifest; `goal_reachability` is kind `minimum` and v1 is `frozen: false`; `tests/test_seeded_runs.py` plays test-v1 only (AD-7, Story 8.11). On this branch the CI line reads `goal_reachability: 0`, the reference run NOK 106,990, the careless runs NOK 11,613-80,655. Settled by the content freeze (#126), which makes the gate blocking.
    location: >-
      backend/app/shared/content/check_runner.py GateResult.blocking
    severity: medium
---

<intent-contract>

## Intent

**Problem:** Library v1 has 10 regular events, all general (15-19), and none written for age 18. The seeded reference run meets no event in months 37-46 because the pool is used up (#249), no event from 18 covers wages, tax, saving, consumer loans, the card or the moped, and v1 has one boomerang pair of the 8 FR-17 asks for (#386).

**Approach:** Content only, in `content/library/v1/`: 16 regular events for in-game year 4 (E-320-E-335), 3 of them boomerang pairs, and 3 info messages (M-260-M-262), with three new content flags in `lists.yaml`. Every new amount is a config figure or a dated citation in the event's `source`. A new backend test pins the story's acceptance criteria on its own ID range.

Cites: FR-17, FR-19, FR-46b, FR-46c, FR-54, FR-55, NFR-4, NFR-8; AD-7, AD-13, AD-16, AD-21. No UX-DR (content shown by existing screens).

## Boundaries & Constraints

**Always:**
- Only the IDs reserved on #294 for 8.9: E-320-E-359, M-260-M-279 (T-870-T-879, A-160-A-179 and U-160-U-179 are reserved and unused).
- Every regular event has a free option; each item carries LK20 codes from `lists.yaml`; no typed amount, year or month name in game text; markers at most 16 characters.
- Every option amount equals a cited config figure or comes with a `citation` and `seen` date (PRD addendum «Event schema», source row).
- New flags go in their own `lists.yaml` block marked «Story 8.9», not at the end of the file.
- All texts are drafts for the group's approval (NFR-8): plain Norwegian, options as actions, nothing scolds, no alcohol or tobacco.

**Never:**
- No change to year 1-3 content (Stories 8.6-8.8, Pakke D), to `shared/content`, `cli.py`, `kernel.py`, `test-v1` or `figures.yaml`.
- No crisis events: Story 7.7 isn't merged, so they are noted for 8.10.
- No new invitation activities: v1 has 15 (FR-17 allows 12-20) and 15 invitations already cover age 18; adding some here would crowd out the other content stories under the ceiling of 20.
- No new unexpected expenses: each needs a new config figure, which means a field in `content_model.py` (`ConfigFigures`) and rows in both configs, shared code outside this story's slice.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Content check | `python -m app.cli content check` on the repo | 0 schema errors; `events at age 18` at least 8 and more than before; `mechanisms before and after 18` lists no «from 18» side; LK20 covers 4 of 4 | Schema error fails the check |
| Free way through a pair | a run takes the first free option | the opener's free option sets the flag its follow-up requires, so follow-ups arrive (`follow_ups_per_run` rises) | Follow-up with no opener flag is a check error |
| Card or job not held | flags `has_card`, `has_job`, `owns_moped` false | E-320, E-321, E-325, E-327 are never drawn | — |
| Car licence held | `has_car_licence` true | E-334 is never drawn | — |
| Reference runs | REFERENCE, SECOND_REFERENCE | still reach goals 1-3 and 1-2; careless runs still miss all three | `goal_reachability` WARN would show it |

</intent-contract>

## Code Map

- `content/library/v1/events/E-320.yaml`-`E-335.yaml` -- the new events (one file each).
- `content/library/v1/messages/M-260.yaml`-`M-262.yaml` -- drawn info messages at 18 (`arrival: {type: drawn, age, once: true}`); M-261 requires `has_job`, M-262 is blocked by `has_car_licence`.
- `content/library/v1/lists.yaml` -- `flags:` block «Story 8.9» after `phone_used`: `pay_later_clothes`, `selling_speaker`, `cabin_trip_planned`.
- `backend/app/shared/content/check.py` -- read only: `_effect_rule_errors` (free option, source), `_amount_errors` (a regular event with a citation is exempt from the param-value rule), `_text_errors` (AMOUNT, YEAR, MONTH regexes), `_boomerang_errors`, `_follow_up_reach_errors`.
- `backend/app/shared/content/check_runner.py` -- read only: `_drawable_in_year` (no required flags, `covers_year`), `mechanism_gate`.
- `backend/app/seeded_runs.py` -- read only: REFERENCE takes the first free unlocked option of an event (`_event_option`), so option order decides which pair a reference run opens.
- `backend/app/features/work/engine/offers.py` -- read only: `extra_shifts_possible`/`apply_extra_shifts`, the effect E-321 is the first event to use.
- `backend/tests/test_year_4_content.py` -- new test of the story's own range.

## Tasks & Acceptance

**Execution:**
- `content/library/v1/events/E-320.yaml`-`E-335.yaml` -- write the year-4 events (list in Design Notes) -- FR-17, FR-19.
- `content/library/v1/messages/M-260.yaml`-`M-262.yaml` -- three info messages for age 18 -- FR-54.
- `content/library/v1/lists.yaml` -- the pairs' content flags in a «Story 8.9» block -- AD-16 (content flags only).
- `backend/tests/test_year_4_content.py` -- the story's ACs on E-320-E-359: 8 flag-free, year-covering, non-follow-up events; a free option and LK20 codes on each; the three pairs open from a free option; every mechanism reaches 18; the info messages.
- `.docs/planning-artifacts/epics.md` -- an «As built» note under Story 8.9.

**Acceptance Criteria:**
- Given library v1 and in-game year 4, when the content check runs, then at least 8 of the story's events are regular, not follow-ups, need no flags and cover 18y0m-18y11m, and every event has a free option and LK20 codes.
- Given an event or option with a tip, when it shows, then the tip is general, ignorable and has no game effect (FR-19), and all text follows NFR-8; the texts are listed for the group's approval issue.
- Given the seeded runs, when the check plays them, then the reference runs keep their goals and the careless runs miss theirs.

## Spec Change Log

## Review Triage Log

### 2026-12-11 — Review pass
- verdicts: 34 findings — high 1, medium 7, low 16, false 10, maybe-false 0 (the intent-alignment layer's divergences are logged as findings)
- findings:
  - `[medium]` `[defer]` (verification-gap) AC 3 (reference and careless runs) is checked only by run gates that warn on unfrozen v1, and no pytest plays v1 — AD-7's design until the freeze (#126); the PR quotes the CI lines (`goal_reachability: 0`, reference NOK 106,990, careless all below 100,000) as the evidence.
  - `[medium]` `[patch]` (verification-gap) The pair test doesn't pin that the option the reference runs take sets the follow-up's flag — the test now takes the first option with no money at the pick or a month (the policy's `amount == 0`) and asserts its flags cover the follow-up's.
  - `[low]` `[reject]` (verification-gap) Reference runs skip E-328's +750 «Spare pengene», since the policy takes amount 0 — the policy is 8.11's; E-328 still teaches saving to a player, and the reference run's goal is unchanged.
  - `[high]` `[patch]` (blind) E-326 russedress sits in Vg2: the Rule Set's calendar (worked example 7) has Vg3 from month 44, so russetiden is the spring of year 5 — moved to 18y8m-19y3m, comment and spec fixed.
  - `[medium]` `[patch]` (blind) E-328 «fordi du har fylt 18» can arrive in November — the text no longer names the birthday. E-335 (a friend's birthday) can fall in any month: false.
  - `[false]` `[reject]` (blind) E-327 breaks the spec (expense, family help, «Spør») — the `unexpected_expenses` tag is a mechanism, not an expense item; family help is an ordinary event option (E-004); «Spør mamma om hjelp» is the established text (E-004, the card warning). Spec now says so.
  - `[low]` `[reject]` (blind) saving, loans and tax «covered» without modelled effects — events can only use the existing effect kinds (no savings, interest or withholding effect); the mechanism tag names what the event is about, as E-001-E-010 do.
  - `[medium]` `[patch]` (blind) E-320 assumes no tax card at 18 — text now «finner ikke skattekortet ditt for i år».
  - `[medium]` `[patch]` (blind) The pay-later pair has no late way and a 2-month delay vs a 30-day deadline — E-323 gains «Vente med å betale til etter fristen» (510 + purregebyr 38 = 548, cited) and its text speaks of a long return window; the 2-month floor is the schema's and noted in the spec.
  - `[medium]` `[patch]` (blind) The pair test doesn't pin option order or a free way out that clears the flag, and `next()` raises StopIteration — all three fixed in the test.
  - `[low]` `[patch]` (blind) AC 3 / LK20 / count untested; mechanism test reads gate wording; message `to` unchecked — mechanism test now computes coverage from the events; message ages checked within 18y0m-18y11m. AC 3: see the deferred row.
  - `[low]` `[patch]` (blind) Crisis deferral not recorded on Story 8.10 — note added under Story 8.10 in epics.md. The approval issue number comes with the PR (main session).
  - `[false]` `[reject]` (blind) Spec bookkeeping empty — this log and the Auto Run Result are written at the end of review, as the workflow orders.
  - `[low]` `[patch]` (blind) «As built» counts confusing — rewritten to add up to 16.
  - `[low]` `[patch]` (blind) E-331 «send in the post» skips postage and safe payment — the buyer now picks it up and pays at once.
  - `[low]` `[patch]` (blind) M-262 not blocked by the car licence, M-261 drawn with no job — `blocks_flags: [has_car_licence]` and `requires_flags: [has_job]` added.
  - `[false]` `[reject]` (blind) E-329's +150 can never be removed — a monthly cost with no binding can be stopped in the money view from the start (`shared/engine/costs.py`, `from_month + binding_months − 1`). The 2026-11-12 date is the research the figure comes from.
  - `[low]` `[patch]` (edge) The count test hand-rolls the drawable filter — now uses the check's `_drawable_in_year`.
  - `[low]` `[patch]` (edge) StopIteration on a missing follow-up — `next(..., None)` with a named assert.
  - `[low]` `[patch]` (edge) Two openers sharing a pair id overwrite silently — asserts one opener per pair.
  - `[low]` `[patch]` (edge) Message id string range — compared as numbers.
  - `[low]` `[patch]` (edge) Non-drawn arrival would raise AttributeError — `isinstance(DrawnArrival)` assert.
  - `[low]` `[patch]` (edge) Message `to` unchecked — same fix as above.
  - `[medium]` `[patch]` (edge) M-262 after the car licence — same fix as the blind row.
  - `[low]` `[patch]` (edge) M-261 with no job — same fix as the blind row.
  - `[false]` `[reject]` (edge) M-260/E-329 text says 18 while config could differ — `own_bills_age` is 18 in `figures.yaml` (rule 14), a settled value, not tuning; a text tied to it would need a placeholder the list doesn't have.
  - `[false]` `[reject]` (edge) E-329's cost runs to the end — same refutation as the blind row.
  - `[low]` `[reject]` (intent) Invitations: none of the story's own; AC met by the 15 existing invitations at 18 — deliberate and in the spec's Never (ceiling of 20 shared with 8.6-8.10).
  - `[false]` `[reject]` (intent) Tips' «general, never personal advice» untested — text quality is for the group's approval (NFR-8), not code; «no game effect» holds by the schema.
  - `[false]` `[reject]` (intent) «Approved by PR review» outside the diff — that's the review process; the texts are listed in the PR for it.
  - `[false]` `[reject]` (intent) AC 1 measured on the story's range, stricter than the library gate — both pass.
  - `[false]` `[reject]` (intent) R3 gaps (crisis events, expenses) — documented, and now noted on Story 8.10.
  - `[false]` `[reject]` (intent) R4: no player surface exercised — content-only slice; the events show through the existing event screen and its tests.
  - `[low]` `[reject]` (intent) Flag rows of the matrix and LK20 validity rest on existing engine and check code — `event_eligible` and the check's LK20 list are tested by their own stories.

### 2026-12-11 — /code-review (D4, PR #443)
- verdicts: 10 findings, all patched
- findings:
  - `[medium]` `[patch]` E-323's late option promised a delay but charged at once — the deadline is now «om noen dager», inside the event's month, and the option reads «Betale noen dager for sent, med purregebyr»; a later event for the fee was weighed and left out, since a flagged regular event isn't sure to be drawn and the debt could go unpaid.
  - `[low]` `[patch]` E-328 «Spare pengene» put the money on the current account — now «Sette pengene på kontoen» (no savings effect exists).
  - `[low]` `[patch]` M-260 congratulated at 18y2m — the birthday wording is gone.
  - `[low]` `[patch]` E-332/E-333 said «spare til turen» with nothing set aside — reworded to planning the trip, with a tip to set money aside; the flag is now `cabin_trip_planned`.
  - `[low]` `[patch]` `_picked_by_reference` used `next()` with no default — `next(..., None)` and an assert naming the event.
  - `[low]` `[patch]` E-327 lacked `family_help` in `mechanisms` — added, as E-004.
  - `[low]` `[patch]` E-323's citation — «NOK 37.50, rounded to 38 (rule 2)».
  - `[low]` `[patch]` This spec said 0.42 and «Rule Set value (14)» — 0.47, and `own_bills_age` is 18 (rule 14).
  - `[low]` `[patch]` E-335's 150 not card-payable — kept, with a comment: it's paid to Jonas, not a shop (as E-006).
  - `[low]` `[patch]` E-320's text threatened a 50 % deduction that never comes — the text now says the card must be in place before the next pay; the teaching point keeps the general rule.

## Design Notes

**The events (all drafts).** Year-covering, flag-free openers and standalone events (8): E-322 «Kjøp nå, betal senere» (opener `pay_later`), E-324 «Lånereklame på mobilen», E-328 «Gave fra bestemor», E-329 «Mer data på mobilen», E-330 «Ting du ikke bruker» (opener `selling_speaker`), E-332 «Hyttetur med Emma» (opener `cabin_trip`), E-334 «Første kjøretime» (blocks `has_car_licence`), E-335 «Amir fyller 18». Flagged: E-320 «Skattekortet mangler» and E-321 «Travelt på jobben» (`has_job`; E-321 gives Story 6.6's `extra_shifts`), E-325 «Billetten med ett trykk» (`has_card`), E-327 «Hjelmen falt i bakken» (`owns_moped`, with «Spør mamma om hjelp»). Follow-ups: E-323 «Regningen for klærne», E-331 «En kjøper har svart», E-333 «Hytteturen». E-326 «Russedressen» is 18y8m-19y3m: in the game's calendar (Rule Set worked example 7) year 4 is Vg2 until month 42 and Vg3 from month 44, so russetiden is the spring of year 5 and the dress is ordered in Vg3 before it; it doesn't cover a year. E-327 is tagged `unexpected_expenses` as a mechanism (a sudden cost), not an unexpected-expense item, and its «Spør mamma om hjelp» is the same family option as E-004's.

**Mechanisms from 18.** wages_and_hours (E-320, E-321), tax (E-320), saving_and_bsu (E-328, E-332, E-333), consumer_loans (E-322-E-324), credit_card (E-325), moped_and_licences (E-327, E-334). The before-18 sides of wages, tax, saving and the moped are Stories 8.6-8.8's.

**Free options and follow-ups.** A follow-up is a regular event, so it needs a free option too; a pure bill can't be a follow-up honestly. The pairs are written so the follow-up has a real free way: return the clothes, since the shop has a long return window (E-323), take the ad down (E-331), a free day trip instead (E-333). E-323 also has the late way, paying after the deadline with the 2026 purregebyr (NOK 38, so NOK 548). A follow-up comes at least 2 months after its opener (the schema's delay floor), longer than a real 30-day invoice; the text speaks of a deadline that is «snart ute» rather than naming one. In each opener the flag-setting option is free and comes before the other free options, so the seeded reference runs, which take the first free option, meet the follow-ups (`follow_ups_per_run` 0.14 → 0.47).

**Prices.** Figures already in config v1 where one fits (`price_shopping_trip` 510 for the clothes, `price_arena_concert` 750 for the ticket and the gift, `price_cabin_trip` 445, `cost_mobile`). New prices are dated citations in `source` (seen 2026-12-11): russedress NOK 1,999 new and 600 used (finn.no), a full-face helmet NOK 1,209 (godpris.no), a driving lesson NOK 790 (a driving school in Oslo; klikk.no NOK 500-800), a used speaker NOK 450 (finn.no), the purregebyr NOK 38 (Finanstilsynet, inkassosats NOK 750 from 2026), and NOK 150 more a month for a dearer youth plan (the research behind `cost_mobile`). Citations rather than new config figures, because a figure needs `ConfigFigures` in `shared/engine/content_model.py` and both configs (Pakke C's rules keep this story in content); the PRD addendum allows «a citation for any other figure». The group may move them into `figures.yaml` at the freeze (#249).

**Choices made without asking (felles regler).**
- The cached `epic-8-context.md` was used although planning docs changed after it was compiled: the changes since (8.3, 8.4, 8.11 and Epic 7 «as built» notes) don't touch 8.6-8.10, and recompiling it would conflict with Pakke D's stories, which read the same file.
- The content was written in the main session, not through an implementation subagent, because writing the events was the investigation (the check's rules decided which events could be written); review still ran with fresh reviewers.
- No crisis events (7.7 not merged): for 8.10, write the year-4 and year-5 crisis events per rule 8 trigger, with «ask family» and «ignore» options.
- T-870-T-879, A-160-A-179 and U-160-U-179 are unused (see Never above).

## Verification

**Commands:**
- `cd backend && uv run python -m app.cli content check` -- expected: `content check passed: 0 schema errors, 0 failed gates`; `events at age 18` 17; mechanisms missing only «before 18» sides; `goal_reachability: 0`; LK20 4 of 4.
- `cd backend && uv run pytest tests/test_year_4_content.py tests/test_content_check.py tests/test_content_loader.py tests/test_seed.py tests/test_messages.py tests/test_seeded_runs.py` -- expected: all pass.
- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run lint-imports` -- expected: clean.
- `clear-game-data`, `seed`, `dump-view-fixtures` -- expected: no fixture diff (the CI users play test-v1).

## Auto Run Result

**Summary.** Year 4's content in library v1: 16 regular events (E-320-E-335, three boomerang pairs), three info messages (M-260-M-262) and three content flags, all drafts for the group's approval (NFR-8), and a backend test of the story's own range.

**Files changed.**
- `content/library/v1/events/E-320.yaml`-`E-335.yaml` -- the year-4 events.
- `content/library/v1/messages/M-260.yaml`-`M-262.yaml` -- info messages at 18.
- `content/library/v1/lists.yaml` -- «Story 8.9» flag block.
- `backend/tests/test_year_4_content.py` -- the story's ACs on E-320-E-359 and M-260-M-279.
- `.docs/planning-artifacts/epics.md` -- «As built» under 8.9, crisis-event note under 8.10.
- this spec.

**Review.** Four layers (blind, edge case, verification gap, intent alignment), 34 findings: 19 patched (1 high, 6 medium, 12 low), 1 deferred (AC 3 only warns until the freeze), 14 rejected with the reasons in the log.

**Follow-up review: recommended (true).** A high was patched: E-326 moved to 18y8m-19y3m after the calendar check, and E-323 gained a late-payment option; neither has been seen by a fresh reviewer (the main session's `/code-review`, D4, covers it).

**Verification.** `content check`: 0 schema errors, 0 failed gates; events at 18: 9 → 17; follow-ups per run 0.14 → 0.47; mechanisms from 18 all covered; LK20 4 of 4; reference runs unchanged (NOK 106,990 and 102,219), careless runs all below the goal. pytest on the content, seed, message, room, explain, ending, seeded-run and replay tests plus the new file: pass. ruff, ruff format, lint-imports: clean. `clear-game-data`, `seed`, `dump-view-fixtures`: no fixture diff (the CI users play test-v1). No frontend change; no e2e text is touched (the e2e files name only E-004 on test content).

**Residual risks.** E-321's extra shifts show as a locked option with no reason when the job has no room or extra shifts already run (the event view's `missing_text` covers money only); an issue should follow. New prices are citations, not config figures (#249). Pakke D's years 1-3 may change counts in the same gates; rebase recomputes them.
