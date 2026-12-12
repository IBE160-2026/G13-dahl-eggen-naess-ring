---
title: 'Story 7.8: Split my card debt into a payment plan'
type: 'feature'
created: '2026-12-11'
status: 'in-progress'
baseline_revision: '5d930f1e66ac21acbf251ea22642c1e1e93240c1'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-7-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-7-7-get-through-a-crisis-month.md'
  - '{project-root}/.docs/implementation-artifacts/spec-7-3-take-a-consumer-loan.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** A player in a crisis month with card debt has no way to split the card balance into monthly payments (FR-32b, rule 15, worked example 12). Story 7.7 left the crisis option `payment_plan` unbuilt, and issue #432 asks that a plan count in the consumer loan's cap (`loan.other_debt`) and in rule 8's net debt (`net_debt_excl_family`).

**Approach:** Build the plan in the `credit` slice as a fourth ledger debt. `credit` offers its own crisis option «Del opp hele kortgjelden». Taking it moves the whole card balance into a 12-month annuity at the card's rate and blocks the card. Instalments are always charged from the next month, and the plan can be paid off early from the bank. The plan counts as debt wherever debt is summed.

Cites: FR-32b, FR-32c, FR-45, FR-57, FR-39, NFR-7, NFR-8, AD-6, AD-9, AD-13, AD-16, AD-21, UX-DR24, UX-DR27, UX-DR44. Rule Set rules 2, 4, 8, 12, 13 and 15; worked example 12. Issue #432. Text IDs **T-780–T-799** (registered on #294 for Pakke C; this story uses T-780–T-794). Message IDs M-160–M-169 are reserved but not used.

## Boundaries & Constraints

