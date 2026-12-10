# Epic 6 Context: Jobb, fritid og månedsplan

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Give the player work and free time. They take a part-time job (from month 3), a summer job (offered in months 18, 30 and 42) and a full-time job (offered in month 54, starting in month 55). They earn Virke/HK wages, pay tax under rule 3, ask for more or fewer hours, take extra shifts and one-off shifts, and place activities on the month's free evenings in `/plan`. The epic builds the `work` slice (backend and frontend), the job view (`/jobb`, surface 16) and the month plan (`/plan`, surface 15). It fills the kernel slots `income`, `tax` and `planned_activities`, and with them `apply_plan`. It provides the wage facts that the spending (rule 16), the BSU deduction, the card, the loan and rule 8 already read with their defaults. Until this epic, spending, tax and the BSU deduction stay at 0 kr. None of the stories is built yet, and the `work` slice doesn't exist.

## Stories

- Story 6.1: Plan my free evenings
- Story 6.2: Live my planned activities when the month ends
- Story 6.3: Get a job and earn a wage
- Story 6.4: Work a summer job
- Story 6.5: Pay tax on my wages
- Story 6.6: Ask for more or fewer hours and take extra shifts
- Story 6.7: Take one-off shifts

## Requirements & Constraints

- **Wages (rule 10, FR-20, FR-47):**
  - Monthly pay is weekly hours × 52 / 12 × the hourly rate for the player's age that month: 136.41 at 15, 139.40 at 16-17 and 195.04 from 18.
  - Always multiply first and divide by 12 last, once, in `Decimal`, and round only through the rule 2 function. Each job's pay is rounded on its own. Reference figures: 10 h at 18 pays 8 452 kr, 37.5 h pays 31 694 kr and 40 h pays 33 742 kr.
  - Wages are paid only at the income step. The plan never adds wages or hours to the current month.
- **Hour limits (rule 10):**
  - 12 h a week in months 1-18 and 40 h from month 19. Each change is checked against the limit of the month it applies from.
  - The monthly cap is 173 h, which part-time hours and a summer job share.
  - Hour checks compare exact values in twelfths, never rounded hours.
- **Jobs (FR-47):**
  - The player has at most one part-time or full-time job, plus a summer job in July. Taking a job is a choice with a cause link.
  - Every hours change, quit or replacement applies from the next month. The full-time job replaces the part-time job and never runs beside it.
  - On a quit: placed one-off shifts stay and are paid as stored, a pending hours request is cancelled, an open hours offer lapses, and running extra shifts end.
- **Hours offers:**
  - The player makes one request at a time. The employer answers in a message the next month: ±2 h a week, stopping at the limit or the 4 h floor. The answer is no only when the player is already at the limit or the floor.
  - An answer is accepted only in its month. Extra shifts are +4 h a week for 3 months, offered only below the limit, with none running and a later income step left.
  - All of these figures are config.
- **Summer job (6.4):**
  - At July's income step it is cut to fit the 173 h cap, counting that month's hours with extra shifts. A cut to 0 h cancels it with a note.
  - If the cap is full when the offer arrives, the offer can't be taken. The cap is checked again with July's hours as they stand each time the player tries, until July's income step.
- **Tax (rule 3, FR-21):**
  - Tax is worked out on each game year's wage income at 2026 rates. A wage belongs to the year it is paid.
  - Trygdeavgift is 7.6 %, or 5.1 % in game years 1-2. It is never more than 25 % of the income above 99 650 kr.
  - Income tax is 22 % of (income − minstefradrag of 46 %, at most 95 700 kr) above the 114 540 kr personfradrag. Trinnskatt is 1.7 % from 226 100 kr.
  - The year's tax is rounded once on the sum. Each month's tax step deducts the increase in the year's tax.
  - Checks: worked example 5 (110 000 kr pays 2 588 kr) and worked example 1 (no tax).
- **Steady wage and 3-month average (rule 8):** both read the wage paid at the income steps of months M, M−1 and M−2. A one-off shift's pay counts in the month it is paid. Months before the start count as 0.
- **Free time and evenings (rules 10 and 12, FR-52):**
  - Free time = 100 − 2 × (school hours + weekly work hours − 30), clamped to 0-100. School counts as 30 h a week in school months. Weekly work hours include extra shifts but never one-off shifts.
  - Evenings = free time ÷ 20, rounded down, from 1 to 4 (config). The count is fixed when the month opens.
