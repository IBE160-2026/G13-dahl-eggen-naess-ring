---
title: 'Story 2.2: Choose my life goal and start a life'
type: 'feature'
created: '2026-12-02'
status: 'done'
baseline_commit: '4c19bd5ba5bc556437b7ad1f82274af7c762c8e1'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-2-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A logged-in player can't start a life yet. `GET /api/game` only answers `{status: "none"}`, and there is no game pipeline, no `playthroughs` table, no game store and no gate screens. Every later Epic 2 story plugs into these (FR-9, FR-9a, FR-11, NFR-7; AD-2, AD-4, AD-5, AD-7, AD-13, AD-17, AD-18, AD-21; UX-DR21, UX-DR37, UX-DR41).

**Approach:** Build the kernel's game path end to end, for one action, the start:
- **Backend:** the extension points the start needs (state sections, kernel actions, start hooks, facts, view parts) and the start-version shell function. Add the `playthroughs` and `action_log` tables and one pipeline behind `POST /api/game/actions`. `GET /api/game` moves to `shared/api/game.py` and returns the envelope.
- **`life` slice:** it stores the goal, provides the `life_goal` fact, and builds the `start` and `life` view parts.
- **Frontend:** a game store, single-flight `sendAction`, `gateFor`, one focus manager, the life-goal screen (surface 05) and a placeholder setup gate, both as full-screen gates on `/hjem`.

**Decisions:**
- **Goal texts are content:** library `texts/` gets the kind `start`, with one item per key: `heading` («Hei, {nickname}»), `question` («Hva vil du ha klart når du fyller 20?»), and `goal_name.<goal>` and `goal_meaning.<goal>` for each of `save_big`, `debt_free` and `experience`.
- **Goal cards follow DESIGN, not the mockup:** the title and the engine-formatted target sit on one line, with the meaning below («Spart når du er 20», «På konto hele det siste året, og ingen gjeld», «Interrail i åtte uker, uten lån»). Meanings hold no amounts. The PRD addendum's text schema and the spine's `texts/` list get the `start` kind in this branch.
- **New figures in config `v1` and `test-v1`:** `goal_target_save_big` 100000, `goal_buffer_debt_free` 30000 and `experience_price` 60000, each with its Rule Set row.
- **Any existing playthrough row refuses the start:** the start is refused with `409 game_changed`. Replacing a `completed` or `ended` row is Story 4.6.
- **The envelope's `result`:** `{result_id: str | null, replayed: bool}`. Results arrive with Story 2.3's ledger, so a start answers `{result_id: null, replayed: false}`, and a replay answers `{result_id: null, replayed: true}`.
- **`pending` is derived, not stored:** the kernel's precedence table in `view` reads the facts, so `life_goal` set on an `active` row gives `setup_gift`, and anything else gives `none`. Story 2.3 adds the gift-done condition, and 2.4 adds `setup_avatar` ahead of it.
- **Placeholder setup gate:** until 2.3, a `setup_*` pending shows a full-screen gate with `h1` «Livet ditt har startet», the goal's name from the `life` part, and «Pengegaven kommer i neste versjon.». Story 2.3 replaces only its body (decided by the human, 2026-12-02).
- **Refusals on the client:**
  - A `409` with `state` replaces the envelope. A changed `playthrough_id` shows «Spillet ble oppdatert på en annen enhet.»; otherwise the start screen shows again with the chrome line «Tallene i spillet er oppdatert. Se over og velg på nytt.».
  - A refusal with `state: null` (except `401`) triggers one `GET /api/game`.
  - A `401` calls `reset()` and goes to `/logg-inn?utlogget=1`.
  - A transport failure shows the existing transport message and unlocks the screen.
- **Every `200` from `GET /api/game` feeds the store,** including the entry check's, login's and sign-up's (AD-18). `getGame` itself writes it.
- **Startup resolves the start versions** whenever the content has a library. With none (only `cli openapi`'s empty set), the game routes answer `500 internal_error`.
- **Deferred:**
  - to Story 2.8: retries, «Prøver fortsatt …», stale-response ordering and the offline bar
  - to Story 2.3: draws and the pengegave (so `ctx.draws` comes then)
  - to Story 2.9: the CLI's `(seed, library_version)` start override and the view-fixture dump (2.2's Vitest fixtures are written by hand, and 2.9 replaces them)
  - to Story 4.6: replacing an ended life
  - to Epic 10: the records hook
- **`python -m app.cli clear-game-data`** comes with the tables, as promised in Story 2.1. It deletes every `playthroughs` and `action_log` row, and outside `local`/`ci` it refuses unless `--yes` is given.

## Boundaries & Constraints

**Always:**
- **Request:** `{request_id: UUID, playthrough_id: UUID | null, month: int, action}`.
  - `action` is a union on `type`, built by `build_kernel()` as `kernel.game_request_type`. The start member is `{type: "start", life_goal: LifeGoal, library_version: str}`.
  - The route reads the raw body and calls `TypeAdapter.validate_json` in strict mode: unknown fields are ignored, and a missing field, a `null` in a non-nullable field or a wrong type is refused.
  - The route turns pydantic's `ValidationError` into `RequestValidationError` with `loc` prefixed by `"body"` and the union tag dropped, so fields read like `action.life_goal`. The answer is `422 invalid_input` with `missing`/`wrong_type`.
