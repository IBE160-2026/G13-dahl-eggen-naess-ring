---
title: 'Fiks: a CI check of the NFR-7 coverage table (#486), and the December crisis-check copy timed (#436)'
type: 'chore'
created: '2026-12-12'
status: 'done'
baseline_revision: '9214e366901c63fd34d29d6dc5a61497f208f37f'
review_loop_iteration: 0
followup_review_recommended: true
context: []
warnings: ['multiple-goals']
deferred:
  - summary: >-
      Under `pytest -n 4` over the whole suite, the 22 tests in tests/test_seed.py errored at setup; one passed when run alone.
    evidence: |-
      Seen once locally on 2026-12-12 (Windows, scratch Postgres). CI runs test_seed.py in its own step and keeps it out of the parallel step, so CI is not affected. Not investigated: it may be #477 (WinError 10055) or the seed fixture not being safe in parallel. A run of `pytest -n 4 tests/test_seed.py` with the setup error printed would settle it.
    location: >-
      backend/tests/test_seed.py
    severity: low
---

<intent-contract>

## Intent

Two issues on one branch: #486 (from Story 10.4) and #436 (from Story 7.5). No story of its own; the IDs below are the ones the touched code serves.

**Problem:** `frontend/e2e/nfr-7-coverage.md` maps each NFR-7 case (76 rows) to the test that covers it by name, so a renamed or deleted test silently breaks a row (#486). Separately, in December `view()` runs a second plan copy (`pipeline.apply_plan_to_bsu`) for rule 8's crisis check; nobody has timed it, and `test_month_p90` failed once locally under `-n 4` (#436).

**Approach:** #486: a backend test that reads the table, resolves every named test (pytest node ids through pytest's own collection, Vitest/Playwright titles by text) and fails naming each row whose file or test is gone; rows that fail on today's `main` are corrected in the table. #436: measure the copy and the p90 alone and under `-n 4`; change the copy only if it is needlessly expensive, without changing behaviour; otherwise record the measurement here and in the PR.

IDs: NFR-7 (the coverage table), NFR-9 (the month timing gate), FR-49 and AD-4 (the crisis check on the after-the-plan copy), AD-21 (the month steps), Story 10.4 and Story 7.5.

## Boundaries & Constraints

**Always:** the check runs in the existing CI backend step (`pytest -n auto`), from `backend/`, with no Postgres; pytest names are checked against what pytest actually collects (parameter ids included), not a hand-rolled name match; the failure message names the row number and the missing reference.

**Never:** touch `backend/tests/conftest.py` (open PR #512 changes it), `kernel.py`, `manifest.yaml`, tuning numbers or library texts; weaken an assertion; change the crisis check's result or what `view()` returns.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Full node id | `` `tests/x.py::test_a[9]` `` | `tests/x.py::test_a[9]` must be collected | row named in the failure |
| Bare function | `` `tests/x.py::test_a` `` | some collected id is `…::test_a` or `…::test_a[…]` | as above |
| Same-file continuation | `` `::test_b` `` after a `tests/x.py::…` | resolves to `tests/x.py::test_b` | no earlier file in the cell: unreadable row |
| Same-test parameter | `` `[3]` `` after `tests/x.py::test_a[1]` | resolves to `tests/x.py::test_a[3]` | no earlier test in the cell: unreadable row |
| Vitest / Playwright | `` `frontend/…/game.test.ts` `` then «title» | the file holds the title as a quoted string | file without a following «title»: unreadable row |
| Prose code | `` `state` ``, `` `null` `` | ignored | a path-looking token that is none of the above: unreadable row |
| Row with no test | a numbered row whose Test cell names none | failure naming the row | — |

</intent-contract>

## Code Map

- `frontend/e2e/nfr-7-coverage.md` -- the table: sections of `| # | Case | Test | Level |`; paths are from `backend/` except `frontend/…`; `[id]` is the pytest parameter.
- `backend/tests/test_openapi.py` -- precedent for a backend test reading a repo-root file (`Path(__file__).resolve().parents[2]`).
- `backend/pyproject.toml` `[tool.pytest.ini_options]` -- `--import-mode=importlib`, `testpaths = ["tests", "app"]`: `pytest --collect-only -q` from `backend/` prints node ids with `/` on every OS.
- `.github/workflows/ci.yml` job `backend`, step «Other tests on Postgres 17» -- picks up any new `tests/test_*.py`.
- `backend/app/shared/engine/pipeline.py:211-228` -- `apply_plan` (CONTINUE phase up to `wellbeing`) and `apply_plan_to_bsu` (same phase up to `december_bsu`).
- `backend/app/shared/engine/view.py:760-778` -- `view()` runs `apply_plan` always, and `apply_plan_to_bsu` from the stored state again in December for the crisis check.
- `backend/app/shared/engine/kernel.py:127-145` -- `MONTH_STEPS`: CONTINUE is `planned_activities`, `wellbeing`, `december_bsu`, …; the December copy re-runs the first two.
- `backend/tests/test_month_p90.py` -- the NFR-9 gate; run on its own in CI.

## Tasks & Acceptance

**Execution:**
- `backend/tests/test_nfr7_coverage.py` -- new: parse the table into references, collect the named pytest files in a `pytest --collect-only -q` subprocess, check each reference, plus parser tests on made-up rows -- #486.
- `frontend/e2e/nfr-7-coverage.md` -- correct any row the check finds broken on `main`, and say the check exists -- #486.
- `.docs/implementation-artifacts/spec-fiks-test-sjekker.md` -- the #436 measurement and decision (Design Notes) -- #436.

**Acceptance Criteria:**
- Given today's table, when the backend suite runs, then the new test passes, or each failure it reported on `main` is corrected in the table and listed in the PR.
- Given a row whose test was renamed, when the test runs, then it fails naming the row number and the reference.
- Given the p90 gate run alone and with `-n 4`, when the December copy's cost is measured, then the PR states the numbers and whether the copy changed.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 29 findings — high 0, medium 2, low 13, false 7, maybe-false 0 (7 intent-alignment observations triaged as findings)
- findings:
  - `[low]` `[reject]` Edge: a second «title» after one frontend file is dropped as prose — no row does this; attaching every later «» to the file would misread prose quotes, so the fix adds ambiguity for a case nobody writes.
  - `[medium]` `[patch]` Edge: a row number like `12a`/`**12**` is skipped silently — grouped with Blind B6; `parse_table` now requires rows 1..N in order and names a number that isn't plain (test `test_a_gap_a_duplicate_or_a_number_that_isnt_plain_is_named`).
  - `[low]` `[reject]` Edge: a `|` inside backticks shifts the columns — none in the table; handling it needs a tokenising split, and the failure would be loud (an unreadable row), not silent.
  - `[low]` `[patch]` Edge: class-based node ids (`tests/x.py::TestC::test_a`) are rejected — `_NODE`/`_SAME_FILE` accept `::`-separated parts; parser and check tests extended.
  - `[low]` `[reject]` Edge: `subprocess.TimeoutExpired` gives a traceback — collection takes about 3.5 s against a 300 s timeout, and the failure is loud either way.
  - `[medium]` `[patch]` Edge: a frontend title passes if quoted anywhere in the file — grouped with Blind B7 and Intent I1; `_titled` requires the title as the first argument of `it(`/`test(` (no `.skip`, `.todo`, `test.describe`); the check test covers a describe label, an `it.skip` and a comment.
  - `[low]` `[reject]` Edge: a title with an escaped quote is reported missing — no such title in the table; the failure is loud and the row's author sees it at once.
  - `[false]` `[reject]` Edge: collection errors are swallowed when every reference resolves — a module that fails to import yields no ids, so each of its references is reported missing; the errors are then attached.
  - `[false]` `[reject]` Blind B1: CI always runs the gate cold, so run 1 should be judged — run 1 is in the table and the Design Note now judges the margin on it (124 ms on the p90, 74 ms on the slowest month); the decision does not change.
  - `[low]` `[patch]` Blind B2: «all runs stayed under the 200 ms bound» beside a 225.7 ms month — the note now names both limits (200 ms p90 bound, 300 ms per month).
  - `[low]` `[patch]` Blind B3: the cause of the earlier `-n 4` failure is asserted — reworded: not reproduced, likely load, not the copy.
  - `[low]` `[patch]` Blind B4: «12 of about 170 views» unexplained — the note now says where 172 and 12 come from.
  - `[low]` `[defer]` Blind B5: the test_seed.py setup errors under `-n 4` have no issue — deferred in the frontmatter; the main session opens issues.
  - `[medium]` `[patch]` Blind B6: a deleted row passes — same root cause as Edge row-number finding; fixed there.
  - `[medium]` `[patch]` Blind B7: the frontend check only searches for the quoted title — fixed with Edge `_titled`.
  - `[low]` `[reject]` Blind B8: prose heuristics fail rows with an endpoint or `[0, 1]` code span; class ids rejected — class ids patched above; the rest fails loudly on a row nobody writes today, and the note tells the editor the syntax.
  - `[low]` `[reject]` Blind B9: an escaped pipe splits the row — duplicate of the Edge pipe finding; rejected for the same reason.
  - `[low]` `[patch]` Blind B10: no test for a table with no Test column — added `test_a_table_with_no_test_column_is_unreadable`.
  - `[false]` `[reject]` Blind B11: collection errors hidden and TimeoutExpired — as the two Edge findings above.
  - `[false]` `[reject]` Blind B12: the check is never run the way CI runs it — `uv run pytest tests/test_nfr7_coverage.py -n 2` passes (10 passed); the implementer renamed three references in memory and the real table failed on exactly those rows.
  - `[low]` `[patch]` Blind B13: the note in nfr-7-coverage.md is incomplete — rewritten: it names every failure, the bare-name rule, the `it(`/`test(` rule and the command.
  - `[false]` `[reject]` Blind B14: «no database needed» overstates — the test passes in a shell with neither `APP_ENV` nor `DATABASE_URL` set; conftest reads settings only inside fixtures.
  - `[low]` `[patch]` Intent I1: the frontend title can match outside a test declaration — fixed with Edge `_titled`.
  - `[false]` `[reject]` Intent I2: CI surface unproven — see Blind B12; CI's step has no `--ignore` for the file and no path filter.
  - `[low]` `[patch]` Intent I3: #436's «vurder en ekstra review» is answered only on cost — added «#436 code read» to the Design Notes and the PR: same fold as `_continue`, no draw in the three steps, pinned by `test_crisis_check.py`.
  - `[false]` `[reject]` Intent I4: the measurement is in a new fix spec, not the Story 7.5 spec — the shared rules for this run put each fix's spec at `spec-fiks-<kort-navn>.md`.
  - `[false]` `[reject]` Intent I5: `test_month_p90.py` was not run alone under `-n 4` — the issue's failure was under `-n 4` over the suite, which is what was measured; `-n 4` on the one file only spreads its 12 tests and times nothing new.
  - `[low]` `[defer]` Intent I6: test_seed.py errors with no issue — same as Blind B5.
  - `[low]` `[reject]` Intent I7: the work is framed as «Fiks», not `Story X.Y:` — the shared rules for this run require `Fiks: ` commits and leave the PR to the main session.

### 2026-12-12 — Review pass (`/code-review high` on PR #514, from the main session)
- verdicts: 3 findings — high 0, medium 3, low 0, false 0, maybe-false 0
- findings:
  - `[medium]` `[patch]` A row whose first cell holds no number (`|     |`, `★`, `—`, `TBD`) was skipped silently, so its test was never checked — `parse_table` now skips only the `---` line and names every other row without a plain number in a table whose header has `#` and `Test` (`a row after row N: unreadable: …`); test `test_a_row_whose_first_cell_isnt_a_number_is_unreadable`.
  - `[medium]` `[patch]` `_titled` searched raw text, so `// it("title")` or a `/* test("title") */` block counted — `check` now searches `_without_comments(source)`, which blanks `//` and `/* */` comments and keeps strings (a `//` inside a title stays); the check test has `// it('gone')`, a `/* test("gone too") */` block and a title holding `//`.
  - `[medium]` `[patch]` A title with «» of its own (244 frontend titles, e.g. «Året ›» in `aaret.spec.ts`) could not be named: `_TOKEN` stopped at the first inner » — the cell is read by `_tokens`, where a title runs to the » that closes its first «, so inner «» pair up (all 244 titles in the repo have balanced «»); an unclosed « is unreadable. The coverage file's note says so; test `test_a_title_with_its_own_guillemets_is_read_whole`.

## Design Notes

**Why a subprocess collection.** The issue asks for pytest collection: a parameter id such as `[36-8452-0-422-invalid_option]` is generated from the values, so only pytest knows it. Collecting just the named files (31 files, 859 ids) from `backend/` takes about 3.5 s and needs no database (collection runs no fixtures). On today's `main` all 76 rows (97 references) resolve, so no row was corrected.

**#436 measurement and decision: the copy is kept as it is.** Measured on 2026-12-12 on a scratch Postgres 17 container (own port, removed afterwards), Windows 11, with a scratch pytest plugin (not committed) that timed `pipeline.apply_plan` and `pipeline.apply_plan_to_bsu` inside the gate's seeded life and logged each `continue`'s `duration_ms`:

| Run | p90 | slowest month | the five `continue`s into December (from 11, 23, 35, 47, 59) | median of the other 55 | `apply_plan_to_bsu` per call |
|---|---|---|---|---|---|
| `test_month_p90.py` alone, run 1 | 76.4 ms | 225.7 ms (month 19) | not logged | – | – |
| alone, runs 2-5 | 30.5-35.4 ms | 71.9-80.2 ms (month 8) | 25.5-31.4 ms | 27.8 ms | 0.39-0.41 ms (median 0.40) |
| whole suite with `-n 4 --dist load` | 37.4 ms | 44.8 ms | 29.0-34.7 ms | 32.1 ms | 0.38-0.48 ms |

`apply_plan` itself costs 0.32 ms (median, 160 calls). The December copy re-runs the CONTINUE phase from the stored state, so it repeats `planned_activities` and `wellbeing` that `apply_plan` just ran, and adds `december_bsu`: about 0.3 ms of repeated work. In the seeded life, `view()` ran the plan copy 172 times (160 `apply_plan` calls counted, plus the 12 December ones; a view follows every action, not only each `continue`), and 12 of them were in December. A `continue` into December is no slower than the others, and those five months can't move the p90 (the 54th of 60) anyway. Resuming from the `apply_plan` copy would need a new start-after parameter on `_phase` to save 0.3 ms, so it isn't worth the change. The one slow first run (p90 76.4 ms, slowest month 225.7 ms in month 19, not a December month) looks like a cold start: the next runs were 30-35 ms. Every run stayed under both of the gate's limits: the 200 ms bound on the p90 (`MONTH_P90_BOUND_MS`) and NFR-9's 300 ms for any one month (`BUDGET_MS`). CI runs the gate cold, as its own step, so run 1 is the CI-like case: it still leaves 124 ms of margin on the p90 and 74 ms on the slowest month. The earlier local failure under `-n 4` was not reproduced. The likely cause is load on the machine, since the gate then shared it with three other workers; it was not the copy. CI runs the gate as its own step after the other tests, so it never shares the runner with them.

**#436 code read: the copy is right for the crisis check.** `apply_plan_to_bsu` runs `_phase(state, CONTINUE, month, …, stop_after=DECEMBER_SLOT)`. That is the same fold `_continue` runs, in `MONTH_STEPS` order (`planned_activities`, `wellbeing`, `december_bsu`), stopping right before `triggers`, which takes the month-end record the crisis check predicts. `PLAN_SEED = 0` is safe because none of the three steps draws: `apply_december_bsu` (`money/engine/bsu.py`) pays `expected_deduction` from the state and the facts only. `view()` uses the copy only in December (`current_month % 12 == 0`) and never stores it. `tests/test_crisis_check.py::test_a_december_bsu_deduction_that_clears_the_trigger_asks_nothing` pins the December case. The question in the issue (is the copy costly, and is it right) is answered, so the PR closes #436. In the `-n 4` run, the 22 tests in `tests/test_seed.py` errored at setup. One of them passed when run alone. CI runs that file in its own step and keeps it out of the parallel step, so this is outside #436.

## Verification

**Commands:**
- `cd backend && uv run pytest tests/test_nfr7_coverage.py -q` -- expected: passes.
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache` -- expected: clean.

## Auto Run Result

Status: done

**Summary.** #486: `backend/tests/test_nfr7_coverage.py` checks every reference in `frontend/e2e/nfr-7-coverage.md` against pytest's own collection (node ids with parameter ids, class ids, `::`/`[id]` continuations) and Vitest/Playwright titles as `it(`/`test(` titles, and requires rows 1..N in order. All 76 rows (97 references) resolve on `main`, so no row was corrected. #436: measured, the December copy costs about 0.4 ms per December view and is kept; the code read finds it correct. No engine code changed.

**Files.**
- `backend/tests/test_nfr7_coverage.py` -- new: the table check and 11 parser/check tests on made-up rows.
- `frontend/e2e/nfr-7-coverage.md` -- the «Checked in CI.» paragraph; no row changed.
- `.docs/implementation-artifacts/spec-fiks-test-sjekker.md` -- this spec, with the #436 measurement and code read.

**Review.** 29 findings: patched 11 (2 medium groups: row numbering, frontend titles; the rest low), deferred 2 (one item: test_seed.py under `-n 4`), rejected 16 with reasons in the triage log. Follow-up review: true. Patched entries: 2 medium, 0 high, 9 low. The unverified risk: the row-numbering rule and the `_titled` matcher were written after the reviewers read the diff, so no reviewer has seen them.

**Verification.** `uv run pytest tests/test_nfr7_coverage.py -q` 12 passed (3.5 s) after the `/code-review` fixes; with `-n 2` 12 passed; `ruff check`, `ruff format --check`, `lint-imports --no-cache` (5 kept) clean; prettier `--check` on the markdown clean. #436: the gate alone five times and the whole suite with `-n 4` once, on a scratch Postgres container that was removed afterwards.

**Residual risks.** The check starts a nested `pytest --collect-only` and relies on collection staying free of database access. A frontend title held in a variable or a `test.each` table would be reported missing.
