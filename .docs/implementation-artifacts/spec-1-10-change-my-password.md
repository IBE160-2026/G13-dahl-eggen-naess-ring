---
title: 'Story 1.10: Change my password'
type: 'feature'
created: '2026-12-03'
status: 'done'
route: 'dispatch'
baseline_commit: '43363125a94b0411914fb13cd0377a218d87d3b0'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A logged-in player can't change their password; FR-4 promises it, with the current password, the FR-1 length rules and every other device logged out.

**Approach:** Add `PUT /api/account/password` (`{current_password, new_password}`) in `account/api.py`. It reuses Story 1.7's caller read, three-state login counter and limit path, then sets the new hash, deletes the user's sessions and unused reset links, and keeps this device logged in on a new session and cookie. `/meny` gets the mockup's «Endre passord» row and sheet.

Cites: FR-4, FR-1, FR-2, FR-3; NFR-3, NFR-7; AD-4, AD-10, AD-13, AD-18; UX-DR33, the State Pattern "Password wrong". Slice: `account`. Issue #123. Built on Story 1.7 (branch `story/1.7-slett-bruker`, PR #201).

## Boundaries & Constraints

**Always:**
- **Body:** strict `{current_password: str, new_password: str}`. Omitted → `missing`, `null` or another type → `wrong_type`, on that field.
- **Order, one pool connection at a time (AD-4):**
  1. `_read_caller` (1.7): no session or no user → `401`, nothing counted.
  2. `password_error(new_password)` → `422 invalid_input` with `too_short`/`too_long` on `new_password`. Nothing counted, since the current password isn't checked.
  3. `count_login_failure` for (address, network). `paused` → `_end_this_session`, `401`, no bcrypt.
  4. Verify `current_password` (threadpool). Wrong at `at_limit` → `_end_this_session`, `401`. Wrong otherwise → `403 wrong_password` with `fields: [{field: "current_password", code: "wrong_password"}]`.
  5. Right → hash `new_password` (threadpool). Only then the request session: lock `users FOR UPDATE`, re-read this session (`401` if gone), update `password_hash`, delete all the user's sessions (this one too), create a new session for this device with its `stay_logged_in`, delete their `reset_links`, delete the pair's `login_failed` rows. `204` with the new session's cookie (changed in the code review of PR #207).
- Refusals log `code` and `user_id` only, with their own message («password change refused»); success logs «password changed» with `user_id`. Never the password or email.
- **`/meny`:** a row «Endre passord» (`lock` icon, chevron, `aria-haspopup="dialog"`) right after «Kallenavn». It locks while any menu flight is pending.
- **Sheet** «Endre passord» (mockup sheet `passord`):
  - «Passordet du har nå» (`name="current_password"`, `type="password"`, `autocomplete="current-password"`, `required`)
  - «Nytt passord» (`name="new_password"`, `autocomplete="new-password"`, `required`); paste works in both
  - the hint «Minst 8 tegn. Andre enheter logges ut.», the primary «Endre passord» submit and «Avbryt»
- It shares the menu's single flight (`claim`/`release`, like `DeleteAccountSheet`) and is never retried automatically (AD-18).
  - `204` → close the sheet and announce «Passordet er endret.» (`PASSWORD_CHANGED`); stay on `/meny`.
  - `403 wrong_password` → «Feil passord.» on the current field (`aria-invalid`, `aria-describedby`, focus).
  - `422` → `fieldMessage("password", code)` on the field the envelope names, focus on the first.
  - `401` → `reset()`, `LOGGED_OUT_HREF`.
  - Transport → `TRANSPORT_MESSAGE` in the sheet, fields kept; never taken as done or failed.
  - `aborted` → unlock only. Any other refusal → the envelope's message.
  - A message that arrives while the sheet is closed is `announce()`d. Each opening starts with empty fields.
- Regenerate `openapi.json` and `schema.d.ts`; the route declares 401, 403, 422 and 500.

