---
title: 'Story 8.3: Buy, own and sell a moped'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_revision: '11d8ffb4d7a2d088a874795886ce3cbcca2d7987'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-8-context.md'
warnings: ['oversized']
deferred:
  - summary: >-
      The ending's line for the moped's buy has no figure (PR #400 review): the exact one is the price grown from the buying month plus each month's insurance and fuel grown from the month it was paid, less each month's ticket the moped saved (from 18), grown from its month. Its rank still uses AD-9's choice money (price, insurance, fuel), which leaves the saved tickets out.
    evidence: |-
      The ledger keeps only the sum under the buying choice's cause, and the monthly charges and saved tickets aren't in a fact; year can't import belongings' or money's rules (slices-independent). Building it needs belongings to provide the moped's owned months and monthly cost as a fact (or a shared pure rule for insurance, fuel and the ticket), then year grows each month as run_diff does. Until then T-626 names what not buying would have changed without a figure.
    location: >-
      backend/app/features/year/engine/choices.py:moped_line
    severity: low
  - summary: >-
      Moped insurance and fuel show as the generic «Faste utgifter» in the bank and the month summary, and FR-57's upcoming costs and the event screen's fixed-cost fact don't include them.
    evidence: |-
      Own names need system causes in ledger.SYSTEM_CAUSES with explain texts; ledger.py is Pakke A's file during this loop. Recorded in deferred-work.md, the spine's Upcoming costs row and the epics note.
    location: >-
      backend/app/features/belongings/engine/moped.py:apply_moped_costs
    severity: low
---

<intent-contract>

## Intent

**Problem:** A player with the moped licence can't buy a moped: nothing provides `owns_moped`, so `money`'s ticket always runs, the moped layer, the moped expenses (U-002–U-005) and moped events can only be reached with prepared flags, and there is no resale value or sale (FR-29, FR-23, FR-24, FR-34, FR-42, FR-48, NFR-7; rule 14, worked example 19; AD-6, AD-9, AD-13, AD-16, AD-21; UX-DR31).

**Approach:** `belongings` stores the moped (model, start value, month got, the buying choice) in its section, provides `owns_moped`, and registers two actions: `buy_moped{model: used|new}` (paid like an open option: a choice record of kind `option`, `ledger.pay(row="choice")`) and `sell_moped` (a choice that receives the resale value). A `fixed_costs` step at order 20 charges insurance and fuel from the month after buying up to the sale month, under the buying choice's cause. The parents' insurance share is drawn once per playthrough at the first moped and stored. A view part `belongings` gives the bank its two moped rows and the owned moped with its value and «Selg», which asks once in a sheet.

## Boundaries & Constraints

**Always:** refusals before any write (NFR-7: `wrong_step` before the setup is done, else `invalid_option`, as `take_option` refuses); whole kroner, rule 2 rounding (`round_half_up`); all money through `ledger.py`'s existing calls and parts; `belongings` imports no slice and writes only its own section; prices and rates are config figures with a source and date, new keys after 8.2's licence parts in both `figures.yaml`; texts T-610–T-629 (reserved on #294) in both libraries; `kernel_order.txt` and `state_schema.json` regenerated; `openapi.json`, `schema.d.ts` and `ci-*.json` regenerated, never hand-merged.

**Never:** selling as a crisis option (FR-32b: moved to Story 7.7); the gift moped (8.4); car licence or car fuel (8.5); changes to `credit`, `ledger.py`, `work/` or `content/library/test-v1` content items other than the required texts; new refusal codes or system causes (both live in Pakke A's files); a `STATE_SCHEMA` bump.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Buy used | month 16, licence, 20 000 kr | 11 645 kr paid (current, then savings) under `choice:<seq>`; `owns_moped` true; bank shows «Mopeden din» with value 11 645 kr and «Selg»; buy rows gone | N/A |
| Costs | bought month 16 (May) | month 16 no moped cost; months 17-40 insurance 250 (125 with the share) + fuel 186 in April-October; no ticket from 18 while owned | N/A |
| Example 19 | used, bought 16, sold 40 | sale receives 8 152 kr; insurance 24 × 250 = 6 000; month 41 opens with the ticket (from 18) and no moped cost | N/A |
| Share draw | first moped, draw says yes | parents pay half: 125/month; a later moped reuses the stored result, no new draw | N/A |
| No licence | month 13, no licence | rows `blocked` with the item's line | `buy_moped` refused (`invalid_option`), state unchanged |
| Too early | month 12 | rows `locked`, «fra 16 år» | refused, unchanged |
| Second moped | moped owned | no buy rows | refused, unchanged |
| Can't pay | 9 000 kr in all, used | `missing_money`, «Mangler 2 645 kr» | refused, unchanged |
| Sell none | no moped | no owned row | `sell_moped` refused (`invalid_option`), unchanged |
| Floor | start 11 645, 48 months at a 25 % rate | value 2 329 kr | N/A |

</intent-contract>

## Code Map

- `backend/app/features/belongings/engine/section.py` -- add `OwnedMoped{model, start_value, got_month, choice_seq}`, `moped: OwnedMoped | None`, `parents_pay_insurance: bool | None` (defaults: no schema bump).
- `backend/app/features/belongings/engine/moped.py` (new) -- `resale_value`, `monthly_insurance`, `apply_moped_costs` (slot `fixed_costs`), `BuyMopedAction`/`SellMopedAction` and their handlers, `provide_owns_moped`, offer status.
- `backend/app/features/belongings/engine/view.py` or new `moped_view.py` -- view part `belongings` (`moped_offers`, `moped`).
- `backend/app/features/belongings/contrib.py` -- actions, month step `fixed_costs` order 20, fact `owns_moped` order 91, view part.
- `backend/app/features/money/engine/costs.py:68` -- read-only: `apply_fixed_costs` charges the ticket only while `ctx.facts["owns_moped"]` is false; its docstring already names order 20.
- `backend/app/features/phone/engine/options.py:205,232` -- `listed_options` and `apply_take_option` skip `WORK_OPTIONS`; switch to a shared `OWN_ACTION_OPTIONS` (jobs + `moped`) so the moped item is not listed or taken there (Touches: phone, reason: the moped is bought with `belongings`' own action).
- `backend/app/features/year/engine/choices.py:435` -- `open_direct` gives 0 for an option whose row has no price; use the record's `choice_money` then (Touches: year, reason: FR-42's line for the moped's buy and sale; jobs keep 0).
- `backend/app/features/year/engine/view.py:_unlocks` -- read-only: hides an option whose item's `held_flag` is set, so the moped item's `held_flag: owns_moped` hides «Egen moped» while owned.
- `backend/app/shared/engine/content_model.py` -- figures after `price_moped_licence_fees` with range checks; `OWN_ACTION_OPTIONS`; text kind `belongings` with its keys and placeholders.
- `backend/app/shared/engine/draws.py` -- `moped_insurance_share_key()`.
- `content/config/{v1,test-v1}/figures.yaml` -- the nine figures; `content/library/v1/options/moped.yaml` (new); texts T-610–T-6xx in `v1` and `test-v1`; `backend/app/shared/tests/engine_fixtures.py` -- figures and texts.
- `frontend/src/app/(start)/penger/OpenOptions.tsx`, `Bank.tsx` -- compose moped rows; `frontend/src/features/phone/OptionCard.tsx` -- optional `action` to send; `frontend/src/features/belongings/` (new) -- owned moped row and sell sheet (pattern: `penger/BsuWithdrawSheet.tsx`).
- Docs: spine (Facts, Month-step slots, AD-16 note), PRD FR-29 note (crisis sale in 7.7), `epics.md` 8.3 note, EXPERIENCE «Open options».

## Tasks & Acceptance

**Execution:**
- [x] `content_model.py`, both `figures.yaml`, `engine_fixtures.py` -- figures and checks -- rule 14 and the share as config.
- [x] `content_model.py`, both libraries' texts, `engine_fixtures.py` -- kind `belongings`, T-610+ -- every moped string is content.
- [x] `options/moped.yaml`, `OWN_ACTION_OPTIONS` in phone -- the item's texts, `held_flag`, `requires` -- /aaret, explain and the ending name it.
- [x] `belongings/engine/{section,moped}.py`, `contrib.py`, `draws.py` -- buy, sell, costs, share draw, fact.
- [x] `belongings` view part -- rows and owned moped with sheet texts.
- [x] `year/engine/choices.py` -- `open_direct` fallback.
- [x] Tests: `belongings/tests/test_moped.py` (unit: value, costs, refusals, draw); `backend/tests/test_moped.py` (whole kernel on v1: matrix rows, example 19, room layer, ticket swap, bank rows).
- [x] Frontend: OptionCard `action`, OpenOptions moped rows, owned row + sell sheet, messages, tests.
- [x] Regenerate `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts`, `ci-*.json` if changed.
- [x] Docs and `sprint-status.yaml` (8.3 → `review`), `deferred-work.md`.

**Acceptance Criteria:**
- Given v1, when the content check runs, then it passes with the item, the texts and the figures.
- Given a moped owned, when the hub is shown, then the room's moped layer is `owned`; after a sale in the bank, it is `none` on the next view.
- Given a sale, when the ending ranks choices, then the sale's choice money is its value, it is titled «Selge mopeden» and its line says what it brought in (PR #400 review; it first named a money difference as an open option's line).

## Spec Change Log

### 2026-12-11 — PR #400 review (three findings)
- **[Viktig] The buy's ending figure overstated what not buying would have kept.** `open_direct` returned the buy's whole choice money (price, insurance, fuel) and `option_line` grew it from the buying month, leaving out the tickets not paid. The exact figure needs each month's running cost and saved ticket grown from its own month, which the ending can't reckon: the ledger keeps only the sum, the monthly amounts aren't a fact, and year may not import `belongings`' or `money`'s rules. The more defensible option is no figure until that exists, not an approximate one: the buy's line is T-626 («Uten mopeden hadde du sluppet kjøpet, forsikringen og bensinen, men tatt bussen og betalt billetten selv fra du fylte 18.»), and `open_direct` has no moped branch any more. The rank is unchanged (AD-9's choice money). The deferred item now describes what building it takes.
- **[Viktig] The sale was named and explained as a buy.** Both are choice records of kind `option` on `moped` (option 0 buy, 1 sale; `MOPED_BUY_OPTION`/`MOPED_SELL_OPTION` now in `content_model.py`, which `belongings` reuses). Year's `title`, `line` and `tip` and explain's `option_name` split on the sale: title and «Hvorfor?» say «Selge mopeden» (T-625, kind `belongings`, key `moped.sale`), the line «Salget ga deg {amount}, og etter det slapp du forsikring og bensin.» (T-627, `line.sold`, the sale's choice money, not grown), the tip T-628 (`tip.moped_sold`). New ending keys `ENDING_MOPED_KEYS` (`line.moped`, `line.sold`, `tip.moped_sold`). T-629 stays free. The deferred item is resolved.
- **[Nit] A late sale took focus.** A sale that ends after the sheet was closed (offline, Esc while it waits) moved focus to the heading after the player had moved on. `settle()` now moves focus with the sheet closed only if it is still in the section, or on the body (lost with the owned row the sale removed). Two tests.

### 2026-12-11 — Story 9.3 merged: «Forenklet» D8 and D9
- After merging main (Story 9.3, #399), the `explain` slice's `TRIGGERS` gains D8 and D9 on the bank, where the owned moped's row shows its resale value and the month's entries its running costs (the brief: «The player first owns a moped», «The first moped running cost»). D8 is active while `owns_moped`; D9 while the open month has an entry of part `costs` under a moped buy's cause (a choice record of kind `option` on `moped`, `MOPED_BUY_OPTION`), so from the month after the buy through the sale month: the buying month has only the purchase. Both read only `app.shared` (facts, choices, ledger), as 9.3 asks. They sit after D10 (the licence offer) and before D11 (the card) in the bank's order. Tests: `explain/tests/test_explain.py` (stub kernel) and `tests/test_moped.py` (whole kernel). spec-9-3's open list and the epics' 9.3 «As built» updated. The view fixtures came out unchanged (test-v1 has no moped).

## Review Triage Log

### 2026-12-11 — Review pass
- verdicts: 34 findings — high 0, medium 2, low 24, false 8, maybe-false 0
- findings:
  - `[false]` `[reject]` (intent) The 8.2 hook `derived_flags_changed()` isn't used — buying and selling are actions, not effects, so no result line exists for the hook to feed; the room follows `owns_moped` on the next view (tested), which is how 8.2 said an action's change shows.
  - `[false]` `[reject]` (intent) Only T-610–T-624 used, no M/E/U/A ids — the ranges are reservations taken from the bottom as needed; no message, event, expense or activity was needed (U-002–U-005 exist).
  - `[low]` `[reject]` (intent) The moped expenses' gating isn't tested by this diff — U-002–U-005 already require `owns_moped`, and 3.5's `test_unexpected_engine.py` tests the gating with the fact; this story only provides the fact, whose provider is tested.
  - `[false]` `[reject]` (intent) «Instead of the ticket» shows only from 37 — the ticket starts at 18 (rule 14, FR-23), and the whole-kernel test checks months 37-40 without it and 41 with it.
  - `[low]` `[patch]` (intent) Example 19's other rows (20 300, 10 626) unasserted — added to the resale value parametrize.
  - `[false]` `[reject]` (intent) The crisis sale is moved on paper only — the intent moves FR-32b to 7.7; epics, PRD and deferred-work say so.
  - `[low]` `[defer]` (intent) Running costs show as generic rows, not «Mopedforsikring»/«Bensin», and FR-57 doesn't list them — needs system causes in `ledger.py` (Pakke A); deferred.
  - `[low]` `[reject]` (intent) No e2e; test-v1 has no moped item — the intent leaves e2e out, and the behaviour is covered by whole-kernel tests on v1 and component tests.
  - `[low]` `[patch]` (verification gap) No test that «Flytt» keeps its label while a buy_moped is pending — added a pending buy_moped twin of the take_option test.
  - `[low]` `[patch]` (verification gap) The sell sheet's offline and still-trying states untested — two cases added (offline lock and close; «Prøver fortsatt …» and «Prøv igjen»).
  - `[false]` `[reject]` (blind) The spec file is missing from the diff — left out of the review diff on purpose; it is committed with the code.
  - `[low]` `[patch]` (blind) Spine's Actions and View parts rows don't name `buy_moped`/`sell_moped` and the part `belongings` — dated notes added.
  - `[low]` `[patch]` (blind) The draw `moped:parents_insurance` isn't in AD-6 — dated note added.
  - `[medium]` `[patch]` (blind) `open_direct`'s fallback also catches `credit_card`/`consumer_loan` (priceless rows Pakke A takes) — the fallback now tests `event_id == MOPED_OPTION`.
  - `[low]` `[defer]` (blind) The buy's ending figure grows later running costs from the buying month and ignores the ticket — an approximation; exact growth needs the moped's monthly charges as a fact (deferred, frontmatter). PR #400 review: raised to important; the buy's line now has no figure (Spec Change Log).
  - `[low]` `[defer]` (blind) The ending names a sale like a purchase — needs own texts and a branch in year and explain (deferred, frontmatter). PR #400 review: resolved with T-625, T-627 and T-628 (Spec Change Log).
  - `[low]` `[patch]` (blind) The buy rows don't say running costs come on top — T-611 and T-613 now say «Forsikring og bensin kommer i tillegg.».
  - `[low]` `[patch]` (blind) Texts contradict config («bensin hver måned», «sommerhalvåret») — reworded to «bensin deler av året» in the item, T-618 and T-619. 8.2's `moped_licence.yaml` tip has the same wording; left to 8.2's open PR to avoid a conflict.
  - `[low]` `[patch]` (blind) «Selg mopeden» does nothing when the view's moped turns null with the sheet open — `sell()` now settles (closes the sheet, focus to the heading).
  - `[false]` `[reject]` (blind) The share draw isn't reusable for 8.4 — no bad outcome now; 8.4 can lift the few lines into a helper when it needs them.
  - `[low]` `[reject]` (blind) A sale with no item writes `event_version=0` — unreachable: no moped can be bought without the item, and a sale needs a moped.
  - `[low]` `[patch]` (blind) Edge cases untested — the frontend half (busy/offline/still-trying sheet) is the verification-gap patch above; the backend half is rejected: the `moped` row has no `closes`, so `expired` can't happen in v1, and a month-60 buy is the ordinary path.
  - `[low]` `[patch]` (blind) The spine's Upcoming costs row doesn't say the moped isn't listed — dated note added.
  - `[low]` `[patch]` (blind) The epics note and deferred-work disagree on system causes — the epics note now says the bank's own labels are deferred.
  - `[low]` `[patch]` (blind) `test_month_16_has_no_moped_cost` compares with every purchase — now asserts the buy cause's entries are exactly the one 11 645 kr purchase.
  - `[low]` `[reject]` (blind) Selling in the buying month gives a misleading sheet — rare, returns the full price with no cost; the rule question is already in deferred-work for the group.
  - `[low]` `[patch]` (edge case) A price of 0 would make `ledger.pay` raise — the buy pays only when the price is above 0; test added.
  - `[medium]` `[patch]` (edge case) `open_direct` fallback too broad — same root as the blind finding; fixed there.
  - `[low]` `[defer]` (edge case) Running costs grown from the buying month — same root as the blind finding; deferred.
  - `[low]` `[defer]` (edge case) The sale is called «Egen moped» in «Hvorfor?» and the ending — same root as the blind finding; deferred.
  - `[false]` `[reject]` (edge case) An unsold moped's value is lost at the end — rule 13: «Belongings such as a moped don't count».
  - `[low]` `[patch]` (edge case) The sheet does nothing when the moped disappears — same root as the blind finding; fixed there.
  - `[false]` `[reject]` (edge case) `savingId` points at an unmounted sell button offline — offline, every bank control is described by the offline bar first (`offline ? OFFLINE_BAR_ID : …`), and the BSU withdrawal uses the same pattern.
  - `[low]` `[reject]` (edge case) «Selg» locked by `moped.locked` gives no reason — the same as the bank's other controls (the BSU button), whose turn lock the bank states once; a per-button reason adds a branch for the setup or a finished life, which players rarely meet in the bank.

## Design Notes

**Own actions, not `take_option`.** Rule 14 has two prices (new 29 000, used 11 645), but an FR-18 row has one price and `take_option` sends only the option. So `belongings` registers `buy_moped{model}`, as `work` has `take_job`. It is still paid like an open option: a choice record of kind `option` (`event_id` `moped`, the item's version, option 0 for a buy and 1 for a sale), `ledger.pay(row="choice", part="purchases")`, never the card. The item `options/moped.yaml` exists for its texts, `requires` and `held_flag: owns_moped` (which /aaret's 8.2 fix reads), and phone skips it like the jobs.

**Running costs under the buying choice's cause.** Insurance and fuel are booked `out/costs` by row `always` under `choice:<buy seq>`, like an everyday cost an option started (FR-23). A system cause would need `ledger.SYSTEM_CAUSES` and its explain texts, and `ledger.py` belongs to Pakke A now; reusing `system:transport` would name moped insurance «Månedskort». The choice cause also makes FR-42's ranking count what owning cost, which is the story's lesson.

**Fixed-cost order 20.** `money`'s `fixed_costs` step is order 10; the spine already reserves `belongings` 20 in that slot. 11-19 stay free; `credit` registers in `debt` and `crisis_recheck`, not here. The fact `owns_moped` takes order 91 (after 8.2's 90; 50 and 75-89 stay free for `credit`).

**The share draw.** At the first moped, `ctx.draws` draws `moped:parents_insurance` among 10 000 outcomes at the buying month; the parents pay when the index is below `chance × 10 000`. The result is stored in the section, so a later moped reuses it. The player pays `insurance − round(insurance × share)`.

**Crisis sale moved.** FR-32b's «sell the moped» crisis option needs `credit`'s crisis step, so it moves to Story 7.7 (noted in `epics.md` and the PRD).

**IDs.** T-610 and up (reserved on #294); used T-610–T-628 (T-625–T-628 by the PR #400 review), T-629 left free. No M, E, U or A ids: the moped expenses U-002–U-005 exist, and no message offers buying.

**Figures (draft values from the brief addendum's Rule Set rows).** `price_moped_new` 29 000 («New moped», FINN dealer ads 2026-11-05, sourced), `price_moped_used` 11 645 («Used moped, about 7-8 years old», sourced), `cost_moped_insurance_year` 3 000 («Moped insurance», assumption; monthly = round(year / 12) = 250), `cost_moped_fuel` 186 and `moped_fuel_months` [4..10] («Moped and car fuel use», partly sourced), `moped_depreciation_rate` "0.15" and `moped_value_floor` "0.20" («Moped depreciation and floor», tuning), `moped_parents_insurance_chance` "0.50" and `moped_parents_insurance_share` "0.50" («Parents' share of the moped insurance», tuning). Rates must be 0-1; fuel months distinct 1-12 in order. Resale value = `max(round(start × (1 − rate × months / 12)), round(start × floor))`, months = this month − month got, exact `Decimal`/`Fraction` then `round_half_up`.

**Texts (kind `belongings`, drafts the group may polish; no amounts in text except through `{amount}`).** Row names and descriptions for each model (`moped.used`, `moped.used_sub`, `moped.new`, `moped.new_sub`), `moped.missing` {amount} («Mangler {amount}»), the owned row (`moped.owned` «Mopeden din», `moped.value` «Verdi nå», `moped.bought` {amount} «Kjøpt for {amount}.», `moped.costs` {amount} and `moped.costs_shared` {amount} for the insurance line, the latter saying the parents pay part, never «halvparten», since the share is config), `moped.sell` «Selg», and the sheet (`sheet.heading`, `sheet.value` {amount}, `sheet.changes`, `sheet.confirm`). The sheet says the player gets the value now, insurance and fuel stop from next month, the bus comes back, and the moped leaves the room. Keys have at most two parts.

**View part `belongings`.** `moped_offers: list[MopedOfferView]` with the same fields as phone's `OptionView` (`option` = `"moped"`, `name`, `description`, `tip`, `price`, `price_text`, `status` in `locked|available|missing_money|blocked`, `status_text`, `action_label`, `locked`) plus `model`, so the frontend's `OptionCard` can render it; used first, then new; empty while a moped is owned, or with no FR-18 `moped` row for the goal. `moped: OwnedMopedView | None` with `model`, `name`, `value`, `value_text`, `value_label`, `sub` (bought line and insurance line), `action_label`, `locked`, and the sheet's texts. Locked follows phone's `can_act` (life active and `gift_done`). Status order as phone's `option_state`: locked (before the row's month, `TEASER_AGE` «fra 16 år»), blocked (the item's first unmet `requires` line), missing money (`ledger.missing_for_choice`), available.

**Frontend.** Load the `impeccable` skill and follow `DESIGN.md` «Option row» and EXPERIENCE «Open options»: buying is one tap with no sheet; «Selg» opens a sheet like `BsuWithdrawSheet` (heading, value, what changes, confirm, «Avbryt»); on success announce «Mopeden er solgt.» (chrome in `shared/api/messages.ts`) and move focus to the section heading. «Kan kjøpes eller selges» shows when phone's options or the moped rows are non-empty. Search `frontend/e2e` before changing any shared text; add no e2e for now (CI runs e2e; the existing ones must still pass).

**Working place and commands.** Work only in `/Users/saranaess/Documents/IBE160/G13-dahl-eggen-naess-ring/.claude/worktrees/story-8.3` (absolute paths, `cd` in every shell call). Tests use the database `lifemode_b1` (`lifemode_b3` for the PR #400 fixes) (`APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode_b1`), only the affected tests, never e2e locally. Regenerate `backend/tests/kernel_order.txt` and `backend/tests/state_schema.json` with `cd backend && uv run python -m tests.test_kernel`; regenerate `openapi.json`, `frontend/src/shared/api/schema.d.ts` and any `ci-*.json` view fixtures as the README's «Tester og sjekker» says. Run the content check (`uv run python -m app.cli content check`) after content changes. Don't commit; the caller commits.

## Verification

**Commands:**
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode_b1 uv run pytest app/features/belongings app/features/phone app/features/year app/features/money app/shared/tests tests/test_moped.py tests/test_moped_licence.py tests/test_kernel.py tests/test_content_check.py tests/test_content_loader.py tests/test_openapi.py tests/test_seed.py -n auto --dist load` -- expected: all pass.
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports` -- expected: clean.
- `cd backend && uv run python -m app.cli content check` -- expected: 0 errors.
- `cd frontend && npm run typecheck && npm run tokens:check && npm run api:check && npm test` -- expected: pass.

## Auto Run Result

**Summary.** A player with the moped licence buys a used (11 645 kr) or new (29 000 kr) moped in the bank with `belongings`' `buy_moped{model}`, paid like an open option (choice record of kind `option`, savings cover, never the card), and sells it any month with `sell_moped` for rule 14's resale value after a confirm sheet. `belongings` provides `owns_moped` (fact order 91), so `money` drops the ticket, the room shows the moped, the moped expenses can be drawn and /aaret hides «Egen moped». Insurance (250 kr, or 125 kr when the once-drawn parents' share says so) and fuel (186 kr in April-October) are charged at `fixed_costs` order 20 from the month after buying through the sale month, under the buying choice's cause. Worked example 19 runs through the whole kernel (6 000 kr insurance, 8 152 kr sale). The crisis sale (FR-32b) is moved to Story 7.7.

**Files changed.**
- `backend/app/features/belongings/engine/{moped,moped_view,section}.py`, `contrib.py`, `__init__.py` -- actions, costs step, fact, view part `belongings`, section fields.
- `backend/app/shared/engine/content_model.py`, `draws.py` -- nine figures and checks, `OWN_ACTION_OPTIONS`, `MOPED_OPTION`, text kind `belongings`; the share's draw key.
- `backend/app/features/phone/engine/options.py` -- skips the moped like the jobs. `backend/app/features/year/engine/choices.py` and `explain/engine/view.py` -- the moped's own ending lines (a buy's with no figure, a sale's with what it brought in) and the sale's name (PR #400 review).
- `content/config/{v1,test-v1}/figures.yaml`, `content/library/v1/options/moped.yaml`, texts T-610–T-628 in v1 and test-v1.
- Frontend: `features/phone/OptionCard.tsx` (optional `action`), `features/belongings/OwnedMoped.tsx` (+ css; owned row and sell sheet), `app/(start)/penger/{OpenOptions,Bank}.tsx`, `shared/api/messages.ts`; tests and fixtures.
- Tests: `belongings/tests/test_moped.py`, `backend/tests/test_moped.py` (new); updated phone, room, licence, content, kernel and API tests; regenerated `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts`, `ci-*.json`.
- Docs: spine (AD-6, AD-16, Actions, Month-step slots, Facts, View parts, Upcoming costs), PRD FR-29, `epics.md` 8.3 note, EXPERIENCE «Open options», DESIGN «Option row», `deferred-work.md`, `sprint-status.yaml` (8.3 → review).

**Review.** 34 findings: 16 rows patched (2 medium, 14 low; 13 distinct fixes), 5 rows deferred (3 distinct items in the frontmatter), 13 rejected with reasons in the triage log (8 false, 5 low).

**Follow-up review recommended:** false. Two medium rows were patched, but they are one root cause (the `open_direct` fallback), fixed by a one-line condition that the year and moped tests cover; no unverified risk remains to name.

**Verification.** Backend: the Verification command plus `tests/test_game_api.py`: 1924 passed (lifemode_b1). `ruff check`, `ruff format --check`, `lint-imports`: clean. Content check: 0 schema errors, 0 failed gates. Frontend: `typecheck`, `tokens:check`, `api:check`, `lint`, `npm test` (843 passed). No e2e run locally (CI runs it).

**Residual risks.** Pakke A (`credit`) registers its own sections, facts and maybe actions at the same time: `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts` and the `ci-*.json` fixtures must be regenerated on merge, not hand-merged. All moped texts are drafts. 8.2's `moped_licence.yaml` tip still says fuel costs «hver måned». The bank lists two locked moped rows («fra 16 år») from month 1 for every goal.

**Merge of main (Story 7.1, the credit card).** 7.1 defined its own `OWN_ACTION_OPTIONS` in `phone/engine/options.py` (jobs and the card); the merge keeps that one and adds `MOPED_OPTION` to it, and drops this story's copy in `content_model.py`. Text kinds keep both `belongings` and `credit`. `tests/test_kernel.py`'s `take_option` member now takes a prepared consumer loan item, since both the card and the moped are refused there. `kernel_order.txt`, `state_schema.json`, `openapi.json` and `schema.d.ts` were regenerated after the merge; the `ci-*.json` views came out unchanged.
