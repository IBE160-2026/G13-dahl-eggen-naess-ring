---
title: 'Story 2.9: Log in as a seeded test player'
type: 'feature'
created: '2026-12-07'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '37aba2bc0dcdf2eac26d4d37791be5c43768ec1c'
context:
  - '{project-root}/.docs/implementation-artifacts/epic-2-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** An examiner has to play from month 1 to see the game mid-life. The Vitest fixtures (`envelopes.ts`) are written by hand, so they can drift into states the engine can't produce (AD-20). Story 2.9 cites NFR-6, AD-4, AD-7, AD-14, AD-20 and AD-21, and no FR or UX-DR.

**Approach:** Add `cli seed [--if-empty]`. It makes named users by scripted play from month 1 through the one pipeline, never by writing state, in two sets:
- **CI set:** stored choices on `config/test-v1` + a new `library/test-v1`, with exact targets.
- **Examiner set:** a rule ("first free option") on the newest library, with target ranges.

The local entrypoint seeds an empty database. `cli dump-view-fixtures` writes the CI users' player views to `frontend/src/shared/test/fixtures/views/`. A pytest fails on stale fixtures, and `envelopes.ts` is rebuilt from them.

## Boundaries & Constraints

**Always:**
- **Pipeline only:** each action goes through `run_game_request` in its own transaction, as a request does. Start the session yourself: `create_session`, then delete it after the last action. One `action_log` row per action.
- **Start override:** only the start takes an override, `StartOverride(seed, library_version, playthrough_id)`, and only the CLI passes it. The config follows the library manifest. The `playthrough_id` is `uuid5(SEED_NAMESPACE, name)`, with a fixed namespace constant, so states and views are deterministic.
- **Environments:** seeding refuses outside `local`/`ci`, with exit 1 and a Norwegian message on stderr. `--if-empty` does nothing when `users` has any row.
- **Missing users:** without the flag, `seed` creates the users that are missing. A seeded user whose scenario starts a life but who has no playthrough counts as missing: the account is kept, and the life is played again. This is how users come back after `clear-game-data` (epics.md 2.1).
- **Targets:** after each user, the seed checks its targets: `month`, `age`, `status`, `pending` and `balance` (current-account kroner). They come from the user's state through a pure `seed_facts(state, view)`.
  - CI users must equal theirs. A miss makes the exit code 1.
  - For examiner users, a missed range or any error in the run (a refusal, a missing option) warns while the newest library is unfrozen, and fails once it is frozen (AD-7).
- **Fixtures:** dumped views use `start_versions=("test-v1", "test-v1")`, so the fixtures depend only on test content and the engine. They are JSON with `indent=2`, sorted keys, `ensure_ascii=False` and a trailing newline. Prettier ignores the folder. Files not belonging to a CI scenario are removed.
- **Users and README:** emails are `<name>@lifemode.test`, and every user's password is `testspiller`. CI users' nickname is `Mak`. The README lists each user, its state and its password.

**Decisions (2026-12-07):**
- **`library/test-v1` is unfrozen** (`frozen: false`), like `config/test-v1`. «Frozen» means content PRs don't touch it: only engine stories edit it, e.g. to add a required text key. The fingerprint freeze waits until the engine's text kinds settle. This deviates from the story and from AD-7/AD-14, so all three are updated in this branch.
- **The full spec is kept** (about 2,600 tokens), in one PR.

**Never:**
- No game-state write outside the pipeline. The seed path reads rows only to compute targets and to dump.
- No seeding in `playtest`.
- No examiner views in the fixtures: they would change with every content PR.
- No content PR edit to `library/test-v1`.
- No `secrets` or random in the override path.
- No app module imports from `tests/`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Empty local DB | entrypoint, `APP_ENV=local` | every scenario's user exists at its target | a failed seed is logged; Uvicorn still starts |
| DB has users | `seed --if-empty` | nothing created, prints why | exit 0 |
| Partly seeded, or game data cleared | `seed` | only missing users or lives made | exit 0 |
| Playtest | `seed`, `APP_ENV=playtest` | refused, nothing written | exit 1 |
| CI target missed | engine change moves a CI state | names user + field, expected vs got | exit 1 |
| Examiner range missed or run refused, library unfrozen | — | warning line | exit 0 |
| Stale fixtures | engine/view change | pytest names the file and the regen command | CI red |
| Dump before seed | CI user missing | names the user, asks to seed | exit 1 |

