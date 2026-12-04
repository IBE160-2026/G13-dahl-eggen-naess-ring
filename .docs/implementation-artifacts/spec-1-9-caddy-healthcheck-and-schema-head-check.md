---
title: 'Story 1.9: Caddy healthcheck and schema head check in the playtest'
type: 'feature'
created: '2026-12-04'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-1-9-reach-the-app-in-the-playtest-environment.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Two gaps from review 2 of Story 1.9 (PR #228), deferred as A5 (#231) and A12 (#232). The Railway `caddy` service has no healthcheck, so a Caddy deploy that never listens still turns green, and the runbook runs Vercel's deploy hook on that signal (AD-12, AD-14). And with `APP_ENV=playtest` the backend entrypoint doesn't migrate and trusts `preDeploy` completely: if `preDeploy` didn't run, new code starts on the old schema while `/api/health` stays green (AD-3, AD-14).

**Approach:** Caddy's playtest mode answers `GET /caddy-health` with an empty `200` from Caddy itself, without the origin secret and without reaching the backend, and `.railway/railway.ts` makes it the `caddy` service's healthcheck. A new read-only `python -m app.cli schema check-head` exits 1 unless the database's Alembic revision is exactly the code's head; the backend entrypoint runs it in `APP_ENV=playtest` after `schema wait` and before Uvicorn, so the new instance never starts and Railway keeps the old deployment. Local and CI behaviour stays unchanged. AD-12/AD-14 in the spine, the epic context, the runbook and the Story 1.9 spec are updated, and both entries leave `deferred-work.md`.

</frozen-after-approval>

## Implementation Notes

- **Caddy:** `@health path /caddy-health` gets an empty `200` with `Cache-Control: no-store`. `@refused` now has `not path /caddy-health`, so the two handles never overlap and the result doesn't depend on how Caddy sorts named-matcher handles. Only the exact path is exempt; `/caddy-health/x` is refused. Local mode is unchanged (`/caddy-health` goes to the frontend, 404).
- **`check-playtest-mode.sh`:** `expect_health` asserts `200`, an empty body and `no-store`. The `origin` group checks it without the secret and refuses `/caddy-health/x`; the `down` group checks it with the backend stopped, which shows Caddy answers it alone.
- **`schema check-head`:** compares `MigrationContext.get_current_heads()` (read-only; an empty set when `alembic_version` is missing) with `ScriptDirectory.get_heads()`. Strict equality, as #232 asks: a database behind the code, never migrated, or ahead of the code (an older image after a migration) all exit 1 and log `schema not at head: database <revisions or none>, code <revisions>`. The revisions go in the message, not in `extra`, because the JSON formatter writes only the fields in its allowlist (`FIELDS`) and `code` there means an error code. The runbook's rollback rule already allowed rollback only when the deploy didn't migrate, so this backs it up.
- **Entrypoint:** `playtest` runs `wait`, `check-head`, then Uvicorn. `set -e` stops it on exit 1. Other environments are unchanged.
- **Tests:** `test_cli.py` covers at head, behind the code, the real heads (one revision, equal to the code's) and a database never migrated. The last two fake one side, so the shared session database is never changed. `test_entrypoint.py` checks the playtest call order and that a failing `check-head` exits 1 without starting Uvicorn; its stubs fail when their arguments equal `FAIL_ON`.
- **Docs:** AD-12 (the one exempt path) and AD-14 (both healthchecks, `check-head`) in the spine, the epic context, the runbook (deploy order, rollback, two troubleshooting rows), and the A5/A12 rows and Spec Change Log of the Story 1.9 spec. Both entries removed from `deferred-work.md`.
- **Verified locally:** the full backend suite (869 passed), `ruff check`, `ruff format --check`, `lint-imports`; with the compose stack, `check-playtest-mode.sh` `start`, `origin`, `paths`, `secret-strip` and `down`. `guard` needs GNU `timeout`, which macOS lacks (exit 127 before any check). That isn't caused by this change, and CI runs on Linux.

## Review Triage Log

The review ran inline in this session (no reviewer subagent), as a hostile read of the diff.

- **high, patched:** `schema check-head` first logged the revisions as `extra={"database": ..., "code": ...}`. The JSON formatter drops `database` (not in `FIELDS`), and `code` is the log's error-code field, so the runbook's "the line shows both revisions" would have been false in production while `caplog` passed. The revisions are now in the message, and the tests assert the exact text.
- **low, rejected:** if the old deployment's container restarts in the short window after `preDeploy` migrated and before the new deployment is live, `check-head` stops it from starting. The new deployment takes over seconds later, and migrations only add (runbook), so the old code wouldn't be wrong on the new schema, only refused. It's rare, and loosening the check would bring back the gap #232 closes.
- **false:** "`/caddy-health` exposes the service publicly without the secret." It returns an empty `200` from Caddy and never reaches the backend, so it says nothing about the backend or the secret. AD-12 lists it as the one exempt path.
- **false:** "Caddy may sort `handle @refused` before `handle @health`." `@refused` has `not path /caddy-health`, so the matchers never overlap whatever the order. Checked against the real image (`origin` group).
- **false:** "Railway's healthcheck sends `Host: healthcheck.railway.app`, which the site block may not match." The site address is `http://:{$PORT}` with no hostname, so it matches any host.
- **maybe-false, low if true:** Railway calls the healthcheck on `PORT` (8080) as AD-14 assumes. Spike item 16 covers this on the first deploy, and a wrong guess would show as a failed `caddy` deploy, not a silent green.
