---
title: 'Story 10.4: Check devices, accessibility and speed by hand before the playtest (part 1, the repo)'
type: 'chore'
created: '2026-12-12'
status: 'done'
route: 'one-shot'
review_loop_iteration: 0
followup_review_recommended: true
baseline_commit: 'fdd4bf228abc439ab95f054d328d194b6eabf1c1'
context:
  - '{project-root}/.docs/implementation-artifacts/epic-10-context.md'
warnings: ['oversized']
deferred:
  - summary: >-
      Nothing in CI checks that every path::name in frontend/e2e/nfr-7-coverage.md still resolves.
    evidence: |-
      The table names about 80 tests; a renamed or deleted test silently breaks a row. A small backend test that parses the table and checks each name with pytest collection would catch it.
    location: >-
      frontend/e2e/nfr-7-coverage.md
    severity: medium
  - summary: >-
      The access line has no action type, so NFR-9's p90 can only be measured with one test user playing alone.
    evidence: |-
      backend/app/shared/api/middleware.py writes method, path, status and duration_ms only. Logging the game action type (or a timed line around apply and save in shared/persistence/game.py) would let the p90 be read from the real playtest traffic.
    location: >-
      backend/app/shared/api/middleware.py
    severity: medium
---

<intent-contract>

## Intent

**Problem:** CI can't measure devices, a keyboard-only run, a phone screen reader or speed on a throttled phone, and nothing says yet whether every NFR-7 refusal and non-refusal has its own test. Story 10.4 cites NFR-1, NFR-2, NFR-7, NFR-9 and NFR-10; it repeats Story 1.4's redirect check by hand (FR-5), writes to the file AD-20 names (`frontend/e2e/manual-checks.md`), checks AD-13's refusal answer through the tests, and checks UX-DR41 (focus), UX-DR42 (live region) and UX-DR43 (tap or select, target sizes, no dragging) by hand.

**Approach:** The story is split in two. Part 1 (this spec, the repo): map NFR-7's list to the tests, one row per case, write the tests that are missing, and add a fill-in form for part 2 to `manual-checks.md`. Part 2 (by hand, after the content freeze of Story 10.3, before the invitations): the team runs the form against the playtest environment and fills it in. Sprint status is `in-progress` until part 2 is done.

## Boundaries & Constraints

**Always:**
- One row per NFR-7 case, compound lines split into atomic cases; each row names an existing test as `path::name[param]`, and every name is checked against the code.
- A case counts as covered when an automated test sends that request (API or pure engine) and asserts its refusal code, or for a non-refusal its cut, note or drop. An engine test counts, because the shell answers every engine refusal the same way (code → status and message, current view, nothing written), which `tests/test_refusals.py` and the API tests check for all codes.
- New tests are additions; no existing test is rewritten.
- The form has columns for result, who, date and device, and says how to measure: browser throttling, the phone, where the server time is read.
- No password, reset link or tester address in any file; `********` where a step shows one.

**Never:**
- Touch `kernel.py`, the `credit`, `explain` or `year` slices' code, `backend/app/cli.py`, the seeds, `shared/content` or `content/library/` (Pakke E works there in parallel).
- Run the manual checks themselves, or set Story 10.4 `done`.
- Edit generated files by hand.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Event choice for another month | Month 2 open with its event; `event_choice` sent with month 1 or 3 | 409 `wrong_month`, body carries month 2's view | Rows unchanged |
| Plan change for another month | Month 1 open; `place_activity` with the current `plan_version` and month 2 | 409 `wrong_month` with the view | Nothing placed |
| Plan change after continuing | Place built on month 1's view, sent after a continue to month 2 | 409 `wrong_month` with month 2's view | Month 1's plan unchanged |
| Action on a replaced life | Life ended early, a new start replaces it; `event_choice` names the old id | 409 `game_changed` with the new life's view | Rows unchanged |
| Refusal log lines | wrong month, unknown activity, `null` option | Refusals logged | No line holds the email or password |
| Activity before its age | Café with from-age 18y0m | Month 36: `invalid_option`; month 37: placed | — |
| One-off shift with no job | A shift offer stored for month 10, no job | `invalid_option`; with a job the same offer is placed | — |

</intent-contract>

## Code Map

