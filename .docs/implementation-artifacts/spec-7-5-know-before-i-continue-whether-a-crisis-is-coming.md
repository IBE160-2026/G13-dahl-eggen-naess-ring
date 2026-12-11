---
title: 'Story 7.5: Know before I continue whether a crisis is coming'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_revision: '3d6a3e148d28f168299f3a889eba516d306b3af0'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/.docs/implementation-artifacts/epic-7-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-7-6-get-a-card-warning.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** Rule 8 only knows `below_zero`: the card and debt triggers are always false, nothing schedules a crisis month or its cooldown, the opening recheck does nothing, and the player can't see before continuing that a crisis is coming (FR-32a, FR-49, FR-41; rule 8; worked examples 9, 10, 11; F4; NFR-2, NFR-7, NFR-8; AD-4, AD-6, AD-9, AD-13, AD-16, AD-21; UX-DR26).

**Approach:** `triggers.py` evaluates all three triggers from facts and config, keeps the last crisis month and the last skipped one in the kernel section `triggers`, and answers one `crisis_check` (true triggers after the plan, the first month a crisis can start, the month-60 loss overlap). `credit` provides the fact `net_debt_excl_family`, runs the opening recheck in `crisis_recheck`, and builds the view part `crisis` (the bank's band and the skipped note). The kernel's `view()` computes the check once on the after-the-plan copy and picks `continue_warning` by a precedence table. Hjem repeats the band and opens a confirm sheet; the bank shows the band on top.

**Decisions (taken without a human, 2026-12-11, from the story, PRD, Rule Set, spine, UX and the caller's brief):**
- **Text ids:** T-720–T-739 (reserved on #294, used T-720–T-738; T-737/T-738 added after the review of #430). New text kind `crisis` (both libraries), so 7.3's `credit` keys don't collide. No other content id is used.
- **Triggers (rule 8):** `missed_minimum` = fact `card_minimum_missed_months` ≥ 2 (the fact is 0 once nothing is overdue). `debt` = fact `net_debt_excl_family` > max(`debt_and_loan_multiplier` × fact `average_wage_3m`, `crisis_debt_floor`), compared exactly (Fraction). Before 18 both are naturally false (no card, no bank loan; family loans excluded).
- **Net debt (`credit`, fact order 120):** ledger card + (consumer loans + payment plans: none yet) − max(current, 0) − savings, never below 0; BSU and family loan excluded. **7.3:** merged 2026-12-11; its `LedgerSection.consumer_loan` balance is a term in `features/credit/engine/crisis.py::net_debt_excl_family`; Story 7.8 adds the plan the same way. 7.3's loan cap reads the same figure, `debt_and_loan_multiplier` (#433, 2026-12-11; see the Auto Run Result).
- **Config (both configs, Rule Set rows «Crisis cooldown», «Crisis debt floor», «Debt and loan multiplier»):** `crisis_cooldown_months: 2`, `crisis_debt_floor: 5000`, `debt_and_loan_multiplier: 3` (built as `debt_wage_multiplier`; renamed when 7.3's cap figure was merged into it, #433), placed after the personfradrag, before the credit-card block.
- **Cadence:** the record of month M−1's end has a true trigger and month M can be a crisis month (M = 60, or no cooldown: M > last crisis month + cooldown) → month M is due. At M's `crisis_recheck` (credit order 10) the triggers are rechecked on the opened state: none → `skipped = M` (no stress, no cooldown, the selection step that follows chooses the event as usual; a quiet month gets none); else `crisis = CrisisMonth(M, true)` (starts the cooldown). Until 7.7 a crisis month otherwise opens as an ordinary month.
- **Check after the plan:** `crisis_check(state, facts, config, month)` on `after_plan` with its own merged facts (passed in `ViewContext.crisis_check`); `month` = the first month after the open one a crisis can start (capped at 60, None in month 60); `loss` = in month 60, the triggers true now and at the end of month 59.
- **`continue_warning`** (kernel `ViewBase`, `CONTINUE_WARNING_PRECEDENCE`): `month_60` (month 60 and `loss`), `month_59` (month 59 and a trigger), `trigger` (a trigger and the first crisis month is the next month), else `none`; `continue_warning_text` from `crisis` texts `warning.*` with `{month}`. A trigger during a cooldown is `none` (no confirm). Not active or in setup: `none`.
- **Band (`crisis.check`):** `none` «Ingen krise på vei» (or `paid` «Kortet er betalt» when `missed_minimum` was true at last month's end and is not now), `now` «Krise i {month} hvis du fortsetter nå», `later` «Krise i {month} hvis det fortsatt gjelder da», `last` (month 60 with `loss`), `final` «Ingen krise, men dette gjelder nå» (month 60 with a trigger true now but no `loss`; tone bad, no confirm). The sentence names every true trigger, then the cooldown, month-59, month-60 or `final` line. `tone` good/bad. Month 60 with no trigger is `none` (or `paid`); `paid` is never shown while another trigger is true.
- **Skipped note:** `crisis.skipped` text while the open month's crisis was skipped, shown as a note in Hjem's «Denne måneden». **Deviation:** the spine said a `crisis_skipped` *results* entry; results render library events, so the note is a view-part field instead; spine updated.
- **Deferred to 7.7 (epics updated):** after-action hooks (recheck after money actions, money-in order) and the continue guard; they only matter inside a crisis month's steps.
- **Month 60's next-month actions:** already locked as having no effect by the slices (`LOCKED_LAST_MONTH`) and listed in `no_effect_actions`; a test asserts it.
- **Frontend:** `features/credit/CrisisBand.tsx` (status row, id `crisis-check`, `tabIndex=-1`); Bank shows it under the heading row; Hub shows it above the CTA unless status is `none`/`paid`, and with `continue_warning ≠ none` the CTA opens `ContinueSheet` (title = warning text, the band sentence, «Til banken» first → `/penger`, «Fortsett likevel» second → continue). Paying the overdue amount moves focus to the band when it exists.
- **Orders:** fact `net_debt_excl_family` 120, month step `crisis_recheck` 10, view part `crisis`. No migration, no message, no event, no seed.

## Boundaries & Constraints

**Always:** `kernel.py`/`triggers.py` changes purely additive (new fields, functions, registrations; existing code only gains lines). Every text in both libraries. Generated files by their scripts. `credit` imports only itself and `shared`. No scolding (NFR-8). No month names or amounts typed in texts.

**Never:** crisis events, steps, stress, guards (7.7); payment plan (7.8); touching belongings, explain, `shared/content`, `cli.py`; editing `features/credit/engine/view.py` (7.3 works there).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| F4 below zero | current −1 | `below_zero` | — |
| F4 missed | missed 2 months, overdue > 0 / missed 1 | `missed_minimum` / none | — |
| WE 9a/b/c/d/f | avg 8 452; card 9 000 + other 17 000 as consumer-loan stand-in / family / +2 000 savings / no wage card 6 000 vs 4 000 / +2 000 current | debt / none / none / debt vs none / none | — |
| WE 10 | below zero end 40 | 41 crisis; 42 band `later` names 44, warning none; 43 `now` and `trigger`; end 43 → 44 crisis | — |
| Skip | due month opens with current ≥ 0 | `skipped` set, no `crisis`, event chosen normally (quiet: none) | — |
| Month 59 | trigger in cooldown | `now`, `month_59` | — |
| Month 60 | 59 true, crisis skipped at opening, true again | `month_60`, band `last` | — |
| Month 60, new trigger | below 0 new in 60 (59 had none, or only `missed_minimum`, now paid) | `none` warning, band `final` naming it | — |
| Month 60 new | trigger not true at 59's end | `none` | — |

</intent-contract>

## Code Map

- `backend/app/shared/engine/triggers.py` -- rule 8; `true_triggers` gains two checks; new `CrisisMonth`, section fields `crisis`/`skipped`, cadence block after `record_triggers`.
- `backend/app/shared/engine/view.py` -- `PENDING_PRECEDENCE`/`TEASER_PRECEDENCE` pattern; add `ContinueWarning`, `CONTINUE_WARNING_PRECEDENCE`, two `ViewBase` fields; `view()` builds the check after `apply_plan`.
- `backend/app/shared/engine/context.py` -- `ViewContext` gains `crisis_check`.
- `backend/app/shared/engine/facts.py` -- declare `net_debt_excl_family` (int, 0).
- `backend/app/shared/engine/content_model.py` -- figures fields + validator; `TextKind` `crisis`; `CRISIS_TEXT_KEYS`/placeholders.
- `backend/app/features/credit/engine/crisis.py` (new) -- fact provider, `apply_crisis_recheck`, `CrisisPart`, `build_crisis`.
- `backend/app/features/credit/contrib.py` -- registrations.
- `content/config/{v1,test-v1}/figures.yaml`, `content/library/{v1,test-v1}/texts/T-720..T-736.yaml`, `backend/app/shared/tests/engine_fixtures.py` (if it builds texts/figures in code).
- `frontend/src/features/credit/CrisisBand.tsx`, `ContinueSheet.tsx` (new); `src/app/(start)/hjem/Hub.tsx`, `src/app/(start)/penger/Bank.tsx`, `src/features/credit/CardPanel.tsx` (focus).
- Generated: `backend/tests/{kernel_order.txt,state_schema.json}`, `openapi.json`, `frontend/src/shared/api/schema.d.ts`, `frontend/src/shared/test/fixtures/views/ci-*.json`, `envelopes.ts`.

## Tasks & Acceptance

**Execution:**
- [x] `triggers.py`, `facts.py`, `context.py`, `view.py`, `content_model.py` -- the shared parts above.
- [x] `features/credit/engine/crisis.py`, `contrib.py` -- slice parts.
- [x] config + texts in both versions -- figures and T-720..T-736.
- [x] `shared/tests/test_triggers.py` (F4, WE 9, cadence WE 10, WE 11), `features/credit/tests/test_crisis_check.py` (band, skipped, warning, month 59/60), `backend/tests/test_crisis_check.py` (real kernel: played months 40-44, month 60 next-month actions).
- [x] Frontend components + Vitest; `frontend/e2e/krisevarsel.spec.ts` if a seeded path reaches a trigger, else documented.
- [x] Spine, epics, PRD addendum notes; sprint status `review`.

**Acceptance Criteria:**
- Given a month end, when rule 8 runs, then each trigger is evaluated as above with one test per trigger (F4).
- Given worked example 10's cadence, when months 40-44 are played, then 41 and 44 are crisis months, month 42's band names month 44 with no confirm, and month 43's continue asks to confirm.
- Given a due crisis month whose triggers are all false at opening, when it opens, then the skipped note shows in «Denne måneden» and nothing else changes.
- Given month 59 or 60, when the view builds, then `continue_warning` carries the month 59 / month 60 text as above.

## Spec Change Log

## Review Triage Log

### 2026-12-11 — Review pass
- verdicts: 27 findings — high 0, medium 4, low 18, false 5, maybe-false 0
- findings:
  - `[false]` `[reject]` (intent) After-action hooks and the continue guard named on the story's extension-points line are not built — until 7.7 a crisis month has no steps, so a recheck after money actions or the money-in order has no observable effect; deferral recorded in epics (7.5 and 7.7) and the spine's «After-action hooks» row.
  - `[false]` `[reject]` (intent) WE 10's «month 43's continue asks to confirm» is tested at view level, not at the CTA — `backend/tests/test_crisis_check.py` asserts `continue_warning == "trigger"` in month 43 on the real kernel, and `Hub.test.tsx` asserts a `trigger` warning opens the sheet; the two halves compose through one field.
  - `[medium]` `[patch]` (intent) In December the check reads `apply_plan`'s copy, which stops before `december_bsu`, while the month-end record runs after it — fixed: `pipeline.apply_plan_to_bsu` and the December check on it; real-kernel test (month 48, BSU deduction clears −300 → `none`), verified failing without the fix.
  - `[low]` `[patch]` (intent) Month 60 with a trigger new since 59: good band «Ingen krise på vei» still names the trigger — fixed: `none`/`paid` use only their status sentence.
  - `[low]` `[reject]` (intent) The skip path is tested only in a quiet month — the selection step runs after `crisis_recheck` unchanged, so an active skipped month draws as before; a test adds nothing a reader would meet.
  - `[false]` `[reject]` (intent) `crisis_skipped` is a view field, not a results entry — deliberate, recorded deviation (results render library events); spine and epics updated.
  - `[false]` `[reject]` (intent) Month 60's next-month actions get no new behaviour — they were already locked as having no effect by the slices and listed in `no_effect_actions`; a test now asserts it.
  - `[false]` `[reject]` (intent) `ci-siste`'s month 60 now goes through the sheet — intended: that life really is below zero at months 59 and 60 (loss), so FR-49 asks; the tests were updated accordingly.
  - `[medium]` `[patch]` (verification-gap) No test that the check reads the after-the-plan copy — added a real-kernel test placing «Kafé med en venn» so net debt crosses the 5 000 kr floor: `debt`, `now`, `trigger`; nothing planned gives `none`.
  - `[low]` `[patch]` (verification-gap) The offline sheet test never opens the sheet — now opens online, rerenders offline, asserts «Fortsett likevel» locked and described by the bar, nothing sent.
  - `[low]` `[patch]` (blind) Month names bypass `format_month`, so a crisis next calendar year has no year — fixed in `crisis.py` and `view.py`; test for month 36 → «januar 2029».
  - `[low]` `[patch]` (blind) `{month}` casing differs for `line.month_59` — now always lower case; T-729 reworded «Krisen i {month} er siste sjanse før slutten.»
  - `[low]` `[patch]` (blind) Good band names triggers in month 60 — same fix as the intent row above.
  - `[low]` `[patch]` (blind) The `last` sentence names triggers not carried over — now names `check.loss` only; test added.
  - `[low]` `[patch]` (blind) Stale spine/docstring text (results entry, after-action hooks row, «always false … until then») — edited in place.
  - `[low]` `[patch]` (blind) EXPERIENCE.md not updated for cooldown/month 60/skipped note — dated 2026-12-11 notes added to «Crisis check» and «Confirm before continuing».
  - `[medium]` `[patch]` (blind) No test of the after-plan read — same fix as the verification-gap row.
  - `[low]` `[patch]` (blind) Offline/saving sheet untested — same fix as the verification-gap row (offline); saving relies on `Sheet`'s tested `lockedBy`.
  - `[low]` `[reject]` (blind) The band is announced only after paying what is overdue — UX-DR26 asks focus there only; a live region on the bank's top band would announce every view refresh, more complexity than the gain.
  - `[low]` `[reject]` (blind) The `paid` path sets the card directly, not via `pay_card` — `pay_card` resetting `missed_months` when nothing is overdue is Story 7.1's tested behaviour; the band reads only the fact.
  - `[low]` `[reject]` (blind) No Playwright spec, manual checks open — the e2e stack has no seeded users and no API path reaches a trigger in reasonable steps; reason and checks in `frontend/e2e/manual-checks.md`; listed as an open point for the group.
  - `[low]` `[patch]` (blind) `trigger.debt` text wrong when the floor applies — T-727 reworded «Gjelden din er over grensen for hvor mye du kan skylde.»
  - `[low]` `[reject]` (blind) No boundary tests for cooldown 0 / month-60 cap — `can_start`/`first_crisis_month` are one comparison each; the month-60 cap is covered by WE 11's test.
  - `[medium]` `[patch]` (edge) December BSU deduction missed by the check — same fix as the intent row.
  - `[low]` `[patch]` (edge) Crisis in the next calendar year named without a year — same fix as the blind row.
  - `[low]` `[patch]` (edge) Good band with a trigger sentence in month 60 — same fix as above.
  - `[low]` `[patch]` (edge) Sheet unmounted without close when the warning goes away in the same month — `ContinueSheet` always mounted, `confirmMonth` cleared when the warning is null; Vitest case added.

## Verification

**Commands:**
- `cd backend && uv run pytest app/shared/tests/test_triggers.py app/features/credit tests/test_crisis_check.py tests/test_card_warning.py tests/test_kernel.py -q` -- pass
- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy app` -- clean
- `cd frontend && npx vitest run src/features/credit "src/app/(start)" && npm run -s typecheck && npm run -s lint` -- pass

## Auto Run Result

**Summary:** Rule 8's three triggers from facts and config (`missed_minimum`, `debt` beside `below_zero`), the crisis cadence and cooldown in the kernel section `triggers` (`crisis`, `skipped`), the opening recheck in `credit`'s `crisis_recheck` step, one `crisis_check` on the after-the-plan copy (to the December BSU step in December), the kernel's `continue_warning` by precedence table, `credit`'s `crisis` view part (bank band, skipped note), Hjem's band and confirm sheet, and focus to the band after paying what is overdue.

**Exactly what was added to the shared kernel (for 9.4 / 7.7 to merge around):**
- `shared/engine/triggers.py`: `MISSED_MINIMUM_MONTHS`, `CrisisMonth`, `TriggersSection.crisis` / `.skipped` (defaults), `CrisisCheck`, `debt_line`; two `if` lines appended inside `true_triggers` (docstring updated); a «cadence» block after `record_triggers`: `can_start`, `crisis_due`, `recheck_crisis`, `crisis_in`, `skipped_in`, `first_crisis_month`, `crisis_check`. Nothing moved.
- `shared/engine/kernel.py`: unchanged.
- `shared/engine/pipeline.py`: new `apply_plan_to_bsu` (the continue phase up to `december_bsu`, seedless).
- `shared/engine/view.py`: `ContinueWarning`, `CRISIS_TEXTS`, `ViewBase.continue_warning` / `continue_warning_text`, `CONTINUE_WARNING_PRECEDENCE`, `continue_warning_for`, `continue_warning_text`; `view()` builds the check once.
- `shared/engine/context.py`: `ViewContext.crisis_check`. `shared/engine/facts.py`: `net_debt_excl_family` (int, 0).
- `shared/engine/content_model.py`: figures `crisis_cooldown_months`, `crisis_debt_floor`, `debt_and_loan_multiplier` (+ validator; `debt_wage_multiplier` until #433); text kind `crisis` with its keys and placeholders.
- Registrations (`kernel_order.txt`): `fact net_debt_excl_family order=120 owner=credit`, `month_step crisis_recheck order=10 owner=credit`, `view_part crisis owner=credit CrisisPart`. No migration.
- Content: T-720–T-736 (`crisis` kind, both libraries), T-737–T-738 after the review of #430 (`check.final`, `line.final`; T-739 unused); figures block before the credit-card block in both configs.

**Story 7.3's consumer loan (closed 2026-12-11).** 7.3 (#429) merged; `net_debt_excl_family` now adds `LedgerSection.consumer_loan.amount`, and `test_worked_example_9a_with_a_real_consumer_loan` takes a 17 000 kr loan through `take_loan` (9 000 card + 17 000 = 26 000, above 25 356: the debt trigger). 7.3's cap is left on its own figure `consumer_loan_cap_multiplier` (3, rule 4) beside rule 8's `debt_wage_multiplier` (3): the Rule Set's one row «Debt and loan multiplier» now has two figures with the same value. Merging them touches 7.3's cap, validator and tests, so it is left as a follow-up for the group; until then both must change together. Originally: When it is, add `LedgerSection.consumer_loan.amount` to `debt` in `features/credit/engine/crisis.py::net_debt_excl_family` (one term) and a worked example 9a test with a real loan; Story 7.8 adds the plan the same way. 7.3 should read `debt_wage_multiplier` for its cap. **Resolved (#433, 2026-12-11):** Magnus decided on one figure. Both keys are replaced by `debt_and_loan_multiplier` (named after the Rule Set row), which `triggers.debt_line` and `loan.loan_cap` both read; the validator is the crisis figures' check.

**Review:** 27 findings — 18 patched (medium 4 at entry verdict: the December check and the after-the-plan test, each found twice), 0 deferred, 9 rejected (5 false, 4 low; reasons in the triage log). Follow-up review recommended: `true` — two medium entries patched; the unverified risk is the new December copy path (`apply_plan_to_bsu`) on the real kernel beyond the one BSU test (e.g. view timing on the p90 gate). The caller asked to skip a follow-up pass for small fixes, so none ran.

**Verification:** backend 1 246 tests on the touched areas (shared engine, credit, real-kernel crisis, card warning, kernel, seed/fixtures, openapi, after-plan, BSU, ending, content) pass on a scratch DB; ruff check/format and lint-imports clean (mypy isn't installed in the project env). Frontend: Vitest 73 files / 1 004 tests, typecheck, lint, format:check pass. Playwright not run locally; no e2e spec (see `frontend/e2e/manual-checks.md`).

**Residual risks:** `ci-siste` month 60 now opens the confirm sheet (below zero at 59 and 60): any e2e that continues month 60 through the UI must click «Fortsett likevel» (none found). Texts T-720–T-736 are drafts the group may polish (NFR-8 tone).

**Merge with main (Story 9.4, 2026-12-11):** conflicts in `context.py`, `pipeline.py`, `view.py` (both sides kept: `upcoming_costs` beside `crisis_check`/`apply_plan_to_bsu`; `after_plan` still only for an active life past the setup), `Bank.tsx` (both comments) and the spine's Facts/View parts/Upcoming costs rows (both notes kept). Generated files regenerated by their scripts; 2 525 backend tests on the touched areas and all of Vitest pass after the merge. Story 7.3 was not on main yet: its `LedgerSection.consumer_loan` goes into `net_debt_excl_family` at its merge (open point above).

**After the review of #430 (`/code-review high`, 2026-12-11):** month 60 with a trigger new since month 59 (no `loss`) gave band `none`, and with `missed_minimum` at 59 now paid it fell through to `paid` «Kortet er betalt» while the account was below 0. Fixed with its own status `final` (tone bad, heading T-737 `check.final`, sentence = the true triggers + T-738 `line.final`; `continue_warning` stays `none`, since there is no loss); the hub shows the band (`showsOnHub` already shows every status but `none`/`paid`). Tests: `test_month_60_with_a_trigger_new_since_59_is_final`, `test_month_60_never_falls_through_to_paid_while_another_trigger_holds`, a Hub Vitest case. Then main merged with Story 7.3: conflicts in `credit/contrib.py`, `content_model.py`, `test_content_model.py` (both sides kept), the spine's Other statuses/Quotes and Facts/View parts/Upcoming costs rows (three-way merged against the merge base, both stories' wording kept) and `kernel_order.txt` (regenerated). Verification after both: backend 2 243 tests (credit, shared engine, `tests/` but the Windows-only playtest export) pass on a scratch DB (`test_month_p90` failed once under `-n 4` load and passes alone); ruff check/format and lint-imports (5 kept) clean; all of Vitest (75 files, 1 024 tests), typecheck, lint, format:check and api:check pass. Generated files (kernel_order, state_schema, openapi, schema.d.ts, view fixtures) regenerated; the fixtures were unchanged by the fix.
