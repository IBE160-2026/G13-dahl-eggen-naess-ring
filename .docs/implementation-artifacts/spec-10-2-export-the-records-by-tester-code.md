---
title: 'Story 10.2: Export the records by tester code'
type: 'feature'
created: '2026-12-09'
status: 'done'
baseline_commit: '2983ce12c7816bbe2ea6876535786fee870c2b49'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-10-context.md'
---


<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Story 10.1 writes a `playtest_records` row per account, but the team can't get the records out for the analysis without seeing email addresses. The runbook's database fallback lists steps without commands, so a switch under pressure could lose data (FR-50, NFR-3; AD-14, AD-15; SM-3, SM-5, SM-6, SM-8, SM-10, SM-11, CM-4, CM-5; #125).

**Approach:** Add a `playtest export <file|->` subcommand to the slice's CLI. It reads one consistent snapshot, attaches each record's tester code through `users.email = tester_codes.normalized_address`, and writes codes and metric fields to a local file. Make every fallback step in the runbook a checked command or a named dashboard action.

**Decisions:**
- **Format (chosen 2026-12-09):** one UTF-8 JSON document, `{"testers_left": n, "testers": [...]}`, nested like the record. `testers_left` is included because nothing else reads it.
- **Entries:** each entry is `code` plus `Record.model_dump(mode="json", exclude={"last_action_at", "last_month"})`, so fields added later by 3.6, 4.4, 5.2, 6.1 and 6.2 come along automatically. Leaving out the two working fields loses no metric: SM-6 uses `play_days`, and SM-11 and CM-5 use `year_seconds`. `year_seconds` is exported raw per playthrough, and the analysis sums it. Entries are sorted by code.
- **Join and skips:** `playtest_records LEFT JOIN users LEFT JOIN tester_codes`. An `is_test` user is skipped as a test account, and this takes precedence over the code check. That covers an account marked as a test account after it was recorded (deferred from 10.1). A record with no user or no code is skipped as "no code". exported + skipped = rows read.
- **Safety:**
  - The transaction is `REPEATABLE READ` and read-only. The command needs `PLAYTEST_RECORDS` on, like `load-codes`.
  - The rows are validated and the whole document is built in memory before anything is written. The file is opened with `open(path, "x")`, so an existing file is never overwritten, and it is removed if the write fails.
  - With `-`, stdout carries only the JSON document. The counts go to stderr, and no log line is written to stdout.
- **Where it runs:** with `railway run` on Supabase. On the fallback, the internal Railway URL can't be reached from a laptop, so the runbook overrides `DATABASE_URL` with Postgres's public URL for that run. The `-` mode exists for `railway ssh`, and the runbook offers that path only after it has been checked.

## Boundaries & Constraints

**Always:**
- Output, stderr and logs never contain an email address, a nickname or an account id, and logs and stderr never contain a code. Logs carry counts only; `extra={"code": …}` is forbidden, since `code` is a log field.
- Every failure prints one fixed line with no Postgres DETAIL, pydantic text or path.
- Runbook commands give libpq tools Supabase's session-pooler URL with `?sslmode=require`, never the transaction pooler and never the IPv6-only direct host. They name which URL each command uses, and keep passwords out of shell history.

**Never:** No change to tables or migrations, no new setting or HTTP route, no gating on `APP_ENV`. No export or dump in the repo. 10.6's deletion is out of scope.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Happy path | 2 recorded testers with codes | file with 2 entries sorted by code, plus `testers_left`; exit 0; counts on stdout | N/A |
| No code | record whose address isn't in `tester_codes` | skipped (no code) | N/A |
| Test account | `is_test` user, with or without a code | skipped (test) | N/A |
| Returning tester | account re-created with the same address | one entry, same code, new record | N/A |
| Empty | no records | `"testers": []` and `testers_left`; exit 0 | N/A |
| Stdout | `-` | `json.loads(stdout)` succeeds; counts on stderr | N/A |
| Switch off | `PLAYTEST_RECORDS=false` | exit 1, `SWITCH_OFF`, no file | N/A |
| File exists | target exists | exit 1, file unchanged | `FILE_EXISTS` |
| DB error | unreachable or refused | exit 1, no file | `READ_ERROR` |
| Bad row | a row fails `Record` validation | exit 1, no file | fixed line |
| Write fails | `OSError` while writing | exit 1, partial file removed | `WRITE_ERROR` |

</frozen-after-approval>

## Code Map

- `backend/app/features/playtest/cli.py`: `configure` (L40) and `run` (L48). Copy `load_codes`' engine pattern (`create_null_pool_engine`, `engine.begin()`, `dispose` in `finally`, `asyncio.run`). Its `DATABASE_ERROR` text says "refused the change", which is wrong for a read, so add new constants.
- `backend/app/features/playtest/records.py`: `Record` (L82) and `PlaythroughEntry` (L64). Read rows the way L209-217 do.
- `backend/app/features/playtest/models.py`: `TesterCode` (L25), `PlaytestRecord` (L34), `PlaytestCounter` (L57). `backend/app/shared/persistence/models/users.py`: `User.email` (stored normalized, unique) and `User.is_test` (L27).
- `backend/app/shared/api/logging.py`: the JSON handler writes to **stdout** (L62), and `cli.main` configures it before every slice command (`backend/app/cli.py:634`). `FIELDS` (L13) includes `code`.
- `backend/app/cli.py` `render_fixture` (L501): the JSON style (`indent=2, sort_keys=True, ensure_ascii=False`, `\n`).
- `backend/tests/test_playtest_cli.py` L25-63: the `cli_env` and `tester_codes` fixtures and `add_user`. Copy its switch-off, DB-error and logs tests (L235, L267/281, L296). `testers_left` is shared by the session, so compare before and after, as `test_playtest_records.py:8-10` does.
- `backend/app/settings.py` `normalize_database_url` (L30): accepts `sslmode` or `ssl`, nothing else.
- `docs/playtest/runbook.md` (Norwegian): "Ops med `railway run`" (L133) and "Reserveløsning for databasen" (L147-160). `.railway/railway.ts` has no Postgres service yet.
- Unchanged: `kernel_order.txt`, import-linter contracts.

## Tasks & Acceptance

**Execution:**
- [x] `backend/tests/conftest.py` (or `tests/helpers.py`): move `cli_env`, `tester_codes` and `add_user` there from `test_playtest_cli.py`.
- [x] `backend/app/features/playtest/export.py`: query, validation, entries and rendering, as functions the CLI calls.
- [x] `backend/app/features/playtest/cli.py`: the `export` subcommand, its constants (`FILE_EXISTS`, `READ_ERROR`, `WRITE_ERROR`, invalid row), and the docstring.
- [x] `backend/tests/test_playtest_export.py`: every matrix row; exported keys equal the `Record` fields minus the two working fields; exported + skipped = total; privacy (no email, nickname or account id in output or stderr, no code in logs).
- [x] `docs/playtest/runbook.md`:
  - **"Eksport etter playtesten":** the command on Supabase and on the fallback (public URL), the file name `playtest-export-<date>.json`, that it stays local, and that it is deleted in 10.6.
  - **The fallback**, each step a command or a named dashboard action:
    - stop and start `backend`
    - a ready-made Postgres `service(...)` snippet for `railway.ts`
    - `pg_dump` and `pg_restore` through `docker run --rm postgres:17`, with flags that don't fail on `CREATE SCHEMA public`
    - a `psql` count of `users`, `playthroughs`, `action_log`, `playtest_records`, `tester_codes`, `playtest_counters` and `alembic_version` on both databases
    - the new `DATABASE_URL` form
    - "no switch without a dump", the dump kept outside the checkout (`chmod 600`) and deleted in 10.6, and recording the deviation in the delivery report
  - Rehearse the dump and restore locally (compose Postgres → `postgres:17`) and write the expected output down.
- [x] `.gitignore`: `playtest-export*.json`, `*.dump`, `koder*.csv`.
- [x] `.docs/planning-artifacts/epics.md`: an "As built" note on Story 10.2.

**Acceptance Criteria:**
- Given the records of a playtest, when a team member runs the export with `railway run` (or with the public-URL override on the fallback), then the file holds codes and metric fields only, and the terminal shows counts only.
- Given the runbook, when the team follows the fallback, then every step has a checked command or a named dashboard action, the restore was rehearsed locally, and `DATABASE_URL` changes only after all the row counts match.

## Implementation Notes

- `cli_env` and `tester_codes` moved to `tests/conftest.py`, `add_user` to `tests/helpers.py` (it now returns the user id and takes a nickname).
- With `-`, every root log handler that writes to stdout is pointed at stderr while the command runs, and back afterwards. That keeps the JSON log line off stdout without importing `app.shared.api.logging` into the slice.
- The log line carries the counts in its message (`playtest records exported: %d exported, …`) as well as in `extra`, because `FIELDS` doesn't write `exported`/`skipped_*`. No `code` is ever passed.
- The document goes to stdout as UTF-8 bytes (`sys.stdout.buffer`), so a Windows console encoding can't break `ensure_ascii=False`.
- Every row read is validated, including rows that are then skipped, so a corrupt record anywhere stops the export.
- Runbook Postgres snippet: the Railway IaC SDK (3.20.3) models a database as `database(name, "postgres", {image, defaultMountPath, region, volume})`, not `service(...)`. `database()` owns the volume, and the `postgres()` helper pins `postgres-ssl:18`, while AD-14 says 17. The snippet was type-checked with `tsc` and evaluated with the SDK; `railway config plan` couldn't run here.
- Rehearsal (2026-12-09): compose Postgres → a fresh `postgres:17`, both through `host.docker.internal` with `sslmode=disable`, using the runbook's commands as written. Counts matched, including `sessions`, `reset_links` and `auth_attempts`, which were added after review (alembic at `0006`). The chained count step refuses an empty or failed run. Without `--clean --if-exists`, `pg_restore` stops with `schema "public" already exists`, which confirms the flags are needed.
- Not checked: `railway run` with the `DATABASE_URL` override, `railway config plan`/`apply` with the snippet, the dashboard actions (Remove, TCP Proxy, `${{postgres.DATABASE_URL}}`, Deploy) and `railway ssh` with `-`. The runbook marks each one **Ikke sjekket** and says which check would confirm it. It doesn't offer the `railway ssh` path yet.
- `read_snapshot` selects `Record.model_fields` by name and `_record` reads the same names, so a `Record` field with no column fails loudly. The export file is created with mode `0o600`.

## Spec Change Log

## Review Triage Log

Review 1 (2026-12-09): blind hunter, edge-case hunter and verification-gap reviewer.

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | `read_snapshot`/`_record` use five fixed columns, so a new top-level `Record` field would export as its default and the keys test would still pass (VG, ECH, BH) | medium | patch | `model_dump` emits every defaulted field, so the keys test can't see a column the select leaves out. Fix: select and map by `Record.model_fields`. |
| 2 | `-` mode failure paths are untested (stdout write error, stdout empty on failure, log handlers restored) (VG, BH) | low | defer | The `-` path is marked unchecked and not offered in the runbook. Add the tests when it is enabled. |
| 3 | `Export.read` is a sum of the counters, so it can't show a dropped row (BH) | false | reject | `build` puts every row into exactly one counter, and the test compares the counts with `count(*)` from the database. |
| 4 | A missing `playtest_counters` row is exported as `testers_left: 0` (BH, ECH) | low | reject | The migration creates the row, and nothing deletes it before 10.6. Unlikely, and the fix adds a branch and a failure line. |
| 5 | The export file is created with the umask (0644) (BH) | low | patch | A direct correction to the `open` call, in line with the dump's `chmod 600`. |
| 6 | `HELP` still describes only the tester list (BH) | low | patch | `cli.py` `HELP`; a direct correction. |
| 7 | The spine (AD-14) wasn't updated: `railway ssh`, `service`, image-tag check (BH) | false (tag check: low) | reject (tag check: patch) | The spine allows "`railway ssh` … or the database's public URL", and the runbook uses the public URL, so it doesn't contradict it. "Postgres service" is generic wording. The spine's "image tag checked when switching" had no runbook step, so one is added. |
| 8 | The runbook marks only `railway ssh` as unchecked, though the `railway run` override, `config plan`/`apply` with `database(...)` and the dashboard actions weren't checked either (BH) | medium | patch | The spec's notes list them as not checked, but the runbook presents them as checked. |
| 9 | The rehearsal had 0 records and codes and didn't touch Supabase; Supabase objects in `public` could stop `--exit-on-error` (BH) | maybe-false (medium if true) | defer | Settled by a `pg_dump --schema-only --schema=public` of the real Supabase project, restored into an empty `postgres:17`. |
| 10 | The row count leaves out `sessions`, `reset_links` and `auth_attempts` (BH) | low | patch | Nine tables in the models, seven counted. Adding three SQL lines is direct. |
| 11 | Nothing re-checks that `backend` is still stopped between `config apply` and the dump (BH) | low | patch | One added check line in the runbook. |
| 12 | Status fields disagree (spec in-review, sprint-status in-progress) (BH) | false | reject | The workflow moves sprint-status at presentation, and the story is set to done in the story PR. |
| 13 | A Ctrl-C mid-write leaves a partial file; a stdout failure leaves partial JSON; stdout None/closed gives a traceback (BH, ECH) | low | reject | The write is one in-memory string and takes milliseconds. `-` isn't offered yet, and the CLI always has stdout. Unlikely, and each fix adds handling. |
| 14 | Codes sort as strings (`T10` before `T2`) (BH) | false | reject | The spec asks for entries sorted by code, for a deterministic file; the order carries no meaning for the analysis. |
| 15 | `PlaythroughEntry` drops unknown JSONB keys silently (ECH) | low | reject | Only reachable from a checkout older than the deploy, and the runbook says to run from the deployed commit. |
| 16 | `radtall`: two failures that match print "radtallene er like" (ECH) | medium | patch | The script doesn't check exit codes, and two empty files diff equal. This is the gate for changing `DATABASE_URL`. |
| 17 | A failed `pg_dump` leaves an empty `$DUMP` (ECH) | low | reject | "dump ok" doesn't print and the runbook says to stop. Restoring an empty file fails anyway. |
| 18 | `test_a_refused_read_prints_one_fixed_line` doesn't fail inside the real read path (BH) | low | reject | The unreachable-database test goes through `_read_snapshot` itself. |

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache`: clean.
- `cd backend && APP_ENV=ci DATABASE_URL=… uv run pytest`: all pass, including `test_playtest_export.py` and `test_playtest_cli.py`.

**Manual checks:**
- The local dump/restore rehearsal from the runbook: the row counts match.
