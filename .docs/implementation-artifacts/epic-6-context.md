# Epic 6 Context: Jobb, fritid og månedsplan

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Give the player work and free time. They take a part-time job (from month 3), a summer job (offered in months 18, 30 and 42, paid in July: months 19, 31 and 43) and a full-time job (offered in month 54, starting in month 55). They earn Virke/HK wages, pay tax under rule 3, ask for more or fewer hours, take extra shifts and one-off shifts, and place activities on the month's free evenings in `/plan`. The epic builds the `work` slice, the job view (`/jobb`, surface 16) and the month plan (`/plan`, surface 15). It provides the wage facts that spending, the BSU deduction, the card, the loan and rule 8 read. Status: 6.3 (job and wage), 6.4 (summer job), 6.5 (tax), 6.1 (the month plan) and 6.2 (living the plan) are built. The `work` slice, `/jobb`, the `income` and `tax` steps, the wage and tax facts and the summer job (taken with `take_job`, paid in July under the shared cap, M-022 and its item) exist. (Story 6.1) The activities (A-001–A-007), `/plan` with place, remove and «Samme kvelder som i <måned>», `plan_version` on the plan actions, the fact `planned_costs` and the recap's «Planlagt» exist too; (Story 6.2) The plan is lived at continue by the `planned_activities` step (applied as `activity` choice records paid `out/activities`, or dropped with «Ble ikke noe av»), rule 12 counts the activities for the month only, the view's after-the-plan copy (`pipeline.apply_plan`, `ViewContext.after_plan`) feeds the goal card, the tile's «Vanligvis n» and the plan's warnings, and the 15 invitation activities (A-008–A-022) come by invitation messages (M-030–M-039, M-050–M-054); `planned_costs` is gone. Hours offers and shifts don't exist yet.

## Stories

- Story 6.1: Plan my free evenings (built)
- Story 6.2: Live my planned activities when the month ends (built)
- Story 6.3: Get a job and earn a wage (built)
- Story 6.4: Work a summer job (built)
- Story 6.5: Pay tax on my wages (built)
- Story 6.6: Ask for more or fewer hours and take extra shifts
- Story 6.7: Take one-off shifts

## Requirements & Constraints

- **Wages (rule 10, FR-20, FR-47):**
  - Pay is hours × the hourly rate for the player's age in the month paid: 136.41 at 15, 139.40 at 16-17 and 195.04 from 18. Weekly jobs convert with × 52 / 12.
  - Multiply first, divide by 12 last, once, in `Decimal`, and round only through the rule 2 function (AD-6).
  - In a July with two jobs, each job's pay is rounded on its own and the two are added.
  - Reference figures: 10 h at 18 pays 8 452 kr, 37.5 h pays 31 694 kr and 40 h pays 33 742 kr. A summer job at 16 of 120 h pays 16 728 kr with no tax (worked example 1, F7).
  - Wages are paid only at the income step. The plan never adds wages to the current month.
