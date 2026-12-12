# Epic 7 Context: Kort, lån og kriser

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Let the player borrow and feel what it costs. From 18, with a steady wage, they can get a credit card and choose how the bill is paid. They can also take a consumer loan (Extension) and, from 15, borrow from family. The game warns them when card interest starts, and when money goes wrong it runs a crisis month with up to three steps that always leave a way out, including a payment plan that splits the whole card debt. This is the core of UJ-4 and the LK20 aim of reflecting on credit, and it exercises the loss ending from Epic 4. The epic builds the `credit` slice. Stories 7.1-7.7 are built (as-built notes of 2026-12-11). Only the payment plan (7.8) is left. It plugs into 7.7's crisis options.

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

- **Card (rule 5):**
  - **Terms:** 18+, steady wage, one per playthrough. The limit is config (default 10,000) and the rate is 22.6 %, with no fees.
  - **The bill:** paid at the debt step, never below 0. Interest is charged first on the whole balance unless the bill is paid in full.
  - **The minimum:** the larger of 3.5 % and NOK 300. A short payment leaves an overdue amount and counts a missed month.
- **Card use:** a purchase goes on the card only if the whole amount fits under the limit, and it is never split.
- **Rule 4 annuity:** `P·r/(1−(1+r)^−n)` with `r` = annual rate / 12, rounded per rule 2. The last payment makes the total exact. A loan, family loan or plan taken in month M pays out at once, and its first interest and instalment come at M+1's debt step.
- **Consumer loan:** 15 %, 12/24/36 months, with instalments always charged. **Family loan:** 0 %, and an instalment that isn't covered in full moves to the end with +5 stress.
- **Crisis (rule 8, as built in 7.7):**
  - **Triggers:** below zero, two missed minimums, or net debt over max(3 × the 3-month wage, NOK 5,000). Net debt counts the card, consumer loans **and payment plans**, minus savings and a positive current account. Family loans are left out.
  - **Steps:** up to 3. Only options possible now are shown, each with when it lands, and options landing after month 60 are hidden. Asking family and ignoring are always offered.
  - **Ending:** a crisis ends `solved`, `ignored` or `used_up`. Money actions use no step, and the triggers are rechecked after them.
- **Payment plan (rule 15, FR-32b) — Story 7.8:**
  - **The option:** offered as a crisis option only when the card balance is above 0 and no plan is running. Taking it uses a crisis step, because its effect comes later.
  - **The plan:** the whole card balance becomes a 12-month annuity (the term is config) at the card's rate. Worked example 12: NOK 10,000 gives 939 × 11 + 935, NOK 11,264 in total and NOK 1,264 interest, against 51 months and NOK 5,508 at the minimum only.
  - **The card:** blocked until the plan is paid. Card use is off, and spending comes from the accounts. Turning card use on while the plan runs is refused (NFR-7).
  - **Instalments:** charged like consumer-loan instalments, always, even below NOK 0 (FR-45). The first one comes at M+1. Plan interest is `interest/charged` on the plan balance, before the instalment.
  - **Early payoff:** free, paid from the current account then savings. An amount above what they hold is refused (NFR-7).
  - **Debt:** a plan counts in the debt trigger and as debt in the goal check at 20.
  - **What the option shows:** the monthly instalment against what the player has left each month, and when the plan lands.
  - **Disclosure D20:** shown at the first plan offer. «Forenklet: I spillet blir en betalingsavtale et nedbetalingslån over 12 måneder med samme rente som kortet, og kortet sperres til lånet er betalt. I virkeligheten avtaler du vilkårene med banken.»
- **Tests:** every refusal has its own test and leaves the game unchanged, with `null` and omitted fields tested separately (NFR-7). Worked example 12 is a unit test.

## Technical Decisions

- **Slice (AD-21):** `features/credit/` imports only itself and `shared`. Every registration has an explicit, unique `order`, and `backend/tests/kernel_order.txt` is updated with it.
- **Debt step:** `debt` has the card bill at 10 and the family instalment at 20. The plan's interest and instalment slot in there. Interest on each balance comes first, then instalments and the bill.
- **Ledger (AD-9):** every balance change goes through `shared/engine/ledger.py`. The card is `LedgerSection.card`, the first debt balance. The card-to-plan move, instalments and early payoff are `internal`, and borrowed money is never `in` or `out`. Card interest is split over the cause parts. Crisis options are choices, while payments and card switches are not.
- **Crisis options (as built in 7.7):**
  - **Registering:** `add_crisis_options(order, provide)`, with `provide(state, ctx) → [CrisisOption(id, possible, lands_month, effect, amount)]`. The providers so far are `belongings` 10, `work` 20 and `money` 30, each with its own effect kinds that no content can use.
  - **Collecting:** `credit` collects them through `ctx.crisis_options`, and a duplicate id is a `KernelError`. The plan option is `credit`'s own provider.
  - **Steps:** `crisis_choice{option}` takes a step and makes no choice record by itself. Runs are kept in `credit.crises` (`CrisisRun`).
- **After-action hook:** `credit`'s hook at order 10 pays overdue minimums from the current account above 0, then rechecks the triggers. It leaves an ended crisis alone.
- **Continue guard:** `life`'s `choice_guard` gives `409 cannot_continue` while `pending` = `crisis_step`, driven by the fact `crisis_open`.
- **Facts (AD-16):** `credit` provides `has_payment_plan` (declared, to be provided in 7.8), `card_use_on`, `card_limit`, `net_debt_excl_family` (it must include the plan) and the rest. Other slices and `triggers.py` read the facts, never the `credit` section.
- **Upcoming costs (FR-57):** `credit` owns orders 50-59: family 50, loan 51 and the card 59 (shown as a balance). The plan's next instalment needs a free order in that range, booked `internal/transfer`. Check it in `credit`'s own tests, as with the consumer loan, since no catalogue run takes a plan.
- **View/API (AD-13):** every figure is a string beside the raw int. Amount actions carry `min`, `max` and `step`. Each refusal has a stable code in the AD-13 table.
- **Determinism (AD-6):** amounts are `int` kroner, and rates are `Decimal` from config, rounded only through rule 2.

## UX & Interaction Patterns

- **Crisis step (UX-DR27):** a Hjem gate with «Valg n av maks 3», three step pills and what is owed. Each option says when it lands. The end screen lists what changed, and the tone never scolds (NFR-8).
- **Plan option text:** «Del opp hele kortgjelden» — never «betalingsavtale» or «minstebeløp». The option shows the monthly amount and that the card is blocked, as in «−939 kr i måneden · 12 måneder fra <måned>. Kortet blir sperret.»
- **Card panel (UX-DR24):** on `/penger`, with the «Bruk kortet» switch. While a plan runs, the switch must show it is blocked, and its instalment shows with what comes next.

## Cross-Story Dependencies

- **Story 7.8 builds on:**
  - 7.7's crisis-option point, steps and hook
  - 7.1's card balance, rate and the `card_use` switch, whose turn-on action gains a refusal
  - 7.3/7.4's annuity, early payoff and upcoming-cost patterns
  - 7.5's triggers, since `net_debt_excl_family` gains the plan
- **7.3 is Extension:** rule 4 stays for plans and family loans even if 7.3 is cut.
- **Other epics:**
  - The goal check at 20 (Epic 4/rule 13) counts the plan as debt.
  - Stories 8.6-8.10 write the remaining crisis events. Story 9.4 lists the upcoming costs, and Story 9.1 explains interest.
