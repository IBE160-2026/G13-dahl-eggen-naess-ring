---
title: 'Story 6.5: Pay tax on my wages'
type: 'feature'
created: '2026-12-10'
baseline_commit: '27d902811448dff11c0df7dd3f352d66189bfedf'
status: 'in-progress'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-6-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-6-3-get-a-job-and-earn-a-wage.md'
  - '{project-root}/.docs/implementation-artifacts/spec-3-2-save-in-a-bsu.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** Wages are never taxed. The `tax` slot is empty, `tax_this_year` has no provider (so the December BSU deduction is always 0 kr), `wage_after_tax` is the gross wage (so rule 16 spends a share of the gross), and neither the month summary nor the year end says anything about tax. Story 3.2's year-end BSU line also has no text for a deduction cut by the tax or rounded to 0 kr (#306) (FR-21, FR-22, FR-23, NFR-4; rules 1, 2, 3, 9, 11, 16; worked examples 1, 5, 20b and the UJ-4 trace; AD-4, AD-6, AD-9, AD-13, AD-16, AD-21; UX-DR29, UX-DR35).

**Approach:** `work` gets rule 3 in `engine/tax.py`: a `tax` month step that charges the increase in the year's tax under `system:tax`, a `TaxRecord` list in its section, the fact `tax_this_year`, `wage_after_tax` net of the month's tax, a «Hva gikk pengene til?» row and a year-end line. `money`'s year-end BSU line gets `deduction.limited` and `deduction.rounded`. Config gets the 2026 tax figures.

**Decisions (taken without a human, 2026-12-10, from the PRD, the Rule Set, the spine and the caller's brief):**
- **Rule 3, `Decimal`, one rounding:** income `I` = the wages paid in the open month's game year up to and including the month (`ledger.year_of`). Trygdeavgift = 0 when `I ≤ lower_limit`, else `min(rate × I, cap_rate × (I − lower_limit))`, the rate from `trygdeavgift_rates` for the player's age that month (`age_in_months(M) // 12`: 5.1 % at 15-16, 7.6 % from 17; rule 11 «years 1-2»). Income tax = `income_tax_rate × max(I − min(minstefradrag_rate × I, minstefradrag_max) − personfradrag, 0)`. Trinnskatt = `trinnskatt_rate × max(I − trinnskatt_threshold, 0)`. Year's tax = `round_half_up(sum)`.
- **Tax step** (`tax` slot, `work` order 10): `amount = max(year_tax − taxes already charged this year, 0)`; above 0 it is `ledger.pay(row="always", flow_class="tax", part="tax", cause="system:tax")` (AD-9: tax is an `always` row, savings cover first, then below 0) and recorded as `TaxRecord{month, amount}` in `work.taxes`. `SYSTEM_CAUSES` gets `tax`, with explain texts `system.tax` and `share.tax`.
- **Facts:** `tax_this_year` (new provider, `work`) = the sum of this game year's tax records (the step has run when December's BSU step and the year end read it). `wage_after_tax` = `max(wage − the month's tax, 0)`. Rule 8's facts stay gross.
- **Config (both configs, both fixture sets), Rule Set «Tax 2026», Skatteetaten satser 2026, `sourced`:** `trygdeavgift_rates` (list of `{from_age, rate}`: 15 → `"0.051"`, 17 → `"0.076"`), `trygdeavgift_lower_limit` 99 650, `trygdeavgift_cap_rate` `"0.25"`, `minstefradrag_rate` `"0.46"`, `minstefradrag_max` 95 700, `personfradrag` 114 540, `income_tax_rate` `"0.22"`, `trinnskatt_threshold` 226 100, `trinnskatt_rate` `"0.017"`. Checks: rates in [0, 1), amounts ≥ 0, the age table starts at 15 in order.
- **Month summary row** `work.tax` (`hub_summary`, order 5, before money's spending): in a month that charged tax, title `summary.tax` «Skatt», the amount, meta `summary.tax_meta`, key `out`.
- **Year-end line** `work.tax` (`year_end.money`, order 5, before the BSU line): `tax.year` «Skatt i år: {amount} av {wage} i lønn.» when the year paid wages and the wages are above the lower limit; `tax.none` «… {wage} … {limit} …» (wages > 0, at or under the limit); `tax.no_wage` (no wages). Live figures as placeholders, as 3.2's year-end lines (AD-13's dated exception).
- **#306:** `expected_deduction` stays one function; a new `full_deduction` gives the uncapped rounded amount. The BSU line picks, in order: `no_tax` (tax 0) → `no_deposits` → `rounded` (full deduction 0, 1-4 kr deposited) → `limited` (full deduction above the tax: «… {amount}. Fradraget kan ikke bli større enn skatten din i år, {tax}.») → `amount`. Lukker #306.
- **Texts:** T-280–T-289 reserved on #294. `money` `deduction.limited`, `deduction.rounded`; `work` `tax.year`, `tax.none`, `tax.no_wage`, `summary.tax`, `summary.tax_meta`; `explain` `system.tax`, `share.tax` (T-280–T-288). New placeholders `wage`, `limit`, `tax` in both `lists.yaml`. No new content IDs.

## Boundaries & Constraints

**Always:** `work` imports no slice; `money` reads tax only as the fact. No float; one rounding of the year's sum. Every balance change through `ledger.py`. Every registration updates `kernel_order.txt`; every figure in both configs and both fixture sets; every text in both libraries and the engine fixtures; new state fields default (old documents load).

**Never:** the frikort's 50 % withholding (rule 3: not modelled); the D1 disclosure card (FR-40's story); tax in the job view's previews (6.6's offer card, recorded in `deferred-work.md`); summer jobs, one-off shifts (6.4, 6.7); the endings (4.4); a tax chip on Hjem.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| WE 5 | 110 000 kr at 18 | 2 588 kr, all trygdeavgift, income tax 0 | — |
| WE 1 | 16 728 kr at 16 | 0 kr | — |
| WE 20b | 124 829 / 125 735 kr at 18 | 6 295 / 6 521 kr | — |
| 5.1 % years | 135 915 kr at 16 | `min(0.051 × I, 0.25 × (I − 99 650))` = 6 932 kr | — |
| Income and trinnskatt | 300 000 kr at 19 | trygd 22 800 + income tax 22 % × (300 000 − 95 700 − 114 540) + 1.7 % × 73 900 = 43 803.5, so 43 804 kr | — |
| UJ-4 W+6 | year 4 wages to month 46 = 92 970, month 47 16 903 | months 37-46 no tax; month 47 tax 2 556, `wage_after_tax` 14 347 (low spends 8 608) | — |
| Monthly increase | each month's step | the records of a year sum to the year's tax; never negative | — |
| New year | January | the year's income restarts; tax from 0 | — |
| No cash | tax above current + savings | savings cover, then current below 0 | — |
| Year end | December, wages > limit / ≤ limit / none | `tax.year` / `tax.none` / `tax.no_wage` | — |
| BSU real tax | 10 000 deposited, real tax above 1 000 kr | December pays 1 000; withdrawal claws back 1 000 | — |
| #306 limited | 27 500 deposited, tax 1 000 | `deduction.limited`, 1 000 kr | — |
| #306 rounded | 4 kr deposited, tax > 0 | `deduction.rounded`, 0 kr | — |

