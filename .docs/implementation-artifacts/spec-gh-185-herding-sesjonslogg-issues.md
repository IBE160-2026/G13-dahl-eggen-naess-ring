---
title: 'Hardening: close seven sesjonslogg issues (#185, #184, #194, #210, #198, #186, #168)'
type: 'bugfix'
created: '2026-12-03'
status: 'done'
route: 'dispatch'
baseline_commit: 'afe5fa3cd35973579c6ce899561d08b36bf8b1af'
review_loop_iteration: 1
context:
  - '{project-root}/.docs/planning-artifacts/architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Seven deferred findings from earlier reviews are open as `sesjonslogg` issues: a login race that can outlive a password change (#185, AD-4), a refreshed session cookie lost on refused game requests (#184), game texts that may contain typed-in amounts (#194), locked `/meny` controls without a stated reason (#210, UX-DR locked controls), two untested error paths (#198, #186) and an engine import ban that is narrower than its intent (#168, AD-1).

**Approach:** One hardening branch (not an epic story), one commit per issue prefixed `Herding:`, one PR that closes all seven. Each fix is small and keeps existing behaviour except the defect.

## Boundaries & Constraints

**Always:**
- Every login failure keeps the same 401 body; the failure is counted before bcrypt in its own transaction; unknown addresses still hash against the dummy hash.
- Lock order per AD-4: `users FOR UPDATE` first, re-read, 401 if the row changed or is gone.
- `get_db` commit/rollback semantics stay unchanged. A request within a minute of the last still writes nothing and sets no cookie. Logouts still send exactly one Set-Cookie (the clear).
- Locked controls stay focusable, never `disabled`, keep their click guards; no `aria-disabled`/`aria-describedby` when unlocked.
- Log lines never contain an email address, reset link or token (NFR-3).
- If a source document changes (spine AD-1, spec-1-4 E1), it is updated in this PR with the reason.

**Never:**
- No migrations, no new endpoints, no changes to game rules or content values.
- Do not ban the whole `uuid` module (engine uses `UUID` types); do not ban `datetime` imports.
- Do not flag bare numbers in game text (ages like «når du fyller 20» are legitimate).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Login races password change | old password verified, hash changes before session insert | 401 `login_failed`, no session row, failure rows kept | same body as wrong password |
| Login races account deletion | user deleted mid-bcrypt | 401 `login_failed` (today: 500) | no alerting error log |
| Refused game action after slide | session older than 1 min, `POST /api/game/action` → 409 `game_changed` | 409 body unchanged, response carries refreshed session cookie with new JWT `exp` | validation errors (422 from request parsing, rolled back) carry no cookie |
| Amount in game text | event/start/lists text «Spar 100 000 kr», «NOK 500», «500 kroner», «12.800» | content check error naming item and field | bare «20», `{amount}` placeholders pass |
| Unlock fails in job runner | `_UNLOCK` raises | connection invalidated, advisory lock released, "job failed" logged | — |
| Reset email background task fails | sender or `reset_sent` insert raises | response 200 `{"reset_by":"email"}`, one "reset email failed" record without address/link | — |

**Decisions (2026-12-03, user):**
- #210: the reason is a **visible status line**, shown only while a request is in flight: one in the menu and one in the open sheet. Copy «Venter på svar …»; for the nickname row before the game has loaded «Henter kallenavnet …». Every locked control points at it with `aria-describedby` (pattern: "described by the bar" in EXPERIENCE.md, LockedButton's visible reason). Styled as a meta line with existing tokens.
- #210 (review, 2026-12-04): if the page's first game check fails (lost answer or non-401 refusal), the still-locked «Kallenavn» row gets a reason too: the menu's status line reads «Fikk ikke hentet kallenavnet. Last inn siden på nytt.» and the row points at it.
- Spec length (~2 000 tokens) accepted: all seven issues in one spec and one PR, one commit per issue.

</frozen-after-approval>

## Code Map

