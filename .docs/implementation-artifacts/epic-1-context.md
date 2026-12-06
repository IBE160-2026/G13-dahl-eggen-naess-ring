# Epic 1 Context: Konto og innlogging

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Give players a safe account and lay the foundation every later epic builds on. The epic scaffolds the repo (compose with Caddy, backend, Postgres 17 and frontend; CI with lint, slice-boundary and staleness checks; Alembic with RLS; settings; the error envelope; the frontend shell with tokens and shared primitives) and builds sign-up, login, logout (one device or all), password reset and change, nickname change and account deletion. The app runs locally with one command and no secrets, so the examiner can grade it, and in one hosted playtest environment that testers open on their own phones, where only invited testers can sign up. All stories except 1.9 are done; 1.9 deploys that environment and runs the sprint-1 hosting spike (#92), which checks the hosting assumptions the architecture made from documentation.

## Stories

- Story 1.1: Run the app from the README with one command
- Story 1.2: Open the first screen on any device
- Story 1.3: Create a user
- Story 1.4: Log in, stay logged in and log out
- Story 1.5: Get a new password with a reset link
- Story 1.6: Change my nickname
- Story 1.7: Delete my user
- Story 1.8: Let only invited testers sign up in the playtest
- Story 1.9: Reach the app in the playtest environment
- Story 1.10: Change my password

## Requirements & Constraints

- **Playtest environment:** one hosted environment running the same version as the README's local setup, available for the whole test period (at least 3 days). Player data stays in the EU/EEA. The hosts' platform logs may sit outside it (Railway: US, 90 days; Vercel Hobby: runtime logs 1 hour), which is accepted and stated in the player information.
- **Daily check:** an automated job logs in with a test user every day of the test period and alerts the team on failure. It also keeps the free database from pausing (Supabase Free pauses after a week without activity).
- **Password reset without email:** no email is sent in the playtest. The team prints a one-time link with `python -m app.cli reset-link <email>` and sends it as it sent the invitation.
- **Tester-only sign-up:** `PLAYTEST_RECORDS` is on in the playtest, so only addresses in `tester_codes` can sign up (`403 sign_up_closed` otherwise). With an empty list nobody can.
- **Cost:** about USD 5-8 a month while the environment exists (spike to end of analysis). Set a usage alert at USD 6 and a hard limit at USD 10 (hitting it takes the playtest offline). Vercel Hobby is free. Both projects are deleted and the Hobby plan cancelled after the analysis.
- **Speed:** no sleeping or cold start. p90 ≤ 300 ms server time per month process+save, read from the logged server time. A usable first screen within 10 s even after idle.
- **Privacy:** our logs never hold an email address, password, nickname, reset token, client address or query string. No analytics, Speed Insights or toolbar on Vercel, and nothing loads from third parties. The player information (`/personvern`) names Vercel, Railway and Supabase as processors, says no email relay is used, and names the playtest data holder as the contact.
- **Examiner run is unaffected:** `docker compose up` with no `.env` and no team keys must keep working. Every external service falls back to a local stand-in.

## Technical Decisions

- **Topology:** browser → Vercel (Next.js frontend, `/api` proxy) → Railway edge → Caddy service → backend service (no public domain) → Supabase Postgres through the session pooler. The browser sees one origin, the Vercel domain, which is `PUBLIC_BASE_URL`. The session cookie is first-party, `SameSite=Lax`, and `Secure` outside `local`/`ci`, so the playtest is served only over HTTPS. No CORS anywhere.
- **Vercel (frontend):**
  - Hobby plan, Root Directory `frontend`, production branch `playtest`. `vercel.json` sets `regions: ["fra1"]`. Node 24 through `engines.node: "24.x"`, or Vercel builds on 26.
  - A `routes` entry in `vercel.json` proxies `/api` and `/api/*` (`src: "/api(/.*)?"` → `/api$1`) to Caddy's Railway domain with the path unchanged. It sets `x-origin-secret` with a `request.headers` `set` transform from `ORIGIN_SECRET` (the transform lists `env: ["ORIGIN_SECRET"]`; Vercel expands `args` only from the transform's own `env`), so a visitor can't supply their own, and turns rewrite caching off (`x-vercel-enable-rewrite-caching: 0`).
  - Git deployments are off for `playtest` (`git.deploymentEnabled`). The frontend deploys by Vercel deploy hook, run once Railway's deploy of the same commit is green.
  - `ORIGIN_SECRET` is set only in Vercel's Production environment, so preview deployments get Caddy's `403` on `/api`.
  - `next.config` has no `rewrites`, `redirects` or `headers` for `/api`. Next.js server code never calls `/api`, so every `Set-Cookie` reaches the browser and no game data is cached. No `NEXT_PUBLIC_*` variables and no secrets in the frontend.
