---
title: 'Story 1.1: Run the app from the README with one command'
type: 'feature'
created: '2026-11-30'
status: 'done'
route: 'dispatch'
baseline_commit: '45135ad62053c16c22d40e9a2ae91c03554c82cd'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.docs/planning-artifacts/architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The repo has plans but no code. The examiner must be able to start the whole app with `docker compose up` on a clean machine with only Docker and no `.env` (NFR-6), and every later story needs the scaffold, the kernel/slice layout and the CI gates to build on.

**Approach:** Build the Structural Seed's backend half and the compose stack: Caddy in front of Postgres 17, a FastAPI backend and a frontend container on one origin; settings, migrations with the RLS helper, JSON logging, the AD-13 error envelope and `/api/health`; and a GitHub Actions CI with ruff, the import-boundary contracts and their self-test, pytest against Postgres 17, the `openapi.json` staleness check and the single-head check. Two stub slices, `account` and `life`, prove the slice wiring.

Cites: NFR-6; AD-1, AD-3, AD-12, AD-13, AD-14, AD-21 (epics.md lists these for 1.1; NFR-3 logging and NFR-9 CI only start here). No FR, no UX-DR. Slice: `shared`.

## Boundaries & Constraints

**Always:**
- Stack pins from the spine: Python 3.12 image, uv pinned in the Dockerfile and CI with `uv.lock` installed `--locked`, FastAPI 0.165.x, SQLAlchemy 2.1.x async + asyncpg 0.32.x, Alembic 1.20.x, pydantic-settings 2.x, `postgres:17`, `caddy:2.11.9`, Node 24, Next.js ≥ 16.4.5.
- Routes carry the `/api` prefix; Caddy passes `/api/*` and `/openapi.json` to the backend with the path unchanged, `/docs` only when an env flag set by compose for `local` allows it (the backend also sets `docs_url=None` outside `local`/`ci`), everything else to the frontend; the frontend upstream is an env var defaulting to the compose service. No CORS, no frontend files from the backend (AD-12).
- One `${PORT:-8080}` in compose drives Caddy's `http://` listen address, the host port mapping and `PUBLIC_BASE_URL`; in `local`, settings refuse a `PUBLIC_BASE_URL` that isn't `http://localhost:<port>`.
- `APP_ENV` has no default; allowed `local | ci | playtest`. Outside `local`/`ci`, `JWT_SECRET`/`HASH_SECRET` shorter than 32 bytes or equal to the placeholder constant in `settings.py` (the same value as in `.env.example`) refuse startup, and `PUBLIC_BASE_URL` is required. `DATABASE_URL` is normalized to `postgresql+asyncpg://` with `sslmode=`→`ssl=`. App pool: `pool_size` from settings (default 5), `max_overflow=0`; Alembic and CLI use `NullPool` (AD-14).
- Every `/api` response, 500s included, has `Cache-Control: no-store`. One pure-ASGI middleware writes exactly one JSON access line per request (server request id, method, path without query, status, `duration_ms`), with no client address and no query string, and turns an unhandled exception into the `500 internal_error` envelope with one JSON traceback log line. Uvicorn's access log is off and its own loggers use the JSON formatter; one worker.
- Errors only through `AppError(code, status)`, emitting `{code, message, state: null}` (plus `fields` on 422) with a Norwegian `message`. Mapping: Starlette 404 → `not_found`, 405 → `method_not_allowed`, `RequestValidationError` → `422 invalid_input` with `fields` coded `missing` or `wrong_type`, DB unreachable on health → `503 unavailable`, anything else → `500 internal_error`.
- Every table migration calls the one RLS helper, which lives in `backend/migrations/` (enable RLS, no policies, no FORCE). Migrations run only via `python -m app.cli schema upgrade` from the compose entrypoint after Postgres is ready, never inside app startup.

**Never:**
- No Next.js work beyond what the frontend container needs (Story 1.2 owns the shell, tokens, lint and Playwright); no `users`/`sessions` tables (1.3/1.4); no content loader (2.1); no seeding (2.9); no Caddy origin-secret guard, Railway or Vercel config (1.9).
- No secrets required locally; no `.env` committed; no Supabase keys anywhere.

