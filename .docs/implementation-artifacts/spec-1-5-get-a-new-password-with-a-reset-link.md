---
title: 'Story 1.5: Get a new password with a reset link'
type: 'feature'
created: '2026-12-02'
status: 'done'
route: 'dispatch'
baseline_commit: '67214cf9b2fa68dd85b19d5bf4d593f7a38bc1c2'
review_loop_iteration: 1
context:
  - '{project-root}/.docs/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/EXPERIENCE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A player who forgets the password has no way back to the game. «Glemt passordet?» on `/logg-inn` leads to a 404 today. FR-3 promises a one-time link that works locally (NFR-6), in the playtest without email (NFR-11), and even while logins for the address are paused (FR-2).

**Approach:** In the `account` slice, add a `reset_links` table, one function that creates links for both the endpoint and a CLI command, an email module with three senders (AD-11), `POST /api/password-reset` (request a link) and `POST /api/password-reset/complete` (use it). Logout everywhere also deletes unused links. In the frontend, add `/glemt-passord` (surface 04) and `/nytt-passord` (surface 29).

Cites: FR-3 (FR-2, FR-4 and FR-5 for revocation); NFR-3, NFR-6, NFR-7, NFR-11; AD-3, AD-4, AD-10, AD-11, AD-12, AD-13, AD-14, AD-17, AD-18, AD-21; UX-DR45. Slice: `account` (+ `shared` for the envelope and logout everywhere's caller).

## Boundaries & Constraints

**Always:**
- **Table:** `reset_links` (`id` uuid, `user_id` FK → `users` ON DELETE CASCADE, `token_hash` text unique, `created_at`, `expires_at`), with RLS, made by migration `0003`. The model is `features/account/models.py`, imported by `registry.py`. The token is `secrets.token_urlsafe(32)`, and only its SHA-256 hex is stored. A link lives `RESET_LINK_MINUTES` (60).
- **Creating a link:** `create_reset_link(db, user_id, now, settings) -> str` deletes the user's older rows, inserts the new one and returns `{PUBLIC_BASE_URL}/nytt-passord#token=<token>`. The endpoint and the CLI both use it.
- **`POST /api/password-reset`:** the body is `{email}`, strict. It always answers `200 {reset_by}` for any string, so the response never tells whether the address has a user.
  - Normalize the address, then take `address_key` and the network.
  - In its own short transaction under an advisory lock on `reset:<address_key>` (the AD-4 exception), read the address's `reset_requested` rows. If there is one in the last minute or 5 in the last rolling 24 hours (settings), the request is held back. Otherwise insert one `reset_requested` row. A held-back request writes nothing.
  - Not held back, and the address has a user (looked up only when `is_valid_email`): create the link. The email is sent in a background task after the response, so Resend's delay never shows; the link row itself is still written before the answer (renegotiated by the user after the second review, 2026-12-03; see Spec Change Log).
  - **Null sender (`reset_by: team`):** no link is created, so the request counts but changes nothing, and a link the team printed with the CLI stays the only one (renegotiated by the user after review, 2026-12-02; see Spec Change Log).
  - **Daily cap:** with the Resend sender only, the link isn't created when `reset_sent` rows in the current UTC day have reached `RESET_DAILY_CAP` (80). A `reset_sent` row is written only when Resend accepted the email.
- **Email module** (`features/account/email/`): it picks one sender at startup.
  - `RESEND_API_KEY` set → Resend through `send_async`, `reset_by: email`.
  - `local`/`ci` without a key → the mock: one log line `[email:mock]` with the rendered email, `reset_by: email`.
  - `playtest` without a key → the null sender. It logs only the template name and `user_id`, and gives `reset_by: team`.
  - One Jinja2 text template, `reset_link.txt.j2`, in Norwegian. Every sender reports whether the email was accepted.
- **`POST /api/password-reset/complete`:** the body is `{token, password}`, strict. A password outside the FR-1 lengths → `422 invalid_input` with the `password` field, before any database work.
  - The new hash is computed in a thread first.
  - Then: lock `users FOR UPDATE` for the link's user (AD-4). Run `DELETE reset_links WHERE token_hash AND expires_at > now RETURNING`, and answer `410 reset_link_invalid` with `reset_by` when no row comes back. Update `password_hash`, delete every session of the user, and delete the address's `login_failed` rows on every network. Create a new session with `stay_logged_in=false`, set the cookie, answer `204`.
  - An unknown, malformed, used, expired or replaced token → `410`.
  - No limit applies, the login pause included.
- **Error envelope:** it gains an optional `reset_by` field (`email|team`), sent only on `410`. `openapi.json` and `schema.d.ts` are regenerated.
- **Logout everywhere** (`DELETE /api/sessions`) also deletes the user's `reset_links`, after the `users` lock.
- **CLI:** `python -m app.cli reset-link <email>` normalizes the address, prints the link to stdout and exits 0. An unknown address prints «Ingen bruker med den e-posten.» to stderr and exits 1. Neither the address nor the link is ever logged.
- **Logs:** no log line holds an email address or a token, outside the `[email:mock]` line. Refusals log `code` only.
- **`/glemt-passord` («Glemt passordet? · LifeMode», mockup `V.glemt`):**
  - h1 «Glemt passordet?», «E-post» (`autocomplete=email`, `type=email`, `required`), «Send lenke», «Tilbake til innlogging» → `/logg-inn`. Single-flight, never retried.
  - On `200`, the form becomes the EXPERIENCE «Reset requested» text for `reset_by`, with focus on its h1 and «Til innlogging» → `/logg-inn`.
  - A transport failure shows the 1.3 transport message. Other refusals show the envelope's message.
- **`/nytt-passord` («Nytt passord · LifeMode»):** a client page.
  - First it reads `#token=`, then strips the fragment with `history.replaceState`.
  - Without a token it shows only «Lenken er ikke hel. Åpne lenken på nytt fra meldingen du fikk.»
  - With a token: h1 «Lag nytt passord», the field «Nytt passord» (`autocomplete=new-password`) and «Lagre passordet», single-flight. The link is checked only on submit.
  - `204` → `reset()`, `announce("Passordet er endret.")`, `router.replace('/hjem')`.
  - `410` → the State Patterns text for `reset_by`, focused. `email` adds the link «Få en ny lenke» → `/glemt-passord`.
  - `422` → the 1.3 field message on the field.
  - Transport → one `GET /api/game`: `200` → done as for `204`. Otherwise the transport message.
- **Settings**, each in `.env.example` and `compose.yaml`: `RESET_LINK_MINUTES=60`, `RESET_PER_ADDRESS_PER_MINUTE=1`, `RESET_PER_ADDRESS_PER_DAY=5`, `RESET_DAILY_CAP=80`, `RESEND_API_KEY` (unset), `EMAIL_FROM`.
- **README:** say how to find the `[email:mock]` line (`docker compose logs backend | grep email:mock`).

**Never:**
- no `429` on reset;
- no reset limit check that reveals whether the address has a user;
- no token in a URL query or a log;
- no session left alive after a completed reset, apart from the new one;
- no game-state change;
- no password change, nickname or deletion work (1.6, 1.7, 1.10);
- no cleanup job (#174);
- no entry check on `/glemt-passord` or `/nytt-passord`.

**Decisions (2026-12-02, planning):**
- The routes are `POST /api/password-reset` and `POST /api/password-reset/complete`. The planning docs name no paths.
- Only requests that pass the limits are counted (`reset_requested`). If held-back requests counted too, a classmate could keep an address blocked forever at one request a minute.
- The email is sent after the response, as a background task. A known address would otherwise answer later than an unknown one whenever Resend is on.
- The daily cap is built: it is small, and it is the AD-10 rule for the Resend sender.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Known address | local, user exists | 200 `{reset_by:"email"}`; one `reset_links` row (hash only); one `[email:mock]` line holding `{PUBLIC_BASE_URL}/nytt-passord#token=` | N/A |
| Unknown / malformed | no user; `ola@`; NUL | the same 200 body; one `reset_requested` row; no link, no email | N/A |
| Per-minute limit | 2nd request within 1 min | the same 200; no new link or row | N/A |
| Per-day limit | 6th within 24 h | the same 200; no new link | N/A |
| Daily cap | Resend fake, 80 `reset_sent` today | the same 200; no link | mock sender: no cap |
| New link cancels | two links a minute apart | the first → 410, the second works | N/A |
| Playtest | null sender, known address with a CLI link | 200 `{reset_by:"team"}`; one `reset_requested` row; no new link, and the CLI link still works | N/A |
| Complete | valid token, 2 sessions | 204; both sessions gone; a new one (no `Max-Age`); hash changed; nickname and `last_active_at` unchanged; old password fails, new one logs in | N/A |
| Login paused | 10 `login_failed` rows, then complete | 204; the address's `login_failed` rows are gone | N/A |
| Used / expired / unknown | the same token twice; `expires_at` passed; random | 410 `reset_link_invalid`, `reset_by` | N/A |
| Concurrent use | the same token twice at once | one 204, one 410 | N/A |
| Bad password | 7 or 129 characters | 422 `password` `too_short` / `too_long`; the link still works | N/A |
| Missing / null | each field omitted or `null`, on both routes | 422 `missing` / `wrong_type` | N/A |
| Logout everywhere | an unused link exists | the link row is deleted | N/A |
| CLI | known; unknown | stdout link, exit 0; stderr text, exit 1; nothing logged | N/A |
| No token | `/nytt-passord` without a fragment | the incomplete text; no field | N/A |
| Logs | every reset path | no line holds the address or the token except `[email:mock]` | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/features/account/sessions_api.py` -- copy `count_login_failure` (its own `sessionmaker()` transaction, `pg_advisory_xact_lock(hashtext(:key))`) for the reset count, and `_refuse`, `responses=` and `run_in_threadpool` from here. `log_out_everywhere` (L206) gets the `reset_links` delete after its lock. Put the reset routes in a new `features/account/reset_api.py` (`build_reset_router()`), included from `backend/app/main.py`.
- `backend/app/shared/api/auth.py` -- reuse `hash_password`, `address_key`, `network_key`, `create_session`, `set_session_cookie` and `hmac_key` (which encodes with `surrogatepass`). Don't change the session check.
- `backend/app/features/account/validation.py` -- reuse `normalize_email`, `is_valid_email` and the FR-1 password-length check (`Limits`) without changing them.
- `backend/app/shared/api/errors.py` -- add `ErrorCode.reset_link_invalid` with its `MESSAGES` text («Lenken virker ikke lenger.»). Add `ErrorEnvelope.reset_by: Literal["email","team"] | None = None`, plus an optional `reset_by` on `AppError` that `envelope()` emits only when set.
- `backend/app/shared/persistence/models/auth_attempts.py` -- the `kind` comment adds `reset_requested` and `reset_sent`. Migration `0003` also adds the index `(kind, address_key, created_at)`. The address lookups need it, and it fixes 1.4's B2.
- `backend/migrations/versions/0002_accounts.py` -- the pattern for `0003_reset_links.py`: `op.create_table`, named constraints and `enable_rls`.
- `backend/app/registry.py` -- the comment shows how to import a slice's `models` module. `tests/test_layout.py` checks it.
- `backend/app/cli.py` -- add the `reset-link` subcommand. It opens a NullPool engine (`create_null_pool_engine`) and needs `PUBLIC_BASE_URL`.
- `backend/app/settings.py` -- add the reset and email settings. `test_settings.py` requires every field in `.env.example`.
- `backend/pyproject.toml` -- `uv add jinja2 "resend[async]"`, which updates `uv.lock`.
- `backend/tests/helpers.py`, `tests/test_login.py`, `tests/test_logout.py` -- the patterns for the limit tests (`X-Client-IP`, own `Settings`), the parallel test, log capture and lock-order capture. `conftest.py:80` is the `settings` fixture. It sets no `public_base_url` today, so add `http://localhost:8080` there for the link tests. CI's compose job already runs `docker compose exec -T backend` (`.github/workflows/ci.yml:210`), so the e2e CLI call works in CI too.
- `frontend/src/shared/api/client.ts` -- add `requestReset` and `completeReset` through `send()`.
- `frontend/src/features/account/LogInForm.tsx` and `messages.ts` -- copy the single-flight, lost-response and focus patterns, and the `fieldMessage` / `TRANSPORT_MESSAGE` reuse. Add the reset texts to `messages.ts`.
- `frontend/src/app/(start)/logg-inn/page.tsx` -- the server-page pattern (`AppShell`, wordmark, `metadata`). The forms use `AccountForm.module.css`.
- `frontend/e2e/login.spec.ts`, `helpers.ts` -- the axe, width and scroll helpers. Find fields by `name`.
- Mockup `.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/mockups/index.html` -- `V.glemt` is at L895. Surface 29 isn't mocked and follows `V.logginn`.

## Tasks & Acceptance

**Execution:**
- [x] `backend/pyproject.toml`, `uv.lock`, `backend/app/settings.py`, `.env.example`, `compose.yaml` -- the dependencies and settings.
- [x] `backend/app/features/account/models.py`, `backend/migrations/versions/0003_reset_links.py`, `backend/app/registry.py`, `auth_attempts.py` -- the table, RLS and the index.
- [x] `backend/app/features/account/email/` (`__init__.py`, `templates/reset_link.txt.j2`) -- the three senders and `reset_by`.
- [x] `backend/app/features/account/reset_links.py` -- `create_reset_link`, the hash helper and the request count.
- [x] `backend/app/features/account/reset_api.py`, `backend/app/main.py`, `backend/app/shared/api/errors.py` -- both routes and the envelope's `reset_by`.
- [x] `backend/app/features/account/sessions_api.py` -- logout everywhere deletes the links.
- [x] `backend/app/cli.py` -- `reset-link`.
- [x] `backend/tests/test_reset.py`, `test_logout.py`, `test_cli_reset_link.py` -- every matrix row; lock order (`users` before the link delete); log capture.
- [x] `openapi.json`, `frontend/src/shared/api/schema.d.ts`, `client.ts` (+ `client.test.ts`) -- regenerate them and add the calls.
- [x] `frontend/src/features/account/{ForgotPasswordForm,NewPasswordForm}.tsx` + tests, `messages.ts` -- the forms, both `reset_by` variants, and every state.
- [x] `frontend/src/app/(start)/{glemt-passord,nytt-passord}/page.tsx` -- the pages.
- [x] `frontend/e2e/reset.spec.ts` -- request → «Sjekk e-posten din». Get a link from `docker compose exec -T backend python -m app.cli reset-link`, set a new password → `/hjem`, then log in with it. A used link → 410 text. A missing token → the incomplete text. axe and no horizontal scroll on both pages at four widths.
- [x] `README.md` -- the `[email:mock]` note.

**Acceptance Criteria:**
- Given a clean checkout and `docker compose up --build`, when a player requests a link at `/glemt-passord` and opens the link from the `[email:mock]` log line, then they can set a new password, land on `/hjem` logged in, and every other browser is logged out at its next game-route load.
- Given a PR, when CI runs, then ruff, lint-imports, pytest, the openapi staleness check, `api:check`, ESLint, stylelint, tsc, Vitest and Playwright (three browsers) pass, with no serious or critical axe finding on `/glemt-passord` and `/nytt-passord`.

### Review Findings

Second review (bmad-code-review on PR #187, 2026-12-03; Blind Hunter, Edge Case Hunter, Verification Gap, Acceptance Auditor). Merged `main` into the branch first.

- [x] [Review][Decision] Known and unknown addresses do different work before the answer — resolved: accept and document (Spec Change Log, 2026-12-03)
- [x] [Review][Patch] Branch conflicts with `main`; its sprint status would move 2.1 back to review [`sprint-status.yaml`, `cli.py`, `logging.py`, `uv.lock`] — merged `main`, kept 2.1 done, relocked; `openapi.json` unchanged
- [x] [Review][Patch] The null-sender rule is missing from PRD FR-3 and epics Story 1.5 [`prd.md:455`, `epics.md:717`]
- [x] [Review][Patch] `/complete` hashes before it looks at the token, so random tokens cost bcrypt [`backend/app/features/account/reset_api.py`] — live-token look first; test `test_an_unknown_or_expired_token_costs_no_bcrypt`
- [x] [Review][Patch] A whitespace-only `RESEND_API_KEY` picks Resend [`backend/app/settings.py`]
- [x] [Review][Patch] "reset held back" logs no `code`, the null-sender return logs nothing [`backend/app/features/account/reset_api.py`] — `reset_held_back`, `reset_by_team`, both asserted
- [x] [Review][Patch] The daily-cap test asserts neither the warning nor the counted request [`backend/tests/test_reset.py`]
- [x] [Review][Patch] The malformed-address test skips its count for `""` and `"ola@"` [`backend/tests/test_reset.py`] — clears the address's rows first, asserts always
- [x] [Review][Patch] `NewPasswordForm` lacks tests for a 500 notice, `aborted` and a 410 without `reset_by` [`frontend/src/features/account/NewPasswordForm.test.tsx`]
- [x] [Review][Patch] `send_reset_email` repeats `"email_failed"` instead of `SEND_FAILED` [`backend/app/features/account/reset_api.py`]
- [x] [Review][Patch] `deferred-work.md` keeps 1.4's index item open though `0003` adds it [`.docs/implementation-artifacts/deferred-work.md`]
- [x] [Review][Patch] «Sjekk e-posten din» text lacks the mockup's `.lead` size [`frontend/src/features/account/ForgotPasswordForm.tsx`]
- [x] [Review][Defer] Unbounded `reset_requested` rows from arbitrary addresses — deferred: already tracked (B7, #174)

Rejected (second review):
- `/nytt-passord` keeps its h1 without a token — low: EXPERIENCE allows it, Implementation Notes record it; the fix would edit frozen wording.
- README uses `grep -o` instead of the quoted command — false: deliberate (B11), meets the intent.
- Daily-cap check-then-write race — low: Resend is off everywhere; a reservation adds a lock (as B4/E2).
- `PUBLIC_BASE_URL` unset in `ci` gives 500 for known addresses — low: no player reaches `ci` (as E3).
- A third party can hold a victim's requests back for 24 h — low: in the playtest a request changes nothing; FR-3 keys the limit by address.
- A CLI database error prints the address in a traceback — low: the team member's own terminal, not a log (as E9).
- Lost `/complete` response with an old live session reads as success — low: needs both, and the fix adds a branch (as B1/E5).
- A new `#token=` pasted into the open tab is ignored — low: links open as a new navigation (as E4).
- Spec says `done` while sprint status says `review` — low: ordinary while the PR is open.
- No unique index on `reset_links.user_id` — false: the only creator locks the user first.
- E2E width check skips the long-text states — low: the spec's check is met; no overflow shown.

## Implementation Notes

- `create_reset_link` also locks `users … FOR UPDATE` before it deletes the older links (AD-4), so a link made by the endpoint and one made by the CLI at the same moment can't both survive.
- The sender is picked once in `create_app` and kept on `app.state.email_sender`; `reset_api` reads it through a dependency, so tests swap in a recording sender, the null sender or Resend with a faked `send_async`.
- The JSON log formatter gains the field `template`, so the null sender's line carries the template name and `user_id` as fields.
- `EMAIL_FROM` defaults to `LifeMode <ikke-svar@lifemode.invalid>`. An empty `RESEND_API_KEY` (compose passes `${RESEND_API_KEY:-}`) counts as unset.
- `/nytt-passord` keeps its h1 «Lag nytt passord» in every state, the incomplete one too, so the page always has a heading to focus; field and button are left out as the spec says.
- The «Reset requested» answer on `/glemt-passord` is a plain `div`, not a `section[aria-labelledby]`: in Firefox, axe crashes the page after Playwright resolves text on such a section (the crash noted in `sign-up.spec.ts`).
- The e2e test calls the CLI through `docker compose exec -T backend`; set `COMPOSE_PROJECT_NAME` when the stack runs under another project name. It strips the link to its path, so it works with any `E2E_BASE_URL`.
- With the null sender (`reset_by: team`) the request route returns right after the count, before the user lookup, so no link is made and a link the team printed stays valid (Spec Change Log, B3/E1).

## Spec Change Log

- 2026-12-02 (review, B3/E1): the frozen request rule made a link for every known address, also with the null sender. In the playtest that link reaches nobody and deletes the one the team printed, so anyone who knows a tester's address could cancel it. The user renegotiated it: with the null sender no link is made (Boundaries, the request route; matrix row "Playtest"). Spine AD-11 is updated to match. The user chose a narrow fix over reverting and re-deriving the code. KEEP: everything else in the implementation, which passed review apart from the patches in the Triage Log.

- 2026-12-03 (second review, D1): the request rule promised that known and unknown addresses "answer in the same time", but a known address still writes its link row (users lock, delete, insert) before the answer. The user chose to accept the few round trips, as the first review did (B2/E10/V5), and to correct the claims instead: this Boundaries line, the `reset_api.py` docstring, epics Story 1.5 AC 1 and spine AD-10 now say that unknown addresses write the same `auth_attempts` rows. PRD FR-3 and the epics also gain the playtest rule from B3/E1 (no link from the screen with the null sender). KEEP: the code path itself.

## Review Triage Log

| # | Finding (review, 2026-12-02) | Verdict | Action |
|---|---|---|---|
| V1 | (verification-gap) no parallel test for the per-address reset count; removing the advisory lock keeps every test green | medium | pre-verified. patch: N concurrent requests for one address → one `reset_requested` row, one link |
| V2 | (verification-gap) `create_reset_link`'s `users FOR UPDATE` is untested | medium | pre-verified. patch: SQL capture during `POST /api/password-reset`, the users lock before the `reset_links` delete and insert |
| V3 | (verification-gap) the background task's outer `except` never runs in a test | low | pre-verified; rare path, the common Resend failure is covered. defer |
| V4 | (verification-gap, other) a `create_reset_link` failure after counting gives 500 and still counts | low | only reachable with `PUBLIC_BASE_URL` unset, which settings refuse in `local` and `playtest`. rejected |
| B1 / E5 | (blind, edge) a lost `/complete` response with an earlier live session on the device: `GET /api/game` 200 is read as success | low | real, but it needs a logged-in device opening a reset link plus a lost response or a 500; the fix adds a branch (same as 1.4 E4). rejected |
| B2 / E10 / V5 | (blind, edge, verification-gap) known addresses still do the link's DB work before answering, so response times differ | low | real, a few ms of DB round trips; sign-up's `409 email_in_use` already reveals whether an address has a user (FR-1), so timing adds no new disclosure. rejected |
| B3 / E1 | (blind, edge) with the null sender (`reset_by: team`), a request still makes a link nobody receives and deletes the link the team printed | medium | verified at `reset_api.py:191-195`: anyone who knows a tester's address can cancel the team's link from `/glemt-passord`. The root cause is the frozen rule "the address has a user: create the link". intent_gap, resolved by the user 2026-12-02: no link with the null sender (Spec Change Log); patch |
| B4 / E2 | (blind, edge) the daily cap is checked, not reserved, and `reset_sent` is written after the send, so a burst can pass the cap | low | real, but the cap (80) sits 20 under Resend's quota (100), Resend is off until go-live, and the counting rule is AD-10's; a reservation adds a lock. rejected |
| B5 | (blind) a failed `reset_sent` insert after an accepted send is logged as `email_failed` | low | needs a DB error after Resend accepted; costs one under-count. rejected |
| B6 | (blind) the daily-cap warning has no `code` field | low | direct correction. patch: `extra={"code": "reset_cap_reached", "user_id": …}` |
| B7 | (blind) every request for a new address writes a `reset_requested` row; no per-network cap or `max_length` | medium | real: the rows grow without bound until the cleanup job (#174) exists. defer |
| B8 | (blind) `EMAIL_FROM` isn't checked when `RESEND_API_KEY` is set | low | go-live configuration (OQ-4); Resend is off in every environment of this project. rejected |
| B9 / E7 | (blind, edge) «60 minutter» and «Minst 8 tegn.» are fixed in the UI while the values are settings | low | the texts are EXPERIENCE's copy, the same pattern as 1.3's password messages. rejected |
| B10 | (blind) no e2e test follows AC 1's path: request on `/glemt-passord`, then the link from the `[email:mock]` line | medium | verified: `reset.spec.ts` gets every working link from the CLI. patch: one e2e test that requests on the page, reads the link from `docker compose logs backend` and completes the reset |
| B11 | (blind) the README's `grep email:mock` prints a JSON line where `\n` follows the token, so a hand-copied link picks it up | low | verified: the JSON formatter escapes the body's line breaks. Direct correction. patch: a `grep -o` that prints only the link |
| B12 | (blind) deviations not in the Spec Change Log or the sources | false | none departs from a source: the users lock is AD-4, EXPERIENCE only says the field and button aren't shown (the h1 stays), no source asks for a `section`, and the log field is internal; Implementation Notes record them |
| B13 | (blind) `sprint-status.yaml` says `in-progress` and carries 2.1's status | false | sprint status moves to `review` at presentation (step 5); the 2.1 line was the user's request, identical to PR #180's |
| B14 | (blind) the CLI logs nothing, not even `user_id` | low | the spec forbids logging the address and link; the command runs on a team machine. rejected |
| B15 | (blind) no confirmation email after a reset | false | not in FR-3 or the story |
| B16 | (blind) `resend.api_key` is module-global; `resend` pulls in `requests` | low | cosmetic: one sender per process. rejected |
| E3 | (edge) `PUBLIC_BASE_URL` unset in `ci`: a known address gets 500, an unknown 200 | low | unreachable where players are: settings require it in `local` and `playtest`, and the test fixture sets it. rejected |
| E4 | (edge) pasting a new `#token=` into the open `/nytt-passord` tab is ignored | low | links open from email or the team as a new navigation; the fix adds a listener. rejected |
| E6 | (edge) both the response and the follow-up `GET /api/game` lost, then a retry shows «Lenken virker ikke lenger» | low | needs two lost requests in a row. rejected |
| E8 | (edge, claim) a login with the old password that is mid-bcrypt during a reset can insert a session after the reset's delete | medium | real: `log_in` (Story 1.4) never locks `users`, so the same race exists with logout everywhere. Pre-existing. defer |
| E9 | (edge, claim) a DB error in the CLI prints a traceback with the address to stderr | low | stderr on the team member's own terminal, not a log (AD-14 ops). rejected |

## Design Notes

- The reset limits are keyed by address only, not by network, as FR-3 says. Login's pause is keyed by (address, network). The `reset_requested` row still carries the network key, because `network_key` is NOT NULL.
- One background task per request that creates a link: `BackgroundTasks.add_task(send_reset_email, …)`. With Resend it writes `reset_sent` in its own `sessionmaker()` transaction when the email is accepted. A send failure is logged with `code` and `user_id` only.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports && uv run pytest` -- expected: all pass against Postgres 17.
- `cd frontend && npm run lint && npm run format:check && npm run stylelint && npm run typecheck && npm run api:check && npm test` -- expected: all pass.
- `docker compose up -d --build --wait && cd frontend && npm run e2e` -- expected: all pass in three browsers.
