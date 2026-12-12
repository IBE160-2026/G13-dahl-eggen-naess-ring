---
title: 'Fiks #485: the action type in the access line, so the NFR-9 p90 can be read from real traffic'
type: 'feature'
created: '2026-12-12'
status: 'done'
baseline_revision: '1d1eecf7ea471023df1e18d78e1aefb29fe85124'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/.docs/planning-artifacts/architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md'
warnings: []
deferred:
  - summary: >-
      Section F does not check that `railway logs --since ... --json` returned the whole window.
    evidence: |-
      Unverified (maybe-false, medium if true). If the Railway CLI caps the lines it returns or retention is shorter than the window, a truncated file would skew the p90 silently. Settle it by checking the CLI's line limit and retention against a real playtest log, or by adding a step that the first `ts` in the file is at or before the window start.
    location: >-
      frontend/e2e/manual-checks.md section F, step 2
    severity: medium (unverified)
---

<intent-contract>

## Intent

No story: issue #485, deferred from the review of Story 10.4 part 1. IDs: NFR-9 (the month p90, spine Performance row), NFR-3 (nothing personal in logs), AD-12/AD-13 (the access middleware), the spine's Logging and Observability rows.

**Problem:** The access line of `POST /api/game/actions` holds method, path, status and `duration_ms`, but not which action the request was. The month p90 (server time per month process and save, at most 300 ms) can therefore only be measured with one test user playing alone in an agreed window (`frontend/e2e/manual-checks.md` section F), never from the playtest traffic.

**Approach:** The game action route puts the validated action's `type` (a closed set of literals from the kernel's action union) and, when the pipeline answered, whether it was a replay, on the request state. The access middleware copies both into its one access line as `action` and `replayed`; the JSON formatter allows the two names. Section F then filters `action == "continue"`, `status == 200`, `replayed == false` from any window of the log.

## Boundaries & Constraints

**Always:** One access line per request, as now. `action` is only the validated `type` literal, never the amount, option, ids or any other body field. The fields appear only on lines where the route set them; every other line is unchanged. Update the spine's Logging/Observability/Performance rows and section F in the same branch.

**Never:** No email, password, nickname, token, cookie, client address, query string or `user_id` added to the access line (NFR-3). No second log line per request, no timing inside `persistence/game.py`, no change to `kernel.py`, the action models or generated files. No change to the CI gate `test_month_p90.py`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Month | `POST /api/game/actions` with a valid `continue` | access line has `action: "continue"`, `replayed: false`, status 200 | none |
| Replay | the same body (same `request_id`) again | `action: "continue"`, `replayed: true`, status 200 | none |
| Refusal | valid body the pipeline refuses (e.g. wrong month) | `action` set, no `replayed`, status 409/422 | the envelope as now |
| Malformed | body fails validation | no `action`, no `replayed`, status 422 | as now |
| Other route | `GET /api/game`, `/api/health` | no `action`, no `replayed` | none |

</intent-contract>

## Code Map

- `backend/app/shared/api/middleware.py` -- `AccessMiddleware.__call__`, the `finally` block (~l.80) writes the access line; `scope["state"]` already carries `request_id`. Add `action`/`replayed` from `scope["state"]` when present. Docstring lists the fields.
- `backend/app/shared/api/game.py` -- `post_action` (~l.157): body validated by `request_adapter.validate_json`; `body.action.type` is a `Literal` on every action model; `answer.result` is `{"result_id", "replayed"}` (`persistence/game.py` `GameAnswer`, `_replayed_result`). Starlette's `request.state` writes into `scope["state"]`, the same dict the middleware holds.
- `backend/app/shared/api/logging.py` -- `FIELDS` whitelist; add `action`, `replayed`.
- `backend/tests/test_api_errors.py` -- `access_records` helper and `test_access_line_has_no_query_and_no_client_address`; extend to assert no `action` on a non-game line.
- `backend/tests/helpers.py` -- `sign_up`, `start_body`, `avatar_body`, `gift_body`, `continue_body` for playing to a `continue` over HTTP (pattern in `test_month_p90.py::_play`).
- `frontend/e2e/manual-checks.md` -- section F, the p90 procedure to rewrite.
- `.docs/planning-artifacts/architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md` -- Logging (l.390), Observability (l.391), Performance (l.398) rows.

