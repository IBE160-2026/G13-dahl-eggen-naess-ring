---
title: 'Story 1.6: Change my nickname'
type: 'feature'
created: '2026-12-02'
status: 'done'
route: 'dispatch'
baseline_commit: '59bda077c82bdb9c0ce04281feac306f3e7be0dd'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/EXPERIENCE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The player picks a nickname at sign-up but can never change it, and nothing the frontend loads tells it what the nickname is. FR-1 says it can be changed in the menu.

**Approach:** Add `PATCH /api/account` (`{nickname}`) in the `account` slice. It reuses the FR-1 nickname validator. `GET /api/game` gains `nickname`, so the frontend learns it the way AD-13's player view will carry it. `/meny` gets a «Kallenavn» row that shows the nickname and opens a sheet to change it.

Cites: FR-1; NFR-3, NFR-7; AD-4, AD-13, AD-18, AD-19, AD-21; UX-DR33 (menu rows), the State Patterns entry "Nickname invalid". Slice: `account` (+ `life` for the game view).

## Boundaries & Constraints

**Always:**
- **`PATCH /api/account`:** the body is `{nickname}`, strict (omitted → `missing`, `null` or another type → `wrong_type`). It needs a valid session (`CurrentSession`, otherwise `401 not_logged_in`).
  - The nickname goes through `normalize_nickname` and then `nickname_error`, the same functions sign-up uses.
  - A failure → `422 invalid_input` with `fields: [{field: "nickname", code}]` (`too_short`, `too_long`, `invalid_chars`).
  - Success → `UPDATE users SET nickname` for the session's user and `204`. Nothing else changes: no session, game or `last_active_at` write beyond what the session check already does.
  - The nickname is never logged. Refusals log `code` only.
- **`GET /api/game`** answers `200 {status: "none", nickname}`, reading `users.nickname` for the session's user. In Epic 1 this is the only place the frontend learns the nickname. Update the spine and epic context lines that say it carries only `status`, marked «changed in Story 1.6».
- **`/meny`:**
  - A first list row «Kallenavn» (mockup `V.meny`: `user` icon, the nickname as its value on the right, `aria-haspopup="dialog"`), above «Dette lagrer vi».
  - The value comes from the menu's existing load-time `GET /api/game`. Until that answers, the row shows no value and can't be opened (`aria-disabled`).
- **The sheet** is the 1.2 `Sheet` titled «Kallenavn» (mockup sheet `navn`). It holds one field, «Hva skal vi kalle deg?» (`name="nickname"`, `autocomplete="nickname"`, `required`, prefilled with the current nickname), the hint «2–16 tegn. Bare du ser det.», and «Lagre». It is one level deep, and the client does no length checks.
  - Saving is single-flight: «Lagre» is `aria-disabled` while pending, and nothing is retried.
  - `204` → close the sheet and `announce("Kallenavnet er endret.")`. Then one `GET /api/game` (AD-18), whose `nickname` updates the row.
  - `422` → the 1.3 field message (`fieldMessage("nickname", code)`) under the field, with `aria-invalid`, the message linked through `aria-describedby`, and focus on the field. The sheet stays open.
  - `401` (on save or on load) → `reset()` and `router.replace(LOGGED_OUT_HREF)`.
  - Transport failure → one `GET /api/game`:
    - its `nickname` equals the typed value after NFC and trim → done, as for `204`;
    - anything else → the sheet stays open with the 1.3 transport message.
  - Any other refusal → the envelope's message in the sheet.
- `openapi.json` and `schema.d.ts` are regenerated, and the new route declares its errors (422, 401, 500).

**Never:**
- no password, deletion or «Endre passord» row (1.7, 1.10);
- no nickname in a log, the game state or a URL;
- no client-side length or character checks;
- no nickname on `/hjem` (Story 2.2 builds the hub);
- no migration.

