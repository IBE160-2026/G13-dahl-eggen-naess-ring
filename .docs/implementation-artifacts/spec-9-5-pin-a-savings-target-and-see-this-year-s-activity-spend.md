---
title: "Story 9.5: Pin a savings target and see this year's activity spend"
type: 'feature'
created: '2026-12-11'
status: 'in-progress'
baseline_revision: '5d930f1e66ac21acbf251ea22642c1e1e93240c1'
route: 'dispatch'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-9-context.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** FR-57's savings target and activity spend are missing. A player can't pin something to save towards, and the bank doesn't show what activities have cost this year. The savings target's bank messages (FR-55, the thresholds Story 5.2 left for 9.5) don't exist either.

**Approach:** `explain` gets a small state section (the pinned target and the last cleared note), the action `pin_savings_target{target}`, an after-action hook that clears a target the action just took, a bank-message proposer for the target's 25/50/75/100 % thresholds, and two view fields: the savings target panel and «Aktiviteter i år». `work` provides this year's applied activity cost by kind as a fact. The bank shows both in one `explain` panel after «Hva kommer neste måned», before the life goal. Cites FR-57, FR-55, FR-18, FR-49, FR-45, FR-48, NFR-4, NFR-7, NFR-8, AD-4, AD-8, AD-9, AD-13, AD-16, AD-18, AD-21, UX-DR23, worked example 25, #123.