- `frontend/e2e/nfr-7-coverage.md` -- NEW: the NFR-7 table (76 rows), with the level of each test and four notes.
- `frontend/e2e/manual-checks.md` -- appended section «Story 10.4»: sections A-G, the form for part 2.
- `backend/tests/game_api/test_nfr7_cases.py` -- NEW: five API tests (six with params) on `gifting` from `tests/game_api/conftest.py`, using `_past_gift`, `_play_to`, `_with_event`, `_place`, `_continue`, `assert_game_refusal`, `game_rows` from `tests/game_api/support.py`.
- `backend/app/features/work/tests/test_plan.py` -- appended `test_an_activity_before_its_age_is_refused`, the same library-variant pattern as `test_an_activity_whose_flags_dont_hold_is_refused`.
- `backend/app/features/work/tests/test_shifts.py` -- appended `test_a_shift_offered_this_month_is_refused_with_no_job`; isolates `can_offer`'s job check in `engine/shifts.py:apply_place_shift`.
- `backend/app/shared/persistence/game.py:420-427` -- read-only: the month check order (`game_changed`, `game_ended`, `wrong_month`) before the engine, so a stale plan action is `wrong_month`, not `plan_changed`.
- `backend/app/shared/api/middleware.py` -- read-only: the `app.access` line with `duration_ms`, which section F of the form reads for NFR-9.
- `docs/playtest/runbook.md` -- read-only: code list, `mark-test`, `railway run`, no deploys during play; the form points to it.
- `.docs/planning-artifacts/epics.md` -- Story 10.4 gets the split paragraph.
- `.docs/implementation-artifacts/sprint-status.yaml` -- 10.4 `in-progress`, `last_updated`.

## Tasks & Acceptance

**Execution:**
- `frontend/e2e/nfr-7-coverage.md` -- write the table -- the story's comparison, kept next to the form it belongs with.
- `backend/tests/game_api/test_nfr7_cases.py`, `backend/app/features/work/tests/test_plan.py`, `backend/app/features/work/tests/test_shifts.py` -- add the seven missing tests -- NFR-7 «each case has its own test».
- `frontend/e2e/manual-checks.md` -- add the part 2 form -- AD-20's file.
- `.docs/planning-artifacts/epics.md`, `.docs/implementation-artifacts/sprint-status.yaml` -- the split and the status.

