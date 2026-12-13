---
title: 'Story 1.9: Reach the app in the playtest environment'
type: 'feature'
created: '2026-12-04'
status: 'in-review'
route: 'dispatch'
baseline_commit: '29db3ed7d55c26f92ef049d22613f063918308c8'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The app runs only locally. Testers can't reach it, and the hosting assumptions (AD-3, AD-10, AD-12, AD-14) were picked from documentation and never measured (#92). The repo has no Caddy image with the origin-secret guard, no playtest mode in the Caddyfile, no `vercel.json`, no `.railway/railway.ts` and no daily check.

**Approach:** Add what the repo needs for the playtest: one Caddy image whose `CADDY_MODE=playtest` turns on trusted proxies, the client-IP header and the origin-secret check together, behind an entrypoint guard; the Vercel proxy route; the Railway services as code; the daily GitHub Actions check; and a runbook plus a results file for the #92 spike. CI tests the Caddy modes. Compose and the examiner's run stay unchanged.

Cites: FR-50 (sign-up only for invited testers), FR-3 (reset link from the team); NFR-3, NFR-6, NFR-7, NFR-11; AD-3, AD-10, AD-12, AD-14, AD-15; Monitoring and Observability conventions; #92. Slice: none (infra).

**Decisions (human, 2026-12-04):**
- **Code first, deploy after.** This PR delivers the repo side, tested in CI, with an empty results file. A follow-up PR (`Story 1.9: spike-resultater`) deploys, sets the dashboard toggles and cost limits, fills in the results and closes #92. This PR refers to #92 but doesn't close it. Epic 1 counts as done only after the follow-up.
- **The daily check alerts through a GitHub issue.** On failure it opens an issue labelled `daily-check`, or comments on the open one, with a link to the run and no log body. The next green run closes it.

## Boundaries & Constraints

**Always:**
- **One Caddyfile, one image:** `infra/Dockerfile` (`FROM caddy:2.11.9`) copies `infra/Caddyfile` and an entrypoint script. Compose builds this image instead of mounting the file, so local and the playtest run the same Caddy.
- **`CADDY_MODE`** (`local` default | `playtest`):
  - `local` keeps today's behaviour: no trusted proxies, no origin check, `/docs` when `SERVE_DOCS=true`, everything else to the frontend.
  - `playtest`: `trusted_proxies static {$TRUSTED_PROXIES}` and `client_ip_headers {$CLIENT_IP_HEADERS}`. Every request except `/caddy-health` whose `x-origin-secret` doesn't equal `ORIGIN_SECRET` (or with `ORIGIN_SECRET` empty) gets `403` with `{"code":"origin_refused","message":…,"state":null}`, `Content-Type: application/json` and `Cache-Control: no-store`. Only `/api`, `/api/*` and `/openapi.json` are served; anything else gets `404`. The exact path `/caddy-health` gets an empty `200` with `Cache-Control: no-store` from Caddy itself, with no secret (#231, #233); anything below it is refused like any other path. `X-Client-IP` is always overwritten with `{client_ip}`.
- **Entrypoint guard:** in `playtest` it exits non-zero, with one line that names the variable but never its value, unless `TRUSTED_PROXIES` and `CLIENT_IP_HEADERS` are set and `ORIGIN_SECRET` is at least 32 bytes and not the `.env.example` placeholder. Any other `CADDY_MODE` value is refused.
- **`origin_refused`** joins `ErrorCode` and `MESSAGES`. A backend test checks that Caddy's 403 body matches, as `test_caddy_unavailable_message_matches_the_backend` does for 503.
- **`frontend/vercel.json`:** `regions: ["fra1"]`, `git.deploymentEnabled` off for `playtest` (the frontend deploys with a deploy hook once Railway is green, B6), and one `routes` entry for `/api(/.*)?`, so `/api` itself and `/api/*`, to Caddy's Railway domain with the path unchanged. It sets `x-vercel-enable-rewrite-caching: 0`, and `x-origin-secret` from `ORIGIN_SECRET` through a `request.headers` transform that carries `env: ["ORIGIN_SECRET"]`. No `rewrites`, `redirects` or `headers` for `/api` in `next.config`.
- **`.railway/railway.ts`:** Railway's TypeScript Infrastructure as Code (`railway/iac`). It defines the `caddy` and `backend` services from the `playtest` branch with EU West replicas, and every secret as `preserve()`. The backend has `preDeploy: python -m app.cli schema upgrade` and healthcheck `/api/health`. Caddy has the healthcheck `/caddy-health`, which Caddy answers itself without the origin secret (changed 2026-12-06 with the group's approval, #233). On Railway the backend entrypoint doesn't migrate.
- **Daily check:** `.github/workflows/daily-check.yml` runs on a daily schedule and on `workflow_dispatch`, and is skipped while the `PLAYTEST_URL` variable is unset. It:
  - logs in with `POST /api/session`, using the test account from secrets (marked `is_test`);
  - asserts Caddy's `403 origin_refused` on its Railway domain without the secret;
  - fails on any `"level":"error"` line from `railway logs --since 1d --json`;
  - prints no secret, cookie or log body.
