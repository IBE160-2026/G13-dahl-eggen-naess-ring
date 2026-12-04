---
title: 'Story 2.4: Pick my avatar'
type: 'feature'
created: '2026-12-04'
status: 'done'
baseline_commit: 'faca8d2ac325dccc6eafc77ca2edf07b8b4e5fd2'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-2-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** After the goal, the player goes straight to the pengegave. There's no way to pick a look, and the mirror figure always wears the default hoodie (FR-10, FR-11, NFR-7; AD-4, AD-7, AD-13, AD-17, AD-21; UX-DR37).

**Approach:** A new setup step `setup_avatar` sits between the start and `setup_gift`. A `life` action `avatar_choice` stores one of six look ids from `lists.yaml`. Surface 06 shows six swatches that recolour the mirror live. Every `Scene` takes the stored look, or `look-1` while none is picked.

## Boundaries & Constraints

**Always:**
- **Pending:** a `setup_avatar` row goes ahead of `setup_gift` in `PENDING_PRECEDENCE`. It holds when the game is active, the goal is set, and both `avatar_done` and `gift_done` are false. `gift_done` is in the row so a 2.3 row that is already past the gift never goes back to the avatar step.
- **Action:** `{type: "avatar_choice", look: str}` (strict), registered with `add_action` and owned by `life`. The handler refuses before it writes anything:
  - `ActionRefused("already_chosen")` (409) when `pending` isn't `setup_avatar`
  - `ActionRefused("invalid_option")` (422) when `look` isn't in the pinned library's `lists.looks`

  On success it sets `LifeSection.look`. It writes no ledger entry, no choice record and no result, so `result_id` is `null`.
- `gift_choice` before the look is picked gets its existing `409 already_chosen`, because `pending` isn't `setup_gift`.
- **View:**
  - `LifePart.look` always holds a look id: the stored look, or `look-1` with no look or no row.
  - A new part `avatar`, non-null only while `pending` is `setup_avatar`, holds `heading`, `looks[{id, name}]` in list order, and `scene{alt, marker}`, where `marker` is the nickname.
  - All text comes from content texts (AD-13).
- **Scene:** `Scene` takes an optional `look`. It sets `--sc-hoodie` and `--sc-hoodie-shade` on its root to `var(--sc-<look>-hoodie)` and `var(--sc-<look>-shade)`. Anything that isn't `look-1`…`look-6` falls back to `look-1`. No hex values.
- **Surface 06:**
  - h1 from the view.
  - A `role="group"` labelled «Utseende» holding six 48 px toggle buttons with `aria-pressed` and names from the view.
  - The live mirror with the selected look, which starts at `view.life.look`.
  - One primary button «Videre».
  - Selection uses the ink border and coral ring, never colour alone. Changing it doesn't remount the group.
  - While saving, the button reads «Lagrer …» and keeps focus, and the swatches are `aria-disabled`.
- `look-1` is the default, and the default is used wherever no look is set.

**Never:**
- No typed input, no avatar on the hub, and no change to the nickname.
- No ledger or draw use in the avatar handler, and no hex in `.tsx`.
- No `STATE_SCHEMA` bump, because nothing is deployed (Story 1.9 is in backlog). This follows 2.3's precedent: regenerate `state_schema.json`, and clear local rows with `python -m app.cli clear-game-data` if needed.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Start | goal confirmed | `pending` `setup_avatar`; `avatar` part present; `gift` null; `life.look` `look-1` | N/A |
| Pick | `look-3`, month 1 | `200`, `result_id` null; `life.look` `look-3`; `pending` `setup_gift`; `avatar` null | N/A |
| Replay | same `request_id` + action | same view, `{null, replayed: true}`, nothing written | N/A |
| Twice | new `request_id` after picking | nothing written | `409 already_chosen` |
| Unknown look | `look-7`, `""` | nothing written | `422 invalid_option` |
| Bad body | `look: 3`, `null`, omitted | nothing written | `422 invalid_input`, field `action.look` |
| Gift first | `gift_choice` while `setup_avatar` | nothing written | `409 already_chosen` |
| Resume | `GET` before picking | `pending` `setup_avatar`, same gift amount kept in the state | N/A |

