---
title: 'Fiks: egne frø for de seedede løpene og 21c med gratisaktiviteter (#455, #440)'
type: 'bugfix'
created: '2026-12-12'
status: 'done'
baseline_revision: 'fdd4bf228abc439ab95f054d328d194b6eabf1c1'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: ['multiple-goals']
deferred: []
---

<intent-contract>

## Intent

**Problem:** (1) Every seeded run of the content check except the random and same-seed pairs plays on one seed, the reference seed. The engine draws each month's event from `(seed, month, key)`, so the runs land on the same draw index month after month (E-282 in month 28 in 23 of 42 runs) and some events are almost never met. That skews `months_without_event`, `months_without_invitation`, `follow_ups_per_run` and the free-option share the content has to hit (#455). (2) FR-33 says the check reports careless run 21c (worked example 21) with the catalogue's best free activities, as it already does for example 17b's boundary runs; 21c is reported only as a played run without activities (#440).

**Approach:** (1) Each run that used the reference seed gets its own seed: the first seed, from a start derived from the run's name (SHA-256), whose pengegave is `pengegave_min`, so worked example 20's NOK 10,000 gift still holds. Goal 1 and goal 3 of one run share it (same name). The random and same-seed pairs keep their fixed seeds. (2) Add 21c as a set test state (`SetRun`: the summer jobs, part-time 10 h from month 20, full-time 37.5 h from 55, low spending) to `set_results`, and append its ending wellbeing without activities / at the activity limits / with the best free activities, with goals 1/2/3's weights, to the 21c REPORT line.

IDs: FR-9b, FR-17, FR-33, FR-43, FR-46b, FR-55, FR-58; AD-6, AD-7, AD-21. Worked examples 17b, 20, 21, 26.

## Boundaries & Constraints

**Always:** the runs stay deterministic (same seeds and results on every run of the check); a run whose seed search fails is stopped with the reason (AD-7), the others still play; the tests play `test-v1`, never v1; tests that count something from the runs are recomputed, not loosened.

**Never:** change `shared/content` (gates, `waived_gates`, fingerprint: Pakke E), `backend/app/cli.py`, `kernel.py`, the credit/explain/year slices or the test players' seeds; change `content/library/v1/` or any tuning figure (#48); set `frozen` in a manifest; edit a generated file by hand.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Own seed | run «careless a» and «reference» | different seeds, each drawing a pengegave of `pengegave_min` | none |
| Goal pair | «reference» goal 1 and goal 3 | the same seed | none |
| Pairs | random and same-seed pairs | their fixed seeds, unchanged | none |
| Repeat | the catalogue built twice | the same seeds | none |
| Search fails | no seed from a run's start draws `pengegave_min` | that run (both goals) stopped with «the seed search: …»; the pairs and other runs play | caught, never raised |
| 21c set state | v1's config, no activities | worked example 21c's 57 with goal 1's weights | none |
| 21c fills | none / limits / best free | none ≤ best free ≤ limits | none |

</intent-contract>

## Code Map

Paths are relative to the worktree `/Users/saranaess/Documents/IBE160/G13-dahl-eggen-naess-ring/.claude/worktrees/innholdssjekk-fro`.

- `backend/app/seeded_runs.py:134-151` -- `RUN_NAMESPACE`, `REFERENCE_SEED_FROM`, `SEED_SEARCH_LIMIT`: the one seed's search start.
- `backend/app/seeded_runs.py:843-858` `reference_seed` -- the search to generalise per run name.
- `backend/app/seeded_runs.py:868-904` `catalogue(seed)` -- every gift-seeded run takes `seed`; the pairs keep `RANDOM_PAIR_SEEDS`/`SAME_SEED_SEEDS`.
- `backend/app/seeded_runs.py:1493-1510` `seeded_runs` -- the fallback that stops the runs on `REFERENCE_SEED_FROM` when the search fails.
- `backend/app/seeded_runs.py:915-1074` `SetRun`, `MONEY_CHASER_SET`, `BOUNDARY_SETS`, `set_wellbeing`, `set_results` -- add `RUN_21C_SET` here.
- `backend/app/seeded_runs.py:1429-1432` -- the 21c REPORT line; `_set_text` (1483) formats a set run.
- `backend/app/shared/engine/draws.py:33` `draw_index` -- read-only: why one seed means one draw index per month.
- `backend/tests/test_seeded_runs.py` -- `_seed`, `_played`, `test_the_reference_seed_draws_the_smallest_pengegave`, `test_the_month_records_match_the_state_of_a_real_run`, `test_without_a_reference_seed_…` (monkeypatches `reference_seed`), `_records` (`catalogue(1)`), `test_the_reports_name_every_report_of_fr_58`.
- `.docs/planning-artifacts/epics.md` Story 8.11 «As built»; PRD FR-58 «As built» (`prd.md:706`) -- say how the seeds are chosen and that 21c is reported with the fills.

