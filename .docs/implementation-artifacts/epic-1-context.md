# Epic 1 Context: Konto og innlogging

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Lay the foundation every later epic builds on, and give players a safe account. The epic scaffolds the whole repo: compose with Caddy, backend, Postgres and frontend, CI with the slice-boundary checks, Alembic with RLS, settings, logging, the error envelope and the frontend shell with tokens and shared primitives. On top of that, a player can create a user with email, password and nickname, log in and out (on one device or all of them), reset or change the password, change the nickname and delete the account. The app runs locally with one command and no secrets, so the examiner can grade it, and it also runs in the hosted playtest environment, where only invited testers can sign up.

## Stories

- Story 1.1: Run the app from the README with one command (scaffold, CI)
- Story 1.2: Open the first screen on any device (frontend shell, tokens, primitives)
- Story 1.3: Create a user
- Story 1.4: Log in, stay logged in and log out
- Story 1.5: Get a new password with a reset link
- Story 1.6: Change my nickname
- Story 1.7: Delete my user
- Story 1.8: Let only invited testers sign up in the playtest
- Story 1.9: Reach the app in the playtest environment
- Story 1.10: Change my password (Extension tier)

## Requirements & Constraints

- **Account inputs:** email, password and nickname, plus «Forbli innlogget» (unticked by default). The app collects no real age and sends no email at sign-up. No email confirmation blocks play.
- **Email** is normalized by one function: outer spaces are trimmed and matching ignores case, but dots and `+tags` are kept. The address is typed once and shown back for checking (WCAG 3.3.7).
- **Password:** 8-128 characters (from settings), with no rules about what it contains. Paste and password managers must work. It is stored as `bcrypt(base64(sha256(pw)))`.
- **Nickname:** normalized to NFC, trimmed, 2-16 characters (letters including æøå, digits, spaces, hyphens). One FR-1 validation function checks it at sign-up and on a change. It is never logged and never stored in game state.
- **Only the sign-up `409 email_in_use` may reveal that an address has a user.** A failed login is neutral. A reset request gives the same response and does the same work for every address.
- **Limits** (all values from settings), counted in `auth_attempts` by HMAC-SHA256 keys under `HASH_SECRET`:
  - sign-up: 60 an hour per network
  - login: 10 failures per (address, network) in 15 minutes, then a 15-minute pause
  - reset: 1 a minute and 5 a day per address, plus a daily total cap
  - Only sign-up and login answer `429 rate_limited`. The reset link always works, even while logins are paused.
  - A wrong current password on a password change or deletion counts as a failed login (below).
- **Deleting the account (FR-44, NFR-3):**
  - The player must be logged in, must confirm, and must enter the current password. It can't be undone.
  - Afterwards the email address, nickname and game data are gone, every device is logged out, and an open device can save nothing more.
  - The same address can sign up again.
  - Core tier. The 12-month inactivity deletion job can be cut, and if it is, the player information must stop promising it.
- **Wrong current password** on deletion or on a password change:
  - The server answers `403 wrong_password`, deletes nothing and counts a failed login for (address, network).
  - When the count reaches the login limit (10 in 15 minutes, from settings), that request gets `401 not_logged_in` instead, this session row is deleted, and logins for the address from this network pause. This keeps a shared PC left logged in from being used to guess the password. Only sign-up and login ever answer `429`.
  - A correct password clears the count, as a successful login does.
- **Sessions:** unticked, a session ends after 30 minutes idle or when the browser session ends. Ticked, it lasts 30 days from the last play.
- **What revokes what:**
  - «Logg ut på alle enheter» deletes every session and every unused reset link.
  - A password change keeps only this device logged in and deletes unused reset links.
  - A completed reset logs out every device and logs this one in.
  - Deletion logs out every device, since sessions cascade. The same address can sign up again afterwards.
- **Privacy (NFR-3):**
  - No log line holds the email address, password, nickname or reset token. The one exception is the `local`/`ci` email stand-in.
  - The app uses no analytics or third-party requests.
  - `/personvern` is static and reachable before any account exists. A short version shows above the sign-up button. Both come from one source, the PRD's NFR-3 list.
  - Accounts are deleted after 12 months without activity, by a daily job that can be cut.
  - «Slett bruker» in the menu is how the player information says data is deleted.