Decisions (2026-12-11, made by the unattended loop):
- **Targets:** the player's goal's FR-18 rows with a price (`unlock_rows`, so goals 1 and 2 never see the experience), in table order. The moped row has no price and two prices under rule 14, so it gives two targets, `moped_used` then `moped_new`, priced from `price_moped_used` / `price_moped_new`. The other keys are the option names (`moped_licence`, `car_licence`, `experience`). An unopened target can be pinned and shows «Kan kjøpes fra <måned>.». A taken or closed one can't be pinned (`invalid_option`).
- **Option status without a phone fact:** facts take only the state, and «taken» needs the library item. So `taken_before` and the held check move from `phone/engine/options.py` to a new `shared/engine/open_options.py` (`option_taken`), which phone and explain both call. «Closed» and «opened» come from `shared/engine/unlocks.py`. This replaces the story's «open-option status from `phone`» fact.
- **Cleared:** the after-action hook (order 20, after credit's 10) clears a target taken by any slice action (`take_option`, `buy_moped`, `take_gift_moped`) and stores the note. The car-licence gift (a `belongings` month step) and closing (the month passes) are not actions, so no hook sees them, and `kernel.py` may not change. Every reader therefore derives it too: a stored target whose status is now taken or closed reads as cleared with the same note. The note stays until the player pins again. Gift and purchase share one note («Du har <navn> nå, så sparemålet er fjernet.»). The only one-at-a-time target, the moped, is always taken through an action, so a sold moped never brings an old target back.
- **Progress:** `min(max(current + savings, 0), price)` against the price. The percentage has one decimal, rounded half up (worked example 25: 79.75… → «79,8 %»), and never shows 100,0 % before the price is reached (capped at 99,9). The bank reads the after-the-plan copy. When the plan changes the sum, it shows «Etter planlagte aktiviteter», «Før planen: <percent>.» and a row «Planlagte aktiviteter» with the amount.
- **Thresholds:** an arrival type `savings_target{threshold}` (M-170–M-173, placeholders `{target}` and `{amount}`). The proposer (message order 21, after phone's bank at 20) proposes the highest threshold passed on the clamped sum, `sum × 100 ≥ t × price`, measured on the stored state at the selection step (after interest). It proposes it only when it is above the highest one already arrived or carried for the same target key (`params.key`). It uses group `savings_target` and rank = threshold. Climbing back from below 0 sends 25 % once. Re-pinning the same key never resends. With the cap at 3, the three possible bank messages always fit, so none is carried across a target change.
- **Activity spend:** the fact `activity_spend_this_year` (work, order 140) sums `AppliedActivity.cost > 0` of the open month's game year, by the choice record's `activity_kind`. The view lists kinds in `lists.yaml` order, then «Sum i år». It reads the stored state (applied only, never planned).
- **IDs:** T-800–T-816 of T-800–T-819, M-170–M-173 of M-170–M-179. Facts: order 140 only. Section `explain` at order 80.

## Boundaries & Constraints

**Always:**
- Every figure and game text comes from the engine (NFR-4, AD-13). Kroner go through `format_kroner`. Each text that names an amount has it as a view field, except the message's `{amount}` (FR-55, like M-007).
- Pinning moves no money, records no choice and appends no result. It is refused with `wrong_step` during the setup, and with `invalid_option` for an unknown, taken or closed target.
- `explain` imports only itself and `app.shared`. The fact lives in `work`.
- `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts` and the view fixtures are regenerated, never edited by hand.
- Bank.tsx gets only one import line and one JSX line.

**Never:**
- Don't touch `kernel.py`, `belongings/`, `cli.py`, `shared/content/` (except `check.py`'s message rule), year 1-3 content, or shared e2e files.
- No new figure or migration. No change to `selection.py`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Pin unopened | Month 20, `car_licence` | Target set; panel «Sparemål: Billappen», price 32 500 kr, «Kan kjøpes fra januar 2029.»-style line; ledger, choices and results unchanged | N/A |
| Example 25 | current 2 364, savings 23 556, price 32 500 | «79,8 %»; tenths 798 | N/A |
| Negative | current −3 000, savings 1 000 | 0 tenths, «0 %», no message | N/A |
| Climb back | 25 % never sent, below 0, then sum ≥ 8 125 at an opening | M-170 once; the next opening with ≥ 25 % sends nothing | N/A |
| Several passed | First opening at 80 % | Only M-172 (75 %) | N/A |
| Re-pin | 50 % sent for `moped_licence`, pin another, pin it back | No 25/50 % again | N/A |
| Taken | `take_option car_licence` while pinned | Hook clears it, note shown, no more target messages | N/A |
| Gift / closed | Car licence gift at month 37, or experience after month 56 | Reads as cleared with the note; proposer silent | N/A |
| Goal 1 | `pin_savings_target{target: experience}` | — | `invalid_option` |
| Setup | Pin before the gift choice | — | `wrong_step` |
| Activity spend | Example 25: 750 concerts + 169 friends applied in November | Konserter 750 kr, Venner 169 kr, Sum i år 919 kr; January of the next year: empty | N/A |

</intent-contract>

## Code Map

- `backend/app/shared/engine/kernel.py` -- READ ONLY. `add_state_section`, `add_action`, `add_after_action(order, hook)`, `add_selection_proposer(MESSAGE, …)`, `add_fact`.
- `backend/app/shared/engine/pipeline.py:305` -- the after-action hooks run with a fresh context, stop when the life isn't active, and are checked against the owner's section.
- `backend/app/features/phone/engine/options.py` -- `taken_before`, `_held` and `option_state`. The first two move to shared, and `option_state` calls `option_taken`.
- `backend/app/features/phone/engine/messages.py` -- `propose_bank_messages`, the goal 1 threshold pattern (group/rank, `_held`).
- `backend/app/shared/engine/selection.py:186-218,333-377,455-505` -- `MessageCandidate`, `ArrivedMessage.params`, `message_eligible` (a bank message is always eligible), the bank fill.
- `backend/app/shared/engine/content_model.py:1563-1720` -- `GOAL_THRESHOLDS`, the `Arrival` union, `ARRIVAL_PLACEHOLDERS`. Around 2410-2430 and 2600-2830 are the explain text keys and placeholders.
- `backend/app/shared/content/check.py:946` -- `message_errors`: add exactly one `savings_target` message per threshold.
- `backend/app/shared/engine/unlocks.py` -- `unlock_rows`, `row_for`, `opens_at`, `has_opened`, `has_closed`.
- `backend/app/shared/engine/ledger.py:677,839` -- `money_for_choices` and `year_of`.
- `backend/app/features/money/engine/view.py:780-822` -- the life goal's after-plan pattern (`after` and `before`).
- `backend/app/features/work/engine/section.py:136,183` -- `AppliedActivity.cost/choice_seq` and `MonthPlan.applied`. `work/contrib.py` has the facts at 65-72.
- `backend/app/features/explain/engine/view.py:154,375` -- `ExplainPart` and `build_explain`. `explain/contrib.py` holds the registrations.
- `content/library/{v1,test-v1}/lists.yaml:172` -- `activity_kinds` with their names.
- `backend/tests/test_kernel.py:190-240,436` -- `HANDLER_ACTIONS` and `PREPARED_STATE`. `backend/tests/test_game_api.py:1966` -- `VALID_ACTIONS`.
- `frontend/src/app/(start)/penger/Bank.tsx:475-477` -- insert after `UpcomingCosts`. `penger/LifeGoal.tsx` -- its progress bar moves to `shared/ui/Progress` (rule of two).
- `frontend/src/features/explain/UpcomingCosts.tsx` and `shared/ui/ClosedRow`, `shared/ui/Sheet`, `shared/ui/OptionRadio` -- the patterns to reuse. `features/credit/FamilyLoanPanel.tsx` -- a self-contained panel that sends an action.
- `frontend/e2e/krise.spec.ts` -- the API-driven e2e pattern.

## Tasks & Acceptance

**Execution:**
- `backend/app/shared/engine/open_options.py` (new) -- `taken_before(state, option)` and `option_taken(state, item, facts)` (spent `once`/`one_card`, or held flag set). Update `phone/engine/options.py` to use them.
- `backend/app/shared/engine/facts.py` -- declare `activity_spend_this_year: tuple[tuple[str, int], ...] = ()`.
- `backend/app/features/work/engine/facts.py` and `work/contrib.py` -- provide it at order 140.
- `backend/app/shared/engine/content_model.py` -- `SavingsTargetArrival`, its placeholders `{target, amount}`, the explain keys `target.*` / `activities.*` with their placeholders.
- `backend/app/shared/content/check.py` -- the message rule for `savings_target`.
- `backend/app/features/explain/engine/savings_target.py` (new) -- the section, the catalogue, status, progress, the pin action and handler, the hook, the proposer and the panel view.
- `backend/app/features/explain/engine/activity_spend.py` (new) -- the «Aktiviteter i år» view.
- `backend/app/features/explain/engine/view.py` and `contrib.py` -- the `savings_target` and `activity_spend` fields, and the registrations.
- `content/library/{v1,test-v1}/texts/T-800…T-816.yaml`, `messages/M-170…M-173.yaml` -- drafts.
- `backend/app/features/explain/tests/test_savings_target.py` (new) -- every matrix row. Update `test_kernel.py`, `test_game_api.py`, `test_messages.py`/content-check counts if they count, and regenerate goldens.
- `frontend/src/shared/ui/Progress/` (new) used by `LifeGoal.tsx`. `frontend/src/features/explain/SavingsPanel.tsx` (+css, test) for the target card, «Bytt sparemål» sheet (OptionRadio list, «Velg» sends `pin_savings_target`, focus back to the panel heading, announced), and the «Aktiviteter i år» ClosedRow. `Bank.tsx` gets one import line and one JSX line.
- `frontend/e2e/sparemaal.spec.ts` (new) -- pin from the bank, the progress bar, and «Aktiviteter i år», with axe at the four widths.
- Docs -- epics.md 9.5 «As built» note. EXPERIENCE.md savings-target row note (the cleared note persists, the panel placement). epic-9-context.md is regenerated.

**Acceptance Criteria:**
- Given a pinned target, when the bank opens before continuing with a plan that costs money, then progress is the after-plan figure marked «Etter planlagte aktiviteter» with the figure before the plan.
- Given goal 1 or 2, when the sheet opens, then the experience isn't listed.
- Given any slice action, when the hook runs, then only the `explain` section changes.

## Spec Change Log

- 2026-12-11 (implementation): a closed target gets its own note, T-812 «{target} kan ikke kjøpes lenger, så sparemålet er fjernet.», since «Du har <navn> nå» would be untrue for it. Gift and purchase still share T-811. The taken note names the item, not the target, so a moped pinned as new and bought used reads «Du har Egen moped nå, …». Why: the text must be true. epics.md and EXPERIENCE.md say so.
- 2026-12-11 (implementation): `lists.yaml` (v1, test-v1) lists the new placeholder `target`, since the content check requires every placeholder to be listed. That is content, not code in `shared/content/`.
- 2026-12-11 (implementation): `tests/test_content_loader.py` counts the four new messages and the check's four new «needs exactly one message» errors. `BankStatus.test.tsx` puts «Aktiviteter i år» between «Hva kommer neste måned» and the life goal. `backend/tests/test_savings_target.py` (new) runs the pin, the bank message and the hook through the real kernel on v1.

## Review Triage Log

## Design Notes

Status is derived in one function, so the hook, the proposer and the view never disagree:

```python
def target_status(state, config, facts, target, month) -> Literal["taken", "closed", "locked", "open"]:
    if option_taken(state, target.item, facts): return "taken"
    if has_closed(target.row, month): return "closed"
    return "open" if has_opened(target.row, month) else "locked"
```

Moped prices are read from config's figures in explain (`belongings` may not change in Pakke C, so `moped_price` can't move to shared). That is a two-line rule-14 lookup, noted as a debt.

## Verification

**Commands:**
- `cd backend && uv run python -m tests.test_kernel` -- the goldens regenerate.
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:55432/lifemode uv run pytest app/features/explain app/features/phone app/features/work tests/test_kernel.py tests/test_game_api.py tests/test_content_check.py tests/test_messages.py -n auto` -- expected: green.
- `uv run ruff check . && uv run ruff format --check . && uv run lint-imports && uv run python -m app.cli content check` -- expected: exit 0.
- `cd frontend && npm run typecheck && npm run lint && npm test` -- expected: green.