- **Runbook and results:** `docs/playtest/` holds a runbook (first deploy, secrets, the dashboard toggles, the USD 6 alert and USD 10 hard limit, `PLAYTEST_RECORDS=true`, ops with `railway run`, the database fallback) and a results file with the #92 checklist.
- **Spine:** wherever the code has to differ (IaC naming, token scope), update AD-12/AD-14 in the same branch and say why.

**Never:**
- No secret, real tester address or project ID committed.
- No change to what compose with no `.env` does (NFR-6).
- No AD-10 route-handler fallback unless the spike shows it's needed.
- No `railway.json` or `railway.toml`.
- No Vercel Analytics, Speed Insights or toolbar.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Right secret | playtest, `x-origin-secret` correct, `/api/health` | proxied, 200 | N/A |
| No/wrong secret | playtest, header missing or wrong | 403 `origin_refused` JSON, `no-store` | backend never sees it |
| Non-API path | playtest, `/` with the secret | 404 | N/A |
| Forged client IP | playtest, visitor sends `X-Client-IP` | backend gets `{client_ip}` from the trusted header | N/A |
| Short secret | `ORIGIN_SECRET` 31 bytes | Caddy doesn't start | exit ≠ 0, value not printed |
| Placeholder | `ORIGIN_SECRET` = placeholder | doesn't start | same |
| Missing proxy vars | playtest without `TRUSTED_PROXIES` or `CLIENT_IP_HEADERS` | doesn't start | same |
| Local | no `CADDY_MODE`, no secret | today's behaviour, `/docs` served | N/A |
| Backend down | either mode | 503 `unavailable` | N/A |

</frozen-after-approval>

## Code Map

