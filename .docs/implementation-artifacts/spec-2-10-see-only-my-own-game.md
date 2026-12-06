---
title: 'Story 2.10: See only my own game'
type: 'feature'
created: '2026-12-04'
status: 'done'
route: 'dispatch'
baseline_commit: '5068ed62a53dfc9ca019f8c5b882f3c538665fa3'
review_loop_iteration: 1
context:
  - '{project-root}/.docs/implementation-artifacts/epic-2-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** FR-2 and NFR-3 promise that only the player reaches their own game, and Story 2.10 asks for proof with two players. The code already takes the user from the session (AD-10) and refuses a foreign `playthrough_id` with `409 game_changed` (AD-4, NFR-7), but no test has two players. Nothing would stop a later story from adding a route that leaks another player's data.

**Approach:** Add tests, not features. A backend test file runs every authenticated route with two players, and a guard test fails when the API has a route that is neither in the two-player table nor in a short list of public routes. That forces every later route, the Epic 7 quote included, into the table. A Vitest case and a Playwright spec cover a shared PC: one player logs out, another logs in, and nothing from the first player's game shows or enters the store (AD-18). Cites FR-2, NFR-3, NFR-7, AD-4, AD-10 and AD-18.

## Boundaries & Constraints

**Always:**
- The route list comes from the app's own OpenAPI document (`app.openapi()["paths"]`), never from a hand-written copy, so a new route can't be missed.
- The public routes are the ones that run without a session: health, sign-up, login and the two reset routes. Each one has its reason in a comment.
- Every two-player case checks both sides: the caller gets only their own data, and the other player's user, sessions, playthrough and action log are unchanged.
- The e2e makes at most two sign-ups per browser, because the run shares the 60-an-hour limit.

**Never:**
- No production code changes, unless a test finds a real leak. In that case, fix it and record it in Implementation Notes.
- No new endpoint, setting or migration.
- No test that patches the auth dependency. Two real `TestClient`s, each with its own cookie, are the two players.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Read own game | A and B each started; B `GET /api/game` | B's view: B's `playthrough_id` and nickname, never A's | — |
| Foreign playthrough, action | B sends `gift_choice` with A's `playthrough_id` | `409 game_changed`, `state` = B's current view | A's and B's rows and logs unchanged |
| Foreign playthrough, start | B has no game and sends `start` with A's `playthrough_id` | `409 game_changed`, B's none view | No row is created for B; A is unchanged |
| A's `request_id` reused by B | B sends B's own `gift_choice` with a `request_id` that A already used | Applied to B's game, not replayed from A's log | A is unchanged |
| Body names A | `PATCH`, `DELETE /api/account` or `PUT /api/account/password` with an extra `user_id`/`email` of A | Acts on B only (the extra field is ignored) | A's nickname, password, sessions and game are unchanged |
| A's password, B's session | B deletes or changes the password with A's password | `403 wrong_password` | A is unchanged |
| Logout | B `DELETE /api/session` or `/api/sessions` | Only B's sessions go | A's session still answers `GET /api/game` |
| No or ended session | No cookie, or a logged-out cookie replayed, on every authenticated route | `401 not_logged_in`, `state` null | Nothing is written |
| Shared PC | A plays in the tab, logs out; B logs in | B sees B's start, no trace of A | A's late answer is ignored (`aborted`) |

</frozen-after-approval>

## Code Map