- **Hour limits (rule 10):**
  - The weekly limit is 12 h in months 1-18 and 40 h from month 19. A change is checked against the limit of the month it applies from.
  - The monthly cap is 173 h, shared by part-time hours (extra shifts included) and the summer job. Summer jobs use the limits for weeks without school.
  - Hour checks compare exact values in twelfths, never rounded hours (#123). Hours that are cut to fit the cap aren't rounded.
- **Jobs (FR-47, FR-56):**
  - The player has at most one part-time or full-time job, plus a summer job in July. Taking a job is a choice with a cause link (FR-36), but it isn't the month's real choice.
  - Every change applies from the next month. The full-time job replaces the part-time job.
  - On a quit or a replacement, placed one-off shifts are paid as stored, a pending hours request is cancelled, an open hours offer lapses and running extra shifts end.
- **Summer job (6.4; rule 10, FR-47, FR-48, FR-55):**
  - At July's income step, the summer job is cut to fit the 173 h cap using that month's hours with extra shifts. For example, 30 h a week of part-time cuts 120 h to 43 h. This is an NFR-7 non-refusal case with its own test.
  - A cut to 0 h cancels the summer job with a note, which is also a non-refusal case with its own test.
  - If the cap is full when the offer is made, the message still arrives, says the cap is full and why, and the job can't be taken.
  - Until July's income step, the cap is checked again with July's hours as they stand each time the player tries. Quitting or ending extra shifts in June can make room. The message keeps the text it arrived with.
  - It is a dated offer. It can be taken from its message or the job view until that July's income step, and a pushed-out offer stays open until its July. After that, the offer shows as expired and taking it is refused (NFR-7).
  - Until 6.6 exists, raised hours and extra shifts are tested with prepared states.
- **Tax (rule 3, FR-21):**
  - Each game year is one tax year at 2026 rates, and a wage belongs to the year it is paid.
  - Trygdeavgift is 0 up to 99 650 kr. Above that it is 7.6 % (5.1 % under 17) of the whole income, at most 25 % of the income above the limit.
  - Income tax is 22 % of (income − minstefradrag of 46 %, at most 95 700 kr) above the 114 540 kr personfradrag. Trinnskatt is 1.7 % above 226 100 kr.
  - The year's tax is rounded once. Each month the tax is the increase in the year's tax. Worked examples 5 (2 588 kr) and 1 (no tax) are tests.
- **Steady wage and 3-month average (rule 8):** both read the gross wage paid in months M, M−1 and M−2, one-off shift pay included in the month it is paid. Months before the start count as 0.
- **Hours offers and extra shifts (6.6, FR-47):**
  - The player makes one request at a time. The answer comes next month: ±2 h a week, stopping at the limit or the 4 h floor, and no only when the player is already there. An answer is accepted only in its month.
  - Extra shifts add +4 h a week for 3 months. They are offered only below the limit, with none running and a later income step left.
  - Warn before an hours change or extra shifts would cut a summer job the player has taken.
  - All of these figures are config.
- **Free time and evenings (rules 10 and 12, FR-52):**
  - Free time is 100 − 2 × (school 30 h + weekly work hours − 30), clamped to 0-100. It includes extra shifts but never one-off shifts.
  - Evenings are free time ÷ 20, rounded down, from 1 to 4, and fixed when the month opens.
- **Activities (FR-53, FR-45):**
  - Planning moves no money. An activity is placed at most once a month and fits only if it can be paid on top of the activities already placed.
  - When the player continues, each activity is rechecked. A failed one is dropped with «Ble ikke noe av» (worked example 25).
  - Effects are at most ±15 per part per month, count in that month only, and never change free time.
  - The library needs at least 5 basic activities, 2 of them free for ages 15-20. Catalogue #57 has the sourced prices.
- **One-off shifts (6.7):**
  - Up to 2 a month, none in month 60. A shift takes an evening and its pay is rounded once when it is placed.
  - The shift is paid and taxed with next month's wage. It must fit within rule 10 and the 173 h cap, and it has no wellbeing effect. Worked example 29 is the answer key.
- **Refusals (NFR-7):** each refusal and non-refusal case gets its own test. The codes in use are `wrong_step`, `invalid_option`, `job_held`, `no_job`, `request_pending`, `offer_not_open` and `plan_changed`.

## Technical Decisions

- **Slice (AD-21):** the code goes in `features/work/` (backend and frontend) and imports no other slice. Every registration updates `backend/tests/kernel_order.txt`.
  - Month steps: `income` (10) pays the job running this month (`start_month`..`end_month`) under `system:wage`. `tax` (10, right after it) books the rise in the year's tax. `planned_activities` (10, continue phase, before the kernel's `wellbeing` step; Story 6.2) applies or drops each placed activity.
  - State: `Job{option, weekly_hours, start_month, end_month, choice_seq}`, `WageRecord{month, amount, paid_twelfths}` and `TaxRecord{month, amount}` in `work.taxes`.