</frozen-after-approval>

## Code Map

**Backend (`backend/`)**
- `app/shared/engine/content_model.py`:
  - `LookId = Literal["look-1", …, "look-6"]` and `DEFAULT_LOOK = "look-1"`. The Literal ties content to DESIGN's six token pairs.
  - `Lists` (:259) gets `looks: list[LookId]`, unique and containing `DEFAULT_LOOK`.
  - `TextKind` (:575) adds `avatar`. `REQUIRED_TEXT_KEYS` gets `heading`, `scene_alt` and `look_name.look-1…6`. `TEXT_KIND_PLACEHOLDERS["avatar"]` is `{nickname}`; `scene_alt` uses `{nickname}`, and the others use none (`TEXT_KEY_PLACEHOLDERS`).
- `app/shared/engine/view.py:110`: the `setup_avatar` row, plus the precedence comment.
- `app/shared/engine/facts.py`: declare `avatar_done` (bool, default False).
- `app/features/life/engine/`:
  - `section.py:42`: `look: str | None = None`, and the docstring updated.
  - `avatar.py` (new): `AvatarChoiceAction` and `apply_avatar_choice`, copying the shape of `gift.py:31-94`.
  - `facts.py`: `provide_avatar_done` (`look is not None`).
  - `view.py`: `LifePart.look`, `AvatarLookView`, `AvatarPart`, `build_avatar` (like `build_gift` :123, with the text kind `avatar`), and `build_life` filling `look`.
- `app/features/life/contrib.py:20-34`: register the action, the fact `avatar_done` (order 40) and the view part `avatar`.
- `content/library/v1/lists.yaml`: `looks: [look-1 … look-6]` (update the comment at :2). `texts/T-017…`: `heading` «Hvordan ser du ut?», `scene_alt` «Speilet: {nickname} prøver ut et nytt utseende.» and `look_name.look-N` «Genser N».
- Fixtures: `backend/tests/content_fixtures.py` and `app/shared/tests/engine_fixtures.py` get the looks and the texts.
- Helpers: `tests/helpers.py:90` gets `pick_look(...)`, which `start_life` callers use before `gift_body`. `app/features/life/tests/test_gift.py:46` `_started` adds the avatar step.
- Asserts to follow: `tests/test_game_api.py:135`, `app/features/life/tests/test_life_engine.py:89` and `app/shared/tests/test_engine.py:194` (the pending table). Also `test_game_api.py:694` `VALID_ACTIONS` and `tests/test_kernel.py:102` `HANDLER_ACTIONS`.
- Regenerate:
  - `uv run python -m tests.test_kernel` (`kernel_order.txt`, `state_schema.json`)
  - `uv run python -m app.cli openapi --output ../openapi.json` with `APP_ENV=ci`
  - in `frontend/`, `npm run api:types`

**Frontend (`frontend/src/`)**
- `shared/ui/Scene/Scene.tsx:14`: the `look?: string` prop sets the two vars on `.scene` through a style object. Pass `view.life.look` from `features/life/GiftScreen.tsx:56` and `shared/ui/ResultView/ResultView.tsx:40` (a new `look` prop).
- `features/life/AvatarScreen.tsx` (+ `.module.css`, styles from mockup `index.html:88,476-479`): same header, «Meny» link and chrome line as `GiftScreen`. Sends `avatar_choice` through `sendAction`, where `monthFor` already returns `calendar.month`.
- `app/(start)/hjem/HjemStatus.tsx`: in the setup gate, branch on `view.pending`. `setup_avatar` with `view.avatar` gives `AvatarScreen` with the title «Utseende»; `setup_gift` gives `GiftScreen`. A missing part falls back to the hub (:69). `gateFor.ts` already maps `setup_avatar` to `setup`.
- `shared/test/fixtures/envelopes.ts:75`: add an `AVATAR_VIEW`/`AVATAR_ENVELOPE`. `SETUP_VIEW` gets `life.look`.
- e2e: `e2e/life-goal.spec.ts:59` now expects surface 06. `e2e/gift.spec.ts:30` `startLife()` picks a look.