## Tasks & Acceptance

**Execution:**
- `backend/app/seeded_runs.py` -- `run_seed_from(name)`, `gift_seed(game, name)` (replaces `reference_seed`), `catalogue(seeds: Callable[[str], int])`, `seeded_runs` stops only the runs whose search fails; module docstring and comments updated -- #455.
- `backend/app/seeded_runs.py` -- `RUN_21C_SET`, in `set_results`; the 21c REPORT line gains «as a set state (rule 12 alone, no events), goals 1/2/3 without activities / at the activity limits / with the best free activities: …» -- #440.
- `backend/tests/test_seeded_runs.py` -- per-run seeds (distinct, pengegave_min, goal pair shared, pairs unchanged, deterministic), a failed search stops only its run, 21c's set state gives 57 without activities and none ≤ best free ≤ limits; recount anything that breaks.
- `.docs/planning-artifacts/epics.md`, `prd.md` -- an «Updated 2026-12-12 (#455, #440)» note.
- Issues #455 and #440 -- comment with the choice and the line «Valgt i løkka, gruppa kan snu det før frysen».

**Acceptance Criteria:**
- Given v1, when `uv run python -m app.cli content check` runs, then it exits 0 with 0 failed gates, and the 21c REPORT line shows the three fills.
- Given `pytest tests/test_seeded_runs.py tests/test_content_check.py app/shared/tests`, when it runs, then all pass.

## Design Notes

**Why a search per run and not a bare name hash.** The pengegave is drawn from the seed. A bare hashed seed would give each run a different gift (NOK 10,000-30,000), and worked examples 20 and 21 start from NOK 10,000, so the careless runs' goal misses would move with the gift. Searching from a name-derived start keeps the gift fixed and spreads every other draw.

**Why goal 1 and goal 3 share a seed.** They are the same life with the experience taken or not; the seed comes from the run's name, not its key.

**21c as a set state.** As `set_wellbeing` does for 17b's boundary runs: rule 12 alone on the hours set directly (Rule Set note of 2026-11-23), no events, so the best free activities are measurable without a policy that picks them. All three goals' weights, as for the money chaser, since 21c reaches all three goals.

## Verification

**Commands:**
- `cd backend && uv run python -m app.cli content check` -- expected: exit 0, 0 failed gates.
- `cd backend && APP_ENV=local DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode_f1 uv run pytest tests/test_seeded_runs.py tests/test_content_check.py app/shared/tests -q -n auto` -- expected: pass.
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache` -- expected: clean.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 26 findings — high 0, medium 0, low 17, false 8, maybe-false 1
- findings:
  - `[low]` `[patch]` (Verification gap) nothing pins `run_seed_from`'s value, so a changed derivation would move every seed with tests green — the own-seed test now asserts `run_seed_from("reference") == 733_514_056`.
  - `[low]` `[patch]` (Verification gap, other) `SEED_FROM_BOUND`'s comment says «positive», but the start can be 0 — now «non-negative».
  - `[low]` `[reject]` (Intent) no test measures the event spread, only distinct seeds — a spread test would be a statistical test on content; measured instead on v1 (Auto Run Result: E-282 in month 28 in 23 → 2 of 28 gift-seeded runs, distinct events met 34 → 61, E-289 met 0 → 8).
  - `[false]` `[reject]` (Intent) goal 1 and goal 3 share a seed — a recorded choice (Design Notes), not a defect.
  - `[low]` `[reject]` (Intent) the spec lacks the before/after WARN and REPORT lines — the fix is this spec; written under Auto Run Result at finalize, as the task asks.
  - `[false]` `[reject]` (Intent) `test_upcoming.py` pins the old seed instead of recomputing — the test still asserts `game.instalments`; recomputing on the new seeds would drop the family-loan path it checks.
  - `[false]` `[reject]` (Intent) 21c reports three fills, not only the best free one — the same form as the boundary runs, a superset of FR-33's report.
  - `[low]` `[patch]` (Intent) epics 8.11 «As built» kept superseded seed sentences — grouped with the Blind and Edge rows below; edited where they stand.
  - `[false]` `[reject]` (Intent) the diff also changes `seeded_runs()`, `set_results` and `run_reports` — all inside `seeded_runs.py`, the file the task names; no protected file touched.
  - `[false]` `[reject]` (Intent) the diff doesn't show the check runs, tests, e2e search or commit — outside the diff; done (Verification below; `frontend/e2e` has no reference to the changed lines).
  - `[low]` `[patch]` (Blind) the epics paragraph contradicts its own update (reference seed from 20 261 211, the failed-search sentence) — both sentences rewritten in place.
  - `[low]` `[patch]` (Blind) seed-dependent figures not re-measured — epics' reference figures now NOK 106,928 and 102,157 (today's v1); the PRD's 36/40/31 and the «about 10/11 s» runtimes were already stale on main (main gives 36/39/31 and 21 s), not caused here.
  - `[low]` `[reject]` (Blind) nothing shows #455 is fixed — same as the Intent spread row; measured evidence recorded.
  - `[low]` `[patch]` (Blind) no fixed expected value for `run_seed_from` — same fix as the Verification-gap row.
  - `[false]` `[reject]` (Blind) `FAMILY_LENDS_SEED` has no check behind it and its comment names a gone constant — the test asserts `game.instalments`, so a seed that stops lending fails it; the comment names no constant.
  - `[maybe-false]` `[reject]` (Blind) other paths the old seed covered may be gone silently — would need a path-coverage diff of test-v1 runs; if true it is low, since crisis answers, follow-ups and loans have their own slice tests.
  - `[low]` `[reject]` (Blind) a library-wide search failure searches 17 times and lists 34 reasons — only on a broken config; the fix adds a branch.
  - `[low]` `[reject]` (Blind) broad `except Exception` in the seed search — the same AD-7 rule as before («any error stops this run, never the check»), and the reason names the exception type.
  - `[false]` `[reject]` (Blind) a failed run carries a seed nobody played — the record carries the error and is never played; no report prints a seed.
  - `[low]` `[patch]` (Blind) the 21c test pins 1 of 9 published figures — now pins the six config-only figures (57/59/53, 68/70/63); best free reads the library (test-v1 ≠ v1), so it keeps the ordering check.
  - `[low]` `[reject]` (Blind) hard-coded 17 in two tests — fails loudly when a run is added, which is the point of the count.
  - `[false]` `[reject]` (Blind) seed uniqueness is tested only on test-v1 — the seeds depend on the name and the pengegave figures, which v1 and test-v1 share; 17 windows of 500 in 2^31 starts.
  - `[low]` `[reject]` (Blind) the spec has local paths, line numbers, removed names and a stale status — the fix edits this build's spec; status set at finalize.
  - `[low]` `[patch]` (Blind) `SEED_FROM_BOUND` comment «positive» — same fix as the Verification-gap row.
  - `[low]` `[reject]` (Edge) a library with no `pengegave_min` draw searches 17 × 500 — same as the Blind row above.
  - `[low]` `[patch]` (Edge) epics 8.11 keeps the superseded seed rule and old figures — same fix as the Blind epics rows.

## Auto Run Result

Status: done

**Summary.** #455: every run of the catalogue but the random and same-seed pairs has its own seed, the first from a SHA-256 start derived from the run's name (`run_seed_from`) whose pengegave is `pengegave_min` (`gift_seed`, replacing `reference_seed`); goal 1 and goal 3 of a run share it; a failed search stops only that run. #440: careless run 21c is also a set state (`RUN_21C_SET`, example 20's hours on low spending) and its REPORT line ends with goals 1/2/3 without activities / at the limits / with the best free activities.

**Files.** `backend/app/seeded_runs.py` (seeds, 21c set state, report); `backend/tests/test_seeded_runs.py` (seed, failed-search and 21c tests; old seed API replaced); `backend/tests/test_upcoming.py` (new seed API; one extra «NOK 0, family lends» run on the old seed 20 261 283 keeps the family-instalment check, since no new-seed run on test-v1 gets a family loan); `.docs/planning-artifacts/epics.md` (8.11 «As built»), `prd.md` (FR-58 «As built»). Issues #455 and #440 have a comment with the choice and «Valgt i løkka, gruppa kan snu det før frysen».

**Review.** 26 findings: 7 rows patched (all low: seed pinned, comment, 21c pinned, epics sentences and figures), 0 deferred, 19 rejected (8 false, 1 maybe-false, 10 low not worth the complexity or fixed in this spec). Follow-up review: false (no high or medium patched).

**Event spread (#455), v1, the 28 gift-seeded runs.** One seed → own seeds: E-282 in month 28 in 23 → 2 runs; the most common (month, event) E-204 in month 4 in 28 of 28 → E-371 in month 58 in 11; distinct events met 34 → 61; runs meeting E-289 0 → 8, E-285 0 → 13, E-286 8 → 10, E-283 3 → 3.

**Content check, library/v1, before (main `fdd4bf22`).**
```
WARN  library/v1: months_without_event: 14 (at most 1); most in careless e (goal 1): months 13, 16, 19, 22, 25, 28, 31, 34, 37, 40, 43, 46, 49, 52
WARN  library/v1: months_without_invitation: 3 (at most 2); most in random 1b (goal 1) at 19: months 58, 59, 60
WARN  library/v1: follow_ups_per_run: 2.17 (minimum 3); over 42 runs
REPORT library/v1: LK20 aims covered: 4 of 4 (MAT01-06, MAT05-04, SAF01-05, SAK01-01)
REPORT library/v1: reference run, no activities: goal 1 reached (net savings NOK 106,990), goal 2 reached (lowest available from 49 NOK 61,610, debt NOK 0), goal 3 reached (available at 20 NOK 46,415), ending wellbeing 77
REPORT library/v1: second reference run, free activities and the cheapest paid one: goal 1 reached (net savings NOK 102,219), goal 2 reached (lowest available from 49 NOK 58,361, debt NOK 0), goal 3 reached (available at 20 NOK 41,645), ending wellbeing 83
REPORT library/v1: careless runs (worked example 21), net savings at 20: a NOK 63,241, a2 NOK 65,401, a3 NOK 69,020, a4 NOK 69,683, a5 NOK 80,655, b NOK 11,613, d NOK 68,987, e NOK 52,672
REPORT library/v1: free-option share before 18 (NOK 0 run): 3 of 7 events met have two unlocked options with no cost (43 %) (FR-17: at least half)
REPORT library/v1: drawn events left at each game year's last active month (least over the runs): 15: 9, 16: 8, 17: 7, 18: 8, 19: 6
REPORT library/v1: dropped follow-ups (FR-46c): none
REPORT library/v1: ending wellbeing with 1-4 free activities a month: 1: 78, 2: 79, 3: 81, 4: 81
REPORT library/v1: invitations arrived per game year (least / average over the runs): 15: 7 / 11.5, 16: 9 / 11.5, 17: 8 / 10.2, 18: 7 / 13.1, 19: 7 / 8.4
REPORT library/v1: crisis events per trigger and age (rule 8): below_zero: 15 fits, 16 fits, 17 fits, 18 fits, 19 fits; missed_minimum: 18 fits, 19 fits; debt: 18 fits, 19 fits
REPORT library/v1: run 21c (low spending, the gift kept): goal 1 reached (net savings NOK 180,278), goal 2 reached (lowest available from 49 NOK 102,461, debt NOK 0), goal 3 reached (available at 20 NOK 119,703), ending wellbeing 59
REPORT library/v1: worked example 17b's money chaser and boundary runs: set states (rule 12 alone, no events), without activities / at the activity limits / with the best free activities: money chaser (26c) (goals 1/2/3) 34/37/29 / 42/46/37 / 37/41/32; boundary 25 h 68 / 79 / 72; boundary 26 h 41 / 52 / 45; boundary 25 h, low spending 50 / 61 / 54; hollow win (17b) played (hours through hours offers): NOK 415,355, goal 1 reached, ending wellbeing 36/39/31
```

**After (this branch).**
```
WARN  library/v1: months_without_event: 15 (at most 1); most in careless e (goal 1): months 10, 13, 16, 19, 22, 25, 28, 31, 34, 37, 40, 43, 46, 49, 52
WARN  library/v1: months_without_invitation: 3 (at most 2); most in careless a4 (goal 1) at 15: months 10, 11, 12
WARN  library/v1: follow_ups_per_run: 1.88 (minimum 3); over 42 runs
REPORT library/v1: LK20 aims covered: 4 of 4 (MAT01-06, MAT05-04, SAF01-05, SAK01-01)
REPORT library/v1: reference run, no activities: goal 1 reached (net savings NOK 106,928), goal 2 reached (lowest available from 49 NOK 61,525, debt NOK 0), goal 3 reached (available at 20 NOK 46,352), ending wellbeing 82
REPORT library/v1: second reference run, free activities and the cheapest paid one: goal 1 reached (net savings NOK 102,157), goal 2 reached (lowest available from 49 NOK 58,320, debt NOK 0), goal 3 reached (available at 20 NOK 41,579), ending wellbeing 85
REPORT library/v1: careless runs (worked example 21), net savings at 20: a NOK 62,833, a2 NOK 63,850, a3 NOK 68,899, a4 NOK 69,634, a5 NOK 80,281, b NOK 11,506, d NOK 68,935, e NOK 55,196
REPORT library/v1: free-option share before 18 (NOK 0 run): 6 of 11 events met have two unlocked options with no cost (55 %) (FR-17: at least half)
REPORT library/v1: drawn events left at each game year's last active month (least over the runs): 15: 9, 16: 7, 17: 7, 18: 8, 19: 5
REPORT library/v1: dropped follow-ups (FR-46c): E-201 no_fit ×2
REPORT library/v1: ending wellbeing with 1-4 free activities a month: 1: 80, 2: 82, 3: 84, 4: 83
REPORT library/v1: invitations arrived per game year (least / average over the runs): 15: 7 / 10.3, 16: 8 / 12.2, 17: 6 / 11.6, 18: 4 / 10.7, 19: 6 / 11.2
REPORT library/v1: crisis events per trigger and age (rule 8): below_zero: 15 fits, 16 fits, 17 fits, 18 fits, 19 fits; missed_minimum: 18 fits, 19 fits; debt: 18 fits, 19 fits
REPORT library/v1: run 21c (low spending, the gift kept): goal 1 reached (net savings NOK 183,455), goal 2 reached (lowest available from 49 NOK 105,543, debt NOK 0), goal 3 reached (available at 20 NOK 122,879), ending wellbeing 57; as a set state (rule 12 alone, no events), goals 1/2/3 without activities / at the activity limits / with the best free activities: 57/59/53 / 68/70/63 / 62/64/57
REPORT library/v1: worked example 17b's money chaser and boundary runs: set states (rule 12 alone, no events), without activities / at the activity limits / with the best free activities: money chaser (26c) (goals 1/2/3) 34/37/29 / 42/46/37 / 37/41/32; boundary 25 h 68 / 79 / 72; boundary 26 h 41 / 52 / 45; boundary 25 h, low spending 50 / 61 / 54; hollow win (17b) played (hours through hours offers): NOK 415,307, goal 1 reached, ending wellbeing 36/39/31
```

Both: exit 0, 0 schema errors, 0 failed gates, 15 warnings. `months_without_event` 14 → 15 and `follow_ups_per_run` 2.17 → 1.88 move away from their limits, and `dropped follow-ups` now shows E-201 ×2: the shared seed hid them. Careless e's empty active month in almost every quarter is the same under both seeds, so it is content or eligibility, not the seed.

**Verification.** `pytest tests/test_seeded_runs.py tests/test_content_check.py tests/test_upcoming.py app/shared/tests -n auto` (database `lifemode_f1`): 948 passed, before and after the review patches. `ruff check`, `ruff format --check`, `lint-imports --no-cache`: clean. mypy not installed in the worktree venv. `frontend/e2e`: no reference to the changed report lines or seeds.

**Residual risks.** `FAMILY_LENDS_SEED` is a fixed seed in `test_upcoming.py`; a change to test-v1's family odds or draw keys fails that test loudly. The gate figures on v1 now differ from main's, so the content fix must aim at the new figures.
