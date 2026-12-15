---
title: 'Fix #541: family money for an event pays its cost from the accounts before the card'
type: 'bugfix'
created: '2026-12-13'
status: 'done'
baseline_commit: 'f8804255519196406bf55cffc46d96b817e451aa'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** (#541, found in the review of #540) Since #418 a family loan or gift lands on the current account and the event stays open. With card use on, the repair in E-004/E-327 (test-v1: E-900) is `card_payable`, so FR-45's order puts it on the card, and mum's money stays on the current account: the player owes both family and the card for one repair.

**Approach:** (the group's decision 2026-12-13: «Det må ordnes slik at personen ikke skylder dobbelt.») When family gave money for the open event in the same month and the player then picks an option with a cost, the cost is paid from the accounts (current account, then savings, as row `choice`) first, up to what family gave, also with card use on. Only the rest follows FR-26/FR-45 as before (on the card when card use is on and the rest fits). A free or cheaper option leaves what is over on the current account. No other cost changes.

## Boundaries & Constraints

**Always:** the money that comes from the accounts is the family part, so nothing of it lands on the card; asking again moves nothing (FR-27); card use off, or no family money, behaves exactly as before.

**Never:** no library content, text or version change; no API or OpenAPI change; fixed and everyday costs, activities, open options, crisis steps and costs in other events are not affected.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Family covers it | card on, loan 2 500, repair 2 500 | 2 500 from the current account, card unchanged | N/A |
| Family covers part | card on, gift 1 250, repair 2 500 | 1 250 from the accounts, 1 250 on the card | N/A |
| Rest doesn't fit | card room below the rest | rest paid from the accounts, marked declined (FR-26) | refused as before if the accounts can't cover it |
| No family money | card on, answer no/advice/owed | whole repair on the card, as before | N/A |
| Card use off | any answer | as before (accounts) | N/A |
| Free option | after a loan or gift | money stays on the current account | N/A |
| Ask or choose again | after asking / after the choice | nothing moves twice; a second choice is `already_chosen` | ActionRefused |

</frozen-after-approval>

## Code Map

- `backend/app/shared/engine/ledger.py` -- `pay(…, accounts_first=)` and `missing_for_choice(…, accounts_first=)`: row `choice` with `card` pays `min(accounts_first, amount, current + savings)` from the accounts first (its own entry), the rest with the card as before. The one place the payment order lives (AD-9).
- `backend/app/features/credit/engine/family.py`, `credit/contrib.py`, `shared/engine/facts.py`, `tests/kernel_order.txt` -- the fact `family_money_for_event` (order 108): the taken loan or gift for the open event this month, else 0.
- `backend/app/features/life/engine/effects.py` -- `for_event(ctx)` passes the fact on for the open event's own options; `money_possible` and `apply_money` read it through `accounts_first`.
- `backend/app/features/life/engine/event.py`, `life/engine/view.py` -- `event_choice` and the event screen's lock and «Mangler» use `for_event`, so they agree.
- Docs: PRD FR-27 (#418 decision) and FR-45's payment table, EXPERIENCE «Event option», spine AD-9 and AD-16 notes, epics Story 7.4.

## Tasks & Acceptance

**Execution:**
- [x] ledger `accounts_first` in `pay` and `missing_for_choice`, with unit tests.
- [x] credit's fact, life's `for_event`, event choice and event view.
- [x] real-kernel tests in `backend/tests/test_family_help.py`.
- [x] docs.

**Acceptance Criteria:**
- Given card use on and mum's loan of 2 500 kr for E-090, when the player picks the 2 500 kr repair, then the current account pays it and the card owes nothing for it.
- Given a gift of 1 250 kr, when the repair is picked, then 1 250 kr comes from the accounts and 1 250 kr goes on the card.
- Given no family money or card use off, when the repair is picked, then it is paid as before.

## Design Notes

The rule lives in `ledger.pay`, the one payment step FR-45 points to, as an argument rather than a new row, so the card's room, the decline mark and the refusal stay where they are. Scoping is explicit: only `life`'s `event_choice` and its event view wrap the context with `for_event`, so an open option or a crisis step with a card-payable cost never reads family's money, even while the event is still open. A first idea, letting the `money` effect read the fact directly, was dropped for that reason: an open option can be taken while the event is open.

Rejected: holding mum's money until the event is answered (#418's design note: `life` would call into `credit`); and taking the whole cost off the card whenever family gave anything (a gift of half the cost would then pay more than family gave from the accounts, which the group's rule doesn't ask for).

Text: no new player text. With the whole cost paid by family's money the result shows mum's line and no «Betalt med kortet»; with part on the card it shows both. A draft for the partial case («Resten ble betalt med kortet.») is in the PR for the group to decide; it isn't built. (Built 2026-12-15 as T-995 on `fiks/541-resten-med-kortet`, with mum's line before the card's.)

## Verification

**Commands:**
- `cd backend && uv run pytest app/shared/tests/test_ledger_card.py tests/test_family_help.py app/features/life/tests app/features/credit/tests tests/test_kernel.py tests/test_card_use.py tests/test_card_warning.py tests/test_crisis_month.py -q` -- pass
- `cd backend && uv run ruff check app tests && uv run ruff format --check app tests` -- clean