**Sources**
- Spine: in the extension-point table, the `life` start hook stores the goal only, and the avatar is its own `life` action (`avatar_choice`). In AD-13's 409/422 rows, add `avatar_choice`.
- PRD `addendum.md`: the `looks` list and the text kind `avatar`.

## Tasks & Acceptance

**Execution:**
- [x] `content_model.py`, `lists.yaml`, `texts/T-017…T-024`, fixtures: the looks and texts. Tests in `tests/test_content_loader.py`:
  - a missing `look-1`
  - an unknown look id
  - a duplicate
  - a missing `look_name` text
- [x] `view.py` (shared), `facts.py`, the `life` engine and `contrib.py`: the step. Tests in `app/features/life/tests/test_avatar.py`:
  - the pending sequence: start → `setup_avatar` → pick → `setup_gift`
  - a 2.3-style state (gift done, no look) gives `none`
  - `life.look` is the default, then the stored look
  - the `avatar` part's texts and order
  - the refusals leave the state unchanged
- [x] Shell tests in `tests/test_game_api.py`: every I/O row, plus updates to the existing tests and helpers listed in the Code Map. Then regenerate `kernel_order.txt`, `state_schema.json`, `openapi.json` and `schema.d.ts`.
- [x] `Scene.tsx`, `ResultView.tsx`, `GiftScreen.tsx`, `AvatarScreen.tsx`, `HjemStatus.tsx`, fixtures. Vitest:
  - `Scene` sets the vars for `look-4` and falls back for `look-9`
  - 06 has six buttons, one with `aria-pressed="true"` that follows a click, and the scene's vars change
  - a double tap sends one request
  - focus and title on 06, then on 07 after the response
- [x] e2e `e2e/avatar.spec.ts`:
  - pick a goal, then reload on 06 (still 06, no recap)
  - pick «Genser 3», then «Videre»
  - on 07, the scene's computed `--sc-hoodie` equals `--sc-look-3-hoodie`
  - axe, at 320 and 1280 px

  Update `life-goal.spec.ts` and `gift.spec.ts` to match.
- [x] Sources: the spine and the PRD addendum, as listed in the Code Map. In `deferred-work.md`, note for Story 2.9 that seeded scripts must include `avatar_choice`.

**Acceptance Criteria:**
- Given surface 06, when I tab through it, then I reach six named toggle buttons and «Videre», nothing is typed, and the scene is one image whose name holds my nickname.
- Given a picked look, when 07 and later 13 show, then the mirror's hoodie uses that look's tokens.
- Given the repo content, when `content check` runs, then it exits 0 and the backend starts.

### Review Findings

Code review 2026-12-04 (`bmad-code-review`, branch diff against `origin/main`; Blind Hunter, Edge Case Hunter, Verification Gap, Acceptance Auditor).