**Acceptance Criteria:**
- Given NFR-7's list and its five non-refusals, when the table is read, then every case has a row naming a test that exists and asserts that case.
- Given the form, when a team member runs part 2, then each check has a place for result, who, date and device, and the NFR-9 and NFR-10 rows say how to measure.
- Given sprint status, when read, then 10.4 is `in-progress`.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 34 findings — high 0, medium 9, low 19, false 6, maybe-false 0
- findings:
  - `[false]` `[reject]` (intent) Engine tests stand in for API tests on about 40 rows — deliberate and stated in Design Notes: the shell answers every engine refusal the same way, which `tests/test_refusals.py` and the API rows check for all codes; NFR-7 asks for «its own automated test», not an HTTP one.
  - `[low]` `[reject]` (intent) Several rows share one «refusals in order» test asserting a generic code — each assertion in those tests is its own request varying one input; splitting them adds about 20 tests for no new behaviour.
  - `[false]` `[reject]` (intent) Row 23 covered by proving the request can't happen — the server never opens an hours offer above the limit, so no such request exists; note 1 says so.
  - `[false]` `[reject]` (intent) No e2e test mapped — the brief says «e2e der det passer»; no NFR-7 refusal is e2e-tested, and the refusals belong to the backend.
  - `[medium]` `[patch]` (intent) The form's readings of NFR-1, NFR-9 and NFR-10 lived only in the spec and the form — added to Story 10.4's split paragraph in `epics.md` (device split, restart for «asleep», emulated = «Partly», server time from `duration_ms` of a lone test user) and who decides on a failure.
  - `[false]` `[reject]` (intent) The table is in a separate file — the brief allows it with a reason, given in Design Notes.
  - `[false]` `[reject]` (intent) Process: written before the spec, uncommitted — recorded in Design Notes; committed at finalize.
  - `[low]` `[patch]` (edge) The log test's bodies carry no email or password — game bodies have no such field; row 74 now also names the four account-route log tests whose bodies do.
  - `[low]` `[patch]` (edge) Account and session refusals not checked for secrets in logs — same fix as above (`test_login.py`, `test_sign_up.py`, `test_change_password.py`, `test_delete_account.py`).
  - `[medium]` `[patch]` (edge) Others playing in the NFR-9 window break the pairing — section F now asks that nobody else plays, away from the daily check at 06:15 UTC.
  - `[low]` `[patch]` (edge) A retried or aborted request shifts the pairing — section F: if the line count and the Network count differ, the run is thrown away.
  - `[low]` `[patch]` (edge) `--since 1h` can miss the window's start — read right after, with `--since` past the start (`2h` example).
  - `[low]` `[patch]` (edge) A stale `origin/playtest` or an unmatched Vercel deploy — `git fetch` first and check Vercel's deployment shows the same commit; a «Build measured» row.
  - `[false]` `[reject]` (edge) The month-36 refusal might come from another check — the verification layer ran the default content at month 36 and the café is placed; only the age variant refuses.
  - `[low]` `[patch]` (edge) Section F had no «Device / tool» column — added, with «Window (UTC)».
  - `[low]` `[patch]` (edge) Row 2 maps a different situation with no note — note 4: an `event_choice` names no event, so the only such request is one with no open event.
  - `[medium]` `[patch]` (verification) The log test asserted only `any(...)` refusal record — it now pins the codes `wrong_month`, `wrong_month`, `invalid_option`.
  - `[low]` `[patch]` (verification) Rows 10-11 left out «same as last month» and one-off shifts — row 10 now names `[repeat_plan]` and `test_month_loop.py::test_a_plan_action_raises_plan_version_and_a_stale_one_is_plan_changed`.
  - `[medium]` `[patch]` (blind) Consequences missing: replay after the month closed, malformed request returns no progress and the device refetches — rows 75 and 76 added (`test_setup.py::test_a_replay_after_its_result_left_the_open_month_has_no_result_id`; `test_event.py::…[null]` and Vitest `game.test.ts`); the message is in row 72 via `assert_game_refusal`.
  - `[low]` `[patch]` (blind) Malformed requests leave no refusal record, hidden by `any(...)` — NFR-7 doesn't ask a malformed request for a refusal record; the pinned codes and docstring now say the 422 leaves only its access line.
  - `[low]` `[patch]` (blind) The log test's docstring named a «plan refusal» that is `wrong_month` — docstring rewritten.
  - `[low]` `[patch]` (blind) Row 2 — same as the edge finding; note 4.
  - `[low]` `[patch]` (blind) «Checked against `main` at `fdd4bf22`» is wrong for ★ rows — now names the branch and says ★ rows are this branch's tests.
  - `[medium]` `[defer]` (blind) Nothing keeps `nfr-7-coverage.md` from drifting — a CI test parsing the table is new surface; deferred.
  - `[medium]` `[defer]` (blind) NFR-9 can't be read from real playtest traffic because the access line has no action type — section F's procedure is fixed (idle window, count check, `--since`); logging the action type is a code change in `shared/api`, deferred.
  - `[low]` `[patch]` (blind) Section F/G lack fields: device, window, commit, a G row — added.
  - `[medium]` `[patch]` (blind) Form misses 320 px, 200 % zoom, the moped's text and 3.3.8 — rows added in A, the moped and echo badges in C, the paste row tagged WCAG 3.3.8.
  - `[low]` `[patch]` (blind) Rows don't carry UX-DR41/42/43 and FR-5 — tagged, and the intro lists the IDs.
  - `[medium]` `[patch]` (blind) No go/no-go rule and no way for part 2 to land — «When a row fails» and «How the results land» added (core checkpoint decides; a `Story 10.4:` PR sets `done`).
  - `[medium]` `[patch]` (blind) «Before you start» could delete the daily check's account — it now says never use or delete it, and how many addresses are needed.
  - `[low]` `[patch]` (blind) Level labels inconsistent (rows 17, 37) — the intro now says a row's level is its first test's, and the API test is named first where it covers the whole case.
  - `[low]` `[patch]` (blind) «The five cases» heading over six rows — a line under the heading explains the split.
  - `[low]` `[patch]` (blind) Section E gaps: emulated result, which first screen, who restarts — emulated is «Partly: emulated», the first visit is `/`, a team member with Railway access restarts before the invitations.
  - `[low]` `[reject]` (blind) The spec's verification commands are inconsistent — the fix edits this spec.

## Design Notes

**Where the table lives.** In its own file next to `manual-checks.md`, `frontend/e2e/nfr-7-coverage.md`, not inside the form: the form is filled in by hand per playtest, while the table is a living map that changes with the tests (a story that adds a refusal adds a row). Mixing them would make the form 76 rows longer to print and fill. The form links to it. The table is also copied below, as the brief asked for it in the spec.

**Engine tests count.** NFR-7 asks for «its own automated test» per case, and the spine (Conventions, Tests) for «one automated test per NFR-7 refusal case». Asking for an API test per case would add about 30 HTTP tests that only re-prove the shell's one mapping; the engine test is the case's own test. Where an API test exists, the table names it first.