- **Railway (Caddy + backend):**
  - Hobby plan, EU West (Amsterdam), Serverless (sleeping) off for every service. Serverless is a dashboard toggle.
  - Deploy config lives in `.railway/railway.ts`: both services with EU West replicas, every secret with `preserve()`, the backend's `preDeploy` running `python -m app.cli schema upgrade`, and the healthchecks: `/api/health` for the backend, and `/caddy-health` for Caddy, the one path its playtest mode answers without the secret (an empty `200` from Caddy itself). In `APP_ENV=playtest` the backend entrypoint runs `schema check-head` and refuses to start when the schema is behind Alembic's head; a revision the code doesn't know, from a later deploy, passes with a warning, since migrations only add. Applied with `railway config apply`. In a single-file project Railway deletes any service or variable the file leaves out; generated `*.up.railway.app` domains aren't part of the file. Use no `railway.json` or `railway.toml`, which Railway reads only until 2027-01-01.
  - One backend image in every environment, one Uvicorn worker per instance. The app never migrates in its own startup.
- **Caddy in playtest mode:**
  - One Caddyfile for every environment. Upstreams, listen address, trusted proxies and the origin secret come from environment variables. On Railway the site address is `:{$PORT}` with no hostname, and only `/api`, `/api/*` and `/openapi.json` are served, with the path unchanged (plus `/caddy-health`, which Caddy answers itself). `/docs` is local/ci only.
  - `CADDY_MODE=playtest` turns on trusted proxies (`trusted_proxies static {$TRUSTED_PROXIES}`, trusting every peer), the client-IP header named in `CLIENT_IP_HEADERS` and the origin-secret check together. The entrypoint refuses to start unless `TRUSTED_PROXIES` and `CLIENT_IP_HEADERS` are set and `ORIGIN_SECRET` is at least 32 bytes and not the `.env.example` placeholder.
  - A wrong or missing `x-origin-secret` gets `403 {"code":"origin_refused"}` on every path but `/caddy-health` and an unreachable backend `503 {"code":"unavailable"}`, both with a fixed Norwegian `message`.
  - Caddy always overwrites `X-Client-IP` with `{client_ip}`, and the backend reads the client address only from that header. In `playtest`, a missing header is a logged `500`.
- **Client address (decided by the spike):** `CLIENT_IP_HEADERS` is `x-vercel-forwarded-for` if it arrives at Caddy, else the leftmost `X-Forwarded-For` if Railway's edge keeps Vercel's value. Forged `X-Forwarded-For`, `X-Real-IP` and `x-vercel-forwarded-for` from a visitor must not affect the login limits. **Fallback if neither carries the visitor's address:** a Next.js route handler proxies `/api/*`. It forwards `Cookie` and `Set-Cookie` unchanged, fetches with `cache: 'no-store'`, sets `x-origin-secret` and overwrites `x-client-origin-ip`, which `CLIENT_IP_HEADERS` then names. The `vercel.json` `/api` route is then removed, and that handler is the only frontend server code on `/api`.
- **Backend settings in the playtest:**
  - `APP_ENV=playtest`. `JWT_SECRET` and `HASH_SECRET` are at least 32 bytes and never placeholders. `ORIGIN_SECRET` isn't a backend setting: only Caddy and Vercel have it, and Caddy's entrypoint guard checks it. `PUBLIC_BASE_URL` (the Vercel domain) is required.
  - `PLAYTEST_RECORDS` is on. `RESEND_API_KEY` is unset, so the null sender is active and `reset_by` is `team`.
  - Every new setting goes in `backend/app/settings.py` and `.env.example`.