- `backend/app/shared/persistence/game.py:216-218` (start) and `:280-281` (`_apply_action`) -- the existing `game_changed` refusals. The replay lookup at `:185-197` searches only the caller's own row. Read it; don't change it.
- `backend/app/shared/api/auth.py:244,296` -- `current_session` and `CurrentSession`. Every authenticated route takes the user from here.
- `backend/app/features/account/api.py` (`PATCH`/`DELETE /api/account`, `PUT /api/account/password`; request models are `strict`, and extra fields are ignored) and `sessions_api.py` (`DELETE /api/session`, `/api/sessions`).
- `openapi.json` -- 12 operations today. The authenticated ones are `GET /api/game`, `POST /api/game/actions`, `PATCH`/`DELETE /api/account`, `PUT /api/account/password` and `DELETE /api/session`/`/api/sessions`.
- `backend/tests/helpers.py` -- reuse `sign_up`, `sign_up_body`, `start_body`, `gift_body` and `PASSWORD`.
- `backend/tests/test_game_api.py` -- reuse its pattern: `game_rows(sql, email)` and `assert_game_refusal`. Single-player foreign-id cases are already at `:211` and `:637`, so don't repeat them.
- `backend/tests/conftest.py` -- `app`, `client` and `sql` fixtures. A second player is `TestClient(app)` opened in a `with` block.
- `frontend/src/shared/api/reset.ts` (epoch and abort), `game.ts:43-100` (`sendAction`, whose `aborted` path leaves the store alone) and `store.ts`.
- `frontend/src/shared/api/client.test.ts:321-348` -- reset tests for `getGame`. The new case adds a `sendAction` in flight plus the next player's envelope.
- `frontend/src/features/account/LogInForm.tsx:51` and `MenuActions.tsx:86-143` -- login and logout call `reset()`.
- `frontend/e2e/gift.spec.ts` (sign-up via `page.request`, goal, gift) and `login.spec.ts:53-70` («Logg ut», the login form).

## Tasks & Acceptance

**Execution:**
- [x] `backend/tests/test_isolation.py` -- new. Add a `two_players` helper with clients A and B, each signed up and started. Then:
  - one test per I/O row above, with `game_rows` plus the user and session rows compared before and after for the other player
  - a parametrized 401 test over every authenticated operation, with no cookie and with an ended cookie
  - `test_every_route_is_covered`: the set of `(method, path)` from `app.openapi()` equals the two-player table's keys plus `PUBLIC`, with a message telling a later story to add its route
- [x] `frontend/src/shared/api/game.test.ts` -- one case: A's `sendAction` is out; `reset()` runs; B's `getGame` fills the store; A's answer then arrives. The store holds B's envelope, B's page session, no `shownResult` and no chrome line.
- [x] `frontend/e2e/shared-pc.spec.ts` -- new, in all three browsers:
  - B is signed up through a separate `request.newContext()`, so the page has no cookie.
  - A signs up through `page.request`, picks a goal and sees the gift with A's nickname, then logs out with «Logg ut» in `/meny`.
  - B logs in through the form and lands on the life-goal start, with no text from A's nickname or gift on the page.
  - B picks a goal, and the gift's scene name holds B's nickname.
- [x] `.docs/planning-artifacts/epics.md` Story 2.10 -- no change unless the build differs. `deferred-work.md` gets nothing unless a finding is deferred.

**Acceptance Criteria:**
- Given the backend test suite, when a route is added without a two-player case or a `PUBLIC` entry, then `test_every_route_is_covered` fails and names the route.
- Given the full verification run, when it completes, then every new test passes in CI's three browsers, and no existing test changes.

## Implementation Notes

