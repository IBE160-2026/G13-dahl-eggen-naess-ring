# Epic 7 Context: Kort, lån og kriser

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Let the player borrow and feel what it costs. From 18, with a steady wage, they can get a credit card and choose how the bill is paid. They can also take a consumer loan (Extension) and, from 15, borrow from family. The game warns them when card interest starts, and when money goes wrong it runs a crisis month with up to three steps that always leave a way out, including a payment plan for the card debt. This is the core of UJ-4 and the LK20 aim of reflecting on credit. It also exercises the loss ending that Epic 4 built. The epic builds the new `credit` slice. At the start of Epic 7, the `debt` and `crisis_recheck` month-step slots exist with no handlers. The derived flags `has_card`, `has_consumer_loan` and `has_payment_plan` are declared but have no provider. `triggers.py` evaluates only `below_zero`, so `missed_minimum` and `debt` are always false.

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
  - **Who can get one:**
    - The player must be 18 or older (from month 37) and have a steady wage, which means wage income in each of months M, M−1 and M−2 (rule 6, rule 8).
    - The card opens in the money view in month 37, and its offer message comes in month 39 (FR-18).
    - The player gets one card per playthrough. It can't be closed, and it stays open if the wage stops (FR-48).
    - Taking a card under 18, without a steady wage, or a second time is refused (NFR-7).
  - **Limit, rate and fees:**
    - The limit is fixed for the playthrough. It is config, NOK 5,000-10,000, default 10,000.
    - The rate is 22.6 % a year.
    - There are **no fees**, for overlimit or late payment (disclosure D11, shown when the card opens in month 37). D4 discloses the credit approval rules.
  - **The bill:**
    - The bill is paid at the debt step. It is the card balance at that point, including this month's card-payable costs.
    - If the whole balance is paid, no interest is charged.
    - Otherwise, interest (balance × 22.6 % / 12, rounded under rule 2) is charged on the whole balance first, and then the payment is made.
    - The bill is paid from the current account, then savings, and never takes the current account below 0.
  - **The minimum:** the larger of 3.5 % of the balance *before* this month's interest (rounded under rule 2) and NOK 300. If the whole balance after interest is smaller, the minimum is that balance. Paying the minimum never counts as paying in full.
  - **Payment modes:** whole balance, minimum, or a fixed amount in NOK 100 steps of at least the minimum.
    - The fixed amount pays the larger of the fixed amount and the minimum plus anything overdue. The setting alone never causes a missed minimum.
    - A fixed amount at or above the balance pays it in full with no interest.
    - A mode change applies from the next bill. If no mode is set, which happens only in engine tests, the whole balance is paid.
  - **Missed minimums:**
    - Paying less than the minimum is a missed minimum. It leaves an overdue amount (the minimum minus what was paid), and later payments cover the overdue amount first.
    - With the mode on minimum, the bill pays the minimum plus anything overdue.
  - **Extra payments:**
    - An extra payment lowers the balance at once and doesn't undo this month's interest.
    - It can be at most the card balance (overdue amount included) and at most what the accounts hold. A larger amount is refused.
  - **Purchases (7.2):**
    - With card use on, a purchase goes on the card only if the whole amount fits under the limit. It is never split.
    - An event purchase that doesn't fit is paid whole from the current account, then savings, with a "card declined" note. This is an NFR-7 non-refusal case.
    - Interest can take the balance above the limit, and the card then takes nothing until the balance is under the limit again.
    - Card-payable costs and spending go on the card first, as far as they fit (rule 16).
  - **What the game shows:** this month's interest in kroner and the minimum-only payoff time and total, from the engine.
- **Consumer loan (rule 4, FR-25, Extension):**
  - **Who can take one:** a player of 18 or older with a steady wage, not in months 59-60, with one loan at a time.
  - **Terms:**
    - The loan is an annuity at 15 % a year. The term is 12, 24 or 36 months (config).
    - The amount is from NOK 5,000 up to 3 × the 3-month average wage, minus other debt except family loans. It is rounded down to NOK 1,000 and picked in NOK 1,000 steps.
  - **Timing:** the loan is paid out at once. Its first interest and instalment come at month M+1's debt step.
  - **Payments:**
    - Instalments are always charged, even below 0.
    - Early payoff is free.
    - What's left at 20 is debt.
