---
title: 'Fiks: the small findings left on #378 (expired offer year, option cost title, «Prøver fortsatt» on /jobb, M-022 outside its month, the ending''s chrome line, the boomerang hint, multi-flag follow-ups)'
type: 'bugfix'
created: '2026-12-12'
status: 'done'
baseline_revision: '269a054213eeb388842f910382f19fa15e6df66c'
review_loop_iteration: 0
followup_review_recommended: true
context: []
warnings: ['multiple-goals']
deferred:
  - summary: >-
      Buttons outside /jobb still read «Lagrer …» and never «Prøver fortsatt …» while a save is still trying.
    evidence: |-
      EXPERIENCE «Still trying» says it replaces «Lagrer …» in the same place for any choice. Inline `? SAVING_MESSAGE :` with no still-trying branch remains in credit/CardOffer.tsx, CardPanel.tsx (3), FamilyLoanPanel.tsx, LoanPanel.tsx (2), PaymentPlanPanel.tsx, UseSwitch.tsx and shared/ui/Disclosure/Disclosure.tsx. Pre-existing, outside #378's /jobb finding; `savingMessage(pending)` in shared/api/game.ts is the fix to reuse.
    location: >-
      frontend/src/features/credit/*.tsx, frontend/src/shared/ui/Disclosure/Disclosure.tsx
    severity: low
---

<intent-contract>

## Intent

**Problem:** Issue #378 lists small findings from an extra review of #371–#376. The triage says the selection and check_runner parts were solved by Story 8.11 (#407) and #384, and that seven small points remain, all checked against main (269a0542) and still present:

1. `phone/engine/options.py` `_status_text`: «Tilbudet varte ut {month}.» calls `format_month(last)` with no open month, so an offer that lapsed in an earlier calendar year reads as this year's.
2. `money/engine/view.py` `cost_title` (was `_cost_title`): it looks the choice record's `event_id` up as an event only, so a cost started by an open option (`kind: option`, `event_id` = the option id) falls back to «Faste utgifter». Seen today in the month summary's costs row for the moped's insurance and fuel (`belongings` charges them under the moped's `option` choice).
3. `work/JobOffer.tsx`: «Ta jobben» reads «Lagrer …» and never «Prøver fortsatt …» (EXPERIENCE «Still trying»: «It replaces «Lagrer …» in the same place», any choice). The same miss is on /jobb's other sends: `WorkOfferCard`, `InvitationAnswer`, and `Job.tsx`'s hours request and «Avslutt ekstravaktene».
4. `phone/engine/options.py` `option_state`: M-022's summer job reads `available` in every month after 18 that the player doesn't hold one, though `take_job` takes it only in an offer month (`unlocks.offered_now`: 18, 30, 42). Only the frontend hides it.
5. `hjem/HjemStatus.tsx`: on the ending gate the chrome line is read after the heading (FocusManager's `message`), but `EndingScreen` never shows it.
6. `shared/engine/view.py` `_boomerang_teaser`: «Noe kommer tilbake.» shows while any follow-up waits, also when the flag its opener set has been cleared, so the follow-up will be dropped (`flag_cleared`).
7. `phone/engine/follow_ups.py` + `shared/engine/follow_ups.py`: a follow-up requiring several flags is proposed when its opener sets one; at due, any required flag not set gives `flag_cleared`, also a flag that was never set (FR-46c: «whose required flag is no longer set»).

**Approach:** Fix each in code; no content, no new player text. (1) pass the open month and `start_year`; (4) the summer job (`unlocks.OFFER_MONTH_ONLY`) is `expired` outside an offer month after it opened, its text naming the lapsed offer month; (2) `cost_title` uses the open option's `name` for an `option` record; (3) a shared `savingMessage(pending)` gives «Prøver fortsatt …» once the pending action is still trying, used by /jobb's buttons; (5) `EndingScreen` shows the chrome line (no retry: it sends nothing) under «Spill på nytt»; (6)+(7) one rule in `shared/engine/follow_ups.py`: a required flag the opener's chosen option set and that is no longer set is `flag_cleared`; any other required flag not set is `no_fit`. The hint shows only while a waiting follow-up has no cleared flag.

## Boundaries & Constraints

**Always:** FR-46c, FR-18/Story 6.4's offer months, EXPERIENCE «Still trying», AD-13 (texts from the engine), AD-17 (chrome line). The kernel's `follow_ups` section keeps its shape (no state schema step).

**Never:** Touch `kernel.py`, `manifest.yaml`, tuning figures, or any text in `content/library/v1` (M-022 stays as written). No new spillertekst. Don't fix the other credit/Disclosure buttons that miss «Prøver fortsatt …» (outside #378's /jobb finding; noted as an open point). Don't change `has_closed`/`is_open` (read by /aaret, savings target and credit).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Lapsed offer, other year | M-022's thread in month 25, no summer job held | `expired`, «Tilbudet varte ut juni 2027.» (start 2026), locked | N/A |
| Lapsed offer, same year | month 20 | `expired`, «Tilbudet varte ut juni.» | N/A |
| Offer month | month 30 | `available` | N/A |
| Held summer job | month 19, `has_summer_job` | `taken` with its `held` line | N/A |
| Option cost | everyday cost under an `option` record for `experience` | title «Den store opplevelsen» | missing item → «Faste utgifter» |
| Still trying | «Ta jobben» pending, `stillTrying` | button reads «Prøver fortsatt …» | N/A |
| Ending chrome | ending gate with chrome «Spillet ble oppdatert på en annen enhet.» | line shown under «Spill på nytt» | N/A |
| Hint, flag cleared | waiting follow-up, its opener's flag no longer set | no boomerang hint (ending/none instead) | N/A |
| Two flags, one never set | follow-up requires [a, b], opener set a, b never set, due | dropped `no_fit` | N/A |
| Two flags, opener's cleared | a cleared at due | dropped `flag_cleared` | N/A |
| Opener record missing | no choice record for the opener | any required flag not set → `flag_cleared` (as before) | N/A |

</intent-contract>

## Code Map

- `backend/app/features/phone/engine/options.py` -- `option_state` (status order), `OptionState`, `_status_text` (`expired` → `format_month(last)` at line 197), `option_view` (has `month`, `config`).
- `backend/app/shared/engine/unlocks.py` -- `offered_now` (the summer job's rule), `last_month`; add the offer-month-only set and the lapsed offer month here, so only this module reads the months.
- `backend/app/shared/engine/format.py:66` -- `format_month(month, open_month=, start_year=)`; callers pass `config.figures.start_year.value`.
- `backend/app/features/money/engine/view.py:649` -- `cost_title`; used by `_everyday_costs`, `_cost_name` (month summary) and `money/engine/upcoming.py`. `ChoiceRecord.kind` (`shared/engine/choices.py`), `library.options.get(id).name`.
- `frontend/src/shared/api/messages.ts` -- `SAVING_MESSAGE`, `STILL_TRYING_MESSAGE`; `frontend/src/shared/api/game.ts` `PendingAction.stillTrying`.
- `frontend/src/features/work/JobOffer.tsx`, `WorkOfferCard.tsx`, `InvitationAnswer.tsx`, `frontend/src/app/(start)/jobb/Job.tsx` (lines 186, 249 already right, 281).
- `frontend/src/app/(start)/hjem/HjemStatus.tsx:310` -- `EndingScreen` gets no chrome; `frontend/src/features/year/EndingScreen.tsx` -- actions block; `shared/ui/ChromeLine`.
- `backend/app/shared/engine/follow_ups.py` -- `_drop_reason`, `take_follow_up`, `drop_waiting`; can't import `effects.py` (kernel → follow_ups → effects → kernel), so it types params from `EffectTable.handlers` itself.
- `backend/app/features/phone/engine/follow_ups.py` -- `_flags_set` moves to the shared module.
- `backend/app/shared/engine/view.py:507` -- `_boomerang_teaser`, `TeaserRow`, `teaser_for`; callers `backend/app/features/year/engine/view.py:485, 526` (have `vctx.facts`, `vctx.effects`).
- Tests: `backend/app/features/phone/tests/test_options.py`, `backend/app/features/money/tests/test_costs_engine.py`, `backend/app/shared/tests/test_follow_ups.py`, `backend/app/shared/tests/test_unlocks.py`, `frontend/src/features/work/*.test.tsx`, `frontend/src/features/year/EndingScreen.test.tsx`.

## Tasks & Acceptance

**Execution:**
- `backend/app/shared/engine/unlocks.py` -- `OFFER_MONTH_ONLY = {SUMMER_JOB}` and `lapsed_offer(row, month)` (the latest offer month before `month` when the option is offer-month-only and `month` isn't an offer month; else None) -- one place for the summer rule.
- `backend/app/features/phone/engine/options.py` -- `OptionState.last`; `expired` also for a lapsed offer; `_status_text` formats `last` with the open month and `start_year` -- items 1 and 4.
- `backend/app/features/money/engine/view.py` -- `cost_title`: an `option` record names its open option -- item 2.
- `frontend/src/shared/api/game.ts` -- `savingMessage(pending)`; use it in the four /jobb components -- item 3.
- `frontend/src/features/year/EndingScreen.tsx` + `HjemStatus.tsx` -- `chrome` prop shown as a `ChromeLine` under the actions -- item 5.
- `backend/app/shared/engine/follow_ups.py` -- `option_flags`, `opened_flags`, `flag_cleared`; `_drop_reason` takes the opener's flags -- item 7.
- `backend/app/features/phone/engine/follow_ups.py` -- use the shared `option_flags`.
- `backend/app/shared/engine/view.py` + `year/engine/view.py` -- `teaser_for(..., facts=, effects=)`; the hint skips cleared follow-ups -- item 6.
- Tests for each matrix row; regenerate view fixtures, `openapi.json`, `schema.d.ts` if the view changes.

**Acceptance Criteria:**
- Given the summer job's offer thread outside an offer month, when the phone view is built, then the option is `expired`, locked, and its text names the lapsed offer month (with the year in another calendar year), and `take_job` behaviour is unchanged.
- Given /jobb with a pending action still trying, when its button is the one saving, then it reads «Prøver fortsatt …».
- Given a follow-up whose opener's flag is cleared, when the year view is built, then the boomerang hint is not shown; given a never-set second flag, when it is due, then it is dropped `no_fit`.

## Spec Change Log

- Implementation notes: `teaser_for`'s `facts` defaults to the default facts and `effects` to `NO_EFFECTS` (the precedence tests call it without them). `option_flags` uses the effect's checked `typed` params when the table has no handler for its kind, and raises `LookupError` only when the params are still untyped. Before, the phone proposer always raised. The project has no `mypy`, so the verification's `uv run mypy app` can't run.

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 27 findings — high 0, medium 4, low 18, false 5, maybe-false 0
- findings:
  - `[low]` `[patch]` (intent) Five issue items go unmentioned (HjemStatus with no `year.ending`, spending-level cards, FR-41 `loss_triggers`, hollow win without wellbeing, selection.py dropping a non-`FollowUpCandidate` silently). — `selection._schedule_follow_ups` now raises `SelectionError` for anything but a `FollowUpCandidate` (test `test_a_follow_up_proposer_giving_another_candidate_raises`); the other four are listed in the PR text with their status (group's choice, dev data only, left open), so the PR says «Delvis #378».
  - `[false]` `[reject]` (intent) Item 15's fix is in the drop, not the proposer. — FR-46c's as-built rule is that the pair opens when the opener's option sets a flag the follow-up requires; the issue's defect is the wrong reason (`flag_cleared` for a flag never set), which the drop now gives as `no_fit`.
  - `[false]` `[reject]` (intent) Item 14 is fixed under a narrow meaning of «cleared». — A required flag the opener never set may still be set before the due month, so hiding the hint for it would hide a follow-up that can arrive; the issue names the cleared flag.
  - `[medium]` `[patch]` (intent) The sources (PRD FR-46c as built and the teaser bullet, PRD dated offers, spine open options and follow-ups, epics 5.5) still describe the old rules. — Dated #378 notes added to prd.md (teaser, FR-46c, dated offers), ARCHITECTURE-SPINE.md (open options, follow-ups) and epics.md (5.5 as built).
  - `[low]` `[patch]` (intent) Tests exercise inner functions, not the surfaces where the findings show. — Added the month summary's costs row test, the HjemStatus ending-chrome test and the year-view hint test; the M-022 status is tested through `option_view`, which is what the phone view's thread calls; the still-trying timing is the store's, tested in game.test.ts already.
  - `[false]` `[reject]` (intent) Commits, push, PR text and session log are missing. — The audit ran before finalisation; they follow this pass.
  - `[medium]` `[patch]` (verification) The year view's two `teaser_for` call sites never run the flag check in a test. — `test_the_hint_is_left_out_once_the_openers_flag_is_cleared` in test_year_view.py (recap 56, year end 60) with the pair, a choice record and `content_flags` with and without `lent_money`.
  - `[low]` `[patch]` (verification) HjemStatus passing the chrome line to EndingScreen has no test. — New case in HjemStatus.test.tsx sets the store's chrome and asserts the line follows «Spill på nytt».
  - `[low]` `[reject]` (verification) The Verification block lists `uv run mypy app`. — The fix edits this build's spec; the Spec Change Log already says the project has no mypy.
  - `[medium]` `[patch]` (blind) A player who took and was paid for the summer job reads «Tilbudet varte ut juni.» afterwards. — `option_state` returns `taken` when the lapsed offer month has the item's `option` record (`_taken_in`); tests for months 20, 25 and 31.
  - `[false]` `[reject]` (blind) The hint still shows for follow-ups that will be dropped `no_fit`. — A flag the opener never set, or an age not yet in range, can change before the due month; only a cleared opener flag is a known drop (see the intent row above).
  - `[low]` `[patch]` (blind) The hint reads the open month's facts, the drop the due month's. — `_boomerang_teaser`'s docstring now says so (a simplification).
  - `[low]` `[reject]` (blind) `_typed` copies `typed_params`/`handler_for`. — Six lines, kept because `follow_ups` can't import `effects.py` (kernel → follow_ups → effects → kernel), which the module docstring says; moving the helpers is a refactor outside #378.
  - `[low]` `[reject]` (blind) `cost_title` is a third copy of «name of an option record» without the job/moped-sale fallbacks. — No job or sale starts a cost; a missing item falls back to «Faste utgifter» as before.
  - `[low]` `[patch]` (blind) The cost-title test misses the month summary where the bug was seen. — `test_the_summary_names_a_cost_an_open_option_started_by_the_option` asserts the costs row's meta.
  - `[low]` `[reject]` (blind) Seven components keep the inline still-trying ternary instead of `savingMessage`. — They behave correctly; switching them is churn outside #378.
  - `[low]` `[defer]` (blind) The open point (other buttons missing «Prøver fortsatt …») isn't recorded. — Added to `deferred` with the files.
  - `[low]` `[patch]` (blind) Nothing tests the ending gate's chrome wiring. — Same patch as the verification row (HjemStatus test).
  - `[low]` `[reject]` (blind) The Verification block's unquoted paths and mypy can't pass as written. — The fix edits this build's spec; the commands were run with quoted paths (see Auto Run Result).
  - `[low]` `[reject]` (blind) The Acceptance Criteria don't cover items 2 and 5. — The fix edits this build's spec; the I/O matrix rows «Option cost» and «Ending chrome» cover them and have tests.
  - `[low]` `[reject]` (blind) `OFFER_MONTH_ONLY` is a second source of truth beside `summer.py`'s `offered_now(SUMMER_JOB)`. — One such option; a field on the FR-18 row would touch config and the content model for no current case.
  - `[low]` `[reject]` (blind) `TeaserRow` grows to seven parameters, and the Code Map names the wrong test files. — Cosmetic; the Code Map fix edits this build's spec.
  - `[medium]` `[patch]` (edge) Summer job taken then paid reads expired. — Same patch as the blind row (`_taken_in`).
  - `[low]` `[reject]` (edge) A second required flag set by another event, then cleared, gives `no_fit`. — No v1 follow-up requires two flags; telling it apart needs a flag history in the state.
  - `[false]` `[reject]` (edge) An opener record's option index out of range makes `opened` empty. — The record was made against the same pinned library version, so its index is always in range.
  - `[low]` `[patch]` (edge) The hint can hide a follow-up whose flag is set again before due. — Same docstring patch as the blind row.
  - `[low]` `[reject]` (edge) `teaser_for` with the default `NO_EFFECTS` can raise `LookupError` for untyped params. — Both production callers pass `vctx.effects`, now covered by the year-view test.

## Verification

**Commands:**
- `cd backend && uv run pytest app/features/phone/tests app/features/money/tests/test_costs_engine.py app/shared/tests/test_follow_ups.py app/shared/tests/test_unlocks.py app/features/year/tests -q` -- expected: pass
- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run lint-imports && uv run mypy app` -- expected: clean
- `cd frontend && npx vitest run src/features/work src/features/year src/app/(start)/hjem src/app/(start)/jobb && npm run typecheck && npm run lint` -- expected: pass

## Auto Run Result

Status: done. Commits: see git log on `fiks/smaa-funn-378` (baseline 269a054213eeb388842f910382f19fa15e6df66c).

**Summary:** the seven #378 points the triage left are fixed in code, plus #378's selection point (a `follow_up` proposer that gives another candidate now raises). No content and no new spillertekst; the view's shape is unchanged.

**Files:**
- `backend/app/shared/engine/unlocks.py` -- `OFFER_MONTH_ONLY`, `lapsed_offer`.
- `backend/app/features/phone/engine/options.py` -- lapsed summer offer `expired` (or `taken` when taken then), expired text with the year.
- `backend/app/features/money/engine/view.py` -- `cost_title` names an open option's choice by the option.
- `backend/app/shared/engine/follow_ups.py` -- `option_flags`, `opened_flags`, `flag_cleared`, `has_flag_cleared`; `no_fit` for a flag the opener never set.
- `backend/app/features/phone/engine/follow_ups.py` -- uses the shared `option_flags`.
- `backend/app/shared/engine/selection.py` -- raises for a wrong `follow_up` candidate.
- `backend/app/shared/engine/view.py`, `backend/app/features/year/engine/view.py` -- the hint skips follow-ups whose opener's flag is cleared.
- `frontend/src/shared/api/game.ts` + `features/work/*`, `app/(start)/jobb/Job.tsx` -- `savingMessage` on /jobb.
- `frontend/src/features/year/EndingScreen.tsx` (+ css), `app/(start)/hjem/HjemStatus.tsx` -- the ending shows the chrome line.
- Tests in test_options.py, test_unlocks.py, test_costs_engine.py, test_follow_ups.py, test_year_view.py, Job.test.tsx, EndingScreen.test.tsx, HjemStatus.test.tsx.
- Sources: prd.md, ARCHITECTURE-SPINE.md, epics.md (dated #378 notes).

**Review:** 27 findings; patched: medium 3 (summer job taken, year-view test, sources), low 6; deferred 1 (other buttons' «Prøver fortsatt …»); rejected 12 low and 5 false, reasons in the triage log.

**Follow-up review:** recommended (two or more medium patched). Unverified risk: the summer job's `taken` reading depends on `work` recording the take in the offer month; and the new drop rule's interplay with `drop_waiting` in month 60 is only tested on fixtures.

**Verification:** `uv run pytest app -q` 2446 passed; ruff check/format clean; lint-imports 5 kept. vitest (work, year, hjem, jobb, mobil) 210 passed; typecheck, lint, format:check, api:check clean. The implementer ran `tests/test_seed.py` (33 passed, fixtures unchanged) and `tests/` against a local Postgres test database (1518 passed; `test_month_p90`, a timing bound, failed under load and passed alone).

**Residual risks:** the boomerang hint reads the open month's flags; the other credit/Disclosure buttons still lack «Prøver fortsatt …» (deferred).
