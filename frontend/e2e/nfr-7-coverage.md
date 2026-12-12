# NFR-7 coverage: every refusal and non-refusal and its test (Story 10.4)

Story 10.4 compares NFR-7's list (PRD, «NFR-7: Robust against wrong input») with the
automated tests. Each line of the list is one row here, split where one line holds several
cases. The test named is the one that sends that request and asserts the refusal code (or,
for the five non-refusals, the cut, the note or the drop). Paths are from `backend/`; a
`[id]` is the pytest parameter. Checked on 2026-12-12 on the branch `story/10.4-manuelle-sjekker` (from `main` at `fdd4bf22`); the ★ rows are tests this branch adds.

**Level.** «API» sends the request through the real app on Postgres and checks the status,
the code, the view in the body and that the rows didn't change (`assert_game_refusal` and
`game_rows` in `tests/game_api/support.py`). «Engine» applies the action to the pure engine
and asserts the `ActionRefused` code. An engine refusal reaches the player the same way for
every code: the shell maps it to its status and message and answers with the current view
before anything is written, which `tests/test_refusals.py` and the API rows check once for
all codes. So an engine test counts as the case's own test. A row's level is its first test's; where an API test covers the whole case, it is named first.

**New in Story 10.4** (marked ★): the cases no test sent before.

Keep this file up to date: a story that adds or changes a refusal adds its row here.

**Checked in CI.** `backend/tests/test_nfr7_coverage.py` reads the Test column and fails,
naming the row, when a named file or test is gone, a row can't be read, or the rows aren't
numbered 1..N in order. A pytest node id must be one pytest collects. A test named without
a `[id]` passes if any of its parameters is collected. `::test_b` is another test in the
same file, and `[3]` another parameter of the test before it. The «title» after a
`frontend/…` file must be the title of an `it(` or `test(` call in it, outside a comment;
a title with «» of its own is written as is, ««Året ›» opens the year», so they must pair
up. A row must start with its number. A rename or a deletion updates the row in the same
PR. Run it with
`cd backend && uv run pytest tests/test_nfr7_coverage.py`.

## Refusals

### Turn and month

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

### Options and offers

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

### Money, credit and work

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

### Belongings

| #   | Case                                                | Test                                                                                       | Level  |
| --- | --------------------------------------------------- | ------------------------------------------------------------------------------------------ | ------ |
| 45  | Selling something the player doesn't have (a moped) | `tests/test_moped.py::test_selling_with_no_moped_is_refused_and_shows_no_owned_row`        | Engine |
| 46  | Using something the player doesn't have (the car)   | `tests/test_car.py::test_without_the_licence_borrowing_is_refused`                         | Engine |
| 47  | A second moped                                      | `tests/test_moped.py::test_a_second_moped_is_refused_and_no_rows_show`                     | Engine |
| 48  | A moped without a licence                           | `tests/test_moped.py::test_without_the_licence_the_rows_are_blocked_and_buying_is_refused` | Engine |

### Month plan and activities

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

### Access and format

| #   | Case                                           | Test                                                                                                                                                                            | Level |
| --- | ---------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----- |
| 59  | A request for another player's game            | `tests/test_isolation.py::test_an_action_on_the_other_players_game_is_game_changed`                                                                                             | API   |
| 60  | An amount that isn't in whole kroner           | `tests/game_api/test_money.py::test_a_zero_negative_or_fractional_amount_is_refused_with_the_view[12.5-amount_not_whole]`                                                       | API   |
| 61  | An amount of zero or below                     | `tests/game_api/test_money.py::test_a_zero_negative_or_fractional_amount_is_refused_with_the_view[0-amount_not_positive]` and `[-5-amount_not_positive]`                        | API   |
| 62  | An amount outside the option's allowed range   | `tests/game_api/test_money.py::test_a_transfer_above_the_source_is_out_of_range_with_the_view`                                                                                  | API   |
| 63  | A malformed request: a field left out          | `tests/game_api/test_event.py::test_a_bad_event_body_is_invalid_input_on_the_option[omitted]`                                                                                   | API   |
| 64  | A malformed request: a field set to `null`     | `tests/game_api/test_event.py::test_a_bad_event_body_is_invalid_input_on_the_option[null]`; both apart: `tests/test_api_errors.py::test_null_and_omitted_fields_are_told_apart` | API   |
| 65  | A malformed request: a value of the wrong type | `tests/game_api/test_event.py::test_a_bad_event_body_is_invalid_input_on_the_option[string]`                                                                                    | API   |

