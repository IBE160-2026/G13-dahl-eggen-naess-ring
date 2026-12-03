---
title: 'Story 1.4: Log in, stay logged in and log out'
type: 'feature'
created: '2026-12-01'
status: 'done'
route: 'dispatch'
baseline_commit: '6b0cbc1e79ac7ff64e7a86556dbbc06bef95e09b'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/EXPERIENCE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A player can sign up but can't log in again, sessions never slide, and there is no way to log out. That matters most on a shared school PC: FR-2 and FR-5 promise a player can come back on any device and leave it safely.

**Approach:** Add login (`POST /api/session`) with a per-(address, network) failure pause, logout (`DELETE /api/session`) and logout everywhere (`DELETE /api/sessions`) in the `account` slice. Extend `current_session` with sliding expiry, re-issuing the cookie and writing `last_active_at`. In the frontend, add `/logg-inn`, a `/meny` with the two logout rows, the entry check on `/`, `/logg-inn` and `/ny-bruker`, and the 401 → `/logg-inn` rule on game routes.

Cites: FR-2, FR-5 (FR-3 and FR-44 only as hooks for 1.5 and 1.7); NFR-2, NFR-3, NFR-7; AD-4, AD-10, AD-13, AD-14, AD-17, AD-18, AD-20, AD-21; UX-DR33, UX-DR36. Slice: `shared` (auth dependency) + `account`.

## Boundaries & Constraints

**Always:**
- Login request `{email, password, stay_logged_in}`, strict and all required (omitted → `missing`, `null` or another type → `wrong_type`). Email goes through the 1.3 `normalize_email`. Success: `204`, a new session row and cookie exactly as in sign-up. A wrong password, an unknown address or a malformed address all get `401 login_failed`, `fields: []`. An unknown address is verified against a dummy bcrypt hash (`DUMMY_HASH`, computed at import), so it does the same work. An address that fails 1.3's `is_valid_email` (lone surrogate, NUL, …) is counted the same way, skips the user lookup and checks the dummy hash, so it never reaches Postgres or causes a `500`. `hmac_key` encodes with `surrogatepass`. bcrypt (verify and dummy) runs in `run_in_threadpool`.
- Failure pause: `address_key` = `hmac_key("addr:<normalized email>")`, plus 1.3's `network_key`. The advisory-lock key is `login:<address_key>:<network_key>`, distinct from sign-up's. In its own short transaction committed before bcrypt (AD-4 exception), the request reads the pair's newest `LOGIN_FAILURE_LIMIT` `login_failed` rows (`ORDER BY created_at DESC LIMIT :limit`). It is refused with `429 rate_limited`, `fields: []`, when there are `limit` rows, `rows[0].created_at > now − LOGIN_PAUSE_MINUTES` and `rows[0] − rows[-1] ≤ LOGIN_FAILURE_WINDOW_MINUTES`. That is a pause of the full pause length after the failure that reached the limit. Otherwise the transaction inserts one `login_failed` row up front. A successful login deletes every `login_failed` row for the pair. A refused (`429`) request inserts nothing. The defaults are 10, 15 and 15 (settings). The network comes only from `X-Client-IP`. The count-and-pause step is one function in `account` (`count_login_failure`), so 1.7 and 1.10 can count `wrong_password` with it (AD-10).
- Auth dependency: it keeps 1.3's checks. When `now − last_seen_at ≥ 60 s`, it locks `users … FOR UPDATE` first and re-reads this session (AD-4); if the session is gone or expired → `401 not_logged_in` with nothing written. Then it runs `UPDATE users SET last_active_at`, then `UPDATE sessions SET last_seen_at, expires_at = now + lifetime … WHERE id AND expires_at > now RETURNING`. No row back → `401 not_logged_in`. `DELETE /api/session` locks the user too, so a plain logout can't slip between the re-read and the updates (renegotiated by the user after review, 2026-12-01; see Spec Change Log). A slide re-issues the cookie with a new JWT whose `exp` = the new `expires_at` (the `Response` is injected into the dependency, so handlers return `None` or a model, never a `Response`). No slide → no write and no `Set-Cookie`. Nothing else writes `last_active_at`.
- `DELETE /api/session` deletes this session row. `DELETE /api/sessions` locks `users … FOR UPDATE` (AD-4), re-reads this session row, and answers `401 not_logged_in` if either row is gone; otherwise it deletes every session row of the user. Both use a non-sliding variant of the session check (`ExistingSession`), so a logout response carries exactly one `Set-Cookie` for `lm_session`: the clear. Both need a valid session (otherwise `401 not_logged_in`), answer `204` and clear the cookie (`Max-Age=0`, same attributes).
- Every new route declares its errors (`ErrorEnvelope`, incl. 500). `openapi.json` and `schema.d.ts` are regenerated. No log line holds the email or password, and refusals log `code` only.
- `/logg-inn` («Logg inn · LifeMode», mockup `V.logginn`): «E-post» (`autocomplete=email`), «Passord» (`current-password`), «Forbli innlogget på denne enheten» unticked, «Logg inn», «Glemt passordet?» → `/glemt-passord`, «Ny her? Lag bruker» → `/ny-bruker`. Only native `required` and `type=email` checks. Single-flight, never retried.
  - `login_failed` → «Feil e-post eller passord.» as one form-level message after the password field. Both inputs get `aria-invalid` and `aria-describedby` pointing to it, so neither is singled out. Focus goes to the email field, as the UX says. The email is kept and the password cleared.
  - `429` → «Prøv igjen om en stund, eller lag nytt passord.»
  - Other refusals → the envelope's message.
  - Transport failure → one `GET /api/game`: `200` → `reset()` and `/hjem`, otherwise the 1.3 transport message.
  - Success → `reset()`, `router.replace('/hjem')`.
  - With `?utlogget=1` the page shows «Du ble logget ut. Logg inn igjen for å spille videre.» above the form. The page's server component awaits `searchParams` (a Promise in Next.js 16) and accepts `string | string[]`.
