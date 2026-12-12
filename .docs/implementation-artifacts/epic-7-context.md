# Epic 7 Context: Kort, lån og kriser

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Let the player borrow and feel what it costs. From 18, with a steady wage, they can get a credit card and choose how the bill is paid. They can also take a consumer loan (Extension) and, from 15, borrow from family. The game warns them when card interest starts, and when money goes wrong it runs a crisis month with up to three steps that always leave a way out, including a payment plan for the card debt. This is the core of UJ-4 and the LK20 aim of reflecting on credit. It also exercises the loss ending that Epic 4 built. The epic builds the `credit` slice. Stories 7.1-7.7 are built (as-built notes of 2026-12-11): the card, its bill and the debt step, card purchases, the consumer loan, family help, the rule 8 triggers with the crisis check band and the opening recheck, the card warning, and the crisis month with its options, after-action hook and Hjem gates. What is left is the payment plan (7.8), which plugs into the crisis month's options.

## Stories

- Story 7.1: Get a credit card and choose how to pay the bill
- Story 7.2: Use the card for purchases
- Story 7.3: Take a consumer loan (Extension)
- Story 7.4: Ask my family for help
- Story 7.5: Know before I continue whether a crisis is coming
- Story 7.6: Get a card warning
- Story 7.7: Get through a crisis month
- Story 7.8: Split my card debt into a payment plan

## Requirements & Constraints

- **Payment plan (rule 15, FR-32b) — Story 7.8:**
  - **When offered:** only as a crisis option, and only when there is a card balance and no plan already running (one plan at a time, FR-48). Starting it counts as a crisis step, because its effect comes later. Like every crisis option, it says when it lands and is hidden if it lands after month 60.
  - **What it does:** the whole card balance becomes an annuity under rule 4 at the card's rate (22.6 %) over 12 months (config, `Payment plan term`). Worked example 12: NOK 10,000 → NOK 939 eleven times and a final NOK 935, NOK 11,264 in total (NOK 1,264 interest), against 51 months and NOK 5,508 at the minimum. The final instalment makes the balance exactly 0.
  - **Timing:** a plan set up in month M is paid out at once (the card balance moves to the plan), and its first interest and instalment come at month M+1's debt step, never in month M (rule 4, worked example 18g's pattern).
  - **The card is blocked** until the plan is paid. Card use is off, turning it on is refused (NFR-7), and a blocked card pays for nothing: activities, costs and spending come from the accounts.
  - **Instalments** are charged like consumer-loan instalments. Savings cover first, and then they are charged even below NOK 0 (FR-45). The option shows the monthly instalment against what the player has left each month.
  - **Early payoff** is free. It is paid from the current account and then savings, and an amount above what they hold is refused (NFR-7).
  - **It counts as debt** everywhere the card does: rule 8's net debt (the debt trigger), the consumer loan's cap ("other debt except family loans"), and debt at 20 (rule 13; goal 2 needs no debt, plans included).
- **Credit card (rule 5, FR-26):**
  - **Eligibility:** 18 or older (month 37+) with a steady wage (wage income in months M, M−1 and M−2). One card per playthrough, and it stays open if the wage stops. Card use is off when the card is taken.
  - **Limit, rate and fees:** the limit is config (default NOK 10,000), the rate is 22.6 %, and there are no fees.
  - **The bill:** paid at the debt step from the current account and then savings, never below 0. Paid in full means no interest. Otherwise interest (balance × 22.6 % / 12, rule 2 rounding) is charged on the whole balance first.
  - **The minimum:** the larger of 3.5 % of the balance before this month's interest and NOK 300, capped at the balance.
  - **Payment modes:** whole, minimum, or a fixed amount (NOK 100 steps, at least the minimum; it pays the larger of itself and the minimum plus overdue). A short payment leaves an overdue amount and counts a missed month.
  - **Purchases:** go on the card only if they fit whole under the limit. Purchases are never split.
