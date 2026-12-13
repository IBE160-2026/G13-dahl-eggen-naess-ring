---
title: 'Fiks: the group decisions of 2026-12-13 (#497, #416, #246, #502, #411)'
type: 'bugfix'
created: '2026-12-13'
status: 'in-progress'
baseline_commit: '44c51545fbfd62fbde3fbc903e621d8a8eca79ec'
route: 'dispatch'
review_loop_iteration: 0
context: []
warnings: ['multiple-goals']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Five open issues got a group decision on 2026-12-13 and are small enough for one fix package before the playtest: month 37 shows four «Forenklet» notes in a row (#497); the extra-shift offer's real yearly chance is below `extra_shift_chance` (#416 point 2); someone else's failed logins can end a player's session during deletion or a password change (#246); three follow-ups can still be dropped `no_fit` when crises push them out (#502); and a planned activity the card declines is paid from the accounts with no «Kortet ble avvist» (#411 point 1).

**Approach:** One PR, one commit per issue, as the caller asked (the five goals are independent but small; keeping them together is the group's choice). Decisions, made headless and recorded here:
- **#497:** D21 and D5 become active when the loan's first offer month has come (M-130, month 49 in v1 and test-v1), or while a consumer loan runs (`has_consumer_loan`): a player who takes the loan from the bank before month 49 still gets the loan's notes. D4 stays from month 37 (it covers the card too). The month comes from a new pure helper in `unlocks.py` (only that module reads the table's months).
- **#416:** the year's chance is drawn as before. While the year's offer is due and hasn't come, each month where the offer can apply draws among the months left of the year (to month 59 at most); the offer comes when the draw picks this month. A month where it can't apply draws nothing, so the offer moves on to the next month that can. A year whose last candidate month can apply always gets its offer, so the real chance equals `extra_shift_chance` unless the job ends (or the limit is reached) for the rest of the year. The number stays 0.5 (tuning is #48).
- **#246:** while the (address, network) pair is paused, deletion and password change answer `429 rate_limited` and keep the session. A wrong password that reaches the limit (`at_limit`) is an ordinary `403 wrong_password` (counted; the next attempt is paused). No path ends the session at the limit any more. Guessing on a shared PC left logged in is then limited exactly as on the login form (10 per 15 minutes, then a pause).
- **#502:** E-241, E-243 and E-288 run to 19y11m, version 2, as #488 did for E-201/E-203/E-205. E-281 stays as it is (its own comment says a drop is fine).
- **#411 point 1:** `AppliedActivity` stores `card_declined`; a `work` fact tells `credit` the lived month had one, and the month summary's existing «Kortet ble avvist» row (T-526, T-525) shows for it too. No new text. Points 2 and 3 go to `deferred-work.md` until after the playtest.

## Boundaries & Constraints

**Always:** Docs that state the old behaviour change in the same PR (PRD FR-4, addendum edge case 36, spine AD-10, epics 1.7/1.10/6.6/7.2/7.3/9.3, EXPERIENCE). `content check` keeps 0 errors and 0 failed gates. Regenerate `kernel_order.txt`, `openapi.json` and the API types with the repo's commands; view fixtures if `test_seed.py` would see a change.

**Never:** change `extra_shift_chance` or any other config number; add texts; touch E-281; edit `sprint-status.yaml`; build #411 points 2-3.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior |
|----------|--------------|---------------------------|
| Month 37 bank | card and loan rows open | D11, D4 on the bank; no D21, D5 |
| Month 49 bank | M-130's month | D21, D5 after D4 |
| Loan taken in month 40 | `has_consumer_loan` | D21, D5 from then |
| Extra shifts, a job all year | chance hit | the offer comes in exactly one month of the year |
| Extra shifts, job from mid-year | chance hit | the offer comes in a month the job runs |
| Delete / password, pair paused | right or wrong password | `429 rate_limited`, session kept, nothing counted |
| Delete / password, at limit | wrong password | `403 wrong_password`, session kept; next is `429` |
| Activity declined by the card | card on, no room | next month's summary has «Kortet ble avvist» |

</frozen-after-approval>

## Code Map

- `backend/app/features/explain/engine/disclosures.py` -- `TRIGGERS` D21/D5; `_Now` gets `offered(option)`; module docstring.
- `backend/app/shared/engine/unlocks.py` -- add `has_been_offered(row, month)` (first offer month reached; falls back to `has_opened` for a row with no offers).
- `backend/app/features/explain/tests/test_explain.py:868` -- test locking D11, D4, D21, D5 at 37; rewrite.
- `backend/app/features/work/engine/offers.py` -- `_drawn_month`, `apply_employer_offers`, docstring; `extra_shift_terms` = "can apply".
- `backend/app/shared/engine/draws.py:110` -- `extra_shift_month_key` docstring/key.
- `backend/app/features/work/tests/test_offers.py` -- `_forced`, `test_the_year_draws_are_stored_at_its_first_month_and_only_with_a_job`.
- `backend/app/features/account/api.py:389-505` -- `paused`/`at_limit` branches, docstrings, `responses` (401/429).
- `backend/app/features/account/sessions_api.py:89` -- docstring.
- `backend/tests/test_delete_account.py:249-320`, `backend/tests/test_change_password.py` -- limit tests.
- `frontend/src/shared/api/client.ts:155-172` -- doc comments; sheets already show the server's message for any other refusal.
- `content/library/v1/events/E-241.yaml`, `E-243.yaml`, `E-288.yaml`; `backend/tests/test_content_for_freeze.py` `WIDENED`.
- `backend/app/features/work/engine/section.py:136` -- `AppliedActivity.card_declined: bool = False`.
- `backend/app/features/work/engine/live.py` -- set it from the ledger's last entry after `pay`.
- `backend/app/features/work/engine/facts.py`, `contrib.py` -- fact `activity_card_declined` (order 144).
- `backend/app/features/credit/engine/view.py:788` -- `build_declined_row` also reads the fact.

## Tasks & Acceptance

**Execution:**
- [ ] #497: helper, trigger, test, docs (PRD as-built line, epics 7.3/9.3, EXPERIENCE row).
- [ ] #416: hazard draw, tests, docstrings, spine/epics 6.6 note, `deferred-work.md:523` resolved.
- [ ] #246: api branches, tests, PRD FR-4 + addendum 36, spine AD-10 + error table, epics 1.7/1.10 AC, openapi + API types.
- [ ] #502: three YAMLs + `WIDENED`; content check before/after.
- [ ] #411: field, fact, row, tests, kernel_order, docs (epics 7.2, EXPERIENCE), `deferred-work.md` points 2-3.

**Acceptance Criteria:**
- Given each matrix row, the targeted tests pass; `content check` has 0 errors and 0 failed gates.

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache` -- clean
- `uv run pytest app/features/explain/tests/test_explain.py app/features/work/tests app/features/credit/tests tests/test_content_for_freeze.py tests/test_kernel.py tests/test_openapi.py` -- pass
- `uv run python -m app.cli content check` -- 0 errors, 0 failed gates