- `backend/app/features/account/sessions_api.py:151-192` -- `log_in`: unlocked hash read L173-175, `verify_password` L177, AuthAttempt delete L181-187, `create_session` L188. Copy lock pattern from `log_out_everywhere` L226-235.
- `backend/app/features/account/api.py:~503-512` -- `change_password` compares against `caller.password_hash` read before its lock; same race class, re-check under lock.
- `backend/app/shared/api/auth.py:244-289` -- `current_session` sets refreshed cookie at L288; docstring L254-256 says cookie only reaches client on success (update). `set_session_cookie` builds the header.
- `backend/app/shared/api/errors.py:158-160,199-202` -- `_app_error` builds a fresh `JSONResponse`; cannot import auth.py (circular), so read a ready header value from `request.state`.
- `backend/app/shared/content/check.py:53-69,144-165` -- regex constants and `_text_errors` (runs on `stripped` text with placeholders removed); covers events, gift events, lists, start texts via `check_item` L407-435.
- `backend/pyproject.toml:101-106` -- `engine-pure` contract `forbidden_modules`.
- `backend/app/shared/engine/ruff.toml`, `backend/app/features/{life,playtest,account}/engine/ruff.toml` -- identical banned-api tables; any new ban goes in all four.
- `backend/app/shared/jobs/runner.py:31-32,56-90` -- `_UNLOCK` constant, `finally` unlock with `lock.invalidate()` on exception.
- `backend/app/features/account/reset_api.py:107-135` -- `send_reset_email` background task, outer `except` L133-135.
- `frontend/src/features/account/MenuActions.tsx:169-270` -- `locked`/`nicknameLocked`, six `aria-disabled` rows plus «Prøv igjen».
- `frontend/src/features/account/{ChangePasswordSheet,DeleteAccountSheet,NicknameSheet}.tsx` -- submit buttons at ~221/~180/~191.
- `frontend/src/shared/ui/LockedButton/LockedButton.tsx` -- reuse `useId` + reason-span pattern (not the component: it swallows clicks and is never a submit).
- Tests: `backend/tests/test_login.py` (helpers `signed_up`, `login_body`, `failures`; verify_password monkeypatch L128-146), race template `test_change_password.py:368-383`; `test_auth.py:125-163` slide test, `probe_client` L406-420, refusals in `test_game_api.py:191-227`; `test_content_loader.py` (`tree` fixture, `errors_of`, `text()` helper; L120 test overlaps YEAR); `test_boundaries.py` `EXTERNAL_TARGETS` L37, `ENGINE_BANNED` L51-56; `test_jobs.py:283-337`; `test_reset.py` `RecordingSender` L53, log assertion L427-453; `frontend/src/features/account/MenuActions.test.tsx`.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/features/account/sessions_api.py` -- after verify, lock `users` row and re-read `password_hash`; refuse with the existing 401 if gone or changed, before the AuthAttempt delete -- #185
- [x] `backend/app/features/account/api.py` -- `change_password` re-checks the hash under its lock -- same race
- [x] `backend/tests/test_login.py`, `backend/tests/test_change_password.py` -- race tests via patched `verify_password` (hash changed, user deleted, concurrent change) -- #185
- [x] `backend/app/shared/api/auth.py`, `backend/app/shared/api/errors.py` -- stash the refreshed Set-Cookie on `request.state`; `_app_error` appends it (not `_validation_error`, not `not_logged_in`); update docstring -- #184
- [x] `backend/tests/test_auth.py` -- slide + refused game action keeps the cookie and new `exp` -- #184
- [x] `.docs/implementation-artifacts/spec-1-4-log-in-stay-logged-in-and-log-out.md` -- mark E1 fixed, with reason -- source sync
- [x] `backend/app/shared/content/check.py`, `backend/tests/test_content_loader.py` -- amount rule (digits with kr/kroner/NOK either side, or thousands grouped by space/dot/nbsp) with one clear message; tests for event, start text, lists; fix L120 overlap -- #194
- [x] `frontend/src/features/account/{MenuActions,ChangePasswordSheet,DeleteAccountSheet,NicknameSheet}.tsx`, `messages.ts`, `MenuActions.test.tsx` -- visible status line + `aria-describedby` on every locked control per the #210 decision (load the `impeccable` skill for the styling); tests with `toHaveAccessibleDescription` -- #210
- [x] `backend/tests/test_jobs.py` -- monkeypatch `_UNLOCK` to raise; assert no advisory lock in `JOB_LOCK_CLASS` remains and one "job failed" record -- #198
- [x] `backend/tests/test_reset.py` -- raising sender and failing `reset_sent` insert; assert 200 body, one failure record, no address/link in any formatted record -- #186
- [x] `backend/pyproject.toml`, four engine `ruff.toml`, `backend/tests/test_boundaries.py`, `ARCHITECTURE-SPINE.md` AD-1 -- forbid `starlette`, `asyncpg`, `pydantic_settings`, `alembic`, `subprocess`, `socket`, `threading`, `asyncio`, `pathlib`, `shutil`, `tempfile`, `urllib`, `http`, `logging`; ban `uuid.uuid1`/`uuid.uuid4` calls -- #168

**Acceptance Criteria:**
- Given an engine module importing `starlette` or calling `uuid.uuid4()`, when lint-imports/ruff run, then they fail (planted cases in `test_boundaries.py`).
- Given a locked `/meny` control, when a screen reader focuses it, then it reads the reason; when unlocked, no description is attached.
- Given the PR, when merged, then issues #185, #184, #194, #210, #198, #186, #168 are closed by it.

## Implementation Notes

- One commit per issue on `herding/sesjonslogg-issues` (`19c2ffd` #185, `7da686b` #184, `ec94bcf` #194, `5bd13c2` #198, `98f3006` #186, `3ecf7f4` #168, `9ba2623` #210).
- #185: `change_password`'s re-check refuses with `401 not_logged_in` (a concurrent change has already logged this session out, so the same answer as the existing lock-and-reread refusal).
- #184: the real route is `POST /api/game/actions` (the matrix says `/action`).
- #194: «NOK» matches only in capitals, because «nok» is a Norwegian word. «2000 kr» now gives one amount error instead of amount plus year.
- #168: AD-1 in the spine and its `.memlog.md` updated in the same commit.
- #210: also added a "Menu waiting" row to EXPERIENCE.md State Patterns so the UX source matches the code. If the page's first game check fails, the nickname row stays locked without a description (the line only shows while a request is out, per the decision).
- Review pass 1 (2026-12-04): 16 findings, 2 false, 5 rejected low, the rest patched in seven `Herding:` commits (`66151f8`, `6385765`, `44b71bd`, `215485b`, `5afc46d`, `2c3f659`). The one intent gap (#210, failed first game check) was isolated to `MenuActions`, so after the user's decision it was patched in place instead of reverting all seven issues' code; the decision is in the frozen block. `deferred-work.md` entries marked resolved; builtin `open()` deferred there.
- Full verification after the patches: backend 810 passed, ruff/format/lint-imports (4 contracts) clean, content check passed; frontend 264 passed, lint/format/stylelint/typecheck clean.

## Spec Change Log

## Review Triage Log

| # | Layer | Finding | Verdict | Evidence / route |
|---|---|---|---|---|
| 1 | blind, edge | AD-1 list still misses `io`, `multiprocessing`, `concurrent`, `_thread`, `ssl`, and the app's own deps `resend`, `uvicorn`, `jinja2`; builtin `open()` unbanned | low | real: none is forbidden, engine imports none today. patch (modules); `open()` deferred (needs a check that ruff's banned-api can catch a builtin) |
| 2 | blind | delete account checks the password against a hash read before the lock | false | every hash change (change_password L519-520, complete_reset L284-289) deletes all sessions in the same transaction, and `_lock_and_reread` (api.py L419) re-reads the session first, so a changed hash always ends in 401 before deletion |
| 3 | blind, edge | change_password's new re-check answers `not_logged_in` while the session lives | false | same: a real hash change has already deleted the session, so `_lock_and_reread` refuses first; only the test's raw `UPDATE` keeps sessions. The re-check is defence in depth |
| 4 | blind | no test for the refreshed cookie withheld on `not_logged_in`, nor for a refusal without a slide carrying none | medium | real gap in test_auth.py. patch |
| 5 | blind | `getlist("set-cookie")[-1]` couples to `set_session_cookie` adding exactly one header; docstring rationale | low | real but `set_session_cookie` adds one header today; a fix changes its signature. rejected |
| 6 | blind, edge | amount rule misses «500,-», «NOK500», «KR 400», «2 millioner kroner», «1,5 mill. kr», ungrouped «250000», «3,50 kr» quotes only «50 kr»; «kroneis» matches | medium | verified by regex: `NOK\b` needs a boundary before digits, `,-` and million words unmatched. patch (extend AMOUNT, pin cases) |
| 7 | blind | amount tests don't pin nbsp, capital «Kr», near misses («kl. 12.30») | low | real; cheap with #6. patch |
| 8 | blind, edge, verif | «Kallenavn» row locked with no reason after a failed first GET; no test that «Henter kallenavnet …» goes away then | medium | intent gap resolved by the user (decision above). patch with test |
| 9 | blind | waiting line not announced via live region | low | AC only requires the reason on focus; announcing every short wait adds noise and new behaviour. rejected |
| 10 | blind | job test locks in «job done» plus «job failed» in one run; 5 s poll | low | pre-existing runner logging; poll ends at once when the lock is free. rejected |
| 11 | blind | #185 not recorded in spec-1-4 (login order) and spec-1-10 (re-check) | medium | CLAUDE.md asks the story to be updated in the same PR. patch |
| 12 | blind | spec file and deferred-work entries not in the change | low | spec is committed at step 5; mark the seven issues' deferred-work entries resolved. patch |
| 13 | blind | AD-1 rule carries a history note; list lives in three places | low | rationale is short and in memlog too; `test_boundaries` plants every target. rejected |
| 14 | blind | `.status` duplicates `.meta` tokens; no DESIGN.md entry | low | same tokens, separate CSS modules by design. rejected |
| 15 | verif | login's `users FOR UPDATE` not pinned: dropping it keeps tests green while an uncommitted change still races | medium | pre-verified. patch: SQL-capture test of the order |
| 16 | verif | sheets' line/describedby never asserted absent while submit is free | medium | pre-verified. patch |

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache` -- expected: clean
- `cd backend && uv run python -m app.cli content check` -- expected: current content passes the new amount rule
- `cd backend && uv run pytest` -- expected: all pass (needs the compose database)
- `cd frontend && npm run lint && npm run format:check && npm run stylelint && npm run typecheck && npm test` -- expected: all pass