- Entry check on `/`, `/logg-inn` and `/ny-bruker`: one `GET /api/game` on entry, and the page is usable meanwhile. `200` → `router.replace('/hjem')`. `401` or any failure → stay, with no retry. Submitting either account form aborts the check (AD-18): `send()` takes an optional external `AbortSignal`, and an aborted check does nothing.
- Game routes (`/hjem`, `/meny`) call `GET /api/game` on load. `401 not_logged_in` → `reset()` and `router.replace('/logg-inn?utlogget=1')`. `/logg-inn` doesn't redirect on 401, so there is no loop.
- `/meny` («Meny · LifeMode», mockup `V.meny`): a back link («Tilbake») to `/hjem`, h1 «Meny», a row «Dette lagrer vi» → `/personvern`, then a second list with «Logg ut» and «Logg ut på alle enheter». Rows are 56 px and keyboard-operable (UX-DR33).
  - «Logg ut på alle enheter» opens the 1.2 `Sheet` «Logge ut på alle enheter?», «Du må logge inn igjen overalt, også her.», «Logg ut overalt» / «Avbryt».
  - After a `2xx` (or a `401`, which also counts as done): «Logg ut» → `reset()`, `/`; logout everywhere → `reset()`, `/logg-inn?utlogget=1`.
  - Transport failure → one `GET /api/game`: `401` → done as above. Otherwise the page stays on `/meny` with «Fikk ikke kontakt med LifeMode. Sjekk nettet og prøv igjen.» and a «Prøv igjen» button that sends the same logout again.
  - Single-flight (`aria-disabled` while pending).
- `/hjem` placeholder gains a «Meny» link to `/meny`.

**Never:** no reset links or their deletion (1.5 adds it to `DELETE /api/sessions`); no password change, nickname or deletion rows in the menu (1.6, 1.7, 1.10); no migration (`auth_attempts` and its index already fit); no `last_active_at` write at login; no client-side length checks; no timers or automatic retries.

