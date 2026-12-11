# Epic 7 Context: Kort, lån og kriser

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Let the player borrow and feel what it costs. From 18, with a steady wage, they can get a credit card and choose how the bill is paid. They can also take a consumer loan (Extension) and, from 15, borrow from family. The game warns them when card interest starts, and when money goes wrong it runs a crisis month with up to three steps that always leave a way out, including a payment plan for the card debt. This is the core of UJ-4 and the LK20 aim of reflecting on credit. It also exercises the loss ending that Epic 4 built. The epic builds the `credit` slice. Stories 7.1-7.6 are built (as-built notes of 2026-12-11): the card, its bill and the debt step, card purchases, the consumer loan, family help, the rule 8 card and debt triggers with the crisis check band and the opening recheck, and the card warning. What is left is the crisis month itself (7.7) and the payment plan (7.8). Until 7.7, a due crisis month that survives the opening recheck opens as an ordinary month.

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

- **Credit card rules (rule 5, FR-26):**
  - **Who can get one:** 18 or older (from month 37) with a steady wage (wage income in each of months M, M−1 and M−2). The card opens in the money view in month 37, and its offer message comes in month 39. One card per playthrough; it can't be closed and stays open if the wage stops. Refusals: `card_held`, `no_steady_wage`, `no_card`.
  - **Limit, rate and fees:** the limit is config (NOK 5,000-10,000, default 10,000), fixed for the playthrough. The rate is 22.6 % a year. No fees (D11).
  - **The bill:** paid at the debt step, from the current account then savings, never below 0. Paid in full means no interest; otherwise interest (balance × 22.6 % / 12, rule 2 rounding) is charged on the whole balance first.
  - **The minimum:** the larger of 3.5 % of the balance before this month's interest and NOK 300, or the whole balance if smaller. Paying the minimum never counts as paying in full.
  - **Payment modes:** whole balance, minimum, or a fixed amount (NOK 100 steps, at least the minimum). A fixed amount pays the larger of itself and the minimum plus overdue, so the setting alone never causes a missed minimum. A mode change applies from the next bill.
  - **Missed minimums:** paying less than the minimum leaves an overdue amount, which later payments cover first, and counts a missed month (`card_minimum_missed_months`).
  - **Purchases (7.2):** with card use on, a purchase goes on the card only if the whole amount fits under the limit. It is never split. An event purchase that doesn't fit is paid from the accounts with a "card declined" note. Interest can push the balance above the limit, and the card then takes nothing.
- **Consumer loan (rule 4, FR-25, Extension):** 18+, steady wage, not months 59-60, one at a time. An annuity at 15 %, with a term of 12/24/36 months (config). The amount is NOK 5,000 up to `debt_and_loan_multiplier` × the 3-month average wage, minus other debt except family loans, in NOK 1,000 steps. Instalments are always charged, even below 0, and early payoff is free. Under 18 the bank shows no loan part at all.
- **Family loan (rule 4, FR-27):**
  - **Terms:** from 15, 0 %, one at a time. Equal instalments, and the last one makes the total exact.
  - **Asking:** the answer is drawn once per event or crisis month and stored. Asking again shows the same answer, moves nothing and uses no crisis step. Family may lend all or part, give money, give advice only, or say no. While a loan runs, they lend nothing more.
  - **Instalments:** an instalment the accounts can't cover in full is not paid. It moves to the end, and stress rises by 5 (capped at 50). Family loans are excluded from the debt trigger, but they count as debt at 20.