- [x] [Review][Patch] The rebuilt Epic 2 context dropped constraints that 2.5–2.7 need (life span and quiet months, ledger calls, determinism and replay, marker fitting, timeline segments, the free option). It is also stale after 2.4: the text kinds lack `avatar`, the upgrade rule says "field" where spine:362 says "section", it claims arrow keys on 06, 2.4 is still "next", and the avatar label is garbled [.docs/implementation-artifacts/epic-2-context.md]
- [x] [Review][Patch] No test asserts 07's question «Hva gjør du med pengegaven?» any more; the assertions were removed from `HjemStatus.test.tsx` and `life-goal.spec.ts` [frontend/src/app/(start)/hjem/HjemStatus.test.tsx]
- [x] [Review][Patch] The hub fallback for `setup_gift` with no `gift` is untested, though `deferred-work.md` says it is tested [frontend/src/app/(start)/hjem/HjemStatus.test.tsx:236]
- [x] [Review][Patch] A refusal on 06 whose `state` has moved to `setup_gift` (another device picked first) is untested: the gate should switch to 07 with focus, title and the device line [frontend/src/app/(start)/hjem/HjemStatus.test.tsx]
- [x] [Review][Patch] The resume test checks only that the `gift` key is absent, not that the amount appears nowhere in the view on 06 [backend/tests/test_game_api.py]
- [x] [Review][Patch] `avatar.spec.ts` checks only 320 and 1280 px; the other setup specs use the shared `WIDTHS` (390 and 900 too, two columns from 860) [frontend/e2e/avatar.spec.ts:13]
- [x] [Review][Patch] Two edited comments aren't rewrapped (one over 100 columns, one leaving a short line) [frontend/src/shared/ui/ResultView/ResultView.tsx:2, frontend/src/app/(start)/hjem/HjemStatus.tsx:5]
- [x] [Review][Defer] FR-10 shows the avatar with money and wellbeing, but no follow-up names the story that passes `life.look` to the hub's mirror [deferred-work.md] — deferred: the hub has no scene until Story 2.6

Rejected:
- low: the hoodie outline (`--sc-hoodie-line`) stays navy for every look. DESIGN and the round 3 mockup (`applyLook`) recolour only hoodie and shade, so per-look outlines would be a new DESIGN token set.
- low: the local swatch selection on 06 carries over if a 409 brings another playthrough's avatar step. It is an unsaved preview of the player's own pick and is rare; a fix would add a reset branch.
- false: "`Scene.look` is required, but the spec says optional". The change is R8 in the Review Triage Log, and the fix would be to edit this spec.
- false: "spec `done` but sprint `review`". Build marks the spec done; the sprint entry stays `review` until the code review is through, which then sets it to `done`.
- false: "format:check and stylelint not run". Both ran in the verification chain, which stops on the first failure, and passed; the session log only lists a subset.
- low: the engine refusal tests don't compare the state before and after. The state is frozen and a refusal returns nothing; the shell tests compare the DB rows.
- low: AC1's tab order isn't tested by pressing Tab. These are plain `<button>`s in DOM order.
- false: the e2e test "doesn't check for no recap". The recap gate doesn't exist until Story 2.6, so there is nothing to check yet.
- low: the frontend `LOOKS`, the backend `LookId` and the tokens aren't tied by a test. All three are pinned to DESIGN's six fixed token pairs.

## Implementation Notes