- **Refusals (NFR-7):** the game state stays unchanged and the player sees short plain-Norwegian text. Each refusal has its own test, with `null` and an omitted field tested separately. Refusals are logged with `user_id` and `code` only.
- **Examiner run (NFR-6):** a clean machine with only Docker, no `.env`, and `docker compose up` per the README. Every external service falls back to a local stand-in. Password reset works locally through `[email:mock]` lines in the backend log.
- **Playtest (NFR-11, FR-50):**
  - Sign-up is gated by `PLAYTEST_RECORDS`. An address that isn't in `tester_codes` gets `403 sign_up_closed`. The guard runs before the email-in-use check.
  - No email is sent. The team prints reset links with `python -m app.cli reset-link <email>`.
  - A daily login check runs, and costs alert at USD 6 with a hard limit at USD 10.

## Technical Decisions

- **Pinned stack** (keep these exactly; exact pins live in the lockfiles):
  - backend: Python 3.12 with uv (`uv.lock`, `--locked`); FastAPI 0.165.x with Uvicorn (one worker); Pydantic 2 with pydantic-settings; SQLAlchemy 2.1.x async with asyncpg 0.32.x; Alembic 1.20.x; PyJWT 2.x; bcrypt 5.x; Jinja2; resend with the `async` extra
  - infrastructure: PostgreSQL 17; Caddy 2.11.x (at least 2.11.8)
  - frontend: Node 24 LTS (`engines.node: "24.x"`, `npm ci`); Next.js 16.4.x (at least 16.4.5) with React 19 (App Router, `output: 'standalone'`, Cache Components off); TypeScript 5.9.x `strict`
  - frontend tools: openapi-typescript 7.x with openapi-fetch 0.17.x; Vitest 5.x on jsdom; Playwright 1.65.x with @axe-core/playwright; ESLint 9.x, Prettier, stylelint, ruff
- **Layout (AD-21):**
  - `backend/app/{main,cli,registry,settings}.py`, `shared/{engine,content,persistence,api,jobs}`, `features/<slice>/` and `backend/{tests,migrations}`; `frontend/src/{app,shared,features}`; `infra/Caddyfile`; `compose.yaml`; `.env.example`; `openapi.json`.
  - Epic 1 slices: `account`, `playtest`, and `shared` for the kernel parts. The `users` and `sessions` models and the session check in `shared/api/auth.py` belong to the kernel.
  - A slice imports only itself and `shared`. `shared` never imports a slice. Only `main.py`, `cli.py`, `registry.py` and `src/app/` import slices.
  - Registration happens through `contrib.py` → `registry.build_kernel()`, never at module level. Every registration carries an explicit `order` that is unique within its point. `build_kernel()` fails on a duplicate `order` or a duplicate key (job name, CLI command). A PR that adds a registration updates `backend/tests/kernel_order.txt`. Cross-slice behaviour goes only through extension points.
- **Pure engine (AD-1):** `shared.engine` and `features.*.engine` import no sqlalchemy, fastapi, httpx, random, secrets, time, os or settings. Ruff bans `datetime.now`/`today`/`utcnow` there. Import-linter and ruff banned-api enforce this. A CI self-test plants violations and checks that lint fails on each.
- **Database (AD-3):**
  - The schema changes only through Alembic migrations, with a single head.
  - Every table enables RLS with no policies, through one helper. A CI test fails on any table without RLS.
  - All tables use one `Base`. Slice foreign keys point only at kernel tables. There is no game logic in SQL.
  - Migrations run from the entrypoint with `python -m app.cli schema upgrade`, never at app startup.
  - All child tables cascade from `users`. `tester_codes` and `auth_attempts` have no foreign key to `users`.
- **Sessions (AD-10):**
  - `sessions` rows hold `id`, `user_id`, `created_at`, `last_seen_at`, `stay_logged_in` and `expires_at`.
  - The cookie holds an HS256 JWT (`sid`, `exp`). It is `httpOnly`, `SameSite=Lax`, and `Secure` outside `local`/`ci`.
  - One auth dependency checks both the JWT and the session row. The row is the authority. After the `users` lock, a session or user row that is gone answers `401 not_logged_in`.
  - The dependency slides expiry at most once a minute and re-issues the cookie when it does. It writes `users.last_active_at`, which is NOT NULL; creating a session writes it too (changed in Story 1.7).
  - The client IP comes only from `X-Client-IP`, which Caddy overwrites. The network key is the IPv4 address or the IPv6 /64.
  - Reset links are stored as SHA-256 hashes, last 60 minutes, are used once, and a new link cancels older ones. The link format is `{PUBLIC_BASE_URL}/nytt-passord#token=…`, with the token in the fragment.
