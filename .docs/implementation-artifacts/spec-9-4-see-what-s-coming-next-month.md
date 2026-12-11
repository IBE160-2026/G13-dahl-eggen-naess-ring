---
title: "Story 9.4: See what's coming next month"
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_revision: 'ec4b73445b75e61483e6470026e7761d6cd56a08'
route: 'dispatch'
baseline_commit: 'ec4b73445b75e61483e6470026e7761d6cd56a08'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/.docs/implementation-artifacts/epic-9-context.md'
warnings: ['oversized']
deferred:
  - summary: >-
      The card's current balance, its next-month bill and interest, and the loan, payment-plan and family-loan instalments aren't listed, because credit registers no upcoming-cost provider yet.
    evidence: |-
      The intent forbids touching features/credit/ in 9.4. Stories 7.1, 7.2 and 7.6 already built the card. COMPARED in backend/tests/test_upcoming.py can't detect a missing credit row. It is noted in epics.md and deferred-work.md for Pakke A (orders 50-59).
    location: >-
      backend/app/features/credit/contrib.py
    severity: medium
---

<intent-contract>

## Intent

**Problem:** FR-57's upcoming costs are Core: the bank is the only place a player can see a cost before it comes, and today it shows nothing about next month. The spine names an «Upcoming costs» extension point, but the kernel doesn't have it yet.

**Approach:** The kernel gets the extension point `add_upcoming_costs(order, provide)`. Here `provide(state, ctx) → [UpcomingCost]` never draws and never writes. The pipeline runs the providers once per view, and `explain` builds the list from them. `money`, `work` and `belongings` register providers. The bank (`/penger`) gets a closed row, «Hva kommer neste måned», right after the card panel. Cites FR-57, FR-49, FR-23, FR-24, FR-36, NFR-4, NFR-8, AD-4, AD-9, AD-13, AD-18, AD-21 and UX-DR23.

Decisions (2026-12-11, made by the unattended loop):
- **What a provider lists:** what the open phase of M+1 will charge, from the stored state of M, with no new choices.
  - `work` (order 10): next month's tax. It is computed by running work's own `apply_income` and `apply_tax` for M+1 on a copy of the state, so the listed amount is the amount charged. It is labelled `work` `summary.tax`. Tax is the only thing `work` charges.
  - `money` (order 20): the mobile and the ticket from 18.
  - `belongings` (order 30): the moped's insurance, plus fuel in a fuel month.
  - `money` (order 40): each everyday cost `charged_in` M+1, named by its event's title.
  - Orders 50-59 are left for `credit`.
- **Not listed:**
  - Spending (FR-23 keeps it apart from fixed and everyday costs, and it is a share of next month's wage capped at the account, so it isn't known). A note says it comes on top while there is a wage.
  - The unexpected expense (FR-24: it is meant to surprise). The "listed equals charged" test leaves out `out/unexpected`. This settles the 3.5 deferred item.
  - Planned activities. They are charged when the open month closes and are already shown as «Etter planlagte aktiviteter».
