---
title: 'Story 1.7: Delete my user'
type: 'feature'
created: '2026-12-03'
status: 'done'
route: 'dispatch'
baseline_commit: '888df410a1be21193f4e8e16df6bcaf24b3e3e81'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A player can't delete their user, and nothing removes old sessions, reset links, attempt rows or inactive accounts. FR-44 and NFR-3 promise both.

**Approach:** Add `DELETE /api/account` (`{password}`) in `account`. It checks the password with the login counter, then calls the one `delete_account(session, user_id, kernel)`. That function deletes the user row, so sessions and reset links go by cascade, and then runs the kernel's on-account-deleted hooks. A daily job runner in `shared/jobs` runs `account`'s four cleanup jobs. `/meny` gets a «Slett bruker» row whose sheet confirms and asks for the password.

Cites: FR-44, FR-2, FR-4; NFR-3, NFR-7; AD-4, AD-10, AD-13, AD-15, AD-18, AD-21; UX-DR33, the State Pattern "Password wrong". Slice: `account` + kernel (`shared/engine/kernel.py`, `shared/jobs`). Issue #123.

## Boundaries & Constraints

**Always:**
- **`DELETE /api/account`:** the body is `{password}`, strict (omitted → `missing`, `null` or another type → `wrong_type`). It holds one pool connection at a time (spine AD-4), in this order:
  1. In a short `sessionmaker()` transaction, read the cookie's session (valid JWT, row present, not expired) and its user's email and hash, then close. No session or no user → `401 not_logged_in` before any count. `ExistingSession` is not used.
  2. Call `count_login_failure` for (`address_key(email)`, `network_key`), before bcrypt. It now returns `paused | counted | at_limit` and no longer raises. `at_limit` means the newest `limit` rows, the new one included, span at most the window. Login maps `paused` to `429` itself, with its behaviour unchanged.
  3. Run bcrypt (threadpool). Only then touch the request session `db`, and lock `users FOR UPDATE` first.
  - `paused`, or a wrong password at `at_limit`, → lock the user, delete this session row, `401 not_logged_in`. Deletion never answers `429`.
  - A wrong password otherwise → `403 wrong_password` with `fields: [{field: "password", code: "wrong_password"}]`, nothing deleted.
  - A right password → lock the user, re-read this session (`expires_at > now`); if it is gone, `401`. Then `delete_account`; `None` → `401`. Then delete the pair's `login_failed` rows, clear the cookie, `204`.
  - Add `ErrorCode.wrong_password` («Feil passord.») and `FieldCode.wrong_password`. Refusals log `code` and `user_id` only, never «login refused». No email, password or nickname is logged.
- **`delete_account(session, user_id, kernel, *, inactive_before=None) -> DeletedUser | None`** in `features/account/deletion.py`, the only deletion path:
  - AD-4 order: `users FOR UPDATE` (email, `last_active_at`), then that user's `sessions FOR UPDATE`. No user, or `last_active_at >= inactive_before` → `None`, with nothing deleted and no hook run.
  - Then `DELETE FROM users … RETURNING id`, and then each on-account-deleted hook in `order`, as `hook(session, DeletedUser(user_id, normalized_email, is_test, removed))`, in the same transaction. `is_test` and `removed` are AD-15 contract fields that this story only passes through.
  - Any exception from a hook, `AppError` included, is re-raised as a `RuntimeError`, so `get_db` rolls back (it commits on `AppError`).
- **Kernel (`kernel.py`):** `DeletedUser(user_id: UUID, normalized_email: str, is_test: bool, removed: bool)` (frozen); `OnAccountDeleted = Callable[[Any, DeletedUser], Awaitable[None]]`; `DailyJobRun = Callable[[Any, datetime, Kernel, Any], Awaitable[None]]` (session, now, kernel, settings). Session and settings are typed `Any`, because the engine may not import sqlalchemy or `app.settings`.
  - Entries `OnAccountDeletedEntry(order, owner, hook)` and `DailyJob(name, order, owner, run)` are added with `add_on_account_deleted(order, hook)` and `add_daily_job(name, order, run)`, and kept on `Kernel.on_account_deleted` and `Kernel.daily_jobs`, sorted by `order`.
  - `build()` refuses a repeated hook `order`, job name or job `order`.
  - Copy 1.8's `_owner()` and `Any` lines exactly. No slice registers a hook yet.
