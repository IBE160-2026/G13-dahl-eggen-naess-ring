---
title: 'Story 10.5: Log in as a test player close to each ending'
type: 'feature'
created: '2026-12-12'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
followup_review_recommended: false
baseline_commit: '5542ef7dbbcd7cae54f77ed190b1bb0c52ab7745'
context:
  - '{project-root}/.docs/implementation-artifacts/epic-10-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-2-9-log-in-as-a-seeded-test-player.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** An examiner who wants to see the four endings (FR-41) has to play a whole life four times, about an hour each. NFR-6 promises seeded users «in month 59 close to each ending», and the ending screens (surface 25, UX-DR34) are only e2e-checked for one ending, the loss of `ci-ferdig` (#383). Story 10.5 cites FR-41, NFR-6 and AD-20; it builds on AD-4, AD-7, AD-14 and AD-21 (seed scenarios), and the e2e checks NFR-1 and NFR-2.

**Approach:** The `year` slice registers eight seed users, four per Story 2.9 set, each open in month 59 with nothing pending, one per ending: real win, hollow win, goal not reached, loss. Each is made by scripted play from month 1 through the one pipeline (`python -m app.cli seed`). The CI users replay stored action JSON on `test-v1` with exact targets; the examiner users play a pure rule on the newest library with ranges. Pytest plays the last months of every user and asserts its ending; Playwright plays the last months of a copy of each CI user and checks its ending screen with axe.

## Boundaries & Constraints