**Never:** no `429` from this route; no new error code; no migration; no email to the player; no client-side length checks; no confirm-new-password field (the mockup has none); no automatic re-send; no game-state change.

**Decisions (2026-12-03, planning):**
- **The path is `PUT /api/account/password`.** The planning docs name none; a separate resource keeps `PATCH /api/account` to the nickname.
- **The row reads «Endre passord», as in the mockup and the 1.7 spec.** `epics.md`'s «Bytt passord» changes to match.
- **The new password is checked before the count,** so a too-short one costs neither a count nor bcrypt.
- **A lost answer shows only the transport message.** No `GET` can tell whether the password changed. A lost success has replaced this device's session, so a retry gets `401` and the login screen, where the new password works (changed in the code review of PR #207; it was «Feil passord.»).

**Decisions (2026-12-03, code review of PR #207, approved by the team):**
- **The session rotates on a change.** This device gets a new session row and cookie, and the old one is deleted with the others. A cookie copied from this device then stops working too, as OWASP's session guidance asks after a credential change. Accepted cost: after a lost success this device is logged out on its next action.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Change | right current, new 8+ chars; 2 devices; a reset link | 204 with a new cookie; new password works, old doesn't; this device logged in on a new session, its old cookie and the other device refused; link gone; nickname unchanged | N/A |
| Wrong current | 1st wrong | 403 `wrong_password` on `current_password`; hash unchanged; one `login_failed` row | N/A |
| Limit reached | 9 earlier failures, wrong again | 401; this session deleted, others kept; login for the address from here → 429 | N/A |
| Paused | pair paused, right current | 401; this session deleted; hash unchanged | N/A |
| Right clears count | 3 failures, then right | the pair's rows gone | N/A |
| Too short / long | new 7 / 129 chars | 422 `too_short` / `too_long` on `new_password`; no count | N/A |
| Missing / null / type | each field omitted; `null`; `5` | 422 `missing` / `wrong_type` / `wrong_type` | N/A |
| No session | no cookie | 401, no count | N/A |
| Revoked meanwhile | session deleted after step 1 | 401; hash unchanged | N/A |
| Logs | any change or refusal | no email or password | N/A |
| Sheet | 204 / 403 / 422 / 401 / transport / aborted | as Always | N/A |
| Single flight | two presses; a logout during a change | one request; rows locked | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/features/account/api.py` -- 1.7's `DeleteAccountRequest` (L84, the strict model), `_limits` (L102), `_refuse_deletion` (L121; generalise to take the log message), `_read_caller` (L128), `_end_this_session` (L148), `delete_my_account` (L309, the order to copy). Add the route in `build_account_router` after it.
- `backend/app/features/account/validation.py` -- `password_error` (L79), as sign-up and reset use it.
- `backend/app/features/account/sessions_api.py` -- `count_login_failure` (three states), `LOGIN_FAILED`; `log_out_everywhere` (L217) deletes sessions and `ResetLink` rows after the lock.
- `backend/app/features/account/models.py` -- `ResetLink`. `backend/app/shared/api/auth.py` -- `hash_password`, `verify_password`, `address_key`, `network_key`.
- `backend/tests/test_delete_account.py` -- the helpers to mirror (`limited_settings`, `ip`, `failures`, `insert_failures`, `assert_not_logged_in`, the lock-order and pool tests); `tests/helpers.py` for `sign_up_body`, `user_row`, `sessions_of`, `assert_refusal`.
- `frontend/src/features/account/DeleteAccountSheet.tsx` -- the sheet to model on (claim/release, `openRef`, focus, notice); `NewPasswordForm.tsx` for `fieldMessage("password", …)`.
- `frontend/src/features/account/MenuActions.tsx` -- rows (L171–200), `claim`/`release`, `loggedOut`; add the row and the sheet.
- `frontend/src/features/account/messages.ts` -- `PASSWORD_CHANGED`, `WRONG_PASSWORD`, `TRANSPORT_MESSAGE`, `LOGGED_OUT_HREF`, `fieldMessage`.
- `frontend/src/shared/api/client.ts` -- add `changePassword(body)` through `send()`, beside `deleteAccount` (L108).
- `frontend/src/shared/ui/Icon/Icon.tsx` -- `lock` exists. `frontend/e2e/delete-account.spec.ts`, `helpers.ts` -- the e2e pattern.
- Mockup `mockups/index.html` L956 (row), L1219 (sheet).

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/features/account/api.py` -- `ChangePasswordRequest` and `PUT /api/account/password`, reusing 1.7's helpers.
- [x] `backend/tests/test_change_password.py` -- every backend matrix row, plus the lock order and a pool test as in 1.7.
- [x] `openapi.json`, `frontend/src/shared/api/{schema.d.ts,client.ts,client.test.ts}` -- regenerate; add `changePassword`.
- [x] `frontend/src/features/account/{ChangePasswordSheet.tsx,MenuActions.tsx,MenuActions.test.tsx}` -- the row and sheet; every frontend matrix row in Vitest.
- [x] `frontend/e2e/change-password.spec.ts` -- sign up on two devices; a wrong current shows «Feil passord.»; change; the other device's next action goes to the login screen; the old login fails, the new works; axe on `/meny` with the sheet open at the four widths.
- [x] `.docs/planning-artifacts/epics.md` Story 1.10 («Endre passord», the path), `epic-1-context.md` -- the notes marked «changed in Story 1.10».

**Acceptance Criteria:**
- Given a clean checkout and `docker compose up --build`, when a player changes their password in `/meny`, then this device stays logged in, the other is logged out, and only the new password logs in.
- Given a PR, when CI runs, then ruff, lint-imports, pytest, the openapi staleness check, `api:check`, ESLint, stylelint, tsc, Vitest and Playwright (three browsers) pass, with no serious or critical axe finding on `/meny` with the sheet open.

### Review Findings

Code review of PR #207 (2026-12-03): Blind Hunter, Edge Case Hunter, Verification Gap, Acceptance Auditor. 20 raw findings: 7 patch (one by the team's call, from the rejected list), 1 defer, 12 rejected. Edge Case Hunter found nothing. All patches applied.

- [x] [Review][Patch] No test shows another user's unused reset link survives a change: dropping the `ResetLink.user_id` filter would pass every test. Give the stranger in `test_only_the_callers_password_changes` a link and assert it is still there after the `204`, as `test_logout.py` does [backend/tests/test_change_password.py:129]
- [x] [Review][Patch] `epics.md` says too-long was «added in Story 1.10», but Story 1.10's separate AC «Given a new password over 128 characters» already covered it before this PR. Drop the parenthetical or point at that AC [.docs/planning-artifacts/epics.md:864]
- [x] [Review][Patch] EXPERIENCE.md has no state row for a password change on 26: the «Passordet er endret.» announcement on `/meny` lives only in the spec and the epic context. Add a «Password changed» row beside «User deleted», as the 1.7 review did [.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/EXPERIENCE.md:213]
- [x] [Review][Patch] The new `deferred-work.md` entry repeats the Story 1.5 `log_in` lock entry. Add the password-change trigger to that entry, as Story 1.7 did, so #185 has one record [.docs/implementation-artifacts/deferred-work.md:73]
- [x] [Review][Patch] `DeleteAccountSheet`'s props still say the flight is «a logout or a delete»; the password change now shares it (the new sheet's and `MenuActions`' comments were updated) [frontend/src/features/account/DeleteAccountSheet.tsx:26]
- [x] [Review][Patch] axe runs only on the empty sheet; the «Feil passord.» state (`aria-invalid`, the error text) is never checked, though the AC asks for no serious finding with the sheet open. Run `expectNoSeriousAxeFindings` after the 403 [frontend/e2e/change-password.spec.ts:95]
- [x] [Review][Patch] This device's session is not rotated on a change, so a cookie copied from it survives. First rejected because the fix edits the frozen Always; the team chose to renegotiate the spec (see Spec Change Log). Delete every session, create a new one with this device's `stay_logged_in`, send its cookie [backend/app/features/account/api.py:489]
- [x] [Review][Defer] A locked submit or row has `aria-disabled` but no `aria-describedby` pointing at the reason, against the Epic 1 rule for locked controls [frontend/src/features/account/ChangePasswordSheet.tsx:220] — deferred: pre-existing; `DeleteAccountSheet`, `NicknameSheet` and the `MenuActions` rows do the same, so it is fixed once for all of them

**Rejected:**
- AA: Pydantic's `missing`/`wrong_type` 422s are not logged as «password change refused» — low: the same as 1.7's deletion; logging them needs a custom validation handler, and no one reads those lines.
- AA: a malformed body without a session gets 422, not 401 — low: already rejected as build triage #5; changing it adds surface.
- AA: AC 2 (CI green) not shown after the rebase — false: Backend, Frontend and the Compose smoke test pass on `a13584c`.
- AA: all reset links are deleted, not only unused ones — false: `reset_api` deletes a link when it is used, so every remaining link is unused.
- AA: «Logg:» commits on the story branch lack `Story 1.10:` — false: «Logg:» is the `sesjonslogg` skill's convention, used throughout `main`.
- AA: spec `done` vs sprint `review` — false: expected until this review sets the status.
- BH: no test sends the old reset token after a change — false: reset-complete only accepts a token found in `reset_links` (`reset_api.py:260`), and the test asserts the user has none.
- BH: the lock-order test skips every `auth_attempts` statement — false: `cleared = max(...)` and `links < cleared` fail if the clear moves above the lock.
- BH: no guidance after a lost answer — rejected: the fix edits the frozen Decision («A lost answer shows only the transport message»).
- BH: no email to the player, no reason given — rejected: the fix edits the frozen Never.
- BH: fallback branches (a 422 naming no known field, a 403 without the field) untested — low: this backend never sends either.
- BH: focus after a successful change untested — false: the shared `Sheet` returns focus to the opener on close (`Sheet.tsx:74`).

## Implementation Notes

- `api.py`: `_refuse_deletion` became `_refuse_for(message, …)`, with `_refuse_deletion` and `_refuse_password_change` as thin wrappers; `_end_this_session` takes the log message. The lock-and-re-read and the clearing of the pair's failures are shared helpers (`_lock_and_reread`, `_clear_failures`) used by both the deletion and the change.
- The new route doesn't use the auth dependency (as 1.7's deletion), so nothing slides the old cookie. Since the code review of PR #207 a `204` carries the new session's `Set-Cookie`, made by `create_session` and `set_session_cookie` as on sign-up and login.
- `ChangePasswordSheet.tsx` announces field errors only when the sheet was closed while the request was out; the envelope's message and the transport message are always shown in the sheet and announced, as in `DeleteAccountSheet`.
- The e2e checks «the other device's next action goes to the login screen» by opening `/meny` on the other context.