- **Family loan (rule 4, FR-27):**
  - **Terms:**
    - A family loan is possible from 15 and is not bank credit. The player can have one at a time, and the rate is 0 %.
    - Each instalment is the amount ÷ months, rounded under rule 2, and the last instalment makes the total exact.
  - **Asking:**
    - Whether family helps, and how much, is drawn once per event or crisis month and stored. Asking again shows the same answer, moves nothing and uses no crisis step.
    - Family may lend all or part, give money, give only advice, or say no.
  - **Instalments:**
    - An instalment the accounts can't cover *in full* isn't paid at all that month. It moves to the end of the loan and stress rises by 5, capped at 50. An instalment is never split, and it never takes the account below 0.
  - **Debt rules:** family loans don't count in the rule 8 debt trigger. They do count as debt at 20 (rule 13).
- **Card warning (FR-31):**
  - **When it comes:** in the month a bill isn't paid in full, after a month that had a full payment or no balance. It is the month's event, so it makes a quiet month active, and it shows before the next interest charge.
  - **What it says:** the interest, the balance and the minimum-only time and total. It also says whether the player *couldn't* pay or *chose* to pay less.
  - **Its options:**
    - "Chose to pay less" adds an option to switch the bill to the whole balance.
    - Other options show only when they are possible.
  - **Limits:** it never starts a crisis. Inside a crisis month, the crisis shows the warning's figures first, and the warning counts as shown.
- **Crisis (rule 8, FR-32a/b/c):**
  - **The triggers** are checked at every month end:
    - **Below zero:** the current account is below 0.
    - **Missed minimum:** the minimum was missed two months in a row and is still unpaid.
    - **Debt:** net debt is above max(3 × the 3-month average wage, NOK 5,000). Net debt is card + consumer loans + payment plans − positive current account − savings (not BSU), never below 0, and excludes family loans.
    - Before 18, only below zero can happen.
  - **How a crisis month starts:**
    - When a trigger is true and no cooldown runs, the next month is a crisis month. The cooldown is 2 months (config), except in month 60.
    - The triggers are rechecked when that month opens, after rule 1 up to savings interest. If none is true, the crisis is skipped with a `crisis_skipped` note, no stress and no cooldown, and the event is chosen again.
    - There is one crisis per month. Its event follows the most urgent trigger (below zero > missed minimum > debt) and the player's age, preferring the one seen longest ago, and it names all true triggers.
  - **Steps:**
    - A crisis month has up to 3 steps. Each step shows only options that are possible now, each says when it lands, and none lands after month 60.
    - Asking family and ignoring the crisis are always offered.
    - Money actions, open options and the plan use no step. The triggers are rechecked after them.
  - **Money arriving:** in a crisis month, money arriving goes first to a negative current account, then to overdue minimums.
  - **How it ends:**
    - The crisis ends when no trigger is true, when the player ignores it, or after the third step. Until then, continue is refused with `cannot_continue`.
    - A crisis is never fatal before 20.
    - The loss ending applies when the *same* trigger is true at the end of both month 59 and month 60.
- **Payment plan (rule 15):**
  - The whole card balance becomes a 12-month annuity (config) at the card's rate. Worked example 12: NOK 10,000 → 939 × 11 + 935.
  - The card is blocked and card use is off until the plan is paid. Turning card use on is refused.
  - The player can have one plan at a time. Instalments are always charged, and early payoff is free.
- **Answer key:** the worked examples become tests, one per case:
  - 3 and 13 (loan and its cap), 4 (NOK 3,200 at the minimum → 13 months, NOK 3,606, F3) and 7 and 7b (warnings)
  - 8 (family loan), 9a-f (debt trigger), 10 and 11 (cadence and month 60) and 12 (plan)
  - 18g (loan in month 58) and 27 (card-paid activity)
  - F4: one test per trigger
- **NFR-7:** every refusal has its own test, with `null` and omitted fields tested separately, and leaves the game unchanged. NFR-6: the seeded users «just before 18 with a steady wage» (7.1) and «in debt with a crisis due» (7.7) are asserted in CI.

## Technical Decisions