**Decisions (2026-11-30):**
- Frontend container: a minimal Next.js standalone app (Node 24, React 19, TypeScript `strict`, `output: 'standalone'`, `<html lang="nb">`, one placeholder page at `/`), which Story 1.2 extends.
- Spec kept whole above the token guideline, because epics.md defines 1.1 as one scaffold story.
- AD-13 gains `405 method_not_allowed` and the field codes `missing` and `wrong_type`; the spine's AD-13 is updated in this PR with the reason (Starlette raises 405, and the 422 handler needs codes for missing and wrongly typed fields).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Health OK | `GET /api/health`, DB up | `200 {"status":"ok"}`, `no-store` | N/A |
| Health DB down | `GET /api/health`, DB unreachable | `503` envelope `unavailable` within ~2 s (short timeout on `SELECT 1`) | logged once |
| Unknown API path | `GET /api/nope` | `404` envelope `not_found` | N/A |
| Wrong method | `POST /api/health` | `405` envelope `method_not_allowed` | N/A |
| Unhandled exception | route raises | `500` envelope `internal_error`, `no-store`, one access line with status 500 | one JSON traceback line |
| Missing `APP_ENV` | variable unset | settings construction and app factory both refuse | N/A |
| Bad `APP_ENV` | `APP_ENV=prod` or empty | refuses to start | N/A |
| Weak secret | `APP_ENV=playtest`, secret 31 bytes or placeholder | refuses to start | N/A |
| Backend down | via Caddy, backend stopped | `503` JSON `{"code":"unavailable","message":<Norwegian>}`, `no-store` | N/A |
| CORS probe | `OPTIONS /api/health` with `Origin` | no `Access-Control-*` headers | N/A |

</frozen-after-approval>

## Code Map

Greenfield: no `backend/`, `frontend/`, `infra/`, `compose.yaml` or `.github/workflows/` exist yet. Reuse only:
- `.gitignore` -- already ignores `.venv`, caches, `.env*` (keeps `.env.example`), `node_modules`, `.next`.
- `README.md` -- Norwegian; its status line says run instructions arrive with 1.1. Add «Kjør appen», update the status line; keep the rest.
- `.github/pull_request_template.md` -- PR body format.
- Spine §AD-13 code table -- add the three codes (decision above).
- Spine §Structural Seed, §AD-21, §Consistency Conventions -- target layout and names.

## Tasks & Acceptance

