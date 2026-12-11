---
title: 'Story 7.1: Get a credit card and choose how to pay the bill'
type: 'feature'
created: '2026-12-11'
baseline_commit: 'd1b5e42a07f3544339a6704265e071361d0b0971'
status: 'done'
baseline_revision: 'd1b5e42a07f3544339a6704265e071361d0b0971'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/.docs/implementation-artifacts/epic-7-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-6-3-get-a-job-and-earn-a-wage.md'
  - '{project-root}/.docs/implementation-artifacts/spec-5-4-take-options-that-stay-open-including-the-big-experience.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** There is no credit card. The `credit` slice doesn't exist, the `debt` slot is empty, `has_card` has no provider, the ledger holds no card balance, and the FR-18 row `credit_card` (open from month 37, offered in 39) has no item, no offer message and no way to take it (FR-26, FR-19, FR-18, FR-45, FR-48, NFR-4, NFR-6, NFR-7; rules 1, 2, 5, 6, 8; worked examples 4, 7, 7b, 12; AD-4, AD-6, AD-9, AD-13, AD-16, AD-21; UX-DR24, UX-DR44).

**Approach:** A new `credit` slice (backend `app/features/credit/`, frontend `src/features/credit/`): a `CreditSection` with the card and its bills, the actions `take_card`, `set_card_payment` and `pay_card`, the `debt` month step (rule 5's bill), the facts `has_card` and `card_minimum_missed_months`, the `credit` view part, a seed scenario, and the card panel composed into `/penger` (and the card offer into the offer's thread) by the routes in `src/app/`. The ledger gets the card as a debt balance.

