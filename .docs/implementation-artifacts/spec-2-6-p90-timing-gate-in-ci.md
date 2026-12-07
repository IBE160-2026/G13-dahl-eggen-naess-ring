---
title: 'Story 2.6, part 3: CI fails when the month p90 is above the bound'
type: 'feature'
created: '2026-12-06'
status: 'done'
route: 'dispatch'
baseline_commit: 'd7582ae3d2b6fc5319391a00ff7c45785b4ee0e0'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Story 2.6's last open criterion (`epics.md`, #261) says: «CI times month process and save over a seeded run and fails when the p90 is above the bound in config, which sits below NFR-9's 300 ms». The 300 ms budget itself is in the PRD addendum («Responsiveness») and in the spine's Performance row, and the spine calls the CI test «a regression bound with headroom». Nothing in CI times the month today, so a slow `continue` would only show up in the playtest (Story 10.4).

**Approach:** One backend test plays a whole life with a fixed seed over HTTP against Postgres, using the play library:
- start, the first look and the first gift option;
- then 60 `continue`s, choosing the first open option in active months.

It reads each `continue`'s `duration_ms` from its `app.access` log record (the server time the playtest reads too), takes the p90 and fails when it is above `Settings.month_p90_bound_ms`. CI runs the test as its own named step.

**Decisions (SE, 2026-12-06):**
- The bound's default is 200 ms. That leaves 100 ms of headroom under 300 ms, and is about three times today's local time per request.
- The test plays the play library. AD-7 in the spine and the `conftest.py` docstring get the timing gate as a fourth step allowed to load it. The reason: the month must be timed over the real library, which grows in Epic 8. The test asserts timing only, never content outcomes.

## Boundaries & Constraints

**Always:**
- Measure the server's logged `duration_ms`, not time around `client.post`.
- Sample only the 60 `continue` requests. Clear `caplog` right before each `continue`, then take its single new `app.access` record.
- Both the response and the record must have status 200.
- The p90 is the nearest rank (the 54th of 60 sorted values).
- A failure names the p90, the bound, the max and the slowest month.
- The setting allows 1–299 only.

**Never:**
- No change to the engine, the pipeline, the API, the middleware or the content.
- No new dependency.
- No timing inside the engine (AD-1).
- No retries or warm-up runs that hide a slow month.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Fast enough | The seeded run, p90 ≤ bound | Passes; prints the p90, the bound and the max | N/A |
| Too slow | Durations with p90 > bound | Fails | The message gives the p90, the bound, the max and the slowest month |
| Bound misconfigured | `MONTH_P90_BOUND_MS=300` or `0` | Settings refuse to load | pydantic validation error |
| Missing or extra record | A `continue` with 0 or 2+ new access records, or not 200 | Fails | It names the month and what it found |

</frozen-after-approval>

## Code Map

- `backend/app/settings.py:66-133` -- `Settings`. Add `month_p90_bound_ms: int = Field(default=200, ge=1, le=299)`, with a comment that it is the CI regression bound (spine Performance) and that the app never reads it.
- `.env.example` -- `test_settings.py:203` requires every field to be listed. Add `MONTH_P90_BOUND_MS=200` with a comment in the style of its neighbours.
- `backend/tests/conftest.py`:
  - `:31-62` `SETTINGS_ENV`: add `MONTH_P90_BOUND_MS`, so `clean_env` clears it.
  - `:1-9`: the docstring says no test reads the play library (AD-7). Name the timing gate as the exception.
