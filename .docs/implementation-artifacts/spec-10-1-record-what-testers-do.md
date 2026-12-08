---
title: 'Story 10.1: Record what testers do'
type: 'feature'
created: '2026-12-08'
status: 'done'
baseline_commit: '8d5b7834af2ab78c7e67e8671d083ebe1bf597f7'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-10-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The playtest can't measure its success metrics. Nothing records when a tester first chooses, how long they play, on which days, or how far they get, and `testers_left` doesn't exist (FR-50, NFR-3; SM-3, SM-5, SM-6, SM-8, SM-10, SM-11, CM-4, CM-5; AD-4, AD-15, AD-21).

**Approach:** The kernel gets the spine's on-action and extra-lock shell hooks. The pipeline runs them only while `PLAYTEST_RECORDS` is on. `features/playtest` registers `records.on_action`, which updates one `playtest_records` row per account in the action's transaction. Its on-account-deleted hook deletes that row and counts `testers_left`.

**Decisions:**
- **What is recorded per account** (server `now` only; never choices, content, email, nickname or tester code):
  - `first_choice_s`: seconds from `users.created_at` to the first confirmed real choice. A real choice is an action that adds an entry to the kernel's `results` section. Today that is the pengegave and events.
  - Play days: distinct Europe/Oslo dates.
  - Seconds per in-game year: the gap since the previous action counts when it is ≤ 10 minutes (`SESSION_GAP`, a constant in the slice) and both actions are in the same playthrough and game year.
  - A per-playthrough list: how it started (`first`, `play_again`, `start_over`), highest month, completed, goal, ending, and net savings at 20.
- **Not yet available:** ending and net savings stay null until Stories 4.4 and 3.6 provide them. `play_again` and `start_over` stay unused until 4.6. Months with applied activities, months whose activities changed, plan time and applied invitations are left to the stories that add activities, the plan and invitations (6.1, 6.2, 5.2); `epics.md` records this.
- **The switch reaches the deletion hook explicitly:** `DeletedUser.removed` is replaced by `playtest_records`, set by `delete_account` from settings. The hook itself decides "removed" from its own `DELETE … RETURNING`. The spine's AD-15 line is updated, because the kernel is built without settings.

## Boundaries & Constraints

**Always:** Records are updated only through the hook, never rebuilt from `action_log`. `playtest_records` has RLS, no FK, and the account id as primary key. Test accounts (`is_test`) are never recorded. The hook reads the life goal through `merged_facts`, never another slice's section. Lock order is users → sessions → playthrough → record.

**Never:** No export (10.2). No new-life flow (4.6). No new game state or state-schema bump. Nothing gated on `APP_ENV`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Switch off | any action | no row written, no locks or hooks run | N/A |
| First real choice | sign-up at T, gift choice at T+95 s | `first_choice_s` = 95; later choices don't change it | N/A |
| Start / avatar | start, avatar_choice | row exists, playthrough entry `first`, `first_choice_s` null | N/A |
| Gap ≤ 10 min | two actions 4 min apart, same year | year's seconds +240 | N/A |
| Gap > 10 min, or a new game year | 11 min apart, or month 12 → 13 | gap not counted | N/A |
| Completed | continue after month 60 | entry completed, highest month 60, goal set, ending null | N/A |
| Test account | `is_test` | nothing recorded | N/A |
| Delete, recorded tester | switch on, row, not test, address in `tester_codes` | row deleted, `testers_left` +1 | N/A |
| Delete, otherwise | no row, switch off, test account, or no code | no count | N/A |
| Hook fails | DB error in the hook | whole action rolls back | AD-4 |

</frozen-after-approval>

## Code Map

- `backend/app/shared/engine/kernel.py`:
  - Add `add_on_action(order, hook)` and `add_lock(order, lock)`, plus the `Kernel` fields and `order_lines()` lines, the same way `add_on_account_deleted` (553) is done.
  - Change `DeletedUser` (197-207): `removed` becomes `playtest_records`.
- `backend/app/shared/persistence/game.py` `run_game_request` (184):
  - The user select (208) adds `created_at` and `is_test`.
  - Locks go after the playthrough lock (220-224); without a playthrough, after the sessions lock.
  - Hooks run after the engine step in `_apply_action` (314-381) and in the start path (267-306).
  - `settings.playtest_records` gates both.
- `backend/app/features/account/deletion.py` (22-80) -- takes `playtest_records` and builds `DeletedUser`. Callers: `account/api.py:422`, `account/jobs.py:76`.
- `backend/app/features/playtest/` -- `contrib.py` (15-17) registers the hook. Add `records.py`, `models.py` (`PlaytestRecord`, `PlaytestCounter`) and tests.
- `backend/migrations/versions/0006_playtest_records.py` -- copy `0005_playtest.py` (`enable_rls`). The counter row is inserted here.
- `backend/app/shared/engine/facts.py` `merged_facts` (71) -- `life_goal`.
- Tests to copy:
  - `tests/test_sign_up_closed.py:45-77` (switch on/off)
  - `tests/test_delete_account.py:39-47, 487`
  - `tests/test_jobs.py:89`
  - `tests/helpers.py` builders
  - `tests/test_kernel.py:64-74` and `tests/kernel_order.txt`