- **Text keys may hold a hyphen after the dot.** `TextKey` was `^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)?$`, which refuses `look_name.look-1`. The part after the dot now allows a hyphen between word characters (`(-[a-z0-9_]+)*`, never leading, trailing or doubled; `content_model.py`), so the key names the look id as written. The PRD addendum's key row lists `look_name.<look>`.
- **Avatar texts are T-017…T-024**, after the gift and result texts, in v1 and in both test fixtures, so the ids the 2.1-2.3 tests name (T-009 and so on) stay put.
- **Each setup step is its own gate for focus.** `gateFor` still answers `setup` for both steps, but `HjemStatus` keys the focus manager on `setup:<pending>`, so moving from 06 to 07 moves focus to 07's h1, sets «Pengegave · LifeMode» and announces it. The setup title is «Utseende» while `pending` is `setup_avatar` with an `avatar` part, else «Pengegave».
- **`Scene` always sets the two vars** (look-1's tokens when `look` is left out or unknown) and carries `data-testid="scene"` for the tests.

## Spec Change Log

## Review Triage Log

Review 1 (2026-12-04): Blind Hunter, Edge Case Hunter, Verification Gap.

| # | Layer | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|---|
| R1 | edge | `life.look` changes the state shape with no `STATE_SCHEMA` bump | false | The frozen Never rules out the bump (nothing deployed, 2.3 precedent); `test_kernel` passes with the regenerated `state_schema.json` | rejected |
| R2 | edge | An old frontend on a new backend falls back to the hub on `setup_avatar` | false | Nothing is deployed (1.9 in backlog), and compose builds both images together | rejected |
| R3 | gap | 06's refusal line, transport line, 401 redirect and the other-device case are untested | medium | Pre-verified: no test starts from `AVATAR_ENVELOPE` for a failure | patch |
| R4 | gap | The swatch colours are never asserted | low | Pre-verified; the fix is one assertion per swatch | patch |
| R5 | blind | The spine's AD-7 `texts/` list lacks the `avatar` kind | medium | `ARCHITECTURE-SPINE.md:138` names only start, gift and result | patch |
| R6 | blind | `epic-2-context.md` still notes the spine conflict this change resolved | low | The One pipeline bullet quotes the old start-hook row | patch |
| R7 | blind | `sprint-status.yaml` says in-progress while the spec is in-review | false | Step 5 syncs the sprint status when the story is presented | rejected |
| R8 | blind | `Scene.look` is optional, so later callers (2.5, 4.4) can silently show look-1 | low | The fix is a type change; all three callers already pass it | patch |
| R9 | blind | The six look ids are typed `str` in the view and action, so OpenAPI has no enum | low | The action must stay `str` so `look-7` is `invalid_option` per the matrix; both lists are pinned to DESIGN's six token pairs | rejected |
| R10 | blind | `AvatarScreen.swatchStyle` repeats Scene's fallback rule | low | Two copies of the look→token rule; the fix is reusing one exported helper | patch |
| R11 | blind | A focused swatch looks like the selected one | medium | `global.css:108` ring matches DESIGN's selected treatment; a DESIGN-level change | defer |
| R12 | blind | No forced-colors block: in High Contrast all swatches look alike and selection vanishes | medium | `OptionRadio.module.css:82` is the precedent; `AvatarScreen.module.css` has none | patch |
| R13 | blind | «Genser N» names no colour | low | Matches the mockup; content text the group owns and can reword | rejected |
| R14 | blind | `look_name.*` is required for all six ids, even ones a library leaves out | low | UX fixes six looks; no library lists fewer | rejected |
| R15 | blind | The `TextKey` regex now lets any key end in hyphens | low | `chip.--` passes; a direct pattern correction | patch |
| R16 | blind | The engine refusal tests assert on the never-reassigned frozen input | low | `section(started, …)` in `test_avatar.py:136` is vacuous; deleting it is direct | patch |
| R17 | blind | e2e: the no-amount check and the preview token check can pass vacuously; 13 is not covered | low | `avatar.spec.ts` checks only `/pengegave/i` and never asserts a non-empty token on 06; the AC names 13 | patch |
| R18 | blind | `gift_choice` before the look gets `already_chosen`, whose message is untrue | low | The frozen I/O matrix (Gift first) sets this code; only a crafted client reaches it | rejected |
| R19 | blind | `AvatarScreen.module.css` copies the top-bar CSS of 05/07/13 | low | An existing pattern across screens; a shared header is a refactor beyond a direct fix | rejected |
| R20 | blind | An API test hard-codes the marker «Mak» but derives the alt from the fixture | low | `test_game_api.py:529`; a direct fix | patch |

## Design Notes

- **Why `gift_done` is in the avatar row:** it keeps local 2.3 rows playable without an upgrade step, and it matches the start order (goal → avatar → gift).
- **Why the look is a Literal:** a look id has to name an existing token pair, so a free string in content could break the scene silently. AD-7's list still owns the order and the set.
- **Texts:** «Videre» and «Utseende» are frontend literals, like 05's «Start som 15-åring». The heading and the swatch names come from content. The group can change any of these texts later.

## Verification

**Commands:**
- `cd backend && uv run pytest` -- all pass
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache` -- clean
- `cd backend && uv run python -m app.cli content check` -- exit 0
- `cd frontend && npm run lint && npm run format:check && npm run stylelint && npm run typecheck && npm test` -- all pass
- `cd frontend && npm run api:check` -- schema in sync
- `cd frontend && npx playwright test e2e/avatar.spec.ts e2e/gift.spec.ts e2e/life-goal.spec.ts` -- pass (needs the compose stack)