## Tasks & Acceptance

**Execution:**
- `backend/app/shared/api/game.py` -- set `request.state.action = body.action.type` after validation; set `request.state.replayed` from `answer.result` after `run_game_request` -- the route knows the type and replay, the middleware doesn't parse bodies.
- `backend/app/shared/api/middleware.py` -- add `action`/`replayed` to the access line's `extra` when present in `scope["state"]`; update the docstring -- one line per request stays.
- `backend/app/shared/api/logging.py` -- add `action`, `replayed` to `FIELDS` -- otherwise the formatter drops them.
- `backend/tests/test_access_line_action.py` -- new: play to the first `continue`, assert the formatted access line has `action: "continue"`, `replayed: false`; repeat it, assert `replayed: true`; a refused action keeps `action` without `replayed`; a malformed body and `GET /api/game` have neither; no email/nickname/`user_id` in any line.
- `frontend/e2e/manual-checks.md` -- rewrite section F: read `railway logs --json` for any window, keep `app.access` lines with `action` `continue`, status 200 and `replayed` false; nearest-rank p90; no idle window or Network-panel pairing needed.
- `ARCHITECTURE-SPINE.md` -- Observability row names `action`/`replayed` on the game action's access line; Performance row says the p90 is read from those lines; cite #485.
- `.docs/implementation-artifacts/spec-10-4-*.md` -- no edit (history); the deferred entry is closed by this branch's PR.

**Acceptance Criteria:**
- Given a logged-in player with an active life, when they send a `continue`, then exactly one `app.access` record is written and its JSON line carries `action: "continue"` and `replayed: false` and nothing else new.
- Given the rewritten section F, when a reader follows it on a log containing other players' traffic, then the p90 can be computed without an idle window.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 20 findings — high 0, medium 3, low 11, false 5, maybe-false 1
- findings:
  - (edge-case) `[medium]` `[patch]` Section F has no minimum sample count; a p90 from a few continues would be recorded — step 4 now requires at least 20 qualifying lines, else widen `--since` or play more months.
  - (edge-case) `[low]` `[patch]` `duration_ms` is the whole request's server time, not only process+save — spine Performance and Logging rows now call it an upper bound on process+save, the same number the CI gate reads.
  - (verification-gap, other) `[medium]` `[patch]` Adding `action` to the global `FIELDS` made the `app.game` "game action applied" line start writing `action` next to `user_id` — removed the dead `action` extra from that line (`persistence/game.py`), so it logs what it logged before; the test now asserts only the `app.access` record carries `action`.
  - (intent) `[low]` `[patch]` Measurement surface is the whole request, not process+save — same root as the edge-case finding above; same patch.
  - (intent) `[low]` `[reject]` NFR-9 in the PRD is "Automated tests", the 300 ms p90 is labelled NFR-9 in epics/manual-checks — pre-existing labelling, not caused by this change.
  - (intent) `[low]` `[reject]` The test reads caplog through `JsonFormatter`, not Railway's output — the formatter is the one `main.py` installs (`test_logging.py`); Railway's JSON wrapper can't be tested in CI.
  - (intent) `[low]` `[reject]` Only `continue` is tested — the route copies `body.action.type` for every member of the union; one type proves the copy. Not worth more test surface.
  - (intent) `[false]` `[reject]` Session token not checked in the test — the change adds only a `Literal` and a bool to the line; no code path can put a cookie there.
  - (intent) `[low]` `[reject]` `docs/playtest/spike-results.md` row 1 doesn't point to the filter — the row is a spike result slot read "from the logged server time", still true; section F is the procedure.
  - (intent) `[false]` `[reject]` Spec untracked — it is committed with the change at finalize.
  - (blind) `[medium]` `[patch]` Same as the verification-gap finding (game action applied line) — same patch.
  - (blind) `[low]` `[patch]` Section F said no line carries `user_id`, false for the dump as a whole — now "no access line", and the file note says the dump holds other lines with `user_id`s.
  - (blind) `[low]` `[patch]` `epics.md` Story 10.4 part 2 still said "one test user playing alone" — updated to the new filter (CLAUDE.md: update the story in the same branch). `spec-10-4` is left as history; its deferred item is closed by this branch's PR.
  - (blind) `[low]` `[patch]` Spine notes named only #485 — now "changed for Story 10.4, #485". Commits keep the `Fiks:` prefix set for this issue round.
  - (blind) `[low]` `[patch]` Measurement is a superset of process+save — same patch as the edge-case finding.
  - (blind) `[low]` `[reject]` Only `continue` tested — same as the intent finding.
  - (blind) `[false]` `[reject]` No 500 case — behaviour matches the spec (`action` set, no `replayed`), and an unhandled 500 line is covered by `test_api_errors.py::test_unhandled_exception_is_internal_error`; the fields add no branch there.
  - (blind) `[false]` `[reject]` Malformed case doesn't prove `action` is set only after the whole body validates — `game.py` sets it on the line after `validate_json` returns; any validation error raises first.
  - (blind) `[maybe-false]` `[defer]` `railway logs` may cap lines or retention may not cover the window — deferred (frontmatter), medium if true.
  - (blind) `[false]` `[reject]` Nothing checks `action` is the bare type string — the test asserts `month["action"] == "continue"`, which a dict can't equal; `body.action.type` is a `Literal` on every action model.