## The five cases that aren't refusals

Six rows: the fifth case, the dropped activity, is split into «can't pay» and «no longer eligible».

| #   | Case                                                                            | Test                                                                                                                                                                                                                                                | Level  |
| --- | ------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------ |
| 66  | A BSU deposit above the year's cap left is cut to fit                           | `tests/game_api/test_money.py::test_a_deposit_above_the_cap_left_is_cut_with_a_note`                                                                                                                                                                | API    |
| 67  | A summer job offer above the monthly cap is cut to fit                          | `app/features/work/tests/test_summer.py::test_a_30_hour_job_cuts_it_to_43_hours_with_a_note`                                                                                                                                                        | Engine |
| 68  | A summer job cut to 0 h by a later hours change is cancelled with a note        | `app/features/work/tests/test_summer.py::test_a_cut_to_0_hours_cancels_it_with_a_note`                                                                                                                                                              | Engine |
| 69  | A card purchase that doesn't fit is paid from the current account, then savings | `tests/test_card_use.py::test_an_event_purchase_that_doesnt_fit_is_paid_whole_from_the_accounts_and_declined`; the order: `app/shared/tests/test_ledger_card.py::test_worked_example_27b_a_concert_that_doesnt_fit_is_paid_whole_from_the_accounts` | Engine |
| 70  | A planned activity the player can no longer pay for is dropped with a note      | `app/features/work/tests/test_live.py::test_one_that_cant_be_paid_is_dropped_with_what_was_missing_and_the_next_one_paid`                                                                                                                           | Engine |
| 71  | A planned activity the player is no longer eligible for is dropped with a note  | `app/features/work/tests/test_live.py::test_one_whose_flag_was_cleared_is_dropped_as_not_available_with_no_money_or_record`                                                                                                                         | Engine |

## The consequences

| #   | Consequence                                                                          | Test                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          | Level |
| --- | ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----- |
| 72  | Every refusal code has a message and a status, and the body carries the current view | `tests/test_refusals.py::test_every_engine_refusal_has_an_error_code_a_message_and_a_status`, and every API row above                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | API   |
| 73  | A repeated request applies once and returns the same result                          | `tests/game_api/test_continue.py::test_the_same_continue_twice_opens_one_month`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | API   |
| 74  | Refusals are logged without the email address or the password                        | ★ `tests/game_api/test_nfr7_cases.py::test_no_log_line_of_a_refused_game_action_holds_the_email_or_the_password`; the fields: `tests/game_api/test_start.py::test_game_refusals_are_logged_with_the_user_and_the_code`; the account routes, whose bodies hold the email and password: `tests/test_login.py::test_no_log_line_holds_the_email_or_password`, `tests/test_sign_up.py::test_no_log_line_holds_email_password_or_nickname`, `tests/test_change_password.py::test_no_log_line_holds_the_email_or_a_password`, `tests/test_delete_account.py::test_no_log_line_holds_the_email_password_or_nickname` | API   |
| 75  | A repeated request after its month has closed shows the current progress             | `tests/game_api/test_setup.py::test_a_replay_after_its_result_left_the_open_month_has_no_result_id`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           | API   |
| 76  | A malformed request returns no progress, and the device then fetches it              | `tests/game_api/test_event.py::test_a_bad_event_body_is_invalid_input_on_the_option[null]` (`state` is `null`); the device: `frontend/src/shared/api/game.test.ts`, «a refusal with state null never touches the store, and asks GET /api/game once» (Vitest)                                                                                                                                                                                                                                                                                                                                                 | API   |

## Notes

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