- **Card warning (FR-31):** comes in the month a bill isn't paid in full, after a month with a full payment or no balance. It makes a quiet month active and never starts a crisis. It says whether the player couldn't pay or chose to pay less. Inside a crisis month, the crisis shows the warning's figures first, and the warning counts as shown.
- **Crisis (rule 8, FR-32a/b/c):**
  - **Triggers (at every month end):** below zero (the current account is below 0); missed minimum (`card_minimum_missed_months` ≥ 2); debt (`net_debt_excl_family` > max(`debt_and_loan_multiplier` × `average_wage_3m`, `crisis_debt_floor`), compared exactly). Before 18, only below zero can happen.
  - **Start:** a true trigger with no cooldown makes the next month a crisis month. The cooldown is 2 months (config), except in month 60. The opening recheck skips the crisis when no trigger is true: a `crisis.skipped` note, no stress, no cooldown, and the event is chosen again.
  - **The event:** one crisis per month. It fits the most urgent trigger (below zero > missed minimum > debt) and the player's age, preferring the one seen longest ago. It is stored and names all true triggers. Fallback: the next most urgent trigger, then a general crisis event, and the content check reports the gap. 7.7 writes one starter crisis event per trigger.
  - **Steps:** up to 3. Each shows only options possible now, with when each lands, and hides options landing after month 60. Asking family and ignoring are always offered. Engine options come from a fixed list: sell (the moped), extra shifts, take a job, lower the spending level, withdraw BSU, payment plan, turn card use off, ask family, ignore.
  - **Free actions:** money actions, open options and the plan use no step, and the triggers are rechecked after them. In a crisis month, money arriving goes first to a negative current account, then to overdue minimums.
  - **Ending:** a crisis ends when no trigger is true, when the player ignores it, or after the third step. Until then continue is refused with `cannot_continue`. The end screen lists what changed. A crisis is never fatal before 20. The loss ending applies when the same trigger is true at the end of both month 59 and month 60. Ignored debt keeps growing and starts new crises after each cooldown.
- **Payment plan (rule 15):** the whole card balance becomes a 12-month annuity (config) at the card rate (example 12: NOK 10,000 → 939 × 11 + 935). The card is blocked and card use is off until the plan is paid, and turning it on is refused. One plan at a time. Instalments are always charged, and early payoff is free, but refused above what the accounts hold.
- **Answer key:** the worked examples are tests: 3, 13, 18g (loan), 4 (F3), 7 and 7b (warning), 8 (family), 9a-f (debt trigger), 10 and 11 (cadence, month 60), 12 (plan), 27 (card-paid activity), and F4 (one test per trigger).
- **NFR-7 / NFR-6:** every refusal has its own test, leaves the game unchanged, and tests `null` and omitted fields separately. The seeded users «just before 18 with a steady wage» (7.1) and «in debt with a crisis due» (7.7) are asserted in CI.

## Technical Decisions

- **Slice (AD-21):** `features/credit/` (backend and frontend), importing only itself and `shared`. Other slices register their own crisis options in their own folders: `money` (lower spending, BSU withdrawal), `work` (extra shifts, a job) and `belongings` («sell the moped», at rule 14's resale value, reusing 8.3's `sell_moped` sale; changed 2026-12-11, moved from 8.3). Story 7.7's Touches line is `money`, `work`, `belongings`. Every registration has an explicit `order`, and `backend/tests/kernel_order.txt` is updated with it.
- **Month step:** the open phase runs `income` → `tax` → `fixed_costs` → `everyday_costs` → `unexpected_expense` → `debt` → `savings_interest` → `crisis_recheck` → `selection`. In `debt`, the card bill is order 10 and the family instalment order 20. Interest on each balance is charged first (`interest/charged`), then instalments and the bill. `crisis_recheck` 10 calls `triggers.recheck_crisis`. A loan, family loan or plan taken in month M first pays at M+1's debt step.
- **Kernel triggers section:** `TriggersSection` holds `previous`/`latest` month-end records, `crisis` (`CrisisMonth{month, true}`, from which the cooldown runs) and `skipped`. `triggers.crisis_in(state, month)` gives the crisis month with the triggers true at its opening recheck, and it stays in the kernel (changed 2026-12-11, spec 7.5). `crisis_check(...)` feeds the view, once on the after-the-plan copy.
- **Ledger (AD-9):** every balance change goes through `shared/engine/ledger.py`. Loan payouts, instalments, bill payments, early payoff and the card-to-plan move are `internal`, and borrowed money is never `in` or `out`. Card interest is split over the balance's cause parts by largest remainder, and the ledger fills `choice_interest`. Card switches, modes and payments are not choices. Crisis options and family help are choices.
- **Facts (AD-16):** `credit` provides `has_card`, `card_minimum_missed_months`, `card_use_on`, `card_limit` (in place of `card_room_left`), `net_debt_excl_family`, `has_consumer_loan`, `has_family_loan`, `family_instalment_postponed` and `has_payment_plan`. It reads `steady_monthly_wage` and `average_wage_3m`. Other slices and `triggers.py` read the facts, never the `credit` section.
- **Extension points still to wire (7.7/7.8):**
  - selection proposer for crisis events. The crisis goes before `card_warning` in `EVENT_ORDER`, and `card_warning` is first today.
  - crisis options `CrisisOption(id, possible, lands_month, effect)`, collected, filtered and applied by `credit`'s crisis step through the effect handlers
  - after-action hooks (changed 2026-12-11, moved from 7.5 to 7.7): the trigger recheck after money actions and rule 8's money-in order. They run after slice actions and option choices, never after kernel actions or on a completed life.
  - continue guard: an unfinished crisis → `409 cannot_continue`
  - `pending` = `crisis_step`
  - upcoming costs: the payment-plan instalment (7.8, orders 50-59; family 50, loan 51 and the card 59 already exist)
  - seeds