**Execution:**
- [x] `backend/pyproject.toml`, `backend/uv.lock`, `backend/.python-version` -- runtime deps plus pinned dev deps (ruff, import-linter with wildcard support, pytest, pytest-asyncio, httpx); pytest `--import-mode=importlib`, `pythonpath=["."]`, `testpaths=["tests","app"]`; import-linter `include_external_packages = true` and four contracts: (1) independence over `app.features.*`; (2) `app.shared` forbidden → `app.features`; (3) `app.shared.engine` and `app.features.*.engine` forbidden → `app.settings`, `app.main`, `app.cli`, `app.registry`, `app.shared.{content,persistence,api,jobs}`, `app.features.*.{api,models,jobs,cli}`; (4) the same engines forbidden → `sqlalchemy`, `fastapi`, `httpx`, `random`, `secrets`, `time`, `os` (AD-1). Wildcards only, so absent slice modules don't error.
- [x] `backend/app/ruff.toml` -- extends the root; banned-api for `importlib.import_module`, `importlib.util.spec_from_file_location`, `__import__`, `pkgutil.iter_modules`, `runpy`, `sys.modules`.
- [x] `backend/app/shared/engine/ruff.toml`, `backend/app/features/{account,life}/engine/ruff.toml` -- extend `app/ruff.toml` and repeat the full banned-api list (a child table replaces the parent's) plus `datetime.datetime.now/today/utcnow`, `datetime.date.today`.
- [x] `backend/app/settings.py` -- leaf; `Settings` + `get_settings()`; no module-level instance.
- [x] `backend/app/{main,cli,registry}.py` -- `main.create_app(kernel)` and a factory Uvicorn runs with `--factory`; `cli schema upgrade` (synchronous) and `cli openapi --output <path>` (indent 2, trailing newline); `registry.build_kernel()` calls each slice's `contrib.contribute(builder)` and returns a frozen `Kernel`.
- [x] `backend/app/shared/` -- `engine/kernel.py` (Kernel + builder, pure); `persistence/` (one `Base`, async engine factory, session); `api/` (`errors.py` AppError + code enum + envelope model + handlers, `health.py` declaring its 503 with the envelope model, `middleware.py`, `logging.py`); empty `content/`, `jobs/`; `tests/` package.
- [x] `backend/app/features/{account,life}/` -- `__init__.py`, empty `engine/__init__.py`, `contrib.py` with empty `contribute`.
- [x] `backend/migrations/` -- `alembic.ini`-free programmatic Config built by one shared function (used by CLI and tests); `env.py` builds a `NullPool` async engine from settings and runs migrations via `run_sync`; `rls.py` helper; first revision runs it on `alembic_version`.
- [x] `backend/tests/` -- session fixture migrates a dedicated test DB (`<db>_test`); tests for every I/O row that runs in-process, settings refusals and URL normalization, `.env.example` keys equal the settings fields and its placeholders equal the constant and are ≥ 32 bytes, RLS on every `public` table plus a negative case (table without RLS in a rolled-back transaction), single head, FK-target walk plus a negative case on synthetic metadata (slice→slice FK and a string target; slice table = mapped class under `app.features.*`), openapi staleness, every `features/*/engine` has its `ruff.toml`, and the boundary self-test.
- [x] `backend/tests/test_boundaries.py` -- copies `app/`, `pyproject.toml` and nested `ruff.toml` files to a temp dir; asserts a clean baseline run; creates the missing slice target modules; plants every forbidden import (one per target per contract, plus a dynamic import inside an engine) in one copy; asserts each appears under its expected contract name or as TID251.
- [x] `backend/Dockerfile`, `backend/entrypoint.sh`, `.gitattributes` (`*.sh text eol=lf`), `.dockerignore` -- image built from the repo root; entrypoint `set -e`, waits for DB, `schema upgrade`, `exec uvicorn --factory app.main:make_app --workers 1 --no-access-log`.
- [x] `infra/Caddyfile` -- env-driven upstreams and listen address; routes per AD-12; `handle_errors` turns 502/503 on `/api/*` and `/openapi.json` into `503` JSON with `Content-Type: application/json`, `no-store` and a fixed Norwegian message.
- [x] `frontend/{package.json,package-lock.json,next.config.ts,tsconfig.json,Dockerfile,src/app/layout.tsx,src/app/page.tsx}` -- `engines.node: "24.x"`; image `npm ci` → `next build` → standalone with `.next/static` and `public/` copied, `HOSTNAME=0.0.0.0`, `PORT`, `NEXT_TELEMETRY_DISABLED=1`.
- [x] `compose.yaml`, `.env.example` -- four services, local defaults inline, Postgres healthcheck and host port published, `depends_on: service_healthy`.
- [x] `openapi.json` -- generated, committed.
- [x] `.github/workflows/ci.yml` -- backend job on PR and push to main: `setup-uv` with the Dockerfile's uv version, `APP_ENV=ci`, `uv sync --locked`, ruff check + format check, `lint-imports`, pytest with a `postgres:17` service.
- [x] `README.md`, spine AD-13 -- «Kjør appen» (Docker, `docker compose up`, URL, stop, reset); the three new codes.

**Acceptance Criteria:**
- Given a clean checkout with no `.env`, when `docker compose up` runs, then `http://localhost:8080/` serves the frontend and `/api/health` answers `200` once Postgres answers.
- Given the stack is running, when `/openapi.json`, `/api/nope` and `/` are requested through Caddy, then the first equals the committed schema, the second is the backend's `not_found` envelope, and the third is the frontend page.
- Given a PR, when CI runs, then ruff, format, import-linter, the self-test, pytest on Postgres 17, the staleness check and the single-head check all run and the job fails if any fails.

## Implementation Notes

- `__import__`: ruff's banned-api cannot ban the bare builtin by name (only `builtins.__import__`, which the ruff.toml files list). `tests/test_boundaries.py` walks the AST of `app/` for the bare builtin and checks the walk catches a planted one. Spine AD-21 notes this.
- `/openapi.json` and `/docs` are served by `shared/api/schema.py` instead of FastAPI's built-in routes, so the running app serves the schema byte for byte as committed (indent 2, trailing newline) and `curl … | diff - openapi.json` holds. `/docs` exists only when `docs_enabled` (`local`/`ci`).
- `python -m app.cli schema wait` is the entrypoint's wait for the database (60 tries, 1 s apart), so the image also waits where compose's `depends_on` doesn't exist.
- Uvicorn's `uvicorn.access` logger is disabled outright: with `--no-access-log` alone it still logged once our root handler existed, with the client address.
- Caddy's 503 body is the full envelope (`state: null` included), with the same Norwegian message as the backend's `unavailable`.
- Postgres is published on `127.0.0.1:${DB_PORT:-5432}`; `DB_PORT` and `PORT` are compose-only, so `.env.example` mentions them in comments (the key test compares only `KEY=value` lines with the settings fields).
- CI splits pytest into named steps (self-test, staleness, single head + RLS, the rest) so a red run names the failed gate; the uv version is read from the Dockerfile's `FROM` line.
- After review: the backend and frontend have healthchecks (2 s while starting, then 30 s), Caddy waits for both to be healthy and binds to `127.0.0.1`, and CI has a `compose-smoke` job that runs the README command (`up --build --wait`) and the Verification curls, including backend-down. The spine's AD-13 and Observability now say the access middleware, not a catch-all handler, builds the 500 and logs it.
- Starlette 1.10 warns that `TestClient` with `httpx` is deprecated in favour of `httpx2`; the spec pins `httpx`, so the warning stays.
- Matrix audit (orchestrator, 2026-11-30): every row has a passing pytest test except «Backend down», which is Caddy behaviour outside the app; it is covered by the spec's Verification commands (run: `503` JSON `unavailable`, `no-store`, `application/json`). Playwright against the compose stack arrives with Story 1.2.

## Spec Change Log

## Review Triage Log

| # | Finding (spec review, 2026-11-30) | Verdict | Action |
|---|---|---|---|
| 1 | 500 envelope bypasses middleware, no no-store, double traceback | high | pure-ASGI middleware builds the 500; Uvicorn loggers JSON |
| 2 | nested ruff banned-api replaces parent | high | engine configs repeat full list |
| 3 | self-test can pass vacuously | high | baseline run, created targets, per-contract assertion |
| 4 | contracts and dev deps unspecified | medium | written out, wildcards |
| 5 | local origin check vs overridable port | medium | one `PORT` drives all |
| 6 | test DB, import path, testpaths | medium | fixture, pythonpath, testpaths |
| 7 | Caddy unverified | medium | curl checks added |
| 8 | `.env.example` coverage | medium | key/placeholder test |
| 9 | CRLF, PID 1 | medium | `.gitattributes`, `exec` |
| 10 | Next standalone details | medium | listed |
| 11 | Alembic config/async | medium | programmatic Config, `run_sync` |
| 12 | RLS helper location | low-medium | in `migrations/` |
| 13 | vacuous RLS/FK tests | low-medium | negative cases |
| 14 | 405 and field codes missing from AD-13 | low-medium | user: add to AD-13 |
| 15 | health hang, pool | low | timeout, pool settings |
| 16 | missing vs empty APP_ENV | low | separate tests |
| 17 | Uvicorn target, settings at import | low | `--factory`, `get_settings()` |
| 18 | `/docs` gating, 502 vs 503 | low | env flag, `handle_errors` |
| 19 | NFR-3/9 not cited by 1.1 | low | cites fixed |
| 20 | openapi output, health 503 undeclared | low | `--output`, format, declared |
| 21 | `.dockerignore`, pins | low | added |
| C1 | (code review) Compose stack, Caddy, both images, entrypoint and `next build` never run in CI; Caddy's 503 text can drift from `MESSAGES` | medium | ci.yml has only the backend job; verified. patch: compose-smoke job + Caddyfile message test |
| C2 | (code review) Caddy depends on backend without a healthcheck; `up --wait` can't reflect readiness | low | only `db` has a healthcheck; examiner can hit 503 during migration. patch, grouped with C1 |
| C3 | (code review) Self-test plants dynamic-import bans only in `life/engine` and clock bans only in `account/engine` | medium | `BANNED_PACKAGES`/`CLOCK_PACKAGES` confirm; deleting `runpy` from account's ruff.toml passes. patch |
| C4 | (code review) App pool size and `max_overflow=0` not verified on the engine | low | no test inspects `app.state.engine.pool`. patch (one test) |
| C5 | (code review) `app.cli` (`schema wait/upgrade`, `openapi`) untested | medium | no test imports `app.cli`; conftest bypasses it. patch: `tests/test_cli.py` |
| C6 | (code review) `json_invalid` branch of `_field_errors` untested | low | no test sends malformed JSON. patch (one test) |
| C7 | (code review) Slice `models.py` never imported via registry, so autogenerate and the FK walk would miss slice tables | medium | registry imports only `contrib`; spine AD-3 says models are imported through `registry.py`. Harm starts with the first slice model (1.4/1.5). patch: registry convention + test that every `features/*/models.py` is loaded after `build_kernel()` |
| C8 | (code review) CI `cancel-in-progress` also cancels runs on `main` | low | concurrency group applies to push on main; verified. patch (one line) |
| C9 | (code review) Catch-all 500 lives in middleware, spine AD-13 and Observability still say "handler" | medium | spine text unchanged; CLAUDE.md requires the source updated. patch: spine wording |
| C10 | (code review) `errors.py` docstring narrows `state`/`fields` vs spine | low | docstring says `fields` only on 422; spine allows any account refusal. patch (docstring) |
| C11 | (code review) Unmapped Starlette 4xx (e.g. 400 form parse) becomes `500 internal_error` | low | no current route parses form or multipart bodies, so unreachable today; fix adds a branch. rejected (low, not met in everyday use) |
| C12 | (code review) Exception after response start logs 500 though client got the original status | false | a handler that crashed mid-response did fail; logging 500 is the intended signal, not a defect |
| C13 | (code review) Client disconnect (CancelledError) logs a phantom 500 access line | low | real, but access lines are `info` (no alarm) and fast responses make it rare; fix adds a BaseException branch. rejected |
| C14 | (code review) `schema wait` hides the connection error | low | `except Exception: return False` drops the cause; verified. patch: log the exception type each attempt (no fail-fast branch) |
| C15 | (code review) `DATABASE_URL` keeps libpq-only params and can duplicate `ssl` | low | real for hosted URLs, unreached until Story 1.9; fix adds translation logic. rejected, noted for 1.9 |
| C16 | (code review) Migration template imports `sa`/`op`/`enable_rls` unconditionally and puts `${imports}` after first-party; new revisions fail F401/I001 | medium | verified in `script.py.mako`; 1.3 will hit it. patch: per-file F401 ignore for `migrations/versions/*`, imports order |
| C17 | (code review) No documented way to create a migration (no `alembic.ini`) | low | 1.3 needs it; a CLI command adds surface, a README recipe does not. patch: README recipe |
| C18 | (code review) FK walk covers mappers only, not plain `Table`s on `Base.metadata` | low | real gap vs spine wording, but cross-slice association tables are unlikely and attributing a plain Table to a slice adds logic. rejected |
| C19 | (code review) README test command ignores `DB_PORT` | low | verified; direct doc fix. patch |
| C20 | (code review) `STALE` regenerate hint lacks `APP_ENV`/`DATABASE_URL` | low | `openapi()` needs settings; verified. patch (message text) |
| C21 | (code review) `.env.example` says overrides go in `.env`, but compose hard-codes most keys and Settings reads no `.env` | low | verified; direct doc fix. patch: header names the keys compose reads |
| C22 | (code review) Host shell `PORT` collides with compose's `PORT` | low | real but rare; renaming contradicts the frozen "one `${PORT:-8080}`". rejected (fix edits the spec) |
| C23 | (code review) `PUBLIC_BASE_URL` barely validated in `playtest` | low | unreached until 1.9; fix adds validation. rejected, noted for 1.9 |
| C24 | (code review) `LOG_LEVEL` above INFO drops the access line | low | access line is `info` on a root-levelled logger; verified. patch: pin `app.access` to INFO |
| C25 | (code review) Server request id not returned to the client | low | new surface, not required by spine. rejected |
| C26 | (code review) `engine-pure` list allows `uuid`, `asyncpg`, `starlette`, `subprocess`, ... | medium (unverified scope) | contract mirrors spine AD-1 exactly; the gap is in the spine. defer |
| C27 | (code review) Caddy port published on all interfaces | low | `"${PORT}:${PORT}"` binds 0.0.0.0, exposing `/docs` and placeholder secrets to the LAN; Postgres is 127.0.0.1. patch |

## Design Notes

- Health checks only the database for now; the spine's "once content is loaded" joins when Story 2.1 adds the loader.
- `alembic_version` is the only table in 1.1, so the first migration puts RLS on it; the negative tests keep the RLS and FK checks honest until real tables arrive.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports` -- expected: clean.
- `cd backend && APP_ENV=ci DATABASE_URL=<compose postgres on host> uv run pytest` -- expected: all pass.
- `docker compose up -d --build` then `curl -si localhost:8080/api/health` -- expected: `200`, `no-store`; `curl -s localhost:8080/openapi.json | diff - openapi.json` -- expected: no diff; `curl -si localhost:8080/api/nope` -- `404 not_found`; `curl -s localhost:8080/` -- the frontend page; `curl -si -X OPTIONS -H 'Origin: http://x' localhost:8080/api/health` -- no `Access-Control-*`.
- `docker compose stop backend && curl -si localhost:8080/api/health` -- expected: `503` JSON `unavailable`.