**Decisions (taken without a human, 2026-12-11, from the story, the PRD, the Rule Set, the spine and the caller's brief):**
- **Ledger (AD-9, a minimal additive kernel change):** `LedgerSection.card: Balance` (default empty, so no `STATE_SCHEMA` step), a positive amount being what is owed, with cause parts like any balance. `Debt = Literal["card"]`; `LedgerEntry.source/target` widen to `Account | Debt` (`EntryAccount`), `Account` itself is unchanged, so the bank's account rows and transfer directions keep their OpenAPI enums. New `charge_interest(state, amount, *, debt, cause)`: `interest/charged`, raises the card, split over its parts by largest remainder (`choice_interest` fills as for any charged interest). `pay(row="card")`, the FR-45 row «Card bill» and «Extra card payment»: `internal/transfer` only, raises when the amount is above the card balance or above `money_for_choices` (the caller caps), covered from savings first (`_covered`), so the current account never goes below 0, then takes it off the current account and the card, entry `current → card`. `SYSTEM_CAUSES` gets `card_interest`, `card_bill` and `card_payment` (explain texts `system.*` and `share.*` for each). `goals.debt` returns the card balance; `causes.py` checks the card's parts. `money_for_choices` is unchanged: the card as a payment source is Story 7.2's.
- **Card state:** `Card{taken_month, limit, payment: CardPayment{mode: full|minimum|fixed, amount: int | None}, overdue, missed_months, choice_seq}` and `CardBill{month, balance, interest, minimum, due, paid, missed}` records, oldest first. The limit is copied from config `card_limit` at taking, so it stays fixed for the playthrough. A mode change is stored at once: the bill of the open month has already run at its opening, so it applies from the next bill.
- **Rule 5 at the `debt` step** (`credit` order 10, month M, card taken before M): `B` = the card balance; nothing when `B` is 0 (and `missed_months` resets). `money` = `ledger.money_for_choices`. When the mode wants the whole balance (`full`, or `fixed` with amount ≥ `B`) and `money ≥ B`: pay `B`, no interest. Otherwise interest `I = round_half_up(B × card_interest_rate / 12)` is charged first (`system:card_interest`), `B' = B + I`, minimum `m = min(max(round_half_up(B × card_minimum_rate), card_minimum_floor), B')`; due = `B'` (full or fixed ≥ B), `m + overdue` (minimum), `max(amount, m + overdue)` (fixed), capped at `B'`; paid = `min(due, money)` under `system:card_bill`. The payment covers the old overdue first; `shortfall = max(m − (paid − covered old overdue), 0)`; new overdue = old overdue left + shortfall, at most what's left of the balance; missed = shortfall > 0; `missed_months` = +1 when missed, else 0. Fact `card_minimum_missed_months` = `missed_months` while overdue > 0, else 0.
- **Extra payment** `pay_card{amount}`: refuses `wrong_step`, `no_card`, then the amount codes in AD-13's order (`amount_not_whole`, `amount_not_positive`, `amount_out_of_range` above the lower of the balance and `money_for_choices`). It pays at once (`pay(row="card")`, `system:card_payment`), clears the overdue first, and `missed_months` resets once nothing is overdue. This month's interest stays.
- **Payment choice** `{mode: "full"} | {mode: "minimum"} | {mode: "fixed", amount}` (a discriminated union, so a fixed choice without `amount` is `422 invalid_input`). A fixed amount refuses `amount_not_whole`, `amount_not_positive`, `amount_out_of_range` (below `fixed_min` or above the limit), then `amount_not_in_steps` (not a multiple of `card_fixed_step`). `fixed_min` = rule 5's minimum on the balance now (`min(max(round(B × 3.5 %), 300), B)`, no interest yet) rounded up to the next 100, at least one step: 10 943 kr gives 400 (300 and 450 refused), a balance of 0 gives 100. `max` = the limit (#163).
- **Taking the card** `take_card{payment}`: refuses `wrong_step`, `invalid_option` (not open: before month 37, `unlocks.require_open`), `card_held` (a card was taken this playthrough), `no_steady_wage` (`steady_monthly_wage` is None), then the payment's amount codes. It records a choice of kind `option` (`event_id` `credit_card`, the item's version, no wellbeing, never the month's real choice), like a job (Story 6.3). Starts no month: the card is there at once and its first bill is next month's. `set_card_payment` is `starts_next_month=True` (no effect in month 60); `pay_card` and `take_card` are not.
- **Refusal codes (AD-13):** new `card_held` (409), `no_steady_wage` (409), `no_card` (409) and `amount_not_in_steps` (422, an amount refusal shown at the field).
- **Offer (FR-18, FR-19, FR-55):** reuse `phone`'s offer proposer, which already proposes every offer message of a due FR-18 row; no `credit` selection proposer is needed (a deviation from the story's extension-point list). Library v1 gets the item `options/credit_card.yaml` (`one_card`, `held_flag: has_card`, with the tip) and the offer message M-070 from the bank (`blocks_flags: [has_card]`). The message arrives without a steady wage too (OfferArrival has no required flags, FR-55); the card offer under it says why it can't be taken. `phone` leaves `credit_card` out of the bank's open options and `take_option` refuses it, as for the jobs (`OWN_ACTION_OPTIONS`).
- **View part `credit`** (null with no playthrough): `offer` while no card is held and the row has opened (month ≥ 37): name, description, tip and teaching point, the limit, the yearly rate, the minimum-only cost of a full limit from the engine (10 000 kr: 51 months, 5 508 kr in interest, worked example 12), the three payment choices, the fixed range, and a `locked_reason` (no steady wage, a finished life, the setup). `card` once taken: balance (signed text), limit, used of limit, yearly rate, this month's interest (the open month's bill, 0 kr with none), the minimum-only months and interest for the balance now, `overdue` with «Ikke betalt» and «Betal … nå» (locked when the accounts hold less), the three choices with the one in use and the fixed range, and the extra payment's range (1 kr to the lower of the balance and `money_for_choices`, step 1) with «Du skylder ingenting på kortet.» when there is no balance.
- **Config (both configs, both fixture sets), right after `personfradrag`:** `card_limit` 10 000 (`tuning`, Rule Set «First card limit»), `card_interest_rate` `"0.226"` (`sourced`, SSB table 12844), `card_minimum_rate` `"0.035"`, `card_minimum_floor` 300, `card_fixed_step` 100 (rule 5, `settled`). Checks: the limit 5 000-10 000 (FR-26), the rates in [0, 1), the floor and step ≥ 1.
- **Texts:** T-490–T-519 are reserved on #294. New text kind `credit` (`REQUIRED_TEXT_KEYS["credit"]`, no placeholders: every figure is a view field, AD-13). New `money` entry kind `to_card` («Betalt på kredittkortet»). Both libraries (test-v1 too: its loader needs every required key) and the engine fixtures. Content IDs: M-070 only.
- **Registrations (`kernel_order.txt`):** `section credit order=50`; facts `has_card` 100, `card_minimum_missed_months` 101; `month_step debt order=10`; view part `credit`; seed scenario `nesten-18`. No selection proposer and no rows. No migration: the card lives in the state document.
- **Seed (NFR-6):** `nesten-18` (owner `credit`, nickname «Emil», examiner seed, library v1) plays `first_free_option` but takes the part-time job when its offer is open, and stops at month 36 (December, 17 years): a steady wage, no card. Its targets are asserted in CI by `tests/test_seed.py` and by the pure replay in `tests/test_savings_cover.py`; a `credit` test replays it and takes the card in month 37. The compose stack in CI has no seeded users, so the new e2e spec plays the same path through the API (sign up, setup, the part-time job in month 3, continue to month 37) and takes the card in the UI.
- **UI:** the card panel is `credit`'s component, after «Kontoene dine» on `/penger`: before the card, «Kredittkort» with the cost lines, the three option radio cards (DESIGN «Option radio card») with a stepper (DESIGN «Stepper», a `credit` component for now) and «Ta kortet»; after, the card as an account row, the key-value rows, «Ikke betalt» with a coral «Betal … nå», «Slik betaler du kortregningen» (a pick sends `set_card_payment`; the stepper's value is sent with «Bruk fast beløp») and «Betal ekstra» with the shared amount field. The «Bruk kortet» switch is Story 7.2's (card use). `/mobil/[id]` answers M-070's thread with the card offer, as Story 6.3 does for the jobs.

