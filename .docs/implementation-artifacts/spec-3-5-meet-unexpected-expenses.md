---
title: "Story 3.5: Meet unexpected expenses"
type: 'feature'
created: '2026-12-10'
baseline_commit: '861cc5c42ea8fd1e62db68f27f2232b029eb4a61'
baseline_revision: '861cc5c42ea8fd1e62db68f27f2232b029eb4a61'
status: 'in-review'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-3-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-3-4-let-savings-cover-what-the-current-account-can-t.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** Nothing in the game ever goes wrong by surprise, so a buffer in savings never matters. FR-24 wants one unexpected expense a year, in a drawn month, of a kind that fits the player, drawn once and stored, never in month 1 of year 1, charged at its rule 1 step under a system cause even below 0 kr, using no active month and shown in the month summary (FR-24, FR-45, FR-11, NFR-4, NFR-7; rules 1, 2; AD-6, AD-7, AD-9, AD-13, AD-16, AD-21; UX-DR29; #123).

**Approach:** Expenses become a content kind (`content/library/vN/expenses/U-NNN.yaml`, PRD addendum «Unexpected expense schema»). The `money` slice's step in the `unexpected_expense` slot draws each year's month(s) and kind(s) through `ctx.draws` the first time it runs in that year, stores the plan in `money.unexpected`, and in the planned month re-checks the kind and charges it through `ledger.pay(row="always")` under `system:unexpected_expense`, `out/unexpected`. Hjem's «Hva gikk pengene til?» gets a row with the expense's name, and the bank names the transaction by it.

**Decisions:**
- **Content item `Expense`:** `id` (`U-` + 3 digits), `version`, `kind` (from `lists.yaml` `expense_kinds`), `amount` (the name of an `int` figure in the library's config; a cited amount isn't supported, so every amount is config, AD-7), `age` (`AgeRange`), `requires_flags`, `blocks_flags` (names in `lists.yaml`), `cause` (a name in `SYSTEM_CAUSES`, so «Hvorfor?» has its `system.<cause>` text), `text` (the Norwegian name, `Text`). `LibraryVersion.expenses` (default `{}`), `library.expense(id)`. The loader reads `expenses/` when present. Library rule: a library with expenses needs at least one *general* one (no flags, age 15y0m–19y11m), so the draw and the fallback always find one. A library with no expenses loads, and the engine charges none (the test fixtures and `test-v1` stay so; see below).
- **Config:** `unexpected_expenses_per_year: 1` (Rule Set «Unexpected expenses», tuning), validated 0–11. Moped prices from the Rule Set rows «Moped service» and «Moped repairs»: `price_moped_service` 2 900, `price_moped_tyre` 1 700, `price_moped_brake_pads` 800, `price_moped_drive_belt` 800 (both configs).
- **Library v1:** `expense_kinds: [phone_screen, moped_service, moped_repair]`. U-001 «Mobilskjermen knuste» (`phone_screen`, `price_phone_screen`, general); U-002 «Mopedservice» (`price_moped_service`); U-003 «Nytt dekk på mopeden»; U-004 «Nye bremseklosser»; U-005 «Ny drivreim» (`moped_repair`). U-002–U-005: age 16y0m–19y11m, `requires_flags: [owns_moped]`. All `cause: unexpected_expense`.
- **`test-v1` gets no expenses:** the CI users replay worked-example figures (Rule Set example 20: «no unexpected expenses unless stated»), so their targets, `CI_LAST_BALANCE` and the Vitest view fixtures stay as they are. It gets the new texts the engine requires. The examiner users play v1 and meet expenses; their ranges are checked by the pure replay in `tests/test_savings_cover.py`.
- **The plan (AD-6):** year `y = ledger.year_of(M)`, first month `f = 12y + 1`. When the step runs in a month of year `y` and `y` isn't in `money.unexpected_years`, it plans the year: for slot `i` in `0 … per_year − 1`, the month is drawn with key `unexpected:month:<i>` stored at month `f`, among the year's months not taken by an earlier slot (year 1: months 2–12; later years all 12), storing the month itself (`value=`); the kind with key `unexpected:kind:<i>` at month `f`, an index among the expenses eligible for the drawn month's age and the flags now (`event_flags_set(ctx.facts)`), sorted by id. Each slot is a record `UnexpectedRecord{year, slot, month, expense, charged=None, amount=0}` (no record when nothing is eligible), and `y` is added to `unexpected_years`. The open phase never runs in month 1, so year 1 is planned in month 2.
- **Charging:** in month `M`, each record with `month == M` and `charged is None`: if its expense is still eligible (age and flags now), it is charged; otherwise a general expense is drawn (key `unexpected:general:<slot>` at month `M`, among eligible expenses with no `requires_flags`, by id). `ledger.pay(amount, cause=system:unexpected_expense, flow_class="out", part="unexpected", row="always")`; savings cover first (3.4), then even below 0. The record gets `charged` (the id charged) and `amount`. A plan made late (a document from before 3.5, mid-year) whose month has passed is never charged: missed months are never charged back (as 3.3's #338).
- **Slot and order:** `add_month_step("unexpected_expense", 10, apply_unexpected_expense)`. No active month, no event, no selection change. Wellbeing is untouched (rule 12 has no row for it). Rule 8's crisis is Epic 7's.
- **Views:** `hub_summary` row `money.unexpected` (order 22, after costs 20, before cover 25): title the expense's `text`, amount `−amount`, meta `summary.unexpected`. Bank: an `out/unexpected` entry's text is the open month's charged expense's name (falls back to `entry.out_unexpected`). No schema change: the frontend shows both as it already does.
- **Texts (T-220–T-229 reserved on #294):** T-220 `explain/system.unexpected_expense`, T-221 `explain/share.unexpected_expense`, T-222 `money/summary.unexpected`, in both libraries. Drafts, no placeholders, no amounts. T-223–T-229 unused.

## Boundaries & Constraints

**Always:** Every balance change through `ledger.py`; `int` kroner from config. Draw keys only in `draws.py`, one function per kind. `money` never imports another slice; it reads flags only through facts. Each registration updates `kernel_order.txt`; `state_schema.json` is regenerated. Every new field defaults, so a document from before 3.5 loads.

**Never:** Rule 8 crises (Epic 7), `owns_moped`'s provider (8.3), an event screen for an expense, a `STATE_SCHEMA` bump, a frontend change, editing other stories' status in `sprint-status.yaml`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Year 1 month | seeds 0–299, year 1 planned in month 2 | month in 2–12; month 1 never | N/A |
| Later year | year 2 | month in 13–24 | N/A |
| Stored | plan exists, flags change before the month | same month, same expense | N/A |
| Pre-filled draw | store `13:unexpected:month:0` = 15 | charged in month 15 | N/A |
| Charge | month M = planned, current 1 000, savings 5 000, U-001 | cover 1 500 then pay 2 500; current 0, savings 3 500; entry `out/unexpected` `system:unexpected_expense` | N/A |
| Below 0 | current 0, savings 0 | current −2 500 | N/A (charged anyway) |
| Owned only | `owns_moped` false | moped kinds never drawn | N/A |
| Moped | `owns_moped` true, kind index forced to U-002 | «Mopedservice» 2 900 | N/A |
| Sold since draw | U-002 planned, `owns_moped` false in its month | a general one (U-001) charged | N/A |
| Late plan | plan made in month 20 of year 2, month drawn 15 | nothing charged that year | N/A |
| No expenses | library without `expenses/` | no plan, no charge | N/A |
| Summary | month with the charge | row `money.unexpected`: name, «−2 500 kr», meta | N/A |
| Bad content | unknown kind/flag/figure/cause; no general expense | load fails with the file | `ContentLoadError` |

</intent-contract>

## Code Map

- `backend/app/shared/engine/content_model.py` -- `ExpenseId`, `Expense` (pattern `Message`/`DrawnArrival` :886–975), `Lists.expense_kinds` (:450, default `[]`, unique), `LibraryVersion.expenses` + `expense()` + sorted check (:1381), `ConfigFigures` new figures and range check (:247), `MONEY_UNEXPECTED_KEYS` beside `MONEY_COVER_KEYS` (:1033) in `REQUIRED_TEXT_KEYS["money"]` (:1149) and placeholders (:1282).
- `backend/app/shared/content/check.py` -- `Kind` + `MODELS` (:73) get `expense`; `_expense_errors` (kind, flags, figure, cause) in `check_item` (:718); library-level `expense_errors`.
- `backend/app/shared/content/loader.py` -- `LIBRARY_ENTRIES`, read optional `expenses/`, check, fingerprint items, `LibraryVersion(expenses=…)`; docstring.
- `backend/app/shared/engine/ledger.py:111` -- `SYSTEM_CAUSES` += `unexpected_expense`; comment.
- `backend/app/shared/engine/draws.py` -- `unexpected_month_key(slot)`, `unexpected_kind_key(slot)`, `unexpected_general_key(slot)`.
- `backend/app/features/money/engine/section.py` -- `UnexpectedRecord`; `MoneySection.unexpected: tuple[…] = ()`, `unexpected_years: tuple[int, ...] = ()`.
- New `backend/app/features/money/engine/unexpected.py` -- `expense_eligible`, `plan_year`, `apply_unexpected_expense`, `charged_this_month(state)`. Pattern: `costs.py`. Age: `selection.age_in_months`; flags: `facts.event_flags_set`; year: `ledger.year_of`.
- `backend/app/features/money/contrib.py` -- step (slot `unexpected_expense`, 10), row `UNEXPECTED_ROW_ORDER = 22`.
- `backend/app/features/money/engine/view.py` -- `build_unexpected_row`; `_entry_view` takes an optional name for `out/unexpected`; docstring.
- `content/config/{v1,test-v1}/figures.yaml`, `content/library/v1/{lists.yaml,expenses/U-001..U-005.yaml}`, `content/library/{v1,test-v1}/texts/T-220..T-222.yaml`, `content/library/test-v1/lists.yaml` (`expense_kinds`, for the schema only).
- `backend/app/shared/tests/engine_fixtures.py` -- `_VALUES` (per-year 1), `MONEY_TEXTS` (`summary.unexpected`), `library(expenses=…)`, lists `expense_kinds`. `backend/tests/content_fixtures.py` -- figures follow; lists.
- Tests: new `app/features/money/tests/test_unexpected_engine.py` (matrix); `tests/test_content_loader.py`/`test_content_check.py` (schema, library rule, real v1 has a general expense); `tests/kernel_order.txt`, `tests/state_schema.json` (regenerate `uv run python -m tests.test_kernel`); `tests/test_savings_cover.py` replays the seeds with v1's expenses.
- `backend/app/features/life/seeds.py:248-285` -- examiner ranges, only if the replay shows a change.

## Tasks & Acceptance

**Working rules:** worktree `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe\.claude\worktrees\story-3.5`, branch `story/3.5-uforutsette-utgifter`, absolute paths. Commit after each task, message `Story 3.5: <kort norsk beskrivelse>`; the first commit includes this spec. Never push, open a PR or merge. Don't change other stories' lines in `sprint-status.yaml`. No docker compose, Playwright or full backend suite; `test_playtest_export` (#340) is ignored. Text IDs only T-220–T-229.

**Execution:**
- [x] `content_model.py`, `check.py`, `loader.py`, `ledger.py`, `draws.py` + loader/check tests -- the content kind, figures, keys, system cause, draw keys.
- [x] `content/` -- figures in both configs, v1 lists and U-001–U-005, T-220–T-222 in both libraries; fixtures.
- [x] `money` -- section, `unexpected.py`, contrib, view rows; `test_unexpected_engine.py` for every matrix row; golden files.
- [x] `tests/test_savings_cover.py` replay, `seeds.py` only if needed.
- [x] Docs: spine AD-21 slot note (3.5 registration) and AD-7 note (`expenses/`, the library rule), `epics.md` 3.5 «Built» note, `EXPERIENCE.md` month summary note, `deferred-work.md` if anything, `sprint-status.yaml` (`3-5-meet-unexpected-expenses: review`).

**Acceptance Criteria:**
- Given a v1 playthrough, when each year's months are opened, then exactly one unexpected expense is charged per year in its drawn month (a plan made on time), with an `out/unexpected` entry under `system:unexpected_expense`, and reloading gives the same month and kind.
- Given year 1, when its expense month is drawn for seeds 0–299, then it is in 2–12.
- Given the planned month, when it opens, then the expense is charged even below 0 (after savings cover), no active month or event is used, Hjem's «Hva gikk pengene til?» shows its name and amount, and the bank lists it by name.
- Given every seed scenario's pure replay, when expenses are charged, then the invariant (current < 0 only with savings 0) and every scenario's targets hold.

## Spec Change Log

- 2026-12-10, seeds: the replay shows the examiner users meeting one expense a year (`midt-i-livet` U-001 in months 3 and 21, −3 819 kr at month 30; `hendelse-venter` U-001 in month 3, covered from savings, 0 kr; `siste-maned` five, −61 527 kr at month 60), all inside their open ranges, so `life/seeds.py` is unchanged. The CI users (test-v1) meet none, so `CI_LAST_BALANCE` and the view fixtures stay.
- 2026-12-10, model: the eligibility rule lives on the content model as `Expense.fits(age, flags)` (beside `is_general`, which the library rule reads); `unexpected.expense_eligible` calls it with `age_in_months(month)`.
- 2026-12-10, sources: the PRD addendum's «Unexpected expense schema» allows «a parameter key or a cited amount»; the build supports the parameter key only (Decisions), so the addendum gets a dated note saying so, beside the spine's AD-7 note (CLAUDE.md: a deviation updates its source in the same PR).
- 2026-12-10, tests outside the Code Map: `test_savings_cover.py` gets two tests (one expense a year on `siste-maned`'s v1 life, none on the test-v1 lives); `tests/content_fixtures.py` writes v1's five expenses in every test tree.

## Review Triage Log

## Design Notes

Why plan the kind at the year's start: the story wants the kind drawn once, before the month, and checked again when it comes (a moped sold in between). The month is drawn from `(seed, f, key)` alone, so a plan made late lands on the same month a fresh life would get; only the kind depends on when it was planned. Records live in `money`, since the draw store holds integers and the expense id must survive flags changing.

Two deviations from the story: (1) library `test-v1` has no expenses, so the CI users keep the worked examples' figures, while the examiner users, who play v1, meet one a year; (2) a plan made after its month (a document from before 3.5, opened mid-year) is never charged, as missed months are never charged back (#338). The kind is drawn with the flags set when the year is planned, so a moped bought during a year can give a moped expense from the next year on; only a moped lost before the planned month is checked again in that month, as the story asks.

```python
store_month = 12 * year + 1
months = [m for m in range(store_month, store_month + 12) if m != 1 and m not in taken]
state, month = ctx.draws.draw(state, store_month, unexpected_month_key(slot), len(months),
                              value=lambda index: months[index])
```

## Verification

**Commands:**
- `cd backend && uv run pytest -q app/shared app/features/money app/features/life tests/test_kernel.py tests/test_costs.py tests/test_savings_cover.py tests/test_content_check.py tests/test_content_loader.py tests/test_explain.py && uv run ruff check . && uv run ruff format --check . && uv run lint-imports` -- expected: all pass.
- `cd frontend && npm run api:check` -- expected: pass (no API change).