**Always:**
- **Offering the option:** `payment_plan` is `credit`'s own crisis option, after `withdraw_bsu` in the fixed list. It is possible when the card balance is above 0 and no plan runs. `lands_month` is month + 1, the first instalment, so it is hidden in month 60 (FR-32b). Taking it uses a step, and the crisis step makes no choice record, as in 7.7.
- **Taking it:** in one action, the whole card balance moves to the debt `payment_plan` through the new `ledger.move_debt`. The move is `internal/transfer` from `card` to `payment_plan`, under `system:payment_plan`, and the card's cause parts move with it, so FR-39's interest per choice still traces. The card's `overdue` and `missed_months` go to 0 (rule 8: the missed-minimum trigger counts as solved) and `use_on` goes to off. The plan is stored as `PaymentPlan(taken_month, amount, term, payment)`, with `payment = loan.annuity_payment(amount, term, card_interest_rate / 12)` and `term` = the new config figure `payment_plan_term` (12).
- **Each month, from M + 1:** the `debt` slot charges the plan's interest at order **6** (`interest/charged`, `system:payment_plan_interest`; after the loan's interest at 5 and before the card bill at 10). It charges the instalment at order **40** (new ledger row `payment_plan_instalment`: covered from savings, then charged even below 0) under `system:payment_plan`. The instalment is the payment, or the whole balance after interest in the term's last month (`month >= taken_month + term`) or when that is at most the payment. Each month is recorded as `PlanMonth`. When nothing is left the plan ends (`plan = None`), and the card is no longer blocked.
- **Early payoff:** `pay_payment_plan{amount}` checks, in order, `wrong_step`, `no_payment_plan` (409), `amount_not_whole`, `amount_not_positive` and `amount_out_of_range` (above min(left, current + savings)). It pays with ledger row `payment_plan` (covered, never below 0) under `system:payment_plan`, with no fee.
- **The blocked card:** `set_card_use{on: true}` while a plan runs is refused `409 card_blocked`, after `no_card`. Turning it off is allowed. The card panel's switch shows `use.blocked` as its locked reason.
- **The plan as debt (#432):** `loan.other_debt`, `crisis.net_debt_excl_family`, `goals.debt`, `causes.py` and the AD-9 identity in `tests/test_savings_cover.py` all add `ledger.payment_plan`.
- **Fact and rows:** the fact `has_payment_plan` has order **107**. The upcoming cost for the next instalment has order **52** (`internal/transfer`, compared in `credit`'s own tests). The month summary row «Avdrag på nedbetalingsplanen» has `hub_summary` order **104**.
- **The crisis step's text:** the option's `note` says the monthly instalment, the number of months, and what the player has left each month: the open month's `wage_after_tax` less its booked `out/costs`, never below 0. When that is below the instalment, it adds that instalments are charged even when the money doesn't reach. After a plan, the end screen adds a line with the plan after the step line.
- **The bank:** the view part `payment_plan` is null without a plan. With one it holds the name, the sub line, what is left (signed), the rows «Rente per år», «Neste avdrag», «Avdrag igjen» and «Rente denne måneden», and the payoff range and lock. `PaymentPlanPanel` on /penger is one inserted line in `Bank.tsx`, plus its import.
- **Texts and events:** all texts are drafts (NFR-8), in v1 and test-v1. The starter crisis events E-130–E-133 get `engine_options.payment_plan: Del opp hele kortgjelden` in both libraries, since 7.7 left the plan to this story.

**Never:** no changes to `shared/engine/kernel.py`, `triggers.py`, `belongings`, `explain` engine code, `shared/content`, `cli.py`, `seeded_runs.py`, `sprint-status.yaml` or shared e2e files. No D20 trigger: it lives in `explain`, which Story 9.5 changes at the same time, so it is deferred to an issue. No new crisis events. No client-side arithmetic.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Ex. 12 | 10 000 kr card, plan at 22.6 % | 939 × 11 + 935 = 11 264, interest 1 264 | — |
| Taken | crisis step, card 4 000, overdue 300, use on | card 0, overdue 0, use off, plan 4 000; first instalment M+1 | — |
| Not offered | no card balance / plan running / month 60 | option absent | `crisis_choice` → 422 `invalid_option` |
| Below 0 | instalment > current + savings | charged; current goes below 0 | — |
| Card on | plan runs, `set_card_use{on:true}` | nothing changes | 409 `card_blocked` |
| Payoff | amount > min(left, money) / no plan | nothing changes | 422 `amount_out_of_range` / 409 `no_payment_plan` |
| Paid off | payoff of all that is left | plan gone, card unblocked | — |
| #432 | plan 6 000 left, card 0 | cap and net debt subtract/add 6 000 | — |

</intent-contract>

## Code Map

- `backend/app/shared/engine/ledger.py` -- `Debt` (l.121), `SYSTEM_CAUSES` (l.160), `PayRow`/`_COVERED_ROWS`/`_CHARGED_ROWS`/`_DEBT_ROWS` (l.203-238), `LedgerSection` (l.307), `pay` (l.569), `lend`/`charge_interest` (l.763-797). Add the `payment_plan` debt, its two rows, two causes and `move_debt`.
- `backend/app/shared/engine/goals.py:103` `debt()` and `causes.py:26` -- add the plan.
- `backend/app/shared/engine/content_model.py` -- `Figures` (card ~l.540, `_card_ok` ~l.786), `MONEY_ENTRY_KINDS` (~l.2080), `CREDIT_TEXT_KEYS` (~l.2122), `CRISIS_PLACEHOLDERS` (~l.2190). Add `payment_plan_term` and the new keys. `facts.py` already declares `has_payment_plan`.
- `backend/app/shared/engine/refusals.py`, `shared/api/errors.py`, `shared/api/game.py` (409 description) -- `card_blocked` and `no_payment_plan`.
- `backend/app/features/credit/engine/loan.py` -- reuse `annuity_payment`, `loan_interest` and `instalment_due`; `other_debt` (l.205) gets the plan.
- `backend/app/features/credit/engine/crisis.py:107` `net_debt_excl_family` -- add the plan.
- `backend/app/features/credit/engine/crisis_month.py` -- `_own_options` (l.205) and `apply_crisis_choice` (l.248): add the plan option and its branch.
- `backend/app/features/credit/engine/crisis_view.py` -- the option's `note` for the plan; `_ended` gets the plan line.
- `backend/app/features/credit/engine/card.py` -- `apply_set_card_use` refuses `card_blocked`.
- `backend/app/features/credit/engine/view.py` -- `_use` (l.540) locked reason while blocked.
- `backend/app/features/credit/engine/section.py` -- `PaymentPlan`, `PlanMonth`, and `CreditSection.plan` and `plan_months` (with defaults, AD-21).
- `backend/app/features/credit/engine/upcoming.py` -- `upcoming_plan`.
- `backend/app/features/credit/contrib.py` -- the registrations; `backend/tests/kernel_order.txt` and `state_schema.json` are regenerated.
- `backend/app/features/money/engine/view.py:396` `MOVE_KINDS` and `entry_kind` -- `card_to_plan` and `to_plan`; `on_card` only for a non-internal entry.
- `backend/tests/test_kernel.py` (HANDLER_ACTIONS, PREPARED_STATE l.430), `tests/test_game_api.py` (`_valid_pay_loan` pattern l.1834), `tests/test_savings_cover.py:80` -- extend.
- `backend/app/shared/tests/engine_fixtures.py` -- the figure; `credit/tests/test_loan.py` -- the patterns.
- `frontend/src/features/credit/FamilyLoanPanel.tsx` -- the pattern for `PaymentPlanPanel.tsx`; `frontend/src/app/(start)/penger/Bank.tsx:465` -- insert after `LoanPanel`.
- `frontend/e2e/krise.spec.ts`, `kortvarsel.spec.ts` -- the API-path pattern for the new e2e file.

## Tasks & Acceptance

**Execution:**
- `content/config/{v1,test-v1}/figures.yaml`, `content_model.py`, `engine_fixtures.py` -- add `payment_plan_term` 12 after `card_fixed_step`, validated to 1-36.
- `ledger.py`, `goals.py`, `causes.py` -- add the debt, the rows, the causes and `move_debt` (carry the parts; refuse a move above what the source owes).
- `credit/engine/plan.py` (new) -- `start_plan`, `apply_plan_interest`, `apply_plan_instalment`, `PayPaymentPlanAction`/`apply_pay_payment_plan`, `has_payment_plan`, `plan_left`, `next_instalment`, `instalments_left`, `left_each_month`.
- `section.py`, `crisis_month.py`, `crisis.py`, `crisis_view.py`, `card.py`, `view.py`, `loan.py`, `upcoming.py`, `contrib.py` -- as in the Code Map.
- `credit/engine/plan_view.py` (new) -- the view part `payment_plan` and the month summary row.
- `refusals.py`, `errors.py`, `game.py` -- the two codes.
- `money/engine/view.py` -- the entry kinds.
- `content/library/{v1,test-v1}/texts/T-780…T-794` and `events/E-130…E-133` -- the texts and the option text.
- Regenerate `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts` and the view fixtures.
- `frontend/src/features/credit/PaymentPlanPanel.tsx` (+ test) and the `Bank.tsx` line.
- `frontend/e2e/nedbetalingsplan.spec.ts` (new) -- play to a crisis with card debt through the API, take «Del opp hele kortgjelden», and see the plan on /penger with the switch blocked; axe and the widths.
- Tests: `credit/tests/test_plan.py` (worked example 12, taking it, the instalments below 0, the last instalment, payoff, refusals with null and omitted, `card_blocked`, the option hidden in month 60 and while a plan runs, #432 in the cap and net debt, the upcoming row equal to what M+1 books, an old document loads); kernel and API member tables; the ledger test of `move_debt`.

**Acceptance Criteria:**
- Given a crisis step with card debt, when the player chooses «Del opp hele kortgjelden», then the card shows 0 kr with «Bruk kortet» off and locked, the bank shows the plan, the missed-minimum trigger is gone, and the step's note showed the instalment and what is left each month.
- Given a running plan, when the next months open, then each charges the interest and the instalment (even below 0) and lists the next one in «Hva kommer neste måned», until the plan is paid and the card is unblocked.
- Given a plan with money left at 20, when the goal is checked, then it counts as debt.

## Spec Change Log

- 2026-12-12 (resume): the branch now merges `main` (Story 8.10, Tiltak D6/D7/E4). `tests/test_game_api.py` was split into `tests/game_api/`, so the `pay_payment_plan` member of `VALID_ACTIONS` lives in `tests/game_api/test_contract.py`. Story 8.10 added three crisis events for ages 18–19 in v1 (E-372 below_zero, E-373 missed_minimum, E-374 debt). They get the same `engine_options.payment_plan: Del opp hele kortgjelden` line as E-130–E-133 (no version bump, as for those); otherwise an 18- or 19-year-old who meets them is never offered the plan. «Texts and events» above covers them too.

## Review Triage Log

## Design Notes

**Why a separate view part.** `view.py` is 1 064 lines. A `plan` field in `CreditPart` would make `plan_view.py` and `view.py` import each other, so the bank panel is its own part, `payment_plan`. The name `plan` is taken by `work`'s evening plan.

**Why `lands_month = month + 1`.** The PRD lists the plan among the options «with a later effect» (FR-32b), and the UX text reads «12 måneder fra <måned>». Landing in M+1 also hides the plan in month 60, where its only effect would be to clear the missed-minimum trigger before the loss check, with no instalment ever charged.

**What is left each month** is the engine's figure, so no client arithmetic is needed. It is the wage after tax less the month's booked costs. Spending is left out, because it is a share of what is left (rule 16).

## Verification

**Commands:**
- `cd backend && uv run pytest app/features/credit app/shared/tests/test_ledger_card.py tests/test_kernel.py tests/test_savings_cover.py tests/test_crisis_month.py tests/test_upcoming.py -q` -- expected: green
- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run lint-imports` -- expected: clean
- `cd backend && uv run python -m app.cli content check` -- expected: exit 0
- `cd frontend && npm run -s typecheck && npm run -s lint && npx vitest run src/features/credit` -- expected: green
