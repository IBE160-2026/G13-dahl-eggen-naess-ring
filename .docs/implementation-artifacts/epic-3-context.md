# Epic 3 Context: Pengene i hverdagen

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Make everyday money real. The player gets a bank (`/penger`, surface 17) with a current account, savings and a BSU. They move money between the accounts, earn interest, pay fixed and everyday costs, pick a spending level, meet one unexpected expense a year, and see how close they are to their life goal. The epic owns the `money` slice and adds two kernel parts other epics depend on: the FR-45 payment order with savings cover in `ledger.pay()` (3.4), and `goals.py` for rule 13 (3.6). A life must be playable with no job (worked example 15): wages and tax come in Epic 6, so spending and the BSU deduction stay at 0 kr until then. Stories 3.1 and 3.2 are done, 3.3 is built and in review, and 3.4-3.6 are in the backlog.

## Stories

- Story 3.1: Move money to savings and earn interest
- Story 3.2: Save in a BSU
- Story 3.3: Pay my costs and choose how much I spend
- Story 3.4: Let savings cover what the current account can't
- Story 3.5: Meet unexpected expenses
- Story 3.6: See how close I am to my life goal

## Requirements & Constraints

- **Money actions:** transfer between current account and savings, BSU deposit, full BSU withdrawal, set the spending level, stop an everyday cost. Allowed any time before continue, use no real choice, carry a system cause. Every refusal follows the NFR-7 rule (game unchanged, current view returned, plain Norwegian, own test, `null` and omitted tested separately). Amount refusals, in order: not whole kroner, zero or below, more than the source holds. Transfers are refused until the start's setup is done.
- **Interest (rule 2):** monthly `balance × annual rate / 12`, rounded to whole kroner (0.5 up). Savings 2.87 %, BSU 5.61 % (config). 10 000 kr for 12 months gives 10 289 kr. A negative current account earns no interest and pays no fee.
- **BSU (rule 9):** deposits capped at 27 500 kr per calendar year, a larger one cut to fit (a tested NFR-7 non-refusal). The BSU never pays for anything and never covers a payment. A full withdrawal closes it for good and claws back the deductions received. December deduction: 10 % of the year's capped deposits, rounded once, limited to `tax_this_year` (0 until 6.5).
- **Costs and spending (rules 14, 16):** from the 18th birthday (month 37), mobile and transport (ticket, or moped costs once `owns_moped`, never both). Everyday costs started by an option are charged from the month after, link to that choice, and can be stopped from the bank only with no binding left. Spending Lite/Vanlig/Mye = 60/75/95 % of wage after tax, default Vanlig, change applies next month, 0 with no wage.
- **Payment order (FR-45), one table, one step:**
  - Event option, open option, activity: current account, then savings (card first in Epic 7 when it fits whole; never split).
  - Tax, fixed and everyday costs, consumer-loan and payment-plan instalments, unexpected expenses: current account, then savings as far as they reach; always charged, even below 0.
  - Card bill, family-loan instalments: current account, then savings, never below 0.
  - Spending: current account only, never below 0, never from savings.
  - Extra card payment and early payoff: current account, then savings; more than they hold is refused.
  - BSU never pays. A negative current account can't pay for choices and is paid first by the next income.
- **What a choice can use:** current account + savings, never counted below 0 (plus the card where allowed). Missing amount = price − that. One engine function serves both the view («Mangler … kr») and the refusal. Invariant: the current account is below 0 only when savings are 0, asserted after every payment in the worked examples and seeded runs.
- **Unexpected expenses (FR-24):** one per in-game year (config), drawn month and fitting kind, drawn once and stored. Year 1 draws from months 2-12 only (test over many seeds). Deducted at its step with a system cause, even below 0, uses no active month, shows in the month summary. Owned-item kinds are drawn only while owned and re-checked in their month; if the item is gone, a general kind replaces it. At least one kind needs no flags and fits every age.
- **Goal progress (rule 13):** clamped 0-100 %. Goal 1: net savings vs 100 000 kr. Goal 2: available money vs the 30 000 kr buffer; from month 49 the lower of `lowest_available_from_49` and this month's after-plan figure, debt shown beside it. Goal 3: available money vs the 60 000 kr experience price until bought, then whether available money ≥ 0.

## Technical Decisions

