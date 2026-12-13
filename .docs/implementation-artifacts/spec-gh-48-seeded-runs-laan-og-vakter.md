---
title: 'Fiks: the seeded runs borrow and take shifts (retro actions J1 and F3, #48)'
type: 'feature'
created: '2026-12-13'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
warnings: ['multiple-goals']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The content check's whole-life seeded runs (`backend/app/seeded_runs.py`) never hold a card, a loan or a payment plan, and never take extra or one-off shifts. So no gate or report sees Epic 7's credit or Epic 6.6/6.7's shift income in a played life, and the 10.3 tuning (#48) is blind to both. This is Epic 7 retro action J1 (finding R4) and Epic 6 retro action F3 (finding R1), from 2026-12-13 (PR #528).

**Approach:** Add policy fields that default off, so every existing run plays as before. Use them in four new runs: a card borrower, a card borrower who loses the job, a loan borrower and a shift taker. They join the whole-life gates and get their own report line. Add `payment_plan` and `take_job` to the careful crisis order. Add the consumer loan to the hub probe (`_takeable`). The two goals (J1 and F3) share one module and one catalogue, so they are kept in one PR as the caller asked.

Decisions, made headless and recorded here:
- **Crisis order:** ask family, then the payment plan, card off, lower spending, extra shifts, take a job, sell. The plan comes right after family because it solves the missed-minimum trigger at once (rule 8) and turns card use off itself. A job and extra shifts exclude each other (one needs a job held, the other none), so the job sits beside them.
- **The NOK 0 run never takes a job in a crisis** (`crisis_take_job=False`). It is FR-17's player with no job. With `take_job` it took a job in month 14, which would have changed the FR-17 report.
- **Card borrower:** the reference run on high spending, with the card from month 37 at the minimum payment and card use turned on the month it is taken. It answers the warning with «Ikke gjør noe nå». It is the retro's most likely card player (R2).
- **Card borrower who loses the job:** the same run, but it spends the gift, saves nothing, takes no full-time job and quits the part-time job in month 40. With the gift saved, the debt crossed the line only in month 60 on v1, where the plan is hidden. So this variant is the one that shows crises with card debt and a payment plan, on v1 and on test-v1.
- **Loan borrower:** the reference run on high spending, which takes the most the loan offers over the longest term, from month 37, while no loan runs.
- **Shift taker:** the reference run, which says yes to every extra-shift offer and places every one-off shift offered. The view doesn't say whether a shift fits the monthly cap, so a refused shift is skipped for that month and the next one is tried. The refusal is kept with its code for the report, not treated as an FR-48 failure (after review: at first, the first refusal ended the month). *(Changed in the fresh-eyes review, D4, PR #532:* the plan view's `plan.shifts` does show it, with `locked_reason` for no free evening and the monthly cap. The run now places only the shifts it shows unlocked, and a refusal of one of those is FR-48's failure, recorded once per month and shift, the shift skipped for the month.)
- No gate judges the new runs' goals: they are tuning evidence (#48), not FR-9b runs.

## Boundaries & Constraints

**Always:** the existing runs' behaviour, seeds and report figures stay the same; only the whole-life gate averages and counts grow by the new runs. `seeded_runs.py` imports only `shared`.

**Never:** change gates, gate limits, content, config or `sprint-status.yaml`; let a new run feed `goal_reachability`.

</frozen-after-approval>

## Code Map

- `backend/app/seeded_runs.py` -- `Policy`'s new fields; `CAREFUL_CRISIS`; `_credit_action`, `_shifts_action`, `_warning_answer`, the quit in `_month_action`; `_takeable` (the loan); `play`'s `place_shift` refusal; `RunRecord` (`crisis_steps`, `shift_pay`, `shifts_refused`, `wages`); `EXTRA_RUNS` in `catalogue`; the report `_extra_runs_text`.
- `backend/tests/test_seeded_runs.py` -- policy stubs, the four runs on test-v1, the run counts (17 + the new runs).
- `.docs/planning-artifacts/prds/prd-IBE160-G13-2026-10-22/prd.md` (FR-58 as built) and `.docs/planning-artifacts/epics.md` (8.11 as built) -- dated notes.

## Verification