- `backend/app/main.py:55-59` -- `create_app(kernel, settings)` loads the play library itself when `content` is None. Build the test's own app and `TestClient` that way, with the `settings` fixture (the `database_url` it holds).
- `backend/app/shared/api/middleware.py:81-91` -- one `app.access` «request» record per request, with `path`, `status` and `duration_ms`. It is logged in `finally`, before TestClient returns. Read it; do not change it.
- `backend/tests/test_api_errors.py:24-25,48` -- `access_records(caplog)` and `caplog.set_level(logging.INFO)`. Reuse the pattern locally.
- `backend/tests/helpers.py` -- `sign_up`, `start_body`, `avatar_body`, `gift_body`, `event_body`, `continue_body`.
- `backend/tests/test_game_api.py:1193-1212` -- the `_play_to` loop: in an event month, answer with the first option that isn't locked, then continue. Copy the loop; do not import between test modules.
- `backend/tests/test_replay.py:31,45` (`SEED`, `_next_action`) -- `SEED = 20_261_206` and the first look and first gift option. Define the same constant locally.
- Seed: `monkeypatch.setattr("app.shared.persistence.game.secrets", SimpleNamespace(randbits=lambda bits: SEED))` before the start. This is the only randomness that reaches the draws. Only `game.py`'s own `secrets` name is swapped, so the global module stays untouched for every other caller (review pass 2, row 16; the first version patched `secrets.randbits` globally).
- `.docs/planning-artifacts/architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md:144` -- AD-7's «only CI steps that load a play library». Add the timing gate, with a dated reason.
- `.github/workflows/ci.yml:78-97` -- add the step «Month p90 bound (NFR-9)»: `uv run pytest tests/test_month_p90.py -s`. Add its `--ignore` to «Other tests on Postgres 17».

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/settings.py`, `.env.example`, `backend/tests/conftest.py` -- the setting, its env line and its `SETTINGS_ENV` entry -- the bound in config.
- [x] `backend/tests/test_settings.py` -- the default is 200; 300 and 0 are refused -- matrix row 3.
- [x] `backend/tests/test_month_p90.py` -- two parts:
  - the seeded run;
  - small functions tested with made-up data:
    - `p90(durations)`;
    - `check_bound(samples, bound)` over `(month, duration_ms)` pairs: a fast list passes, a slow list fails with the message;
    - `pick_record(records, month)`: it takes the one new 200 access record and fails, naming the month, on 0, 2+ or a non-200 record -- matrix rows 1, 2 and 4.
- [x] `.github/workflows/ci.yml` -- the step and the `--ignore` -- a red run names the bound.
- [x] `ARCHITECTURE-SPINE.md` (AD-7) and the `conftest.py` docstring -- the fourth exception -- the human's decision.
- [x] `README.md` -- one Norwegian line: the step, and that `MONTH_P90_BOUND_MS` can be raised on a slow machine -- NFR-9 runs from the README.
- [x] `.docs/implementation-artifacts/deferred-work.md`, `.docs/implementation-artifacts/epic-2-context.md` -- part 3 resolved, and all three parts of 2.6 built -- the last part. (The workflow's last step sets `sprint-status.yaml` to `review`.)

**Acceptance Criteria:**
- Given the play library and the fixed seed, when the test plays 60 months, then it has 60 `continue` samples, all 200, and their p90 is at or below the bound.
- Given durations whose p90 is above the bound, when `check_bound` runs, then it fails with the p90, the bound, the max and the slowest month.
- Given the backend CI job, when it runs, then «Month p90 bound (NFR-9)» is its own step with `-s`, and «Other tests» skips that file.

## Implementation Notes

## Spec Change Log

## Review Triage Log

Pass 1 (2026-12-07): Blind Hunter (BH), Edge Case Hunter (EC), Verification Gap (VG). VG found no gaps.

| # | Layer | Finding | Verdict | Evidence | Route |
|---|-------|---------|---------|----------|-------|
| 1 | BH | The gate runs before «Other tests», so a timing failure on a slow runner skips the rest of the job and hides whether the code is correct | medium | GitHub stops a job at the first failed step; the gate is the step most likely to fail by chance | patch |
| 2 | BH | `.env.example` says to raise the bound, but pytest never reads `.env` | low | `Settings.model_config` has no `env_file`; the value must come from the shell, as the README line shows | patch |
| 3 | EC, BH | The play loop has no cap: a `continue` that returns 200 without moving the month spins until the job timeout, and an early end only fails on the month-list assert | low | `while state["status"] == "active"` with no limit; direct fix: stop after `MONTHS` continues or when the month doesn't rise, with a named message | patch |
| 4 | EC, BH | An event with every option locked raises a bare `StopIteration`, with no month or event | low | Unlikely (the content check's open-option gate, FR-48), but the fix is direct: `next(..., None)` and a named failure | patch |
| 5 | BH | `pick_record` doesn't check that the record is the `continue`'s own (`path`) | low | `caplog.clear()` leaves one request in the window, but a direct check of `path == ACTIONS` proves it; add a wrong-path case to its test | patch |
| 6 | BH | The README doesn't say a plain local `uv run pytest` includes the gate, or how to skip it | low | The `--ignore` exists only in CI; one sentence fixes it | patch |
| 7 | BH | The `p90` docstring describes only the 60-sample case | low | It takes any length; the rule is the `ceil(0.9 n)`-th smallest | patch |
| 8 | EC | `pending == "crisis_step"` isn't handled, so `continue` would be refused | low | Unreachable today: nothing produces `crisis_step` before Epic 7; when it does, the assert already names the month and the refusal text | rejected |
| 9 | BH | With `-s`, the app's JSON log lines bury the p90 line; write it to `$GITHUB_STEP_SUMMARY` | low | The line is printed last and readable; the summary is a new feature beyond the spec | rejected |
| 10 | BH | No recorded measurement behind 200 ms | low | The fix edits this spec; the PR states the measured p90 (local 54.8–58.1 ms) | rejected |
| 11 | BH | A failure names only the slowest month, not all slow months | low | An enhancement; the p90, max and slowest month are what the spec asks for | rejected |

Pass 2 (2026-12-07): the whole-story review of Story 2.6 (bmad-review: adversarial, edge-case-hunter, verification-gap; session log `.logs/sarahnaess/961-2026-12-07-10-43-46-review-story-2-6.md`, findings in #264). Five findings on this part.

| # | Layer | Finding | Verdict | Evidence | Route |
|---|-------|---------|---------|----------|-------|
| 12 | adversarial | `month_p90_bound_ms` has `le=299` in the app's `Settings`, so `MONTH_P90_BOUND_MS=400` stops the backend and every test fails | low | Real, but the frozen intent puts the bound in config with 1–299 (Always, matrix row 3), and pydantic's error names the field. Moving it to the test module would renegotiate frozen lines. Fix within the spec: README and `.env.example` say 299 is the ceiling and what a higher value does | patch (docs) |
| 13 | adversarial | The p90 is the 54th of 60, so a slowdown in six months or fewer (December's months 12–60, or month 60) never moves it | medium | `check_bound` now also fails when the slowest month is above NFR-9's 300 ms (`BUDGET_MS`). CI's max is 16.9 ms and local max 94.8 ms, so the budget has room. Two new tests: one month at 301 ms fails with a p90 of 20 ms; one at 300 ms passes | patch |
| 14 | edge-case | The run never checks that the costly path ran: if selection broke and every month were quiet, the gate would pass more easily | low | `_play` counts the months with `pending == "event"`, and the test asserts at least one | patch |
| 15 | edge-case | The 60th `continue` can return 200 with the life still `active` | low | `_play` fails, naming month 60 and the status, unless the life is `completed` after it | patch |
| 16 | adversarial | The seed patch replaces `secrets.randbits` on the global module, so every caller gets the constant during the test | low | Now swaps only `game.py`'s `secrets` name with a namespace; the Code Map line is updated | patch |

Each new check fails when the code it guards is removed (the budget check, the event counter, and the completed check run against `active`).

## Verification

**Commands:**
- `cd backend; APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode uv run pytest tests/test_month_p90.py tests/test_settings.py -s` -- expected: passes and prints the p90, the bound and the max.
- `cd backend; uv run ruff check; uv run ruff format --check; uv run lint-imports --no-cache` -- expected: clean.

**Manual checks:**
- The printed p90 locally, and in the CI step's log once the PR runs.
