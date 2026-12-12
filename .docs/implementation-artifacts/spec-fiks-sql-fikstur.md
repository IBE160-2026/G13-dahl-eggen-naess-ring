---
title: 'Fiks: the sql fixture reuses one event loop and one connection per test session (#477)'
type: 'bugfix'
created: '2026-12-12'
status: 'done'
baseline_revision: 'ad6d3c54b9341fddf467a1ff8947cc068849867a'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** The full backend suite against a local Postgres on Windows gives 1-3 random failures with `OSError: [WinError 10055]` (no buffer space for a socket), each passing alone (#477). The `sql` fixture in `backend/tests/conftest.py` runs every call with `asyncio.run` and a new `NullPool` engine: each call makes a new event loop (on Windows a socket pair over loopback for the loop's self-pipe) and a new TCP connection to Postgres. Both are closed at once and sit in `TIME_WAIT`, so thousands of calls per run use up short-lived ports and socket buffers. CI on Linux never showed it.

**Approach:** One `asyncio.Runner` and one engine with a single pooled connection per test session (one per xdist worker process), shared by every `sql` call. Each call is still its own transaction, so the tests stay isolated. Added after verification (Spec Change Log): the seed (`seed_users` in `app/cli.py`, run about 20 times by `test_seed.py`) plays each life on one connection instead of one per action; each action keeps its own transaction.

## Boundaries & Constraints

**Always:** `sql("...", x=1)` keeps its signature and behaviour: one statement, its own transaction, committed (or rolled back on error) before it returns, rows returned. It still works from a thread other than the main one (the tests that call it inside a patched `verify_password`, run in the app's worker thread). The engine is disposed and the loop closed at session end. Linux/CI behaviour is unchanged.

**Never:** Change app code beyond the seed's connection per life (and the type of `create_sessionmaker`'s argument it needs); change `kernel.py`, content, `manifest.yaml` or tuning numbers. Weaken or skip a test. Touch the per-test `asyncio.run` and own-engine sites in single tests (they run once per test, and the concurrency tests need their own connections). Set the global event loop from the fixture (it would leak into pytest-asyncio's loops).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Many calls in a run | full suite, `-n 4`, Windows | no WinError 10055; far fewer sockets in `TIME_WAIT` | none |
| Statement fails | `sql` with an SQL error | the error is raised as before; the transaction rolls back; the next call works | pooled connection reset on return |
| Called from the app's worker thread | patched `verify_password` calling `sql` while the main thread waits on a request | runs on the shared loop; no overlap with another call | a lock serialises calls from different threads |

</intent-contract>

## Code Map

Every path is relative to the git worktree `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe\.claude\worktrees\fiks-sql-fikstur` (branch `fiks/sql-fikstur`); edit and run only there. No commits: the orchestrator commits. Local Postgres: `APP_ENV=ci DATABASE_URL=postgresql://lifemode:********@127.0.0.1:55432/lifemode_fiks477` (the password is the user name; the base database exists). The implementer runs only `tests/test_sql_fixture.py` and the five thread tests below; the orchestrator runs the full suite.

- `backend/tests/conftest.py:197-214` -- `_run_sql` and the `sql` fixture (function scope): `asyncio.run` + `create_null_pool_engine` per call. The fix site.
- `backend/tests/conftest.py:100-109` -- `database_url` (session scope, one database per xdist worker): the new session fixture depends on it.
- `backend/app/shared/persistence/db.py:18-30` -- `create_app_engine(url, pool_size)`: pool, no overflow, `pool_pre_ping`, `hide_parameters`. Reused with `pool_size=1`.
- Threads: `tests/test_change_password.py:378,396`, `tests/test_delete_account.py:366`, `tests/test_login.py:161,213` call `sql` inside a patched function run in the app's worker thread.
- Other sites checked (`grep asyncio.run|create_null_pool_engine tests/`): `database_url` and `test_seed.py`'s module database run once per session or module; the rest run once per test, mostly concurrency tests that need their own connections. The app and `TestClient` make one engine and one loop per test, which the app's isolation needs. None runs per call in a loop like `sql`. `test_sign_up.py:368` runs `asyncio.run` once per sign-up request in that one test.
- `backend/app/cli.py` `seed_users` (call of `_play_seed`) -- a `NullPool` engine and `create_sessionmaker(engine)`, so each action of a life opened and closed its own TCP connection; `test_seed.py` alone (one process) left up to 2913 sockets in `TIME_WAIT` and once failed with WinError 10055. AD-14 («CLI commands use `NullPool`») still holds: the engine stays `NullPool`, the run holds at most the lock connection and one life's connection.
- `backend/app/shared/persistence/db.py` `create_sessionmaker` -- takes an `AsyncEngine` or an `AsyncConnection`; a session bound to a connection that has no transaction begins and commits its own (checked: three sessions, one pid, three txids, a failed one rolled back and the connection still usable).
- `pyproject.toml` -- `pytest-asyncio` in auto mode with function-scoped loops: the runner must not set the global loop (`loop_factory=asyncio.new_event_loop`).

## Tasks & Acceptance

**Execution:**
- `backend/tests/conftest.py` -- add a session-scoped fixture holding an `asyncio.Runner(loop_factory=asyncio.new_event_loop)` and a `create_app_engine(database_url, pool_size=1)` engine, disposed in the runner at teardown; `sql` runs each call with `runner.run(...)` under a `threading.Lock`; `_run_sql` takes the engine instead of the URL -- the fix.
- `backend/tests/test_sql_fixture.py` (new) -- two tests of the fixture itself: a failing statement (`SELECT 1/0`) raises and the next call returns its rows; two threads calling `sql` at once (each `SELECT pg_sleep(0.05), :n`) both get their own result -- the matrix rows «Statement fails» and «Called from the app's worker thread», which no existing test covers directly.
- `backend/app/cli.py`, `backend/app/shared/persistence/db.py` -- `seed_users` opens one connection per life (`async with engine.connect()`) and gives `_play_seed` a sessionmaker bound to it; `create_sessionmaker` accepts a connection -- the seed's share of the sockets (added after verification).

**Acceptance Criteria:**
- Given the full backend suite with `-n 4` against local Postgres on Windows, when it runs twice after the fix, then no test fails with WinError 10055.
- Given the same suite, when it runs, then every test passes as before the fix, apart from failures unrelated to sockets, which are named.

## Spec Change Log

### 2026-12-12 — Scope widened after verification (seed connection per life)
- **Trigger:** the first full run after the `sql` fix (`after1`) still had one WinError 10055, inside a seed run (`slutt-ikke-naadd: the run stopped: OSError [WinError 10055]`), and a second `test_seed.py` test failed because the first left that user unfinished in the module database. `test_seed.py` alone in one process then failed once with WinError 10055 while making an event loop's socket pair, and a sampled rerun peaked at 2913 sockets in `TIME_WAIT` to Postgres: `seed_users` opened one connection per action.
- **Amended:** Approach, Never, Code Map and Tasks: the seed plays each life on one connection; `create_sessionmaker` accepts a connection. The «Never change app code» line now excepts exactly this. Chosen over a pooled engine for the seed, which would bend AD-14 («CLI commands use `NullPool`»), and over one connection for the whole run, which would let one dropped connection stop every later life of the run (#509 replays a life cut short by such an error on the next run).
- **Known-bad state avoided:** a fix that leaves the issue's failure in the suite.
- **KEEP:** the `sql` fixture's runner, pool of one, lock and its three tests.

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 21 findings — high 0, medium 3, low 12, false 6, maybe-false 0
- findings:
  - `[low]` `[reject]` (intent) R1/R2/R3 readings: the diff fixes the fixture; the whole-suite outcome rests on the full runs outside the diff — settled by the runs in Verification, which also led to the seed change (Spec Change Log).
  - `[medium]` `[patch]` (intent) The test docstring claims one pooled connection per process, but no test checks it — same root as the verification-gap finding; patched there.
  - `[low]` `[patch]` (intent) Spec's «no state carries over» holds only for rolled-back state; committed session state (`SET`, session advisory locks, temp tables) would stay on the shared connection — no test does this through `sql` (grep); patched the `sql` docstring to say so, Design Notes corrected.
  - `[low]` `[reject]` (intent) The thread case is tested with bare threads, not at the five real call sites — those run in the full suite (all passed in `final1`/`final2`).
  - `[false]` `[reject]` (intent) R2's wider scope is left out — the full runs found the seed as a second source, now fixed; the remaining per-test app engine is needed for isolation, and the final runs show no 10055.
  - `[false]` `[reject]` (intent) Spec untracked, no log yet — written and committed at finalisation, as the run's rules say.
  - `[medium]` `[patch]` (verification-gap) Nothing tests that `sql` reuses one connection: reverting to a loop and engine per call keeps both tests green — patched: `test_calls_share_one_connection_but_each_has_its_own_transaction` (same `pg_backend_pid()` for two calls and a call from a thread, different `txid_current()`).
  - `[low]` `[reject]` (edge) Cross-thread deadlock: a main-thread `sql` blocked on a row lock while the app's worker thread waits on the fixture lock — no test calls `sql` from the main thread while a request is in flight (`TestClient` blocks the main thread outside `sql`); a timeout adds a branch for a case nobody meets.
  - `[low]` `[reject]` (edge) Teardown hangs if a thread is stuck in `sql` — same unreached case as above; the thread test now uses daemon threads and asserts they ended.
  - `[false]` `[reject]` (edge) asyncpg `InvalidCachedStatementError` after DDL on the kept connection — the only DDL in tests is migrations before the session and `test_schema.py`'s new probe tables, which no `sql` statement had cached.
  - `[low]` `[patch]` (edge) The thread test's threads outliving `join(timeout=10)` give a misleading failure and keep the worker alive — patched: `daemon=True` and `assert not any(thread.is_alive() ...)` before the result asserts.
  - `[false]` `[reject]` (edge) Ctrl-C leaves the pooled connection checked out, so later calls wait 30 s — `Runner.run` cancels the task on `KeyboardInterrupt`, the `async with engine.begin()` exits and returns the connection, and the session ends anyway.
  - `[low]` `[patch]` (edge, claim) «no state carries over between calls» — same as the session-state finding above; docstring patched.
  - `[low]` `[patch]` (blind) Session state leaks between tests — same root as the session-state finding; docstring patched.
  - `[medium]` `[patch]` (blind) Neither test checks the fix — same as the verification-gap finding; patched there (the txid check covers «one transaction per call»).
  - `[low]` `[patch]` (blind) Thread test can hang the run — same as the edge finding; patched.
  - `[low]` `[reject]` (blind) The lock can deadlock — same as the edge finding; rejected for the same reason.
  - `[low]` `[reject]` (blind) `create_app_engine` brings `pool_pre_ping` (one `SELECT 1` per call) and a 30 s pool timeout — kept on purpose: pre-ping replaces a connection Postgres closed; the cost is one local round trip, and the full suite got faster (`final1` 289 s against 317-413 s before).
  - `[false]` `[reject]` (blind) No before/after evidence, and other sources may remain — the four full runs and two seed-only runs in Verification are the evidence; they found the seed, now fixed.
  - `[low]` `[patch]` (blind) The `sql` docstring doesn't say the connection is shared — patched with the session-state sentence. The `conftest.py` module docstring is left as is (it describes the databases, which didn't change).
  - `[false]` `[reject]` (blind) `run` after `close()` gives asyncio's «Runner is closed» — only a thread outliving the session could call it, and the thread test now asserts its threads ended; no test leaves one.

### 2026-12-12 — Review pass (`/code-review high`, PR #512)
- verdicts: 2 findings — high 0, medium 2, low 0, false 0, maybe-false 0
- findings:
  - `[medium]` `[patch]` `backend/app/cli.py:560`: `_play_seed`'s `finally` deleted the run's session through the sessionmaker bound to the life's one connection, so a broken connection could make the delete fail, replace the real error and leave the session row. Checked: with a backend ended by `pg_terminate_backend` the old code still reported the right error and deleted the session (SQLAlchemy invalidates the connection on a detected disconnect and reconnects on next use), so the harm needs a delete that fails for another reason; the fix holds either way. Patched: `_play_seed` takes the engine, plays the actions on one connection of its own, and makes and deletes the session on fresh connections (`_delete_run_session`); when the life stopped with an error, a failed delete is suppressed and the run's error is raised. Tests: `test_a_life_whose_connection_breaks_reports_that_error_and_deletes_its_session` (the backend ended on the 3rd action: one «the run stopped» line naming «terminating connection», no session row, user unfinished, the next run finishes it) and `test_a_failed_session_delete_does_not_hide_the_error_that_stopped_the_life` (fails if the suppression is removed).
  - `[medium]` `[patch]` `backend/tests/conftest.py:220`: one non-reentrant lock and one connection: the test's `sql` waiting on a row lock a request holds, while the request's worker thread calls `sql`, waited forever, where the old fixture had a connection per call. Patched: a call that finds the shared connection busy (`lock.acquire(blocking=False)` fails) runs on a loop and `NullPool` connection of its own, as before, so calls never wait for each other. Test: `test_a_call_while_another_waits_on_a_lock_runs_at_once` (the test's call waits on an advisory lock; the worker thread's `sql` must run before the holder lets go); with a blocking lock it fails after 10 s instead of hanging.

## Design Notes

Choices: (a) a session-scoped runner and engine per process -- chosen; under xdist each worker is a process, so it is one per worker, with its own database already. (b) Keep `asyncio.run` but use one engine -- impossible, an asyncpg connection is bound to the loop it was made on. (c) Keep a loop per call with a `NullPool` engine -- what we have; still one TCP connection and one socket pair per call. A pool of one connection removes the per-call TCP connection as well as the per-call loop. `pool_pre_ping` (from `create_app_engine`) checks the kept connection before each call, so a connection Postgres closed meanwhile is replaced. Pool reset on return rolls back anything left uncommitted; committed session state (a plain `SET`, a session advisory lock, a temp table) would stay on the shared connection, so the `sql` docstring forbids it, and no test does it today (grep). The seed's connection per life: a session bound to a connection with no transaction begins and commits its own, so every action still commits on its own; a connection dropped mid-life fails only that life (it stays unfinished and the next run plays it again, #509), and the next life gets a new connection.

## Verification

**Commands:**
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:********@127.0.0.1:55432/lifemode_fiks477 uv run pytest -n 4 --dist load --ignore=tests/test_month_p90.py` -- twice before and twice after; count `WinError 10055`. `test_month_p90.py` is left out as in README and CI (a timing gate, run alone).
- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run lint-imports --no-cache` -- expected: clean.

**Runs (2026-12-12, Windows 11, Postgres in Docker on 127.0.0.1:55432, scratch base database `lifemode_fiks477`; peak = sockets in `TIME_WAIT`, sampled every 5 s):**

| Run | Code | Result | WinError 10055 | Peak `TIME_WAIT` (to Postgres) |
|---|---|---|---|---|
| before1 | `main` | 1 failed, 3902 passed, 24 errors, 317 s | 4 occurrences, 25 tests (22 are `test_seed.py` errors from one failed module fixture) | about 4700 (2300), sampled by hand |
| before2 | `main` | 3925 passed, 1 error, 410 s | 1 (`tester_codes` fixture, `conftest.py:212`) | 4848 (2626) |
| after1 | `sql` fixture only | 2 failed, 3926 passed, 530 s | 1 (inside a seed run; the 2nd failure follows from it) | 2607 (2341) |
| seed-before | `test_seed.py` alone, `sql` fix | 30 passed (an earlier run: 1 failed with 10055) | 0 (1) | 2913 (to Postgres) |
| seed-after | `test_seed.py` alone, both fixes | 30 passed, 131 s | 0 | 1432 (to Postgres) |
| final1 | both fixes | 3929 passed, 289 s | 0 | 1220 (623) |
| final2 | both fixes | 3929 passed, 289 s | 0 | 1222 (623) |

Where the 10055s were raised before: `conftest.py:212` (`asyncio.run` making a loop's socket pair) 3 times, `conftest.py:200` (connect in `_run_sql`) once, a seed run once. `ruff check`, `ruff format --check` and `lint-imports --no-cache` (5 contracts kept): clean.

## Auto Run Result

Status: done

**Change:** the `sql` fixture shares one `asyncio.Runner` and one engine with a pool of one connection per test process (per xdist worker), under a lock for calls from the app's worker thread; every call is still its own transaction. The seed (`seed_users`) plays each life on one connection instead of one per action. Together they cut the sockets left in `TIME_WAIT` by a full `-n 4` run from about 4800 to about 1200, and two full runs had no WinError 10055 (four before had 5).

**Files:**
- `backend/tests/conftest.py` -- `_SqlSession` (runner, engine, lock; a call that finds the connection busy runs on its own loop and connection) and the session fixture `sql_session`; `sql` uses it; docstring says the connection is shared.
- `backend/tests/test_sql_fixture.py` (new) -- a failing statement and the next call; two threads at once; one connection but one transaction per call; a call while another waits on a lock.
- `backend/tests/test_seed.py` -- a life whose connection breaks; a failed session delete keeps the run's error.
- `backend/app/cli.py` -- `_play_seed` takes the engine, plays a life's actions on one connection, and makes and deletes the run's session on fresh ones; a failed delete never hides the error that stopped the life.
- `backend/app/shared/persistence/db.py` -- `create_sessionmaker` accepts an `AsyncConnection` too.

**Review:** 21 findings (medium 3, low 12, false 6). Patched: no test checked the reuse (medium, 3 rows), the thread test could hang (low), the shared-connection docstring (low). Deferred: none. Rejected: the rest, each with its reason in the Review Triage Log (lock deadlock and teardown hang not reachable from today's tests, DDL cache, Ctrl-C, pre-ping cost, closed-runner message, process items, readings).

**Follow-up review recommended:** false. One root cause at medium was patched (the three medium rows are one entry), and its test now runs; the seed change was added after review and is covered by `test_seed.py` (30 passed, and in both final runs).

**Residual risks:** the seed change wasn't seen by the review layers (it came from verification); `test_seed.py` covers it, including a run cut short by an error. Each test still builds its own app with its own engine and `TestClient` loop, which the tests' isolation needs; it leaves about 1200 sockets in `TIME_WAIT` at peak. Other sessions on the same machine add their own sockets (about 1850 in `TIME_WAIT` from other processes were seen once with no test running), so a busy machine can still meet the limit.

**Follow-up (2026-12-12, `/code-review high` on PR #512):** two medium findings patched, see the last Review Triage Log entry. `pytest -n 4 tests/test_seed.py tests/test_sql_fixture.py tests/test_login.py tests/test_change_password.py tests/test_delete_account.py`: 117 passed. `ruff check`, `ruff format --check`, `lint-imports --no-cache` (5 contracts kept): clean. The full suite wasn't run again: the busy-connection path runs only when two `sql` calls overlap, and the seed still uses one connection per life.