**Decisions (2026-12-02, planning):**
- The route is `PATCH /api/account`. It changes the account `POST /api/account` created, and the planning docs name no path.
- The nickname reaches the frontend through `GET /api/game` rather than a new read route. AD-13's view already carries `nickname`, and AD-18 refetches the game after a nickname change.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Change | `" Mak "` | 204; `users.nickname` = `Mak`; next `GET /api/game` has `nickname: "Mak"` | N/A |
| NFC | `a` + combining ring + `se` | stored as `åse` | N/A |
| Too short / long / chars | `M`; 17 letters; `Mak!` | 422 `nickname` `too_short` / `too_long` / `invalid_chars`; row unchanged | N/A |
| Missing / null / type | omitted; `null`; `5` | 422 `missing` / `wrong_type` / `wrong_type` | N/A |
| No session | no cookie | 401 `not_logged_in` | N/A |
| Game view | logged in | 200 `{status:"none", nickname}` | 401 without a session |
| Logs | any change | no line holds the nickname | N/A |
| Menu row | `/meny` loads | «Kallenavn» row shows the nickname after `GET /api/game` | locked until loaded |
| Sheet save | valid | sheet closes; «Kallenavnet er endret.» announced; row shows the new value | N/A |
| Sheet 422 | `M` | message in the sheet, field focused and `aria-invalid` | N/A |
| Lost save | transport, then game has the new nickname | treated as saved | otherwise the transport message, the sheet stays open |
| Single flight | two presses while pending | one request | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/features/account/api.py` -- the sign-up router. Add `PATCH /api/account` there (`build_account_router`), next to `POST`. Copy its `_refuse`, the `responses=` declarations and the strict request model. `validation.py`'s `normalize_nickname`, `nickname_error` and `Limits` are reused without changes.
- `backend/app/shared/api/auth.py` -- `CurrentSession` (the sliding check). Handlers return `None`, never a `Response`, so a re-issued cookie still reaches the client.
- `backend/app/features/life/api.py` -- `GameView` gains `nickname: str`. `get_game` takes `db: DbSession` and reads `User.nickname` by `session.user_id`. `life` may import `shared` only, and `User` is a kernel model.
- `backend/tests/test_sign_up.py`, `test_login.py`, `helpers.py` -- the patterns: `sign_up_body`, `unique_email`, `assert_refusal`, `user_row`, the log capture, and the strict-body 422 tests. `test_game.py` or wherever `GET /api/game` is tested gets the `nickname` assertion.
- `frontend/src/features/account/MenuActions.tsx` -- it already calls `getGame()` on load and owns `/meny`'s rows and the logout `Sheet`. Add the row and the sheet here, or split the sheet into `NicknameSheet.tsx`. `MenuActions.module.css` has `.row` and `.menu`.
- `frontend/src/features/account/SignUpForm.tsx` L232–250 -- the nickname field to copy (label, `autoComplete`, `described()`, field error). `messages.ts` has `fieldMessage`, `TRANSPORT_MESSAGE` and `LOGGED_OUT_HREF`.
- `frontend/src/shared/api/client.ts` -- add `changeNickname(body)` through `send()`.
- `frontend/src/shared/ui/Icon/Icon.tsx` -- add the mockup's `user` symbol (mockup `index.html` symbol defs), the same way 1.4 added `back`, `chev` and `q`.
- `frontend/e2e/login.spec.ts`, `helpers.ts` -- e2e patterns: sign up once per browser, axe, widths. Find fields by `name`.
- Spine `ARCHITECTURE-SPINE.md` and `epic-1-context.md` -- the lines on Epic 1's `GET /api/game` ("only `401` or `200` with `status: none`"). Mockup: `V.meny` L953–960 and sheet `navn` L1218.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/features/account/api.py` -- `PATCH /api/account`.
- [x] `backend/app/features/life/api.py` -- `nickname` in `GameView`.
- [x] `backend/tests/test_change_nickname.py` (+ the game-view test) -- every backend matrix row, including log capture.
- [x] `openapi.json`, `frontend/src/shared/api/schema.d.ts`, `client.ts` (+ `client.test.ts`) -- regenerate them and add `changeNickname`.
- [x] `frontend/src/features/account/{MenuActions.tsx,NicknameSheet.tsx?,MenuActions.test.tsx,...}`, `Icon.tsx` -- the row, the sheet and every frontend matrix row in Vitest.
- [x] `frontend/e2e/nickname.spec.ts` -- sign up, open `/meny`, change the nickname, see the row update and the value survive a reload; an invalid nickname shows its message; axe on `/meny` with the sheet open, at the four widths.
- [x] Spine and `epic-1-context.md` -- note the `nickname` field on Epic 1's `GET /api/game` ("changed in Story 1.6").