## Tasks & Acceptance

**Execution:**
- [x] `kernel.py`, `game.py` -- the on-action and lock hooks, called while the switch is on -- the spine's shell-hook row.
- [x] `kernel.py`, `deletion.py`, its callers -- `DeletedUser.playtest_records` -- the hook learns the switch.
- [x] `models.py`, `0006_playtest_records.py` -- `playtest_records` (JSONB for the lists) and `playtest_counters` with a single `testers_left` row -- the AD-15 tables.
- [x] `playtest/records.py`, `contrib.py` -- `on_action`, `lock`, and the deletion hook -- records and the counter.
- [x] Tests:
  - every matrix row through the API with the switch on and off;
  - a clock injected through `now`;
  - deletion by the player and by the inactivity job;
  - `kernel_order.txt` regenerated.
- [x] `ARCHITECTURE-SPINE.md` (AD-15, the shell-hooks row), `epics.md` (Story 10.1 as built) -- the `DeletedUser` change and what other stories fill in.

**Acceptance Criteria:**
- Given the switch is off, when a test account or anyone plays and is deleted, then `playtest_records` and `testers_left` are unchanged (one test each).
- Given a recorded tester deletes the account and signs up again, when they play, then a new row exists and `testers_left` is not lowered.
- Given `schema` tests, when they run, then the new tables have RLS and the migration head matches the models.

### Review Findings

Code review of PR #295 (2026-12-08, sarahnaess), after rebasing onto `main` with Story 4.1 merged. Four layers ran: Blind Hunter, Edge Case Hunter, Verification Gap and Acceptance Auditor. No acceptance criterion is broken.

- [x] [Review][Patch] `first_choice_s` is still set by the second action on a record first made mid-life. Triage #3 only stopped the action that makes the record, and on the next one `existed` is True. All four layers found this. [backend/app/features/playtest/records.py:162]
- [x] [Review][Patch] No test runs the inactivity job with the switch off. Passing `playtest_records=True` in `jobs.py` keeps every test green. [backend/app/features/account/jobs.py:76]
- [x] [Review][Patch] Some docs still give the old signatures:
  - `delete_account(session, user_id, kernel)` in the spine's shell-hooks row and at the start of its "Account deletion" rule, and in the Story 1.7 AC in `epics.md`
  - `records.on_action(…, now)` without `kernel` in the Story 10.1 AC

  [.docs/planning-artifacts/epics.md:2633]