- **Pipeline (AD-4):**
  - Lock `users … FOR UPDATE`, then the user's `sessions` rows, then the playthrough row. Re-read the session and the user; if either is gone, answer `401 not_logged_in` with `state: null`.
  - Look up the `request_id` in the current row's `action_log`. A hit whose stored `action` equals `action.model_dump(mode="json")` is a replay. Any other hit is `422 request_id_reused`.
  - On a miss, refuse with `409 game_changed` when a row exists, when `playthrough_id` isn't the current row (or is non-null with no row), or when `library_version` isn't the start version. A `month` other than 1 is `409 wrong_month`.
  - Then build the state with `new_state(...)`, run `apply(state, action, content, seed, kernel)` (the seed from `secrets.randbits(63)`), set `state_version` + 1, and insert the row. The `action_log` insert is the last write and uses `ON CONFLICT DO NOTHING … RETURNING`.
  - Every refusal is raised before the first write. The pipeline never commits.
- **Refusals carry the view:** `409` and `422 request_id_reused` carry the current view in `state`. The game routes declare `GameErrorEnvelope` (`state: PlayerView | null`). The shared `ErrorEnvelope` keeps `state: None`, `AppError` gets an optional, already JSON-dumped `state`, and `envelope()` passes it through.
- **Tables (AD-5):**
  - `playthroughs`: `id` UUID PK, `user_id` UUID UNIQUE (FK `users`, cascade), `status` text, `current_month` int, `state_version` int, `seed` bigint, `config_version` text, `library_version` text, `state_schema` int, `last_played_at` timestamptz, `state` JSONB.
  - `action_log`: `id` bigint identity PK, `playthrough_id` (FK, cascade), `request_id` UUID, `month` int, `action` JSONB, `result` JSONB nullable, `state_version` int, `created_at` timestamptz, with UNIQUE (`playthrough_id`, `request_id`).
  - Both tables enable RLS.
  - One function copies the indexed columns from the state. `last_played_at` and `created_at` take the same `now`. Writes use `model_dump(mode="json")`.
- **Read paths and refusals never assign ORM attributes,** because `get_db` commits on a normal exit and on an `AppError`. They read the row as data.
- **Engine (AD-1, AD-21):**
  - The kernel section `GameCore` holds `playthrough_id`, `status`, `current_month`, `state_version`, `config_version`, `library_version`, `state_schema` and `plan_version` (0).
  - Hooks get `KernelContext(content, config, facts)` and `on_start(state, action, ctx)`, and touch only their own section through `section()`/`with_section()`.
  - Every registration has a unique explicit `order`, and `build_kernel()` fails on a duplicate. `backend/tests/kernel_order.txt` is golden.
  - `STATE_SCHEMA = 1`, with the composed JSON schema golden in `backend/tests/state_schema.json`.
- **View (AD-13):** `view(state | None, …)` carries `status`, `playthrough_id`, `state_version`, `plan_version`, `pending`, `nickname`, the `start` part (null while a row is `active`) and the `life` part (`goal: {id, name} | null`).
  - It never holds the seed.
  - Money text comes only from the engine's `format_kroner(int)`: U+00A0 as the group separator, U+2212 as the minus sign, and «kr» after the number.
  - `{nickname}` is the only placeholder kind `start` may use, and it is filled in at view build.
  - Envelope: `{result?, state, server_time, recap_threshold, client_times}`, from the new settings `recap_threshold_s` 3600, `saving_notice_s` 5 and `idle_refetch_s` 300.