## Spec Change Log

- **2026-12-03, hardening (#185):** after the user's lock and the session re-read, `change_password` re-reads the password hash and answers `401 not_logged_in` if it is no longer the hash bcrypt checked, so a current password that stopped being current while bcrypt ran can't set a new one.

- **2026-12-03, code review of PR #207:** the frozen Approach, Always step 5, the lost-answer Decision and the matrix's Change row changed from «the cookie is unchanged» to session rotation. Trigger: Blind Hunter noted that a cookie copied from this device survived the change. The team chose rotation over recording the old behaviour, since FR-4 and the spine say nothing about it and the cost is small. Effect: one new Decision, `api.py` creates a new session, and EXPERIENCE.md's «Password changed» row says a retry after a lost success shows Log in.

## Review Triage Log

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | VG: the paused branch's refusal message is never asserted, in either route | low | patch | Both log tests reach only `at_limit`. The paused tests in `test_change_password.py` and `test_delete_account.py` now assert their own message and not the other route's. |
| 2 | EC: right password, session revoked before the lock leaves a committed `login_failed` row | low | reject | Real, but only when a logout everywhere races the change. Clearing before the refusal would add a write before a raise, against the epic's "raise every refusal before the first write"; 1.7's deletion behaves the same. |
| 3 | EC: a login verifying the old hash unlocked can create a session after the change commits | medium | defer | Pre-existing in `sessions_api.log_in` (no user lock), and it affects the reset too. It needs a lock and hash re-check in login, outside this story. Logged in `deferred-work.md`. |
| 4 | EC: two changes on one session both verify against the pre-lock hash | low | reject | Needs the same player in two tabs submitting at once; both used the then-current password, and the last write wins with a password they chose. A guard adds a branch for a case nobody meets. |
| 5 | EC/BH: a malformed body without a session gets 422, not 401 | low | reject | True (Pydantic validates before the handler), and the same as 1.7's deletion. The field names are public in `openapi.json`, so nothing leaks. Moving validation adds surface. |
| 6 | BH: a retry after a lost 204 is counted as a failure | low | reject | The frozen Decisions accept «Feil passord.» after a lost success; one retry adds one count of ten. |
| 7 | BH: sprint status `in-progress` vs spec `in-review` | false | reject | Build syncs `sprint-status.yaml` when the story finishes (step 5); mid-review the two are expected to differ. |
| 8 | BH: a Story 1.7 note («Brukeren er slettet.») rides in `epic-1-context.md` | low | patch | It is 1.7's review fix that was left uncommitted when PR #201 merged. Kept, and named in the PR body so the trail stays clear. |
| 9 | BH: the 429 test's second pass hits no session | low | patch | True: the first paused refusal ends the session. Each pass now logs in again from a fresh network and asserts the exact `401`. |
| 10 | BH: "the game is unchanged" checked only by nickname and status | low | patch | The success test now compares the `GET /api/game` body before and after. |
| 11 | BH: no test proves the paused path skips bcrypt | low | patch | The paused test now patches `verify_password` and `hash_password` to fail if called. |
| 12 | BH: the lock-order test misses the failures' delete and writes before the lock | low | patch | It now asserts the `auth_attempts` clear comes last and no request-session write precedes the `FOR UPDATE`. bcrypt runs no SQL, so it is outside what the statement log can show. |
| 13 | BH: reset clears the whole address's failures, the change only the pair's | false | reject | The frozen Always pins "delete the pair's `login_failed` rows", as login and deletion do; reset is the outlier by design (the address proved ownership by email). |
| 14 | BH: password-setting writes copied instead of shared | low | reject | Reset ends every session, the change keeps one, and logout everywhere sets no hash; one helper would need flags. No caller is shown to diverge. |
| 15 | BH: no `autocomplete="username"` field for password managers | maybe-false | reject | `/meny` has no email to fill it with, and managers update the saved login from `current-password`/`new-password` on the same origin. Would be low at most; settle by trying 1Password and Chrome on the sheet. |
| 16 | BH: new password equal to the current one is unspecified | false | reject | FR-4 does not forbid it; it succeeds and logs out the other devices, which is harmless. |
| 17 | BH: stale Code Map line numbers in the spec | low | reject | The fix edits this build's spec. |
| 18 | BH: `epics.md` AC names only too-short; double label | low | patch | The AC now names too-long as well (FR-1's bounds). The two labels mark different things (the added route, the renamed row) and stay. |
| 19 | BH: the e2e's second context isn't closed on failure | false | reject | Playwright restarts the worker after a failed test and closes its browser and contexts with it. |

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports && uv run pytest` -- expected: all pass against Postgres 17.
- `cd frontend && npm run lint && npm run format:check && npm run stylelint && npm run typecheck && npm run api:check && npm test` -- expected: all pass.
- `docker compose up -d --build --wait && cd frontend && npm run e2e` -- expected: all pass in three browsers.