## Design Notes

Choice (no human asked): the action type in the access line, not a separate timer around apply and save in `persistence/game.py`. The spine's Performance row already takes the p90 from the logged server time, and the CI gate reads `duration_ms` from the same access record, so the playtest and CI measure the same thing; a second timer would add a second number to reconcile. `replayed` is included because a client retry of a `continue` is answered from the action log without running the month, and counting it would pull the p90 down.

## Verification

**Commands:**
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:********@127.0.0.1:55926/lifemode uv run pytest tests/test_access_line_action.py tests/test_api_errors.py tests/test_logging.py tests/test_month_p90.py` -- expected: all pass
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports` -- expected: clean

## Auto Run Result

Status: done

**Summary.** `POST /api/game/actions` now writes `action` (the validated action's `type` literal) and, once the pipeline answered, `replayed` on its one access line. The route sets both on `request.state`; the access middleware copies them when present; `FIELDS` allows the two names. Section F of `frontend/e2e/manual-checks.md` reads the month p90 from any window of the log: `app.access` lines with `action` `continue`, status 200, `replayed` false, at least 20 of them. The spine's Logging, Observability and Performance rows and Story 10.4 in `epics.md` say the same.

**Files changed.**
- `backend/app/shared/api/game.py` -- sets `request.state.action` after validation and `request.state.replayed` from the result.
- `backend/app/shared/api/middleware.py` -- copies `action`/`replayed` into the access line when set; docstring.
- `backend/app/shared/api/logging.py` -- `action`, `replayed` in `FIELDS`.
- `backend/app/shared/persistence/game.py` -- the "game action applied" line drops its dead `action` extra, so it logs what it did before.
- `backend/tests/test_access_line_action.py` -- new: month, replay, refusal, malformed body, other route, only the access record has `action`, no email/nickname/password/`user_id`.
- `backend/tests/test_api_errors.py` -- the health access line has no `action`/`replayed`.
- `frontend/e2e/manual-checks.md` -- section F rewritten.
- `ARCHITECTURE-SPINE.md` -- Logging, Observability, Performance rows.
- `.docs/planning-artifacts/epics.md` -- Story 10.4 part 2 sentence on the server time.

**Review.** 20 findings: 6 entries patched (2 medium, 4 low), 1 deferred (maybe-false, medium if true: `railway logs` truncation), 10 rejected (5 false, 5 low; reasons in the triage log). Follow-up review recommended: `true` (two medium entries patched on a first pass). Unverified risk: the patched `persistence/game.py` log line and the new section F steps 4-5 have not had a fresh review.

**Verification.** `pytest tests/test_access_line_action.py tests/test_api_errors.py tests/test_logging.py tests/test_month_p90.py tests/test_replay.py`: 33 passed. The implementer also ran `tests/game_api`, `test_openapi.py` and `test_refusals.py` before the review patches: all passed. `ruff check`, `ruff format --check`, `lint-imports` (5 kept): clean. Prettier on `manual-checks.md`: clean.

**Residual risks.** `request.state` and the middleware share `scope["state"]`; proven under TestClient, not yet under uvicorn on Railway (if it failed, the fields would be missing, not wrong). Section F assumes Railway's `--json` output keeps our JSON fields at the top level, as the old procedure did.
