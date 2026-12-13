---
title: 'Fiks: one list of room picture keys (#288), month 60 lists only what it accepts (#505), the PR template''s clear-game-data line (#336) and the daily check''s sign-up (#92 part 1)'
type: 'bugfix'
created: '2026-12-13'
status: 'done'
route: 'dispatch'
baseline_commit: 'fb2addb5f7a0cb9139c31e8551b57bff022270e7'
review_loop_iteration: 0
context: []
warnings: ['multiple-goals', 'oversized']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

Four issues on one branch (`fiks/issue-pakke-a`), no story of its own. The caller set the package, so the multiple-goals and size gates are kept as one (unattended run).

**Problem:** (#288, retro H4) A room state's `picture` isn't checked against the keys the scene draws (`PICTURES`, `frontend/src/shared/ui/Scene/Scene.tsx:88`): a typo passes `content check`, and the scene draws nothing while the alt names the belonging. The spine's Slices rule says nothing about the map living in `shared/ui/Scene`, not `features/belongings`. (#505) In month 60 `no_effect_actions` (`shared/engine/view.py:850-851`, from `kernel.next_month_actions`) lists `borrow_car` and `ask_hours`, which the backend refuses there with `invalid_option`. (#336, B4, code part) The PR template's clear-game-data line (`.github/pull_request_template.md:29`) covers only a removed or changed id, and still says the command «kommer i Story 2.2». (#92 part 1, A8) The daily check never checks that the playtest refuses an unlisted sign-up, so PLAYTEST_RECORDS could be off unnoticed.

**Approach:** (#288) One list, `RoomPicture` (a `Literal`) with `ROOM_PICTURES` in `content_model.py`, typed on both `RoomState.picture` (the content check refuses any other key) and `RoomLayerView.picture` (so the OpenAPI enum reaches `schema.d.ts`); `PICTURES` stays in `shared/ui/Scene` as `Record<RoomPicture, …>`, so tsc refuses a missing or extra key, and a Scene test asserts the keys equal the API type. The spine's Slices rule says where the map lives and why. (#505) `add_action` takes `refused_in_last_month`; `borrow_car` and `ask_hours` set it; the view's month-60 list leaves those out. (#336) The template line also names reordered or removed options, changed effects and new state shape, and drops «kommer i Story 2.2». (#92) The daily check signs up a fresh address on a reserved domain and requires `403 sign_up_closed`; if sign-up succeeds, it deletes that user and fails.

IDs: FR-34, FR-58 (content check), FR-49 (month 60), FR-50 (tester-only sign-up), NFR-11 (daily check); AD-7, AD-13, AD-14, AD-15, AD-16, AD-18, AD-21; UX-DR6, UX-DR7. Retro items H4, B4, A8.

## Boundaries & Constraints

**Always:** v1 and test-v1 still pass `content check` (every picture they use is in the list); the refusal codes and the order of `borrow_car`'s and `ask_hours`' refusals are unchanged; the daily check prints no address, password or cookie; regenerate `openapi.json` and `schema.d.ts` with their commands, never by hand; update `ci-siste.json` to what a fresh dump gives (only `no_effect_actions` changes).

**Never:** change a picture key's value, a room state, or anything else in `content/library/`; move `PICTURES` into `features/belongings`; change which actions are refused in month 60; #92's other spike items or #336's decision part (what happens to game data during the playtest); the e2e suite run locally; the full backend suite.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Known picture | R-002 `picture: moped` | loads as before | — |
| Typo'd picture | R-002 `picture: moped_red` | one schema error on `picture` naming the allowed keys | library doesn't load |
| Month 60 list | active life, month 60 | `no_effect_actions` has every next-month action except `ask_hours` and `borrow_car` | — |
| Month 59 / 61 | not month 60 | `no_effect_actions` empty | — |
| Sign-up closed | playtest, unlisted address | step passes on `403` with `code` `sign_up_closed` | — |
| Sign-up open | PLAYTEST_RECORDS off: `204` | the user just made is deleted with its password, step fails | issue opened as for any failure |
| Other answer | e.g. `429`, `500` | step fails, prints only the status | — |

</frozen-after-approval>

## Code Map

- `backend/app/shared/engine/content_model.py:1545-1575` `RoomState` (`picture: Name`); pattern `GoalThreshold` + `GOAL_THRESHOLDS = get_args(...)` right below.
- `backend/app/features/belongings/engine/view.py:53` `RoomLayerView.picture: str`; `:172` builds it from `state.picture`.
- `frontend/src/shared/ui/Scene/Scene.tsx:87-96` `PICTURES`, `:113-117` `roomStyle`; `Scene.test.tsx:200-240` the picture table (incl. unknown `phone_gold` → nothing). Other TS literals with `picture:`: `HjemStatus.test.tsx:500,537`, `ResultView.test.tsx:46`, `e2e/room.spec.ts:11` (own `Layer` type, leave).
- `backend/tests/content_fixtures.py:361-380` `room_state` uses `"picture": state` (states `owned`, `whole`, `cracked`, `used` aren't keys) — map state to a real key.
- `backend/tests/test_content_loader.py:1435-1442` fingerprint test sets `moped_red` — use a real key; add the typo test there.
- `backend/app/shared/tests/test_content_model.py:908` `{"picture": "Phone"}` → message changes.
- `openapi.json` / `frontend/src/shared/api/schema.d.ts` -- regenerate: `APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode uv run python -m app.cli openapi --output ../openapi.json` (no DB needed), then `npm run api:types`.
- `backend/app/shared/engine/kernel.py:177-190` `ActionRegistration`, `:545-548` `next_month_actions`, `:550-560` `order_lines`, `:730-757` `add_action`.
- `backend/app/shared/engine/view.py:850-851` month-60 list.
- `backend/app/features/belongings/contrib.py:100`, `backend/app/features/work/contrib.py:184` -- the two registrations.
- `backend/tests/kernel_order.txt:32,34` golden lines; `app/shared/tests/test_month_loop.py:411-427` kernel unit test; `tests/test_crisis_check.py:180` whole-kernel month-60 test.
- `frontend/src/shared/test/fixtures/views/ci-siste.json:678-688`.
- `.github/pull_request_template.md:29`; `backend/app/cli.py:308` `clear-game-data`.
- `.github/workflows/daily-check.yml`; sign-up `POST /api/account` body `email,password,nickname,stay_logged_in` (`account/api.py:73`), `DELETE /api/account` `{password}`; envelope `{code, fields, state}`; nickname 2-16 letters, password ≥ 8.
- Docs: spine Slices rule (`ARCHITECTURE-SPINE.md:347`), Actions row (`:359`), Monitoring row (`:397`); PRD FR-49 as-built bullet (`prd.md:629`); PRD addendum «Room state schema»; `docs/playtest/runbook.md:111`; `deferred-work.md` entries at `:200`, `:208`, `:613`; `sprint-status.yaml` A8, B4.

## Tasks & Acceptance

**Execution:**
- [x] `content_model.py` -- `RoomPicture` Literal, `ROOM_PICTURES`; `RoomState.picture: RoomPicture` -- #288.
- [x] `belongings/engine/view.py` -- `RoomLayerView.picture: RoomPicture` -- #288.
- [x] `openapi.json`, `schema.d.ts` -- regenerate.
- [x] `Scene.tsx` -- `PICTURES: Record<RoomPicture, …>` with `none` and `phone` drawing nothing; comment; export what the test needs -- #288.
- [x] `Scene.test.tsx` -- `expectTypeOf` keys vs `RoomPicture`; keep the unknown-key test with a cast -- #288.
- [x] Backend tests -- typo'd picture refused (loader), model message, fixtures with real keys -- #288.
- [x] `kernel.py`, `view.py`, two `contrib.py` -- `refused_in_last_month`; `kernel_order.txt` -- #505.
- [x] `test_month_loop.py`, `test_crisis_check.py` -- unit and whole-kernel month-60 lists -- #505.
- [x] `ci-siste.json` -- drop `ask_hours`, `borrow_car` -- #505.
- [x] `.github/pull_request_template.md` -- the widened line -- #336.
- [x] `.github/workflows/daily-check.yml` -- the sign-up step; header comment -- #92.
- [x] Spine, PRD, addendum, runbook, deferred-work, sprint-status -- as-built notes.

**Acceptance Criteria:**
- Given a room state with a picture not in `ROOM_PICTURES`, when `content check` runs, then it fails on that file's `picture`.
- Given `PICTURES` with a key missing or added, when `npm run typecheck` runs, then it fails.
- Given an active life in month 60, when the view is built, then `no_effect_actions` contains `take_job` and not `borrow_car` or `ask_hours`.

## Implementation Notes

- `ci-siste.json` was edited by hand (the dump needs the database): only `ask_hours` and `borrow_car` leave `no_effect_actions`, which is what the dump gives with the new list.
- `HjemStatus.test.tsx`, `ResultView.test.tsx` and one `Scene.test.tsx` room take `as const` or `SceneRoom` on their literal pictures, since `picture` is now the enum.
- `content_fixtures.room_state` maps the state name to a real key (`owned` → `moped`, `whole` → `phone`, `cracked` → `phone_cracked`, `used` → `phone_used`, else `none`).
- The kernel's order line also gets ` refused_in_last_month`; the spine's kernel-order sentence names it.
- The Scene test title says «issue 288», since the lint rule `no-colour-literals` reads `#288` as a hex colour.
- A8 and B4 in `sprint-status.yaml` move to `in-progress` with a comment: R8 (the spike) and B4's decision part are left.
- `tests/test_openapi.py` needs the database and wasn't run; a fresh `app.cli openapi` matches the committed file byte for byte, and `npm run api:check` passes.

## Spec Change Log

## Review Triage Log

### 2026-12-13 — Review pass (Blind Hunter, Edge Case Hunter, Verification Gap)
- verdicts: 16 entries (20 findings, duplicates across layers folded) — high 0, medium 1, low 13, false 2, maybe-false 0; 10 patched, 6 rejected, 0 deferred
- findings:
  - `[medium]` `[patch]` (Blind) a failing sign-up step skips the Caddy and Railway-log steps, so a second problem the same day goes unseen — the sign-up step and the three after it get `if: ${{ !cancelled() }}`, so a failed login doesn't hide them either.
  - `[low]` `[patch]` (Blind, Edge) on `204` a failed DELETE leaves a random `example.invalid` user nobody can find — the step prints what to do (turn PLAYTEST_RECORDS on, delete the leftover user by hand); runbook says the same.
  - `[low]` `[patch]` (Blind) the runbook doesn't say how to answer a red sign-up step — same patch as above.
  - `[low]` `[patch]` (Blind) nothing pins that the check's body (`@example.invalid`, nickname `Sjekk`, 32-hex password) passes validation — a unit test in `account/tests/test_validation.py` (no database).
  - `[low]` `[reject]` (Blind, Edge) the flag isn't tied to the handlers' behaviour — each flagged refusal has its own month-60 test (`test_car.py`, the 6.6 `ask_hours` tests); a generic harness would need a valid state per action to show an unflagged one isn't refused, a large addition for an unlikely drift. The golden `kernel_order.txt` shows every flag.
  - `[low]` `[reject]` (Blind, Edge) `refused_in_last_month=True` with `starts_next_month=False` is accepted silently — inert and unlikely; a new builder guard is more than a direct correction.
  - `[low]` `[patch]` (Blind) the docs say «month 60» while `ask_hours` is refused from month 59 — kernel comment, spine row and PRD note say so.
  - `[low]` `[patch]` (Verification gap other, Edge) `answer_work_offer` and `end_extra_shifts` are refused in every reachable month 60 (nothing open), so the PRD's «the other next-month actions are still accepted» overclaims — the docs now say the flag marks a refusal because of the month alone, and the others are accepted when something is open (in month 60 no work offer or extra shifts can be). Not flagged: their refusal isn't a month rule.
  - `[low]` `[patch]` (Blind) the template's «ny form» clause asks for a clear where AD-5 wants an upgrade step — the clause now says «som ingen oppgraderingssteg (AD-5) tar seg av».
  - `[low]` `[patch]` (Blind) PRD NFR-11 doesn't name the sign-up check — as-built sub-note.
  - `[low]` `[patch]` (Blind) the addendum's picture row is another hand-kept list — it now names `ROOM_PICTURES` as the source.
  - `[low]` `[patch]` (Blind) `PICTURES` exported as a mutable object — typed `Readonly<…>`.
  - `[low]` `[reject]` (Blind) `_STATE_PICTURES` ignores the layer (a licence state would get `none`) — no fixture builds a licence state with `room_state`, and the picture there only feeds the fingerprint.
  - `[low]` `[reject]` (Blind) `Scene.test.tsx` repeats the key list as literals — that's the test's pin of the API side; tsc already ties `PICTURES` to the type.
  - `[false]` `[reject]` (Blind) `ci-siste.json` edited by hand, unverified — `tests/test_seed.py::test_the_committed_view_fixtures_equal_a_fresh_dump` runs in CI against a fresh dump.
  - `[false]` `[reject]` (Blind) the spec is left out of the diff, its logs empty — by design (the spec is the claims file, given to the edge-case layer only); the logs are written here.
- Matrix audit: rows 1-4 covered by `content check` on v1/test-v1, `test_a_typod_picture_is_one_error_naming_the_keys_the_scene_draws`, `test_month_60s_next_month_actions_have_no_effect` and `test_month_60_leaves_out_an_action_its_handler_refuses_there`. Rows 5-7 (the daily check) run only against the playtest; checked by `bash -n`, a YAML parse, the request shapes against `SignUpRequest`/`DeleteAccountRequest`, and the new validation test.

## Design Notes

**Why a `Literal` through the API, not a JSON file both sides read.** The backend list then reaches the frontend through the generated types, which CI already keeps fresh (`api:check`, `test_openapi.py`), and tsc compares the map with it on every build. A shared file would make the backend read `frontend/` or the frontend read `backend/`, which no other code does. Adding a picture key becomes an API change, which is right: the frontend must learn to draw it.

**Why a registration flag for #505.** The refusal lives in the slice's handler; the kernel can't see it without running it. A flag next to `starts_next_month` keeps the declaration where the action is registered, shows in `kernel_order.txt`, and the whole-kernel test plays a real month 60. `next_month_actions` keeps its meaning (the effect starts next month); the view uses the new `last_month_no_effect_actions`.

**Why a fresh address that the check deletes if it gets in.** A fixed address would be a user after one bad run and give `409` after. A reserved domain (`example.invalid`) is never on the tester list and can't receive mail. If sign-up is open, deleting the user the check just made keeps the testers' metrics clean; the step still fails.

## Verification

**Commands:**
- `cd backend; uv run pytest app/shared/tests/test_content_model.py app/shared/tests/test_month_loop.py tests/test_content_loader.py tests/test_content_check.py tests/test_crisis_check.py tests/test_openapi.py tests/test_kernel_order.py -q` -- expected: pass (tests that need a database are left to CI).
- `cd backend; uv run ruff check; uv run ruff format --check; uv run python -m app.cli content check` -- expected: clean, content check as before.
- `cd frontend; npm run typecheck; npx vitest run --project unit src/shared/ui/Scene src/app/(start)/hjem src/shared/ui/ResultView; npm run api:check; npx eslint src/shared/ui/Scene` -- expected: pass.
- `actionlint .github/workflows/daily-check.yml` if available, else a YAML parse and `bash -n` on the step's script.

## Auto Run Result

Status: done

**Summary.** (#288) One list of picture keys, `RoomPicture`/`ROOM_PICTURES` in `content_model.py`: the content check refuses any other key, and the OpenAPI enum makes `PICTURES` in `shared/ui/Scene` a `Record<RoomPicture, …>` that tsc checks; the spine says why the map stays there. (#505) `refused_in_last_month` on `borrow_car` and `ask_hours`; month 60's `no_effect_actions` leaves them out. (#336) The PR template's clear-game-data line covers reordered or removed options, changed effects and a state shape no upgrade step carries, without «kommer i Story 2.2». (#92 part 1) The daily check requires `403 sign_up_closed` for a fresh unlisted address, deletes the user and fails if sign-up is open, and its later checks run after a failure.

**Review.** 16 entries (20 findings): 10 patched (1 medium, 9 low), 6 rejected, 0 deferred. Follow-up review recommended: false.

**Verification.** Backend: 617 passed on the targeted files (one loader test needs the database, left to CI), 106 passed after the patches, `ruff` clean, `content check` 0 schema errors / 0 failed gates / 12 warnings as before. Frontend: `tsc` 0 errors, `api:check` clean, Vitest 155 passed on Scene, ResultView and hjem (the implementer ran the whole unit project: 1097 passed). Workflow: YAML parses, `bash -n` clean. `test_openapi.py` and `test_seed.py` need the database: CI.

**Residual risks.** The sign-up step hasn't run against the real playtest; `ci-siste.json` is a hand edit that CI's `test_seed.py` confirms; #92's spike (R8) and #336's decision part remain.