</intent-contract>

## Code Map

- `backend/app/features/work/engine/{section.py,income.py,facts.py,hours.py,view.py}` -- `WorkSection` (add `taxes: tuple[TaxRecord, ...] = ()`), `wage_in`, `wage_after_tax` (:48), `_text` (:168, add params), row-builder pattern `build_wage_chip` (:344).
- `backend/app/features/work/contrib.py` -- registrations; add `tax` step 10, fact `tax_this_year` (71), rows `HUB_SUMMARY` 5 and `YEAR_END_MONEY` 5.
- `backend/app/features/money/engine/bsu.py:180` `expected_deduction`; `view.py:912` `build_deduction_row` -- #306.
- `backend/app/shared/engine/ledger.py:121` `SYSTEM_CAUSES` (+`tax`); `pay(row="always")` (:418) already takes flow class `tax`; `year_of`.
- `backend/app/shared/engine/content_model.py` -- `ConfigFigures` (:302) + `_in_range`; `HourlyWageRate` (:282) as the model pattern; `MONEY_BSU_PLACEHOLDERS` (:1268), `WORK_TEXT_KEYS` (:1316), `TEXT_KIND_PLACEHOLDERS["work"]`, `TEXT_KEY_PLACEHOLDERS` (:1578 pattern).
- `backend/app/shared/engine/{view.py,selection.py,rounding.py,format.py}` -- `MonthSummaryRow`, `YearMoneyRow`, `HUB_SUMMARY`, `YEAR_END_MONEY`, `age_in_months`, `round_half_up`, `format_kroner`.
- `backend/app/shared/tests/engine_fixtures.py` (`WORK_VALUES` :764, `MONEY_TEXTS` :266, `WORK_TEXTS` :298, explain keys auto, placeholders :898), `backend/tests/content_fixtures.py` (placeholders :155).
- `content/config/{v1,test-v1}/figures.yaml`, `content/library/{v1,test-v1}/{lists.yaml,texts/T-280…T-288}`.
- `backend/tests/test_bsu.py` -- real-kernel BSU tests; `(row,) = end.money_rows` (:97) becomes two rows.
- Goldens: `backend/tests/kernel_order.txt`, `state_schema.json` (`uv run python -m tests.test_kernel`); view fixtures only if a seed view changes.