- **Frontend:**
  - Only `shared/api/` talks to the server, and `reset()` clears the store.
  - `sendAction` makes a new `crypto.randomUUID()` per action and is single-flight. While it is pending, the confirm button reads «Lagrer …» and keeps focus, every game control (the options and the confirm) is `aria-disabled`, radio changes are ignored, and «Lagrer …» is announced. Navigation such as «Meny» stays live (EXPERIENCE.md's Saving row: "every option is locked"; renegotiated by the human, 2026-12-03, review 2 of PR #196).
  - Before a goal is picked, the confirm button is a `LockedButton` with the reason «Velg et livsmål først.».
  - A gate change moves focus to the new `h1`, sets `document.title` («Livsmål · LifeMode», «Livet ditt har startet · LifeMode») and calls `announce()`. The first gate after «Laster …» sets the title and focus without announcing. Nothing re-renders a focused control without restoring its focus.

**Never:**
- No GET writes `playthroughs` or `action_log`. Nothing except the pipeline writes game state.
- No content in the database, and no figure default in code.
- No request is retried in this story.
- The frontend never computes or formats a target.
- Tests never read `content/library/v1`, except the existing repo content-check test.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| No playthrough | logged in, no row | `200`; `status` `none`, `playthrough_id` null, `pending` `none`, `life.goal` null; `start` has heading «Hei, <nickname>», question, 3 goals in id order (id, name, `target` int, `target_text` «100 000 kr», meaning), `library_version` | N/A |
| Start | goal, shown `library_version`, `playthrough_id` null, `month` 1 | `200`, `result` `{null, false}`; row `active`, `current_month` 1, `state_version` 1; view `pending` `setup_gift`, `life.goal` = id + name, `start` null; one `action_log` row | N/A |
| Replay | same `request_id` and action | `200`, same view, `result.replayed` true; row and log unchanged | N/A |
| Reused id | same `request_id`, other goal | nothing written | `422 request_id_reused`, `state` = view |
| Stale version | `library_version` ≠ the start version | nothing written | `409 game_changed`, `state` = view |
| Row exists | new `request_id`, any start | nothing written | `409 game_changed`, `state` = view |
| Unknown id | no row, `playthrough_id` = a random UUID | nothing written | `409 game_changed` |
| Wrong month | `month` 2 | nothing written | `409 wrong_month` |
| Bad body | unknown `life_goal`; `month: "1"`; `month: null`; `request_id` omitted; extra field | extra field ignored; the rest refused | `422 invalid_input`, fields `action.life_goal`/`month`/`request_id`, `state` null |
| Not logged in | no cookie | — | `401 not_logged_in` |

</frozen-after-approval>

## Code Map

**Backend: engine and content (pure)**
- `backend/app/shared/engine/kernel.py`: today it holds only `slices`. Add `add_state_section(name, model, order)`, `add_action(model)` (kernel members only), `add_start_hook(order, fn)`, `add_fact(name, order, provide)` and `add_view_part(name, model, build)`. `build()` composes `GameState`, `game_request_type` and `PlayerView`, and raises `KernelError` on a duplicate.
- New in `backend/app/shared/engine/`:
  - `state.py`: `GameCore`, `section()`, `with_section()`, `new_state()`, `STATE_SCHEMA`, and an empty upgrades list.
  - `actions.py`: `StartAction`.
  - `context.py`: `KernelContext`.
  - `facts.py`: declares `life_goal`.
  - `pipeline.py`: `apply`.
  - `view.py`: `view` and the `pending` precedence.
  - `format.py`: `format_kroner`.
- `backend/app/shared/engine/content_model.py`:
  - `Text` already means the game-text string, so name the new item `TextItem`: `{id, version, kind: Literal["start"], key, placeholders: list[Name], text: Text}`, with the key pattern `^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)?$`.
  - `LibraryVersion` gets `texts` (keyed by id, sorted) and `text(kind, key)`, which raises `ContentIdMissing`.
  - `ConfigFigures` gets the three goal figures.
- `backend/app/shared/content/loader.py`, `check.py`, `check_runner.py`: follow the events pattern (`texts/T-00N.yaml`, stem = id). The checks are:
  - a duplicate (kind, key)
  - a missing required `start` key
  - declared placeholders that don't match the tokens used
  - kind `start` using anything but `nickname`
- `content/config/{v1,test-v1}/figures.yaml` and `content/library/v1/texts/`.
- `backend/app/features/life/engine/`: `section.py` (`LifeSection{life_goal: LifeGoal | None}`), `start.py` (the hook), `facts.py` (`provide`) and `view.py` (the `start` and `life` parts). `backend/app/features/life/contrib.py` registers them with orders.

**Backend: shell**
- `backend/app/shared/persistence/models/playthroughs.py` (`Playthrough`, `ActionLog`), `models/__init__.py`, and `backend/migrations/versions/0004_game.py` (calls `enable_rls`; numbered 0003 until Story 1.5 merged its `0003_reset_links` first). `tests/test_fk_targets.py` already lists `playthroughs`.
- `backend/app/shared/persistence/game.py`: `start_versions(content, settings)`, `run_game_request(db, user_id, body, content, kernel, settings, now)` and `load_envelope(...)`.
  - `start_versions` pins the newest frozen library, or the newest library when none is frozen or `app_env` is `local`/`ci`, plus the config named in that library's manifest.
- `backend/app/shared/api/game.py`: `build_game_router(kernel)` for `GET /api/game` and `POST /api/game/actions`.
  - The body is declared through `openapi_extra` as a `$ref` to `GameRequest`. The adapter's `$defs` (`ref_template="#/components/schemas/{model}"`) are merged into `components` in `shared/api/schema.py`.
  - Both routes declare 401/409/422/500 with `GameErrorEnvelope`.
  - Delete `backend/app/features/life/api.py` and update `backend/app/main.py`.
- `backend/app/shared/api/errors.py`: add `game_changed`, `wrong_month` and `request_id_reused` with Norwegian messages, plus an optional `state` on `AppError` and in `envelope()`. `ErrorEnvelope` itself is unchanged.
- `backend/app/settings.py`, `.env.example` and `backend/tests/conftest.py` `SETTINGS_ENV`: the three client times.
- `backend/app/cli.py`: `clear-game-data [--yes]`.
- `backend/tests/content_fixtures.py`:
  - `Tree.write()` also writes `texts/`.
  - `_VALUES` gets the goal figures.
  - `backend/tests/conftest.py`: `content` becomes a session fixture loaded from `Tree(tmp_path_factory.mktemp(...)).write()`.
- `backend/tests/test_sign_up.py:73`: it asserts `{"status": "none"}`. Update it to check `state.status`.

**Frontend**
- `frontend/src/shared/api/client.ts`:
  - Rename `GameView` to `GameEnvelope`.
  - `getGame` writes every `ok` result to the store.
  - Add `postAction`, with no retry.
  - Callers: `features/account/{LogInForm,SignUpForm,MenuActions,EntryCheck,entryCheckRequest}.ts(x)` and their tests, which mock `data: {status: "none"}`. Update them to an envelope fixture.
- `frontend/src/shared/api/game.ts` (new): the store (`useSyncExternalStore`, where `getServerSnapshot` returns the empty store). It holds the envelope, the page-session record (cleared when `playthrough_id` changes), the pending flag and the chrome line, plus `sendAction(action, shown)` and `useGame()`.
- `frontend/src/shared/api/reset.ts`: `reset()` clears the store.
- `frontend/src/shared/gates/gateFor.ts`: pure. It returns `start` (`status` `none`/`ended`), `setup` (`pending` `setup_*`), else `hub`.
- `frontend/src/shared/gates/FocusManager.tsx`.
- `frontend/src/shared/ui/OptionRadio/` (the DESIGN option-radio).
- `frontend/src/features/life/LifeGoalScreen.tsx` and `SetupPlaceholder.tsx`.
- `frontend/src/app/(start)/hjem/HjemStatus.tsx`: becomes the game root rendering `gateFor`'s screen. The `hub` gate keeps today's «Du er logget inn» body until 2.6.
- The mockup is in `.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/mockups/index.html`, lines 675–690 (and the `.opt` rules at 356–362).

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/shared/engine/content_model.py`, `backend/app/shared/content/{loader,check,check_runner}.py`, `content/config/{v1,test-v1}/figures.yaml`, `content/library/v1/texts/`, `backend/tests/content_fixtures.py`: the text kind, the figures and the checks. Test each new check in `backend/tests/test_content_loader.py`.
- [x] `backend/app/shared/engine/{kernel,state,actions,context,facts,pipeline,view,format}.py`, `backend/app/features/life/engine/*`, `backend/app/features/life/contrib.py`: the kernel and the slice. Unit tests in `backend/app/shared/tests/` and `backend/app/features/life/tests/`:
  - duplicate `order`
  - the start hook changes only its own section
  - `pending` precedence
  - `format_kroner` (0, 100000, −1500)
  - the view never holds the seed
- [x] `backend/tests/kernel_order.txt`, `backend/tests/state_schema.json`, `backend/tests/test_kernel.py`: the golden files and their comparisons.
- [x] `backend/app/shared/persistence/{models/playthroughs.py,game.py}`, `backend/migrations/versions/0004_game.py`, `backend/app/shared/api/{game,errors,schema}.py`, `backend/app/main.py`, `backend/app/settings.py`, `.env.example`, `backend/app/cli.py`: the shell.
- [x] `backend/tests/test_game_api.py`:
  - every I/O row
  - two concurrent starts (one `200`, one `409`)
  - the `action_log` row written last
  - a `GET`, and every refusal, leaving the row's `state`, `state_version` and `last_played_at` and the log unchanged
  - one valid request per action member
  - the OpenAPI `$ref`s resolve
- [x] `backend/tests/test_cli.py`: `clear-game-data` clears both tables, and refuses with `app_env=playtest` without `--yes`.
- [x] `backend/tests/test_sign_up.py`, `backend/tests/conftest.py`: update them to the envelope.
- [x] `openapi.json`, `frontend/src/shared/api/schema.d.ts`: regenerate with `python -m app.cli openapi --output ../openapi.json` and `npm run api:types`.
- [x] `frontend/src/shared/api/{client,game,reset}.ts`, `frontend/src/shared/gates/*`, `frontend/src/shared/ui/OptionRadio/*`, `frontend/src/features/life/*`, `frontend/src/app/(start)/hjem/HjemStatus.tsx`, the account callers: the client side. Vitest:
  - `gateFor`
  - a double click sends one request
  - each refusal rule
  - `reset()` clears the store
  - focus, title and announcement on a gate change
  - «Lagrer …» on the confirm button
- [x] `frontend/e2e/life-goal.spec.ts`: sign up, see the three goals, pick one and confirm, then see the setup gate. Run it at 320, 390, 900 and 1280 px, with axe, no horizontal scroll and one live region.
- [x] Update the sources:
  - `.docs/planning-artifacts/prds/prd-IBE160-G13-2026-10-22/addendum.md`: add the text kind `start`.
  - `ARCHITECTURE-SPINE.md`:
    - the `texts/` line (`start`)
    - `request_id_reused` in AD-13's 422 row
    - AD-17's «Story 2.2 builds the hub there» becomes «Story 2.2 builds the game root and the start gates there; the hub is Story 2.6»

**Acceptance Criteria:**
- Given the life-goal screen, when I tab through it, then the three goals form one radio group with the legend «Livsmål», and confirm is locked with «Velg et livsmål først.» until a goal is picked.
- Given a confirmed goal, when the response arrives, then focus is on «Livet ditt har startet», the title is «Livet ditt har startet · LifeMode», and the change is announced.
- Given the repo content, when `content check` runs, then it exits 0, and the backend starts.

### Review Findings

Code review 2 (2026-12-03), PR #196, backend chunk (backend, content, `.env.example`, `.docs`; generated files excluded; frontend reviewed separately). Layers: Blind Hunter (BH), Edge Case Hunter (EC), Verification Gap (VG), Acceptance Auditor (AA). No acceptance criterion or frozen constraint is violated.

- [x] [Review][Patch] The fingerprint test named for a key change only changes `version`. Change `key` (and separately `placeholders`) on a text and assert the library fingerprint differs (VG+EC+AA) [backend/tests/test_content_loader.py:465]
- [x] [Review][Patch] Nothing checks that game refusals are logged with `user_id` and `code` (BH11's fix). Add a caplog test for a `409 game_changed` and a `422 request_id_reused`, modelled on `test_login.py:454` (VG+BH) [backend/app/shared/persistence/game.py:104]
- [x] [Review][Patch] A left-out `action.type` is reported as `wrong_type`, not `missing`: pydantic raises `union_tag_not_found`, and `_field_errors` maps only `missing` to `missing`. Map `union_tag_not_found` too and add the row to the bad-body test (BH) [backend/app/shared/api/errors.py:149]
- [x] [Review][Patch] The pipeline refuses an expired session (`expires_at > now`), but only a random session id is tested. Add a test for an existing, expired session → `401 not_logged_in`, `state: null`, nothing written (BH) [backend/tests/test_game_api.py:303]
- [x] [Review][Patch] The reads-and-refusals test only asserts `status_code in (200, 409, 422)`. Assert each case's expected status and code, so a wrong refusal code fails it (AA) [backend/tests/test_game_api.py:357]
- [x] [Review][Patch] The "view never holds the seed" engine tests can't fail today, because `apply` runs `del seed`. Add an API-level assertion that `str(row.seed)` is in neither the start response nor a later `GET /api/game` (BH) [backend/tests/test_game_api.py:144]
- [x] [Review][Patch] `_start` builds a `KernelContext` per hook, while AD-21 and both docstrings say `apply()` builds it once per step. Build `ctx` once before the hook loop (AA) [backend/app/shared/engine/pipeline.py:48]
- [x] [Review][Patch] `NBSP` and `MINUS` are literal U+00A0 and U+2212, which look like an ordinary space and hyphen in a diff. Write them as `" "` and `"−"` (BH) [backend/app/shared/engine/format.py:11]

**Rejected (22):**
- VG (other): `clear-game-data`'s row counts are dropped from the JSON log by the `FIELDS` allowlist (low). The counts still reach stdout through the `print`, and the fix widens the shared allowlist.
- BH: replay compares only `action`, not `month`/`playthrough_id` (low). The spec defines a replay as equal `action`, and the client never reuses a `request_id`.
- BH: `PlayerView` makes every part nullable (low). The frontend's null check is harmless, and the fix adds a registration parameter.
- BH: no check for `start` text keys the engine never asks for (low). It needs an author typo the content review would see, and the fix adds a check.
- BH: the text-kind tables are keyed by `str`, not `TextKind` (low). There is one kind, and the fix adds machinery.
- BH+EC: `{nickname:x}` passes the check, but `render` leaves it as written (low). Same reasoning as EC7 in Review 1: it needs an author typo, and the fix adds a check.
- BH: no DB `CHECK` on `playthroughs.status` and the counters (low). Only the pipeline writes them, and the fix adds constraints.
- BH: `uq_action_log_playthrough_id` names only the first column (low). It is cosmetic (`ON CONFLICT DO NOTHING` never surfaces it), and renaming it in 0003 leaves schema drift on every local DB that already ran the migration.
- BH: the current view is built on every POST before the checks (low). That is one extra pure view build, and the 500 case needs a deleted version folder (EC8 in Review 1).
- BH: `GameAnswer.result` is an untyped dict (low). The response model validates it, and the fix is a refactor.
- BH: `load_envelope`'s `nickname is None` → 401 path is untested (low). It is only reachable when the user row disappears mid-request, and that case is covered on the POST path by `test_a_gone_session_is_not_logged_in_after_the_locks`.
- BH: the Code Map lists `check_runner.py`, but the diff doesn't touch it. Rejected because the fix edits the spec under review.
- EC: `completed`/`ended` rows are a dead end on the start gate (false). Nothing completes or ends a life in this build (EC2/EC3 in Review 1).
- EC: `state_schema` ≤ 0 runs the wrong upgrades (false). Only the pipeline writes the document, with `STATE_SCHEMA` = 1 (EC9 in Review 1).
- EC: two sections with one model class (low). It is a developer mistake visible in `kernel_order.txt` (EC10 in Review 1).
- EC: a section or hook registered before any `add_slice` stays owned by `KERNEL` (low). It is a developer mistake at registration, and the fix adds a guard.
- EC: an action without a one-value `type` Literal raises `KeyError`, not `KernelError` (false). It fails loudly at startup either way (EC11 in Review 1).
- EC: a `LifeGoal` member without a `GOAL_TARGETS` entry → `KeyError` (low). It fails loudly in development, and the fix adds a guard.
- AA: `result` is sent as `null`, not left out (low). `result?` reads as optional, and the client types accept `null`.
- AA: the Code Map's `run_game_request` signature lacks `session_id`. Rejected because the fix edits the spec under review.
- AA: start versions are worked out again on every request (false). It is a pure function over unchanging inputs, and the "one shell function" rule holds.
- AA: `add_action` is not restricted to the kernel (low). Already rejected as BH2 in Review 1.

Code review 2 (2026-12-03), PR #196, frontend chunk (`frontend/`, generated `schema.d.ts` excluded). Same four layers. All three ACs are implemented.

- [x] [Review][Decision] «Meny» stays live while the start is saving — The frozen constraint says "while it is pending … every control is `aria-disabled`", but `LifeGoalScreen`'s header link to `/meny` is neither disabled nor guarded; only the radios and the confirm are. Review 1 rejected this as BH13 (harmless: `finally` unlocks and the store takes the answer) without amending the spec, so the code and the frozen spec still disagree (AA+EC). Choose: lock the link while pending, or renegotiate the constraint ("every game control") and record why. **Resolved (human, 2026-12-03): the constraint is renegotiated.** The sources lock the options, not navigation (EXPERIENCE.md:175 "every option is locked"; epics.md:946 "the controls are locked"). Locking «Meny» wouldn't prevent leaving mid-save anyway (back, reload, closing the tab), and leaving is safe: `sendAction` runs at module level and the store takes the answer, `/hjem` refetches on mount, the pipeline's user lock orders a start against logout or deletion, and a re-click is refused with `409`. The one wart, a screen remounted during a pending save showing the pick-first lock instead of «Lagrer …», is deferred to Story 2.8, where saves get long.
- [x] [Review][Patch] The hub gate lost its only test, and the `start`-without-`start`-part fallback has none. Render `HjemStatus` with `envelope(HUB_VIEW)` (h1 «Hjem» focused, title «Hjem · LifeMode», «Du er logget inn.», `Meny` → `/meny`) and with `{...NONE_VIEW, start: null}` (VG) [frontend/src/app/(start)/hjem/HjemStatus.tsx:62]
- [x] [Review][Patch] No test tabs through the life-goal screen (AC1 "when I tab through it"). Add a keyboard test: Tab reaches the radio group, then the locked confirm with its reason «Velg et livsmål først.» (AA+BH) [frontend/src/features/life/LifeGoalScreen.test.tsx]
- [x] [Review][Patch] The chrome line outlives a fresh `GET /api/game`: after a transport failure on confirm, «Meny» and back, the new envelope arrives but «Fikk ikke kontakt …» stays, because only `sendAction` clears `chrome`. Clear it in `getGame`'s `ok` path (VG+BH+EC) [frontend/src/shared/api/client.ts:124]
- [x] [Review][Patch] `/hjem/page.tsx`'s header still says "a placeholder in Epic 1 … Story 2.2 builds the real month hub here". Describe the game root (BH) [frontend/src/app/(start)/hjem/page.tsx:1]
- [x] [Review][Patch] `OptionRadio` uses `styles.title`, which the CSS module doesn't define. Remove the dead class (BH) [frontend/src/shared/ui/OptionRadio/OptionRadio.tsx:63]
- [x] [Review][Patch] The fixture's `NBSP` is a literal U+00A0. Write it as `" "`, as `LifeGoalScreen.test.tsx` does (BH) [frontend/src/shared/test/fixtures/envelopes.ts:5]
- [x] [Review][Defer] A checked option radio may be indistinguishable in forced-colors mode [frontend/src/shared/ui/OptionRadio/OptionRadio.module.css] — deferred: unverified, medium if true. `.input` uses `appearance: none` and draws the checked dot as a `radial-gradient` background with a border-colour change, and there is no `@media (forced-colors: active)` rule. Settle it by emulating forced colors (Chrome DevTools → Rendering) or with Windows High Contrast, and check that a picked goal is visible (BH). **Confirmed and fixed (2026-12-03, #202):** with emulated forced colors the dot was gone and only the half-pixel border change was left; an `@media (forced-colors: active)` rule now draws the dot and a card outline in `Highlight`, verified by the human in Chrome

**Rejected (23):**
- AA: a `start` gate with no `start` part falls back to the hub (low). The server always sends `start` with `status` `none`/`ended`, so it is unreachable. Its test is the patch above.
- AA: `gateFor` names `setup_gift`/`setup_avatar` instead of matching `setup_*` (low). That is equal to the schema today, and Story 2.4 touches it.
- AA: a `409` replaces only `state`, not the whole envelope (low). The refusal body carries only the view, and a held `result` is `{null, …}` in this build.
- AA: the store is in `store.ts`, not `game.ts`. Rejected because the fix edits the spec under review.
- AA+BH: no real double click through the UI (low). Single-flight is unit-tested (`game.test.ts`), and `confirm()` also returns early while `pending`.
- AA: a `401` on the start routes from an unmounted screen (false). `useRouter()` returns Next's context-stable router instance, which still works after the screen unmounts.
- AA+BH+EC: the other-device line is announced twice (low). It needs two devices, and the fix adds a branch in `sendAction`.
- VG+BH+EC: `/hjem` hides its own `GET` failure when the store already holds an envelope (low). Showing a failed refresh over a held game is the offline bar's job, deferred to Story 2.8 by this spec.
- BH: a lost start response, then a re-click, says «annen enhet» (low). The outcome is correct (the life started), and same-`request_id` retries come with Story 2.8.
- BH: the gate header is duplicated, and `SetupPlaceholder` reuses `LifeGoalScreen.module.css` (low). It is a refactor, and Story 2.3 replaces the placeholder's body.
- BH: `/hjem`'s static `metadata.title` «Hjem» shows until hydration (low). `FocusManager` sets the gate's title on the first gate. The stale comment is the patch above.
- BH: e2e doesn't check the announcement or the single `POST` (low). Vitest covers both. The Tab path is the patch above.
- BH: the `isEnvelope` type guard narrows to `GameErrorEnvelope` without checking `state` (low). `sendAction`'s `if (view)` already handles `undefined`.
- BH: the `aborted` outcome and a `409` after a cleared store are untested (low). Only `reset()` aborts, and none of its callers run mid-start (EC6 in Review 1).
- BH: `life-goal.spec.ts` adds sign-ups without noting the shared hourly budget (low). That is 3 sign-ups, far below the limit.
- EC: the picked goal survives a figures `409` and may name a dropped goal (false). Goals are the code's `LifeGoal` Literal, so a library can't drop one (BH14 in Review 1).
- EC: `crypto.randomUUID` is missing outside a secure context (low). Same as EC4 in Review 1.
- EC: `monthFor` throws for other action types (false). `GameAction` has only `start` in this build.
- EC: a hanging `postAction` keeps «Lagrer …» forever (low). Timeouts, retries and «Prøver fortsatt …» are deferred to Story 2.8.
- EC: a refetch refused with a non-401 code returns `refetched` silently (low). The spec defines this path, and adding a message changes the spec.
- EC: the chrome line ignores the refusal code (low). Same as VG2-o2/BH4 in Review 1.
- EC: a late mount `GET` can overwrite a newer envelope (low). Stale-response ordering is deferred to Story 2.8 by this spec.
- EC: `gateFor` sends `completed` to `hub` (false). Same as EC2 in Review 1.

## Design Notes

One shell function, `start_versions`, feeds both the `none` view and the start check. A start whose `library_version` differs from what it returns now is refused, so a player never starts on figures they weren't shown.

"In id order" for the start goals means the order `LifeGoal` declares them: `save_big`, `debt_free`, `experience`. That is the order of the mockup and of this spec's Decisions, not alphabetical (decided by the human, 2026-12-02, during implementation).

The union tag is dropped from validation `loc` because `('body', 'action', 'start', 'life_goal')` would otherwise read as `action.start.life_goal`.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache`: expected clean.
- `cd backend && uv run python -m app.cli content check`: expected exit 0.
- `cd backend && uv run pytest` (compose db up, `APP_ENV=ci`): expected all pass.
- `cd frontend && npm run lint && npm run typecheck && npm test && npm run api:check`: expected clean.
- `docker compose up -d --build --wait && cd frontend && npx playwright test e2e/life-goal.spec.ts`: expected pass.

## Review Triage Log

Review 1 (2026-12-02): Blind Hunter (BH), Edge Case Hunter (EC), Verification Gap (VG). Routes: patch, defer, reject.

| # | Finding | Verdict | Evidence | Route |
|---|---------|---------|----------|-------|
| VG1 | `start_versions` has no test that would catch a wrong pick | medium | Pre-verified gap. Every test runs in `ci` with one unfrozen `v1` whose config is also `v1`, so inverting the env test, taking `frozen[0]` or returning `(name, name)` all stay green | patch |
| BH9 | `start_versions` and the startup `RuntimeError` are untested | medium | Same root cause as VG1 | patch (with VG1) |
| VG2 | `HjemStatus` has no test that a `409` refusal's chrome line reaches the screen | medium | Pre-verified gap. `game.test.ts` checks the store only, and `LifeGoalScreen.test.tsx` passes `chrome` as a prop | patch |
| VG2-o1 | «Spillet ble oppdatert på en annen enhet.» never reaches the player | medium | A `409` whose view names another playthrough switches `gateFor` to `setup`. `SetupPlaceholder` gets no `chrome`, and `FocusManager`'s heading `announce()` replaces the chrome announcement, so the spec's line is neither shown nor heard | patch |
| VG2-o2 / BH4 | The chrome line ignores the refusal code | low | `409 wrong_month` carries `state`, and the spec's rule ("a `409` with `state`… otherwise… «Tallene…»") covers it. `422 request_id_reused` can't come from this client: each action gets a new UUID and nothing is retried. The fix would add a branch | reject |
| EC1 / BH3 | The refetch after a `state: null` refusal ignores its own `401` or transport result | low | `sendAction` returns `"refetched"` whatever `getGame()` answers. A `401` there doesn't `reset()` or route (AD-18's 401 rule), and a transport failure shows nothing | patch |
| EC2 | `gateFor` sends `completed` to `hub` | false | The spec defines `gateFor` exactly this way, and no action completes a life in this build | reject |
| EC3 / BH5 | An `ended` row is a dead end on the start gate | false | Nothing ends a life in this build: there is no end-early action yet, and replacing an ended life is Story 4.6 | reject |
| EC4 | `crypto.randomUUID` is missing outside a secure context | low | The app runs on localhost and HTTPS (Caddy), and the spec mandates `crypto.randomUUID()`. The fix adds a fallback | reject |
| EC5 | `confirm()` doesn't catch a rejected `sendAction` | false | `sendAction` can reject only if EC4 happens: `monthFor("start")` doesn't throw and `send` catches transport errors | reject |
| EC6 | An `aborted` `getGame` leaves `/hjem` on «Laster …» | false | Only `reset()` aborts that request, and none of its callers (logout, deletion, sign-up, reset) runs while `/hjem` is loading | reject |
| EC7 | `{ nickname }` passes the check, but `render` leaves it as is | low | Needs an author typo that the content review would see. The fix adds a check | reject |
| EC8 | A stored pin missing from the content gives `500` on every GET | false | AD-7 never deletes a version folder, and CI fails if a frozen one goes. The loud failure is correct behaviour | reject |
| EC9 | `state_schema` ≤ 0 runs the wrong upgrade steps | false | Only the pipeline writes the document, always with `STATE_SCHEMA` = 1 | reject |
| EC10 | Two sections with one model class resolve to the first | low | A developer mistake at registration, visible in `kernel_order.txt`. The fix adds a guard | reject |
| EC11 | An action without `type` raises `KeyError`, not `KernelError` | false | It fails loudly at startup either way | reject |
| BH1 | `check_sections` lets a slice hook change the kernel's `core` | low | `if registration.owner in (owner, KERNEL): continue` exempts `core` for every handler, against AD-21's "touch only their own section". The fix is a direct correction | patch |
| BH2 | `add_action` isn't restricted to the kernel | low | No slice calls it, and the fix adds a guard | reject |
| BH6 | Sprint status says `in-progress` while the spec says `in-review` | false | Step 5 of the build moves sprint status to `review` | reject |
| BH7 | No session log for the implementation | false | `sesjonslogg` runs at the end of the session (CLAUDE.md) | reject |
| BH8 | No check for typed-in amounts in texts | medium | Real, but it predates this story: Story 2.1's text check (`_text_errors`) has no amount rule for events either, and `start` texts reuse it | defer |
| BH10 | The `state_schema.json` guard can be bypassed by regenerating | low | Bypassing it means deliberately running the regenerator, and the fix adds hashing machinery | reject |
| BH11 | Refusal logs carry no `user_id` | low | The spine's Errors row says "refusals are logged with `user_id` and `code`", but `_refuse` and `_not_logged_in` log only `code` | patch |
| BH12 | AD-13's `view()` signature is stale | low | The spine still reads `view(state, content, kernel, last_action_at, seen_disclosure_ids, nickname)`. The code takes `state | None` and `start_versions` (CLAUDE.md: update the source) | patch |
| BH13 | «Meny» stays live while saving | low | A save takes milliseconds, and leaving mid-request is harmless (`finally` unlocks, and the store takes the answer). The fix adds a branch | reject |
| BH14 | The picked goal survives a `game_changed` refusal | low | A resend carries the newly shown `library_version`, so the player can't start on figures they weren't shown. The fix adds an effect | reject |
| BH15 | The `HjemStatus` 401 test no longer checks that the store was cleared | low | The old test asserted `reset()` before `replace`, and the new one asserts neither the clear nor the order | patch |
| BH16 | `experience_price`'s source misstates the sum | low | Addendum #43 says "the trip still adds up to about NOK 57,000" (a total), but the source reads "plus hostels and daily costs of about NOK 57,000". Text-only, outside the fingerprint | patch |
| BH17 | Linear text lookup, and `KeyError` in `view()` | low / false | The scan covers 8 items (negligible). The `KeyError` is unreachable: `start_versions` reads its keys from the same content | reject |