**Row 23 (hours offer above the cap).** The build never opens an hours offer above the weekly limit, so this request can't be made with an open offer; a yes to the limit's «nei» is `offer_not_open`. The table notes it; it is no deviation, since the server never accepts it.

**Device runs.** A whole life takes about an hour and the playtest has no month-59 users (seeding is `local`/`ci` only), so each device creates its user and plays the first three months, any device plays on to month 58, and the device plays months 59-60 and the ending. Every main screen is visited on each device. This is how the form reads NFR-1's «main flow from creating a user to the ending»; Story 10.4 in `epics.md` names this reading and the three below it.

**Server time.** The access line has `duration_ms` but not the action type, so section F plays a test user alone, reads `railway logs --json`, and pairs the n-th `POST /api/game/actions` line with the n-th request in the Network panel to keep the continues. No code change: the spine's Logging row («server time per month process+save is logged») holds.

**Server asleep.** Serverless is off (AD-14), so the wake-up is seen by restarting `backend` before the testers start.

**Deviation from the workflow.** The tests and files were written in the planning session while the gaps were mapped, before this spec existed, instead of by a separate implementation subagent; the review step runs on the diff as usual.

## NFR-7 coverage table

A copy of `frontend/e2e/nfr-7-coverage.md` as of this spec; the file is the one kept up to date.

### Refusals

#### Turn and month

| #   | Case                                                                                                     | Test                                                                                                                                                                                                                                                                                                                       | Level  |
| --- | -------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------ |
| 1   | A choice for a month that isn't the current one                                                          | ★ `tests/game_api/test_nfr7_cases.py::test_an_event_choice_for_a_month_that_isnt_open_is_wrong_month_with_the_view[1]` and `[3]`                                                                                                                                                                                           | API    |
| 2   | A choice for an event that isn't the current one                                                         | `tests/game_api/test_event.py::test_an_event_choice_with_no_event_this_month_is_already_chosen` (see note 4)                                                                                                                                                                                                               | API    |
| 3   | A money action for a month that isn't the current one                                                    | `tests/game_api/test_money.py::test_a_stale_ended_or_repeated_transfer`                                                                                                                                                                                                                                                    | API    |
| 4   | Continuing before the month's real choice is made                                                        | `tests/game_api/test_continue.py::test_continue_before_the_months_choice_is_cannot_continue_with_the_view`                                                                                                                                                                                                                 | API    |
| 5   | Continuing with a crisis unfinished                                                                      | `tests/test_crisis_month.py::test_continue_while_the_crisis_is_open_is_refused_with_the_crisis_step`                                                                                                                                                                                                                       | Engine |
| 6   | A second real choice in the same month                                                                   | `tests/game_api/test_event.py::test_a_second_event_choice_is_already_chosen_and_a_double_tap_replays`                                                                                                                                                                                                                      | API    |
| 7   | A month-plan change for a month that isn't the current one                                               | ★ `tests/game_api/test_nfr7_cases.py::test_a_plan_change_for_a_month_that_isnt_open_is_wrong_month_with_the_view`                                                                                                                                                                                                          | API    |
| 8   | A month-plan change after the player has continued                                                       | ★ `tests/game_api/test_nfr7_cases.py::test_a_plan_change_after_continuing_is_wrong_month_with_the_view`                                                                                                                                                                                                                    | API    |
| 9   | Continuing with a plan that changed since the device loaded it                                           | `tests/game_api/test_continue.py::test_a_stale_continue_is_refused_with_the_view[stale-plan]`                                                                                                                                                                                                                              | API    |
| 10  | Placing in the month plan with a plan that changed: an activity, a one-off shift or «same as last month» | `tests/game_api/test_work.py::test_a_plan_action_from_an_older_plan_is_plan_changed_with_the_view[place_activity]`; «same as last month»: `[repeat_plan]` of the same test; a shift, like every plan action: `app/shared/tests/test_month_loop.py::test_a_plan_action_raises_plan_version_and_a_stale_one_is_plan_changed` | API    |
| 11  | Removing an activity with a plan that changed                                                            | `tests/game_api/test_work.py::test_a_plan_action_from_an_older_plan_is_plan_changed_with_the_view[remove_activity]`                                                                                                                                                                                                        | API    |
| 12  | A choice after the game has ended                                                                        | `tests/game_api/test_continue.py::test_month_60_completes_the_life_and_later_actions_are_game_ended`                                                                                                                                                                                                                       | API    |
| 13  | A choice in a playthrough that no longer exists                                                          | ★ `tests/game_api/test_nfr7_cases.py::test_an_action_on_a_life_a_new_one_replaced_is_game_changed_with_the_new_view`; an unknown id: `tests/game_api/test_setup.py::test_a_gift_choice_for_another_month_or_playthrough_is_refused`                                                                                        | API    |