- **A real leak, fixed (AD-18):** the shared-PC e2e found A's last announcement («Du har fått 11 000 kr») still in the polite live region on B's start screen, after A's logout and B's login. A screen reader could read it. `reset()` now also calls `clearAnnouncements()` (new in `shared/ui/LiveRegion/announce.ts`). Every caller announces after `reset()`, never before, so no message of theirs is lost. The spine's AD-18 and its `.memlog.md` say so in the same branch. Tests: `frontend/src/shared/api/reset.test.tsx`. `HjemStatus.test.tsx` and `game.test.ts` mock `announce`, so their mocks gained `clearAnnouncements`, the only edit to existing tests.
- **One client, two cookie jars:** the Code Map suggested a second `TestClient`, but the app's pool is bound to one client's event loop (`tests/test_logout.py:51-56`). `test_isolation.py` therefore swaps each player's `httpx.Cookies` jar into the one client (`playing_as`). Copying the jar, not a `dict`, keeps a re-issued cookie from clashing on its domain (`CookieConflict`).
- **The «A's password» rows:** A changes their password first, so A's and B's passwords differ, and B's `403 wrong_password` proves the check runs against B.
- **The late answer:** `game.test.ts` mocks the client, so the case feeds `aborted`, which the real client answers for a request sent before `reset()` (`client.test.ts`, «ignores an answer that arrives after reset()»).
- **Verification (2026-12-04, local, Windows):**
  - Backend ruff, format and lint-imports (4 contracts) are clean, and the full pytest suite passes: 804 tests, plus the 115 `caplog` tests rerun with logging on.
  - Frontend lint, format, typecheck and 268 Vitest tests pass.
  - `shared-pc.spec.ts` passes in chromium, webkit and firefox. The full e2e run first hit the 60-an-hour sign-up limit; after clearing it, every test passes with one worker except three WebKit tests: `first-screen.spec.ts:106` (#204), `life-goal.spec.ts:27` (#215) and `reset.spec.ts:97` (a timeout: the test runs past 30 s in WebKit). All three also fail with `main`'s frontend code (`reset.ts` and `announce.ts` stashed, image rebuilt), so they are not from this change. They are fixed on their own branch, `herding/webkit-tester` (spec-gh-204-herding-webkit-tester.md).

- **Review pass 1 (2026-12-04):** 3 layers, 26 findings; 13 patched, 10 rejected, 3 false; none needed a loopback. The main one: `DeleteAccountSheet` announced «Brukeren er slettet.» *before* `onGone` → `reset()`, which now empties the region, so the confirmation was lost. It now announces after `onGone`. `MenuActions.test.tsx` checks the order, and `delete-account.spec.ts` reads the region. This also changed two existing tests (assertions added). The spine's AD-18 now states the caller rule. The isolation tests' `footprint` now also compares `last_active_at`, `is_test`, `stay_logged_in` and `last_seen_at`, read before the other player's own requests. The 401 test also covers an expired session. A new test checks that every `PUBLIC` route answers without a session (never 401). After the patches: backend 38 isolation tests pass, Vitest 268 pass, and `shared-pc.spec.ts` + `delete-account.spec.ts` pass in all three browsers.

- **After the merge of `main` (2026-12-04):**
  - Story 2.4 put the look step before the pengegave. The `request_id` isolation test now uses `avatar_choice`, each game's first step, and `shared-pc.spec.ts` goes through «Velg utseende».
  - CI on PR #230 then hit the sign-up limit (429 in Firefox, the last browser to run). One e2e run on the hardening branch made 57 sign-ups, and `shared-pc.spec.ts` adds 2 per browser. The user chose to raise the limit only for the CI stack: `SIGN_UP_LIMIT_PER_HOUR: "1000"` on the «Start the stack» step in `ci.yml`. The default stays 60 in the settings and in compose, as PRD FR-1 says (default 60, configuration), and the README says CI does this. No e2e test checks the limit itself.

## Spec Change Log

## Review Triage Log

| # | Layer | Finding | Verdict | Evidence / route |
|---|---|---|---|---|
| 1 | verification, blind, edge | `reset()` now wipes «Brukeren er slettet.»: `DeleteAccountSheet.tsx:109` announced before `onGone` → `reset()` | high | real: `MenuActions.gone` calls `reset()` synchronously after the announce. patch: announce after `onGone` |
| 2 | verification, blind, edge | No test catches #1 (`MenuActions.test.tsx` mocks both, e2e never reads the region) | medium | real. patch: call-order assertion in `MenuActions.test.tsx:725`, live-region check in `delete-account.spec.ts` |
| 3 | blind, edge | Spec, memlog and comments claim every caller announces after `reset()` | medium | real until #1 was fixed; now true (`NewPasswordForm` resets first, `DeleteAccountSheet` now too). Same root cause as #1, fixed with it |
| 4 | blind | The caller-ordering rule lives only in comments and the memlog, not in the spine | low | real; one clause. patch: AD-18 now states it |
| 5 | blind | Frozen «Never» says two real `TestClient`s; the build uses one client with two cookie jars | low | real wording gap, recorded in Implementation Notes; the intent (no patched auth, real cookies) holds. The fix is a spec edit, so rejected |
| 6 | blind, edge | Names differ from the task (`two_players`/`game_rows` vs `two`/`footprint`) | low | cosmetic; the fix is a spec edit. rejected |
| 7 | blind | The spec file isn't in the diff | false | it is left out of the review diff on purpose and committed at step 5 |
| 8 | blind, edge | Route guard reads `app.openapi()`, so an `include_in_schema=False` route escapes | low | real but unlikely: only `/openapi.json` and `/docs` are hidden, and the frontend's typed client is generated from the OpenAPI document (AD-13), so a hidden game route would be unusual. Walking `app.routes` needs recursion over this FastAPI's `_IncludedRouter`. rejected |
| 9 | blind | Adding a route to `CASES` only forces the 401 test, not a two-player test | low | real; a semantic check can't be automated, and the guard's message asks for the test. rejected |
| 10 | blind | Nothing checks that a `PUBLIC` route really runs without a session | low | real, and the fix is a small test. patch: `test_a_public_route_answers_without_a_session` |
| 11 | blind, edge | `footprint` omits `last_active_at`, `last_seen_at`, `stay_logged_in`, `is_test` | medium | real: a cross-player write to them would pass. patch: compared now |
| 12 | blind | `footprint` doesn't compare `reset_links` | low | no player in these tests has a reset link, so there is nothing to compare without new setup. rejected |
| 13 | edge | A's own `GET` can slide A's `expires_at` after 60 s, making the comparison flaky | low | real on slow CI in two tests that compared after A's own read. patch: compare before |
| 14 | blind | 401 test lacks an expired session | medium | real; expiry is the commonest way a session ends (AC). patch: `expired` parameter |
| 15 | blind | 401 test lacks a deleted user and a tampered JWT | low | covered per route by `test_change_nickname.py:262` and the JWT checks in `test_auth.py`. rejected |
| 16 | blind | The 401 helpers send no `X-Client-IP`, so a limiter could make them order-dependent | false | the auth dependency answers 401 before any handler counts attempts |
| 17 | blind | `start_body("v1", …)` hard-codes the version | low | real; a direct correction. patch: the version from the none view |
| 18 | blind | The `game.test.ts` case doesn't check that nothing is announced after `reset()` | low | direct assertion. patch |
| 19 | blind | The e2e reads the live region only through `body.innerText` and never checks `/` | low | real gap. patch: region and `/` checked |
| 20 | blind | `epic-2-context.md`: «2.4 `setup_avatar`» lost its verb | low | real. patch |
| 21 | blind | «2.4 is in review» contradicts `sprint-status.yaml` (backlog) | low | real; the sprint file on `main` lags PR #223. patch: «has an open PR» |
| 22 | blind | Spec `in-review` vs sprint `in-progress` | false | the workflow syncs the sprint status at step 5 |
| 23 | edge | `reset()` doesn't clear `game.ts`'s `inFlight`, so B's first action could be `busy` | low | pre-existing and practically unreachable: the abort settles long before B's login, navigation and first tap. rejected |
| 24 | edge | AC «no existing test changes» is false (mocks gained `clearAnnouncements`) | low | recorded in Implementation Notes; the fix is a spec edit. rejected |
| 25 | edge | `game.test.ts` mocks the client's `aborted`, so a client regression wouldn't show there | low | `client.test.ts` «ignores an answer that arrives after reset()» covers the client half, as the case's comment says. rejected |
| 26 | edge | Intent says tests, not features, yet `reset()` changed | false | the frozen «Never» allows a production fix when a test finds a real leak, which happened |

### Review Findings

Code review of PR #230 before merge (2026-12-04), against `origin/main`, with four layers: blind, edge, verification, acceptance.

- [x] [Review][Patch] `NewPasswordForm` resets and then announces «Passordet er endret.», but no test pins that order. Swapping the two calls would wipe the confirmation without failing a test (medium; verification) [frontend/src/features/account/NewPasswordForm.test.tsx:105]
- [x] [Review][Patch] One local e2e run with the default limit makes about 63 sign-ups, which is over 60. The README should say to raise the limit for every full run, not only for repeated runs (medium; acceptance) [README.md:83]
- [x] [Review][Patch] The route guard's second message parses as `set(CASES) | (PUBLIC - routes)`, so it lists every `CASES` route (low; blind, edge) [backend/tests/test_isolation.py:408]
- [x] [Review][Patch] The foreign-playthrough action sends `gift_choice` while `setup_avatar` is pending, so it doesn't show that a valid action is stopped. `join`'s docstring still says the gift is pending. Both are stale since Story 2.4 (low; blind) [backend/tests/test_isolation.py:53,150]
- [x] [Review][Patch] The public-route test accepts 404, 405 and 500 as long as the answer isn't 401 (low; blind, edge) [backend/tests/test_isolation.py:418]
- [x] [Review][Patch] The `DELETE` and `PUT` cases name A only by `email`, not by `user_id` as the I/O row says (low; blind, acceptance) [backend/tests/test_isolation.py:230,248]
- [x] [Review][Patch] With the limit at 1000, the Caddy check can no longer get a 429 but still accepts one. The step comment still says «with no .env» (low; blind) [.github/workflows/ci.yml:150,234]
- [x] [Review][Patch] No test shows that `clearAnnouncements()` drops a message waiting for the region (low; blind) [frontend/src/shared/ui/LiveRegion/LiveRegion.test.tsx]
- [x] [Review][Defer] `epic-2-context.md` still tells 2.4 to «replace that branch», although 2.4 is done (#223) [.docs/implementation-artifacts/epic-2-context.md:36] — deferred: agent-context file; it is updated when Epic 2's context is next refreshed

**Rejected**

- B's footprint is compared after B's own request (slide after 60 s): low. It needs more than 60 s between two steps of one test, and the fix would filter columns per comparison.
- Query parameters and headers naming A are untested: low. FastAPI binds only declared parameters, and none of the routes declares one.
- The logout row doesn't read B's session rows: low. `test_logout.py` covers that both logouts end the sessions.
- The guard enforces only a `CASES` entry, and misses hidden routes: already rejected as #8 and #9.
- Spec status, empty change log, «two real `TestClient`s», the AC «no existing test changes», and `delete-account.spec.ts` missing from Verification: each fix is an edit to this spec. The deviations are in Implementation Notes and #5 and #24.
- Files outside the story (`epic-2-context.md`, `ci.yml`): false. They come from the merge of `main` and from the CI limit that was chosen for this PR.
- `EXPERIENCE.md` not updated, and no NFR-2 cited: low. Nothing in it contradicts clearing the region; the ordering rule is in AD-18.
- The late answer isn't tested end to end: low. `game.test.ts` and `client.test.ts` cover it, and an e2e would need a request held in flight.
- `assert_game_refusal` is copied from `test_game_api.py`: low. Both copies fail loudly if the refusal shape changes.
- `nicknameSaved` announces, then a 401 on the refetch clears it: low. It needs the session to expire between the two requests, and the logged-out screen is then the right thing to hear.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache` -- expected: clean
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode uv run pytest tests/test_isolation.py tests/test_game_api.py` (compose db up) -- expected: pass
- `cd frontend && npm run lint && npm run format:check && npm run typecheck && npm test` -- expected: pass
- `docker compose up -d --build --wait && cd frontend && npx playwright test e2e/shared-pc.spec.ts` -- expected: pass in chromium, webkit and firefox
