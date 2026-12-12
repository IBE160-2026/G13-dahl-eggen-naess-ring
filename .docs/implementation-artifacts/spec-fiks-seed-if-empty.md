---
title: 'Fiks: seed --if-empty checks the seed users, and finishes a stopped seed'
type: 'bugfix'
created: '2026-12-12'
status: 'done'
baseline_revision: 'cd1b0cdee7f7882dc3d254d43802c4b710a05b10'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** Story 10.5 (#481, c8ec071d) runs `seed --if-empty` in the background while Uvicorn already serves, but `--if-empty` stops when `users` has *any* row (`backend/app/cli.py` `seed_users`), counted only after the kernel and content have loaded. A sign-up before that count (e2e right after `docker compose up --wait` on a slow machine) makes the seed create no `ci-*`/`slutt-*` user, so every `copySeededLife` test fails. A stack stopped during the minute-long seed leaves some users made and others not, or a user's life stopped in an early month, and every later start skips them for good. Found by `/code-review xhigh` of Byggeløkke 3 (`backend/entrypoint.sh:33`).

**Approach:** A seed user gets its usable password (`testspiller`) only after its life has been played to its end; until then its `password_hash` is a fixed bcrypt-shaped sentinel no password matches. `--if-empty` stops only when every seed user exists with a usable password. Any run (with or without `--if-empty`) makes the missing seed users, and deletes and replays from month 1 the life of a seed user still holding the sentinel. A seed user with a usable password is finished and never reset, whatever has been played on it since. The seed stays in the background (10.5, NFR-6).

## Boundaries & Constraints

**Always:** The health check answers at once: the entrypoint still starts the seed in the background and Uvicorn at once. Only rows of seed users (`<scenario>@lifemode.test`) that hold the sentinel are ever reset, and the reset deletes only that user's playthrough (cascading to its action log). A replay plays from month 1 with the same ids (`seed_playthrough_id`, uuid5 request ids), so the result equals a clean run. Every password stays `testspiller`; a user played again after `clear-game-data` gets its old hash back.

**Never:** Move the seed back in front of Uvicorn. Touch any user that isn't a seed user, or delete data of a real account. Reset a seed user with a usable password (an examiner who played `slutt-tap` to the end keeps that life over restarts). Edit `app/seeded_runs.py`, content, or `app/shared/engine/kernel.py`. Add a migration (none is needed).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Sign-up races the seed | a player signs up before `seed --if-empty` reads `users` | every seed user is made; the player's row is untouched | none |
| Seed stopped midway | a seed user with the sentinel and a life stopped in month 3 | `seed --if-empty` (and `seed`) deletes that playthrough and plays the life again from month 1: «`<email>` seeded again: …», at its targets, password `testspiller` | the stopped user can't log in meanwhile (the sentinel matches no password) |
| Played on after the seed | a finished seed user whose life an examiner moved on | `seed --if-empty`: «seeds nothing»; `seed`: «`<email>` exists»; life unchanged | none |
| Everything seeded | every seed user exists with a usable password | `--if-empty` prints one line «… so --if-empty seeds nothing», writes nothing | none |
| After `clear-game-data` | finished seed users without lives | `seed` plays them again (as before); `--if-empty` leaves them | a replay stopped midway leaves the sentinel, so the next run finishes it |

</intent-contract>

## Code Map

Every path is relative to the git worktree `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe\.claude\worktrees\fiks-seed` (branch `fiks/seed-if-empty`); edit and run only there, never in the main checkout `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe` or other worktrees. No commits: the orchestrator commits.

- `backend/app/cli.py:432` `seed_users` -- the `if_empty` count of every `users` row (l. 450-455) is the bug; the per-scenario loop (l. 456-501) inserts the user with `hash_password(SEED_PASSWORD)` before the run. `_play_seed` (l. 357) plays from month 1 with fixed ids; `read_seed_facts`, `target_misses` check targets after it.
- `backend/app/cli.py:1-41` -- module docstring for `seed [--if-empty]`; `:645-650` the `--if-empty` help text.
- `backend/app/shared/api/auth.py:66-73` -- `hash_password`/`verify_password` (bcrypt). `bcrypt.checkpw` raises on a malformed hash, so the sentinel must be bcrypt-shaped (60 chars, `$2b$12$` + 22 salt + 31 checksum chars) to make login answer 401, not 500; checked: `verify_password(x, sentinel)` is False.
- `backend/app/shared/persistence/models/` -- every user-keyed table cascades from `users`; `action_log` cascades from `playthroughs`, so deleting the playthrough clears the replay's request ids.
- `backend/entrypoint.sh:8-14,30-36` -- the comment on the local seed; the command stays `seed --if-empty`.
- `backend/tests/test_seed.py` -- module DB `seed_settings`; `first_seed` fixture (l. 95); `_only(kernel, ...)` builds a kernel with test-only scenarios; `tests/helpers.py` `sign_up`, `avatar_body`.
- `backend/tests/test_entrypoint.py` -- stubbed `python`/`uvicorn`, `_with_background_seed`.
- `README.md:43,85` -- «Testspillere»; `ARCHITECTURE-SPINE.md:256` AD-14 «Migrations and seeding».

## Tasks & Acceptance

**Execution:**
- `backend/app/cli.py` -- add `SEED_UNFINISHED_HASH`; in `seed_users`: under `--if-empty`, read the seed users' rows and stop only when all exist and none holds the sentinel; per scenario, a missing user is inserted with the sentinel, a sentinel user has its playthrough deleted and is played again, a finished user with a life (or `--if-empty`, or no life to start) is skipped, a finished user without a life is set to the sentinel and played again (plain `seed`); after the run and target check, set the final hash (`testspiller`, or the restored old one). Update docstring and `--if-empty` help -- the fix.
- `backend/entrypoint.sh` -- comment: the seed makes the missing or unfinished seed users on every local start -- accuracy.
- `backend/tests/test_seed.py` -- `first_seed` signs up a player through the API first; tests for the stopped seed (a rule raising a `BaseException` mid-life), for a life played on through the API, and the existing «does nothing» test renamed -- the three required cases.
- `backend/tests/test_entrypoint.py` -- every local start runs the seed again -- a stopped seed is finished on restart.
- `README.md`, `ARCHITECTURE-SPINE.md` AD-14 -- describe the new `--if-empty` and the finish-on-restart -- docs follow code.

**Acceptance Criteria:**
- Given a database where a player signed up first, when `seed --if-empty` runs, then every seed user is created at its targets and the player's row is unchanged.
- Given a seed stopped mid-life, when the stopped user logs in, then login is refused; when `seed --if-empty` runs next, then its life is played again to the same actions as a clean run and it logs in with `testspiller`.
- Given a finished seed user whose life was played on, when `seed` or `seed --if-empty` runs, then its playthrough and action log are unchanged.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 30 findings — high 0, medium 7, low 21, false 2, maybe-false 0
- findings:
  - `[false]` `[reject]` (intent) A run that ends in a target miss or a refusal is marked finished and never replayed ("et liv som stoppet før målet sitt") — the run is deterministic (fixed seed, fixed choices or rule, same content), so a replay ends in the same miss; it is reported (CI user: exit 1; examiner: warning while unfrozen). "Stopped" here means a stopped process, which the sentinel covers.
  - `[medium]` `[patch]` (intent) Databases already broken by the 10.5 seed (user stuck in an early month with a usable password) aren't repaired — they can't be told from a life an examiner played on, which the intent forbids resetting. Patched: README «Testspillere» names the repair (`clear-game-data && seed`, or `docker compose down -v`).
  - `[low]` `[reject]` (intent) After `clear-game-data`, `--if-empty` (every restart) leaves the seed users without lives — unchanged from before the fix, so a deliberate clear stays cleared over a restart; README documents `seed` for the replay, and `test_seed_after_clear_game_data_plays_the_lives_again` asserts both.
  - `[low]` `[reject]` (intent) The required cases are tested at `seed_users`, not at the compose/entrypoint surface; the new entrypoint test can't tell the old code from the new — the entrypoint's stubs can't observe a database. Checked for real instead (Verification below): a compose stack stopped mid-seed left `ci-slutt-ekte-seier` unfinished in month 15 with a player signed up meanwhile; the next start printed «seeded again» (month 59) and made the rest; the backend stayed healthy.
  - `[low]` `[reject]` (intent) Seed users are recognised by email alone, so a sign-up with a `<scenario>@lifemode.test` address counts as one — pre-existing (the old seed matched by email too), `.test` is a reserved domain, local/ci only.
  - `[low]` `[patch]` (intent) A reset link used on an unfinished seed user — grouped with the final-write guard below: a password set meanwhile is now kept.
  - `[medium]` `[patch]` (verification-gap) Nothing asserts that a run ending in a refusal or miss still finishes the user — patched: `test_an_examiner_run_refused_warns_while_the_library_is_unfrozen` asserts the hash is usable, login is 204, and the next `--if-empty` seeds nothing.
  - `[medium]` `[patch]` (verification-gap) The sentinel blocks new logins, not existing sessions: on the "played again" path a browser still logged in can act during the replay, and a stopped replay then deletes that play — patched: both the "played again" and "seeded again" branches delete the user's sessions in the same transaction.
  - `[low]` `[patch]` (verification-gap) A stopped "played again" replay loses a custom password (old hash only in memory) — patched the docs (cli docstrings, AD-14): the next run finishes it with `testspiller`.
  - `[medium]` `[patch]` (edge) Two seed runs at once (README's `docker compose exec backend python -m app.cli seed` while the background seed runs): the second sees the sentinel and deletes the first's in-progress playthrough — patched: `seed_users` holds a session-level `pg_advisory_lock(SEED_LOCK_KEY)` for the whole run, so a second run waits.
  - `[low]` `[reject]` (edge) `read_seed_facts` raising after a run leaves the user locked and stops later users on every restart — a raise there is deterministic and `test_seed.py` seeds every user before a merge; before the fix the same raise also aborted the seed.
  - `[low]` `[patch]` (edge) A hard stop leaves the run's `stay_logged_in` session row — patched with the session delete above; the stopped-seed test inserts such a row and asserts it's gone.
  - `[medium]` `[patch]` (edge) Live sessions during a replay — same root cause and fix as the session finding above.
  - `[low]` `[patch]` (edge) A reset link redeemed while the user holds the sentinel is overwritten by the final write — patched: the final update also requires `password_hash == SEED_UNFINISHED_HASH`.
  - `[low]` `[reject]` (edge) A player signed up with a seed address — duplicate of the email-identity finding; rejected for the same reason.
  - `[low]` `[patch]` (edge, claim) "Gets its old hash back" after `clear-game-data` — same as the lost-password finding; docs patched.
  - `[low]` `[patch]` (edge, claim) "Nobody can log in to it or play on it" ignored existing sessions — fixed by the session delete.
  - `[low]` `[patch]` (edge, claim) "Same result as a clean run" with leftover per-user rows — session rows are deleted now; AD-14 says "same playthrough and request ids".
  - `[low]` `[patch]` (blind) The final password write can overwrite a password set meanwhile — same fix as the reset-link finding.
  - `[medium]` `[patch]` (blind) Concurrent seed runs undo each other — same fix as the concurrent-run finding (advisory lock).
  - `[false]` `[reject]` (blind) Logins on an unfinished seed user count as failures and can pause the address — a login on an address with no user counts the same failure (`sessions_api.py:166` counts before the lookup), so the behaviour before a user is finished equals the old behaviour before it existed.
  - `[medium]` `[patch]` (blind) Databases broken by the old bug aren't repaired — same as the intent finding; README patched.
  - `[low]` `[patch]` (blind) A replayed user can lose its old password — same as the lost-password finding; docs patched.
  - `[low]` `[reject]` (blind) Seed users recognised by email alone — duplicate of the email-identity finding.
  - `[low]` `[patch]` (blind) A hard stop leaves the run's session — same fix as the session finding.
  - `[low]` `[reject]` (blind) `test_every_local_start_runs_the_seed_again` adds no coverage — it pins that the entrypoint runs the seed on every start with no condition of its own; the behaviour behind it is covered in `test_seed.py` and by the real compose run.
  - `[low]` `[reject]` (blind) `spec-2-9`, `spec-10-5` and the epics AC still describe the old `--if-empty` — the two specs are records of finished stories (history, not rewritten); the epics AC («Given the local stack starts on an empty database») still holds; this spec, committed with the code, and AD-14 carry the change.
  - `[low]` `[patch]` (blind) README «røres aldri igjen» sits above `clear-game-data && seed` — patched: «Oppstarten rører aldri en testspiller som er ferdig».
  - `[low]` `[patch]` (blind) AD-14 "(same ids, so the same result as a clean run)" — a recreated user gets a new id; patched to "same playthrough and request ids".
  - `[low]` `[patch]` (blind) The sentinel's last checksum character `s` is non-canonical bcrypt base64, so a stricter decoder could raise (login 500) — patched: it ends in `.`, and `test_the_unfinished_hash_is_bcrypt_shaped_and_matches_no_password` checks it directly.

### 2026-12-12 — Review pass (`/code-review high`, PR #509)
- verdicts: 1 finding — high 1, medium 0, low 0, false 0, maybe-false 0
- findings:
  - `[high]` `[patch]` `backend/app/cli.py:554`: `except Exception` made every error a miss, and the final password was written after the target check whatever the cause, so a transient error mid-run (a dropped asyncpg connection, a statement timeout, a deadlock, `OSError`, `DBAPIError`) finished the user with a half-played life for good -- the state this fix removes. This corrects the first pass's `[false]` row on misses: that row holds for a refusal (`AppError`, deterministic), not for other errors. Patched: the password is written only when the run had no error, the error was an `AppError`, or the targets were reached; otherwise the user keeps `SEED_UNFINISHED_HASH`, the seed prints «`<email>` stays unfinished: the next run plays its life again», and the next run plays it again. Test: `test_a_run_cut_short_by_an_error_other_than_a_refusal_stays_unfinished` (a `ConnectionResetError` in month 3: sentinel, login 401; the next `--if-empty` prints «seeded again», reaches the targets, login 204). Docstrings and AD-14 updated.

## Design Notes

Marker choice: the password hash. Considered (a) seeding before Uvicorn -- rejected, it brings back the 10.5 unhealthy-stack problem (NFR-6); (b) a `seeded_at` column or a `seed_runs` table -- needs a migration on the account slice's `users` table and a second piece of state to keep in step; (c) the password. The password wins: the marker and the lock are the same thing, so a user whose seed didn't finish can't be logged into, and hence can't have been played on by anyone -- the one state a reset could destroy is exactly the one no person can reach. A finished user is recognised by any usable hash, so databases seeded before this fix count as finished with no migration. Edge accepted: a reset link (`reset-link`) used on an unfinished seed user marks it finished; local/ci only, and the next `clear-game-data && seed` repairs it. Added in review: a run holds a session-level Postgres advisory lock, so a manual `seed` waits for the background one; locking a user also deletes its sessions; and the final write keeps a password set meanwhile.

## Verification

**Commands:**
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:55432/postgres uv run pytest tests/test_seed.py tests/test_entrypoint.py` -- expected: all pass. On WinError 10055 run the failing test file or test alone (#477).
- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run lint-imports --no-cache` -- expected: clean

**Manual checks (done 2026-12-12, scratch compose project `lifemode-seedfix`, ports 8092/55435, removed after):**
- Stopped mid-seed after a sign-up through the API: the player didn't stop the seed; `ci-slutt-ekte-seier` was left unfinished in month 15. The next start printed «ci-slutt-ekte-seier@lifemode.test seeded again: … month 59», made the rest, and printed «seed: finished in 38 s» with the backend healthy. A third start printed «all 23 seed users exist and are finished, so --if-empty seeds nothing».
- With the patched image, after `clear-game-data`, two `seed` runs at once: the first played all 22 lives again, the second waited for the lock and then printed «exists» for all 23; both exited 0, no user left unfinished.

## Auto Run Result

Status: done

**Change:** `seed --if-empty` reads only the seed users and stops only when all exist with a usable password. A seed user holds the bcrypt-shaped `SEED_UNFINISHED_HASH` until its life has been played to its end, so a seed stopped with the stack is found and played again from month 1 by the next start, while a finished user (whatever has been played on it since) is never reset. The seed stays in the background (10.5, NFR-6).

**Files:**
- `backend/app/cli.py` -- `SEED_UNFINISHED_HASH`, `SEED_LOCK_KEY`; `seed_users` reads the seed users, finishes unfinished ones, deletes their sessions, holds an advisory lock, writes the final hash only over the sentinel; docstring and `--if-empty` help.
- `backend/entrypoint.sh` -- comment on the local seed.
- `backend/tests/test_seed.py` -- sign-up before the first seed; a seed stopped midway; a replay after `clear-game-data` stopped midway; a missing and an unfinished user under `--if-empty`; a finished user played on is never reset; refused run still finishes; the sentinel matches no password.
- `backend/tests/test_entrypoint.py` -- every local start runs the seed again.
- `README.md` («Testspillere») and `ARCHITECTURE-SPINE.md` AD-14 -- the new behaviour, the repair for databases seeded before the fix.

**Review:** 30 findings (medium 7, low 21, false 2). Patched: 4 medium entries (sessions survive the lock, concurrent runs, refused-run finish untested, old databases not repaired) and 9 low (final write overwrite, canonical sentinel, three doc wordings, stale session rows). Deferred: none. Rejected: 10, each with its reason in the Review Triage Log (miss/refusal replay, `--if-empty` after clear, test surface, email identity x3, `read_seed_facts` raise, failed-login pause, entrypoint test, stale story records).

**Follow-up review recommended:** false. Two or more medium entries were patched, but each is now verified: the session delete and the refused-run finish by tests, the advisory lock by the real concurrent run above, the README repair is text. Patched counts by verdict: medium 4, low 9.

**Verification:** `pytest tests/test_seed.py tests/test_entrypoint.py` (APP_ENV=ci, Postgres on 55432): 38 passed. `ruff check`, `ruff format --check`, `lint-imports --no-cache` (5 contracts kept): clean. The manual compose checks above. One earlier run had 3 fixture errors that didn't come back on a rerun (the flaky local case, #477).

**Residual risks:** the full backend suite and e2e weren't run here (CI runs them). A database seeded before this fix can still hold a test player stuck in an early month; README names the repair.

**Follow-up (2026-12-12, `/code-review high` on PR #509):** a run cut short by an error other than a refusal no longer finishes the user; see the second Review Triage Log entry. `pytest tests/test_seed.py tests/test_entrypoint.py`: 39 passed; ruff, format and `lint-imports --no-cache` clean.