#### Options and offers

| #   | Case                                                 | Test                                                                                                                                                                                                 | Level  |
| --- | ---------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------ |
| 14  | An option that wasn't offered                        | `tests/game_api/test_event.py::test_an_event_option_outside_the_list_is_invalid_option[9]`                                                                                                           | API    |
| 15  | An option shown as unavailable (money missing)       | `tests/game_api/test_event.py::test_an_option_the_account_cant_cover_is_invalid_option_and_saves_nothing`                                                                                            | API    |
| 16  | An option shown as unavailable (a condition not met) | `app/features/phone/tests/test_options.py::test_a_missing_condition_is_blocked_with_its_line_and_refused`                                                                                            | Engine |
| 17  | An option that hasn't unlocked yet                   | `tests/game_api/test_work.py::test_a_job_before_it_opens_is_an_invalid_option`; by age: `app/features/phone/tests/test_options.py::test_too_early_is_locked_with_its_age_and_refused`                | API    |
| 18  | A drawn offer taken after its month                  | `tests/test_moped_gift.py::test_a_month_later_the_gift_has_run_out_and_is_refused`; an employer offer: `app/features/work/tests/test_offers.py::test_an_unanswered_offer_lapses_when_its_month_ends` | Engine |
| 19  | A dated offer after its last day: the experience     | `app/features/phone/tests/test_options.py::test_after_its_last_month_it_is_expired_off_the_bank_and_refused`                                                                                         | Engine |
| 20  | A dated offer after its last day: a summer job       | `app/features/work/tests/test_summer.py::test_it_is_refused_outside_its_offer_months`                                                                                                                | Engine |
| 21  | The paid car licence before the draw                 | `tests/test_car.py::test_before_the_draw_the_paid_licence_is_refused`                                                                                                                                | Engine |
| 22  | The paid car licence after a gift                    | `tests/test_car.py::test_after_a_gift_the_paid_licence_is_refused`                                                                                                                                   | Engine |

#### Money, credit and work

