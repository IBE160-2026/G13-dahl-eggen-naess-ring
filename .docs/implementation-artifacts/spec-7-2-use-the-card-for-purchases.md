---
title: 'Story 7.2: Use the card for purchases'
type: 'feature'
created: '2026-12-11'
status: 'in-progress'
baseline_revision: 'cedbe33f4d1f9fcf8ed5dd42ed0b5f6e5c1df5bc'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-7-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-7-1-get-a-credit-card-and-choose-how-to-pay-the-bill.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** Story 7.1 gave the player a card, but nothing can be bought on it: `ledger.pay()` knows only the current account and savings, the «Bruk kortet» switch is missing, and the plan's «Mangler» and the event option's lock ignore the card, so the card never gets a balance in real play (FR-26, FR-45, FR-23, FR-53, NFR-7; rules 5, 15, 16; worked example 27; AD-4, AD-9, AD-13, AD-16, AD-21; UX-DR24).

**Approach:** The card becomes a payment source inside `ledger.pay()` (AD-9, a kernel part) for the card-payable rows, driven by two `credit` facts. `credit` gets the switch (`set_card_use`), the facts, the switch and the result notes in its view part, and a hub summary row for declined payments. The four payers (event money effect, everyday costs, spending, activities) pass the card to `pay()`, and the plan check moves to one ledger function.