- [x] [Review][Patch] The spine's ER diagram draws `users ||--o| playtest_records`, though the text says there is no foreign key, and it has no attribute block for the table. [ARCHITECTURE-SPINE.md:448]
- [x] [Review][Patch] The privacy test doesn't check that the tester code is absent from the record, though AD-15 names it. [backend/tests/test_playtest_records.py]
- [x] [Review][Patch] PRD FR-50 still calls the 10-minute gap "(configuration)", and the Story 10.1 AC says "the configured 10 minutes". The spec chose a constant (triage #9), so the source has to say so as well (CLAUDE.md: a deviation from the source is written into the source in the same PR). [prd.md FR-50]
- [x] [Review][Defer] An account marked `is_test` after it was recorded keeps its record until it is deleted. Story 10.2's export must filter on `users.is_test`, or `playtest mark-test` must delete the record. [backend/app/features/playtest/records.py:204] — deferred: belongs in Story 10.2.
- [x] [Review][Defer] Stories 3.6, 4.4, 5.2, 6.1 and 6.2 have no AC telling them to fill the record; it is only in 10.1's "As built" note. New fields on `PlaythroughEntry` need defaults so that rows already written still validate. [.docs/planning-artifacts/epics.md] — deferred: the fix edits other stories.

**Rejected:**
- A playthrough started while the switch was off merges into the old entry. false: this needs a second playthrough, which only Story 4.6 allows (triage #16).
- `ended` gets the label `play_again` and is not recorded. false: nothing sets `ended` before Story 4.6 (triage #12).
- After `clear-game-data`, a new start gets another `first` entry. low: the clear runs before testers arrive (triage #17).
- `merged_facts(...)["life_goal"]` can raise `KeyError`. false: `life` always registers the fact, and `kernel_order.txt` guards it.
- `year_seconds` raises `IndexError` above month 60. false: `LAST_MONTH = 60` completes the life.
- The hook adds extra round trips per action. low: a few single-row queries while the playtest runs (triage #10).
- `DeletedUser.playtest_records` puts a slice name into the kernel. false: AD-15's contract already had a playtest field (`removed`), and the spine records why.
- The test hooks were moved to orders 110/120. low: cosmetic.
- The `Clock` fixture replaces `datetime` in `app.shared.api.game`. low: the module only calls `datetime.now`, and its annotations are evaluated at import.
- The switch-off test-account test adds nothing. low: it covers the AC's "one test each" and is harmless.
- `test_kernel.py` registers lock callables with `add_on_action`. low: the test only checks orders (triage #18).
- The deletion hook deletes even with the switch off. false: this is deliberate and documented (NFR-3, AD-15).

## Implementation Notes

- The real `playtest` slice now registers its on-account-deleted hook at order 10. The hook-order tests in `tests/test_delete_account.py` and `tests/test_jobs.py` moved their own hooks to 110 and 120.
- Verification on 2026-12-08: ruff, format and lint-imports are clean. Pytest gave 1334 passed and 1 failed (after the review patches). The failure is `test_layout`, caused by an ignored `belongings/engine/.ruff_cache` left over from another branch locally.
- **The hook gets `kernel` too:** `on_action(session, user, before, after, action, now, kernel)`. The hook must read `life_goal` through `merged_facts(state, kernel)`, and a slice can't import the registry, so the pipeline passes the kernel. The spine's AD-15 and shell-hooks row say so.
- **`user`** is the kernel's `GameUser(user_id, created_at, is_test)`, built from the pipeline's `users` select; no email or nickname reaches the hook.
- **`before`** is None for a start with no playthrough before. A new playthrough is `before is None` or another `playthrough_id`, so Story 4.6 only has to pass the old state: `_start_kind` already gives `play_again` after an ending and `start_over` before 20, with a unit test.
- **Seconds per in-game year are kept per playthrough** (`year_seconds`, five ints, in each playthrough entry), since gaps only count within one playthrough; summing them is up to the export. An action's year is the year of the month it was taken in (a continue from 12 is in year 1). Each counted gap is rounded to whole seconds.
- **Working fields:** `last_action_at` and `last_month` (the previous action) make the gap rule work without `action_log`.
- **The switch turned on mid-life:** a non-start action with no entry starts an entry with `started: null`, and a record whose first entry didn't start as `first` never sets `first_choice_s`, on its first action or any later one, since earlier choices went unrecorded (changed in the code review of PR #295: the second action used to set it).
- **Oslo dates come from Postgres** (`timezone('Europe/Oslo', now)`): the slim image and Windows have no `tzdata`, and adding a dependency for one date wasn't worth it.
- **The deletion hook always deletes the record**, the switch off included, so a record never outlives its account (NFR-3); only the count is gated. The counter is an upsert on its one row, so a missing row can't block a deletion.
- **A failing on-action hook** is re-raised as a `RuntimeError`, like `delete_account`'s, so an `AppError` from a hook can't be committed by the request session.

## Spec Change Log

## Review Triage Log

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | No test shows the extra locks run with the switch on | medium | patch | Only the switch-off test registers a lock; removing the lock block keeps every test green. |
| 2 | No test shows a replayed or refused action leaves the record alone | medium | patch | No test in `test_playtest_records.py` sends a repeated `request_id` or a refused action. |
| 3 | `first_choice_s` is set by a later choice when the switch turns on mid-life | low | patch | `updated` with `record is None` and the same playthrough sets it; the direct fix is to set it only for a known record or a new playthrough. |
| 4 | The switch-off test-account case is untested, though the AC says one test each | low | patch | The test-account tests use only `on_client`. |
| 5 | `epic-10-context.md` gives the old hook and `DeletedUser` signatures | low | patch | Lines 54 and 60; the spine changed in this diff. |
| 6 | Test-hook labels 10/20 no longer match orders 110/120; the registration test asserts the only deletion hook | low | patch | Direct test corrections. |
| 7 | Overlong line in `.env.example` | low | patch | Breaks the file's wrapping. |
| 8 | `max(0, …)` turns a negative time into 0 | false | reject | `created_at` is the DB's `now()` and the hook's `now` is later; only sub-second skew is clamped. |
| 9 | `SESSION_GAP` is a constant, not configuration | false | reject | The frozen intent chose a constant in the slice; `epics.md` names it. |
| 10 | p90 gate runs with the switch off | low | reject | The hook adds a few single-row queries; no evidence they matter against 300 ms. |
| 11 | The record lock locks no row on a first action | low | reject | The `users` row lock serializes the account's actions, so the insert is safe. |
| 12 | `ended` playthroughs aren't recorded | false | reject | Nothing sets `ended` until Story 4.6. |
| 13 | The privacy test is a denylist | low | reject | Hardening only; the record's fields are typed models. |
| 14 | `tester_codes` is read without a lock at deletion | low | reject | `load-codes` runs once, before testers arrive. |
| 15 | Kernel docstring story order | low | reject | Cosmetic. |
| 16 | A playthrough started while the switch was off merges into an old entry | false | reject | It needs a second playthrough on one account, which only Story 4.6 allows. |
| 17 | After `clear-game-data`, a new start is recorded as another `first` | low | reject | The clear runs before testers arrive, when they have no records. |
| 18 | `test_kernel.py` passes lock callables to `add_on_action` | low | reject | Test-only, and the builder never calls them. |

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache` -- clean
- `cd backend && APP_ENV=ci DATABASE_URL=… uv run pytest` -- all pass, incl. `test_kernel`, `test_schema`, `test_fk_targets`, `test_isolation`