## Boundaries & Constraints

**Always:** `credit` imports only itself and `shared`; other slices read the card only as facts. Every balance change through `ledger.py`; whole kroner, `Decimal` rates from config, rounding only through `round_half_up`. Every refusal before anything changes, each with its own test, `null` and an omitted field tested apart. New state fields default. Every registration in `kernel_order.txt`; every figure in both configs and fixture sets; every text in both libraries and the engine fixtures. `openapi.json` and `schema.d.ts` regenerated by the scripts; the view fixtures by the dump.

**Never:** card purchases, card use and the switch, the card in `money_for_choices` (7.2); the card warning (7.6); triggers and the crisis band (7.5); the payment plan (7.8); fees (D11); closing the card; touching belongings, explain's code, `shared/content`, `cli.py` or `kernel.py`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| WE 4, F3 | 3 200 kr, minimum each month, money enough | paid off after 13 bills, 3 606 kr in total | — |
| WE 7 | full, 6 000 kr, money 4 000 | pays 4 000, interest 113, balance 2 113, not missed (4 000 ≥ the 300 minimum) | never below 0 |
| WE 7b | minimum, 3 000 kr, money 20 000 | interest 57, pays 300, balance 2 757 | — |
| Full paid | full, 2 113 kr, money enough | pays 2 113, no interest | — |
| Fixed 500 | 20 000 kr (min 700) / 400 kr | pays 700 / pays 400, no interest | — |
| Missed | minimum 300, money 100 | pays 100, overdue 200, missed, streak 1; next bill pays overdue first | — |
| Fixed set | balance 10 943 | 300 → `amount_out_of_range`; 450 → `amount_not_in_steps`; 400 accepted | nothing saved |
| Extra pay | balance 3 000, amount 3 001 / above money | `amount_out_of_range` | nothing saved |
| Take card | month 36 / no steady wage / second time | `invalid_option` / `no_steady_wage` / `card_held` | nothing saved |
| No card | `set_card_payment`, `pay_card` | `no_card` | nothing saved |