**Acceptance Criteria:**
- Given a clean checkout and `docker compose up --build`, when a player changes the nickname in `/meny`, then the row shows the new nickname, also after a reload and on another device.
- Given a PR, when CI runs, then ruff, lint-imports, pytest, the openapi staleness check, `api:check`, ESLint, stylelint, tsc, Vitest and Playwright (three browsers) pass, with no serious or critical axe finding on `/meny` with the sheet open.

### Review Findings

Code review of PR #189 (2026-12-03), after merging main (Story 1.5) into the branch.

- [x] [Review][Patch] A 401 on the `GET /api/game` refetch after a 204 is untested; removing `if (isNotLoggedIn(result)) loggedOut();` from `applyGame` keeps every test green, and the player would stay on `/meny` with a dead session (verification-gap) [frontend/src/features/account/MenuActions.test.tsx:414]
- [x] [Review][Patch] No test shows that `PATCH /api/account` changes only the caller's row; dropping the `User.id == session.user_id` filter passes every test (blind) [backend/tests/test_change_nickname.py:56]
- [x] [Review][Patch] An aborted save (`changeNickname` → `aborted`) is untested; removing its branch throws a TypeError, dropping `finish()` locks «Lagre» (verification-gap) [frontend/src/features/account/MenuActions.test.tsx:426]
- [x] [Review][Patch] A 422 is read out twice while the sheet is open: focus plus `aria-describedby` already read the message, and `announce()` repeats it. E2 only needed the announcement when the sheet was closed (blind, acceptance) [frontend/src/features/account/NicknameSheet.tsx:139]
- [x] [Review][Patch] The NFC tests type `a` + U+030A as a literal, invisible character; an editor that normalises the file turns them into tests of a plain `å`. Use escapes (blind) [backend/tests/test_change_nickname.py:83]
- [x] [Review][Patch] The PR body is out of date after the merge: it says sprint-status sets 1.4 to `done` and that the last PR must regenerate `openapi.json`/`schema.d.ts`, both done by the merge (edge, blind) [PR #189 description]

**Rejected:**
- (acceptance) A confirmed lost save skips a second `GET /api/game` — false: the check is a GET made after the change, and the Implementation Notes record using it.
- (acceptance) A 401 on the lost-save check logs out instead of showing the transport message — false: the rule "`401` (on save or on load)" covers it, as the Implementation Notes say.
- (acceptance) The row stays locked if the load-time `GET /api/game` is a 500 — low: rare, a reload fixes it, the same as the accepted transport case (B2); a fix adds a branch.
- (blind) A transport failure on load leaves a locked row with a progress cursor — low: accepted in B2; the cursor is cosmetic.
- (acceptance) Playwright in three browsers is not shown to pass — settled by CI: the compose smoke test runs `npm run e2e` in Chromium, WebKit and Firefox; it must be green before merging.
- (acceptance, blind) The spec says `status: 'done'` while sprint-status says `review`; a commit is titled `Logg:` — false: `done` is how the build workflow leaves a spec (1.5 too), and `Logg:` is the `sesjonslogg` skill's commit convention.
- (acceptance) A 422 after closing focuses an input in a closed dialog — false: a closed dialog's content can't take focus, and nothing happens.
- (edge, blind) Out-of-order refetches can show an older nickname — low: needs two saves within one refetch's latency; a fix adds a sequence counter.
- (edge) Editing the field while a save is pending, then a 204 closes the sheet — low: a save takes milliseconds, and the row shows what was stored.
- (edge) A session ended between the session check and the UPDATE still gets a 204 — low: a millisecond window, and the same player changes their own nickname.
- (blind) Leaving out the mockup's `maxlength="16"` is not recorded — false: the Never rule "no client-side length or character checks" is the recorded decision (AD-13); the fix would edit this spec.
- (blind) Unknown fields are ignored — false: `SignUpRequest` and `LogInRequest` ignore them the same way (pydantic's default), so the route is consistent.
- (blind) A 422 after closing is lost when the sheet reopens — low: it is announced (E2), and the reopened sheet shows the stored nickname; a fix adds state.
- (blind) The session log is out of date after the merge — low: logs are history and stay as written; the merge commit records the new state.
- (blind) e2e browser contexts leak when an assertion fails — low: test-only; Playwright closes them when the worker ends.
- (blind) The PATCH route has no write limit — false: a session-bound write of the player's own row; the fix would edit this spec.
- (blind) `review_loop_iteration: 0` despite a review loop — low: metadata only.

## Implementation Notes

- `PATCH /api/account` sits next to `POST` in `account/api.py`. The `UPDATE … RETURNING` takes the row lock itself; it answers `401 not_logged_in` if the user is gone after the session check. Refusals log `nickname change refused` with `code` only.
- `GET /api/game` reads `users.nickname` and answers `401` if the row is gone. The other `GameView` fixtures in the frontend tests gained `nickname`.
- The sheet is `NicknameSheet.tsx`. It stays mounted, so single flight survives closing and reopening the sheet, and each opening resets the field to the current nickname unless a save is pending. A lost save's `GET /api/game` that shows the typed nickname (NFC, trimmed) closes the sheet as a `204` would, using that response instead of fetching again. A `401` on that check counts as logged out. A check that comes back `aborted` (`reset()` ran) shows nothing. After a save, the row first shows the stored form of the typed value (NFC, trimmed), so it matches the announcement even if the refetch fails; the refetch's `nickname` then wins. A `422` that arrives after the sheet was closed is announced, so it is still heard; with the sheet open, focus and `aria-describedby` read the message, so it is not announced as well (code review 2026-12-03).
- The row is `aria-disabled` until the load-time `GET /api/game` answers and while a logout is pending. If that load fails with a transport error, the row stays locked until a reload.
- The spine had no line saying `GET /api/game` carries only `status`. The note went into AD-13's «No playthrough» bullet. `epics.md` got the same note on Story 1.3's AC, and Story 1.6's AC now names the row «Kallenavn» as in the mockup and this spec, where it said «Bytt kallenavn».
- e2e: the invalid-nickname test opens the sheet from the keyboard, because WebKit doesn't focus a clicked button, so focus can return to the row only when a key opened the sheet.

## Spec Change Log

## Review Triage Log

| # | Finding (review, 2026-12-02) | Verdict | Action |
|---|---|---|---|
| V1 | (verification-gap) the PATCH route's declared 401/422/500 aren't pinned by a test; dropping `responses=` and regenerating keeps CI green | medium | pre-verified. patch: assert the three codes reference `ErrorEnvelope` for `PATCH /api/account` in `test_openapi.py` |
| V2 | (verification-gap) the «Kallenavn» row being locked while a logout is pending is untested | low | pre-verified, a one-assertion fix. patch |
| V3 | (verification-gap) single flight across closing and reopening the sheet is untested | medium | pre-verified; it is how the matrix row "Single flight" can break. patch |
| V4 / B10 | (verification-gap, blind) the "user deleted after the session check → 401" branches in PATCH and GET are untested | low | pre-verified; reaching them needs Story 1.7's deletion or a forced race. defer |
| E1 | (edge) a slide followed by a 422 drops the re-issued cookie | low | real, and this is the first route that refuses after `CurrentSession` (#184). The row slid and the old JWT `exp` is still about 29 minutes ahead, so the next request slides again. rejected, tracked in #184 |
| E2 / B4 / E6 | (edge, blind) closing the sheet while a save is pending makes a later 422 silent | low | verified: the error is set on a closed sheet and cleared on the next opening. Direct correction. patch: also `announce()` the field message on a 422 |
| E3 | (edge) a check `GET /api/game` that comes back `aborted` shows the transport message while the page leaves | low | one-line correction. patch: `aborted` → `finish()` and return |
| E4 / B3 | (edge, blind, verification-gap other) after a 204, a failed refetch leaves the old nickname in the row although «Kallenavnet er endret.» was announced | low | verified: `applyGame` ignores a transport result. Small correction. patch: on save, set the row to the stored form of the typed value, then refetch |
| E5 | (edge) Python `strip()` and JS `trim()` differ on U+001C–U+001F and U+0085 | low | needs control characters in a nickname, which the validator refuses anyway (`invalid_chars`). rejected |
| B1 | (blind) the row's accessible name runs together as "KallenavnMak" | medium | verified: the tests assert `toHaveText("KallenavnMak")`, and a screen reader may read one word. Direct correction. patch: separate label and value (a space), and test the accessible name |
| B2 | (blind) a transport failure on load locks the row until a reload | low | the spec accepts it (AD-18: no automatic retry); a reload fixes it. rejected |
| B5 | (blind) sprint-status carries 1.4 → done and 1.6 is `in-progress` | false | 1.4 is merged (#183), and the line is identical to #187's; 1.6 moves to `review` at presentation |
| B6 | (blind) the Spec Change Log is empty; the spine had no "only status" line; the epics AC was renamed | false | no frozen rule was renegotiated. The Implementation Notes and the «changed in Story 1.6» notes in the sources record the rest. The fix would edit this spec |
| B7 | (blind) EXPERIENCE lacks «Kallenavnet er endret.» and the menu hint | false | both come from the UX mockup's `navn` sheet (`live('Kallenavnet er endret.')`, hint «2–16 tegn. Bare du ser det.»), which EXPERIENCE points to |
| B8 | (blind) the hint fixes «2–16» while the limits are settings | low | EXPERIENCE copy, the same as 1.3 and 1.5. rejected |
| B9 | (blind) the "other refusal" test uses `403 origin_refused`, which doesn't exist | false | `origin_refused` is Caddy's AD-12 envelope code, which the frontend can receive |
| B11 | (blind) no contract test for declared errors | — | same as V1 |
| B12 | (blind) the e2e width loop never uses a 16-character nickname, so the 320 px wrap is untested | low | test-only and direct. patch: use a 16-letter nickname without spaces in the width test |
| B13 | (blind) `isNotLoggedIn` and the logged-out redirect are duplicated | low | cosmetic. rejected |
| B14 | (blind) the spine now carries an interim Epic 1 detail | low | the frozen spec asks for the note; Story 2.2 replaces the view. rejected |
| B15 | (blind) strict-body 422s don't log "nickname change refused" | low | the global handler answers them; nothing sensitive is logged. rejected |
| B16 | (blind) the success log line has no assertion | low | the no-nickname log test covers the NFR-3 risk. rejected |
| B17 | (blind) `GET /api/game` makes a second query | low | one indexed primary-key lookup. rejected |

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports && uv run pytest` -- expected: all pass against Postgres 17.
- `cd frontend && npm run lint && npm run format:check && npm run stylelint && npm run typecheck && npm run api:check && npm test` -- expected: all pass.
- `docker compose up -d --build --wait && cd frontend && npm run e2e` -- expected: all pass in three browsers.