- **View/API (AD-13):** every figure is rendered as a string beside the raw int. Amount actions carry `min`, `max` and `step`. Stable refusal codes, each added to the AD-13 table. `GET /api/game/quote` is read-only and shares the take-loan eligibility function. The `crisis` view part already has `check` and `skipped`, with texts of the `crisis` kind (T-720-T-736).
- **Determinism (AD-6):** amounts are `int` kroner and rates `Decimal` from config, rounded only through rule 2. Every draw (family answer, crisis event) is keyed through `draws.py` and stored on first use. All figures are config.
- **Content (AD-7):** crisis events follow the addendum's crisis schema: a trigger, 1-3 steps, engine options from the fixed list (Norwegian text only, no amounts), and the endings solved, ignored and steps used up. The content check requires ask family and ignore in every crisis event, and the playtest minimum needs at least one crisis event per trigger.

## UX & Interaction Patterns

- **Card panel (UX-DR24):** on `/penger` from 18. It has used of limit, the rate, this month's interest, «Ikke betalt» with «Betal … nå» when overdue, a «Bruk kortet» switch, and «Slik betaler du kortregningen» as 3 radio cards. Focus stays on the control.
- **Loan sheet (UX-DR25):** «Se hva et lån koster» with 12/24/36 toggles. When locked, it shows the reason.
- **Crisis check (UX-DR26):** a band, «Ingen krise på vei» / «Krise i <måned> hvis du fortsetter nå» (in a cooldown «… hvis det fortsatt gjelder da»). The confirm sheet has «Til banken» first and «Fortsett likevel» second. Months 59 and 60 have their own texts.
- **Card warning and crisis (UX-DR27):** both are Hjem gates. `gateFor` orders the event (the card warning) before the crisis step. The crisis step shows «Valg n av maks 3» with three step pills, what is owed, and the options with when each lands. The end screen lists what changed. The other tabs stay usable, and only the server's `cannot_continue` blocks the close. The tone never scolds (NFR-8).
- **Words:** «Bruk kortet», «det minste», «Del opp hele kortgjelden», «Spør mamma om hjelp». A repeated ask reads like «Hun har allerede lånt deg 500 kr».

## Cross-Story Dependencies

- **Within Epic 7:**
  - 7.7 needs 7.4's family help (the `ask_family` action, with the same rules in crisis months), 7.5's triggers, `crisis_in` and recheck, and 7.6's warning, which it absorbs in a crisis month.
  - 7.8 plugs into 7.7's crisis options and adds its instalment to the debt step and to upcoming costs.
  - 7.3 is Extension: rule 4 stays for family loans and plans even if 7.3 is cut.
- **Other epics:**
  - Epic 6 provides the steady wage, the 3-month average, and jobs and extra shifts (crisis options).
  - Epic 3 provides the spending level, BSU withdrawal and savings cover.
  - Epic 4's loss-ending tests now run on played states from 7.7.
  - Story 8.3's `sell_moped` sale is reused for the crisis option.
  - The content check's seeded runs stop at a crisis `pending` until 7.7 adds a crisis policy.
  - Stories 8.6-8.10 write the ~10 crisis events and do the NFR-8 tone review.
  - Story 9.1 explains interest shares.