</intent-contract>

## Code Map

- `backend/app/shared/engine/ledger.py` -- `LedgerSection` (add `card`), `pay` (row `card`), new `charge_interest`, `SYSTEM_CAUSES`, `LedgerEntry` source/target types, `money_for_choices`.
- `backend/app/shared/engine/goals.py:103` -- `debt()` returns 0; make it the card balance.
- `backend/app/shared/engine/causes.py:26` -- balances checked; add the card.
- `backend/app/shared/engine/refusals.py`, `backend/app/shared/api/errors.py`, `backend/app/shared/api/game.py:96-112` -- refusal codes, messages, the route's response descriptions.
- `backend/app/shared/engine/content_model.py` -- `ConfigFigures` (new figures and checks), `TextKind`, `REQUIRED_TEXT_KEYS`, `TEXT_KIND_PLACEHOLDERS`, `MONEY_ENTRY_KINDS`.
- `backend/app/features/work/` -- the pattern to follow: `contrib.py`, `engine/jobs.py` (option choice record, `require_open`), `engine/facts.py` (`steady_monthly_wage`).
- `backend/app/features/money/engine/interest.py` -- a month step; `monthly_interest`.
- `backend/app/features/money/engine/transfer.py` -- amount refusal order.
- `backend/app/features/money/engine/view.py:394` -- `MOVE_KINDS` gets `("current", "card"): "to_card"`.
- `backend/app/features/phone/engine/options.py` -- `WORK_OPTIONS` exclusions become `OWN_ACTION_OPTIONS` with `credit_card`.
- `backend/app/features/phone/engine/messages.py:139` -- the offer proposer the card reuses.
- `backend/app/features/life/seeds.py` -- `first_free_option`, `SeedScenario`, `seed_facts`.
- `backend/app/registry.py`, `backend/tests/kernel_order.txt`, `backend/tests/state_schema.json` -- regenerate with `uv run python -m tests.test_kernel`.
- `backend/app/shared/tests/engine_fixtures.py` -- `_VALUES`, text rows, `library()`.
- `backend/tests/test_savings_cover.py` -- the pure seed replay; its invariant gets `− card`.
- `content/config/{v1,test-v1}/figures.yaml`, `content/library/{v1,test-v1}/texts/`, `content/library/v1/{options,messages}/`.
- `frontend/src/app/(start)/penger/Bank.tsx` -- compose `CardPanel`; `otherSaving` list.
- `frontend/src/app/(start)/mobil/PhoneStatus.tsx:89` -- `answerFor` composes the card offer.
- `frontend/src/shared/ui/{OptionRadio,AmountField,AccountRow,Button,LockedButton}` -- reuse.
- `frontend/src/shared/api/game.ts:104` -- `AMOUNT_REFUSALS` gets `amount_not_in_steps`.
- `frontend/e2e/penger.spec.ts`, `phone.spec.ts` -- check for expectations the change moves.

## Tasks & Acceptance

