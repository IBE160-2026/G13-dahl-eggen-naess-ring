---
title: 'Story 7.2: Use the card for purchases'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_revision: 'cedbe33f4d1f9fcf8ed5dd42ed0b5f6e5c1df5bc'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-7-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-7-1-get-a-credit-card-and-choose-how-to-pay-the-bill.md'
warnings: [oversized]
deferred:
  - summary: >-
      A planned activity the card declines is never shown as «Kortet ble avvist».
    evidence: |-
      Activities are paid in the continue that closes month M, and ledger.open_month(M+1) empties the open month's entries before the player sees the hub, so build_declined_row can't find the card_declined entry (probe: room 100, café 129, rows were money.costs and work.evenings). Showing it needs the work slice to keep on_card/declined on AppliedActivity and the month summary to read it (a new path across slices). The docs now say only declined everyday costs show.
    location: >-
      backend/app/features/credit/engine/view.py build_declined_row; backend/app/features/work/engine/live.py
    severity: medium
  - summary: >-
      Nothing in the month summary says that spending, an everyday cost or an activity went on the card.
    evidence: |-
      Only an event purchase gets a result line («Betalt med kortet.»). Spending (rule 16), card-paid costs and activities raise the card balance silently; the costs and evenings rows show them as money out with no card marker. The story's ACs don't ask for it; a UX decision for the group.
    location: >-
      hub_summary rows (money.costs, money.spending, work.evenings)
    severity: medium
  - summary: >-
      The plan's goal progress («Etter planlagte aktiviteter») doesn't say that card-paid activities add card debt.
    evidence: |-
      The after-the-plan figure reads current account plus savings, so a card-paid activity doesn't lower it and nothing says the debt grows instead (FR-49, FR-57). EXPERIENCE's savings-target row is silent on it.
    location: >-
      backend/app/features/work/engine/plan_view.py
    severity: medium
  - summary: >-
      minimum_only pays at least interest + 1 kr in the panel's projection, while bill.py charges the raw minimum.
    evidence: |-
      The #398 fix the coordinator asked for keeps the projection finite, but with a config where the rounded minimum equals the rounded interest the real minimum-only bill never pays off while the panel says it does. v1's figures never reach it (worked examples 4 and 12 unchanged). One shared rule in minimum() or a margin in _card_ok would remove the gap; that changes rule 5's bill, so it is the group's call.
    location: >-
      backend/app/features/credit/engine/rules.py minimum_only; backend/app/features/credit/engine/bill.py:84
    severity: low
  - summary: >-
      The event screen's «Gjeld» is still hardcoded to 0 kr while the card can owe money.
    evidence: |-
      Resolved 2026-12-11 in the review of #401: «Gjeld» now reads goals.debt. Before that, life/engine/view.py:328-332 had ("debt", 0, format_kroner(0)) with the comment "Debt is 0 until Epic 7 brings the card and loans". Story 7.2 is the first story where purchases make the card owe, so the line is wrong whenever the card holds a balance. Pre-existing placeholder, outside this story's slices (life is only passed the card here).
    location: >-
      backend/app/features/life/engine/view.py:328
    severity: medium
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