- **Jobs:**
  - `shared/jobs/runner.py` provides `run_jobs_once(engine, sessionmaker, kernel, settings, now)` and `job_loop(...)`.
  - `job_loop` sleeps until the next `JOBS_HOUR_UTC` (default 3) and calls `run_jobs_once`. The lifespan starts it only when `JOBS_ENABLED` (default true; the test fixture sets false). On shutdown it cancels the task and awaits it (suppressing `CancelledError`) before `engine.dispose()`.
  - Each job runs in `order`, holding `pg_try_advisory_lock(JOB_LOCK_CLASS, hashtext(name))` (`JOB_LOCK_CLASS = 7001`, a key space of its own) on its own connection from the app pool. A running job uses 2 of the pool's connections. If the lock isn't free, the job is skipped. Unlock in `finally`; if that fails or is cancelled, invalidate the connection.
  - One failing job is logged (name and error type) and the others still run.
  - `account/jobs.py` defines the jobs and `contrib.py` registers them:
    - `account.expired_sessions` (order 10)
    - `account.expired_reset_links` (20)
    - `account.old_attempts` (30): rows older than 24 hours
    - `account.inactive_accounts` (40)
  - The first three are single idempotent deletes, committed by the runner.
  - `account.inactive_accounts`:
    - Its candidates have `last_active_at < :now - make_interval(months => ACCOUNT_INACTIVE_MONTHS)` (default 12) and no session with `last_seen_at >= cutoff`.
    - Each candidate runs in its own transaction through `delete_account(…, inactive_before=cutoff)`.
    - If one fails, it is rolled back, logged (job, error type, `user_id`) and skipped.
- **`/meny`:**
  - A «Slett bruker» row last in the second group, in `--color-danger` text, `aria-haspopup="dialog"`.
  - Every row locks (`aria-disabled`) while a logout or a delete is pending.
  - The `Sheet` («Slette brukeren?») says «E-posten og hele spillet ditt slettes. Det kan ikke angres.».
  - It has the field «Passordet ditt» (`name="password"`, `type="password"`, `autocomplete="current-password"`, `required`; paste works), a danger «Slett bruker» submit and «Avbryt» (mockup `slett`).
  - The danger button variant is the mockup's: the white pill with the ink border and `--color-danger` text. Locked, it takes the locked colours.
  - Single-flight, never retried automatically (AD-18); the locked submit works as in `NicknameSheet`.
  - `204` → `reset()`, `router.replace("/")`.
  - `403 wrong_password` → «Feil passord.» under the field (`aria-invalid`, `aria-describedby`, focus).
  - Transport failure → one `GET /api/game` (AD-18 Fetches):
    - `401` → `reset()`, `/`, no message;
    - otherwise the 1.3 transport message in the sheet, and the submit reads «Prøv igjen». The request is never taken as done or failed. That state lasts while the menu is mounted.
  - `401` → `reset()`. If the previous attempt in this sheet ended in a transport failure and the check after it couldn't decide, go to `/` with no message; otherwise go to `LOGGED_OUT_HREF`.
  - `aborted` → unlock only.
  - Any other refusal → the envelope's message.
  - A message that arrives while the sheet is closed is `announce()`d.
- **`privacy.ts`, "how long":** the `short` becomes «Vi lagrer det til du sletter brukeren, eller til du ikke har spilt på 12 måneder.» (PRD NFR-3 item 5). `privacy.test.ts` then expects «12 måneder».
- **Registrations and schema:**
  - Every registration goes in `backend/tests/kernel_order.txt`, which is created with 1.8's test if 1.8 hasn't merged.
  - Regenerate `openapi.json` and `schema.d.ts`; the route declares 401, 403, 422 and 500.