- **Activities (FR-53):**
  - Planning moves no money. An activity can be placed at most once a month. An activity fits only if it can be paid on top of the ones already placed, in slot order.
  - Planned activities are applied when the player continues. Each is rechecked for eligibility and payment, and a failed one is dropped with a «Ble ikke noe av» note (worked example 25).
  - Activities are paid like options (FR-45: current account, then savings, never split; the card arrives in 7.2), on top of spending.
  - Effects are ±10 per activity and at most ±15 per part per month. They count in that month's wellbeing only and never change free time.
  - An applied activity is a choice, but not the month's real choice.
  - The library needs at least 5 basic activities, 2 of them free, flag-free and for ages 15-20. Activity catalogue #57 (in the brief folder) gives the sourced prices.
- **One-off shifts (6.7):**
  - The selection step offers up to 2 a month, and none in month 60.
  - A shift takes an evening. Its pay is hours × the age rate in the month worked, rounded once when placed, stored, and paid and taxed with next month's wage.
  - A shift fits only within rule 10 and the 173 h cap. It has no wellbeing effect. Worked example 29 is the answer key.
- **Refusals (NFR-7):** each refusal and non-refusal case gets its own test. The codes already reserved are `request_pending`, `offer_not_open` and `plan_changed`.

## Technical Decisions