| #   | Case                                                              | Test                                                                                                                                                                                                 | Level  |
| --- | ----------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------ |
| 23  | Accepting an hours offer that would go above rule 10 or 173 h     | `app/features/work/tests/test_offers.py::test_more_stops_at_the_limit_37_5_39_5_40_then_no` and `::test_a_no_arrives_with_its_message_and_is_never_open` (see note 1)                                | Engine |
| 24  | Accepting extra shifts that would go above rule 10 or 173 h       | `app/features/work/tests/test_offers.py::test_an_extra_shift_yes_after_an_hours_yes_to_the_limit_is_refused`                                                                                         | Engine |
| 25  | Placing a one-off shift that would go above rule 10 or 173 h      | `app/features/work/tests/test_shifts.py::test_worked_example_29_c2_the_173_h_cap_out_of_school`; rule 10 in school: `::test_worked_example_29_c_two_4_h_shifts_fit_at_15_and_a_third_is_refused`     | Engine |
| 26  | An hours request while one is pending                             | `tests/game_api/test_work.py::test_asking_for_hours_refuses_no_job_then_a_second_request_over_http`                                                                                                  | API    |
| 27  | An hours request while an hours offer is open                     | `app/features/work/tests/test_offers.py::test_asking_refuses_wrong_step_no_job_and_a_second_request`                                                                                                 | Engine |
| 28  | An answer to an hours offer that isn't open                       | `tests/game_api/test_work.py::test_answering_and_ending_refuse_what_isnt_open_over_http`                                                                                                             | API    |
| 29  | A loan term that isn't allowed                                    | `app/features/credit/tests/test_loan.py::test_take_loan_refusals_in_order`; the quote: `tests/test_loan_quote.py::test_a_bad_parameter_is_invalid_input`                                             | Engine |
| 30  | A loan amount below NOK 5,000                                     | `app/features/credit/tests/test_loan.py::test_take_loan_refusals_in_order`                                                                                                                           | Engine |
| 31  | A loan amount above what the player can borrow                    | `app/features/credit/tests/test_loan.py::test_take_loan_refusals_in_order`; with a payment plan: `app/features/credit/tests/test_plan.py::test_a_loan_can_be_taken_only_below_the_cap_less_the_plan` | Engine |
| 32  | A loan amount not in steps of NOK 1,000                           | `app/features/credit/tests/test_loan.py::test_take_loan_refusals_in_order` and `::test_a_refused_take_leaves_the_game_unchanged`                                                                     | Engine |
| 33  | A loan before the 18th birthday                                   | `tests/test_loan_quote.py::test_an_ineligible_player_gets_take_loans_refusal[36-8452-0-422-invalid_option]`                                                                                          | API    |
| 34  | A credit card before the 18th birthday                            | `app/features/credit/tests/test_credit_engine.py::test_take_card_refusals_in_order`                                                                                                                  | Engine |
| 35  | A card with no steady wage                                        | `app/features/credit/tests/test_credit_engine.py::test_take_card_refusals_in_order`                                                                                                                  | Engine |
| 36  | A loan with no steady wage                                        | `tests/test_loan_quote.py::test_an_ineligible_player_gets_take_loans_refusal[37-0-0-409-no_steady_wage]`                                                                                             | API    |
| 37  | A loan in months 59-60                                            | `app/features/credit/tests/test_loan.py::test_take_loan_refusals_in_order` (59 and 60); `tests/test_loan_quote.py::test_an_ineligible_player_gets_take_loans_refusal[59-8452-0-422-invalid_option]`  | Engine |
| 38  | Turning card use on while a payment plan blocks the card          | `app/features/credit/tests/test_plan.py::test_turning_card_use_on_while_a_plan_runs_is_refused`                                                                                                      | Engine |
| 39  | An extra card payment above the card balance                      | `app/features/credit/tests/test_credit_engine.py::test_an_extra_payment_above_the_balance_or_the_money_is_refused`                                                                                   | Engine |
| 40  | A fixed card payment below the current minimum                    | `app/features/credit/tests/test_credit_engine.py::test_a_fixed_amount_on_10943_refuses_300_and_450_and_takes_400`                                                                                    | Engine |
| 41  | A fixed card payment not in steps of NOK 100                      | `app/features/credit/tests/test_credit_engine.py::test_a_fixed_amount_on_10943_refuses_300_and_450_and_takes_400`                                                                                    | Engine |
| 42  | A BSU deposit when the year's cap is used up                      | `tests/game_api/test_money.py::test_a_deposit_when_the_cap_is_used_is_refused_with_the_view`                                                                                                         | API    |
| 43  | A BSU deposit after the BSU has closed                            | `tests/game_api/test_money.py::test_a_withdrawal_pays_out_closes_the_bsu_and_locks_the_deposit`                                                                                                      | API    |
| 44  | The experience when available money after debt is below its price | `app/features/phone/tests/test_options.py::test_debt_counts_against_the_experience` (see note 2)                                                                                                     | Engine |

#### Belongings

| #   | Case                                                | Test                                                                                       | Level  |
| --- | --------------------------------------------------- | ------------------------------------------------------------------------------------------ | ------ |
| 45  | Selling something the player doesn't have (a moped) | `tests/test_moped.py::test_selling_with_no_moped_is_refused_and_shows_no_owned_row`        | Engine |
| 46  | Using something the player doesn't have (the car)   | `tests/test_car.py::test_without_the_licence_borrowing_is_refused`                         | Engine |
| 47  | A second moped                                      | `tests/test_moped.py::test_a_second_moped_is_refused_and_no_rows_show`                     | Engine |
| 48  | A moped without a licence                           | `tests/test_moped.py::test_without_the_licence_the_rows_are_blocked_and_buying_is_refused` | Engine |

#### Month plan and activities

| #   | Case                                                          | Test                                                                                                               | Level  |
| --- | ------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ | ------ |
| 49  | An activity with no empty slot left                           | `app/features/work/tests/test_plan.py::test_with_every_evening_filled_placing_is_refused_and_the_list_says_why`    | Engine |
| 50  | An activity whose invitation came in another month            | `app/features/work/tests/test_live.py::test_an_invited_activity_can_be_placed_in_its_month_only`                   | Engine |
| 51  | An activity that hasn't unlocked yet                          | ★ `app/features/work/tests/test_plan.py::test_an_activity_before_its_age_is_refused`                               | Engine |
| 52  | An activity its flags rule out                                | `app/features/work/tests/test_plan.py::test_an_activity_whose_flags_dont_hold_is_refused`                          | Engine |
| 53  | The same activity twice in a month                            | `tests/game_api/test_work.py::test_a_plan_action_that_fails_its_checks_is_invalid_option`                          | API    |
| 54  | An activity the player can't pay for on top of what's planned | `app/features/work/tests/test_plan.py::test_the_paying_check_counts_the_activities_already_placed`                 | Engine |
| 55  | A one-off shift with no job                                   | ★ `app/features/work/tests/test_shifts.py::test_a_shift_offered_this_month_is_refused_with_no_job`                 | Engine |
| 56  | A one-off shift not offered this month                        | `app/features/work/tests/test_shifts.py::test_the_place_refusals`                                                  | Engine |
| 57  | The same one-off shift twice                                  | `app/features/work/tests/test_shifts.py::test_the_place_refusals`                                                  | Engine |
| 58  | Any one-off shift in month 60                                 | `app/features/work/tests/test_shifts.py::test_worked_example_29_e_month_59_is_paid_in_60_and_month_60_offers_none` | Engine |