- **Consumer loan (rule 4, FR-25, Extension):** 18+, steady wage, not months 59-60, one at a time. 15 %, 12/24/36 months. Cap: `debt_and_loan_multiplier` × the 3-month average wage minus other debt except family loans, rounded down to NOK 1,000 (the same multiplier as rule 8's debt line, #433). Instalments are always charged, and early payoff is free.
- **Family loan (rule 4, FR-27):** from 15, 0 %, equal instalments, one at a time. The answer is drawn once per event or crisis month and stored, and asking again moves nothing and uses no step. An instalment the accounts can't fully cover moves to the end, with +5 stress. Family loans are not in the debt trigger, but they are debt at 20.
- **Card warning (FR-31):** comes in the month a bill isn't paid in full after a month paid in full or with no balance. It never starts a crisis. In a crisis month, the crisis step shows its figures first and the warning counts as shown.
- **Crisis (rule 8, FR-32a/b/c):**
  - **Triggers at month end:** below zero; missed minimum (`card_minimum_missed_months` ≥ 2); debt (`net_debt_excl_family` > max(`debt_and_loan_multiplier` × `average_wage_3m`, `crisis_debt_floor`), compared exactly). Under 18, only below zero can happen.
  - **Cooldown:** 2 months (config), except month 60. The opening recheck skips a crisis when no trigger is true.
  - **Steps:** up to 3, each offering only the options possible now. Asking family and ignoring are always offered, month 60 included.
  - **Free actions:** money actions, open options and activity planning use no step, and the triggers are rechecked after them. Money in a crisis month goes first to a negative current account, then to overdue minimums.
  - **Ending:** the crisis ends when no trigger is true (`solved`), when the player ignores it (`ignored`), or after step 3 (`used_up`). It is never fatal before 20. The loss ending applies when the same trigger is true at the end of months 59 and 60.
- **Answer key and NFRs:**
  - **Tests:** the worked examples are tests: 12 (plan), 3 and 18g (loan), 4 (F3), 7 (warning), 8 (family), 9a-f, 10 and 11, 27, and F4.
  - **Refusals (NFR-7):** every refusal has its own test and leaves the game unchanged.
  - **Seeds (NFR-6):** the seeded users are asserted in CI.

## Technical Decisions

- **Slice (AD-21):** `features/credit/` (backend and frontend) imports only itself and `shared`. The plan is all `credit`'s.
- **Crisis options, as built in 7.7:**
  - **Providers:** `add_crisis_options(order, provide)` returns `CrisisOption(id, possible, lands_month, effect, amount)`. The providers are `belongings` 10 (sell), `work` 20 (extra shifts, take a job) and `money` 30 (lower spending, withdraw BSU). `credit` collects them via `ctx.crisis_options` and adds its own options: `card_off`, `ask_family`, `ignore`, and now `payment_plan`.
  - **The plan's id:** `payment_plan` is already in `CrisisOptionId`.
  - **When an option shows:** only when the crisis event has a text for it, it is `possible`, and `lands_month ≤ 60`. `engine_options.payment_plan` is optional in the content model, and **no crisis event has it yet**.
  - **Records:** a crisis step makes no choice record of its own.
- **Crisis machinery, as built:**
  - **Runs and the action:** `credit` keeps a `CrisisRun` per crisis (the start snapshot, the steps, `ended`). `crisis_choice{option}` takes a step, the fact `crisis_open` (121) sets `pending` = `crisis_step`, and continue is refused `409 cannot_continue` (reason `crisis_step`) by `life`'s `choice_guard` 20. There is no credit guard.
  - **The hook:** `credit`'s after-action hook (10) fills in the run's event, pays overdue minimums from the current account above 0, rechecks, and leaves an ended run alone.
  - **«Owed»:** max(−current, 0) + max(overdue, debt above the line).
- **Debt step (`debt` slot):** consumer-loan interest is 5, the card bill 10 (its interest first), the family instalment 20 and the consumer-loan instalment 30. The plan's interest and instalment need their own orders, with interest charged before instalments (AD-9). Each order goes in `backend/tests/kernel_order.txt`.
- **Ledger (AD-9):** follow the consumer loan's pattern, a debt balance in `LedgerSection`.
  - **The card-to-plan move** is `internal`, and borrowed money is never `in` or `out`.
  - **Interest** is `interest/charged` under its own system cause.
  - **Instalments** are a `PayRow` like `consumer_loan_instalment`: covered from savings, then below 0.
  - **Early payoff** is covered, never goes below 0, and is refused above what the accounts hold.
  - **Readers:** `goals.debt` and `causes.py` must read the plan balance.
- **Facts (AD-16):** `credit` provides `has_payment_plan` (declared, with no provider until 7.8). `net_debt_excl_family` (120) must add the plan balance. While a plan runs, `card_use_on` is false, so `ledger.card_use` gives None. Other slices read facts, never the `credit` section.
- **Upcoming costs (FR-57):** `credit` owns orders 50-59. Family is 50, the loan 51 and the card 59 (as a balance row, out of the total). The plan's next instalment is still to come: an `internal/transfer` row checked in `credit`'s own tests, like the loan's.
- **View/API (AD-13):** figures are strings beside raw ints. Amount actions carry `min`, `max` and `step`. New refusal codes (e.g. card use on while blocked, a plan payoff with no plan) each go into the AD-13 table with their check order.
- **Determinism (AD-6):** amounts are `int` kroner and rates `Decimal`, rounded only through rule 2. Draws are stored on first use, and all figures are config.
- **Content (AD-7):** a crisis event has `trigger` (`below_zero`, `missed_minimum`, `debt`, `general` as the fallback), 1-3 step texts with the `{owed}` placeholder, one Norwegian text per engine option (no digits), and the endings `solved`, `ignored` and `used_up`. Ask family and ignore are required.

## UX & Interaction Patterns

- **Crisis step (UX-DR27):** a Hjem gate (`crisis` before the event, `crisisEnd` after it). It shows «Valg n av maks 3» with three step pills, what is owed, the warning's figures with (i) when one is due, and the options with when each lands and what each brings. The end screen lists what changed («Du valgte: …»). The tone never scolds (NFR-8).
- **Plan wording:**
  - **The option:** «Del opp hele kortgjelden», never «betalingsavtale». The option shows the monthly instalment against what is left each month.
  - **Disclosure D20:** «Forenklet: … nedbetalingslån over 12 måneder med samme rente som kortet, og kortet sperres …» comes with the first plan offer. D-disclosure triggers are tracked in #426.
  - **Not specified:** the UX doesn't yet specify the blocked card panel or a plan panel.
- **Card panel (UX-DR24):** on `/penger`. It shows used of limit, the rate, this month's interest, «Ikke betalt» with «Betal … nå», the «Bruk kortet» switch (focus stays), and «Slik betaler du kortregningen».
- **Crisis check (UX-DR26):**
  - **The band:** «Ingen krise på vei», or «Krise i <måned> hvis du fortsetter nå» («… hvis det fortsatt gjelder da» in a cooldown). The confirm sheet has «Til banken» first and «Fortsett likevel» second.
  - **Months 59 and 60:** they have their own lines. In month 60, a new trigger reads «Ingen krise, men dette gjelder nå».
  - **Overdue paid:** the row turns to «Kortet er betalt».
- **«Hva kommer neste måned»:** lists each instalment, with the card as a balance row out of the total.
- **Reference flow:** two missed minimums start a crisis. «Spør mamma om hjelp» covers 500 of 700, and the next choice is «Del opp hele kortgjelden» or selling the moped.

## Cross-Story Dependencies

- **7.8 builds on:**
  - **7.7:** crisis options, run, hook and view.
  - **7.1/7.2:** the card balance and bill, and the card-use switch and `ledger.card_use`.
  - **7.3:** rule 4's annuity. Rule 4 stays if 7.3 is cut.
  - **7.5:** `net_debt_excl_family`.
  - **3.6:** `goals.debt`.
  - **9.4:** upcoming costs.
- **Content:** 7.8 must add a `payment_plan` text to the crisis events E-130–E-133 and E-372–E-374 (v1) and E-130–E-133 (test-v1), or the option never shows. The seeded runs' careful crisis policy (ask_family, card_off, lower_spending, extra_shifts, sell, ignore) doesn't know the plan yet.
- **Open:**
  - #406: the per-trigger crisis gate is a report only.
  - #426: D-disclosure triggers.
  - #457: crisis events before 18.
  - Story 9.1 explains interest shares.