- **The card:** `UpcomingCost.balance=True` marks a row shown as a debt's current balance (FR-57). It is left out of the total and out of the test. `credit` (7.x) must register these providers: the card's current balance (`balance=True`), and the consumer-loan, payment-plan and family-loan instalments as charges. Each instalment provider also adds its (flow class, part) to the test's compared pairs.
- **Text IDs:** T-680-T-685 of the reserved T-680-T-689 (#294). No content IDs were used. T-686-T-689 stay unused.
- **Rule of two:** the closed row from Hjem's «Hva gikk pengene til?» moves to `shared/ui/ClosedRow/`, and both screens use it.

## Boundaries & Constraints

**Always:**
- Every amount and text comes from the engine (NFR-4, AD-13). The amount sits beside the text and is never a placeholder in it. Kroner go through `format_signed_kroner`.
- A provider reads only its own section, facts and content. It runs with `PLAN_SEED` draws, which it never uses.
- In month 60, when the life isn't active, or with no playthrough, no provider runs and the list is empty (FR-49).
- `explain` imports only itself and `app.shared`. Each provider lives in its own slice's `engine/upcoming.py`.
- `kernel_order.txt` lists every registration.

**Never:**
- Don't touch `features/credit/`, `shared/engine/ledger.py`, or any `work` file other than the new `work/engine/upcoming.py` and its registration in `work/contrib.py`.
- No new state field, action, figure or migration. No changes to shared e2e files.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Before 18, no costs | Month 5, no job, no cost | Empty list with `upcoming.empty` | N/A |
| From 18 | Month 36 → 37, mobile and ticket | Mobilabonnement −249 kr, Månedskort −238 kr (v1 figures), total | N/A |
| Moped owned | Moped bought in M | No ticket. Mopedforsikring, plus fuel in a fuel month, then continue charges the same | N/A |
| Cost stops | `stop_cost` in M | The cost isn't listed for M+1 | N/A |
| New cost | Option in M starts a cost from M+1 | Listed under its event title | N/A |
| Wage | Job running in M+1 | Skatt with the amount M+1 will charge, and the spending note | N/A |
| Month 60 | Open month 60 | Empty list with `upcoming.last_month`, and no note | N/A |
| Seeded runs | Every catalogue run on test-v1 | In every month M < 60, the listed charges as a multiset of (flow class, part, cause, amount) equal M+1's `out/costs` and `tax/tax` entries | N/A |

</intent-contract>

## Code Map

- `backend/app/shared/engine/kernel.py` -- `UpcomingCostProvider` dataclass, `Kernel.upcoming_providers`, `KernelBuilder.add_upcoming_costs` (unique `order`, slice owner), `order_lines` adds `upcoming_costs order=… owner=… <qualname>` after the selection proposers.
- `backend/app/shared/engine/upcoming.py` (new) -- the `UpcomingCost` model (`key, text, amount>0, cause, flow_class, part, balance=False`). It sits in shared because four slices and the kernel use it.
- `backend/app/shared/engine/pipeline.py` -- `upcoming_costs(state, content, kernel)`: `_context(state, content, PLAN_SEED, kernel)`, each provider in order, `()` unless the status is `active` and the month < `LAST_MONTH`.
- `backend/app/shared/engine/context.py` -- `ViewContext.upcoming_costs: tuple[UpcomingCost, ...] = ()`.
- `backend/app/shared/engine/view.py` `view()` -- sets it, lazily importing `pipeline` as `apply_plan` does.
- `backend/app/features/explain/engine/upcoming.py` (new) and `view.py` -- `ExplainUpcoming{rows:[UpcomingRow{key,text,amount(signed),amount_text,balance}], total, total_text, total_label, note, empty}`, carried as `ExplainPart.upcoming`.
- `backend/app/features/money/engine/upcoming.py` (new) -- reuses `pays_own_bills`, `own_bills_due`, `everyday_costs`, `charged_in` and the view's `_cost_title` / `entry.*` texts. Register both providers in `money/contrib.py`.
- `backend/app/features/belongings/engine/upcoming.py` (new) -- `owned_moped`, `monthly_insurance`, `monthly_fuel`, with the `got_month` rule from `apply_moped_costs`.
- `backend/app/features/work/engine/upcoming.py` (new) -- `apply_income` then `apply_tax` for M+1 on the copy, then `tax_in`.
- `backend/app/shared/engine/content_model.py` -- new required keys: explain `upcoming.*`, belongings `upcoming.moped_*`.
- `content/library/{v1,test-v1}/texts/T-680…T-685.yaml` -- the texts.
- `frontend/src/shared/ui/ClosedRow/` (new), `src/app/(start)/hjem/MonthSummary.tsx` and `Hub.module.css` -- the shared closed row.
- `frontend/src/features/explain/UpcomingCosts.tsx` (new) and `src/app/(start)/penger/Bank.tsx` -- the panel after `CardPanel`.

## Tasks & Acceptance

**Execution:**
- `shared/engine/{upcoming,kernel,context,view,pipeline}.py` -- add the point and the runner -- the kernel owns the extension point (AD-21).
- `features/{work,money,belongings}/engine/upcoming.py` and `contrib.py` -- the providers and their registrations.
- `features/explain/engine/{upcoming,view}.py` -- build `ExplainPart.upcoming`.
- `content_model.py` and the texts in both libraries -- the T-680-T-685 texts.
- `backend/tests/test_upcoming.py` -- the seeded-runs equality, the v1 moped and from-18 rows, month 60, and the order and duplicate refusal. Also update `kernel_order.txt`, `openapi.json`, `schema.d.ts` and the view fixtures.
- Frontend -- `ClosedRow`, `UpcomingCosts` with its Vitest test, and the Bank insertion.
- Docs -- spine row as built, epics.md note naming credit's providers, EXPERIENCE «What comes next» as built, deferred-work entries (3.5 resolved, the 8.3 FR-57 half resolved), and sprint-status 9.4 set to `review`.

**Acceptance Criteria:**
- Given the bank, when I open «Hva kommer neste måned», then it lists next month's known fixed and everyday costs (and the tax) as engine rows with signed amounts and a total, and it is empty in month 60.
- Given any seeded run, when month M continues, then the charges listed in M equal M+1's charged `out/costs` and `tax/tax` entries.
- Given the closed row, when I toggle it, then `aria-expanded` changes and focus stays on the button.

## Spec Change Log

## Review Triage Log

### 2026-12-11 — Review pass
- verdicts: 25 findings — high 0, medium 4, low 13, false 6, maybe-false 0 (the intent audit's 7 descriptive divergences are counted as findings)
- findings:
  - `[low]` `[patch]` Blind: the spine's Upcoming-costs row still says (8.3) that the moped costs are not listed — that sentence now ends with «the listing half is superseded by Story 9.4 below».
  - `[medium]` `[defer]` Blind: the card is built (7.1/7.2/7.6), but there is no card balance row, bill or interest in the list — the intent forbids touching credit/ and only asks for a note. This is deferred in the frontmatter and in deferred-work.md, and the epics.md note names the providers.
  - `[low]` `[patch]` Blind: `UpcomingCost` requires amount > 0, so a balance row can't show 0 kr owed — a validator now requires > 0 for charges and ≥ 0 for balance rows.
  - `[low]` `[patch]` Blind: key uniqueness is claimed but not checked, and the docstring example «money.mobile» is wrong — the docstring now reads «money.cost_mobile». The uniqueness part is false: an option has at most one `monthly_cost` (shared/engine/costs.py), so a `choice:<seq>` key can't repeat.
  - `[low]` `[reject]` Blind: the note «Hverdagsforbruket kommer i tillegg» under «Ingen kjente kostnader» contradicts itself — rejected: it says spending comes on top of no known costs, which is true and useful, not a contradiction.
  - `[low]` `[patch]` Blind (and the impeccable critique): the total and balance lines carry the red money-out key — the total now has a hidden key and the balance rows the muted `move` key, and the test checks the order of the keys.
  - `[false]` `[reject]` Blind: the diff leaves out generated files — they were left out of the review diff on purpose (openapi.json, schema.d.ts, fixtures), are regenerated in the worktree, and test_seed and api:check pass.
  - `[medium]` `[patch]` Blind (grouped with VG1): there was no test for the parents' share of the insurance — a test with the share draw set to yes was added, asserting the reduced amount and that listed equals charged.
  - `[low]` `[reject]` Blind: no tests for a moped sold, a job quit, or the list during setup — rejected as low. A sale and a quit flow through `owns_moped` / `has_job`, which are already tested, and each would need its own new test.
  - `[low]` `[reject]` Blind: the seeded runs don't go through view(), and the moped test hardcodes −250 — rejected as low: build_upcoming runs through view() in the from-18 and moped tests, and test_moped hardcodes the same figure.
  - `[low]` `[patch]` Blind (grouped with Edge 2): an ended life shows «Ingen kjente kostnader neste måned.» — a life that isn't active now shows `upcoming.last_month`, and the test covers it.
  - `[low]` `[reject]` Blind: placement after the card panel is untested — rejected as low: the order is fixed in Bank.tsx, and adding a test with a card fixture is new scaffolding.
  - `[false]` `[reject]` Edge: duplicate keys could collide as React keys — an option has at most one `monthly_cost`, so `money.cost.choice:N` is unique.
  - `[low]` `[patch]` Edge: an ended life gets a misleading empty line — grouped with Blind's ended-life finding and fixed with it.
  - `[low]` `[reject]` Edge: a card-payable everyday cost is shown as an account charge — rejected: it is still a cost next month (booked `out/costs` with source card), and how the card pays it belongs to credit.
  - `[medium]` `[defer]` Edge: there is no card balance row and card interest and the bill go unlisted — grouped with Blind's card finding and deferred.
  - `[medium]` `[patch]` VG1: the parents' insurance share is never checked — the test was added (see the Blind row above).
  - `[medium]` `[patch]` VG2: the balance rows' rule (shown last, left out of the total) has no backend test — `test_a_balance_row_comes_after_the_charges_and_is_out_of_the_total` was added.
  - `[low]` `[patch]` VG3: the note's «life is active» condition is never checked — the ended-life test now takes a job and asserts `note is None`.
  - `[low]` `[defer]` Intent: the AC's credit half is covered only by docs and an unused `balance` slot — grouped with the card defer.
  - `[low]` `[defer]` Intent: COMPARED can't detect missing credit rows — grouped with the card defer, and the epics.md note says to extend COMPARED.
  - `[low]` `[reject]` Intent: Bank placement with a card is untested — the same as Blind's placement finding, rejected.
  - `[false]` `[reject]` Intent: month 60 is reached by editing state, not by playing — the ci-siste and ci-ferdig fixtures were dumped from played lives and carry T-683, and test_seed checks them.
  - `[false]` `[reject]` Intent: the moped is tested only on hand-edited states — the state is hand-edited only to grant the licence and money, then `buy_moped` and continue run through the real kernel, as in test_moped.py.
  - `[false]` `[reject]` Intent: FR-57 does not name tax — the intent asks for a work provider, tax is the only thing work charges, and the choice is recorded in the spec.
  - `[false]` `[reject]` Intent: the Hjem refactor has no test — MonthSummary.test.tsx covers the moved closed row and passes.

## Design Notes

The providers read the stored state, not `after_plan`. The plan applies only activities, which change no fixed cost, tax or wage. The card balance row's figure belongs to credit. The explain part shows `balance` rows after the charges and leaves them out of the total, so 7.x adds no frontend change.

Implementation notes:
- Work only in the worktree `/Users/saranaess/Documents/IBE160/G13-dahl-eggen-naess-ring/.claude/worktrees/story-9.4`, using absolute paths, and `cd` into it in every shell call. Don't commit.
- Generated files are regenerated, never edited by hand.
  - `kernel_order.txt` and `state_schema.json`: `uv run python -m tests.test_kernel` (in `backend/`).
  - `openapi.json`: `APP_ENV=ci DATABASE_URL=… uv run python -m app.cli openapi --output ../openapi.json`.
  - `schema.d.ts`: `npm run api:types`.
  - View fixtures: README «Tester og sjekker», against a scratch database.
- UI work: load the `impeccable` skill, follow DESIGN.md «Month summary» / «Why» and EXPERIENCE «What comes next», mobile-first.
- Bank text changes: check `frontend/e2e` (e.g. `penger.spec.ts`) for expectations that would break.
- No `figures.yaml` change is expected. The content check (`app.cli content check`) must exit 0.

## Verification

**Commands:**
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode_b2 uv run pytest tests/test_upcoming.py tests/test_kernel.py tests/test_explain.py tests/test_moped.py tests/test_costs.py tests/test_content_check.py tests/test_seed.py tests/test_openapi.py app/features -n auto --dist load` -- expected: green
- `uv run ruff check . && uv run ruff format --check . && uv run lint-imports && uv run python -m app.cli content check` -- expected: exit 0
- `cd frontend && npm run typecheck && npm run tokens:check && npm run api:check && npm test` -- expected: green

## Auto Run Result

Status: done

**Summary:**
- The kernel got the extension point for upcoming costs (`add_upcoming_costs`, `UpcomingCost`, `pipeline.upcoming_costs`, `ViewContext.upcoming_costs`).
- `work` registers next month's tax (10), `money` the bills from 18 (20) and the everyday costs (40), and `belongings` the moped's insurance and fuel (30).
- `explain` builds `ExplainPart.upcoming`.
- The bank shows «Hva kommer neste måned» right after the card panel, as a closed row moved to `shared/ui/ClosedRow` (rule of two, from Hjem's «Hva gikk pengene til?»).
- It is empty in month 60 and for a life that isn't active.
- Texts T-680–T-685 are in v1 and test-v1. T-686–T-689 are unused and no content IDs were used.

**Files:**
- `backend/app/shared/engine/{upcoming(new),kernel,pipeline,context,view,content_model}.py`: the extension point, the runner and the text keys.
- `backend/app/features/{work,money,belongings}/engine/upcoming.py` (new) and their `contrib.py` files: the providers.
- `money/engine/view.py`: `_cost_title` is now the public `cost_title`.
- `backend/app/features/explain/engine/{upcoming(new),view}.py`: the view part.
- `backend/tests/test_upcoming.py` (new), with `kernel_order.txt` and `test_kernel.py` updated and `engine_fixtures.py` texts added.
- `content/library/{v1,test-v1}/texts/T-680…T-685.yaml`.
- `openapi.json`, `schema.d.ts` and the `ci-*.json` view fixtures, regenerated.
- `frontend/src/shared/ui/ClosedRow/` (new), `features/explain/UpcomingCosts.{tsx,module.css,test.tsx}` (new), and `Bank.tsx`, `MonthSummary.tsx`, `Hub.module.css` and `BankStatus.test.tsx` updated.
- Docs: the spine row, the epics.md note naming credit's providers, EXPERIENCE «What comes next», `deferred-work.md`, and sprint-status 9.4 set to `review`.

**Review:**
- 25 findings.
- Patched: 2 medium (VG1/Blind parents' share test, VG2 balance test) and 6 low entries (spine, balance amount, docstring, keys, ended-life text, note test).
- Deferred: 1 medium entry (credit providers).
- Rejected: 5 low and 6 false findings, each with its reason in the triage log.

**Follow-up review:** recommended (true), because two medium entries were patched. The named risk: the balance-row contract (credit's card, `balance=True`, amount ≥ 0, out of the total) is tested only with a hand-built `ViewContext`, and no real provider has used it yet. It should be reviewed when Epic 7 registers the card.

**Verification:**
- The spec's pytest set: 1 483 passed.
- ruff check, ruff format --check, lint-imports (5 kept) and `app.cli content check`: all exit 0.
- Frontend typecheck, tokens:check, api:check, lint and npm test: 961 passed.
- E2e was not run locally.

**Residual risks:**
- The texts are drafts.
- The spending note follows `has_job`, so it is missed for a summer job or one-off shifts alone (in deferred-work).
- The UI was not seen in a browser; the row uses the existing closed-row styles.


**After merging main (Story 7.4, 2026-12-11):** `Bank.tsx` now has 7.4's `FamilyLoanPanel` after `CardPanel`. «Hva kommer neste måned» sits after both credit panels, which keeps credit together and still puts the panel after the card panel. Bank.tsx's comment and EXPERIENCE say so.
- The spine conflict was resolved by keeping both sides.
- `kernel_order.txt`, `openapi.json`, `schema.d.ts` and the view fixtures were regenerated, and nothing changed.
- 7.4's family-loan instalments aren't listed yet. They are part of the deferred credit providers.
- Verification after the merge passed: the pytest set plus `test_seeded_runs` (1 554 passed), ruff, lint-imports, content check and the frontend checks (973 passed).
- The matrix's «Mobilabonnement −249 kr (v1 figures)» is a typo in the frozen block. v1's `cost_mobile` is 299 kr, and the tests read it from config.

**After /code-review on PR #421 (2026-12-11):** fixed points 1, 2, 3 and 5. Point 4, credit's providers, is Pakke A's, and the coordinator opens an issue for it.
1. **A life ended early** shows its own line, `upcoming.ended`: T-686, «Livet er avsluttet, så det kommer ingen flere kostnader.». «Dette er siste måned» is now only for month 60 or a completed life.
2. **The spending note** follows next month's wage instead of `has_job`.
   - `work`'s provider also returns `UpcomingWage` (`shared/engine/upcoming.py`, no cost). It holds M+1's wage after tax, taken from work's own income and tax steps, so a summer job and one-off shifts paid after a quit count too.
   - The seeded-runs test checks it against M+1's `wage_after_tax` in every month.
   - This resolves the deferred item about the summer job and one-off shifts.
3. **The note** shows only when there are rows, so it never sits under the empty line.
4. **Balance rows** show what is owed with no sign: «0 kr», «1 200 kr».

Text IDs used are now T-680–T-686, and T-687–T-689 are unused.