**Decisions (2026-12-01, planning):**
- Plain «Logg ut» lands on `/`, as the mockup's `href="#landing"` does. Logout everywhere lands on `/logg-inn`, as the epics AC says.
- «Du ble logget ut …» shows after any `401` on a game route and after logout everywhere, because the server can't tell an idle-expired session from one revoked elsewhere. A visitor who opens `/hjem` with no session sees it too.
- The one `login_failed` row is written before bcrypt, so the count stays exact under parallel guesses with one short transaction. Success deletes it with the others.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Log in | right password, unticked | 204; new session row; cookie without `Max-Age`; `GET /api/game` 200 | N/A |
| Stay logged in | ticked | cookie `Max-Age` 30 days; row `expires_at` +30 days | N/A |
| Normalized email | ` Ola@Eks.no ` for `ola@eks.no` | 204 | N/A |
| Wrong / unknown | wrong password; unknown address; `ola@` | 401 `login_failed`, identical bodies; dummy hash checked for unknown | N/A |
| Malformed address | email with a lone surrogate; with `\u0000` | 401 `login_failed`, attempt counted, no 500 | N/A |
| Concurrent logout everywhere | two at once for one user | one 204, the other 401 `not_logged_in` | N/A |
| Logout cookie | logout when a slide is due | exactly one `Set-Cookie: lm_session`, `Max-Age=0`; no `last_active_at` write | N/A |
| Pause | limit+1-th failure in window, same address+network | 429; no new row | other network → 401/204 as usual |
| Forged headers | varying `X-Forwarded-For`, `X-Real-IP`, `x-vercel-forwarded-for`, same `X-Client-IP` | still paused | N/A |
| Pause ends | latest failure older than pause | login works | N/A |
| Success clears | right password after 3 failures | 204; zero `login_failed` rows for the pair | N/A |
| Parallel guesses | 6 concurrent wrong at limit 3 | exactly 3 × 401, 3 × 429 | N/A |
| Missing / null | each field omitted; each `null` | 422 `missing`; 422 `wrong_type` (separate tests) | N/A |
| Slide | `last_seen_at` 2 min ago | `expires_at` and `last_seen_at` moved, `last_active_at` = now, new cookie | N/A |
| No slide | `last_seen_at` 10 s ago | no row change, no `Set-Cookie` | N/A |
| Idle out | unticked, `expires_at` passed | 401 `not_logged_in` | N/A |
| Logout | valid session | 204; row gone; cookie cleared; next request 401 | without session → 401 |
| Logout everywhere | 3 sessions, other user has 1 | 204; all 3 gone, other user's kept | N/A |
| Lost logout | transport fail, then `GET /api/game` 401 | treated as done | non-401 → «Prøv igjen» |
| Entry check | logged in, opens `/logg-inn` | replaced by `/hjem` | 401/failure → stays |
| Ended session | opens `/hjem` | ends on `/logg-inn?utlogget=1`, no loop | N/A |
| Logs | any login | no line contains the email or password | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/shared/api/auth.py` -- `current_session` (end of file) gets the slide. It needs `response: Response` as a dependency parameter to re-issue the cookie. Reuse `session_lifetime`, `set_session_cookie`, `hmac_key`, `network_key` and `verify_password`. Add `clear_session_cookie(response, settings)`, a module-level `DUMMY_HASH` (computed at import) and the non-sliding `ExistingSession` alias for the logouts. `CurrentSession` stays the sliding alias every other authenticated route uses.
- `backend/app/features/account/api.py` -- the pattern to copy is `_count_attempt` (its own `sessionmaker()` transaction plus `pg_advisory_xact_lock(hashtext(:key))`), `_refuse`, the `responses=` declarations and `run_in_threadpool(hash_password…)`. Put login and logout in a new `features/account/sessions_api.py` (`build_session_router()`) to keep `api.py` sign-up only, and include it from `main.py`.
- `backend/app/features/account/validation.py` -- `normalize_email` is reused for login. Don't change it.
- `backend/app/shared/api/errors.py` -- add `ErrorCode.login_failed` with «Feil e-post eller passord.» in `MESSAGES` (`test_api_errors.py` checks that every code has one).
- `backend/app/settings.py`, `.env.example`, `compose.yaml` -- `login_failure_limit=10`, `login_failure_window_minutes=15`, `login_pause_minutes=15` (all `ge=1`). `test_settings.py` requires each in `.env.example`, and compose sets settings inline (1.3 B6).
- `backend/app/shared/persistence/models/auth_attempts.py` -- update only the `kind` comment (`login_failed`). The index `(kind, network_key, created_at)` serves the query with an `address_key` filter, so no migration is needed.
- `backend/app/main.py` -- `create_app` includes the routers. Add the session router.
- `backend/tests/helpers.py` -- reuse `unique_email`, `unique_ip`, `sign_up_body`, `set_cookie`, `cookie_attributes`, `user_row`, `sessions_of` and `assert_refusal`. `tests/test_sign_up.py` shows the limit tests (own `Settings` with a low limit, explicit `X-Client-IP`) and the 6-concurrent-requests test. `conftest.py:76` `settings` fixture: raise the login limit there as with sign-up.
- `backend/tests/test_auth.py` -- the existing JWT forgery tests (bad JWT, no `sid`, expired, deleted or expired row) stay. Add the slide tests here.
- `frontend/src/shared/api/client.ts` -- add `logIn`, `logOut` and `logOutEverywhere` through `send()`, and the `LogInBody` type.
- `frontend/src/features/account/SignUpForm.tsx` -- copy its single-flight, focus, `described()` and lost-response patterns into `LogInForm.tsx`. Call `cancelEntryCheck()` in `onContinue`. Reuse `SignUpForm.module.css` styles by importing the module, or move the shared field styles into `AccountForm.module.css`.
- `frontend/src/features/account/messages.ts` -- add `LOGIN_FAILED`, `LOGIN_PAUSED`, `LOGGED_OUT_ELSEWHERE`. Reuse `TRANSPORT_MESSAGE`.
- `frontend/src/app/(start)/hjem/HjemStatus.tsx` -- its 401 branch goes to `/` today. Change it to `reset()` plus `/logg-inn?utlogget=1`, and update `HjemStatus.test.tsx`.
- `frontend/src/app/(start)/page.tsx`, `ny-bruker/page.tsx` -- server components. Mount a client `<EntryCheck />` inside them.
- `frontend/src/shared/ui/Sheet/Sheet.tsx` (`open`, `onClose`, `title`), `Button` (`variant`, `block`, `href`) and `announce()` -- reuse them. Styles use tokens only (stylelint and ESLint ban colours elsewhere).
- `frontend/e2e/helpers.ts`, `e2e/sign-up.spec.ts` -- the axe, scroll and width helpers. Find fields by `name`, not by label (the Firefox axe crash in 1.3's notes). Each run signs up against the 60-an-hour limit, so the new spec signs up once per browser.
- Mockup `.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/mockups/index.html` -- `V.logginn` L888–894, `V.meny` L953–960, `.menu` CSS L208–213, confirm sheet L1214 and L1222.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/settings.py`, `.env.example`, `compose.yaml`, `backend/tests/conftest.py` -- the three login settings, with a high test default.
- [x] `backend/app/shared/api/errors.py` -- `login_failed`.
- [x] `backend/app/shared/api/auth.py` -- slide in `current_session`, `clear_session_cookie`, the dummy hash and `address_key(settings, email)`.
- [x] `backend/app/features/account/sessions_api.py`, `backend/app/main.py` -- `POST /api/session`, `DELETE /api/session`, `DELETE /api/sessions`.
- [x] `backend/tests/test_login.py`, `test_logout.py`, `test_auth.py` -- every backend matrix row, log capture with no email or password, and the lock order (`FOR UPDATE` on `users` before the delete, checked with a SQL-capture or lock test).
- [x] `openapi.json`, `frontend/src/shared/api/schema.d.ts`, `client.ts` (+ `client.test.ts`) -- regenerate them and add the three calls.
- [x] `frontend/src/features/account/{LogInForm.tsx,LogInForm.module.css?,LogInForm.test.tsx,EntryCheck.tsx,entryCheck.ts,EntryCheck.test.tsx,MenuActions.tsx,MenuActions.module.css,MenuActions.test.tsx,messages.ts,SignUpForm.tsx}` -- the form, the entry check (200, 401, failure, cancelled by submit), and the menu with both logouts, the confirm sheet, the lost response and «Prøv igjen».
- [x] `frontend/src/app/(start)/{logg-inn/page.tsx,meny/page.tsx,page.tsx,ny-bruker/page.tsx,hjem/HjemStatus.tsx,hjem/HjemStatus.test.tsx}` -- the pages, the entry checks, the 401 rule and the «Meny» link.
- [x] `frontend/e2e/login.spec.ts` -- sign up once, «Logg ut» → `/`, log in → `/hjem`, logged-in visits to `/`, `/logg-inn` and `/ny-bruker` end on `/hjem`, logout everywhere from two browser contexts (the other context's next `/hjem` ends on `/logg-inn`), an ended session on `/hjem` with no loop, a wrong password shows the message, and axe plus no horizontal scroll on `/logg-inn` and `/meny` at the four widths.
- [x] Spine `ARCHITECTURE-SPINE.md` L292 (AD-17) -- `/hjem` now goes to `/logg-inn?utlogget=1` on a `401` (it says `/`). Note "changed in Story 1.4". Update epics.md or another source only if implementation differs further, and record why in the Spec Change Log.

**Acceptance Criteria:**
- Given a clean checkout and `docker compose up --build`, when a player signs up, logs out, and logs in again at `http://localhost:8080/logg-inn`, then they land on `/hjem`, and «Logg ut på alle enheter» from `/meny` leaves every browser on the login screen at its next load.
- Given a PR, when CI runs, then ruff, lint-imports, pytest, the openapi staleness check, `api:check`, ESLint, stylelint, tsc, Vitest and Playwright (three browsers) pass, and axe finds no serious or critical issue on `/logg-inn` and `/meny`.

## Implementation Notes

- Backend: `auth.py` now has `existing_session` (no writes) and `current_session` (the slide), `clear_session_cookie`, `not_logged_in()` (was the private `_not_logged_in`), `address_key` and `DUMMY_HASH`. A due slide locks `users … FOR UPDATE`, re-reads this session (`401` with nothing written if it is gone), then updates `users` and `sessions … RETURNING`. Both updates use `synchronize_session=False`, and the new values go on the loaded row with `set_committed_value`, so no second UPDATE is flushed. This replaces the spec's `EXISTS (live session)` guard. Under logout everywhere's `users FOR UPDATE`, READ COMMITTED re-checks only the users row when the blocked UPDATE resumes, not the subquery, so `last_active_at` could be written for an ended session (review, 2026-12-01). `DELETE /api/session` also locks the user before deleting its row. The client combines its signals with a small helper instead of `AbortSignal.any`, which Safari before 17.4 lacks, and the game routes' 401 URL is the one `LOGGED_OUT_HREF` in `messages.ts`.
- `count_login_failure(sessionmaker, settings, *, address, network, now)` in `features/account/sessions_api.py` raises `429` while paused and otherwise commits one `login_failed` row. Stories 1.7 and 1.10 call it with the same keys.
- Frontend: the shared field styles moved from `SignUpForm.module.css` to `AccountForm.module.css` (the Code Map's second option), which `SignUpForm`, `PrivacyShort` and `LogInForm` import. Icons `back`, `chev` and `q` were added from the mockup's symbols for the menu.
- `/meny`'s load check lives in `MenuActions`, and the menu shows at once while it runs.
- e2e: `sign-up.spec.ts`'s "/hjem without a session" now expects `/logg-inn?utlogget=1`. `login.spec.ts` waits for the sheet's slide-in animation before axe, since axe measured contrast mid-fade.

## Spec Change Log

- 2026-12-03 (hardening, #185): after bcrypt, login now locks the `users` row (`FOR UPDATE`, AD-4) and re-reads the password hash. If the hash changed or the user is gone, the login is refused like a wrong password (`401 login_failed`, the failure row kept), so an old password checked during a password change, a completed reset or a deletion can't create a session afterwards. A user deleted during bcrypt gave a 500 before.
- 2026-12-03 (hardening, #184): E1 fixed. An `AppError` refusal after a slide now carries the re-issued cookie, because Epic 2's game endpoint refuses after the sliding dependency and the refusal commits the slide.
- 2026-12-01 (review): the slide's `EXISTS (live session)` guard on the users UPDATE (Boundaries, Auth dependency) became a `users … FOR UPDATE` lock and a re-read of the session, as AD-4 says. The guard didn't hold under logout everywhere's lock (see Implementation Notes). Plain logout locks the user too.

- 2026-12-01 (implementation): the entry check's module is `features/account/entryCheckRequest.ts`, not `entryCheck.ts`. Next to `EntryCheck.tsx`, the import `@/features/account/EntryCheck` resolved to `entryCheck.ts` on a case-insensitive file system (macOS), and `tsc` refused both names (TS1149). The behaviour is as specified.
- 2026-12-01 (implementation): the two links under «Logg inn» are 24 px targets 8 px apart. axe flagged them (`target-size`) as stacked meta text.

## Review Triage Log

| # | Finding (review, 2026-12-01) | Verdict | Action |
|---|---|---|---|
| V1 | (verification-gap) the pause's anchor (`newest[0]`) and the `DESC` order aren't pinned: anchoring on `newest[-1]` or sorting `asc` keeps every test green | medium | pre-verified. patch: rows at 16/9/2 min → 429; 3 old plus 3 recent rows → 429 |
| V2 | (verification-gap) the slide's "session ended in between" path and its write order are untested | medium | pre-verified. patch: race test (users lock held, sessions deleted) asserting 401, no `Set-Cookie`, unchanged `last_active_at`; SQL capture of the order |
| V3 | (verification-gap, other) `AbortSignal.any` is missing before Safari 17.4, Chrome 116 and Firefox 124, so `send()` throws outside `try`, leaks the controller, and `EntryCheck` gets an unhandled rejection | medium | verified: Next 16's default browserslist is Chrome/Edge/Firefox 111 and Safari 16.4, all of which lack it; school iPads on iOS < 17.4 hit it on `/`, `/logg-inn` and `/ny-bruker`. patch: a fallback combining the two signals, built inside `try` |
| E1 | (edge) a handler that raises `AppError` after a slide drops the re-issued cookie | false | recorded in Design Notes as accepted; no authenticated route in Epic 1 refuses after the sliding dependency, and `GET /api/game` doesn't refuse. **Fixed 2026-12-03 (#184):** Epic 2's game refusals hit it; the `AppError` handler now carries the refreshed cookie (see Design Notes) |
| E2 | (edge) a logout committing between the slide's two UPDATEs leaves `last_active_at` written while the request gets 401 | low | verified: the users-row `EXISTS` guard runs against the statement's snapshot, so under logout everywhere's `users FOR UPDATE` it still sees the session (READ COMMITTED re-checks the users row, not the subquery); `get_db` commits on `AppError`. Merged into V2's patch: lock `users FOR UPDATE` first and re-read the session (AD-4), and lock users in plain logout too |
| E3 | (edge) login with a valid `lm_session` already set leaves the old row live | low | real but unlikely: the entry check sends a logged-in player away from `/logg-inn`, and the overwritten row expires or dies with logout everywhere; the fix adds a branch. rejected |
| E4 | (edge) a lost login lands on `/hjem` as the earlier cookie's user | low | needs a valid earlier session plus a failed entry check plus a lost response (same as 1.3 E9). rejected |
| E5 | (edge) the entry check isn't cancelled on unmount: a late 200 sends a logged-in player from `/personvern` to `/hjem` | low | real but benign: only a logged-in player is moved, to where the check would send them anyway; a cleanup has to work around StrictMode's double effect. rejected |
| E6 | (edge) pause < window in settings, or the span exactly equal to the window | low | needs a misconfigured env; `≤` is the frozen rule. rejected |
| E7 | (edge) `login_failed` rows for pairs that never succeed grow `auth_attempts` without limit | medium | real: the spine's daily cleanup job (attempt rows older than 24 h) isn't built. defer |
| E8 | (edge) a logout with an expired cookie gets 401 and the stale httpOnly cookie stays | low | the stale cookie is harmless (every request is 401) and the next login overwrites it; the fix adds a branch. rejected |
| E9 | (edge, claim) another browser on `/` stays on the welcome screen after logout everywhere | false | the frozen rule says an entry-check 401 stays; the AC's "next load" means a game route, which e2e tests on `/hjem` |
| E10 | (edge, claim) the Tasks name `entryCheck.ts` and `LogInForm.module.css` | — | the fix edits this spec; the Spec Change Log and Implementation Notes record the real names. rejected |
| B1 | (blind) `count_login_failure` can't report "reached the limit" for 1.7/1.10 and lives in a router module | low | 1.7 and 1.10 import it within the same slice, and the return value they need is theirs to add; nothing breaks now. rejected |
| B2 | (blind) the index `(kind, network_key, created_at)` lacks `address_key`, so each login scans the network's failure rows | low | real: with fewer than 10 failures for the address, the backward scan reads every `login_failed` row of that network. At playtest scale (tens of testers) that's a few rows; the fix is a migration. rejected, noted with E7's deferral |
| B3 | (blind) login never ends the session in the incoming cookie | — | same as E3 |
| B4 | (blind) the slide can write `last_active_at` without sliding | — | same as E2 |
| B5 | (blind) a correct password followed by a server error stays counted as a failure | low | needs a database error after bcrypt; costs one count. rejected |
| B6 | (blind) the entry check and `/meny`'s load check aren't cancelled on unmount; a load-check 401 can race a logout | low | the entry-check part is E5; in the menu race both paths end logged out on `/` or `/logg-inn`. rejected |
| B7 | (blind) the game-route 401 URL is hard-coded three times (`HjemStatus`, and twice in `MenuActions`) | low | verified; every Epic 2 game route would copy it. patch: one `LOGGED_OUT_HREF` constant in `features/account/messages.ts` used by both |
| B8 | (blind) «Glemt passordet?» and the 429 text point to `/glemt-passord`, which 404s until 1.5 | low | lands in the same epic (same as 1.3's rejected row). rejected |
| B9 | (blind) spec `in-review` vs sprint `in-progress`; empty triage log; stale Task file names | false | sprint status moves to `review` when the build is presented (step 5); this log is filled by this review; the file names are E10 |
| B10 | (blind) `epic-1-context.md` carries a 1.3 note and none of 1.4's changes | false | it's a cache compiled from the planning docs: the note records the spine change made after it was compiled, with its true origin, and the next story recompiles it because the spine changed again |
| B11 | (blind) `login_failed` isn't announced, and `aria-invalid` stays while the player types | low | focus moves to the email field, whose description holds the message, the same pattern as the sign-up form's field errors. rejected |
| B12 | (blind) missing tests: a 429 log line; login with a cookie; the menu race; e2e «Forbli innlogget»; a 1 s sleep in the no-loop e2e test | low | the 429 log line is a cheap addition (patch: add a 429 to the log test); cookie and race are E3 and B6; «Forbli innlogget» is covered by Vitest and backend tests; the sleep can only let a loop slip by, and the URL assertion rules out zero navigations. rest rejected |

## Design Notes

- `?utlogget=1` instead of storage: the login page's server component reads `searchParams`, which a test can check, and it survives a reload. The flag carries no data.
- The entry check has its own `AbortController`, passed to `getGame` through `send()`. `reset()` would also abort the form's own request, so it can't be used here.
- When the slide's cookie re-issue rides on a response that is later refused (`AppError`), the row has slid but the old JWT `exp` stays. The next successful request slides and re-issues again. In Epic 1, no authenticated route refuses after the sliding dependency (the logouts use `ExistingSession`), so this is accepted. *Fixed 2026-12-03 (#184, hardening branch `herding/sesjonslogg-issues`):* Epic 2's `POST /api/game/actions` refuses after the slide (`409 game_changed` and the other turn refusals), and `get_db` commits the slide with the refusal, so the row and the cookie drifted apart. The slide now stores its `Set-Cookie` on `request.state`, and the `AppError` handler adds it to every refusal except `401 not_logged_in`; a request validation error rolls the slide back and carries no cookie.
- Spec review (2026-12-01, before approval) found 9 issues, all folded in above: malformed-address 500, the pause-span wording, the logout slide and its double cookie, AD-4's re-read on logout everywhere, `last_active_at` written without a slide, the AD-17/AD-18 updates, bcrypt in a thread with the dummy hash computed at import, the login error not singling out a field, and the Next.js/FastAPI/lock-key details.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports && uv run pytest` -- expected: all pass against Postgres 17.
- `cd frontend && npm run lint && npm run format:check && npm run stylelint && npm run typecheck && npm run api:check && npm test` -- expected: all pass.
- `docker compose up -d --build --wait && cd frontend && npm run e2e` -- expected: all pass in three browsers.