**Execution:**
- `backend/app/shared/engine/ledger.py`, `goals.py`, `causes.py` -- the card balance, `charge_interest`, `pay(row="card")`, the causes -- AD-9.
- `backend/app/shared/engine/refusals.py`, `shared/api/errors.py`, `shared/api/game.py` -- the four codes -- AD-13.
- `backend/app/shared/engine/content_model.py` -- figures, text kind `credit`, entry kind `to_card`.
- `backend/app/features/credit/{__init__,contrib}.py`, `engine/{section,card,bill,payments,facts,view,cost}.py`, `seeds.py` -- the slice.
- `backend/app/features/credit/tests/` -- the matrix, every refusal (null and omitted apart), the facts, the view, the seed replay taking the card.
- `backend/app/features/phone/engine/options.py` -- `OWN_ACTION_OPTIONS`.
- `backend/app/features/money/engine/view.py` -- `to_card`.
- `backend/app/registry.py`, `backend/tests/*` golden files, `engine_fixtures.py`, `test_savings_cover.py` -- registration, fixtures, invariant.
- `content/**` -- figures, item, M-070, texts T-490 onward.
- `openapi.json`, `frontend/src/shared/api/schema.d.ts`, `frontend/src/shared/test/fixtures/views/*.json` -- regenerated.
- `frontend/src/features/credit/{CardPanel,CardOffer,Stepper}.tsx` + css + tests; `Bank.tsx`, `PhoneStatus.tsx`, `game.ts`.
- `frontend/e2e/kredittkort.spec.ts` -- play to month 37 through the API, take the card on `/penger`, widths, axe.
- `.docs/implementation-artifacts/sprint-status.yaml` -- 7.1 and epic-7.

**Acceptance Criteria:**
- Given an 18-year-old with a steady wage in month 37 or later, when they take the card with a payment choice, then the card shows on `/penger` with the config's limit, and it stays when the wage stops.
- Given a card balance, when the next month opens, then the bill is paid by rule 5 under the matrix's examples and the bank lists the interest and the payment.
- Given the offer month 39, when the month opens, then M-070 arrives and its thread shows the card offer with the engine's kroner, the tip and the teaching point.
- Given the seed `nesten-18`, when CI runs, then its targets hold and the card can be taken in month 37.

## Spec Change Log

## Review Triage Log