- **Database (Supabase):**
  - Supabase Free, Postgres 17, Frankfurt (eu-central-1), used as Postgres only: no Supabase Auth, Edge Functions, Realtime or Storage, and the backend holds no Supabase URL or API key.
  - The Data API is off. Every table has RLS on with no policies and no `FORCE`. The backend and Alembic connect as the table owner.
  - `DATABASE_URL` is the session pooler (port 5432, host from the Connect dialog, `?ssl=require`). Settings normalize the scheme to `postgresql+asyncpg://` and `sslmode=` to `ssl=`.
  - The app pool is 5 per instance with no overflow, since the Free pooler allows 15 clients and two instances overlap during a deploy. Alembic and the CLI use `NullPool`.
  - **Fallback:** switch to Railway Postgres 17 in EU West only if Supabase pauses or fails, and record it as a departure from the course requirement. The switch is: stop the backend, `pg_dump` Supabase, restore into Railway, check the row counts of `users`, `playthroughs`, `action_log` and `playtest_records`, then change `DATABASE_URL`. There is no switch without a dump. A slow Supabase means cutting database round trips first.
- **Daily check:** `.github/workflows/daily-check.yml`, a scheduled GitHub Actions job against the playtest. It logs in with a test account (marked `users.is_test`), asserts Caddy's `403` without the secret, and fails on any `error` log line in the last 24 hours, read with a Railway project token scoped to the playtest environment (Railway has no read-only token), stored as a GitHub secret. It alerts the team on failure.
- **Spike checklist (#92):** write the results to the repo.
  - server time per request (Amsterdam ↔ Frankfurt) and the time the Vercel hop adds
  - no cold start after 15 idle minutes
  - usage, with the USD 6 alert and USD 10 hard limit set
  - peak pooler clients during a deploy (under 15)
  - Data API off and RLS on
  - which header carries the visitor's address, with forged headers ignored
  - cookies passed through unchanged, and no `/api` response cached
  - `/api/health` reached through Vercel, and `403 origin_refused` without the secret (for example from a preview)
  - `railway config plan` changing neither region nor Serverless and deleting no variable or domain
  - Supabase counting the daily check as activity
  - `SHOW server_version`
- **Operations:**
  - Ops commands (reset link, loading tester codes, marking test accounts, export) run from a team member's machine with `railway run`, from a checkout of the commit deployed on `playtest`, so their output stays local.
  - `playtest` takes merges from `main` only. The backend deploys before the frontend: Railway deploys from the push, and the frontend's deploy hook runs once Railway is green.
  - During the playtest, migrations, state upgrades and `openapi.json` changes only add. Rollback means redeploying the previous image, and only when the deploy did neither.
  - The team doesn't deploy during playtest hours.
- **Conventions kept by every story:**
  - pinned stack in the lockfiles; logs are JSON lines from one access middleware; `GET /api/health` answers `200` once content is loaded and the database answers; every `/api` response carries `Cache-Control: no-store`
  - each story on its own branch; commits and the PR title start with `Story X.Y:`, and the PR lists the FR, NFR, AD and UX-DR IDs
  - nothing merges unreviewed or on red CI
  - if the build has to differ from the story or its source, update both in the same PR and say why

## UX & Interaction Patterns

- In the playtest, surface 04 (`/glemt-passord`) shows «Ta kontakt med teamet» because `reset_by` is `team`. A used or expired link on surface 29 shows «Lenken virker ikke lenger. Ta kontakt med teamet for ny lenke.» with no link to 04.
- Sign-up with an address that isn't invited shows «Påmeldingen er bare for inviterte testere. Bruk e-postadressen invitasjonen ble sendt til, eller ta kontakt med teamet.» on the email field.
- The frontend treats any `/api` response without a JSON `code`, such as a Vercel or Caddy error page, as a connection problem, never as a refusal.

## Cross-Story Dependencies

- 1.9 builds on 1.1 (compose, the Caddyfile, settings and secret checks, the `schema upgrade` CLI, the health endpoint), 1.5 (the `reset-link` CLI and the null sender) and 1.8 (`PLAYTEST_RECORDS`, `tester_codes`, the `is_test` CLI that marks the daily check's test account). All of them are done.
- 1.9 is the device matrix's and the throttled-network measurement's target: Story 10.4 measures NFR-1 and NFR-10 by hand against this environment and repeats 1.4's redirect check there. Stories 10.2 and 10.6 rely on the ops path (`railway run`) and the database fallback. Epic 10 assumes the daily check already runs.
- The epics' open issue for this epic is #92 (the hosting spike), and 1.9 settles it. Item 6, the client-address header, decides whether the AD-10 route-handler fallback is needed.