- **Slice (AD-21):** the code goes in `features/work/` and imports no other slice. Registrations:
  - month-step slots `income` and `tax` (open phase, first), and `planned_activities` (continue phase, before the kernel's `wellbeing`)
  - actions (job, hours, extra shifts, place, remove, same as last month)
  - selection proposers (job and summer-job offers, the hours answer, extra-shift offers, one-off shifts, invitations)
  - message actions, view parts and rows, and facts

  Every registration updates `backend/tests/kernel_order.txt`.
- **Facts (AD-16):** `work` provides `has_job` (a derived flag that content and draws read), `steady_monthly_wage`, `average_wage_3m`, the month's wage after tax (`wage_after_tax`, declared and defaulted to 0) and `tax_this_year`. `money`'s December BSU step reads `tax_this_year`. `work` reads `spending_level` for its previews.
- **Ledger (AD-9):**
  - Wages are `in/wage`, gross, including summer jobs and one-off shifts, under a system cause. Wages are never ranked as a choice.
  - Tax is the `tax` flow, used only by the monthly tax step. It is never negative, and the BSU deduction stays separate. Tax is charged like an `always` row (savings cover, then below 0).
  - Activities are `out/activities` by kind, on the `choice` row, linked to the activity.
  - These are choices: applied activities, placed shifts, and accepted hours and extra-shift offers. These are not: quitting, a no, and plan changes.
  - The month summary and the bank read the ledger `entries` and month totals.
- **`plan_version` (AD-4):** a kernel state counter, raised only by place, remove and «same as last month», and reset when a month opens. Continue and every plan action carry it, and a mismatch is `409 plan_changed`.
- **`apply_plan` (AD-4):** the planned activities, then wellbeing, with no draws. The view runs `apply_plan` on a copy to get every after-the-plan figure (score, parts, goal and target progress). Once 6.1 runs the copy, the bank's life-goal card uses that after-state instead of `after = state`.
- **Wellbeing:** `wellbeing.add(state, part, delta, cause, scope)` gets its `scope` in 6.2. The kernel keeps both the usual value and this month's value.
- **Selection (AD-8):** a single step decides the month's messages and one-off shifts. Proposers never draw. Draws use keys from `draws.py` only, and tests pre-fill the draw store.
  - The `Message` model ties kind `offer` to an FR-18 `offer` arrival. 6.6 must widen it for drawn extra-shift offers and the triggered hours answer.
- **Content (AD-7):**
  - New folders: `library/vN/activities/` and `shifts/` (a shift is never an activity, since it pays), plus job items under `options/`. Each follows its schema in the PRD addendum.
  - Hours and rates are quoted decimals. Every price above 0 kr is cited.
  - The FR-18 rows `part_time_job` (3), `part_time_job_after_school` (19), `summer_job` (18, 30, 42) and `full_time_job` (54 → 55) are already in config `unlock_table`. Their offer messages are still missing: the offer gate warns now and fails once v1 is frozen.
  - Editing `test-v1` means regenerating the seeds and view fixtures. Once wages exist, seed targets and examiner ranges shift too.
- **Exact money (AD-6):** amounts are `int` kroner, and rates and hours are `Decimal`. The only roundings are the ones listed under Requirements, plus rounding down for the monthly cap and the evening count. The engine supplies no default for any game figure.
- **View (AD-13):** the backend formats every amount and hour string. Previews are view statuses next to the text, never placeholders: kroner left after spending, next month's evenings and the free-time warning. The frontend never computes a figure.

## UX & Interaction Patterns

- **Plan (UX-DR14):** slot rows read «Kveld 1» (Kalam), with title and cost · effect, or «Tom» when empty. School and work show as one locked line.
  - Below 1100 px, «+ Legg til» opens the add list in a sheet titled with the evening.
  - From 1100 px, the list is always visible beside the rows, empty rows read «Velg i lista →», and + places on the first free evening.
  - The list has a Fritid | Jobb toggle (`aria-pressed`). Placed items show a check. With no free evening the add buttons lock with «Alle de frie kveldene er fylt opp. Fjern en aktivitet først.»
  - With no job, the Jobb filter says «Du har ingen jobb ennå.» «Aktivitetene koster» counts activity costs only.
  - Placing is tap-to-place, with no dragging. The first plan shows disclosure D26.
- **Job view (UX-DR19):** shows workplace and role, the rate, weekly and monthly hours, the limit, expected pay, offers, and «Spør om flere/færre timer». While a request is pending, these become «Du har spurt om flere timer. Line svarer i desember.», and «Svar på tilbudet først.» locks them while an offer is open.
  - Each one-off shift row has «Til planen», which opens Plan on Jobb, and shows «I planen» once placed.
  - Ended extra shifts show «Avsluttet» and «Slutter etter <måned>».
  - «Si opp jobben» uses the `danger` colour.
- **Offer card:** a question, a consequence sentence (kroner left after spending each month and free evenings as a number, never only the extra wage), and Ja takk / Nei takk. It warns below 50 free time and shows as expired after its month.
- **Words:** use «fri kveld / frie kvelder», «planlagt», «Tom», «vakt» and «ekstravakter». Never use «plass», «slot» or «ledig».
- **Dots (UX-DR40):** a bare coral dot with an ink ring and «, noe nytt» marks Plan while free evenings are left, and Jobb while an offer is unanswered.
- **Wellbeing tile (UX-DR13):** «Vanligvis n» goes under a bar when the plan changes it. The footer gains evenings («Fritid 72 gir deg 3 frie kvelder.»).
- **Month summary (UX-DR29):** gets a «Kveldene i <måned>» heading, with free activities shown as «Gratis», and a tax row. A dropped activity gets a «Ble ikke noe av» note card on the next month's Hjem (UX-DR15).
- **Invitations (UX-DR17):** «Legg i planen» places the activity, and «Nei takk» only closes the message.
- **Announcements:** placing, removing, answering an offer and changing hours are announced in the live region. Focus moves to the filled row, back to «Legg til», or to the confirmation line.

## Cross-Story Dependencies

- **Order inside the epic:** 6.3 comes first for wages and the job model. 6.4, 6.5, 6.6 and 6.7 build on it. 6.1 needs catalogue #57 and comes before 6.2, and 6.7 places shifts through 6.1's plan.
- **From earlier epics:**
  - the ledger's `choice` and `always` rows and savings cover (3.4)
  - spending and the BSU December step, which wait for `wage_after_tax` and `tax_this_year` (3.2, 3.3)
  - `goals.py` and the bank's after-plan mark (3.6)
  - the year end's `year_end.money` rows, where the tax line joins (4.1), and the recap's planned row (4.3)
  - the phone, message selection and offer gate (5.1-5.3)
  - the seeds (2.9)
- **Deferred items for this epic:**
  - 6.4 owns the summer job's per-July closing (19/31/43) and its pay months, which `unlock_table` lacks.
  - 6.1 and 6.5 decide how December's continue-phase money (activities, BSU deduction) shows on a year end.
  - 6.1 and 6.2 fill the playtest record (plan time, invitations).
- **Later epics:** Epic 7 reads the steady wage and average (card, loan, rule 8), card-paid activities (7.2), activities and extra shifts in crisis months (7.7) and the shift crisis option. 8.x events offer extra shifts through an effect handler.

<!-- Compiled 2026-12-10 at the start of Story 6.3. -->
