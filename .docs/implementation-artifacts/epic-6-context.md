# Epic 6 Context: Jobb, fritid og månedsplan

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Give the player work and free time. They take a part-time job (from month 3), a summer job (offered in months 18, 30 and 42, paid in July: months 19, 31 and 43) and a full-time job (offered in month 54, starting in month 55). They earn Virke/HK wages, pay tax under rule 3, ask for more or fewer hours, take extra shifts and one-off shifts, and place activities on the month's free evenings in `/plan`. The epic builds the `work` slice, the job view (`/jobb`, surface 16) and the month plan (`/plan`, surface 15), and provides the wage facts that spending, the BSU deduction, the card, the loan and rule 8 read. Status: 6.1-6.5 are built. The job and its wage, the summer job (taken with `take_job`, paid in July under the shared cap), tax, the plan with its activities (A-001–A-007) and the invitation activities (A-008–A-022, drawn 0-2 a month) exist, and the plan is lived at continue. Hours offers, extra shifts (6.6) and one-off shifts (6.7) don't exist yet.

## Stories

- Story 6.1: Plan my free evenings (built)
- Story 6.2: Live my planned activities when the month ends (built)
- Story 6.3: Get a job and earn a wage (built)
- Story 6.4: Work a summer job (built)
- Story 6.5: Pay tax on my wages (built)
- Story 6.6: Ask for more or fewer hours and take extra shifts
- Story 6.7: Take one-off shifts

## Requirements & Constraints

- **Wages (rule 10):**
  - Pay is hours × the hourly rate for the player's age in the month paid: 136.41 at 15, 139.40 at 16-17 and 195.04 from 18. Weekly jobs convert with × 52 / 12: multiply first, divide by 12 last, once, in `Decimal`, and round only through the rule 2 function.
  - Reference figures: 10 h at 18 pays 8 452 kr, 37.5 h pays 31 694 kr and 40 h pays 33 742 kr. A summer job at 16 of 120 h pays 16 728 kr with no tax (worked example 1).
  - Wages are paid only at the income step. The plan never adds wages to the current month.
- **Hour limits (rule 10):**
  - The weekly limit is 12 h in months 1-18 and 40 h from month 19. A change is checked against the limit of the month it applies from (a change made in month 18 can set up to 40 h for month 19).
  - The monthly cap is 173 h, shared by part-time hours (extra shifts included) and the summer job. July's income step cuts the summer job to fit (30 h a week cuts 120 h to 43 h); a cut to 0 h cancels it with a note.
  - Hour checks compare exact values in twelfths, never rounded hours. Taking a job compares its weekly hours with the weekly limit in `Decimal`.
- **Jobs:**
  - At most one part-time or full-time job, plus a summer job in July. The full-time job (37.5 h, raisable to 40 by an hours offer) replaces the part-time job. Every change applies from the next month.
  - On a quit or a replacement, the job lasts to the end of the month: placed one-off shifts are paid as stored, a pending hours request is cancelled (no answer arrives), an open hours offer lapses at once and running extra shifts end.
- **Tax (rule 3):** each game year is one tax year at 2026 rates, and a wage belongs to the year it is paid. The year's tax is rounded once; each month the tax is the rise in the year's tax. Worked examples 5 (2 588 kr) and 1 (no tax) are tests.
- **Steady wage and 3-month average (rule 8):** both read the gross wage paid in months M, M−1 and M−2, one-off shift pay included in the month it is paid. Months before the start count as 0.
- **Hours offers (6.6):**
  - Asked from the job view, one request at a time. The employer's answer arrives next month as a triggered offer that doesn't count toward the message cap and can be answered only in that month; unanswered, it lapses.
  - The offer is ±2 h a week, stopping at the limit or the 4 h floor (37.5 → 39.5 → 40; 5 → 4), and shows the hours it really adds or removes. The answer is no, with the reason, only when the player is already at the limit or floor.
  - A yes changes weekly hours from the next month and leaves running extra shifts as they are. A second request while one is pending or an offer is open is refused. Each edge has a test.