**Always:**
- **The users:** CI `ci-slutt-ekte-seier`, `ci-slutt-hul-seier`, `ci-slutt-ikke-naadd`, `ci-slutt-tap` (nickname `Mak`); examiner `slutt-ekte-seier` (Sofie), `slutt-hul-seier` (Henrik), `slutt-ikke-naadd` (Ida), `slutt-tap` (Lars). Same emails and password as 2.9 (`<name>@lifemode.test`, ********).
- **How each ending is reached** (one rule, `toward(ending, until_month)`, a pure function of the player view, importing only `app.shared`):
  - real win: goal `debt_free`, the careful player (2.9's `careful_option`: the part-time job, the event option the current account can pay), plus every one-off shift on a free evening;
  - hollow win: goal `save_big`, the careful player, plus low spending, every shift, «yes» to every employer offer and «more hours» whenever it can be asked: the money is there, wellbeing isn't;
  - goal not reached: goal `save_big`, the careful player and nothing more;
  - loss: goal `save_big`, the first free option, no job: below 0 at the end of months 59 and 60.
  - Every rule answers a crisis by ignoring it, answers month 59's event before it stops, and stops in month 59 with nothing pending.
- **The last months** are played by one documented policy, `play_out`: a crisis ignored, an event's first open option, else continue, until the life is completed. Pytest and Playwright use the same policy.
- **CI set:** stored actions in `backend/app/features/year/seed_actions/<name>.json` (one action per line), recorded from the rule on `test-v1` with seed 28 by `uv run python -m tests.test_ending_players`. Targets are exact: `month` 59, `age` 19, `status`, `pending` `none`, `balance` and `savings`.
- **Examiner set:** the rule on the newest library with seed 20 261 207. Ranges: `age` 19..19, and `balance`/`savings` bands that point to the ending (≥ 0 for the three non-loss users, ≤ −1 balance for the loss). The ending check is strict, as `test_savings_cover.py` already is for every examiner range.
- **Assertions are on the ending and the goal bands, never on exact kroner** outside the CI targets: Pakke F changes `library/v1` at the same time.
- **Seeding is gated by `APP_ENV`** (`local`/`ci`), as 2.9's `seed` already is; never by `PLAYTEST_RECORDS`.
- **Fixtures:** the four CI users' month-59 views are dumped by `dump-view-fixtures` (their names start with `ci-`), and `test_seed.py`'s staleness test covers them.
- **Text IDs:** T-920–T-929 are reserved for 10.5 on #294. The story adds no game text, so the range stays unused.

**Never:**
- No state written outside the pipeline, in the seed or in e2e (the e2e only copies a seeded life, as `copySeededLife` already does, #339).
- No import of another slice from `year` (AD-21); no edit to `seeded_runs.py`, `content/library/v1/` or `kernel.py`.
- No exact kroner, wellbeing or event id asserted for the examiner users or in Playwright.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Seed on an empty DB | `seed --if-empty`, `APP_ENV=local`/`ci` | eight more users, each in month 59 with nothing pending | a CI miss exits 1; an examiner miss warns while v1 is unfrozen |
| Last months, every user | `play_out` from month 59 | `completed`, the stored ending is the user's | pytest names the user, got and expected |
| Engine change moves a CI life | stored JSON refused or targets missed | pytest/seed fail naming the user | regen command in the message and README |
| Playtest | `seed`, `APP_ENV=playtest` | refused, nothing written | exit 1 (2.9) |
| E2E | copy of a CI user, `play_out` through the API | `/hjem` shows the ending's h1, axe clean at 320/390/900/1280 | Playwright fails |

</intent-contract>

## Code Map

- `backend/app/features/year/ending_players.py` (new) -- `toward`, `play_out`, the eight `SeedScenario`s, `SCENARIOS`, the JSON loader for the CI actions. Pattern: `credit/seeds.py` (own rules, only `app.shared`) and `life/seeds.py:careful_option` (copied, not imported).
- `backend/app/features/year/seed_actions/ci-slutt-*.json` (new) -- the stored actions (`plan_version` 0; the CLI fills it, `cli.py:_seed_request`).
- `backend/app/features/year/contrib.py` -- `builder.add_seed_scenario` for each (as `life/contrib.py:95`).
- `backend/tests/kernel_order.txt` -- eight `seed_scenario … owner=year` lines; regen `uv run python -m tests.test_kernel`.
- `backend/tests/test_ending_players.py` (new) -- the pure replay (as `test_savings_cover.py:_replay`): each user's targets/ranges, then `play_out` and the stored ending kind (`year.engine.ending.stored_ending`); the CI JSON equals a fresh recording; `python -m tests.test_ending_players` rewrites the JSON.
- `backend/tests/test_seed.py` -- unchanged logic: its loops already cover every `kernel.seed_scenarios` (DB targets, action log, fixtures).
- `frontend/src/shared/test/fixtures/views/ci-slutt-*.json` (new) -- dumped.
- `frontend/e2e/endings.spec.ts` (new) -- per ending: sign up, `copySeededLife`, `play_out` via `/api/game/actions` (pattern `forbrukslan.spec.ts:act`), check `year.ending.kind`, the h1 (focused) and lead from the API view, no tab bar, then axe/scroll/live region at every width.
- `README.md:41-70` -- a «Ved hver slutt» table for both sets.
- `.docs/implementation-artifacts/sprint-status.yaml:139` -- `review`.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/features/year/ending_players.py` + `seed_actions/` + `contrib.py` -- the rule, the policy and the scenarios.
- [x] `backend/tests/test_ending_players.py` -- record, assert targets/ranges and endings for all eight users on their library, plus the examiner rules on `test-v1`.
- [x] `backend/tests/kernel_order.txt` -- regen.
- [x] fixtures -- `seed` + `dump-view-fixtures` against a scratch database.
- [x] `frontend/e2e/endings.spec.ts` -- the four ending screens.
- [x] `README.md` -- the users, their state and the password.
- [x] `sprint-status.yaml` -- 10.5 to `review`.

**Acceptance Criteria:**
- Given `python -m app.cli seed` in `ci`, when it runs, then each of the eight users is in month 59 at its targets/ranges, and pytest's `play_out` from there ends in the user's ending.
- Given the e2e stack, when `endings.spec.ts` runs in the three browsers, then each ending screen shows its own heading with no serious axe finding at any width.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
Four layers (blind, edge case, verification gap, intent alignment) on the diff without the generated files (recorded JSON, dumped views). No earlier triage log exists for 10.5.
- verdicts: 31 findings — high 0, medium 1, low 15, false 15, maybe-false 0
- findings:
  - `[medium]` `[patch]` (blind) README told the examiner to «answer what December brings» and said the ending is the same, but only `play_out` is tested; asking family can save «Tap» — README now says to ignore a crisis and take the first option, that the tests play it so, and that other December choices can change the ending.
  - `[low]` `[reject]` (blind) The examiner ranges (balance/savings ≥ 0) don't tell real win, hollow win and not reached apart at month 59 — the ending itself is asserted strictly by `test_ending_players.py` for all eight users; telling them apart in `seed` needs new facts in `life`'s `seed_facts`, another slice's code.
  - `[low]` `[reject]` (blind) The strict ending check on the newest library breaks 2.9's «a content PR never edits a seed» — the intent asks CI to assert each user's ending; `test_savings_cover.py` is already strict on examiner ranges; margins are wide (wellbeing 38 vs 50, 92 vs 50; money 42 k vs 30 k). Raised for the group as an open point.
  - `[low]` `[reject]` (blind) `cli._play_seed` has no step cap, so a rule that never stops hangs `seed` — not demonstrated: pytest's `MAX_ACTIONS` plays every rule on both libraries before merge, and a refused action raises; the cap would be a new guard in `cli.py`.
  - `[low]` `[reject]` (blind) The rule copies `careful_option` and `play_out` exists in TS too — AD-21 forbids importing `life`; `credit/seeds.py` does the same; the e2e asserts the ending kind, so a TS drift that matters fails.
  - `[false]` `[reject]` (blind) The pure replay differs from the seed CLI — `test_seed.py` plays every scenario through `run_game_request` against Postgres (targets, action log, fixtures); the pure replay is `test_savings_cover.py`'s pattern.
  - `[low]` `[reject]` (blind) The JSON is read at every `build_kernel()`, so a broken file stops boot — the files are committed and pinned by a test; lazy loading needs a `SeedScenario` change in `kernel.py`, which no one edits this round.
  - `[low]` `[patch]` (blind) Re-recording doesn't show the new `CI_TARGETS` — `python -m tests.test_ending_players` now prints each user's month-59 balance and savings.
  - `[false]` `[reject]` (blind) The dumped `ci-slutt-*.json` views are unused — `copySeededLife` → `expectFreshSeededLife` (`e2e/helpers.ts`) reads them for every copy.
  - `[low]` `[reject]` (blind) The e2e never clicks from month 59 to the ending — the AC is the ending screen with axe; `continue.spec.ts` and `krise.spec.ts` cover the continue and crisis UI.
  - `[low]` `[reject]` (blind) The e2e would pass if every ending had the same text — it asserts the API's `ending.kind` per user; the texts per kind are unit-tested in `year/tests`.
  - `[false]` `[reject]` (blind) 10.5 set to review before 10.3 — the dispatching session scheduled 10.5 now; CI users play `test-v1`, which 10.3 doesn't touch (decision below).
  - `[false]` `[reject]` (blind) Examiner `age` as a range, not a target — `test_seed.py::test_the_ci_targets_are_exact` requires `age` and `balance` in an examiner's ranges.
  - `[low]` `[reject]` (edge) A malformed JSON file stops the kernel build — as above (committed, pinned by a test).
  - `[low]` `[reject]` (edge) A JSON top level that isn't a list of dicts — same; the request validation then names the action.
  - `[false]` `[reject]` (edge) `next(...)` raises when the event has no `current` fact — every event view has it (`careful_option` reads it the same way since #368).
  - `[low]` `[reject]` (edge) The seed loops forever if a step is accepted but the view doesn't change — as the blind finding above.
  - `[low]` `[patch]` (edge) `option.action === null` misses an omitted `action` — now `!option.action`, as `krise.spec.ts` does, and typed optional.
  - `[low]` `[patch]` (edge) `.gitattributes` claims a byte-for-byte compare that `read_text` doesn't make — the `.gitattributes` line is removed: `read_text` reads CRLF as LF, so a Windows checkout already matches.
  - `[low]` `[patch]` (edge) `CI_TARGETS` must be found by hand after re-recording — same fix as the blind finding (printed).
  - `[false]` `[reject]` (verification gap, other) the `.gitattributes` comment overstates the check — the line is removed (above).
  - `[false]` `[reject]` (intent) Eight users, not four — the story says «in both of Story 2.9's sets»; four endings × two sets.
  - `[false]` `[reject]` (intent) Only the CI users are JSON — AD-21's seed row: a CI user has stored actions, an examiner user a rule.
  - `[low]` `[reject]` (intent) Month-59 checks don't separate the endings — as the blind finding.
  - `[false]` `[reject]` (intent) The ending is asserted on a pure replay, not on the DB users — the DB users are made by the same engine from the same actions or rule, and `test_seed.py` checks their month-59 targets; the e2e plays out DB copies of the CI users.
  - `[false]` `[reject]` (intent) One policy, not any December choice — the README now says so (patched above).
  - `[false]` `[reject]` (intent) The fixtures show month 59, not the ending — they are the users' views, which `copySeededLife` checks; the ending view comes from the API after play.
  - `[false]` `[reject]` (intent) The e2e signs up and copies instead of logging in as the user — AD-20 (#339) prescribes the copy so the three browsers don't use up the seeded user; `test_seed.py` covers the shared-password login.
  - `[false]` `[reject]` (intent) The e2e copy writes state — AD-20's own pattern; the seeded lives themselves are made through the pipeline.
  - `[false]` `[reject]` (intent) The precondition «every other story that changes play is done» — as the blind finding (decision below).
  - `[false]` `[reject]` (intent) The crisis handling differs in order from `_answer_pending` — a crisis and an event are never pending together; the outcome is the same.

### 2026-12-12 — PR review (/code-review high on #481)
- `[high]` `[patch]` `backend/app/features/year/contrib.py:40`: the eight lives add about 1 000 pipeline transactions to `seed --if-empty`, which the entrypoint ran before Uvicorn; with compose's 120 s start period (Caddy waits for `service_healthy`) a slow machine marks the stack unhealthy before it serves, which breaks the README path (NFR-6). Fixed by seeding in the background (below).

Decision (2026-12-12, made in the loop): `backend/entrypoint.sh` starts `seed --if-empty` in the background and Uvicorn at once, and the seed prints `seed: finished in <n> s`. Nothing needs the seed before the health check: `/api/health` and the app don't read the seed users; only the e2e run does, so CI's compose job got the step «Wait for the seeded test users», which waits for the line (up to 600 s), fails on `seed: failed`, and logs the seed time on the runner. `start_period` stays 120 s: the health check no longer waits for the seed. The four CI users stay seeded locally: the e2e run copies them from the compose stack (`copySeededLife`, AD-20), which runs with `APP_ENV=local`. Checked by running the backend image with the new entrypoint against a scratch database: healthy after about 8 s, while the seed finished after 18 s (the image's own users). `--if-empty` reads `users` when it starts, a second or two before Uvicorn answers, so a sign-up can't race it in practice. The spine's AD-14 «Migrations and seeding», `tests/test_entrypoint.py` and the README («seed: finished» before e2e) are updated in the same change.

## Auto Run Result

**Status:** done. Summary: eight month-59 seed users in the `year` slice, one per ending in each of 2.9's sets; a pure replay test that asserts each user's month-59 targets/ranges and that `play_out` gives its ending; four dumped views; a Playwright spec that plays a copy of each CI user to its ending and checks the screen with axe; the README table.

Files:
- `backend/app/features/year/ending_players.py` -- the rule `toward`, the policy `play_out`, the eight scenarios.
- `backend/app/features/year/seed_actions/ci-slutt-*.json` -- the CI users' recorded actions (169, 170, 72, 81).
- `backend/app/features/year/contrib.py` -- registers them.
- `backend/tests/kernel_order.txt` -- eight `seed_scenario … owner=year` lines.
- `backend/tests/test_ending_players.py` -- the replay, ending and recording tests; `python -m tests.test_ending_players` re-records and prints the new `CI_TARGETS`.
- `frontend/src/shared/test/fixtures/views/ci-slutt-*.json` -- dumped month-59 views.
- `frontend/e2e/endings.spec.ts` -- the four ending screens.
- `README.md` -- «Ved hver slutt».
- `.docs/implementation-artifacts/sprint-status.yaml` -- 10.5 `review`.

Review: 5 patches (1 medium, 4 low), 0 deferred, 26 rejected (reasons in the triage log). Follow-up review: `false` (one medium patched, README text only).

Verification: `pytest tests/test_ending_players.py tests/test_savings_cover.py tests/test_kernel.py app/features/year` 162 passed; seed + dump on the scratch DB `lifemode_s105` wrote only the four new views; `pytest tests/test_seed.py` 23 passed, `test_seed_after_clear_game_data_plays_the_lives_again` passed when rerun alone (#477); ruff, format, lint-imports clean; `npm run lint`, `format:check`, `typecheck` clean. Playwright not run locally (CI).

Residual risks: the local seed plays about 1 000 more actions (all users about 72 s locally); since the PR review it runs in the background, so the stack is healthy before it ends; a content PR on `v1` that flips an examiner user's ending fails CI (by design, see triage).

Decisions made without a human:
- The seed users live in `year/ending_players.py` with recorded JSON in `year/seed_actions/` (the story's slice; `seeded_runs.py` untouched).
- Eight users (four endings × two sets), named `ci-slutt-*` and `slutt-*`.
- The real win plays `debt_free` with normal spending (wellbeing about 92), not low spending (about 61): the wider margin.
- Built before 10.3 (content freeze), as the dispatching session scheduled it: the CI users play `test-v1`, which the freeze doesn't touch; the examiner users may need a re-check after the freeze.
- No game text added: T-920–T-929 stay unused.

## Design Notes

Measured on 2026-12-12 (pure replay, seed 20 261 207, ending after `play_out`): real win wellbeing 92-93 and buffer 42-57 k (target 30 k); hollow win wellbeing 38-39 and net savings over 300 k (target 100 k, threshold 50); not reached about 45 k of 100 k with wellbeing about 90; loss −50 to −56 k with `below_zero` at months 59 and 60. The margins are wide so content PRs on `v1` don't flip an ending.

The real win uses `debt_free` with normal spending: low spending also wins, but takes wellbeing down to about 61, a thin margin. The hollow win's work load (offers and hours) is what pushes wellbeing below 50; one-off shifts alone change nothing (they don't count as weekly hours).

The JSON is recorded, not hand-written: 170-180 actions per life. The recording test keeps the JSON and the rule from drifting apart, so a CI life can always be rebuilt with one command.

## Verification

Work only in this worktree (`.claude/worktrees/story-10.5`, branch `story/10.5-testspillere-ved-slutt`); never in the main checkout. Don't run the whole backend suite. Playwright is not run locally (CI runs it); keep `endings.spec.ts` to the patterns of `ending.spec.ts` and `forbrukslan.spec.ts`. A Postgres runs at `127.0.0.1:55432` (user `lifemode`, password ********); use the scratch database `lifemode_s105` (create it first: `docker exec lifemode-db-1 createdb -U lifemode lifemode_s105`). A DB test failing with WinError 10055 is Windows (#477): rerun it alone. Don't commit; the orchestrator commits.

**Commands:**
- `cd backend && uv run pytest tests/test_ending_players.py tests/test_savings_cover.py tests/test_kernel.py app/features/year` -- green
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:********@127.0.0.1:55432/lifemode_s105 uv run python -m app.cli schema upgrade`, then `… clear-game-data --yes`, `… seed`, `… dump-view-fixtures` (same env) -- the four `ci-slutt-*.json` views written, no other fixture changed
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:********@127.0.0.1:55432/lifemode_s105 uv run pytest tests/test_seed.py` -- green
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache` -- clean
- `cd frontend && npm run lint && npm run format:check && npm run typecheck` -- clean