#### Access and format

| #   | Case                                           | Test                                                                                                                                                                            | Level |
| --- | ---------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----- |
| 59  | A request for another player's game            | `tests/test_isolation.py::test_an_action_on_the_other_players_game_is_game_changed`                                                                                             | API   |
| 60  | An amount that isn't in whole kroner           | `tests/game_api/test_money.py::test_a_zero_negative_or_fractional_amount_is_refused_with_the_view[12.5-amount_not_whole]`                                                       | API   |
| 61  | An amount of zero or below                     | `tests/game_api/test_money.py::test_a_zero_negative_or_fractional_amount_is_refused_with_the_view[0-amount_not_positive]` and `[-5-amount_not_positive]`                        | API   |
| 62  | An amount outside the option's allowed range   | `tests/game_api/test_money.py::test_a_transfer_above_the_source_is_out_of_range_with_the_view`                                                                                  | API   |
| 63  | A malformed request: a field left out          | `tests/game_api/test_event.py::test_a_bad_event_body_is_invalid_input_on_the_option[omitted]`                                                                                   | API   |
| 64  | A malformed request: a field set to `null`     | `tests/game_api/test_event.py::test_a_bad_event_body_is_invalid_input_on_the_option[null]`; both apart: `tests/test_api_errors.py::test_null_and_omitted_fields_are_told_apart` | API   |
| 65  | A malformed request: a value of the wrong type | `tests/game_api/test_event.py::test_a_bad_event_body_is_invalid_input_on_the_option[string]`                                                                                    | API   |

### The five cases that aren't refusals

Six rows: the fifth case, the dropped activity, is split into «can't pay» and «no longer eligible».

| #   | Case                                                                            | Test                                                                                                                                                                                                                                                | Level  |
| --- | ------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------ |
| 66  | A BSU deposit above the year's cap left is cut to fit                           | `tests/game_api/test_money.py::test_a_deposit_above_the_cap_left_is_cut_with_a_note`                                                                                                                                                                | API    |
| 67  | A summer job offer above the monthly cap is cut to fit                          | `app/features/work/tests/test_summer.py::test_a_30_hour_job_cuts_it_to_43_hours_with_a_note`                                                                                                                                                        | Engine |
| 68  | A summer job cut to 0 h by a later hours change is cancelled with a note        | `app/features/work/tests/test_summer.py::test_a_cut_to_0_hours_cancels_it_with_a_note`                                                                                                                                                              | Engine |
| 69  | A card purchase that doesn't fit is paid from the current account, then savings | `tests/test_card_use.py::test_an_event_purchase_that_doesnt_fit_is_paid_whole_from_the_accounts_and_declined`; the order: `app/shared/tests/test_ledger_card.py::test_worked_example_27b_a_concert_that_doesnt_fit_is_paid_whole_from_the_accounts` | Engine |
| 70  | A planned activity the player can no longer pay for is dropped with a note      | `app/features/work/tests/test_live.py::test_one_that_cant_be_paid_is_dropped_with_what_was_missing_and_the_next_one_paid`                                                                                                                           | Engine |
| 71  | A planned activity the player is no longer eligible for is dropped with a note  | `app/features/work/tests/test_live.py::test_one_whose_flag_was_cleared_is_dropped_as_not_available_with_no_money_or_record`                                                                                                                         | Engine |

### The consequences