- **One deletion path:** every deletion, by the player or by the inactivity job, goes through `delete_account(session, user_id, kernel)` in `features/account`.
  - It follows the lock order below: `users FOR UPDATE`, then the sessions, then the playthrough, then the playtest record.
  - It deletes the user row with `DELETE … RETURNING`. Every child table cascades from `users` (sessions, reset links and any later user-keyed table). `tester_codes`, `auth_attempts` and `playtest_counters` have no foreign key to `users` and are not touched.
  - Then, in the same transaction, it calls each registered **on-account-deleted shell hook** in `order` as `hook(session, deleted)`, with `deleted = DeletedUser(user_id, normalized_email, is_test, removed)`.
  - Story 10.1 registers `playtest`'s hook, which deletes the records and counts `testers_left`. In Epic 1 no slice registers one yet, but the point must exist in the kernel.
- **Lock order (AD-4):** state-changing transactions lock `users FOR UPDATE`, then the sessions, then the playthrough, then the playtest record. This applies to deletion, password change, logout everywhere and reset. There is one `AsyncSession` per request, and the dependency commits or closes it. Handlers never call commit or rollback. Expected conflicts use `INSERT … ON CONFLICT DO NOTHING RETURNING`. The one exception: counting an auth attempt (AD-10) runs in its own short transaction from the same pool, committed before validation and password hashing and before the request session touches the database, so the per-key advisory lock is held only for the count and the insert (changed in Story 1.3 review). The dependency also commits on an `AppError` refusal; raise every refusal before the first write.
- **Attempt counting:** `auth_attempts` holds `kind`, `address_key` (nullable), `network_key` and `created_at`. Both keys come from the one auth key function.
  - Deleting the account is `DELETE /api/account` with `{password}`. It reads the session and user in a short transaction of its own before counting, so it holds one pool connection at a time; Story 1.10 reuses this (changed in Story 1.7).
  - Changing the password is `PUT /api/account/password` with `{current_password, new_password}`. It reads the caller the same way, checks the new password's length before counting (a too-short one is `422` with nothing counted), then counts and checks the current password as deletion does. On success it locks `users`, re-reads this session, sets the hash, deletes every session of the user, this one included, then gives this device a new session and cookie (session rotation, so a copied cookie stops working too; changed in the code review of PR #207), and deletes the unused reset links and the pair's failures (changed in Story 1.10).
- **Email (AD-11):** one module chooses the sender:
  - Resend when `RESEND_API_KEY` is set
  - the `[email:mock]` log stand-in in `local`/`ci`
  - the null sender in `playtest`, which logs only the template and `user_id`

  The forgot-password `200` response and `410 reset_link_invalid` both carry `reset_by: email|team`.
- **One origin (AD-12):**
  - Caddy routes `/api/*` and `/openapi.json` to the backend with the path unchanged, and everything else to the frontend.
  - The backend serves no frontend files and enables no CORS. Every `/api` response sends `Cache-Control: no-store`.
  - In the playtest, Vercel proxies `/api` and adds `x-origin-secret`. Caddy refuses a wrong secret with `403 origin_refused`.
