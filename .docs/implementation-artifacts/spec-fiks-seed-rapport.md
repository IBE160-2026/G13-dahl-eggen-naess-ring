---
title: 'Fiks: a step limit on the seed lives, and one crisis table and rule for gate and report'
type: 'bugfix'
created: '2026-12-12'
status: 'done'
baseline_revision: '1d1eecf7ea471023df1e18d78e1aefb29fe85124'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: ['multiple-goals']
deferred: []
---

<intent-contract>

## Intent

**Problem:** (#496) `cli._play_seed` plays a seed scenario's rule until it returns None; a rule that never stops hangs `seed` (and the local entrypoint's background seed) for ever. Pytest has timeouts, the CLI has none. (#499) Since 10.3 part 1 (#490) the crisis trigger table and the coverage rule exist twice: the gate in `check_runner` (`CRISIS_TRIGGER_AGES`, month by month over every event of the trigger) and the report in `seeded_runs.crisis_coverage` (its own copy of the table, one event covering the whole year). A test locks the tables equal, not the rules.

**Approach:** (#496) `_play_seed` stops after `SEED_MAX_ACTIONS` actions with a `SeedStepLimitError` naming the user's address, the action count and the month shown. `seed_users` treats it as a refusal: it stops the same place every run, so it is reported and the user is finished like after a refusal (its own hash back if it had one, else `testspiller`); the run's session is deleted as before (amended 2026-12-12, see the Spec Change Log). (#499) `check_runner` gets one function, `crisis_year_covered(events, trigger, age)`, used by both the gate and the report; `seeded_runs` imports `CRISIS_TRIGGER_AGES` and that function and drops its own table.

## Boundaries & Constraints

**Always:** A full life still seeds unchanged (the limit is far above any life). The step-limit line names the user's email, the count and the month. A stopped run's session is still deleted (the existing `except` path). `content check` output is byte-identical on today's libraries (compare the REPORT line before and after). Lint-imports contracts hold (`seeded-runs-no-slices`: `seeded_runs` already imports `check_runner`).

**Never:** Touch `kernel.py`, `manifest.yaml`, tuning figures or `content/library/v1`. Change what the gate counts. Add player texts.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Rule never stops | a scenario whose life takes more than the limit | «FAILED/WARNING `<name>`: the run stopped: SeedStepLimitError `<email>` took `<n>` actions without its life stopping (month `<m>`) …»; the user is finished (`testspiller`) and can log in | the next `--if-empty` seeds nothing |
| Played again and cut | a finished user replayed after `clear-game-data`, cut by the limit | reported as above; the user gets its own hash back | none |
| Normal life | ≤ limit actions | unchanged | none |
| Report, split year | two events of a trigger split a year by months | `fits` (gate and report agree) | none |
| Report, fallback | only `general` events (or own + `general`) cover every month | `via fallback` | none |

</intent-contract>

## Code Map

Paths relative to the worktree `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe\.claude\worktrees\fiks-seed-rapport` (branch `fiks/seed-rapport`).

- `backend/app/cli.py:384` `_play_seed` -- the `while True` loop over `scenario.rule`/`scenario.actions`; `except BaseException` deletes the run's session on its own connection (#509/#512 pattern).
- `backend/app/cli.py:471` `seed_users` -- `refused = isinstance(exc, AppError)`; «stays unfinished» branch when `error and not refused and target_misses`.
- `backend/app/shared/content/check_runner.py:126-139` `CRISIS_TRIGGER_AGES`; `:397` `crisis_gate` with the inner `covered`.
- `backend/app/seeded_runs.py:1494-1521` duplicate table and `crisis_coverage` (uses `AgeRange.covers_year`, one event for the whole year).
- `backend/tests/test_seed.py:479-583` -- the unfinished-user tests to mirror; `_only(kernel, ...)`, `_newest(content, frozen=True)`.
- `backend/tests/test_content_check.py:1293` `test_the_crisis_gate_reads_the_same_table_as_the_report` (becomes obsolete); `backend/tests/test_seeded_runs.py:571` the report test.

## Tasks & Acceptance

**Execution:**
- `backend/app/cli.py` -- add `SEED_MAX_ACTIONS = 2_000` (with the reasoning) and `SeedStepLimitError(RuntimeError)`; raise it in `_play_seed` before sending action number `SEED_MAX_ACTIONS + 1`; in `seed_users` treat it as a refusal (reported, user finished, own hash kept) -- #496.
- `backend/app/shared/content/check_runner.py` -- extract `crisis_year_covered`; `crisis_gate` uses it; fix the comment on `CRISIS_TRIGGER_AGES` -- #499.
- `backend/app/seeded_runs.py` -- import `CRISIS_TRIGGER_AGES`, `crisis_year_covered`; delete the local table; `crisis_coverage` uses the shared rule -- #499.
- `backend/tests/test_seed.py` -- a test with the limit monkeypatched low: the line names the email, count and month; the user is finished; the next `--if-empty` seeds nothing; a replay after `clear-game-data` cut by the limit keeps the user's own hash -- #496.
- `backend/tests/test_seeded_runs.py`, `backend/tests/test_content_check.py` -- replace the table-equality test with one that the report uses the gate's table (identity) and reports a month-split year as `fits` and an own+general split as `via fallback` -- #499.

**Acceptance Criteria:**
- Given a seed rule that never stops, when `seed` runs, then it ends within `SEED_MAX_ACTIONS` actions with a line naming the user and month, and the user can't log in.
- Given the v1 library, when `content check` runs, then its output equals the output before the change.

## Design Notes

Limit: the longest life today is 180 actions (`slutt-ekte-seier`, a full 60-month life with events, crises and a job; measured on this branch's content by counting `_seed_request` calls in a full `seed`). 2 000 is >10× that, about 33 actions a month over 60 months, so content growth won't trip it, while a stuck rule still stops within about a minute or two.

Finished like a refusal: a step-limit stop is deterministic, the same place every run, just like a refusal (`AppError`). Leaving the user unfinished would replay 2 000 actions on every start (`seed --if-empty`) and keep the login at 401, and would drop a replayed user's own hash. So it is reported loudly (email, count, month) and the user is finished (amended 2026-12-12).

Report rule: `fits` = the trigger's own events cover every month of the year (the gate's rule); `via fallback` = own plus `general` events cover every month; else `gap`. With today's content every cell is still `fits`.

## Verification

**Commands:**

(`test_seed.py` needs a Postgres and `APP_ENV=ci` plus `DATABASE_URL`; this branch used its own compose project on its own port, never the `lifemode` stack. A WinError 10055 is Windows (#477): rerun that test alone.)
- `cd backend && uv run pytest tests/test_seed.py tests/test_seeded_runs.py tests/test_content_check.py -q` -- expected: pass
- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run lint-imports` -- expected: clean
- `cd backend && uv run python -m app.cli content check` -- expected: identical to the pre-change output

## Spec Change Log

- 2026-12-12 — `/code-review` (high) on PR #518 found two important problems at `backend/app/cli.py:624` (`cut_short`): (1) a user stopped by the step limit stops the same place every run, so it stayed on `SEED_UNFINISHED_HASH` for ever: every start's `seed --if-empty` replayed 2 000 actions and its login answered 401; (2) a finished user replayed after `clear-game-data` lost its own hash when the limit cut its life, where it was restored before when its targets held. The orchestrator decided, replacing «stays unfinished» from its task: treat `SeedStepLimitError` as a refusal. Amended: Approach, the I/O matrix rows, the cli and test tasks, Design Notes. Known-bad state avoided: a deterministic stop retried on every start, and a lost password. KEEP: the limit, its reasoning, the error text with email, count and month, the session delete, the month pinned against the stored state, the headroom check.

## Review Triage Log

### 2026-12-12 — Review pass

- verdicts: 19 findings — high 0, medium 2, low 6, false 11, maybe-false 0
- findings:
  - `[low]` `[reject]` (acceptance) the test's month regex is `\d+` — same root as the verification-gap row below; patched there.
  - `[false]` `[reject]` (acceptance) no test with a rule that truly never stops — the limit is the only code path; on test content a rule past the end of a life is refused (`AppError`), so an endless rule can't be built without stubs; the monkeypatched limit exercises the exact branch.
  - `[false]` `[reject]` (acceptance) the report test is in `test_content_check.py`, not `test_seeded_runs.py` — the task names both files together; the existing `test_seeded_runs.py` report test still passes unchanged.
  - `[false]` `[reject]` (acceptance) Story 7.7's spec words `via fallback` as «only a `general` one» — history spec, not a source; no PRD, spine or UX text defines the report's words (checked `epics.md`), and the new meaning is in this spec, the report docstring and the PR.
  - `[medium]` `[patch]` (verification-gap) the step-limit month was never pinned (the cut landed in month 1, the regex took any number) — the test now cuts after 8 actions of a 12-month life and asserts the line's month equals the user's stored `month` and is above 1.
  - `[false]` `[reject]` (blind) the step limit is retried for ever, against the refusal policy — the intent (the orchestrator's task) says a cut seeding stays unfinished; the next run reporting it again is the wanted signal. The `refused` comment now says why the step limit is treated otherwise. (Reversed by the next pass.)
  - `[medium]` `[patch]` (blind) the seed test runs no endless rule and doesn't pin the month — same root as the verification-gap row: month pinned there; an endless rule needs stubs (see the acceptance row).
  - `[low]` `[patch]` (blind) the `refused = True` comment didn't mention the step limit — comment extended.
  - `[low]` `[patch]` (blind, edge) the error said «the scenario's rule never returns None», wrong for a stored-actions scenario — text now «its scenario never ends the run».
  - `[low]` `[reject]` (blind) `month … else 1` names month 1 when the view has no calendar — the same fallback `_seed_request` already logs for such a view (before the start); no reachable case names a wrong month.
  - `[low]` `[patch]` (blind) nothing checks the limit's headroom — the first-seed test now asserts the longest life's action-log rows ×10 ≤ `SEED_MAX_ACTIONS`.
  - `[false]` `[reject]` (blind) the report's meaning changed unrecorded — recorded in Design Notes, the report docstring and the PR text; the before/after `content check` comparison is in the Auto Run Result.
  - `[false]` `[reject]` (blind) spec and diff disagree on `test_seeded_runs.py` — see the acceptance row above.
  - `[low]` `[patch]` (blind) the spec had branch-local port, project and orchestration notes — Verification reworded; the worktree path in the Code Map follows the sibling specs.
  - `[false]` `[reject]` (blind) missing FR/NFR/AD IDs — a fix has no story; the PR text lists FR-32b, FR-58, AD-7 and AD-14.
  - `[false]` `[reject]` (blind) the crisis test checks gate and report separately — both run on the same fixture and the test pins both outcomes cell by cell; the shared function makes the rule one.
  - `[low]` `[patch]` (blind) `crisis_gate`'s docstring repeated the rule — it now points at `crisis_year_covered`.
  - `[false]` `[reject]` (edge) stored-actions scenario blamed on a rule — same as the error-text row, patched there.
  - `[false]` `[reject]` (edge) a «played again» user cut short loses its own hash — the existing, documented rule for any replay stopped midway («finished by the next run, with `testspiller`», `seed_users` docstring, #509); not changed here.

## Auto Run Result

- **Summary:** `seed` stops a seed life after `SEED_MAX_ACTIONS = 2_000` actions with `SeedStepLimitError` naming the email, count and month; the user is finished like after a refusal, its own hash kept (#496). The crisis report reads the gate's `CRISIS_TRIGGER_AGES` and judges cells by the shared `crisis_year_covered` (#499).
- **Files:** `backend/app/cli.py` (limit, error, treated as a refusal); `backend/app/shared/content/check_runner.py` (`crisis_year_covered`, gate uses it); `backend/app/seeded_runs.py` (copy removed, report uses the shared rule); `backend/tests/test_seed.py` (step-limit test, headroom check); `backend/tests/test_content_check.py` (report/gate rule test replaces the table-equality test).
- **Review:** 8 rows patched (2 medium sharing one fix, 6 low), 11 rejected (reasons above), 0 deferred.
- **Follow-up review recommended:** false (the two medium rows are one test-only fix).
- **Verification:** pytest `test_seed.py`, `test_seeded_runs.py` and `test_content_check.py`: 164 passed after the review patches; ruff check/format and lint-imports (5 contracts kept) clean. `content check` before and after: identical except the «took N s» timing line; the REPORT line stays `below_zero: 15 fits, 16 fits, 17 fits, 18 fits, 19 fits; missed_minimum: 18 fits, 19 fits; debt: 18 fits, 19 fits`.
- **Residual risk:** `via fallback` now also covers a year split between own and `general` events; no library has such a year today.

### 2026-12-12 — Review pass (`/code-review` high on PR #518, run by the orchestrator)

- verdicts: 2 findings — high 2, medium 0, low 0, false 0, maybe-false 0
- findings:
  - `[high]` `[patch]` a user cut by the step limit is never finished: the same stop every run, `--if-empty` replays 2 000 actions on every start, login 401 — `SeedStepLimitError` now counts as a refusal (`refused = isinstance(exc, (AppError, SeedStepLimitError))`), `cut_short` removed; the test asserts the user is finished, logs in, and the next `--if-empty` seeds nothing.
  - `[high]` `[patch]` a finished user replayed after `clear-game-data` loses its own hash when the limit cuts its life — same fix: the refusal path restores `final_hash`; the test sets an own hash, deletes the life, replays with the limit and asserts the hash is kept.