### 2026-12-11 — Review pass
- verdicts: 30 findings — high 0, medium 11, low 17, false 2, maybe-false 0
- findings:
  - `[medium]` `[defer]` (intent) A declined activity never reaches the month summary row, though EXPERIENCE and the docstring said so — verified by a probe: open_month empties the entries first. Docs, docstring and T-526's comment now say everyday costs only; showing activities is deferred (needs a work → summary path).
  - `[low]` `[patch]` (intent) The spine said continue agrees "through" missing_in_order, but live.py uses missing_for_choice + pay — reworded: continue pays in the same order with the same card.
  - `[low]` `[patch]` (intent) No browser test covers the AC scenarios — the ACs run on the real kernel in tests/test_card_use.py; the e2e now also checks through the API that the card owes after a month.
  - `[low]` `[patch]` (intent) The PRD's FR-45 table still splits a card-payable cost and lists open options as card-payable — the two rows now say a cost goes on the card whole or is declined, and that no open option is card-payable (dated, Story 7.2).
  - `[medium]` `[defer]` (edge) Activity decline never shown in the summary — same root and route as the first row.
  - `[low]` `[patch]` (edge) The row also shows for a declined event purchase, which its result screen already says — build_declined_row now reads only `part == "costs"` entries; a test asserts no row after a declined event purchase.
  - `[false]` `[reject]` (edge) Two card-payable money effects in one option — MoneyParams.exclusive_key is "money", so the content check allows one money effect per option, and a monthly cost is not paid at the pick.
  - `[low]` `[patch]` (edge) The event option's «Mangler» ignores the card — life/engine/view.py passes card_use(vctx.facts) for a card-payable money effect, as money_possible does.
  - `[low]` `[defer]` (edge) bill.py charges the true minimum while the projection pays interest + 1 — real only for configs v1 never has; deferred to the group (changes rule 5's bill).
  - `[low]` `[patch]` (edge) The e2e places no activity though the Tasks said so — the e2e now asserts the card's used row is above 0 kr after the month; placing an activity in the browser is left out (the plan view's activities vary by draw; the kernel tests cover the activity path).
  - `[medium]` `[defer]` (edge) Duplicate of the activity decline — same route.
  - `[medium]` `[defer]` (blind) A declined activity never reaches «Kortet ble avvist» — same root as the first row.
  - `[medium]` `[defer]` (blind) Nothing says when spending, a cost or an activity went on the card — real; outside the ACs, a UX decision; deferred.
  - `[low]` `[patch]` (blind) build_declined_row fires on event purchases too; no item or amount — filtered to everyday costs (above). Naming the item is rejected as low: one row with a fixed meta is what the story asked for.
  - `[low]` `[defer]` (blind) The minimum_only fix makes the panel disagree with the bill — same as the bill.py row above.
  - `[low]` `[reject]` (blind) The 7.1 / #398 fixes are mixed into a Story 7.2 commit — the coordinator asked for them on this branch with a «Story 7.2:» commit and a note in this spec (see Auto Run Result); the trace is kept here.
  - `[false]` `[reject]` (blind) One option with two card-payable cost effects can crash — the content check's exclusive key "money" allows one money effect per option; a monthly_cost is paid by everyday costs, never at the pick.
  - `[low]` `[patch]` (blind) The event option's «Mangler» ignores the card — patched (above). The part about «Mangler» pointing at the accounts when paying down the card would help is rejected as low: FR-45 defines the missing amount from the accounts, and a purchase is never split.
  - `[medium]` `[patch]` (blind) The full note isn't read by screen readers and the «on» announcement misleads on a full card — UseSwitch adds the note's id to aria-describedby, and toggleUse announces the note with the sub line when turning on; two CardPanel tests.
  - `[low]` `[patch]` (blind) The e2e doesn't do what the spec planned — same as the e2e row above.
  - `[low]` `[patch]` (blind) The reason for `card_limit` over `card_room_left` is untested on the real kernel — new test: two card-payable costs in one month opening, 200 kr room; the first goes on the card, the second is declined.
  - `[medium]` `[defer]` (blind) The plan's goal progress hides card-paid activities — real; deferred.
  - `[low]` `[reject]` (blind) The minimum_only test is weak — the bug was a run to the guard; the test asserts termination well under the old bound and that v1's worked examples are unchanged. A month-by-month bill comparison would test the deferred bill gap, not this fix.
  - `[low]` `[patch]` (blind) T-521 and T-522 say more than the engine does — T-521 «Kjøp som kan betales med kort, går på kortet når det er plass under grensen.», T-522 «Kjøp betales fra kontoene dine.» (both libraries, tests and e2e).
  - `[medium]` `[patch]` (gap) repeat_plan with the card has no test — new test: café repeated with empty accounts is placed with card_payable and paid on the card.
  - `[medium]` `[patch]` (gap) The result screen's card line isn't tested where HjemStatus passes it — new HjemStatus test: the outcome list ends with «Betalt med kortet.».
  - `[low]` `[patch]` (gap) The switch's turn lock isn't asserted — the lock test now asserts `use.locked_reason` (open in month 60, LOCKED_SETUP in the setup).
  - `[medium]` `[defer]` (gap, other) A declined activity never shows the row — same root as the first row.
  - `[low]` `[patch]` (gap, other) A declined event purchase shows the row too — same patch as the filter above.
  - `[medium]` `[defer]` (gap, other) The event screen's «Gjeld» is hardcoded 0 — pre-existing placeholder from before Epic 7; deferred.

### 2026-12-11 — Review pass (code review of PR #401, sent by the coordinator)
- verdicts: 3 findings — high 0, medium 2, low 1, false 0, maybe-false 0
- findings:
  - `[medium]` `[patch]` `_on_card` books an ordinary `out/<part>` entry, so the bank's list and the costs row showed a card payment as money out of the accounts (with a full bill the rows said −6 000 kr while the current account fell 3 000) — the bank shows an entry with `source == "card"` as a move with no sign, kind `on_card`, «Betalt med kortet» (T-528); the costs row's amount is what the accounts paid, and a cost the card paid is named «… på kortet» (T-529). Tests in `tests/test_card_use.py`.
  - `[medium]` `[patch]` The event screen's «Gjeld» was hardcoded 0 kr — reads `goals.debt(state)`; test with a card owing 8 000 kr and one owing nothing. Closes the deferred item.
  - `[low]` `[patch]` `money_for_choices`' docstring said «the card joins in Epic 7» — it says now that it is the accounts only and where the card's check is.

## Design Notes

`pay()` decides card or accounts, and `missing_in_order` mirrors exactly that decision on numbers (card if `cost ≤ room`, else accounts if `cost ≤ money`), so a plan check and continue never disagree. Example: room 400, money 0, plan [concert 400 card, cinema 129 not card] → [0, 129].

## Verification