</frozen-after-approval>

## Code Map

- `backend/app/shared/persistence/game.py:159-273` -- `run_game_request`. Add `start_override: StartOverride | None = None` to the start branch: it replaces `secrets.randbits` (`:234`), `uuid4` (`:237`) and `versions` (the check at `:228` uses the override's library). An unknown library is a `ValueError`.
- `backend/app/shared/engine/kernel.py:206-260` -- next to `CliCommand`, add `SeedScenario(name, seed, actions: tuple[dict, ...], rule: Callable[[BaseModel], dict | None] | None, targets: dict, ranges: dict)`. `PlayerView` is a `create_model` type (`:667`), so the rule takes a `BaseModel`. Add `builder.add_seed_scenario`; a duplicate name is refused at `build()`. `order_lines()` (`:349`) gets one `seed_scenario <name> owner=…` line per scenario.
- `backend/app/features/life/seeds.py` (new) + `contrib.py`:
  - The Epic 2 scenarios.
  - `first_free_option(goal, until_month)`, written from the view alone: before the start it returns a start with `view.start.library_version`; then the first look, the first gift option, the first unlocked event option, and `continue` with `plan_version`; and None once `calendar.month == until_month`. `tests/test_replay.py` may import it in place of its own `_next_action`.
  - `continues(n)` builds the long stored lists.
  - `seed_facts`.
- `backend/app/cli.py` -- `seed` and `dump-view-fixtures` (composition root).
  - Each has a testable `async` core that takes `(settings, content, kernel)`. Tests pass the `_test` DB's settings.
  - Reuse `hash_password` and `create_session` (`shared/api/auth.py:61,137`), the User insert shape (`account/api.py:305-316`), `create_null_pool_engine`, `load_content(CONTENT_ROOT, …)` and `start_versions`.
  - Fill `request_id`, `playthrough_id`, `month` and `plan_version` from the current view, then validate with `TypeAdapter(kernel.game_request_type)`.
- `backend/entrypoint.sh` -- after `schema upgrade`, only when `APP_ENV=local`: `python -m app.cli seed --if-empty || echo …`. `tests/test_entrypoint.py:69` expects `[WAIT, UPGRADE, UVICORN]` today.
- `content/library/test-v1/` (new) -- a copy of `library/v1` (E-000–E-010, T-001–T-033, `lists.yaml`). The content check will then print 5 size-gate warnings for it; leave them (see Design Notes).
- `backend/tests/test_seed.py` (new):
  - Use the real `CONTENT_ROOT` (AD-7 allows the seed-state check) and the session test DB (`conftest.py:86`).
  - For the HTTP login, build the app on the real content, as `test_month_p90.py:141` does. The `client` fixture's `Tree` content has no `test-v1`.
  - Test the empty path of `--if-empty` in a database created just for it, with `_recreate_database` (`conftest.py:75`).
- `frontend/src/shared/test/fixtures/envelopes.ts`:
  - The views (`:10-380`) become imports of `views/*.json` cast to `PlayerView`. Keep the export names: 16 test files import them. `resolveJsonModule` is already on.
  - Mapping: `NONE_*` → `ci-ny`; `AVATAR_*` → `ci-start`; `SETUP_*` → `ci-gave`; `HUB_VIEW`/`RESULT_*` → `ci-resultat`; `QUIET_*` → `ci-stille`; `EVENT_VIEW`, `APRIL_EVENT_VIEW` → `ci-hendelse`; `EVENT_DONE_VIEW`, `APRIL_DONE_VIEW`, `EVENT_RESULT_*` → `ci-hendelse-valgt`; `LAST_MONTH_VIEW` → `ci-siste`; `COMPLETED_VIEW` → `ci-ferdig`.
  - `CALENDAR`, `HUB`, `EVENT_ID`, `EVENT_TITLE`, `RESULT_ID` and `EVENT_RESULT_ID` are read from those views.
  - A month-1 event is never drawn, so `EVENT_*` move to April. Tests that assert month-1 text or literal amounts read them from the fixture instead.
- `frontend/.prettierignore` -- add `src/shared/test/fixtures/views/`, next to `schema.d.ts`.
- `.github/workflows/ci.yml:91-98` -- before «Other tests», add the step «Seed states and view fixtures (AD-14, AD-20)» with `uv run pytest tests/test_seed.py`. Add `--ignore=tests/test_seed.py` to «Other tests».

## Tasks & Acceptance

**Execution:**
- [x] `content/library/test-v1/` -- copy `v1`; manifest `config: test-v1`, `frozen: false`, with a comment that content PRs never touch it -- CI users' starter set.
- [x] `game.py` + `tests/test_game_api.py` -- `StartOverride`. Add a test that a route can't reach it, and that the override pins the seed, the versions and the id.
- [x] `kernel.py`, `life/seeds.py`, `life/contrib.py`, `tests/kernel_order.txt` -- the registration, its golden lines and these scenarios.
  - **CI set:** `ci-ny` (no life), `ci-start` (avatar pending), `ci-gave` (gift pending), `ci-resultat` (month 1 result), `ci-stille` (quiet month), `ci-hendelse` (April event pending), `ci-hendelse-valgt` (after choosing), `ci-siste` (month 60), `ci-ferdig` (completed).
  - **Examiner set:** `midt-i-livet` (month 30 hub), `hendelse-venter` (an April event waiting), `siste-maned` (month 60), each with an age range and `balance ≥ 0`.
  - Pick the seed and the gift choice so that `ci-hendelse`'s April event has at least one locked option, with its «Mangler» text. If no seed on test-v1 gives one, the locked-option tests build that variant from the dumped view inside the test, and say why.
- [x] `cli.py` -- `seed`, `dump-view-fixtures [--output]` (default `<repo>/frontend/src/shared/test/fixtures/views/`) -- the docstring lists both.
- [x] `entrypoint.sh` + `tests/test_entrypoint.py` -- local runs `[WAIT, UPGRADE, SEED, UVICORN]`; a failing seed still reaches Uvicorn; `ci` and `playtest` don't seed.
- [x] `README.md` -- a Norwegian «Testspillere» table, plus the seed and regen commands, including `seed` after `clear-game-data`.
- [x] `tests/test_seed.py`:
  - CI targets equal; examiner ranges warn.
  - `--if-empty` in both cases; the partial re-run; a re-play after `clear-game-data`; the playtest refusal.
  - `action_log` rows equal the actions.
  - An HTTP login with `testspiller` shows the target month.
  - The dump equals the committed fixtures.
- [x] `frontend/.../fixtures/views/*.json`, `envelopes.ts`, `.prettierignore` + the affected tests -- Vitest on dumped views.
- [x] `ci.yml` -- the new step.
- [x] Sources:
  - the story (epics.md 2.9);
  - the spine's AD-4 (the triple override);
  - AD-14/AD-7 (test-v1 unfrozen, content PRs don't touch it);
  - AD-21 «seed scenarios» (the `rule` and the targets).

**Acceptance Criteria:**
- Given `docker compose up` on an empty volume, when I log in as `midt-i-livet@lifemode.test` / `testspiller`, then the hub shows month 30.
- Given `uv run pytest`, `ruff`, `lint-imports`, `npm run lint`, `format:check`, `typecheck` and `test`, when they run, then they pass.

## Implementation Notes

**After PR #270 merges:**
1. Merge `main` in.
2. Add 2.7's new texts and its `lists.yaml` change to `library/test-v1`.
3. Regenerate `openapi.json`/`schema.d.ts`.
4. Rerun `seed` + `dump-view-fixtures`.
5. Resolve `envelopes.ts` toward the dumped views.

## Spec Change Log

## Review Triage Log

Spec review, 2026-12-07 (subagent, before approval). 10 findings, 9 accepted into this version:
1. **high:** the reuse of `_next_action` from `tests/`. Fixed: the rule is written in `seeds.py`.
2. **high:** Prettier rejects `json.dumps`. Fixed: the folder is in `.prettierignore`.
3. **medium:** `test_entrypoint` was missing. Added.
4. **medium:** the HTTP login on `Tree` content. Fixed: it runs on the real content.
5. **medium:** `balance` isn't in the view. Fixed: `seed_facts` reads the state, and the Never rule is reworded.
6. **medium:** no fixture mapping, and month-1 events can't happen. A mapping and a lock requirement are added.
7. **medium:** no re-seed after `clear-game-data`. Fixed: a missing life counts as missing.
8. **low:** the test DB setup and examiner errors. Added.
9. **low:** `order_lines`, `BaseModel`, the namespace and the CI lines. Added.
10. **low:** the long lists and the size-gate noise. The `continues(n)` helper is added. The warnings are kept, see Design Notes.

Code review, 2026-12-07 (three subagent layers: blind, edge case, verification gap). The findings, with their verdicts and routes:

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | `test_seed.py` asserts examiner targets exactly and no `WARNING`, and logs in as `midt-i-livet` at month 30, so a content PR on `v1` turns CI red | medium | patch | `test_if_empty_…` loops over every scenario, and `seed_users` itself only warns on an examiner user while the library is unfrozen (AD-7). Fixed: CI users are exact, examiner users may warn, and the login uses `ci-siste`. |
| 2 | `seed_users` catches only `AppError`/`ValueError`/`LookupError`, so another rule or pipeline error aborts the whole seed | low | patch | The docstring and spec say any run error is a miss. The fix widens one `except`. Fixed. |
| 3 | The `seed`/`dump-view-fixtures` wrappers (`--if-empty`, exit code, `--output`) never run outside the playtest refusal | gap, pre-verified | patch | Only `main(["seed"])` under `APP_ENV=playtest` is tested. Fixed: `main()` tests for `--if-empty` and `--output`. |
| 4 | The README says to run `dump-view-fixtures` via `docker compose exec`, where `FIXTURES_DIR` points into the container | low | patch | The image has `/srv/backend/app/cli.py` and no repo mount. Fixed in the README. |
| 5 | The regen chain's `clear-game-data` deletes the developer's own local lives, unsaid | low | patch | The command-list comment says «sletter alle liv», but the regen paragraph doesn't. Fixed in the README. |
| 6 | AD-21's `SeedScenario` signature lacks `nickname`, says «from the current state», and the Order bullet doesn't name the `seed_scenario` lines | low | patch | The code has `nickname` and fills from the view. A direct doc fix. Fixed. |
| 7 | `epic-2-context.md` lost compiled 2.6/2.8 detail | low | reject | It is a derived cache that the planning session recompiled from the current sources. Those sources (PRD, spine, UX, epics, sprint status) still hold the detail and stay the authority. |
| 8 | A user that already exists is never re-checked, and `dump-view-fixtures` doesn't check targets | low | reject | A partial run already reports `FAILED`/exit 1. A stale local fixture fails CI's fresh-database staleness test. The fix would add guards for a case that is rarely met. |
| 9 | `--if-empty` skips for good after a partial first seed | low | reject | The spec defines `--if-empty` as «any row in `users`». The README gives `seed` for the missing users. |
| 10 | `first_free_option` takes the first unlocked option, not a zero-cost one | false | reject | The Code Map defines it as «the first unlocked event option». |
| 11 | `_play_seed` has no step limit | false | reject | The rule returns None at `until_month` or once the life isn't active, and an unhandled pending is refused by `continue`, which raises. Every path ends. |
| 12 | Concurrent seed processes, empty `candidate_libraries`, an out-of-range seed, a typo'd target or a bool in a range, active with no calendar | low/false | reject | No caller reaches these: one entrypoint per stack, the real content always has `v1`, and scenarios are code-reviewed constants. |
| 13 | `add_seed_scenario` doesn't refuse a CI scenario with no library, and `is_ci` is implicit | low | reject | A future misuse only, and the fix adds guards. `test_seeds.py` pins today's CI scenarios to `test-v1`. |
| 14 | `view_fixtures` hard-codes `("test-v1", "test-v1")` | false | reject | The spec's Fixtures rule requires exactly these versions. |
| 15 | The fixtures are cast `as PlayerView` via `unknown`, so tsc misses shape drift | false | reject | `schema.d.ts` and the fixtures come from the same engine, and `test_seed.py` fails on a stale fixture. JSON literal types can't satisfy the enum unions anyway. |
| 16 | `stage()` rewrites each view's `playthrough_id` to one shared id | low | reject | The store reads a changed id as another device, and the reason is commented in `envelopes.ts`. Every other field is the dump. |
| 17 | Tests splice January's result into the April event view, a state Epic 2 can't produce | low | reject | Each splice says why. The gate's result-before-event order is still a real path once a month step makes a result before its event (Epic 7 wages). |
| 18 | `ci-hendelse`'s hub summary says «du tok et valg» before the choice | low | defer | Pre-existing: since Story 2.6, `shared/engine/view.py:240` keys the summary on a stored event, not on a chosen one. While an event waits, the event gate hides the hub. |
| 19 | Nothing in CI stops a content PR from editing `library/test-v1` | low | reject | Only an edit that moves a CI user matters, and the staleness test catches it. |
| 20 | `sprint-status.yaml` says in-progress while the spec says in-review | false | reject | The workflow syncs the sprint status when the story is presented. |

PR review, 2026-12-07 (saegg1205: bmad-walkthrough, then bmad-review with adversarial, edge-case and verification-gap; [the review](https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring/pull/274#pullrequestreview-6226578922)). The reviewer made the fixes on `story/2.9-review-rettelser`, agreed with the author:

| # | Finding | Route | Fix |
|---|---|---|---|
| 21 | The examiner rule is never run to a target that can fail: its misses and run errors only warn, so `midt-i-livet` could stop in January with CI green | patch | A test plays the three examiner rules on `library/test-v1` with the newest library frozen. A mutation in the gift branch fails it; the old tests passed with it |
| 22 | `dump-view-fixtures` deleted every `*.json` in `--output` (`--output ../frontend` takes `package.json`), and deleted before writing | patch | It writes first, then removes only stale `ci-*.json`; a CI user must be named `ci-*` |
| 23 | Two tests asserted that `v1` is unfrozen, so the content freeze (Story 10.3) turns them red | patch | `_newest(content, frozen=…)` sets the flag in the test |
| 24 | `epic-2-context.md` said «frozen `test-v1`» and «seed from `secrets`» | patch | Both lines say what this story changed |
| 25 | `_seed_request` filled `plan_version` on `continue` only, while AD-21 says the CLI fills it and AD-4 requires it on the month-plan members | patch | Filled on every action that carries it; the log check compares without it |
| 26 | The dump wrote CRLF on Windows, and used the stored nickname, so a renamed local CI user could never match CI | patch | LF line ends (`newline`) and the scenario's nickname |
| 27 | No test of `main(["seed"])` exiting 1 on a missed CI target | patch | One test |
| 28 | README: `docker compose exec backend` before an `&&` chain covers only the first command | patch | `sh -c "… && …"` |
| 29 | Merging with #275 (`hub/summary_first` required) makes `test-v1` miss a key | defer | #281: #275 adds the text to `test-v1` after this PR merges |
| 30 | `seed --fresh`, a locked-option target for `ci-hendelse`, a seed check in the compose job, examiner ranges that can fail, and a `DATABASE_URL` guard | defer | Suggestions in the review, not required |

Also in this round, the merge of `main` after Story 2.7 (#270, #272): `library/test-v1` got 2.7's texts (T-034–T-053) and `lists.yaml`, the views were dumped again with no CI user moving, and `WELLBEING_LATE` sets its figures on `ci-ferdig`'s wellbeing, since no CI user shows all three bands.

## Design Notes

Each examiner rule is a pure function of the player view, so later stories add their users the same way: 7.1 adds a rule that keeps a wage until 18, 7.7 one that lets the money run out, and 10.5 one that steers toward each ending.

CI users' fixed choices plus `test-v1` make their state exact, and the dumped views compare whole views, so a content PR on `v1` never moves a fixture or a seed.

The entrypoint tolerates a failed seed: an examiner's stack must start, and pytest catches a broken seed before the merge.

The content check's size-gate warnings for `library/test-v1` stay. They only warn while it is unfrozen, and silencing them for `test-vN` would change the content check, which is outside this story.

Where the build differs from the Code Map (2026-12-07):
- `SeedScenario` also carries `library_version` (None means the newest library), `nickname` and `owner`. The CLI then reads a scenario's library from the scenario and doesn't import the `life` slice for it. AD-21's table names the fields.
- `envelopes.ts` gives every staged view one shared `playthrough_id` (`stage()`). The CI users are stages of one life, and the store reads a changed id as another device. Every other field is the dump as committed.
- The content check prints 4 size-gate warnings for `library/test-v1`, not 5.
- The CI users use seed 28, goal `save_big`, look `look-4` and gift option 1. April draws E-004, whose repair option is locked with «Mangler 2 500 kr», so no locked-option variant is built in a test.

## Verification

**Commands:**
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode uv run pytest` -- expected: green, `test_seed.py` and `test_entrypoint.py` included
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache && uv run python -m app.cli content check` -- expected: clean (size-gate warnings only)
- `cd frontend && npm run lint && npm run format:check && npm run typecheck && npm test` -- expected: green
- `docker compose down -v && docker compose up -d --build --wait && docker compose logs backend | grep -i seed` -- expected: each user created