- **Slice (AD-21):**
  - **Where the code lives:** in `features/credit/` (backend and frontend). It imports only itself and `shared`.
  - **Other slices:** it contributes through the extension points and never imports or writes another slice's section. The crisis options of `money` (lower spending, BSU withdrawal) and `work` (extra shifts, a job) are registered in those slices' own folders. Story 7.7 names these on its Touches line.
  - **Registration order:** every registration gets an explicit `order`, and `backend/tests/kernel_order.txt` is updated with it.
- **Month-step conventions (rule 1, AD-21):**
  - **Open phase order:** `income` → `tax` → `fixed_costs` → `everyday_costs` → `unexpected_expense` → **`debt`** → `savings_interest` → **`crisis_recheck`** → the kernel's `selection`.
  - **What `credit` registers:**
    - In the `debt` slot: interest on the card and on each loan or plan *first* (each is its own `interest/charged` ledger call that raises that balance), then the instalments and the card bill.
    - In the `crisis_recheck` slot: the opening recheck.
  - **Close:** the continue phase runs the kernel step `triggers` (rule 8, reading facts) after `december_bsu` and before `close_month`. It keeps each month end's true triggers for the loss check.
  - **Timing:** a loan, family loan or plan taken in month M first pays at M+1's debt step.
- **Ledger (AD-9):**
  - **One writer:** every balance change goes through `shared/engine/ledger.py`.
  - **New in Epic 7:**
    - the card as a payment source in `ledger.pay()` (7.2, a kernel part)
    - the card bill and family-loan row (current account, then savings, never below 0)
    - instalments on the `always` row
    - extra payments and early payoffs on their FR-45 row, refused above what the accounts hold
    - The card joins `money_for_choices`.
  - **Flow classes:**
    - Interest is `interest/charged`.
    - Loan payouts, instalments, card bill payments, early payoff and the card-to-plan move are `internal`. Borrowed money is never `in` or `out`.
    - A card purchase counts as `out` when it is made.
  - **Causes:** card interest is split over the balance's cause parts by largest remainder (example 27c: 8 kr links to the concert). The ledger also fills `choice_interest` for FR-39's debt line. Rule 12's debt-interest row reads `ledger.interest_charged_this_month`.
  - **Not choices:** card switches, payment modes and payments are not choices and carry system causes. Crisis options and family help taken in events are choices.
- **Facts (AD-16):** `credit` provides `has_card`, `card_minimum_missed_months`, `card_use_on`, `card_limit` (Story 7.2: in place of `card_room_left`), `net_debt_excl_family`, `has_consumer_loan`, `has_family_loan` and `has_payment_plan`. It reads `steady_monthly_wage` and `average_wage_3m` from `work`, both gross. `triggers.py` and `ledger.pay()` read these facts and never the `credit` section.
- **Other extension points:**
  - selection proposers: the card offer, the card warning and crisis events (`EVENT_ORDER` gets the crisis and the card warning before `follow_up`)
  - message actions: taking the card
  - effect handlers: family help
  - crisis options: `CrisisOption(id, possible, lands_month, effect)`
  - after-action hooks: the crisis recheck and the rule 8 money-in order
  - continue guards: an unfinished crisis
  - view parts: the card panel, the crisis band and `continue_warning` through the kernel's precedence table
  - upcoming costs: instalments
  - seeds