- `infra/Caddyfile` -- today's local site block. Keep the 503 `handle_errors` and `header_up X-Client-IP {client_ip}`. Mode switching: `{$VAR}` is substituted before parsing, so `import modes/{$CADDY_MODE:local}.caddy` (and a global-options snippet) can choose the blocks.
- `compose.yaml` `caddy` service -- swap `image` and the volume for `build: {context: ., dockerfile: infra/Dockerfile}`. Keep the env vars.
- `.github/workflows/ci.yml` `compose-smoke` -- add a step that runs the built Caddy image in `playtest` mode on the compose network (`BACKEND_UPSTREAM=backend:8000`) and checks every matrix row: the guard's refusals by exit code, the 403 body and headers, 404 off `/api`, a forged `X-Client-IP` with `CLIENT_IP_HEADERS=X-Forwarded-For` and `TRUSTED_PROXIES` set to the Docker network.
- `backend/app/shared/api/errors.py` -- `ErrorCode.origin_refused` and its message. `tests/test_api_errors.py:197` is the pattern. Regenerate `openapi.json` and `frontend/src/shared/api/schema.d.ts` if the enum is in the schema.
- `backend/entrypoint.sh` -- skip `schema upgrade` when `APP_ENV=playtest` (Railway's `preDeploy` migrates). Keep `schema wait`.
- `backend/app/shared/api/auth.py` -- reads only `X-Client-IP`. `playtest` without it returns 500. Don't change.
- `backend/app/settings.py` -- `playtest` already requires `PUBLIC_BASE_URL` and real secrets. `ORIGIN_SECRET` is Caddy's and Vercel's, not the backend's. List the Caddy variables in `.env.example` under "Read by Caddy".
- `frontend/package.json` -- `engines.node: "24.x"` is already set. Vercel's Root Directory is `frontend`.
- Railway IaC (docs read 2026-12-04): `import { defineRailway, project, service, github, preserve } from "railway/iac"` and `replicas: {"<region>": 1}`. EU West is `europe-west4-drams3a` or `europe-west4`, so confirm it with `railway config plan`. Serverless isn't an IaC field (dashboard only). Leaving a resource out deletes it. There is no read-only token: a project token is scoped to one environment. `railway logs --since 1d --json`. Config as Code (`railway.json`) is read until 2027-01-01, not 2026-12-01 as the spine says.
- `backend/app/shared/api/logging.py:41` -- JSON lines carry `"level": "error"`.
- #92 -- the spike checklist, copied into the results file. This PR refers to it (`Refs #92`), and the follow-up closes it (Decisions).

## Tasks & Acceptance

**Execution:**
- [x] `infra/Caddyfile`, `infra/modes/*.caddy`, `infra/entrypoint.sh`, `infra/Dockerfile`, `compose.yaml` -- the two modes, the guard and the image.
- [x] `backend/app/shared/api/errors.py`, `backend/tests/test_api_errors.py` (+ `openapi.json`, `schema.d.ts` if needed) -- `origin_refused`, with the Caddy body matched to the backend.
- [x] `backend/entrypoint.sh` -- no migration in `playtest`.
- [x] `.github/workflows/ci.yml` -- Caddy playtest-mode checks, one step per matrix group.
- [x] `frontend/vercel.json` -- the region and the `/api` route. Caddy's domain is a placeholder for the runbook to fill.
- [x] `.railway/railway.ts` (+ its `package.json` if the IaC package needs one) -- both services.
- [x] `.github/workflows/daily-check.yml` -- the daily check, and its alert as a `daily-check` issue (`issues: write`; it opens or comments on failure and closes on green).
- [x] `docs/playtest/runbook.md`, `docs/playtest/spike-results.md`, `.env.example`, `README.md` (a link) -- the runbook and the results.
- [x] `ARCHITECTURE-SPINE.md` AD-12/AD-14 -- IaC naming, token scope, the date, and the entrypoint change.

**Acceptance Criteria:**
- Given a PR, when CI runs, then every existing check passes and the new Caddy playtest-mode steps pass.
- Given `docker compose up` with no `.env`, when the stack starts, then it behaves as before (Caddy built from `infra/Dockerfile`).
- Given the daily check with `PLAYTEST_URL` unset, when it is dispatched, then it is skipped, not red.

### Review Findings

Code review 3 of PR #228 (2026-12-06, four layers: blind-hunter, edge-case-hunter, verification-gap, acceptance-auditor; 23 findings).

- [x] [Review][Patch] (decided by the human 2026-12-06: allow a newer database, refuse only one that is behind, and add a test for "newer") `schema check-head` refuses a database that is *ahead* of the code — `schema_check_head` requires `database == code`. AD-14 says migrations only add, so old code is meant to run on a newer schema. If a new deploy's `preDeploy` migrates and its healthcheck then fails, Railway keeps the old deployment. If that old deployment restarts, or the team rolls back to it in the dashboard, its entrypoint runs `check-head`, exits 1, and the playtest is down until someone deploys forward. No test covers "database ahead of code". (medium; edge-case-hunter+blind-hunter) [backend/app/cli.py:115]
- [x] [Review][Patch] Nothing checks that the backend's `PORT` in `railway.ts` matches the port in Caddy's `BACKEND_UPSTREAM`. A mismatch gives a green deploy where every `/api` request gets `503`. Read both literals in the `guard` group, as `TRUSTED_PROXIES` is read already (medium) [.railway/railway.ts:34]
- [x] [Review][Patch] The spike checklist has no item confirming that Railway calls `/caddy-health` (a Caddy that never listens fails its deploy), or that `check-head` stops a deploy whose `preDeploy` was skipped. The runbook lets the Vercel deploy hook run on that green (medium) [docs/playtest/spike-results.md:35]
- [x] [Review][Patch] The PR description's «Avvik fra planen» says the frozen line «Caddy has no healthcheck» is unchanged and that #233 is waiting for approval, but `e6ccde2` replaced it with the group's approval and says `Closes #233` (medium) [PR #228 body]
- [x] [Review][Patch] Some sources still disagree with the code. `epics.md` Story 1.9 says a push to `playtest` makes Vercel deploy (`vercel.json` turns that off; the deploy hook deploys), says the route is `/api/(.*)` (the code has `/api(/.*)?`), and says every request without the secret gets `403` (`/caddy-health` gets `200`). `epic-1-context.md` lists `ORIGIN_SECRET` as a backend setting (only Caddy and Vercel have it) and leaves bare `/api` out of the served paths (medium) [.docs/planning-artifacts/epics.md:829; .docs/implementation-artifacts/epic-1-context.md:47,53]
- [x] [Review][Patch] The runbook row «`preDeploy` henger» says Railway must run the command instead of the entrypoint, but since B13 the entrypoint runs `exec "$@"`, so either works (low) [docs/playtest/runbook.md:171]
- [x] [Review][Patch] No `guard` case for a whitespace-only `CLIENT_IP_HEADERS`. Without it, reverting that refusal goes unnoticed; add the same case `TRUSTED_PROXIES` has (low) [infra/check-playtest-mode.sh:94]
- [x] [Review][Patch] `stop` doesn't remove the `$NAME-bare` container, so a `guard` run that fails midway leaves port `PORT+2` taken locally (low) [infra/check-playtest-mode.sh:231]
- [x] [Review][Patch] `@health path /caddy-health` matches every method, but AD-12 and AD-14 say only `GET /caddy-health` is exempt. Add `method GET HEAD`, or correct the spine (low) [infra/modes/playtest.caddy:10] — fixed by correcting the spine (AD-12), so Caddy's behaviour doesn't change
- [x] [Review][Defer] The daily check passes when `railway logs` returns zero lines (wrong service, token scope, no deployment) [.github/workflows/daily-check.yml:89] — deferred: maybe-false (medium if true). Zero lines may be normal, since the backend runs with `--no-access-log`. Spike item 15 settles it by reading a normal day's real `--json` output.
- [x] [Review][Defer] `spec-1-9-caddy-healthcheck-and-schema-head-check.md` says «The last two fake one side», but `test_schema_check_head_reads_the_real_heads` fakes nothing (it only reads) [.docs/implementation-artifacts/spec-1-9-caddy-healthcheck-and-schema-head-check.md:29] — deferred: low and cosmetic, and the fix edits another spec. (Resolved anyway, since the check-head patch rewrote that sentence.)

**Rejected:**
- The frozen Boundaries in this spec still say `/api/(.*)` with `env` on the route (line 36), and "every request" without the secret gets `403` (line 33). The code has `/api(/.*)?`, `env` on the transform, and `/caddy-health` → `200` (acceptance-auditor, blind-hunter, 2 findings). Rejected because the fix edits the spec under review: the frozen block needs the group's approval, as #233 had.
- `grep` exit 2 hidden by `|| true` in the daily check — false: the file was just written by a redirect in the same step, so it can't be unreadable.
- The sub-spec says `done` while the main spec says `in-review` — false: the sub-spec covers only #231/#232, which are finished, and the story's status lives in the main spec and sprint-status.
- The Railway CLI is installed with `npm install -g` without a lockfile — low: the version is pinned exactly and the fix adds a dependency.
- `test_entrypoint.py` has no case where a failing argument command fails the entrypoint — low: `exec` passes the exit code on by definition.
- `ORIGIN_SECRET` rotation gives a `403` window — false as a defect: it's a known design choice, and the runbook says to rotate outside play time.
- No CI test for an `X-Forwarded-For` with several addresses — low: spike items 6 and 7 settle the header and the forged leftmost entry before `CLIENT_IP_HEADERS` is set.
- The daily check never loads the frontend page — low: outside the AC, and the runbook checks the deploy-hook deploy by hand.
- The daily check's `403` assertion is weaker than CI's — low: CI pins the body and headers on every PR, and the daily check only needs to see that the refusal is still there.

## Implementation Notes

- **Mode files:** `infra/Caddyfile` imports `modes/{$CADDY_MODE:local}.global.caddy` in the global block and `modes/{$CADDY_MODE:local}.caddy` in the site block. A `(backend)` snippet sets `X-Client-IP {client_ip}` and strips `X-Origin-Secret` before the backend. Local mode adapts to the same JSON as the old Caddyfile, apart from that strip.
- **Secret comparison:** the playtest matcher compares `{header.X-Origin-Secret}` with `{env.ORIGIN_SECRET}` at request time, so the secret never enters the parsed config.
- **Guard:** `infra/entrypoint.sh` runs before `caddy run`. `CMD []` in `infra/Dockerfile` keeps the base image's CMD from being passed to it. `test_caddy_refuses_the_same_placeholder` (`backend/tests/test_settings.py`) keeps its placeholder equal to `.env.example`'s.
- **CI checks:** the steps call `infra/check-playtest-mode.sh <group>`, so the same checks run locally. It starts the compose-built image a second time in playtest mode on `lifemode_default`, port 8081, and trusts the compose subnet, so a host `X-Forwarded-For` stands in for the visitor.
- **`vercel.json`:** `env: ["ORIGIN_SECRET"]` sits on the transform, not the route, because Vercel expands `args` only from the transform's own `env`. The Caddy domain is a placeholder until the follow-up.
- **`railway.ts`:** uses `railway` 3.20.3 (pinned in `.railway/package.json`) with `build.dockerfilePath`. The region is `europe-west4-drams3a`, unconfirmed until `railway config plan`. `CLIENT_IP_HEADERS` stays `preserve()` until the spike chooses the header. Serverless (`deploy.sleepApplication` in the SDK type) is left to the dashboard, as the spine says.
- **Daily check:** it expects the secrets `DAILY_CHECK_EMAIL`, `DAILY_CHECK_PASSWORD` and `RAILWAY_TOKEN`, and the variables `PLAYTEST_URL` and `CADDY_URL`. `railway logs` reads only the newest deployment, so errors from a deployment replaced earlier the same day can be missed. That is accepted and stated in the runbook.
- **Spike items added:**
  - **Item 15:** checks that the error filter matches Railway's `--json` output.
  - **Item 16:** checks that `preDeploy` isn't passed to the image's ENTRYPOINT.
  - **Why:** neither can be checked without an account.
- **`origin_refused` message:** «Denne adressen tar bare imot forespørsler fra LifeMode.» (chosen here).
- **Checks run locally (2026-12-04):**
  - Backend: ruff, format, lint-imports and pytest (860 passed).
  - Frontend: lint, format, typecheck, api:check and Vitest (285).
  - `.railway`: `npm run typecheck`.
  - shellcheck on the three scripts, and actionlint on `daily-check.yml`.
  - `docker compose up --build --wait`, then every group of `check-playtest-mode.sh`.

- **Review 1 patches (2026-12-04):**
  - **Backend entrypoint:** it runs its arguments when it gets any (`exec "$@"`), and `test_entrypoint.py` covers all three paths.
  - **CI:** a `railway` job typechecks `.railway/`.
  - **Guard step:** each `docker run` is under `timeout 60`, and a new case shows that an empty `ORIGIN_SECRET` (Caddy started without the guard) still refuses.
  - **`playtest.caddy`:** `@refused` also refuses an empty env value.
  - **`vercel.json`:**
    - `src` is `/api(/.*)?`;
    - `dest` is `caddy-domain.invalid`;
    - `git.deploymentEnabled.playtest` is false, so a deploy hook deploys the frontend after Railway is green.
  - **`daily-check.yml`:** timeouts added, and the alert also fires on `cancelled()`.
  - **Frontend:** `origin_refused` is a transport code.
  - **Runbook:** secret order and rotation, first-deploy failures, the deploy hook, a gate (no invitations before spike items 6–7), watching Issues, and an IPv6 row.
  - **Spike checklist:** items 15–19 (18 and 19 added in code review 3: Railway calls `/caddy-health`, and `check-head` stops a deploy whose `preDeploy` didn't run).
  - **Epic context:** `epic-1-context.md` corrected.
- **Verification after the patches:**
  - Backend: ruff, format, lint-imports (4 kept) and pytest (863 passed).
  - Frontend: lint, format, stylelint, typecheck, tokens, api:check, Vitest (286) and lint:selftest (23).
  - `.railway`: typecheck.
  - `docker compose up --build --wait` (`/docs` 200), then every group of `check-playtest-mode.sh`, including backend down.
  - Local Git Bash needs `MSYS2_ARG_CONV_EXCL=/etc` for the bare-Caddy case. CI on Linux doesn't.

## Spec Change Log

- 2026-12-04, after review 2: A5 (#231) and A12 (#232) were fixed on this branch instead of in the spike PR, specified in `spec-1-9-caddy-healthcheck-and-schema-head-check.md`. Caddy's Railway service now has the healthcheck `/caddy-health`, and the playtest backend entrypoint runs `schema check-head` before Uvicorn. Boundaries' "Caddy has no healthcheck" (inside the frozen block, left as the human approved it) is superseded by that spec. AD-12, AD-14, the epic context and the runbook say the same.
- 2026-12-06: The group approved replacing Boundaries' "Caddy has no healthcheck" in the frozen block (#233). The line now names `/caddy-health`, as `spec-1-9-caddy-healthcheck-and-schema-head-check.md` specifies, so the spec no longer contradicts itself.
- 2026-12-06, code review 3: `schema check-head` lets a database ahead of the code through with a warning and still refuses one behind it (the human's decision), so an older deployment can restart or be rolled back to after a newer one migrated. Updated in the same change: the sub-spec, AD-14, the epic context and the runbook. `epics.md` Story 1.9 now describes the deploy hook (a push alone doesn't deploy the frontend), the `/api(/.*)?` route and `/caddy-health`, as the code and the spine already did. The frozen Boundaries here still say `/api/(.*)` and "every request" gets `403`; changing them needs the group's approval, as #233 did.
- 2026-12-13: The group approved correcting the two frozen lines in Boundaries to match the code (#238, A5 in the Epic 1 retro). The `CADDY_MODE` `playtest` line now leaves `/caddy-health` out of the `403` (an empty `200` with no secret, as `infra/modes/playtest.caddy` does), and the `vercel.json` line names the `/api(/.*)?` route, `env` on the transform and `git.deploymentEnabled`, as `frontend/vercel.json`, the spine and `epics.md` already did.

## Review Triage Log

Review 1 (2026-12-04): verification gap (V), blind hunter (B), edge-case hunter (E), on the diff since `29db3ed`.

| # | Finding | Verdict | Action |
|---|---|---|---|
| V1 | Nothing runs `backend/entrypoint.sh` with `APP_ENV=playtest`. A regression to migrating at instance start would ship unnoticed. | medium | Pre-verified. Patch: a pytest with stub `python` and `uvicorn` on `PATH`. |
| V2 | `.railway/railway.ts` is typechecked only locally. A misspelt SDK field reaches `railway config apply`. | medium | Pre-verified. Patch: a CI step with `npm ci` and `npm run typecheck` in `.railway/`. |
| V3 | The daily check's `"level":"error"` filter has never been checked against Railway's `--json` output. | maybe-false (medium if true) | Needs a Railway account. Defer to the follow-up (spike item 15). |
| V4 | The guard step's `docker run` has no timeout, and the script's own placeholder isn't pinned to the entrypoint's. | low | Verified. Patch: `timeout` around the run, and the settings test also pins the script's `PLACEHOLDER`. |
| B1 | `epic-1-context.md` contradicts the spine edits: read-scoped token, 2026-12-01, generated domains deleted, "set and valid". | low | Verified. The next story's build reads it. Patch: correct the four statements. |
| B2 | `@refused` lets an empty header through when `ORIGIN_SECRET` is empty, if Caddy is started without the entrypoint (for example a start-command override). | medium | Verified: CEL gives `"" != ""` = false. Patch: the matcher also refuses when the env value is empty. |
| B3 | The `vercel.json` placeholder is in Railway's shared `*.up.railway.app` namespace, so someone else could hold it. | low | Verified. A direct correction. Patch: `caddy-domain.invalid`. |
| B4 | The runbook imports the Vercel project before setting `ORIGIN_SECRET`, so the first production deploy has no secret. There are no rotation steps. | medium | Verified: Vercel's variables apply only to new deployments. Patch: set the secret before the first deploy (or redeploy), and add rotation steps. |
| B5 | `railway config apply` deploys before the `preserve()` variables are set, so the first deploys fail. The runbook doesn't say so. | low | Verified by the runbook order. Patch: say it is expected, and redeploy after step 4. |
| B6 | Railway and Vercel both auto-deploy on the same `playtest` push, so "backend before frontend" (AD-14) can't be followed. | medium | Verified. Patch: `git.deploymentEnabled` off for `playtest` in `vercel.json`, and the runbook deploys the frontend with a deploy hook once Railway is green (spike item 17). Watch paths: low (`preDeploy` is idempotent), rejected. |
| B7 | `test -n "$CHECK_EMAIL" && test -n "$CHECK_PASSWORD"` doesn't stop the step under `set -e`. | low | Verified (bash `&&` list semantics). A direct correction. Patch: two separate `test` lines. |
| B8 | The log filter may be red every day on lines Railway tags `error` (stderr from Uvicorn, Alembic or Caddy). | maybe-false (medium if true) | Same root as V3: how the filter meets real Railway logs. Defer, together with V3. Spike item 15 also checks that a normal day gives 0. |
| B9 | The `daily-check` issue may notify no one, depending on watch settings. | low | Patch: one runbook line. Every member watches the repo, or subscribes to issues. |
| B10 | No test checks that `x-origin-secret` is removed before the backend. | low | The backend logs no headers, and the test needs a stub upstream. Rejected. |
| B11 | `daily-check.yml` isn't linted in CI. | low | It adds actionlint tooling. GitHub reports a broken workflow on its first run. Rejected. |
| B12 | A `403 origin_refused` reaching the browser (wrong secret, preview) is treated as a refusal, and its text shows in forms. It is in no UX source. | medium | Verified: `TRANSPORT_CODES` in `frontend/src/shared/api/client.ts` lacks it. Patch: add it, so it is a connection problem, with a Vitest case. |
| B13 | If Railway passes `preDeploy` to the image's ENTRYPOINT, it starts Uvicorn and the deploy hangs. | low | Patch: `backend/entrypoint.sh` runs its arguments when given any (`exec "$@"`). Covered by V1's test. |
| B14 | Railway's private network may be IPv6-only, while Uvicorn binds `0.0.0.0`. | maybe-false (low) | Patch: a troubleshooting row in the runbook. No code change until the spike shows it. |
| B15 | The runbook starts with `CLIENT_IP_HEADERS=X-Forwarded-For` and trusts every peer, with no gate before testers are invited. | medium | Verified. A forged leftmost XFF could bypass the limits. Patch: the runbook forbids inviting testers before spike items 6–7 pass. |
| B16 | `"src": "/api/(.*)"` misses bare `/api`. | low | Verified. A direct correction. Patch: `/api(/.*)?` → `/api$1`. |
| B17 | The spec says `in-review` while the sprint says `in-progress`, and the deferred entry repeats `PLAYTEST_RECORDS`. | false / low | Step 5 syncs the sprint, as in 1.8's B12. The deferred line is a check for deploy day. Rejected. |
| B18 | Compose now builds Caddy, so a plain `docker compose up` keeps a stale Caddy after a pull. | low | The backend and frontend images already work this way, so this is not new. Rejected. |
| E1 | Same as B7. | — | Same as B7. |
| E2 | The daily check's `curl` and `railway logs` have no timeout. A hang ends in cancellation, and `if: failure()` then opens no issue. | medium | Verified. Patch: `--max-time` and `timeout`, and the alert step runs on `failure() \|\| cancelled()`. |
| E3 | Caddy may log `error` on client aborts or on 502s during a deploy. | maybe-false | Same root as V3/B8. Deferred with them. |
| E4 | Same as V4. | — | Same as V4. |
| E5 | A whitespace-only `TRUSTED_PROXIES` or `CLIENT_IP_HEADERS` passes the guard. | low | Unlikely in a dashboard value, and the fix adds branches. Rejected. |
| E6 | The CEL `!=` comparison isn't constant-time. | low | The secret is 32+ random bytes behind Vercel and Railway's edge, so network jitter swamps any timing difference. Rejected. |
| E7 | Same as B15. | — | Same as B15. |
| E8 | Same as B12. | — | Same as B12. |
| E9 | Same as B5. | — | Same as B5. |
| E10 | Same as B18. | — | Same as B18. |
| E11 | Same as E2 (a claim about the alert). | — | Same as E2. |
| E12 | Same as B18 (a claim about "behaves as before"). | — | Same as B18. |

Review 2 (2026-12-04, PR #228): adversarial (A), edge-case hunter (E), verification gap (V), on the PR diff. Two findings Review 1 rejected (B10, E5) are now patched: the secret is the PR's main promise, and the whitespace cases cost one line each.

| # | Finding | Verdict | Action |
|---|---|---|---|
| A7, E4 | AD-12 and `epic-1-context.md` still say `/api/(.*)` and a route-level `env`, and AD-14 doesn't name the deploy hook. CLAUDE.md wants the source updated in the PR. | medium | Verified. Patch: AD-12, AD-14 and the epic context describe `/api(/.*)?`, `env` on the transform, and Git deployments off with the deploy hook. |
| A8 | The spec says `done` while the sprint says `review` and the spike PR is open. | low | Verified. Patch: `in-review`. |
| V4 | Three `MenuActions` tests use `origin_refused` as an in-sheet refusal, which `client.ts` now makes a transport fault. | low | Verified. Patch: `refused(409, "game_changed")`. |
| A13, E1 | The guard accepts whitespace in `ORIGIN_SECRET`, and a whitespace-only `TRUSTED_PROXIES`/`CLIENT_IP_HEADERS` (E5 above). | medium | Patch: the guard refuses both, with two new cases in the `guard` group. |
| A9, E2 | A trailing `/` in `PLAYTEST_URL`/`CADDY_URL` gives `//api/...`, which misses the Vercel route. | low | Patch: `${VAR%/}` in the daily check. |
| E3, E5 | `PORT` in `railway.ts` claims to set Uvicorn's port, but the entrypoint hard-codes 8000. | low | Patch: the entrypoint uses `${PORT:-8000}`, with a pytest case. |
| A2 | The database fallback creates Postgres in the dashboard and adds it to `railway.ts` last; `config apply` in between deletes it. | medium | Verified. Patch: runbook and AD-14 add and apply the service before the restore. |
| V1 | Dropping `header_up -X-Origin-Secret` fails no test (B10 above). | medium | Patch: a `secret-strip` group with an echoing stub upstream, and a CI step. |
| V2 | CI never parses the production `TRUSTED_PROXIES` (`0.0.0.0/0 ::/0`). | low | Patch: the `guard` group reads the literal from `railway.ts` and runs `caddy validate` with it. |
| A3 | `RAILWAY_TOKEN` can read every playtest variable and is a repository secret any branch's workflow can read. | medium | Patch: the job uses the GitHub Environment `playtest`, limited to `main`, and the runbook keeps the three secrets there. |
| A6 | The frontend's only deploy path is the hook, unverified (item 17), with no fallback. | low | Patch: a `vercel deploy --prod` fallback in the runbook, and item 17 blocks the first production deploy. |
| A10 | An open `daily-check` issue stays open once the job is only skipped. | low | Patch: the runbook's teardown closes it. |
| A11 | No check of a forged leftmost `X-Forwarded-For` while every peer is trusted. | medium | Depends on the header the spike picks. Patch: spike item 7 names the case. |
| A5 | Caddy has no healthcheck, so a broken Caddy deploy is green and gates the deploy hook. | medium | Deferred at first, then fixed on this branch (#231, `spec-1-9-caddy-healthcheck-and-schema-head-check.md`): `/caddy-health`. The spike still confirms Railway calls it. |
| A12 | Nothing at playtest startup checks that the schema is at head if `preDeploy` didn't run. | low | Deferred at first, then fixed on this branch (#232, `spec-1-9-caddy-healthcheck-and-schema-head-check.md`): `schema check-head` in the entrypoint. |
| A1 | A missing `CADDY_MODE` on Railway falls back to `local`. | low | `railway.ts` sets it, and `config plan` shows a deleted variable. Rejected. |
| A4 | The daily check is also skipped mid-playtest if `PLAYTEST_URL` disappears. | low | A second date variable is more config to keep right than the risk. Rejected. |

## Design Notes

- **Mode by import:** `{$CADDY_MODE}` in an `import` path picks the playtest blocks at parse time, so local Caddy carries no origin matcher at all. The guard runs before `caddy run`, and an unknown mode fails as a missing import anyway.
- **No migration in the Railway entrypoint:** during a deploy, the old and the new instance overlap. Only `preDeploy` should migrate, once.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports && uv run pytest` -- all pass.
- `cd frontend && npm run lint && npm run format:check && npm run typecheck && npm run api:check && npm test` -- all pass.
- `docker compose up -d --build --wait`, then the new CI step's script run locally -- every matrix row as expected.
