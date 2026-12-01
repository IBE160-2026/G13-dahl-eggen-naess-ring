---
title: 'Story 1.3: Create a user'
type: 'feature'
created: '2026-12-01'
status: 'done'
route: 'dispatch'
baseline_commit: 'ed7b5ae340cc4ca9bc8b0538550cc9b57c0eb2fc'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/EXPERIENCE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** There are no accounts. A new player must be able to create a user with email, password and nickname, so the game can be saved and only they reach it, and every later account story (1.4–1.10) needs the `users` table, the FR-1 validators, sessions and the frontend API client to build on.

**Approach:** Add `users`, `sessions` and `auth_attempts` (one migration, RLS on), a `POST /api/account` sign-up in the `account` slice with the FR-1 validators, a per-network limit and a session cookie, a minimal session check behind `GET /api/game`; and in the frontend the generated API client, `/ny-bruker` (form → email check step), static `/personvern` and a placeholder `/hjem`.

Cites: FR-1, FR-5; NFR-3, NFR-7; AD-3, AD-4, AD-10, AD-13, AD-14, AD-17, AD-18, AD-20, AD-21; UX-DR36. Slice: `shared` (users, sessions, auth) + `account`. Stacked on Story 1.2 (`story/1.2-forste-skjerm`, PR #173); rebased onto `main` once #173 merges (user, 2026-12-01).

## Boundaries & Constraints

**Always:**
- Request `{email, password, nickname, stay_logged_in}`, all required (omitted → `missing`, `null`/wrong JSON type → `wrong_type`). Success: `204`, `Set-Cookie`, no body, no email sent.
- Email: one `normalize_email` (strip outer whitespace, lower-case; dots and `+tags` kept). `invalid_email` unless, after normalizing, it has exactly one `@`, a non-empty local part, a domain with a dot not at either end, no whitespace, and ≤ 254 characters. Uniqueness on the normalized value via `INSERT … ON CONFLICT DO NOTHING RETURNING` → `409 email_in_use` with `fields: [{email, email_in_use}]`.
- Password: 8–128 code points (settings), never trimmed or content-checked; stored as `bcrypt(base64(sha256(pw)))`. Nickname: NFC, then trim, then 2–16 code points (settings); allowed are Unicode letters (category L*), `0-9`, space and `-`, else `invalid_chars`. One `validate_sign_up` collects every failing field (`too_short`, `too_long`, `invalid_chars`, `invalid_email`) into one `422`.
- Limit: every sign-up request reaching the handler is counted in `auth_attempts` (`kind='sign_up'`, `network_key` = hex HMAC-SHA256 under `HASH_SECRET` of `net:<IPv4 or IPv6 /64>`), checked first under a transaction advisory lock on the key; above `SIGN_UP_LIMIT_PER_HOUR` (60) → `429 rate_limited`, `fields: []`. The network comes only from `X-Client-IP`, which Caddy sets from the peer address; missing header → fixed placeholder network in `local`/`ci`, `500` in `playtest`.
- Session: row `{id, user_id, created_at, last_seen_at, stay_logged_in, expires_at}`, `expires_at` = now + 30 min (unticked) or 30 days (ticked), both settings. Cookie `lm_session`: HS256 JWT `{sid, exp}` under `JWT_SECRET`, httpOnly, `SameSite=Lax`, `Path=/`, `Secure` outside `local`/`ci`, `Max-Age` only when ticked. `users.last_active_at` = creation time.
- `GET /api/game`: the session check (valid JWT, row exists, `expires_at` > now) → `200 {status: "none"}`, otherwise `401 not_logged_in`.
- One request DB session that commits on normal exit and on `AppError`, rolls back otherwise. The sign-up attempt is counted in its own short transaction, committed before validation and bcrypt, so it survives any refusal and the per-network lock isn't held while hashing (renegotiated in the 2026-12-01 review; see Spec Change Log). No log line holds email, password or nickname; refusals log `code` only.
- Every new route declares its error responses with `ErrorEnvelope`; `openapi.json` and the generated frontend types are committed and CI fails if either is stale.
- Frontend: only `src/shared/api/` calls `fetch` (openapi-fetch + openapi-typescript); account calls are never retried. `reset()` aborts in-flight requests and bumps an epoch; a completed sign-up calls it before `router.replace('/hjem')`. Confirm is single-flight (`aria-disabled` while pending; a second press sends nothing). After a transport failure the form calls `GET /api/game` once: `200` → `/hjem`, otherwise the transport message.
- `/ny-bruker` («Lag bruker · LifeMode»), mockup `V.opprett`: «E-post» (`type=email`, `autocomplete=email`), «Passord» (`autocomplete=new-password`, hint «Minst 8 tegn.»), «Hva skal vi kalle deg?» (`autocomplete=nickname`, hint «2–16 tegn. Trenger ikke være ditt ekte navn. Bare du ser det.») with the live preview «Slik ser det ut i spillet» / «Hei <nick>! Konsert lørdag? Billetten er 750 kr.» («…» when empty, `aria-hidden`), «Forbli innlogget på denne enheten» unticked, the «Dette lagrer vi» box with the short player information and a link to `/personvern`, «Fortsett», and «Har du bruker? Logg inn». Native `required` and `type=email` only. «Fortsett» → check step («Sjekk at e-posten er riktig», the address, «Lag bruker» / «Endre e-post»; focus on its h1); «Endre e-post» returns with every value kept and focus on the email field.
- Server refusals return to the form: each field error on its field (`aria-invalid`, message linked by `aria-describedby` after the hint, red border), focus on the first; copy from EXPERIENCE State Patterns plus «Kallenavnet kan ha høyst 16 tegn.» and «Passordet kan ha høyst 128 tegn.»; `email_in_use` carries the links «Logg inn» (`/logg-inn`) and «lag nytt passord» (`/glemt-passord`).
- `/personvern` («Personvern · LifeMode») is static and fetches nothing; it and the info box render from one source module built from the PRD's NFR-3 list (items 1–9; the 12-month deletion is left out until its job is built).
- `/hjem` («Hjem · LifeMode») calls `GET /api/game` once: `200` → h1 «Hjem» and «Du er logget inn.»; `401` → `router.replace('/')`.

**Never:** No login, logout, session sliding, `last_active_at` writes or entry check on `/`, `/logg-inn` or `/ny-bruker` (1.4); no reset links (1.5); no `sign_up_guard`, `tester_codes` or `is_test` (1.8); no game store beyond `reset()` (2.2); no email sending; no per-address sign-up limit; no client-side length or character checks.

**Decisions (2026-12-01):**
- 1.3 builds the `sessions` model, session creation and the minimal session check because its ACs need the cookie and `GET /api/game`; 1.4 extends the check with sliding expiry, the `last_active_at` write and the forgery tests. epics.md (1.3 and 1.4 Slice lines), `epic-1-context.md` and spine AD-17 (`/hjem` "arrives only with Story 1.4") are updated in this PR.
- Copy with no source, ours to adjust: `429` «For mange forsøk herfra. Prøv igjen om en stund.»; transport failure «Fikk ikke kontakt med LifeMode. Sjekk nettet og prøv igjen.»; `/hjem` placeholder text as above.
- `email_in_use` links to `/logg-inn` and `/glemt-passord`, which 1.4 and 1.5 build; until then they hit the Norwegian 404 page.
- Spec kept whole above the token guideline, because epics.md defines 1.3 as one cross-layer story (user, 2026-12-01).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Sign up | valid input, unused address, unticked | 204; users + sessions rows; session cookie without `Max-Age`; `GET /api/game` → 200 `status: none` | N/A |
| Stay logged in | ticked | cookie `Max-Age` 30 days; row `expires_at` +30 days | N/A |
| Address taken | ` Ola+x@Eks.no ` after `ola+x@eks.no` exists | 409 `email_in_use`, field `email`; no new row | N/A |
| Several invalid | password 7 chars, nickname «a», email «ola@» | 422 with all three fields at once | N/A |
| Too long | nickname 17 after trim; password 129 | 422 `too_long` on each | N/A |
| Combining æøå | «Björn» | accepted, stored NFC | N/A |
| Bad chars | nickname «Ola!» | 422 `invalid_chars` | N/A |
| Missing / null | each field omitted; each field `null` | 422 `missing`; 422 `wrong_type` (separate tests) | N/A |
| Limit | 61st request from one network in an hour | 429 `rate_limited`; attempt rows keyed by HMAC, no raw IP | N/A |
| No session | no cookie, bad JWT, deleted row, expired row | `GET /api/game` → 401 `not_logged_in` | N/A |
| Double tap | confirm pressed twice | one request | N/A |
| Lost response | sign-up succeeded, response lost | `GET /api/game` 200 → `/hjem` | transport message if not 200 |
| Logs | any sign-up | no line contains the email, password or nickname | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/settings.py` -- add `sign_up_limit_per_hour=60`, `password_min_length=8`, `password_max_length=128`, `nickname_min_length=2`, `nickname_max_length=16`, `session_idle_minutes=30`, `session_stay_days=30`; `test_settings.py:143` requires each in `.env.example`.
- `backend/app/shared/api/errors.py` -- `ErrorCode` (L24) and `FieldCode` (L32) gain the new codes; `MESSAGES` (L37) one Norwegian line per code (`test_api_errors.py:27` checks it). The `fields` emission and `_field_errors` (L104) are reused unchanged.
- `backend/app/shared/persistence/db.py` -- has engine/sessionmaker only; `app.state.sessionmaker` is set in `main.py`. Add the per-request session dependency here.
- `backend/app/shared/persistence/base.py` -- the one `Base`; new models go in `shared/persistence/models/` (spine AD-3, L475) and must be imported so `migrations/env.py` (which calls `build_kernel()`, autogen `compare_type=True`) sees them.
- `backend/migrations/` -- next revision `0002`, `down_revision="0001"`; call `enable_rls(table)` after each `create_table` (`script.py.mako`). `test_schema.py` fails on a table without RLS; `test_fk_targets.py` (`KERNEL_TARGETS`) is satisfied since all three tables are kernel.
- `backend/app/main.py` -- `create_app` includes only `build_health_router()`; add the account and life routers (main may import slices). Each router uses `APIRouter(prefix="/api")` as in `shared/api/health.py:27`, and declares errors like `health.py:31`.
- `backend/app/registry.py` -- `SLICES` = account, life; import each slice's `models` here only if a slice gets one (not needed now).
- `backend/app/shared/api/logging.py` -- `FIELDS` (L13) is the allow-list of `extra=` keys; use `code`, never add email/nickname keys.
- `backend/tests/conftest.py` -- `settings` fixture builds `Settings(app_env="ci", …)` (L262); add limit overrides there; `client = TestClient(app, raise_server_exceptions=False)`.
- `backend/pyproject.toml`, `backend/uv.lock` -- add `bcrypt` 5.x and `PyJWT` 2.x, regenerate the lock (`uv lock`).
- `infra/Caddyfile` -- `reverse_proxy` for `/api*` sets no headers today; add `header_up X-Client-IP {remote_host}`.
- `openapi.json` -- regenerate from `backend/`: `APP_ENV=ci DATABASE_URL=… uv run python -m app.cli openapi --output ../openapi.json`. CI's compose-smoke also diffs the served file.
- `frontend/src/shared/ui/` -- reuse `Button` (`variant`, `block`, `href`), `LockedButton`, `announce()`; `AppShell` without tabs for `/hjem`. `global.css` has no input styles: field styles go in the account slice's CSS module, colours only via tokens (stylelint/ESLint ban).
- `frontend/src/app/(start)/` -- route group that gets the `%s · LifeMode` title; new pages go here. `src/features/` does not exist yet: creating `account/` activates its ESLint zone automatically.
- `frontend/e2e/first-screen.spec.ts` -- the axe, off-origin, scroll and widths helpers are file-local; move them to `e2e/helpers.ts` to share.
- `frontend/package.json`, `Dockerfile` -- add `openapi-fetch` 0.17.x (dep) and `openapi-typescript` 7.x (dev); generated types live under `src/`, so the Dockerfile needs nothing new.
- Mockup `.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/mockups/index.html` -- `V.opprett` L650–673, field/check/info-box CSS L457–474 and L223, behaviour L1287–1313. Map its variables to tokens.
- Spine `ARCHITECTURE-SPINE.md` line 292 (AD-17 `/hjem` sentence); `epics.md` L619, L659; `epic-1-context.md` L140 -- the Decisions edits.

## Tasks & Acceptance

**Execution:**
- [x] `backend/pyproject.toml`, `uv.lock`, `app/settings.py`, `.env.example` -- deps and settings above.
- [x] `backend/app/shared/persistence/models/{__init__,users,sessions,auth_attempts}.py` + `migrations/versions/0002_accounts.py` -- `users(id uuid pk, email text unique, password_hash, nickname, created_at, last_active_at not null)`, `sessions` (FK `users` ON DELETE CASCADE, index on `user_id`), `auth_attempts(id, kind, address_key null, network_key, created_at)` with an index on `(kind, network_key, created_at)`, no FK; RLS on all three.
- [x] `backend/app/shared/persistence/db.py` -- `get_db` request dependency (commit on success and on `AppError`, else rollback).
- [x] `backend/app/shared/api/errors.py` -- codes `not_logged_in`, `email_in_use`, `rate_limited`; field codes `too_short`, `too_long`, `invalid_chars`, `invalid_email`, `email_in_use`; messages.
- [x] `backend/app/shared/api/auth.py` -- `hash_password`/`verify_password`, `network_key(request, settings)`, `hmac_key`, `create_session` + `set_session_cookie`, `current_session` dependency.
- [x] `backend/app/features/account/{validation,api}.py` + `features/account/tests/test_validation.py` -- `normalize_email`, `normalize_nickname`, `validate_sign_up`; `POST /api/account` (limit → validate → insert user → session → cookie).
- [x] `backend/app/features/life/api.py`, `backend/app/main.py` -- `GET /api/game`; include both routers.
- [x] `backend/tests/test_sign_up.py`, `test_auth.py` -- every matrix row on the backend side; log capture asserting no email, password or nickname; cookie attributes per env.
- [x] `infra/Caddyfile`, `openapi.json` -- `X-Client-IP`; regenerated schema.
- [x] `frontend/package.json`, `src/shared/api/{schema.d.ts,client.ts,reset.ts}` -- `api:types` (openapi-typescript from `../openapi.json`) and `api:check` scripts; typed client; `reset()`.
- [x] `frontend/src/features/account/` -- `SignUpForm.tsx` (+ `.module.css`, test), `privacy.ts` (one source), `PrivacyShort.tsx`, `messages.ts` (field-code → copy). `frontend/src/app/(start)/{ny-bruker,personvern,hjem}/page.tsx`.
- [x] `frontend/e2e/helpers.ts`, `e2e/sign-up.spec.ts` -- unique address per run; sign-up → `/hjem`; check step back keeps values; 422 all-at-once with focus; 409 with links; axe and no horizontal scroll on the three pages at the four widths; no off-origin requests.
- [x] `.github/workflows/ci.yml` -- `api:check` step in the `frontend` job.
- [x] Spine AD-17, `epics.md`, `epic-1-context.md` -- per Decisions.

**Acceptance Criteria:**
- Given a clean checkout, when `docker compose up --build` runs and a player signs up at `http://localhost:8080/ny-bruker`, then they land on `/hjem` showing «Du er logget inn.», and reloading `/hjem` keeps them there.
- Given a PR, when CI runs, then backend tests, the openapi staleness check, `api:check`, Vitest and Playwright (three browsers) pass, and axe finds no serious or critical issue on `/ny-bruker`, `/personvern` and `/hjem`.

### Review Findings

Code review of PR #176 (2026-12-01, second review, four layers: blind, edge, verification gap, acceptance).

- [x] [Review][Patch] (decided 2026-12-01: option b — count the attempt in its own short committed transaction; update spine AD-4 in the same PR) Sign-up lock is held through bcrypt, so a class on one network stalls the whole app — `_count_attempt` takes `pg_advisory_xact_lock` and holds it until the request commits, after `hash_password` (bcrypt), the insert and the session. Every other sign-up from the same network waits on the lock while holding a pool connection; `DB_POOL_SIZE` is 5 with `max_overflow=0` (AD-14), so 5+ pupils behind one NAT take the whole pool and every other request (including `GET /api/game` for other players) queues behind them. FR-1 names this case: "A school class can still sign up at the same time." The earlier triage row E2 rejected it as low; this review grades it medium because FR-1 names it. Options: (a) hash before taking the lock (refused requests also cost bcrypt); (b) count the attempt in its own short committed transaction before validation (a second transaction, deviates from AD-4's one request session → spine change); (c) keep as is and record in Decisions why FR-1's class case is acceptable. [backend/app/features/account/api.py:55]
- [x] [Review][Patch] DB-error tracebacks log the sign-up's email, nickname and password hash — `create_app_engine` lacks `hide_parameters=True`, so a `DBAPIError` on the users insert (connection drop, timeout) puts `[parameters: …]` into the `unhandled exception` traceback that `middleware.py` logs (NFR-3). [backend/app/shared/persistence/db.py:20]
- [x] [Review][Patch] No test sends a ticked «Forbli innlogget» — the only test that ticks it stops before `signUp`; the success test asserts `stay_logged_in: false`; e2e never ticks it. Replacing `values.stayLoggedIn` with `false` keeps CI green (FR-5). Add a Vitest case asserting `stay_logged_in: true`. [frontend/src/features/account/SignUpForm.test.tsx:122]
- [x] [Review][Patch] Caddy's `X-Client-IP` overwrite has only a source-text test — `test_caddy_sets_the_client_address_from_the_peer` greps the Caddyfile; compose-smoke runs `APP_ENV=local`, where a missing header silently becomes the placeholder network. Add a compose-smoke step that posts with a forged `X-Client-IP` and asserts no `auth_attempts.network_key` equals the HMAC of the forged value or of the placeholder (AD-10). [.github/workflows/ci.yml:138]
- [x] [Review][Patch] `GET /api/game` doesn't declare its 500 — it opens a DB session through `current_session` and can answer `internal_error`, but `responses` lists only 401; regenerate `openapi.json` and the types (frozen rule: every new route declares its errors; same as B12). [backend/app/features/life/api.py:25]
- [x] [Review][Patch] `/hjem` tells the player to check the network when the server refused — every non-401 refusal shows `TRANSPORT_MESSAGE`; show the envelope's `message` for refusals, as `SignUpForm` does. [frontend/src/app/(start)/hjem/HjemStatus.tsx:24]
- [x] [Review][Patch] `test_auth.py` imports helpers from `test_sign_up.py` — `cookie_attributes`, `set_cookie`, `sign_up_body`, `user_row`; Story 1.4's login tests need them too. Move them to `tests/helpers.py` or `conftest.py`. [backend/tests/test_auth.py:30]
- [x] [Review][Patch] The PR description doesn't match the code — it says «Hold meg innlogget» (the label is «Forbli innlogget på denne enheten»); "Etter innsending kommer et steg som ber spilleren sjekke e-posten" (the check step comes before the POST, and no email is sent); and the seven new settings are in `compose.yaml` and `.env.example`, while the README names only `SIGN_UP_LIMIT_PER_HOUR`. Correct the PR body. [PR #176 description]
- [x] [Review][Defer] Privacy item 2 names no data holder and gives no contact route (NFR-3 item 2 requires name and email; `privacy.ts` says only «teamet bak LifeMode») [frontend/src/features/account/privacy.ts:23] — deferred: the group hasn't chosen the data holder yet, and no real players reach the app before the playtest environment (Story 1.9); 1.9 fills in name and email before testers get access.
- [x] [Review][Defer] Privacy text says network addresses are kept «en kort stund», but nothing deletes `auth_attempts` rows [frontend/src/features/account/privacy.ts:31] — deferred: already tracked in `deferred-work.md` (cleanup job, spine AD-14/Jobs); the text is false until that job ships.
- [x] [Review][Defer] Privacy text describes features from 1.7 («Slett bruker») and 1.8 (only invited testers aged 18–20) that don't exist yet [frontend/src/features/account/privacy.ts:20] — deferred: the fix is an AC in Stories 1.7 and 1.8 to re-check the text; recorded in `deferred-work.md`.

**Rejected:**
- (blind) Advisory-lock key can collide with the daily jobs — low: no job exists yet, and a 32-bit `hashtext` collision with a job key is negligible; revisit when `shared/jobs` picks its key scheme.
- (blind+edge) `type="email"` blocks non-ASCII local parts, and Chrome sends IDN domains as punycode — low: real, but Norwegian providers rarely issue such addresses, and the fix needs a normalization decision; raise in 1.4 if it matters for login.
- (blind) `is_valid_email` accepts `ola@eks..no` and edge dots — low: matches the frozen rule; tightening it means editing the spec.
- (blind) Code Map still says `{remote_host}` and the Spec Change Log is empty — the fix edits the spec under review.
- (blind+acceptance) Spec `status: done` vs sprint `review` — false: the build marks the spec done when presented, and sprint status moves to `done` on merge.
- (blind) Length limits configurable, but the UI copy is hard-coded — low: defaults match, and the fix adds public surface.
- (blind) No request body size cap — low: validation runs before bcrypt and is linear; the fix adds a guard.
- (blind+verification) Migration `downgrade()` never runs — low: matches the existing practice for 0001.
- (acceptance) Control characters refused beyond the frozen email rule — the fix edits the spec.
- (acceptance) Field-less refusals (429) stay on the check step — low: there is no field to return to, and the notice is announced.
- (acceptance) «Logg inn» links to `/logg-inn`, which 404s until 1.4 — low: lands in the same epic.
- (edge) Invisible Lo letters (U+3164 …) give a blank-looking nickname — low: unlikely among invited testers, and the fix adds a guard.
- (edge) `HjemStatus` may `router.replace('/')` after the player has left `/hjem` — low: a placeholder page, rare timing.
- (edge) Blocked cookies after a 204 bounce the player to `/` and a retry gives 409 — low: rare, and the fix adds a branch.

## Implementation Notes

- The kernel models are put on `Base.metadata` by `registry.py` importing `app.shared.persistence.models` (no slice has a `models.py` yet). `tests/test_schema.py` gained an autogenerate check that the migrations match the models.
- `get_db` is used through one alias, `DbSession = Annotated[AsyncSession, Depends(get_db, scope="function")]`: FastAPI 0.165's default scope runs the exit code after the response is sent, so the commit would race the client's next request. The settings reach handlers through `shared/api/deps.py` (`AppSettings`), so the slices don't import `app.settings`.
- `SignUpRequest` is strict, so a JSON string for `stay_logged_in` or a number for `email` is `wrong_type` too, not coerced. A lone surrogate in the email is `invalid_email` (it can't be stored).
- The test `settings` fixture raises `SIGN_UP_LIMIT_PER_HOUR`; the limit tests build their own settings with a limit of 3 and set `X-Client-IP`.
- `frontend/src/shared/api/schema.d.ts` is `eol=lf` in `.gitattributes`, since `api:check` (`openapi-typescript --check`) compares bytes and fails on a CRLF checkout.
- e2e: in Firefox (Playwright 1.65.1, Windows and Linux), axe crashes the page when it runs after Playwright has resolved a label (`getByLabel`, a named `region` query) on a page with a `section[aria-labelledby]`. `sign-up.spec.ts` finds the fields by `name` and the info box by its heading; the labels and descriptions are asserted in Vitest.
- The compose stack keeps the default limit of 60 sign-ups an hour, and every Playwright request comes from one network. One full e2e run signs up 12 times (4 per browser), so about five local runs within an hour reach `429`; `docker compose down -v` or deleting `auth_attempts` rows resets it.
- The player information's contact item names the team, not the playtest data holder by name and email (PRD NFR-3 item 2); the group adds the name in `features/account/privacy.ts`.
- Review patches (2026-12-01): all patch rows in the Review Triage Log applied (E1, E4, B6, B12, B13, V1–V4). Caddy now sets `X-Client-IP` from `{client_ip}` as spine AD-10 says; control characters in the email are `invalid_email`; `POST /api/account` declares its 500; compose sets the seven new settings inline, with `SIGN_UP_LIMIT_PER_HOUR` overridable for local e2e reruns (README); spine L39 and L475 name `auth_attempts` as a kernel table. New tests: commit visible at `http.response.start` (fails without `scope="function"`), six concurrent sign-ups at limit 3 → exactly three 204s (fails without the advisory lock), non-default lengths and lifetimes through the handler, and `/hjem`'s failure branch. The `auth_attempts` cleanup job is in `deferred-work.md`. Verified after patching: ruff, lint-imports, `uv lock --check`, pytest 193 passed against Postgres 17; ESLint, stylelint, tsc, `api:check`, Vitest (69 passed; the two `tokens.test.mjs` failures are the CRLF working copy on Windows, unchanged by this story); served `openapi.json` matches the committed file; Playwright 81/81 in Chromium, WebKit and Firefox (Linux container, compose stack).

## Spec Change Log

- 2026-12-01, second code review (decision by the reviewer, SE): the frozen "one request DB session" rule now has one exception. `_count_attempt` counts the sign-up attempt in its own short transaction (`Sessionmaker` dependency in `shared/persistence/db.py`), committed before validation and bcrypt. Why: with the attempt in the request session, the per-network advisory lock was held through bcrypt, so a school class signing up on one network (FR-1 names that case) queued while holding pool connections, and with `DB_POOL_SIZE` 5 and no overflow the whole app stalled. Spine AD-4's session discipline names the exception in the same PR. Test: `test_the_attempt_is_committed_and_the_lock_released_before_bcrypt` (fails on the old code).

## Review Triage Log

| # | Finding (review, 2026-12-01) | Verdict | Action |
|---|---|---|---|
| E1 | (edge) Caddy sets `X-Client-IP` from `{remote_host}`; spine AD-10 L181 says `{client_ip}`, so behind a proxy every player is one network | medium | verified against the spine; locally both are the peer. patch: `{client_ip}` (trusted proxies come with `CADDY_MODE` in 1.9), and the source-text test |
| E2 | (edge) advisory lock held through bcrypt; waiters hold pool connections | low | real, but only for simultaneous sign-ups from one network; any fix moves bcrypt before the limit (CPU cost on refused requests) or adds a second transaction. rejected |
| E3 | (edge) every 429 adds a row; `auth_attempts` grows without bound | medium | counting refused requests is the frozen intent; the growth is real because the spine's daily cleanup job (attempt rows older than 24 h) is not built. defer |
| E4 | (edge) NUL or other control character in the email passes `is_valid_email`, Postgres rejects `0x00` → 500 and the attempt row is lost | medium | verified: `\u0000` is valid JSON and not `isspace()`. patch: refuse category `C*` characters as `invalid_email` |
| E5 | (edge) email not NFC-normalized: composed vs decomposed letters give two accounts | low | non-ASCII local parts are rare and the frozen `normalize_email` is strip + lower. rejected |
| E6 | (edge) nickname of only hyphens/spaces («--») is accepted | false | FR-1 allows letters, digits, spaces and hyphens with no "must contain a letter" rule |
| E7 | (edge) settings allow min > max lengths | low | needs a misconfigured env; fix adds a validator. rejected |
| E8 | (edge) `get_db` commits on a 500 `AppError` after writes | false | spine AD-4 commits on `AppError`; the only 500 `AppError` (`client_network`) is raised before any write |
| E9 | (edge) lost response while another account's cookie is held → /hjem as that account | low | needs a logged-in player on /ny-bruker plus a lost response; 1.4's entry check sends a logged-in player away from /ny-bruker. rejected |
| E10 | (edge) `/hjem` stuck on «Laster …» when `getGame` is aborted | false | nothing on `/hjem` calls `reset()`, so the request is never aborted there |
| B1 | (blind) Caddy `{remote_host}` | — | same as E1 |
| B2 | (blind) advisory lock held long | — | same as E2 |
| B3 | (blind) `get_db` commits every `AppError` | — | same as E8 |
| B4 | (blind) frontend hard-codes 8/128/2–16 and duplicates backend messages | false | the frozen intent fixes these exact texts, and AD-13 gives form copy to the frontend |
| B5 | (blind) settings min ≤ max | — | same as E7 |
| B6 | (blind) `compose.yaml` lacks the new settings; no way to raise the limit for local e2e reruns | medium | verified: compose sets `DB_POOL_SIZE` and `LOG_LEVEL` inline (AD-14) and the Implementation Notes record local reruns hitting 429. patch: add them, with `SIGN_UP_LIMIT_PER_HOUR` overridable |
| B7 | (blind) nothing cleans `auth_attempts`; privacy text says "en kort stund" | — | same as E3 |
| B8 | (blind) privacy text describes «Slett bruker» (1.7) and the tester gate (1.8) before they exist | false | the frozen intent asks for NFR-3 items 1–9 and leaves out only the 12-month deletion; both land in this epic |
| B9 | (blind) `test_no_email_is_sent` can't fail | low | it fails once a sender logs `[email:mock]` on sign-up (1.5 adds the mock); cheap guard. rejected |
| B10 | (blind) no concurrency tests for the lock or the email race | — | lock part same as V2; the email race is guarded by the unique index and `ON CONFLICT`. rejected for the email part |
| B11 | (blind) `/hjem` failure state has no retry and no h1 while loading | low | placeholder page; a reload retries. rejected |
| B12 | (blind) `POST /api/account` doesn't declare its `500` | low | verified; the frozen intent says every route declares its errors. patch: add 500 to `responses`, regenerate `openapi.json` and the types |
| B13 | (blind) spine doesn't list `auth_attempts` as a kernel table (L39, L475) | low | verified; CLAUDE.md wants the source updated in the same PR. patch: name it on both lines |
| B14 | (blind) spec `in-review` vs sprint `in-progress` | false | sprint status moves to `review` when the build is presented (step 5) |
| B15 | (blind) the reviewed patch left out lockfiles, `schema.d.ts` and the spec | false | deliberate: generated files are checked by `api:check` and `uv lock --check`; the spec is withheld from the blind layer by design |
| V1 | (verification-gap) nothing tests that the commit runs before the response starts (`scope="function"`) | medium | pre-verified: TestClient waits for the app task, so removing the scope keeps CI green. patch: ASGI probe test |
| V2 | (verification-gap) the advisory lock is never exercised concurrently | medium | pre-verified: deleting the lock line keeps CI green. patch: concurrent test, limit 3, 6 requests → exactly 3 non-429 |
| V3 | (verification-gap) length and session-lifetime settings never checked through the handler | medium | pre-verified: literals in place of the settings keep CI green. patch: one handler test with non-default settings |
| V4 | (verification-gap) `/hjem` failure branch untested | medium | pre-verified. patch: transport and non-401 refusal cases in `HjemStatus.test.tsx` |
| V5 | (verification-gap, other) Caddy `{remote_host}` | — | same as E1 |
| V6 | (verification-gap, other) hard-coded lengths in copy | — | same as B4 |

## Design Notes

- `POST /api/account` (not `/sign-up`) keeps the `/api/<noun>` convention; 1.4 can add `POST`/`DELETE /api/session` for login and logout.
- The limit counts requests, not accounts, so refused spam also consumes the budget; the advisory lock (`pg_advisory_xact_lock(hashtext(key))`) keeps count-then-insert exact under concurrent requests.
- Session `expires_at` is set at creation only; until 1.4 adds sliding, an unticked session simply ends 30 minutes after sign-up.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports && uv run pytest` -- expected: all pass against Postgres 17.
- `cd frontend && npm run lint && npm run format:check && npm run stylelint && npm run typecheck && npm run api:check && npm test` -- expected: all pass.
- `docker compose up -d --build --wait && cd frontend && npm run e2e` -- expected: all pass in three browsers.