- **Quotes (AD-13, AD-18):** `GET /api/game/quote?kind=loan&amount=&term=` lives in `features/credit/api.py`. It is read-only, writes nothing and uses the same eligibility function and refusal code as the take-loan action. A bad parameter is `422 invalid_input`. The client keeps quotes in the sheet and never in the store.
- **View and API (AD-13):**
  - The backend renders every figure as a string, beside the raw integer.
  - Each amount action carries `min`, `max` and `step`. For the fixed card amount, `min` is the minimum rounded up to NOK 100, `step` is 100 and `max` is the card limit (#163).
  - Refusals use the stable codes: `cannot_continue`, `invalid_option`, the amount codes and others. Each code goes in the AD-13 table when it is added.
  - `pending` gains `crisis_step`.
- **Money and determinism (AD-6):** amounts are `int` kroner. Rates are `Decimal` from config, and rounding goes only through the rule 2 function. Every draw (family help, crisis event) is keyed through `draws.py` and stored on first use. All figures (limit, rates, minimum %, floor, cooldown, terms, multiplier) are config. The engine has no defaults for them.
- **Content (AD-7):**
  - Crisis events follow the addendum's crisis schema: a trigger, 1-3 steps, engine options from a fixed list, and the endings solved, ignored and steps used up. The card warning follows its own schema: two reason texts and engine options.
  - The card and loan offers carry a tip and a teaching point (FR-19). The cost in kroner stays even if FR-19 is cut.
  - The playtest minimum needs ≥ 1 crisis event per trigger.

## UX & Interaction Patterns

- **Card panel (UX-DR24, `/penger` from 18):**
  - **Layout:** the card shows as an account row (a signed balance, with the limit in the sub line). A white section follows with used of limit, the yearly rate and this month's interest.
  - **Overdue:** when something is overdue, the section shows «Ikke betalt» with a coral «Betal … nå».
  - **Controls:**
    - The switch «Bruk kortet» (`role="switch"`) says where purchases go.
    - «Slik betaler du kortregningen» is 3 option radio cards: the whole bill (no interest), «det minste» (with its time and interest) and a fixed amount with a 100 kr stepper.
  - **Behaviour:** a change applies from the next bill, and focus stays on the control. The panel is composed into `/penger` by the route in `src/app/`.
- **Consumer loan (UX-DR25):**
  - **The sheet:** «Se hva et lån koster» opens a sheet with term toggles for 12, 24 and 36 months. It shows the amount, rate, monthly payment, last payment, total and cost.
  - **When blocked:** the row is locked with the reason in months 59-60 or when the player isn't eligible.
- **Crisis check (UX-DR26):**
  - **The band:** a status band at the top of the bank reads «Ingen krise på vei» or «Krise i <måned> hvis du fortsetter nå». During a cooldown it reads «… hvis det fortsatt gjelder da».
  - **The confirm sheet:** when a trigger is true, the hub repeats the band, and continuing opens a confirm sheet with «Til banken» first and «Fortsett likevel» second.
  - **Months 59 and 60:** both have their own texts.
  - **Focus:** paying what is overdue moves focus to the band.
- **Card warning and crisis (UX-DR27):**
  - **Card warning:** a Hjem gate event. Its facts card comes first with an (i) on «det minste», and the tone never scolds (NFR-8).
  - **Crisis step:** a Hjem gate. It shows «Valg n av maks 3» with three step pills, what is owed, and the options with when each lands. The end screen lists what changed.
  - **Navigation:** the other tabs stay usable during a crisis. Only the server's `cannot_continue` keeps the month from closing.
  - **Gate order:** `gateFor` order puts the event (the card warning) before the crisis step.
- **Amount entry (UX-DR44):** extra card payments, early payoffs and the loan amount use the shared field with `min`, `max` and `step` from the view. With no balance, the extra payment is locked with «Du skylder ingenting på kortet.».
- **Words:** «Bruk kortet», «det minste», «Del opp hele kortgjelden» and «Spør mamma om hjelp». Never-stored repeats read like «Hun har allerede lånt deg 500 kr».

## Cross-Story Dependencies

- **Within Epic 7:**
  - 7.1 builds the card, its state and the debt step, which every other story uses.
  - 7.2 adds the card to `ledger.pay()` (a kernel part).
  - 7.5's triggers need the card facts (7.1) and the loan facts (7.3 and 7.8). Until 7.7 exists, a crisis month opens as an ordinary month.
  - 7.6 and 7.7 add the card warning and the crisis to `EVENT_ORDER`. 7.7 needs 7.4's family help (with the same rules in crisis months) and 7.5's triggers.
  - 7.8 plugs into 7.7's crisis options.
  - 7.3 is Extension: rule 4 stays for family loans and plans even if 7.3 is cut.
- **Earlier epics:**
  - Epic 6: steady wage, 3-month average, jobs and shifts (crisis options) and card-payable activities (7.2, with one engine function for the plan's «Mangler» and the place action)
  - Epic 3: savings cover, spending, BSU and costs
  - Epic 4: the loss ending (its tests run on played states from 7.7) and the year end
  - Epic 5: the offer messages and open options (card and loan, FR-48)
- **Later epics:**
  - Stories 8.6-8.10 write the library's ~10 crisis events and the NFR-8 tone review.
  - Story 8.3 adds selling the moped as a crisis option.
  - Story 9.4 lists the instalments under upcoming costs.
  - Story 9.1 explains interest shares.