**Decisions (taken without a human, 2026-12-11, from the story, the PRD, the Rule Set, the spine and the caller's brief):**
- **Facts:** `credit` provides `card_use_on` (a card held with use switched on) and `card_limit` (the card's limit, 0 without a card), orders 102 and 103. *Deviation:* the story names `card_room_left`; it is not provided. A step's facts are merged once (`pipeline._context`), so a second card payment in the same step (several everyday costs, several activities, spending after costs) would read the room from before the first. `pay()` instead works the room out live, `max(limit − ledger.card, 0)`, from the limit fact and its own card balance. `epics.md` 7.2 and the spine say so.
- **Ledger (AD-9):** `CardUse(limit)` and `card_use(facts) → CardUse | None` (None unless `card_use_on` and a limit above 0); `card_room(state, card)`. `pay(…, card=None)`: the caller passes `card` only for a card-payable item. Rows `choice` and `always` put the whole amount on the card when it fits under the room, else pay the row as before and mark the entry `card_declined` (never split). Row `current` (spending) puts `min(amount, room)` on the card and the rest on the current account. A card purchase raises `LedgerSection.card` under the payment's cause (its own flow class and part, `out` counted when made), entry `source="card"`, `target=None`. `card` with row `card` raises. `missing_for_choice(state, cost, card=None)` is 0 when the card takes it whole; `missing_in_order(state, items, card)` pays `(cost, card_payable)` items in order the way `pay()` would (card when it fits whole, else the accounts, else skipped) and gives each one's missing kroner: the one function the plan's view and its place and repeat actions read (FR-53, #123). `money_for_choices` keeps meaning the accounts only (the card bill and the extra payment read it); the epic's «the card joins `money_for_choices`» is done by `missing_for_choice` and `missing_in_order`, since a card purchase is never split. New `LedgerEntry.card_declined: bool = False`.
- **What is card-payable:** event money effects with `card_payable: true`, everyday costs with `card_payable` (the fact `everyday_costs`), the month's spending (rule 16), and activities with `card_payable`. The mobile and the ticket (rule 14), tax, unexpected expenses and open options are not (FR-45's «always» row; no option item has the flag, and the experience may never use the card, rule 13).
- **Declined:** an event purchase, an everyday cost or an activity that is card-payable while card use is on and doesn't fit is paid whole from the accounts by its row, with `card_declined` on its entry. The event's result says it (`credit.card.results`, composed into the result's outcome list by `/` like the room's lines); a declined cost or activity shows in the month summary's row «Kortet ble avvist» (`hub_summary` order 100). Spending's rest from the current account is never declined (rule 16).
- **Switch:** `set_card_use{on}` (StrictBool; null or omitted is `422 invalid_input`): `wrong_step`, then `no_card`. Effect now (`starts_next_month=False`), no choice record, no money. A taken card starts with use **off**: the player turns it on (the story's «so that I control when I borrow»; NFR-8 never nudges into debt). `Card.use_on: bool = False`.
- **Plan (FR-53):** `PlannedActivity.card_payable: bool = False` is stored at placement with the price, and `live.py` pays with it, so the check and continue read the same flag.
- **View (`credit.card`):** `use` {label «Bruk kortet», `on`, a sub line for on or off, `full_note` when the room is 0 (interest above the limit), `locked_reason` the turn lock}; `results` [{`result_id`, `outcomes`}] for the open month's results whose choice paid on the card («Betalt med kortet.») or was declined. Both live inside `card`, so the CI players' view fixtures (no card) don't change.
- **Texts:** T-520–T-529 reserved on #294; credit texts `use.label`, `use.on`, `use.off`, `use.full`, `result.on_card`, `result.declined`, `summary.declined`, `summary.declined_meta` (T-520–T-527), in both libraries and the engine fixtures. No content id.
- **Registrations (`kernel_order.txt`):** action `set_card_use`; facts `card_use_on` 102, `card_limit` 103; `row hub_summary order=100` (`credit`). No selection proposer (message-order unused), no migration.

## Boundaries & Constraints

**Always:** Every balance change through `ledger.py`; a card purchase is never split (spending is the only split, by rule 16); a refusal before anything changes, each with its own test, `null` and omitted apart. New state fields default. `credit` imports only itself and `shared`; other slices read the card only as facts and `ledger` functions. Generated files by their scripts.

**Never:** the card warning (7.6), triggers (7.5), the payment plan's block (7.8); open options or the experience on the card; touching belongings, explain, `shared/content`, `cli.py` or `kernel.py`; changing the CI players' fixtures.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| WE 27a | use on, limit 10 000, card 0, concert 400 card-payable | on the card at continue; next bill pays 400, no interest | — |
| WE 27b | card 9 800, concert 400 | paid whole from accounts; card stays 9 800 | `card_declined` |
| WE 27c | card 10 000 of which 400 the concert, minimum | interest 188, 8 kr to the concert | — |
| Over limit | card 10 100 after interest, purchase 50 | accounts pay it, declined | — |
| Event purchase | use on, fits / doesn't fit / neither | card / accounts + «Kortet ble avvist» / option locked | — |
| Spending | wanted 3 000, room 1 000, current 1 500 | 1 000 card, 1 500 current, not declined | — |
| Cost | use off / on and fits / on and doesn't fit | always row / card / always row + summary row | — |
| Plan check | money 0, room 400, concert 400 | placeable; a second 400 one shows «Mangler 400 kr» | refused `invalid_option` |
| Switch | no card / setup / `on: null` / omitted | `no_card` / `wrong_step` / 422 / 422 | nothing saved |

</intent-contract>

## Code Map

- `backend/app/shared/engine/ledger.py` -- `pay` (458), `missing_for_choice` (541), `money_for_choices`, `LedgerEntry` (188), `_booked`; add `CardUse`, `card_use`, `card_room`, `missing_in_order`, `card_declined`.
- `backend/app/shared/engine/facts.py` -- declare `card_use_on` (bool, False) and `card_limit` (int, 0).
- `backend/app/shared/engine/content_model.py:1588` -- `CREDIT_TEXT_KEYS` gets the eight keys.
- `backend/app/features/credit/engine/{section,card,facts,view}.py`, `contrib.py` -- `Card.use_on`, `SetCardUseAction`, facts, `CardUseView`, `CardResultView`, `build_declined_row`; orders in `contrib.py`.
- `backend/app/features/life/engine/effects.py:122,134` -- `money_possible` and `apply_money` pass `ledger.card_use(ctx.facts)` when `card_payable` (ctx is `KernelContext` or `ViewContext`, both with `facts`).
- `backend/app/features/money/engine/costs.py:62,87` -- `_charge` takes the card for a card-payable everyday cost.
- `backend/app/features/money/engine/spending.py:70` -- cap at `room + max(current, 0)`, pay with the card.
- `backend/app/features/work/engine/section.py:84` -- `PlannedActivity.card_payable`.
- `backend/app/features/work/engine/plan.py:170` (`missing_for`), `:229`, `:278` -- through `ledger.missing_in_order`; store `card_payable`.
- `backend/app/features/work/engine/plan_view.py:312` -- `_activity` gets the card.
- `backend/app/features/work/engine/live.py:65,89` -- missing and pay with the card.
- `backend/app/shared/engine/view.py` (`OutcomeView`, `MonthSummaryRow`, `HUB_SUMMARY`) -- read-only reuse.
- `backend/app/shared/engine/results.py` -- `ResultsSection` read by the credit view (as belongings does).
- `backend/app/features/credit/tests/test_credit_engine.py` -- the pattern for engine tests (`_with_card`, hand-set balances).
- `backend/app/shared/tests/engine_fixtures.py` -- the credit text rows.
- `backend/tests/{kernel_order.txt,state_schema.json}` -- regenerate with `uv run python -m tests.test_kernel`.
- `frontend/src/features/credit/CardPanel.tsx` -- the switch (DESIGN «Switch»).
- `frontend/src/shared/ui/ResultView/ResultView.tsx`, `frontend/src/app/(start)/hjem/HjemStatus.tsx:279` -- `extraOutcomes` from `view.credit.card.results`.
- `frontend/e2e/kredittkort.spec.ts` -- the API path to month 37 to copy into the new spec.

## Tasks & Acceptance

**Execution:**
- `backend/app/shared/engine/ledger.py`, `facts.py`, `content_model.py` -- the card as a payment source, the facts, the keys -- AD-9, AD-16.
- `backend/app/features/credit/**` -- switch action, facts, view, hub row, registrations, tests (matrix, WE 27a-c, refusals).
- `backend/app/features/{life,money,work}/engine/*` -- pass the card; plan check through `missing_in_order`; tests in each slice's test folder.
- `content/library/{v1,test-v1}/texts/T-520…T-527.yaml` -- texts.
- `backend/tests/*` golden files, `openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated.
- `frontend/src/features/credit/{CardPanel,UseSwitch}.tsx` + css + tests; `ResultView.tsx`, `HjemStatus.tsx` -- switch and result notes.
- `frontend/e2e/kortbruk.spec.ts` -- take the card, turn card use on, place a card-payable activity, continue, see the balance.
- Spine (AD-9, facts), `epics.md` 7.2 extension points, EXPERIENCE «Credit card» (off at first), `sprint-status.yaml` 7.2.

**Acceptance Criteria:**
- Given card use on and a card-payable event purchase that doesn't fit, when the player picks it, then it is paid whole from the accounts and the result says the card was declined.
- Given card use on, when the player turns it off on `/penger`, then the next purchase is paid from the accounts.
- Given money 0 and room for one concert, when the plan shows activities, then that concert is placeable and «Mangler» shows only for one that fits neither, from the same function the place action uses.

## Spec Change Log

## Review Triage Log

## Design Notes

`pay()` decides card or accounts, and `missing_in_order` mirrors exactly that decision on numbers (card if `cost ≤ room`, else accounts if `cost ≤ money`), so a plan check and continue never disagree. Example: room 400, money 0, plan [concert 400 card, cinema 129 not card] → [0, 129].

## Verification

**Commands:**
- `cd backend && uv run pytest app/features/credit app/shared/tests/test_ledger.py app/features/life app/features/money app/features/work tests/test_kernel.py tests/test_savings_cover.py` -- pass
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache && uv run python -m app.cli content check` -- pass
- `cd frontend && npm run lint && npm run typecheck && npm run format:check && npm test -- credit ResultView hjem` -- pass