### 2026-12-11 — Review pass
- verdicts: 39 findings — high 0, medium 9, low 28, false 2, maybe-false 0
- findings:
  - (intent-alignment) `[false]` `[reject]` The card can be taken from month 37 in the bank, not only by answering M-070 in month 39 — the story's AC says "open from month 37", FR-18's row opens at 37 with the offer in 39, and EXPERIENCE «Credit card» puts the card in the bank from 18; the thread answers with the same offer.
  - (intent-alignment) `[medium]` `[patch]` No test that M-070 arrives in month 39 or that its thread shows the offer — added `test_without_a_card_m070_brings_the_offer_in_month_39` (real kernel, v1), M-070 blocked once the card is held, and two `PhoneStatus` thread tests.
  - (intent-alignment) `[false]` `[reject]` The bill can't be reached in real play in this story — by the epic's split: card use («Bruk kortet») is Story 7.2; the bill is tested on hand-set balances and runs on the real kernel in the replay.
  - (intent-alignment) `[medium]` `[patch]` The panel showed the minimum-only interest, not the total cost (FR-26 "total cost") — the payoff text is now «51 måneder, 15 508 kr i alt, 5 508 kr i renter» (total and interest); tests, fixtures and e2e updated.
  - (intent-alignment) `[low]` `[patch]` «Ikke betalt» / «Betal … nå» untested on the engine side — added `test_the_view_shows_the_overdue_amount_and_locks_its_payment_without_money`.
  - (intent-alignment) `[low]` `[reject]` The seed user is asserted by the pure replay, and `test_seed` only warns for an examiner user — the same contract as Story 2.9's examiner users; the replay's assertions are hard and run in CI.
  - (intent-alignment) `[low]` `[patch]` Test names labelled worked examples 7 and 7b the other way round from the matrix — renamed.
  - (edge-case) `[medium]` `[patch]` A bill that pays the whole balance could still record a missed minimum when overdue + minimum exceeded what was left — `bill.py` now sets no shortfall when the payment covers the balance after interest; test `test_a_bill_that_pays_everything_never_misses`.
  - (edge-case) `[low]` `[patch]` «Betal … nå» dismissed its own amount refusal and showed nothing — the message now shows under the button and is announced.
  - (edge-case) `[low]` `[patch]` The wrong «Betal» showed «Lagrer …» when the extra field held text — the panel records which button sent.
  - (edge-case) `[low]` `[reject]` The stepper's start value doesn't follow a later `fixed.min` while mounted — a send below the new minimum is refused with the refused view's range at the field; a sync effect adds state handling for a rare case.
  - (edge-case) `[medium]` `[patch]` After «Ta kortet» in the bank the offer unmounts and focus drops to the body — the bank's offer now focuses the card panel's heading after a take.
  - (edge-case) `[low]` `[patch]` A limit that isn't a whole number of steps, or a floor above the limit, passed the config check — `_card_ok` refuses both; rows added to `test_figure_refusals`.
  - (edge-case) `[low]` `[patch]` A config whose minimum doesn't beat a month's interest would cut the payoff at 600 months — `_card_ok` requires `card_minimum_rate × 12 > card_interest_rate`.
  - (edge-case) `[low]` `[reject]` The `one_card` status has no phone test after the tests moved to the car licence — the card is no longer listed or taken by `phone` (OWN_ACTION_OPTIONS), so that branch has no live caller; `test_the_card_is_never_taken_here` covers the exclusion.
  - (edge-case) `[low]` `[reject]` The spec's Tasks name `payments.py` and `cost.py` — fixing it is a spec edit; the code put the payment handling in `card.py` and rule 5's figures (with the minimum-only cost) in `rules.py`, noted under Auto Run Result.
  - (blind) `[medium]` `[patch]` README «Testspillere» lacked `nesten-18` — row added.
  - (blind) `[low]` `[patch]` «Betal … nå» swallowed its refusal — same fix as the edge-case row.
  - (blind) `[low]` `[patch]` The wrong button could show «Lagrer …» — same fix as the edge-case row.
  - (blind) `[medium]` `[patch]` T-498 («Da blir det ingen renter.») and T-500 («Resten får renter») contradicted rule 5 — reworded in both libraries: «Har du nok penger til det, blir det ingen renter.» and «Da får du renter på alt du skylder.».
  - (blind) `[low]` `[patch]` «i hele hundrelapper» is fixed text while the step is config — `_card_ok` requires `card_fixed_step` 100.
  - (blind) `[low]` `[patch]` The payoff loop isn't guaranteed to end under a valid config — same fix as the edge-case row.
  - (blind) `[medium]` `[patch]` The total minimum-only cost is never shown — same fix as the intent-alignment row.
  - (blind) `[low]` `[patch]` The refusal-order tests don't prove `card_held` before `no_steady_wage`, `wrong_step` before `invalid_option`, `pay_card`'s `wrong_step`, or null vs omitted — added `test_refusal_order_wrong_step_before_the_row_and_card_held_before_the_wage` and `test_a_null_or_missing_amount_is_a_validation_error`.
  - (blind) `[low]` `[patch]` The view's lock states have no backend tests — added the month-60, setup and no-money view tests.
  - (blind) `[medium]` `[patch]` The offer-message AC has no behavioural test — same fix as the intent-alignment row.
  - (blind) `[low]` `[patch]` The spine's trail lacked the `debt` 10 month step and the proposer change — both added (Month-step slots and Selection proposers rows).
  - (blind) `[low]` `[patch]` The spec has drifted and `epic-7-context.md` was untracked — the context file is committed with the spec; the file-map drift is a spec edit (rejected as such) and is noted under Auto Run Result.
  - (blind) `[low]` `[patch]` «Grense» and «Rente per år» were hard-coded in `CardOffer` — the offer view now carries `limit_label` and `rate_label` from the `credit` texts. The engine's lock sentences and the `no_steady_wage` error message stay as they are: the same pattern as `work`'s locks, and the error message and the view text serve different surfaces.
  - (blind) `[low]` `[reject]` With the payment choice locked, the fixed amount in use isn't shown — only in month 60 or a finished life, where nothing can change; the choice in use is still marked.
  - (blind) `[low]` `[patch]` `PAID_MESSAGE`'s doc comment was wrong — corrected.
  - (blind) `[low]` `[reject]` The seed's targets don't name the wage — `seed_facts` has no wage fact, and adding one changes Story 2.9's seed contract; the replay asserts the unlocked offer, which needs the steady wage.
  - (verification-gap) `[low]` `[patch]` «Betal … nå» throws away its amount refusal — same fix as the edge-case row.
  - (verification-gap) `[medium]` `[patch]` `goals.debt` counts the card but no test sees a debt above 0 — added `test_the_card_is_debt_and_keeps_debt_free_from_being_reached`; renamed the stale `..._until_epic_7` test.
  - (verification-gap) `[low]` `[patch]` The bank's `to_card` row has no test — added `test_a_card_payment_is_listed_as_paid_on_the_card`.
  - (verification-gap) `[low]` `[patch]` The overdue and month-60 lock fields are untested — same tests as the blind row.
  - (verification-gap) `[low]` `[patch]` `_card_ok` has no test — rows added to `test_figure_refusals`.
  - (verification-gap) `[low]` `[patch]` The card branch in the `/mobil/[id]` thread has no test — two `PhoneStatus` tests added.
  - (verification-gap) `[low]` `[reject]` `BankStatus` has no card coverage of the `moveSent` gating — the card's refusals are covered in `CardPanel.test.tsx`, and the bank's own transfer refusal tests still pass with the gate; a bank-level card test would duplicate them.