**Commands:**
- `cd backend && uv run pytest app/features/credit app/shared/tests/test_ledger.py app/features/life app/features/money app/features/work tests/test_kernel.py tests/test_savings_cover.py` -- pass
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache && uv run python -m app.cli content check` -- pass
- `cd frontend && npm run lint && npm run typecheck && npm run format:check && npm test -- credit ResultView hjem` -- pass

## Auto Run Result

**Summary.** The card is a payment source inside `ledger.pay()` for card-payable items while «Bruk kortet» is on (facts `card_use_on` 102 and `card_limit` 103). Event purchases, card-payable everyday costs and activities go on the card whole when they fit and are otherwise paid whole from the accounts and marked `card_declined`; spending goes on the card as far as it fits and the rest from the current account (rule 16). The plan's check, its place and repeat actions and continue read the same card (`missing_in_order`, `missing_for_choice`). `credit.card` has the switch (`use`) and the result lines (`results`); the month summary has «Kortet ble avvist» for a declined everyday cost. Texts T-520–T-529 (T-528 and T-529 added in the review of #401: the bank's «Betalt med kortet» and the costs row's «på kortet»).

**Also on this branch, by the coordinator's request (review of #398, Story 7.1):** `rules.minimum_only` pays at least the interest + 1 kr a month (no 600-month guard any more), with a test; `CardPanel` lifts the fixed amount to the current `fixed.min` when «Fast beløp» is picked and the card isn't on fixed already, with tests. Both are in the Story 7.2 commits as asked.

**Files changed.**
- `backend/app/shared/engine/ledger.py` -- `CardUse`, `card_use`, `card_room`, `pay(card=)`, `missing_for_choice(card=)`, `missing_in_order`, `LedgerEntry.card_declined`.
- `backend/app/shared/engine/{facts,content_model}.py` -- the two facts, the eight text keys.
- `backend/app/features/credit/**` -- `use_on`, `set_card_use`, facts, `CardUseView`, `CardResultView`, `build_declined_row` (costs only), registrations; `rules.minimum_only` (#398).
- `backend/app/features/life/engine/{effects,view}.py` -- the money effect and its «Mangler» pass the card; «Gjeld» on the event screen reads `goals.debt`.
- `backend/app/features/money/engine/view.py` -- a card payment is an unsigned move «Betalt med kortet» in the bank; the costs row counts what the accounts paid.
- `backend/app/features/money/engine/{costs,spending}.py` -- card-payable costs and spending on the card.
- `backend/app/features/work/engine/{section,plan,plan_view,live}.py` -- `card_payable` on planned activities, the plan's check and continue with the card.
- `backend/tests/{test_card_use,test_kernel,test_game_api}.py`, `kernel_order.txt`, `state_schema.json`, `app/shared/tests/test_ledger_card.py`, `app/features/credit/tests/test_credit_engine.py` -- tests and golden files.
- `content/library/{v1,test-v1}/texts/T-520..T-527.yaml` -- texts.
- `frontend/src/features/credit/{UseSwitch,CardPanel,results}.tsx|ts` + css + tests, `shared/ui/ResultView/ResultView.tsx`, `app/(start)/hjem/HjemStatus.tsx` + test -- the switch, the result lines; the fixed-amount lift (#398).
- `frontend/e2e/kortbruk.spec.ts` -- new e2e.
- `openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated.
- Spine (AD-9, facts, actions), `prd.md` (FR-45 table), `epics.md`, `EXPERIENCE.md`, `epic-7-context.md`, `sprint-status.yaml`.

**Review.** 30 findings (high 0, medium 11, low 17, false 2). Patched: 3 medium entries (screen-reader full note, repeat_plan test, HjemStatus test) and the low ones listed in the triage log. Deferred: 5 items in the frontmatter (declined activity not shown, no card marker in the month summary, the plan's goal progress, the projection vs the bill in degenerate configs, the event screen's «Gjeld» 0). Rejected: the 7.1 fixes in a 7.2 commit (coordinator's request), the weak minimum test, «Mangler» toward paying down the card, naming the declined item, and two false findings (two money effects per option).

**Follow-up review:** `false`. Three medium entries were patched, but they are tests and an aria/announcement wiring that its own tests cover; no specific unverified risk can be named.

**Verification.**
- Backend: ruff check and format, lint-imports (4 kept), content check (0 errors) pass. Pure tests 2 377 passed, 0 failed (DB tests error without a DB, as expected). The DB tests touched (`test_game_api`, `test_openapi`, `test_seed`, `test_content_loader`, `test_refusals`, `test_schema`) ran on a private DB (`lifemode_s72`): 417 passed, the one failure (`VALID_ACTIONS` lacking `set_card_use`) fixed and rerun green.
- Frontend: typecheck, lint, stylelint, format:check, api:check pass; vitest 881 passed. Playwright runs in CI only.

**Process notes.** Step 3 was implemented in the build session itself rather than by a sub-agent, to avoid a stalled hand-off. The review ran as four parallel reviewers (blind, edge case, intent alignment, verification gap).

**Residual risks.** A declined planned activity is paid silently (the accounts pay, nothing says the card declined). The e2e checks the card balance through the API and the switch in the browser, not an activity placement.