## Tasks & Acceptance

**Execution:**
- [x] `content_model.py`, `ledger.py`, configs, fixtures -- figures, `AgeRate` model, checks, `tax` cause, text keys and placeholders.
- [x] `features/work/engine/tax.py` (new), `section.py`, `facts.py`, `view.py`, `contrib.py` -- rule 3, the step, the facts, the two rows; tests in `features/work/tests/test_tax.py` for every matrix row up to «Year end».
- [x] `features/money/engine/{bsu.py,view.py}` -- `full_deduction`, the two new lines; tests in `money/tests`.
- [x] texts T-280–T-288 in both libraries; `lists.yaml` placeholders.
- [x] `backend/tests/test_bsu.py` -- real tax: December pays the real deduction, the withdrawal claws it back; the year end shows the tax line and the BSU line; goldens.
- [x] docs -- spine (AD-9 `tax` cause and step, AD-13 exception, AD-16 facts, AD-21 rows), EXPERIENCE (year end tax line, month summary tax row), epics 6.5 «As built», `deferred-work.md` (previews), `sprint-status.yaml` (`review`).

**Acceptance Criteria:**
- Given a player whose year's wages pass 99 650 kr, when the month opens, then «Hva gikk pengene til?» shows «Skatt» with the month's tax, the bank lists a «Skatt» transaction under `system:tax`, and the spending is the level's share of the wage after tax.
- Given December, when the year end shows, then it has the year's tax line before the BSU line, and continuing pays the BSU line's amount.

## Spec Change Log

- 2026-12-10, implementation. **UJ-4's spending in the whole kernel:** the matrix row's «low spends 8 608» is tested in `backend/tests/test_kernel.py` (`test_uj_4_spending_is_a_share_of_the_wage_after_tax_in_the_whole_kernel`), not in `work/tests/test_tax.py`. Why: spending is `money`'s step, and a slice's tests can't import another slice (AD-21); `test_tax.py` checks the tax, the record and `wage_after_tax` (14 347 kr) for the same row.
- 2026-12-10, implementation. **No figure written into the no-tax texts:** `tax.none` reads «Ingen skatt i år: du tjente {wage}, og lønn opp til {limit} i året er skattefri.» and `tax.no_wage` «Ingen skatt i år: du har ikke hatt lønn.», not «Skatt i år: 0 kr …». Why: a game text never writes a figure itself (AD-13: figures are the engine's); «Ingen skatt» says the same as EXPERIENCE's «0 kr with why». Drafts for the group, like the other texts.
- 2026-12-10, implementation. **Every December now has a money line:** the tax line shows for every year end, so the seed users with no wage show `tax.no_wage`. The view fixtures `ci-aarsslutt.json` and `ci-siste.json` were regenerated, and `tests/test_year_end.py` and the frontend's `YearEndScreen.test.tsx` (which asserted no money line) now expect the tax line, before the BSU line. No frontend code changed: `YearEndScreen` already renders `money_rows` in order.
- 2026-12-10, implementation. **`money` reads the fact through one helper:** `bsu.tax_fact(facts)` gives `tax_this_year` (0 when it isn't an int) to `expected_deduction` and the year-end line, so the line's choice and the amount read the same value. `full_deduction(state, config)` is the uncapped rounded amount, as the Decisions say.

## Review Triage Log

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports` -- clean
- `cd backend && uv run pytest app/features/work app/features/money app/shared -n auto` -- pass
- `cd backend && uv run pytest tests/test_bsu.py tests/test_kernel.py tests/test_content_check.py tests/test_content_loader.py` -- pass (DB-backed ones against a scratch database, dropped after)
- `cd backend && uv run python -m app.cli content check` -- 0 errors