- **Taking jobs:**
  - `take_job{option}` and `quit_job{}` are `starts_next_month=True`.
  - `take_job` checks, in order: `wrong_step`, then that the option is open (`unlocks.require_open`) and that its weekly hours fit the limit of the start month in `Decimal` (`invalid_option`), then `job_held` (409).
  - It records a choice of kind `option` (`ChoiceRecord.kind`) with no event, no wellbeing change and no money of its own.
  - Jobs have `options/` items for the thread texts and the held line «Du har en jobb.». Their terms stay in config (`job_weekly_hours`, `hourly_wage_rates`), and `take_option` refuses them with `invalid_option`.
  - The summer job follows this path (Story 6.4): `take_job{option: "summer_job"}` (`WorkOption`), only in an offer month of its row (`unlocks.offered_now`), for the July after, refusing `wrong_step`, `invalid_option` (not an offer month), `job_held` (already taken for that July), then `invalid_option` (July's job hours fill the cap). Its terms are config (`summer_job_hours`), and its item `options/summer_job.yaml` is held by the `work` fact `has_summer_job` (taken, July not yet paid), tested twice-taken.
- **Summer job in the unlock table (AD-7, FR-18):** `unlock_table` has the summer job's offer months (18, 30 and 42), but not its per-July closing (19, 31 and 43) or its pay months. `is_open` keeps it open from 18 to the end. Story 6.4 gave it a rule of its own instead of a closing per offer: `unlocks.offered_now` (open and in an offer month), so it is taken in 18, 30 or 42 and paid in the July after. Its offer message is M-022 (no blocking flag); the offer gate reads 4 of 8 and warns until v1 freezes.
- **Facts (AD-16):** `work` provides:
  - `has_job` and `weekly_work_hours`
  - `wage_after_tax`: the wage less this month's tax, never below 0
  - `average_wage_3m` and `steady_monthly_wage`, both gross
  - `tax_this_year`, which `money`'s December BSU step and the year end read

  `money` provides `next_spending_level` for the previews.
- **Ledger (AD-9):**
  - Wages are `receive()` as `in/wage` (gross, summer jobs and shifts included) under `system:wage`, and are never ranked as a choice.
  - Tax is `pay(row="always")` as `tax/tax` under `system:tax`: savings cover first, then below 0. It is never negative.
  - Activities are `out/activities` on the `choice` row.
  - Choices: taking a job, applied activities, placed shifts, and accepted hours and extra-shift offers. Not choices: quitting, a no, and plan changes.
- **Exact money (AD-6):** amounts are `int` kroner, and rates and hours are `Decimal` or twelfths. Round only as listed above, plus rounding down for the cap and the evening count. Every game figure is config.
- **`plan_version` and `apply_plan` (AD-4):**
  - `plan_version` is raised by place, remove and «same as last month», and reset when a month opens. A mismatch is `409 plan_changed`.
  - The view runs `apply_plan` on a copy to get the after-the-plan figures. The bank's goal card then uses that copy. (Story 6.2) `apply_plan` is the continue phase up to the wellbeing step (no December step, no rule 8); `view()` passes the copy as `ViewContext.after_plan`.
- **Selection (AD-8):** one step decides the month's messages and shifts. Proposers never draw. The `Message` model ties kind `offer` to an FR-18 `offer` arrival, and 6.6 widens it.
- **View (AD-13):**
  - The backend formats every string. Previews (kroner left after spending, next month's evenings, the warning below 50 free time) are view statuses.
  - The previews still use the gross wage. 6.6's offer card decides how tax shows there.
  - Parts so far:
    - the `job` part
    - the hub chips `work.wage` (10) and `money.spending` (20)
    - `work.tax` (5), first in «Hva gikk pengene til?» and on the year end before the BSU line

  Changing `test-v1` means regenerating the seeds and view fixtures.

## UX & Interaction Patterns

- **Job view (UX-DR19, FR-56):**
  - Built so far: the `/jobb` tab (between Mobil and Penger), the hub sticker «Jobb 10 t i uka», and the job card with «Faste timer», «Mest du kan jobbe» and «Lønn i <måned>».
  - «Si opp jobben» uses `danger`. With no job, the view says «Du har ingen jobb.» and lists «Ledige jobber» with terms, start, preview and «Ta jobben», or tells when the next job opens.
  - A job's offer thread in /mobil shows the same offer card, or one of «Du har tatt denne jobben.», «Du har allerede en jobb.» or «Tilbudet er ikke åpent nå.».
  - A blocked summer job shows that the cap is full and why, where the tap would go (UX-DR31). Once expired it reads as expired.
  - 6.6 adds «Spør om flere/færre timer» (locked with «Svar på tilbudet først.»), «Avsluttet» and «Slutter etter <måned>».
  - 6.7 adds the shift rows with «Til planen» and «I planen».
- **Offer card:** terms, start, what it replaces, and the consequence as kroner left after spending each month and free evenings. It warns below 50 free time and never shows only the extra wage.
- **Plan (UX-DR14):**
  - Rows read «Kveld n» with title and cost · effect, or «Tom» when empty. School and work show as one locked line.
  - Below 1100 px the add list opens in a sheet. From 1100 px it is always visible.
  - The list has a Fritid | Jobb toggle (`aria-pressed`). With no free evening it shows «Alle de frie kveldene er fylt opp. Fjern en aktivitet først.»
  - Placing is tap-to-place with no dragging, and the first plan shows disclosure D26.
- **Words:** «fri kveld / frie kvelder», «planlagt», «Tom», «vakt» and «ekstravakter». Never «plass», «slot» or «ledig».
- **Dots (UX-DR40):** a bare coral dot with «, noe nytt» marks Plan while evenings are free, and Jobb while an offer is unanswered.
- **Other:**
  - «Vanligvis n» on the wellbeing tile (UX-DR13).
  - «Kveldene i <måned>» in the month summary (UX-DR29).
  - The «Ble ikke noe av» note card (UX-DR15).
  - Invitations with «Legg i planen» and «Nei takk» (UX-DR17).
  - Placing, removing, answering and taking are announced in the live region, and focus moves to the changed row or the confirmation line.

## Cross-Story Dependencies

- **Order:** 6.3, 6.4, 6.5, 6.1 and 6.2 are done.
  - 6.6 and 6.7 build on the job model. 6.4's cut uses extra shifts that 6.6 builds, so prepared states stand in for now; 6.6 adds extra shifts to the cut and the warning before a change would cut a taken summer job.
  - 6.1 needs catalogue #57 and comes before 6.2. 6.7 places shifts through 6.1's plan.
- **Open work for these stories:**
  - 6.6: quitting and the replacement must end extra shifts, cancel the pending request and lapse an open offer. 6.6 also adds tax to the previews.
  - 6.2 is built; left open from it: December's activities on the year end (they show in /aaret's December totals), FR-58's invitations report (8.11) and the playtest's CM-4 counts.
  - The examiner users take no job (#368, a decision for the group).
- **Earlier epics:**
  - the ledger and savings cover (3.4), spending and the BSU December step (3.2, 3.3)
  - `goals.py` (3.6) and the year end (4.1)
  - the phone, selection, `unlocks.py`, the offer gate and open options (5.1-5.4)
  - the seeds (2.9)
- **Later epics:**
  - Epic 7 reads the steady wage and the average (card, loan, rule 8), card-paid activities (7.2) and the crisis shift option (7.7).
  - Epic 8 offers extra shifts from events.

<!-- Refreshed 2026-12-10 at the start of Story 6.4, after Stories 6.3 and 6.5; updated by Story 6.2. -->