| #   | Consequence                                                                          | Test                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          | Level |
| --- | ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----- |
| 72  | Every refusal code has a message and a status, and the body carries the current view | `tests/test_refusals.py::test_every_engine_refusal_has_an_error_code_a_message_and_a_status`, and every API row above                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | API   |
| 73  | A repeated request applies once and returns the same result                          | `tests/game_api/test_continue.py::test_the_same_continue_twice_opens_one_month`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | API   |
| 74  | Refusals are logged without the email address or the password                        | ★ `tests/game_api/test_nfr7_cases.py::test_no_log_line_of_a_refused_game_action_holds_the_email_or_the_password`; the fields: `tests/game_api/test_start.py::test_game_refusals_are_logged_with_the_user_and_the_code`; the account routes, whose bodies hold the email and password: `tests/test_login.py::test_no_log_line_holds_the_email_or_password`, `tests/test_sign_up.py::test_no_log_line_holds_email_password_or_nickname`, `tests/test_change_password.py::test_no_log_line_holds_the_email_or_a_password`, `tests/test_delete_account.py::test_no_log_line_holds_the_email_password_or_nickname` | API   |
| 75  | A repeated request after its month has closed shows the current progress             | `tests/game_api/test_setup.py::test_a_replay_after_its_result_left_the_open_month_has_no_result_id`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           | API   |
| 76  | A malformed request returns no progress, and the device then fetches it              | `tests/game_api/test_event.py::test_a_bad_event_body_is_invalid_input_on_the_option[null]` (`state` is `null`); the device: `frontend/src/shared/api/game.test.ts`, «a refusal with state null never touches the store, and asks GET /api/game once» (Vitest)                                                                                                                                                                                                                                                                                                                                                 | API   |

### Notes

1. **Row 23.** The server never opens an hours offer above the limit: «Mer» stops at the
   weekly limit (37.5 → 39.5 → 40) and then arrives as a «nei», and a yes to a «nei» is
   `offer_not_open`. So the request NFR-7 names can't be made with an open offer, and the
   tests pin both halves.
2. **Row 44.** The test sets the debt through a stub (`goals.debt`), so it shows that debt
   counts against the price for any debt, a loan payout included, without taking a loan
   first.
3. Row 68 stores the 40 h job straight into the state instead of answering an employer
   offer first. The cancel happens at July's income step from the hours then, whatever
   changed them, so the test covers the case.
4. **Row 2.** An `event_choice` names no event, only its option, so a choice can't name an
   event other than the current one. The only way to send one is when this month's event is
   already answered or none is open, which the test sends (`already_chosen`).

## Verification

**Commands:**
- `cd backend && APP_ENV=local PUBLIC_BASE_URL=http://localhost:3000 DATABASE_URL=postgresql://lifemode:********@127.0.0.1:5432/lifemode_f2 uv run pytest tests/game_api/test_nfr7_cases.py -q` -- expected: 6 passed
- `cd backend && uv run pytest app/features/work/tests/test_plan.py app/features/work/tests/test_shifts.py -q` -- expected: all pass
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache` -- expected: clean
- `cd frontend && npx prettier@3.10.1 --check e2e/` -- expected: clean
- Every `path::name` in `frontend/e2e/nfr-7-coverage.md` resolves to a `def name(` in that file -- expected: none missing

## Auto Run Result

**Summary.** Part 1 of Story 10.4 (the repo part). NFR-7's list is mapped to the tests in `frontend/e2e/nfr-7-coverage.md` (76 rows, copied above), seven rows that had no test got one, and `frontend/e2e/manual-checks.md` has the form for part 2. Story 10.4 stays `in-progress` in `sprint-status.yaml` until part 2, the hand run after the freeze, is filled in; this spec's `done` means the build-auto run for part 1 is finished.

**Files.**
- `frontend/e2e/nfr-7-coverage.md` -- new: the NFR-7 table.
- `frontend/e2e/manual-checks.md` -- the Story 10.4 form (sections A-G).
- `backend/tests/game_api/test_nfr7_cases.py` -- new: five API tests (six with params).
- `backend/app/features/work/tests/test_plan.py`, `test_shifts.py` -- one appended test each.
- `.docs/planning-artifacts/epics.md` -- Story 10.4's split and the form's readings.
- `.docs/implementation-artifacts/sprint-status.yaml` -- 10.4 `in-progress`.

**Review.** 34 findings: 24 patched (7 medium, 17 low), 2 deferred (medium), 8 rejected (6 false, 2 low; reasons in the log). Follow-up review: `true` (seven medium entries patched on a first pass). The unverified risk: the rewritten section F procedure, the new rules on failures and landing, and rows 75-76 were written after the review and haven't had a fresh read; none changes production code.

**Verification.** `pytest tests/game_api/test_nfr7_cases.py app/features/work/tests/test_plan.py app/features/work/tests/test_shifts.py` 63 passed (DB on a private test database); `ruff check`, `ruff format --check` and `lint-imports` clean; `prettier --check e2e/` clean; every `path::name` in the table resolves to a `def`. The full suite and Playwright weren't run locally (CI runs them).

**Residual risks.** The form is untested until part 2 runs; the NFR-9 procedure depends on an idle window (deferred item 2).