**Never:** no `429` from deletion; no soft delete; no migration (the cascades exist); no email to the player; no «Endre passord» row (1.10); no client-side password checks; no automatic re-send of a delete.

**Decisions (2026-12-03, planning and spec review):**
- **The route is `DELETE /api/account` with a JSON body.** The planning docs name no path.
- **The route reads the session and user in their own short transaction before counting,** so it never holds two pool connections. Story 1.10 reuses this. The spine's AD-4 discipline line gets a note, «changed in Story 1.7».
- **`is_test` comes from Story 1.8 (PR #191).** If #191 merges first, rebase and read `users.is_test` in the `RETURNING`. Otherwise `is_test=False`, which is true while no test users exist, and this PR's body names the change for #191.
- **Jobs get `settings`:** `run(session, now, kernel, settings)`. The spine's and the epics' job signature are updated, «changed in Story 1.7».
- **A fresh login counts as activity for the inactivity job:** creating a session writes `last_active_at`, and a session's `last_seen_at` counts too (renegotiated in the PR #201 review, see the Spec Change Log).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Delete | right password, 2 devices, a reset link | 204, cookie cleared; user, sessions and link gone; each hook called once | N/A |
| Sign up again | same address after deletion | 204 | N/A |
| Wrong password | 1st wrong | 403 `wrong_password` + field; nothing deleted; one `login_failed` row | N/A |
| Limit reached | 9 earlier failures, wrong again | 401; this session deleted, others kept; login for the address from here → 429 | N/A |
| Paused | pair paused, right password | 401; this session deleted; user kept | N/A |
| Right clears count | 3 failures, then right | the pair's rows gone; account deleted | N/A |
| Revoked meanwhile | session deleted after step 1 | 401; user kept | N/A |
| Missing / null / type | omitted; `null`; `5` | 422 `missing` / `wrong_type` / `wrong_type` | N/A |
| No session | no cookie | 401, no count | N/A |
| Pool | `DB_POOL_SIZE` deletes at once, wrong password | no 500, no stall | N/A |
| Logs | any deletion or refusal | no email, password or nickname | N/A |
| Hooks | orders 20 and 10; one raises `RuntimeError`, one `AppError` | called 10, 20; a raising hook → 500, user kept | N/A |
| Jobs | expired session/link, 25 h attempt, user inactive 12 mo + 1 day, one 12 mo − 1 day (fixed `now`) | the first four go, the last stays; a second run deletes nothing | N/A |
| Job lock / failure | lock held elsewhere; one account's hook raises | job skipped; other accounts still deleted | N/A |
| Active again | `last_active_at` newer after the lock, or a fresh session | not deleted | N/A |
| Sheet ok / 403 | right / wrong | `/` / «Feil passord.», focus, sheet open | N/A |
| Lost | transport, then `GET /api/game` 401 | `reset()`, `/`, no message | otherwise «Prøv igjen» |
| Single flight | two presses; a logout during a delete | one request; rows locked | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/features/account/api.py` -- `build_account_router` (`POST`, `PATCH /api/account`). Add `DELETE` here, copying the strict model, `_refuse` and the `responses=` style. Take `kernel` from `request.app.state.kernel` (1.8 makes it `build_account_router(kernel)`; adapt when merging).
- `backend/app/features/account/sessions_api.py` -- `count_login_failure` (L58; paused rule L103–105) and login's use of it (L156) and clear-on-success (L163). `log_out` (L197) is the lock-then-delete pattern, and `log_out_everywhere` the re-read after the lock.
- `backend/app/shared/api/auth.py` -- `existing_session` (L205: the JWT decode and row check to reuse in step 1), `address_key`, `network_key`, `verify_password`, `clear_session_cookie`, `not_logged_in`.
- `backend/app/shared/persistence/db.py` -- `get_db` commits on `AppError` (L54); `Sessionmaker` for the short transactions.
- `backend/app/shared/api/errors.py` -- the codes. 1.8 adds `sign_up_closed` at the same spot.
- `backend/app/shared/engine/kernel.py`, `registry.py`; 1.8's versions: `git show origin/story/1.8-inviterte-testere:backend/app/shared/engine/kernel.py`, and its `backend/tests/test_kernel_order.py` and `kernel_order.txt`.
- `backend/app/main.py` -- the lifespan (L58). `backend/app/settings.py`, `.env.example`, `backend/tests/conftest.py` (`SETTINGS_ENV`, the `settings` fixture sets `JOBS_ENABLED=false`) -- `JOBS_ENABLED`, `JOBS_HOUR_UTC` (0–23), `ACCOUNT_INACTIVE_MONTHS` (≥1).
- `backend/tests/helpers.py`, `test_logout.py`, `test_login.py`, `test_change_nickname.py` -- the patterns: `sign_up_body`, `unique_email`, `unique_ip`, `user_row`, `sessions_of`, `assert_refusal`, log capture, strict bodies, lock and concurrency tests. Job tests assert only on their own rows.
- `frontend/src/features/account/MenuActions.tsx` -- the rows, the logout single-flight, `loggedOut()`. Add the row there and the sheet as `DeleteAccountSheet.tsx`, modelled on `NicknameSheet.tsx` (field, error, focus, notice, pending, `openRef` + `announce` when closed, `aborted`).
- `frontend/src/shared/ui/Button/{Button.tsx,Button.module.css}` -- add `danger` (mockup `index.html` L129, L173, L213).
- `frontend/src/shared/api/client.ts` -- `deleteAccount(body)` through `send()`.
- `frontend/src/features/account/messages.ts` (`WRONG_PASSWORD`), `privacy.ts` L40, `privacy.test.ts` L20.
- `frontend/e2e/nickname.spec.ts`, `helpers.ts` -- the e2e patterns.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/shared/engine/kernel.py`, `backend/app/shared/tests/test_kernel.py`, `backend/tests/kernel_order.txt` (+ `test_kernel_order.py` if absent) -- the types, registrations and duplicate checks.
- [x] `backend/app/shared/api/errors.py`, `backend/app/features/account/sessions_api.py` -- the codes; the three-state counter, with login unchanged.
- [x] `backend/app/features/account/deletion.py`, `api.py` -- `delete_account` and the route.
- [x] `backend/app/shared/jobs/runner.py`, `backend/app/features/account/{jobs.py,contrib.py}`, `backend/app/main.py`, `backend/app/settings.py`, `.env.example` -- the runner, the jobs and the settings.
- [x] `backend/tests/test_delete_account.py`, `backend/tests/test_jobs.py`, `backend/tests/conftest.py` -- every backend matrix row.
- [x] `openapi.json`, `frontend/src/shared/api/{schema.d.ts,client.ts,client.test.ts}` -- regenerate them and add `deleteAccount`.
- [x] `frontend/src/features/account/{DeleteAccountSheet.tsx,MenuActions.tsx,MenuActions.test.tsx,messages.ts,privacy.ts,privacy.test.ts}`, `frontend/src/shared/ui/Button/*` -- every frontend matrix row in Vitest.
- [x] `frontend/e2e/delete-account.spec.ts` -- sign up; a wrong password shows «Feil passord.»; delete; land on `/`; logging in fails; sign up again with the same address; axe on `/meny` with the sheet open at the four widths.
- [x] Spine (AD-4 discipline line, Jobs row, AD-21 "CLI, jobs, seeds" row), `.docs/planning-artifacts/epics.md` Story 1.7, `.docs/implementation-artifacts/epic-1-context.md` -- the notes marked «changed in Story 1.7».
- [x] `backend/tests/test_change_nickname.py`, the `GET /api/game` test -- issue #188: a user deleted after the session check gets `401` from `PATCH /api/account` and `GET /api/game` (Story 1.6 review, V4 in `deferred-work.md`).
- [ ] PR body -- `Closes #174` (daily cleanup), `Closes #182` (the privacy text matches «Slett bruker»; 1.8's half stays with 1.8, so close only if 1.8 is merged), `Closes #188`; ask 1.9 to check `DELETE /api/account` with a body through the Vercel proxy (#197).

**Acceptance Criteria:**
- Given a clean checkout and `docker compose up --build`, when a player deletes their user in `/meny`, then every device is logged out, the old login fails, and the same address can sign up again.
- Given a PR, when CI runs, then ruff, lint-imports, pytest, the openapi staleness check, `api:check`, ESLint, stylelint, tsc, Vitest and Playwright (three browsers) pass, with no serious or critical axe finding on `/meny` with the sheet open.

### Review Findings

Code review of PR #201 (2026-12-03), after the build's own review (C1–C24 in the Review Triage Log).

- [x] [Review][Patch] A short visit after 12 months doesn't keep the account — A login writes only its session's `last_seen_at` (`users.last_active_at` is written only when the auth dependency slides, at most once a minute). If the player leaves within that minute, the session expires, `account.expired_sessions` (order 10) deletes the row, and `account.inactive_accounts` (order 40), in the same run or the next, sees no fresh session and deletes the account. Decided (2026-12-03): login also writes `users.last_active_at` when it creates the session; update the spine (AD-10, the Sessions text, the Accounts and Jobs rows), `epics.md` and the Implementation Notes so the dependency is no longer called its only writer, and add a test where a login followed by session expiry and both jobs keeps the account (edge) [backend/app/features/account/sessions_api.py]
- [x] [Review][Patch] Nothing confirms a deletion — A `204` calls `onGone("/")` with no `announce()` and no message, so a screen-reader user hears only a page change after an action that can't be undone. Decided (2026-12-03): announce a polite «Brukeren er slettet.» when the player lands on `/`; add the copy to this spec and UX-DR33 (EXPERIENCE.md), with a Vitest case (blind) [frontend/src/features/account/DeleteAccountSheet.tsx:94]
- [x] [Review][Patch] `test_the_runner_releases_every_lock` counts `pg_locks` after the `run_jobs` helper has disposed the engine, and closing the connections drops session-level locks anyway, so removing `await lock.execute(_UNLOCK, key)` keeps every test green. In the app, a later run on another pooled connection would then skip the job every day with only an INFO line. Count the locks before `engine.dispose()`, or run `run_jobs_once` twice on one engine and assert no «job skipped» (verification-gap) [backend/tests/test_jobs.py:286]
- [x] [Review][Patch] The job lock can leak before the `try`: if `await lock.commit()` raises after `pg_try_advisory_lock` returned true, the connection goes back to the pool still holding the lock and the invalidate path is never reached. Move the commit inside the guarded block, or invalidate on any error from the lock call onward (edge, acceptance) [backend/app/shared/jobs/runner.py:69]
- [x] [Review][Patch] The spine's Accounts row still says the 12-month inactivity deletion uses `users.last_active_at` and that "play" means any authenticated request; the Jobs row now also counts a session's `last_seen_at`. Bring the Accounts row in line with whatever the first decision settles (acceptance, blind) [.docs/planning-artifacts/architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md:379]
- [x] [Review][Patch] C11 is only half fixed: after a transport loss, `lost` stays true (as specified), so the reopen reset skips `setNotice(null)` for every later notice too. A loss, then a `500` or another refusal, then close and reopen shows the old server error. Clear the notice on open unless it is `TRANSPORT_MESSAGE`, with a Vitest case (edge, blind) [frontend/src/features/account/DeleteAccountSheet.tsx:67]
- [x] [Review][Patch] `epic-1-context.md` now says "Stories 1.1-1.6 are done; 1.7-1.10 remain.", a status snapshot that goes stale when this PR merges; the sprint status is where status lives. Delete the sentence (blind) [.docs/implementation-artifacts/epic-1-context.md:7]
- [x] [Review][Defer] A login that is mid-bcrypt when a deletion commits inserts a session for a deleted user: a foreign-key violation, `500 internal_error` and an `error` log line, which the daily monitoring alerts on [backend/app/features/account/sessions_api.py] — deferred: pre-existing, `log_in` never locks `users` (E8 in `deferred-work.md`, Story 1.5); deletion is a second trigger, added to that entry.

**Rejected:**
- (acceptance, blind) The spec says `status: 'done'` while sprint-status says `review`, and the PR-body task is unchecked — false: `done` is how the build workflow leaves a spec (1.5 and 1.6 too, and C21); the PR body meets the task.
- (acceptance, blind) The paused branch skips bcrypt, `delete_account` also checks sessions' `last_seen_at`, and `cookie_session_id` was split out, with an empty Spec Change Log — low: the code is right and all three are in the Implementation Notes; the fix would edit this spec.
- (blind) `lost` never resets, so «Prøv igjen» stays after a later `403` — false: the spec says the state "lasts while the menu is mounted".
- (edge) A right password counted, then a `500` from `delete_account` or a hook, leaves the failure counted, and retries pile up — low: needs repeated 500s; login counts the same way, and C9 rejected the same race.
- (blind) `DELETE /api/account` doesn't slide the session, and its session check is hand-written next to `existing_session` — low: the spec forbids `ExistingSession` here (one pool connection, AD-4); 30 minutes of retyping is unlikely; C13 left the shared helper to 1.10.
- (blind) The job loop has no catch-up after a restart across 03:00 and no CLI trigger — low: the next day's run deletes the same rows (C16); a CLI command is new scope.
- (blind) `auth_attempts` rows for the deleted address outlive the deletion, and the privacy text doesn't say so — low: the spec leaves `auth_attempts` alone on purpose; they are keyed by an HMAC, not the address, and the cleanup job removes them after 24 h.
- (blind) `epics.md` Story 1.7 lacks the right-password-while-paused `401` and the lost-response `GET /api/game` — false: the AC already covers the limit ending the session and a lost response that is "not taken as done or failed"; the rest is spec detail.
- (blind) The e2e test checks the other device only through the API, not the «Du ble logget ut» screen — low: the shared 401 handling isn't new here; a test-only gap.
- (blind) Test helpers are imported from `tests.test_logout`, and `new_user`/`kernel_with` are duplicated with different cookie handling — low: test-only; a refactor.
- (blind) Untested: no cookie with a malformed body (`422`), and a session row whose user is gone — low: `422` before `401` is FastAPI's normal body validation; the second state can't happen, since sessions go by cascade with the user.
- (acceptance) The kernel docstring differs from 1.8's wording — low: the code lines match; 1.8's sentence names a CLI parser 1.7 doesn't have; a one-line merge conflict.

## Implementation Notes

- **Paused skips bcrypt.** When the count is `paused`, the answer is the same `401` whatever the password is, so the route ends the session without running bcrypt. The order (read, count, bcrypt, request session) is unchanged for every other outcome.
- **`is_test` is `False`.** #191 had not merged, so `delete_account` passes `is_test=False`. When #191 merges, read `users.is_test` in the `RETURNING` (the PR body names this).
- **Activity is re-read after the lock.** `delete_account(…, inactive_before=…)` returns `None` if `last_active_at` or any session's `last_seen_at` is at or after the cutoff, read after the `users` and `sessions` locks.
- **`cookie_session_id`** was pulled out of `existing_session` in `shared/api/auth.py`, so step 1 reuses the JWT check without the request session.
- **`job` log field** was added to the JSON logger's allow-list for the runner's lines.
- **Local stack:** a compose volume migrated on the 1.8 branch has a different revision `0003` (`0003_playtest` vs `0003_reset_links`) and lacks `reset_links`. Playwright passed on a fresh volume. Both branches use the revision id `0003`, which 1.8 must resolve when it rebases.

## Spec Change Log

- **2026-12-03, PR #201 code review (decided by the reviewer, SE):** login no longer writes only its session. `create_session` also writes `users.last_active_at`, because a visit shorter than one slide lost its only activity mark when `account.expired_sessions` deleted the expired session before `account.inactive_accounts` ran. The auth dependency is no longer the only writer (spine AD-10, Accounts and Jobs rows; `epics.md` Story 1.7; `epic-1-context.md`). Same review: a `204` on deletion announces «Brukeren er slettet.» (UX-DR33).
- **2026-12-06, herding 4 (#244, retro R1, decided by the user, SN):** the frozen 401 rule above (then: "if the previous attempt ended in a transport failure, go to `/`") is narrowed. After a lost delete, a `200` on the one `GET /api/game` proves the user was not deleted, so the next attempt's `401` (a wrong password at the limit, or a logout elsewhere) goes to `LOGGED_OUT_HREF` like any logout. Only a check that couldn't decide (transport or another refusal) lets that `401` mean «deleted» (`/`, no message). Reason: a false «deleted» breaks the privacy promise (FR-44, NFR-3), while a false «logged out» (a delete still running on the server that committed after the check) is only confusing. This reverses triage C10 below. `epics.md` Story 1.7 is updated in the same branch; see [spec-gh-244-herding-sesjonslogg-issues-4.md](spec-gh-244-herding-sesjonslogg-issues-4.md).
- **2026-12-08, herding 5 (#242, retro A2, approved by the user, Myggsaa):** the frozen 401 rule above now says what herding 4 decided: the previous attempt ended in a transport failure *and the check after it couldn't decide*. Until now only this log carried the narrowing, so the frozen block disagreed with the code. The code is unchanged, and the matrix row «Lost» stays (its check answers `401`). See [spec-gh-273-herding-sesjonslogg-issues-5.md](spec-gh-273-herding-sesjonslogg-issues-5.md).

## Review Triage Log

| # | Finding (spec review, 2026-12-03) | Verdict | Action |
|---|---|---|---|
| 1 | The route holds two pool connections (`ExistingSession`, then the counter) | high | verified against spine L116. The session and user are read in a short transaction first; a pool test is added |
| 2 | A hook raising `AppError` doesn't roll back (`get_db` commits) | high | verified db.py L54. Re-raised as `RuntimeError`; both cases tested |
| 3 | No re-read of this session after the `users` lock; the limit path deletes without locking | medium | the route locks, then re-reads; the limit path locks first |
| 4 | `kernel_order.txt` not mentioned | medium | added to the tasks |
| 5 | The job loop starts in every test | medium | `JOBS_ENABLED`, `run_jobs_once`, cancel and await before dispose |
| 6 | "No `GET /api/game` after a lost delete" contradicts AD-18 Fetches | medium | verified spine L302. One `GET /api/game` decides; 401 → `/` |
| 7 | Kernel types must avoid sqlalchemy and settings | medium | the types are spelled out with `Any` |
| 8 | More merge spots with 1.8; the `is_test` rule binds only this PR | medium | rebase if #191 merges first; otherwise the PR body names the change |
| 9 | The at-limit expression is undefined; the pause logs «login refused» | medium | a three-state result; deletion logs its own code |
| 10 | One failing account blocks the inactivity job | medium | a transaction per account; failures are skipped and logged |
| 11 | A pooled lock can leak; one key space with login | low | the two-int lock; invalidate on a failed unlock |
| 12 | Month arithmetic by hand; a fresh login isn't activity | low | `make_interval` in SQL; a session's `last_seen_at` counts |
| 13 | `privacy.test.ts` forbids «12 måneder»; no copy given | low | copy given; the test is flipped |
| 14 | The danger button in the mockup is a white pill with red text | low | specified |
| 15 | Pending behaviour: the sheet closed, concurrent logout, `aborted` | low | every row locks; a closed-sheet message is announced; `aborted` unlocks |
| 16 | "After a transport failure" is ambiguous | low | "the previous attempt in this sheet" |
| 17 | Registration in `jobs.py` vs `contrib.py` | low | `jobs.py` defines, `contrib.py` registers; names and orders listed |
| 18 | The count is cleared before a possible 401 | low | cleared after `delete_account` |
| 19 | DELETE with a body through the Vercel proxy is unchecked | low | deferred: 1.9's manual checks (1.9 owns the playtest proxy); named in the PR body |
| 20 | `removed` and `is_test` are over-specified | low | marked as pass-through contract fields |

| # | Finding (code review, 2026-12-03) | Verdict | Action |
|---|---|---|---|
| C1 | Gap: `at_limit`'s window check is untested; every test inserts failures inside the window | medium | patch: a test with the oldest counted failure outside the window → 403, session kept |
| C2 | Gap: the real `job_loop` is never run by a test | medium | patch: a test with `sleep` and `run_jobs_once` stubbed; a failing run doesn't end the loop |
| C3 | Gap: the «Dette lagrer vi» link's `preventDefault` while pending is never clicked | low | patch: the single-flight test clicks it and asserts `defaultPrevented` |
| C4 | Gap: the runner's invalidate-on-failed-unlock path is untested | low | defer (deferred-work.md): injecting an unlock failure into a pooled connection is awkward |
| C5 | `DB_POOL_SIZE=1` starves the jobs (lock + session need 2 connections) | low | reject: default and compose use 5; the spec chose the lock's own connection; a guard adds a branch for a config nobody uses |
| C6 | An early timer wake runs the jobs twice | low | reject: every job is an idempotent delete, so a second run deletes nothing |
| C7 | A huge `ACCOUNT_INACTIVE_MONTHS` overflows `make_interval` | low | patch: `le=1200` |
| C8 | A failed rollback in the inactivity job skips the remaining accounts | low | reject: the runner logs the job failure and the next day retries; a guard adds complexity for a lost connection |
| C9 | Right password but session gone after the lock leaves the counted failure | low | reject: a race that adds one row; the spec (row 18) clears only after `delete_account` |
| C10 | After a lost delete, a retry at the limit sends the player to `/` with no message | low | reject: follows the spec's 401 rule; needs a transport loss and the limit together; telling them apart needs a new server code |
| C11 | Reopening the sheet shows the previous attempt's notice | low | patch: cleared on open unless the transport state holds |
| C12 | `epic-1-context.md` dropped epic-wide rules 1.8–1.10 need (AD-1, AD-11, AD-12, settings, CSP) | medium | patch: the epic-wide sections restored next to the 1.7 material |
| C13 | 1.10's reuse isn't extracted into a helper | low | reject: 1.10 extracts it when it needs it; no second caller yet |
| C14 | A limit-ended 401 shows «Du ble logget ut» while login will answer 429 | low | reject: the spec sends it to `LOGGED_OUT_HREF`; the next login shows `LOGIN_PAUSED` |
| C15 | The privacy text promises 12 months while the settings can change it | low | patch: `.env.example` and `settings.py` say the text must change with them |
| C16 | The jobs log no counts; a missed day is silent | low | reject: not asked for; the next day's run deletes the same rows |
| C17 | Job failure logs give only `RuntimeError` | low | reject: no hook is registered in Epic 1; logging the message could carry database values (NFR-3) |
| C18 | No real concurrent-delete test; `deleted is None` unreachable | low | reject: the `users` lock and session re-read serialise it; the branch is defensive |
| C19 | `kernel_order.txt` lacks job names and empty points | false | the spec says copy 1.8's format; changing it would conflict with #191 |
| C20 | The 24 h attempt age is fixed while the windows are settings | low | reject: PRD and spec fix 24 h; the default windows are well inside it |
| C21 | Spec `in-review` vs sprint `in-progress` | false | the sprint status is synced when the review ends |
| C22 | `epics.md` calls the new route a change | low | patch: «added in Story 1.7» |
| C23 | The 401s that end a session leave the cookie | low | reject: the dead JWT answers 401 everywhere, as after any revoked session |
| C24 | Duplicate comments in `DeleteAccountSheet.tsx`; an over-long comment line in `MenuActions.tsx` | low | patch |

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports && uv run pytest` -- expected: all pass against Postgres 17.
- `cd frontend && npm run lint && npm run format:check && npm run stylelint && npm run typecheck && npm run api:check && npm test` -- expected: all pass.
- `docker compose up -d --build --wait && cd frontend && npm run e2e` -- expected: all pass in three browsers.