**Commands:**
- `uv run python -m app.cli content check` -- expected: 0 schema errors, 0 failed gates and 12 warnings (all test-v1), as before; a new REPORT line for the borrower and shift runs.
- `uv run pytest tests/test_seeded_runs.py` and `uv run pytest tests/test_upcoming.py -k every_seeded_run` -- expected: green.
- `uv run ruff check`, `uv run ruff format --check`, `uv run lint-imports --no-cache` -- expected: clean.

## Implementation Notes

- Before (main `aa6eb8c3`): `content check` passed with 0 schema errors, 0 failed gates and 12 WARN, `follow_ups_per_run` 3.31 over 42 runs, and 2,215 hubs probed.
- After: 0 schema errors, 0 failed gates and 12 WARN, `follow_ups_per_run` 3.35 over 46 runs, and 2,398 hubs probed with no refusal. The invitation averages moved by 0.1–0.2. Every other line is unchanged, the NOK 0 report and the reference runs included.
- The new runs on v1:
  - The card borrower meets 0 crises and has NOK 9,838 of debt at 20. Its ending is not_reached.
  - The job-losing borrower meets 9 crises (months 5, 14, 17, 47, 50, 53, 56, 59 and 60) and takes 1 payment plan (month 47). Its debt at 20 is NOK 2,468, and its ending is a loss.
  - The loan borrower meets 0 crises. It takes NOK 20,000 over 36 months in month 37, has NOK 8,280 of debt at 20, and its ending is not_reached.
  - The shift taker meets 0 crises. It says yes to extra shifts 3 times and places 77 one-off shifts (3 refused, all `invalid_option`; after the D4 review it skips the shifts the plan view locks and none is refused, still 77 placed), which pay NOK 63,473. Its wages are NOK 92,397 above the reference run's, its net savings NOK 126,577, and its ending is a real win.
- A surprise for #48: every careful policy sets its own spending level again the month after a crisis lowered it (`_month_action`'s `spending`). The job-losing borrower lowers its spending 11 times. This is older behaviour of every careful run, so it was left alone and logged in `deferred-work.md`.
- `test_upcoming.py`'s seeded-runs test plays the new runs too, and stays green with the card and the loan.

## Review Triage Log

One Blind Hunter pass (2026-12-13), with its findings against the diff:

- **medium, patched.** `_finish` summed the wages by its own month walk; it now uses `ledger.year_totals` for each game year, the ledger's one reader.
- **medium, patched.** The report counted every `answer_work_offer` (hours answers and noes too) as an extra-shift yes. The extra-shift yeses now have their own field, `extra_shifts_taken`.
- **medium, patched.** The first refused one-off shift ended the month, and a refusal with any code was taken to mean "doesn't fit". Now a refused shift is skipped, the next one is tried, and each refusal is kept with its code. The report and the test on test-v1 show the codes (`invalid_option` only).
- **false.** "Stopped tuning runs fail the frozen check." A stopped run is an engine or policy error that every catalogue run already reports this way, and it is a real signal. The warning always offers «Ikke gjør noe nå» (`warning.py`: `nothing` always).
- **low, kept.** "The crisis order isn't default off." J1 asks for that change. On v1 and test-v1 no earlier run's figures move. The NOK 0 run, which did move, is opted out (`crisis_take_job=False`), and the PR states it.
- **medium, patched (docs).** PRD FR-9b says a careful run takes "the first option that clears the trigger", but since Story 7.7 the run takes a fixed order. FR-9b got a dated as-built note naming the order.
- **false (on v1/test-v1).** "The job-quit run can take a job back in a crisis." Its crisis steps on both libraries have no `take_job`. If it ever did, that is what a careful player does, and the report would show it.
- **low, patched.** The 9 crises include 3 before the card. The report now says how many came before it borrowed, and the PRD note says so too.
- **low, kept.** The shift taker's wages are compared with the reference run's, which has its own seed. The report says "on its own seed", and the one-off shift pay is exact (`system:one_off_shift`).
- **low, rejected.** The `full` payment and the `pay_full`/`use_off` answers are unused. They are policy knobs for the tuning to try. Adding runs for them would grow the catalogue with no finding behind it.
- **low, patched.** Tests were missing. Added: the quit (once, locked), refused shifts skipped one by one, the fall-through with no warning, the report line for every new run, and `card_month` from the policy.
- **low, rejected.** Smaller points: `loan.current is None` is redundant, the `quit_job` log text, exact figures in the as-built notes (they are dated, like the notes around them). `SHIFT_STOP` is gone; `SHIFT_TRIED` sits by the other constants.