- **Slice (AD-21):** code in `features/money/`; `shared/` only for `ledger.pay()` (3.4) and `goals.py` (3.6). No imports of other slices. Every slot registration updates `backend/tests/kernel_order.txt`.
- **Ledger (AD-9):** the only writer of balances (`current`, `savings`, `bsu`). Transfers and BSU deposits are `transfer()` (money action: `carry_parts=True`, cause `transfer`); a BSU withdrawal is `withdraw_all()`; income is `receive()`; interest is `add_interest(..., cause=)`. `pay(…, row=)` takes the FR-45 row, today `PayRow = Literal["current", "always"]`: `current` raises when the current account can't cover it; `always` (fixed and everyday costs) lets the current account go below 0. 3.4 puts savings cover in front of the rows that use savings and adds the remaining rows the epic needs. A balance's parts sum to `max(amount, 0)`, so a negative balance has none; money into a negative balance fills the deficit first. Cover from savings is flow class `internal`, part of the payment it covers. The caller passes row, flow class and part from one engine table keyed by what is paid. Flow parts: costs `out/costs`, spending `out/spending`, unexpected `out/unexpected`, BSU deduction `in/bsu_deduction`.
- **Month summary lines:** `close_month` stores the month's summary lines (automatic transfers from savings among them) with the totals. Month totals are display-only; no rule reads them. A test asserts for every month that net flows equal the change in balances.
- **Causes and «Hvorfor?» (9.1):** new system causes go in `SYSTEM_CAUSES` and each ships an explain text `system.<name>` in `v1` and `test-v1` (no amounts; a cause holding an interest share also needs `share.<name>`). The ledger's per-month `entries` (with `entry_id`) feed the bank's transaction rows, so new payments show there and in Året (4.2) without bank changes.
- **Facts and steps:** `money` provides `has_bsu`, `bsu_closed`, `bsu_deposited_this_year`, `spending_level`, `spending_this_month`, `own_bills`; `life` provides `everyday_costs`. Read with defaults until their epic: `wage_after_tax` (6), `tax_this_year` (6.5), `owns_moped` (8.3), `experience_bought` (5.4), `life_goal`. Slots: `fixed_costs` 10, `everyday_costs` 10 (costs) and 20 (spending), `savings_interest`, `unexpected_expense` (3.5), continue-phase `december_bsu`.
- **Wellbeing:** spending's social effect goes through rule 12's spending row via `wellbeing.month_inputs`, not `wellbeing.add()` (a spending level is not a choice).
- **Option affordability:** `money_possible` (the `money` effect's check) counts only the current account today; 3.4 makes it current account + savings through the one shared function.
- **Exact money (AD-6):** `int` kroner, `Decimal` rates as quoted strings in config, one rule 2 rounding function. Every figure (rates, costs, shares, cap, expense kinds and amounts) lives in config/content. Expense draws use a `draws.py` key and the draw store; tests pre-fill it.
- **`goals.py` (3.6):** `available_money`, `net_savings`, `debt` read ledger balances only (debt = card + consumer loans + payment plans + family loans; BSU in net savings, not available money; belongings never count). `progress` and `check` also read facts. The kernel calls `goals.record_month_end` after each close from month 49; a document upgraded after month 49 is a partial window.
- **View (AD-13):** the backend formats every amount (U+00A0, U+2212, «kr»); amount actions carry `min`, `max`, `step` plus formatted strings. Hjem's «Hva gikk pengene til?» is the `hub_summary` row slot (`MonthSummaryRow`); money adds `money.spending` 10, `money.costs` 20, `money.bills` 30. The frontend never derives a figure.

## UX & Interaction Patterns

- **Bank (17):** account rows, the open month's transactions (each with a compact «Hvorfor?»), transfer (with a «Til BSU» toggle), the spending cards, «Utgifter hver måned» with «Stopp», and the life-goal progress bar with the percentage beside the heading. Reached through the Penger tab.
- **Amount entry (UX-DR44):** one pattern for every amount action: field named for its action, `inputmode="numeric"`, «kr» after it, linked range hint. The client checks only empty / not whole / too large; the server checks limits. A refusal keeps the typed value. `max < min` locks the action with its reason. A sheet whose save must reach its answer is locked while saving.
- **Can't afford:** an event option or activity shows «Mangler … kr» and stays unselectable only when current account and savings together are short.
- **Month summary (UX-DR29):** «Hva gikk pengene til?» on Hjem under the chips, closed by default; rows open in place. Built: «Hverdagsforbruk» with example purchases (no amounts), «Faste utgifter» with their names, the bills-at-18 line. Still to come: each automatic transfer as «Flyttet fra sparekontoen» with the amount and «Brukskontoen hadde ikke nok» (3.4), the unexpected expense (3.5), evenings (Epic 6). Hidden when it has no rows.
- **Money colours** are marks, never text colour. Only the interest chip is a button; its sheet shows the engine's four-line calculation.
- **Progress after the plan:** once 6.1 adds planning, progress before continue is shown after planned payments, marked «Etter planlagte aktiviteter», with the before figure beside it.

## Cross-Story Dependencies

- **Inside the epic:** 3.3 runs its costs on `pay(row="always")` with no savings cover, so from month 37 the current account can go below 0 while savings hold money. 3.4 closes that interim: savings cover in `pay()`, `money_possible` counting savings, the explain texts T-202/T-203 (`system.mobile`, `system.transport`) reworded (they say the bill is taken «også når brukskontoen ikke har nok»), and the seed targets (`ci-siste`, `ci-ferdig`) and examiner ranges in `life/seeds.py` tightened again. 3.5's expenses pay through 3.4's always-charged row. 3.6 needs the BSU (3.2) for net savings.
- **Earlier epics:** `wellbeing.month_inputs` (2.7); option locking and «Mangler» on events (2.5); «Hvorfor?» and explain texts (9.1); Året's month totals (4.2); seeded test players (2.9). Open question: money booked in December's continue phase (`december_bsu`) falls in no year end; 6.1/6.5 decide.
- **Later epics:** Epic 6 provides wage after tax, `tax_this_year` (6.5) and planning (6.1), whose activities pay through `pay()`. Epic 7 adds card and loan rows to `pay()` and the crisis on a negative account. 8.3 provides `owns_moped` and the moped variant of the bills text. 5.4 provides `experience_bought`; until then goal 3 after a purchase is tested with a stub provider. Options that change or stop a cost or the spending level are deferred until content needs them. Upcoming costs (9.4) can start after this epic.

<!-- Compiled 2026-12-08 from epics.md, the PRD, Rule Set v1, the architecture spine and UX 2026-11-11. Recompiled 2026-12-10 at the start of Story 3.3, and again 2026-12-10 after Story 3.3 (in review), at the start of Story 3.4. -->