- **Errors (AD-13):**
  - All errors are raised as one `AppError(code, status)`. The handlers for it, for `RequestValidationError` and for Starlette's `HTTPException` emit the envelope: `code`, a Norwegian `message`, `state` and, on account forms, `fields: [{field, code}]`.
  - Any other exception becomes `500 internal_error` in the access middleware, which logs the traceback once (Starlette's catch-all handler runs outside user middleware, so its 500 would miss `no-store` and the access line; spine AD-13, Story 1.1).
  - `HTTPException` maps 404 to `not_found` and 405 to `method_not_allowed`. Request-validation errors get the field codes `missing` (omitted field) and `wrong_type` (any other validation error, JSON `null` included).
  - Codes in this epic: `401 not_logged_in` / `login_failed`, `403 wrong_password` / `sign_up_closed` / `origin_refused`, `404 not_found`, `405 method_not_allowed`, `409 email_in_use`, `410 reset_link_invalid`, `422 invalid_input` (`too_short`, `too_long`, `invalid_chars`, `invalid_email`, `missing`, `wrong_type`), `429 rate_limited`.
  - FastAPI generates the OpenAPI schema. It is committed, and CI fails if it is stale. Every route declares its error responses, and `openapi.json` and the generated frontend types are regenerated in the same PR.
- **Settings (AD-14):**
  - Every setting is a pydantic-settings field in `backend/app/settings.py`, which imports nothing from `app`, and is listed in `.env.example`. Every operational limit (login limit and window, inactivity months, job hour) is one, with the PRD default.
  - `APP_ENV` (`local|ci|playtest`) has no default, so startup refuses without it. `compose.yaml` sets the local defaults inline.
  - Outside `local`/`ci`, startup refuses a secret shorter than 32 bytes or equal to its placeholder.
  - `DATABASE_URL` is normalized to `postgresql+asyncpg://`. Alembic and the CLI use `NullPool`.
  - Seeding (`cli seed --if-empty`) runs only in `local`/`ci`.
- **Logging and health:** JSON lines through stdlib `logging`. Uvicorn's access log is off. One middleware writes the access line, with no client address and no query string. `GET /api/health` returns 200 once content is loaded and the database answers.
- **Jobs convention:**
  - Daily jobs register as `(name, order, run(session, now, kernel, settings))` (`settings` changed in Story 1.7) and run in-process from `main.py`'s lifespan job runner at a fixed UTC hour, with one Uvicorn worker.
  - Each job holds a session-level advisory lock on its own connection for the whole run, so only one instance runs it.
  - Every job is an idempotent delete:
    - accounts with 12 months without activity (from settings), through `delete_account`; the job re-reads `last_active_at` after the `users` lock
    - expired sessions and expired reset links
    - `auth_attempts` rows older than 24 hours
  - The auth dependency's slide and session creation write `users.last_active_at` (NOT NULL). "Activity" means a login, any authenticated request, or a session's `last_seen_at` (changed in Story 1.7).
- **Frontend (AD-17 to AD-20):**
  - Only `shared/api/` calls `fetch`. API types are generated, never written by hand.
  - `reset()` runs after logout, deletion and a completed sign-up or reset. It aborts requests in flight and clears the store.
  - `/`, `/logg-inn` and `/ny-bruker` each call `GET /api/game` once on entry, and a `200` replaces the route with `/hjem`.
  - Account and session forms are single-flight with the submit locked and are never retried automatically. A lost response is never taken as done or failed.
  - A `401 not_logged_in` on a game route calls `reset()` and goes to `/logg-inn`. For a delete retry, the same `401` means the account is already deleted: call `reset()` and go to `/` with no error.
  - `tokens.css` is generated from DESIGN.md's frontmatter, and colours appear nowhere else.
  - Styles use CSS Modules with no component library. Fonts are local through `next/font/local`. Every page sends a CSP of `default-src 'self'`. There are no `NEXT_PUBLIC_*` variables.
  - Playwright runs against the compose stack in Chromium, WebKit and Firefox, with axe at WCAG 2.2 AA.
- **Tests:** pytest with `--import-mode=importlib` against Postgres 17 (no SQLite). Slice tests live in `features/<slice>/tests/`. Real-app and cross-slice tests live in `backend/tests/`.
- **Process:** each story has its own branch. Commits and the PR title start with `Story X.Y:`, and the PR lists the FR, NFR, AD and UX-DR IDs. Every PR is reviewed before merge, and nothing merges on red CI.

## UX & Interaction Patterns

- **Surfaces and routes:**
  - 01 `/`, with «Lag bruker» and «Logg inn»
  - 02 `/ny-bruker`, with a live nickname preview («Hva skal vi kalle deg?»), the «Dette lagrer vi» info box and the email-check step («Sjekk at e-posten er riktig», «Lag bruker» / «Endre e-post»)
  - 03 `/logg-inn`
  - 04 `/glemt-passord`
  - 26 `/meny`, its own route so its sheets stay one level deep. White 56 px rows with an icon, a label and a value or chevron, for nickname, password, the player information, new life, log out, log out on all devices and delete user; a row shows only when its feature is built. «Slett bruker» uses danger red text; the danger colour is reserved for that, «Si opp jobben» and form errors.
  - `/meny`'s password row reads «Endre passord» (`lock` icon, chevron) right after «Kallenavn». Its sheet holds «Passordet du har nå», «Nytt passord», the hint «Minst 8 tegn. Andre enheter logges ut.», «Endre passord» and «Avbryt». It shares the menu's single flight; a `204` closes it and announces «Passordet er endret.» on `/meny`, and a lost answer shows only the transport message, since no `GET` can tell whether the password changed (changed in Story 1.10).
  - 29 `/nytt-passord`, which reads the token, strips it from the address bar and validates it only on submit
- **Form errors:**
  - All errors show at once, with `aria-invalid`, linked messages and focus on the first error.
  - Fields use correct `autocomplete` values (email, current-password, new-password, nickname).
  - The client checks only `required` and `type=email`. The server checks every limit.
- **Copy:** use the exact texts in EXPERIENCE's State Patterns for login failed, email in use, email invalid, password too short, nickname invalid, sign-up closed, reset requested (`email` or `team` wording), link used, expired or incomplete, wrong password, and logged out elsewhere.
- **Delete flow:** a confirmation, then the current password.
  - The password field uses `autocomplete="current-password"`, and paste works.
  - A wrong password shows «Feil passord.» on that field, with `aria-invalid`, the message linked, and focus on the field.
  - On success, every device is logged out, the player lands on `/`, and the live region says «Brukeren er slettet.» (EXPERIENCE: User deleted; changed in Story 1.7).
  - A lost response shows «Prøv igjen».
- **Logged out elsewhere:** the next action shows the login screen with «Du ble logget ut. Logg inn igjen for å spille videre.»
- **Shared primitives** from Story 1.2:
  - the native `<dialog>` sheet, one level deep: focus moves in and returns to the opener, and Esc or a click on the scrim closes it; if the opener is gone, focus goes to the nearest stable heading
  - locked controls: a locked submit uses `aria-disabled` and stays focusable, with `aria-describedby` pointing at the reason, never a bare `disabled`
  - the focus ring, and one polite live region through `announce()`, which also announces saving
- **Interaction rules:**
  - Targets are at least 24 px, and 44 px for options and tabs.
  - There is no dragging and there are no timers. Motion is off under reduced motion.
  - The title format is «<screen> · LifeMode», with `lang="nb"`.
  - There is no horizontal scroll at 320, 390, 900 or 1280 px.

## Cross-Story Dependencies

- **Order of work:**
  - 1.1 (scaffold, CI) comes before everything else. 1.2 (shell, primitives, Playwright) comes before any screen story.
  - 1.3 builds `users` and the FR-1 validators, which 1.6, 1.8 and 1.10 reuse, plus the `sessions` model, session creation and the minimal session check behind `GET /api/game` that its ACs need. 1.4 extends that check into the full auth dependency (sliding expiry, the `last_active_at` write, the forgery tests), which every authenticated story uses (changed in Story 1.3).
  - 1.5 adds reset links and adds their deletion to 1.4's logout-everywhere path. 1.10, if built, adds the same deletion on password change.
  - 1.7 builds on 1.4 (`/meny`, logout, the attempt counter, the login pause and the `reset()` flows), on 1.5 for reset links (cascade) and on 1.6 for the menu's sheet pattern.
  - 1.7 creates the on-account-deleted hook point, which Story 10.1 registers for `playtest`, and the daily job runner and its registrations. 1.8's `users.is_test` and `tester_codes` feed `DeletedUser`.
  - 1.10 reuses 1.7's wrong-password counting exactly and adds deleting reset links on a password change.
  - 1.8 registers `sign_up_guard` into 1.3's sign-up and adds `users.is_test`, which Stories 10.1 and 10.2 use.
  - 1.9 needs 1.1 and 1.8, and runs the sprint-1 hosting spike (#92).
- **Into Epic 2:** in this epic `/hjem` is a placeholder page, and `GET /api/game` returns only `401` or `200` with `status: none` and the player's `nickname`, which the menu's «Kallenavn» row shows (changed in Story 1.6). Story 2.2 builds the real game view and adds playthroughs; `delete_account` must then lock them in order, and they cascade from `users`.