- **Extra shifts (6.6):**
  - +4 h a week for 3 months from the next month, capped at the weekly limit. Weekly hours are the setting plus running extra shifts.
  - From an event option or an employer message. The employer's are a drawn offer: required and blocking flags and a chance per in-game year (config), taken only in the month they arrive.
  - Offered only to a player with a job, below the limit, with none running and a later income step left (not month 60). They can be ended from the job view from the next month.
- **Hours and extra-shift offers both** show the kroner left after spending each month (at the player's level, never only the extra wage) and next month's free evenings, and warn below 50 free time (worked example 25). Warn before an hours change or extra shifts would cut a summer job the player has taken. All figures are config.
- **Free time and evenings (rules 10 and 12):** free time is 100 − 2 × (school 30 h + weekly work hours − 30), clamped to 0-100, with extra shifts but never one-off shifts. Evenings are free time ÷ 20 rounded down, from 1 to 4, fixed when the month opens. Weekly hours and extra shifts never take an evening.
- **Activities:** planning moves no money. An activity is placed at most once a month and fits only if it can be paid on top of those already placed. At continue each is rechecked, and a failed one is dropped with «Ble ikke noe av». Effects count in that month only (±15 per part per month) and never change free time.
- **Invitations:** 0-2 a month are drawn from the eligible ones (config `invitations_per_month`), each at most once per in-game year. An invitation activity can be placed only in the month its invitation arrived.
- **One-off shifts (6.7):** up to 2 a month, none in month 60. A shift takes an evening, its pay is rounded once when placed at the rate for the month worked, and it is paid and taxed with next month's wage. It must fit rule 10 (weekly limit × 52 / 12) and the 173 h cap, and has no wellbeing effect. Worked example 29 is the answer key.
- **Refusals (NFR-7):** each refusal and non-refusal case gets its own test. Codes in use: `wrong_step`, `invalid_option`, `job_held`, `no_job`, `request_pending`, `offer_not_open` and `plan_changed`.

## Technical Decisions

- **Slice (AD-21):** the code goes in `features/work/` (backend and frontend) and imports no other slice; cross-slice behaviour goes only through kernel extension points. `work` owns the job, the summer job, tax, the month plan and living it. Every registration updates `backend/tests/kernel_order.txt`.
  - Month steps: open phase `income` (10) and `tax` (10, right after); continue phase `planned_activities` (10, before the kernel's `wellbeing` step).
  - State: `Job{option, weekly_hours, start_month, end_month, choice_seq, replaces}`, `SummerJob`, `WageRecord{month, amount, paid_twelfths}`, `TaxRecord{month, amount}` and `MonthPlan{month, placed, not_placed, applied, dropped}`. New fields get defaults; a new section needs a state upgrade step.
  - The phone's invitation thread finds the activity in the plan's list by the row's `activity` id, so `phone` never imports `work`.
- **Actions (AD-4):**
  - `take_job{option}` (jobs and `summer_job`) and `quit_job{}` are `starts_next_month=True`. Handlers refuse by raising `ActionRefused(code)` before changing anything.
  - Plan members (`place_activity`, `remove_activity`, `repeat_plan`) are registered with `plan_action=True` and carry `plan_version: int`. The pipeline refuses a stale one with `409 plan_changed` after `game_ended` and before the handler, and raises `plan_version` after it; `plan_version` resets when a month opens.
  - `pipeline.apply_plan` is the continue phase up to and including the wellbeing step (no December step, no rule 8). `view()` runs it once on a copy as `ViewContext.after_plan`, which the goal card, the wellbeing tile and the plan's warnings read.
- **Facts (AD-16):** `work` provides `has_job`, `weekly_work_hours` (paid twelfths ÷ 52; rule 12 reads it), `wage_after_tax` (wage less this month's tax, never below 0), `average_wage_3m` and `steady_monthly_wage` (both gross), `tax_this_year` and the derived flag `has_summer_job`. `money` provides `next_spending_level` for the previews. Content may require or block a derived flag, never set it. The old `planned_costs` fact is gone.
- **Selection (AD-8):** one step decides the month's messages, the triggered hours answer and the one-off shifts. Proposers never draw; draws use `(seed, month, draw key)` through `shared/engine/draws.py` and are stored the first time. Offers aren't counted toward the cap or carried. The `Message` model ties kind `offer` to an FR-18 offer arrival, so 6.6 widens it for the hours answer and the drawn extra shifts.
- **Ledger (AD-9):** wages are `receive()` as `in/wage` (gross, summer jobs and shifts included) under `system:wage`. Tax is `pay(row="always")` as `tax/tax` under `system:tax`. Activities are `out/activities` on the `choice` row. Choices: taking a job, applied activities, placed shifts, accepted hours and extra-shift offers. Not choices: quitting, a no and plan changes.
- **Exact money (AD-6):** `int` kroner; rates and hours `Decimal` or twelfths. Round only per job's pay, the year's tax and each shift's pay when placed, plus rounding down for the cap and evenings. No `float`. Every game figure is config.
- **View (AD-13):** the backend formats every string; previews are view statuses. Previews still use the gross wage, and 6.6's offer card decides how tax shows there. Parts so far: `job`, `plan`, the hub chips `work.wage` (10), the summary rows `work.tax` (5), `work.summer` (6), `work.evenings` (40), and the year end's `work.tax` (5). Changing `test-v1` means regenerating the seeds and view fixtures.

## UX & Interaction Patterns

- **Job view (UX-DR19):** built: the `/jobb` tab, the hub sticker «Jobb 10 t i uka», the job card («Faste timer», «Mest du kan jobbe», «Lønn i <måned>»), «Si opp jobben» (`danger`), «Ledige jobber» with «Ta jobben», and the summer job card. 6.6 adds «Spør om flere/færre timer» (locked with «Svar på tilbudet først.») and ending extra shifts: the button locks reading «Avsluttet» and keeps focus, and the job row says «Slutter etter <måned>». 6.7 adds shift rows with «Til planen» and «I planen».
- **Offer card:** from the employer in the phone and the job view (extra shifts, or the hours answer). A question, one sentence of consequence (kroner left after spending each month and next month's free evenings), «Ja takk» / «Nei takk». Warns below 50 free time. Answerable only in its month, then shown as expired. Never offers extra shifts while some run.
- **Past-choice note:** «Du sa ja til ekstravakter i september. Derfor har du 3 frie kvelder i stedet for 4.» (only with a real cause link).
- **Plan (UX-DR14):** «Kveld n» rows with title and cost · effect, or «Tom»; school and work as one locked line; the add list has a Fritid | Jobb toggle (`aria-pressed`), in a sheet below 1100 px. Tap to place, no dragging.
- **Words:** «fri kveld / frie kvelder», «planlagt», «Tom», «vakt», «ekstravakter». Never «plass», «slot» or «ledig».
- **Dots (UX-DR40):** a bare coral dot with «, noe nytt» marks Plan while evenings are free, and Jobb while an hours answer or extra-shift offer is unanswered.
- **Announcements:** placing, removing, answering and taking are announced in the one live region, and focus moves to the changed row or the confirmation line.

## Cross-Story Dependencies

- **Order:** 6.1-6.5 are done. 6.6 and 6.7 build on the job model.
  - 6.4's cut uses extra shifts that 6.6 builds (tested with prepared states until then); 6.6 adds extra shifts to the cut and the warning before a change would cut a taken summer job.
  - 6.6 must make quitting and the replacement end extra shifts, cancel the pending request and lapse an open offer, and add tax to the previews.
  - 6.7 places shifts through 6.1's plan and fills the add list's Jobb filter.
- **Open from 6.2:** FR-58's invitations-per-year report (8.11) and the playtest's CM-4 counts. The examiner users take no job (#368, a decision for the group).
- **Earlier epics:** the ledger and savings cover (3.4), spending and the BSU December step (3.2, 3.3), `goals.py` (3.6), the year end (4.1), the phone, selection, `unlocks.py` and open options (5.1-5.4), the seeds (2.9).
- **Later epics:** Epic 7 reads the steady wage and the average (card, loan, rule 8), card-paid activities (7.2) and the crisis shift option (7.7). Epic 8 offers extra shifts from event options.

<!-- Refreshed 2026-12-11 at the start of Story 6.6, after Stories 6.1-6.5 and the review of #389 (invitations 0-2 a month, AD-4, AD-16, AD-21). -->