## Design Notes

The bill is the one place rule 5 lives (`bill.py`), and the view's minimum-only cost (`cost.py`) runs the same `minimum` and interest functions month by month until the balance is 0, so the panel and the bill never disagree. Golden checks: 3 200 → 13 / 3 606; 10 000 → 51 / 15 508 (5 508 interest); 6 000 → 26 / 1 599 interest; 3 000 → 12 / 357.

## Verification

**Commands:**
- `cd backend && uv run pytest app/features/credit app/shared/tests/test_ledger.py app/shared/tests/test_kernel.py tests/test_kernel.py tests/test_savings_cover.py app/features/phone app/features/money` -- pass
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache && uv run python -m app.cli content check` -- pass
- `cd frontend && npm run lint && npm run typecheck && npm run format:check && npm test -- credit penger mobil` -- pass

## Auto Run Result

**Summary.** The new `credit` slice gives the player a credit card from month 37 (18) with a steady wage: `take_card` with a payment choice (whole bill, minimum, fixed amount in 100 kr steps), `set_card_payment` (from the next bill) and `pay_card` (an extra payment now). The card is the ledger's first debt balance (AD-9): the `debt` month step charges the interest first and pays the bill by rule 5, with an overdue amount and missed months (`card_minimum_missed_months`). The `credit` view part gives the bank's card offer and card panel, and the M-070 thread's answer. The seed user `nesten-18` stops in December at 17 with a steady wage. A new e2e plays that path through the API and takes the card on `/penger`.

**Files.**
- `backend/app/shared/engine/ledger.py`, `goals.py`, `causes.py`: the card balance, `charge_interest`, `pay(row="card")`, the card causes, and `goals.debt` reading the card.
- `backend/app/shared/engine/refusals.py`, `shared/api/errors.py`, `shared/api/game.py`: `card_held`, `no_steady_wage`, `no_card`, `amount_not_in_steps`.
- `backend/app/shared/engine/content_model.py`, `facts.py`: the card figures and their check, the text kind `credit`, the entry kind `to_card`, the fact `card_minimum_missed_months`.
- `backend/app/features/credit/`: `section.py`, `rules.py` (rule 5's figures and the minimum-only payoff; the spec's `cost.py`), `card.py` (the three actions; the spec's `payments.py`), `bill.py`, `facts.py`, `view.py`, `contrib.py`, `seeds.py` and the tests.
- `backend/app/features/phone/engine/options.py`: `OWN_ACTION_OPTIONS`. `money/engine/view.py`: `to_card`.
- `backend/app/registry.py`; golden files; fixtures; `test_savings_cover.py`, `test_kernel.py`, `test_game_api.py`, the content tests.
- `content/`: the card figures in both configs, `options/credit_card.yaml`, `messages/M-070.yaml`, texts T-490-T-514 in both libraries.
- `frontend/src/features/credit/` (`CardPanel`, `CardOffer`, `PaymentChoices`, `Stepper`, `refusal.ts`, CSS, tests); `Bank.tsx`, `PhoneStatus.tsx` (+ test), `game.ts`; `frontend/e2e/kredittkort.spec.ts`.
- Generated: `openapi.json`, `schema.d.ts`, the view fixtures.
- Docs: the spine (AD-9, the refusal table, Actions, Month-step slots, Selection proposers), `epics.md` 7.1 extension points, EXPERIENCE «Credit card» stepper range, README «Testspillere», sprint-status.

**IDs.** T-490-T-514 used (T-515-T-519 free). M-070 used. No E, U or A id. No migration. Kernel order: `section credit order=50`, facts `has_card` 100 and `card_minimum_missed_months` 101, `month_step debt order=10`; no selection proposer and no row.

**Decisions taken without a human.**
- The card is a ledger debt balance: a minimal, additive kernel change in `ledger.py`, `goals.py`, `causes.py` and `facts.py`. `kernel.py` is untouched.
- The offer message goes through `phone`'s existing offer proposer, so there is no credit proposer. `epics.md` and the spine are updated.
- The card is offered in the bank from month 37, and M-070's thread answers with the same offer from month 39.
- The «Bruk kortet» switch is Story 7.2's, so no card balance arises in real play in this story.
- The fixed amount's `max` is the card limit (#163, as the story says). EXPERIENCE said "up to the balance" and is updated.
- The minimum-only cost shows the total and the interest (review).
- `card_fixed_step` is checked to be 100, since the texts say «i hele hundrelapper».
- The e2e plays through the API because the CI stack has no seeded users.
- Step 3 was done in this session rather than by a separate implementation subagent, to avoid a stalled hand-off. The patches were applied here too.

**Review.** 39 findings; 30 patched (9 medium, 21 low; several are the same root cause reported by more than one layer), 9 rejected (2 false, 7 low on judgement; reasons in the triage log), 0 deferred. Follow-up review recommended: `true` (two or more medium findings were patched, among them the bill's missed-minimum fix and the bank focus fix). The caller's instructions say to skip the follow-up review when the post-review fixes are small and contained, as here, so it was not run; the group may run `bmad-code-review` on the PR.

**Verification.**
- Backend: pytest on `app/features/credit`, `app/shared/tests`, `tests/test_kernel.py`, `tests/test_savings_cover.py`, `app/features/{phone,money,work}`, `tests/test_boundaries.py`, `tests/test_seed.py`, `tests/test_openapi.py`, `tests/test_schema.py`, the content tests and `tests/test_game_api.py`: all pass.
- `ruff check`, `ruff format --check`, `lint-imports` and `content check` pass.
- Frontend: lint, typecheck, format:check, stylelint, api:check and the whole Vitest suite (854 tests) pass.
- Playwright runs only in CI.

**Residual risks.**
- `kredittkort.spec.ts` has not run locally. It plays 37 months through the API with a server-drawn seed, so an event drawn on that path is answered with its first open option.
- The bill is reachable only on hand-set balances until 7.2 adds card use.
