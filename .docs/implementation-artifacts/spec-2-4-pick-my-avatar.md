---
title: 'Story 2.4: Pick my avatar'
type: 'feature'
created: '2026-12-04'
status: 'done'
baseline_commit: '5068ed62a53dfc9ca019f8c5b882f3c538665fa3'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-2-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** After confirming a goal the player goes straight to the pengegave, and the mirror figure always wears the default blue hoodie. FR-10 (Extension) asks for a pick from preset looks, with nothing typed, before the pengegave (FR-10, FR-11, FR-9a «the goal is chosen before the avatar», NFR-7; AD-4, AD-13, AD-17, AD-21; UX-DR7, UX-DR21, UX-DR37).

**Approach:** A new derived step `setup_avatar` sits ahead of `setup_gift`. Surface 06 shows six preset looks that recolour the mirror figure live; confirming sends a new `avatar_choice` action through the pipeline, which stores the look in the `life` section. The view carries the look id, and every `Scene` sets `--sc-hoodie`/`--sc-hoodie-shade` from DESIGN's `scene-look-N-*` tokens.

**Decisions:**
- **Look ids and names in content:** `lists.yaml` gets `looks: [{id: look-1, name: Blå genser}, …]` in DESIGN's order: Blå, Gul, Grønn, Lilla, Svart, Rød genser (the spoken names from the UX language and accessibility reviews; the mockup's «Genser 1–6» are dropped). The content check requires exactly six, ids `look-1`…`look-6`.
- **Pending:** `setup_avatar` holds when the life is active, the goal is set, no look is stored and the gift isn't done. `setup_gift` then also needs a stored look. A local playthrough from Story 2.3 that is already past the gift never goes back to the look step and shows `look-1`; one still on `setup_gift` gets the look step first. So `STATE_SCHEMA` stays 1 and no data is cleared.
- **The pengegave is still drawn at the start** (goal confirm), never shown before surface 07; surface 06 shows no amount.
- **Refusals:** `avatar_choice` is `409 already_chosen` once its step is past (a look is stored, or the gift is done, or the life isn't active); an unknown look id is `422 invalid_option`. A new `409 wrong_step` is answered when an action's step isn't open yet (a `gift_choice` while `setup_avatar` is pending); `gift_choice` keeps `already_chosen` once the gift is done. Both carry the view in `state`.
- **Default look:** the view's look is `look-1` until one is stored, so the scene (and later the ending) use it; a look id the frontend doesn't know also falls back to `look-1`.
- **Surface 06:** full-screen setup step with the surface-05 top bar and «Meny», no timeline, the mirror (`selfie` art) with the nickname marker, h1 «Hvordan ser du ut?», the six looks as a single-choice radio group (legend «Utseende», each swatch named by its look name), and one confirm. Picking a look recolours the mirror at once (presentation only); while saving, the confirm reads «Lagrer …» and every look is aria-disabled (UX-DR21). Title «Utseende · LifeMode». The picked look's name shows as visible text under the swatches («Blå genser»), so the pick never rests on colour alone (WCAG 1.4.1). Six 48 px swatches don't fit one row at 320 px, so they sit in a 3 × 2 grid below 390 px and one row from there.
- **Swatch states (DESIGN focus ring, option-radio pattern):** each swatch has a 1.5 px `var(--color-ink)` outline so Gul keeps 3:1 against paper (WCAG 1.4.11; the mockup's `rgba` ring is banned by the lint rules). Checked: 2 px ink border plus a check mark (not colour alone). Keyboard focus: DESIGN's focus ring (`focus-visible`), visibly different from checked. Locked while saving: OptionRadio's pattern (`aria-disabled`, changes ignored), so arrow keys can't change the pick.
- **Preview is presentation, not a game value:** the picked look is local state started from `avatar.selected` and limited to ids in `avatar.looks`; surfaces 07 and 13 read `view.life.look`. `--sc-hoodie-line` stays navy for every look, as DESIGN defines it.
- **Flow and labels (decided by the human, 2026-12-04):** the look is its own step after the goal, as the story says (not the mockup's one screen). Surface 05's confirm becomes «Velg utseende →», and surface 06's confirm is «Start som 15-åring →», so each label says what comes next.
- **Initial selection (decided by the human, 2026-12-04):** `look-1` is preselected on surface 06 (the view's `selected`), so the confirm is live at once.
- **Spec size kept** at about 3,200 tokens, one story (decided by the human, 2026-12-04).
- **Gate change:** the setup gate's key includes `pending`, so going from look to gift moves focus to the new h1 and announces it.
- **Source updates in this branch:** spine line 74 (the look is a setup input, not a start input), line 138 (text kinds add `avatar`), line 346 (start hooks: `life` stores the goal; the look comes with `avatar_choice`) and the AD-13 409 row (`wrong_step`); PRD addendum's fixed lists (looks have id and spoken name) and Text schema (kind `avatar`, keys `heading`/`scene_alt`); the mockup's one-screen layout is not followed (recorded in the PR).

## Boundaries & Constraints

**Always:** the look is a player input validated by the engine against the pinned library; the frontend never computes a game value; colours only through `var(--sc-*)` tokens (the hex lint rule stays); one polite live region; every control ≥ the target minimum; the menu stays reachable over the gate (AD-17).

**Never:** free text for the avatar; storing `pending`; a look on the timeline's menu avatar (it stays the initial); the ending screen or the hub's scene (later stories); a state-schema bump or `clear-game-data`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Goal confirmed | `start` | `pending` `setup_avatar`, `view.avatar` set (`selected` `look-1`), `view.gift` null, `view.life.look` `look-1`, `state.life.look` null | N/A |
| Look confirmed | `avatar_choice{look:"look-3"}` on `setup_avatar` | `state.life.look` `look-3`, `pending` `setup_gift`, `result: {result_id: null}`, no result gate | N/A |
| Look again | `avatar_choice` after a look is stored | nothing changes | `409 already_chosen` + view |
| Step past, no look | `avatar_choice` on a 2.3 row past the gift, or a completed/ended row | nothing changes | `409 already_chosen` + view |
| Unknown look | `look:"look-7"` / `""` | nothing changes | `422 invalid_option` + view |
| Bad body | `look: null`, `look` omitted, `look: 3` (each tested apart) | nothing changes | `422 invalid_input`, field `action.look`, `state` null |
| Wrong month / id | `month: 2`; a foreign `playthrough_id`; no row | nothing changes | `409 wrong_month` / `409 game_changed` / `409 game_changed` |
| Reused id | a logged `request_id` with a different action | nothing changes | `422 request_id_reused` + view |
| Gift too early | `gift_choice` on `setup_avatar` | nothing changes | `409 wrong_step` + view |
| Replay | same `request_id` + same `avatar_choice` | `result: {result_id: null, replayed: true}`, applied once | N/A |
| Resume | log in again on `setup_avatar` | look step, no recap, goal not asked | N/A |
| 2.3 row past gift | `state.life.look` null, `gift_done` true | `pending` `none`, `view.life.look` `look-1` | N/A |

</frozen-after-approval>

## Code Map

**Engine and content**
- `backend/app/shared/engine/content_model.py` -- `LookId = Annotated[str, StringConstraints(pattern=r"^look-[1-6]$")]` (`Name` at `:91` rejects the hyphen); `ListedLook{id: LookId, name: Text}`; `Lists.looks` with a validator (exactly six, unique, in order `look-1`…`look-6`); `LibraryVersion.look_ids()`. `TextKind` (`:575`) adds `"avatar"`; `REQUIRED_TEXT_KEYS["avatar"] = ("heading", "scene_alt")`; `TEXT_KIND_PLACEHOLDERS["avatar"] = {nickname}`; `TEXT_KEY_PLACEHOLDERS` `("avatar","heading")` → none, `("avatar","scene_alt")` → `{nickname}`. Update the docstring's kind list (`:9-14`). `check.py:133-155` already walks nested `Text` and Lists (`:456`): add a test that a look name with a banned word fails, no code change.
- `content/library/v1/lists.yaml` -- the six looks; update the header comment. `content/library/v1/texts/T-017.yaml` (kind `avatar`, key `heading`, `placeholders: []`, «Hvordan ser du ut?») and `T-018.yaml` (key `scene_alt`, `placeholders: [nickname]`, «Speilet: {nickname} ser seg selv.»; no colour, since the preview recolours client-side).
- `backend/tests/content_fixtures.py`, `backend/app/shared/tests/engine_fixtures.py` -- looks and the two texts.
- `backend/app/shared/engine/facts.py` -- declare `avatar_done` (bool, default False).
- `backend/app/shared/engine/view.py:110-118` -- `PENDING_PRECEDENCE`: insert `setup_avatar` first (`active and life_goal and not avatar_done and not gift_done`), and `setup_gift` adds `avatar_done`. Fix the comment.
- `backend/app/shared/engine/refusals.py` + `backend/app/shared/api/errors.py` (`ErrorCode`, `MESSAGES`: «Det steget er ikke åpent ennå.», 409 tag, module docstring `:5-7`) -- `wrong_step`. `backend/app/shared/api/game.py:95-99` 409 description and docstring `:6-9`. Check `persistence/game.py`'s refusal mapping picks the tag up with no change.

**`life` slice** (reuse `gift.py`'s structure)
- `features/life/engine/section.py` -- `look: str | None = None`; fix docstring.
- `features/life/engine/avatar.py` (new) -- `AvatarChoiceAction{type: Literal["avatar_choice"], look: str}`; `apply_avatar_choice`: `already_chosen` if a look is stored, the gift is done or the life isn't active; `wrong_step` if pending isn't `setup_avatar` otherwise; `invalid_option` if `look not in ctx.content.look_ids()`, then store it. No ledger, choice record or result.
- `features/life/engine/gift.py:45-46` -- `wrong_step` when pending is `setup_avatar`, else today's `already_chosen`.
- `features/life/engine/facts.py` -- `provide_avatar_done`.
- `features/life/engine/view.py` -- `LifePart.look: str` (stored or `DEFAULT_LOOK = "look-1"`); `AvatarPart{heading, scene: SceneView, looks: [LookView{id, name}], selected: str}` built only on `setup_avatar`.
- `features/life/contrib.py` -- register action, fact `avatar_done` (order 25) and view part `avatar`.

**Shell / generated**
- `backend/tests/{kernel_order.txt,state_schema.json}`, `openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate. `LifeSection.look` is a defaulted new field (AD-21), so `uv run python -m tests.test_kernel` rewrites `state_schema.json` with no `STATE_SCHEMA` bump, as in Story 2.3; reword `test_kernel.py:5-7` and its assert message (`:70-72`) to say a defaulted new field needs no bump.
- `backend/tests/helpers.py` -- `avatar_body(...)` beside `gift_body` (`:97`).

**Frontend**
- `frontend/src/shared/ui/Scene/Scene.tsx` (+ test) -- `look?: string` prop; on the scene root set `--sc-hoodie: var(--sc-look-N-hoodie)` and `--sc-hoodie-shade: var(--sc-look-N-shade)` for a known `look-N` (1–6), else `look-1`.
- `GiftScreen.tsx`, `shared/ui/ResultView/ResultView.tsx` -- pass `view.life.look` to `Scene` (ResultView gets a `look` prop from `HjemStatus`).
- `frontend/src/features/life/AvatarScreen.tsx` (+ `.module.css`, test) -- surface 06; copy the top bar CSS from `LifeGoalScreen.module.css:9-33` (as `GiftScreen.module.css` does), `Button`, `sendAction({type:"avatar_choice", look}, view)`. Swatches: 48 px circles from mockup lines 476–479, colour via `var(--sc-look-N-hoodie)`, native radio inputs visually hidden; states as in Decisions.
- `frontend/src/app/(start)/hjem/HjemStatus.tsx` -- setup gate: `setup_avatar` + `view.avatar` → `AvatarScreen`, `setup_gift` + `view.gift` → `GiftScreen`; titles by pending; `gateKey` `setup:<pending>`. Update the header comment.
- `frontend/src/features/life/LifeGoalScreen.tsx` -- confirm label «Velg utseende» (with the arrow icon); fix the comment «The avatar joins it in Story 2.4».
- `frontend/src/shared/test/fixtures/envelopes.ts` -- `AVATAR_VIEW`; `avatar: null` and `life.look` on every other view (view parts are required-nullable in `schema.d.ts`).
- `frontend/e2e/avatar.spec.ts` (new), `gift.spec.ts`, `life-goal.spec.ts` -- pass through the look step.

## Tasks & Acceptance

**Execution:**
- [x] `content_model.py`, `lists.yaml`, `texts/T-017,T-018`, fixtures -- looks and `avatar` texts -- tests in `backend/tests/test_content_loader.py`: five looks, a wrong id, a duplicate, a missing `avatar` text key fail.
- [x] `engine/{facts,view,refusals}.py`, `api/{errors,game}.py` -- pending rows and `wrong_step` -- update `app/shared/tests/test_engine.py` (section list, pending table, view dump).
- [x] `features/life/engine/*`, `contrib.py` -- action, fact, view parts -- tests in `features/life/tests/`: every matrix row at engine level, `LifePart.look` default and stored, `avatar` part only on `setup_avatar`, and the 2.3-row case.
- [x] Existing tests this breaks, updated with the code they follow: `backend/tests/test_kernel.py:102` (`HANDLER_ACTIONS`: add `avatar_choice`; `gift_choice` must run on a state past the look); `features/life/tests/test_gift.py:44-52` (`_started` applies `avatar_choice` first); `test_life_engine.py:89` (pending after start); `app/shared/tests/test_engine.py:204` (facts need `avatar_done`); `app/shared/tests/test_content_model.py:263` (`Lists` needs `looks`); `tests/test_game_api.py:94,135,138,149` (life view/state shapes, `setup_gift`); `HjemStatus.test.tsx:58,115` and `LifeGoalScreen.test.tsx:55,68,76,83,133` (label); `e2e/gift.spec.ts:42`, `e2e/life-goal.spec.ts:47` (label and the look step).
- [x] `backend/tests/test_game_api.py` -- each matrix row over HTTP: refusals leave row and log unchanged, replay of `avatar_choice`, then the gift flow after a look; update `VALID_ACTIONS` and the start → `setup_gift` assumptions.
- [x] regenerate `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts`.
- [x] `Scene.tsx`, `ResultView.tsx`, `GiftScreen.tsx` -- look prop -- Vitest: the root's style holds the look's vars; unknown id → look-1.
- [x] `AvatarScreen.tsx`, `HjemStatus.tsx`, `LifeGoalScreen.tsx`, fixtures -- Vitest: six named radios in one group, picking recolours the scene before sending, confirm sends one request (double tap), «Lagrer …» and aria-disabled while pending, refusal shows the chrome line, the picked look's name shows as text, no text input on surface 06, focus/title/announcement on avatar → gift, and the result gate's scene gets `view.life.look`; update `HjemStatus.test.tsx`, `gateFor.test.ts`, `LifeGoalScreen.test.tsx`.
- [x] `frontend/e2e/avatar.spec.ts` -- sign up, goal, look step, reload (still the look step, «Blå genser» checked, goal not asked), tab through it at 320 px («Meny», the look group, the confirm), pick «Lilla genser», confirm, then on surface 07 and after a gift choice on surface 13 the scene's computed `--sc-hoodie` and `--sc-hoodie-shade` are look 4's colours (AC1, AC2; changed in code review from «Grønn genser» and the hoodie alone); axe, no horizontal scroll and one live region at 320/390/900/1280 px. Update `gift.spec.ts`/`life-goal.spec.ts`.
- [x] sources -- the spine and PRD addendum edits listed under Decisions.

**Acceptance Criteria:**
- Given surface 06 at 320 px, when I tab through it, then I reach «Meny», one radio group named «Utseende» with six looks named by colour, and the confirm; the scene is one image named by the engine's text alternative.
- Given I picked «Lilla genser» and confirmed, when surface 07 and then surface 13 show, then the mirror figure's hoodie uses `scene-look-4-*`.
- Given the repo content, when `content check` runs, then it exits 0 and the backend starts.

### Review Findings

Code review of PR #223 (2026-12-04; blind-hunter, edge-case-hunter, verification-gap, acceptance-auditor).

- [x] [Review][Patch] No test loads a Story 2.3-shaped document (no `life.look` key) — medium; the "no `STATE_SCHEMA` bump, nothing cleared" decision rests on it. The past-the-gift row is made by 2.4 code, so it already holds `"look": null`; and a 2.3 row still on `setup_gift` moving to `setup_avatar` has no API test. Fix: remove the key (`state #- '{life,look}'`) in the past-the-gift setup, and add a case that only removes it and expects `pending == "setup_avatar"`, then an accepted `avatar_choice` [backend/tests/test_game_api.py:591]
- [x] [Review][Patch] The e2e test checks neither AC1 nor AC2 as written — low. AC1's tab order at 320 px (the 3 × 2 grid) is only tabbed in jsdom; AC2 names «Lilla genser» → `scene-look-4-*`, but the e2e test picks «Grønn genser» and reads only `--sc-hoodie`, never `--sc-hoodie-shade` [frontend/e2e/avatar.spec.ts:82]
- [x] [Review][Patch] The `setup_gift`-without-`gift` fallback has no test (#214 asked for the branch to be tested); only `setup_avatar` without `avatar` is covered — low [frontend/src/app/(start)/hjem/HjemStatus.test.tsx]
- [x] [Review][Patch] EXPERIENCE.md row 06 puts prose in the mockup-anchor column; the anchor is still `#start`. Put `#start` back and move the "own step after 05" note to the description column — low [.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/EXPERIENCE.md:71]
- [x] [Review][Patch] The new deferred-work entry (shared top-bar/saving CSS) doesn't name its issue #222 — low [.docs/implementation-artifacts/deferred-work.md:102]
- [x] [Review][Defer] `wrong_step` is missing from Story 2.8's list of turn refusals that get the other-device notice [.docs/planning-artifacts/epics.md:1151] — deferred: the fix edits another story; Story 2.8 owns that notice and can add `wrong_step` when it is built

**Rejected:**
- edge-case-hunter: AvatarScreen's preview state isn't reset when another playthrough arrives on the same gate key — low: the six look ids are fixed content, so the kept pick is still a valid look the player chose; there is no new-life action yet.
- edge-case-hunter: `view.calendar` can be null on `setup_avatar`, so `monthFor` throws — false: `setup_avatar` needs an active life, and `view.py:253-254` builds the calendar whenever the core and pinned versions exist.
- blind-hunter: `epic-2-context.md` still says coral dot and "reconcile the spine" — low: no later story builds surface 06; the fix edits agent context.
- blind-hunter: the new confirm labels aren't in DESIGN/EXPERIENCE — false: the UX sources never held confirm labels; the human decision is recorded in this spec and the PR.
- blind-hunter: the silent hub fallback #214 asked to remove is still there — false as a player-facing bug: `setup_avatar` now has its own screen, and the engine always sends a step's part with it, so the fallback is unreachable (its missing test is the patch above).
- blind-hunter: `already_chosen` tells a 2.3 player or an ended life "you already chose" — rejected: the spec's Refusals decision names `already_chosen` for these cases; the fix would edit the spec.
- blind-hunter: the banned-word test was swapped for a year/month test — false: the content check has no banned-word list; the year/month rule is its only text rule, and `test_a_look_name_falls_under_the_year_and_month_rule` covers look names.
- blind-hunter + acceptance-auditor: empty Spec Change Log, token-count mismatch — rejected: the fix edits the spec under review.
- acceptance-auditor: the one-screen deviation can't be confirmed in the PR — false: PR #223's body records it («Mockupens ene skjerm følges ikke»).
- blind-hunter: `AvatarPart.selected` repeats `LifePart.look` — rejected: the spec's preview decision starts from `avatar.selected`.
- blind-hunter + acceptance-auditor: locked swatches have no `aria-describedby`, hover still changes the border, arrow keys move focus — rejected: the spec's Decision is OptionRadio's pattern, which behaves the same way; the lock lasts only while saving.

## Implementation Notes

- The swatches' native radios are visually hidden by covering the whole 48 px swatch at `opacity: 0` (`AvatarScreen.module.css` `.input`), not as a 1 px clipped input: with the clipped input, taps and Playwright's `.check()` landed on the swatch instead of the radio. The radio stays in the tab order and the arrow-key group.
- The frontend needs no `MESSAGES` entry for `wrong_step`: a refusal shows the server's own message (covered in `AvatarScreen.test.tsx`).

## Spec Change Log

## Review Triage Log

| # | Layer | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|---|
| 1 | blind-hunter, verification-gap | `avatar.py`'s `wrong_step` branch is unreachable, and the docstring presents it as a real path | low | Past `already_chosen`, the life is active with no look and no gift; the start always stores a goal, so `setup_avatar` is pending. Dead guard; the docstring misleads | patch (docstring says defensive guard) |
| 2 | blind-hunter | UX sources not updated: EXPERIENCE row 06 on `#start`, «Genser 1–6», surface-05 label, swatch selection pattern | low | EXPERIENCE.md:70-71 gives 05 and 06 the same route `#start`; DESIGN.md:227 gives the chosen radio coral, while swatches use an ink ring and a check mark. «Genser 1–6» and «Start som 15-åring» appear only in the mockup, not in DESIGN/EXPERIENCE (that part false). `epic-2-context.md` is a compiled cache, not a source | patch (EXPERIENCE row 06, DESIGN swatch sentence) |
| 3 | blind-hunter | Tracking documents disagree (sprint status vs spec, old session log) | false | Sprint status moves at step 5; the 970 log is the earlier spec session's record and correct for its time; the implementation log is written at session end; the human confirmed they own Story 2.4 | reject |
| 4 | blind-hunter | AvatarScreen.module.css is a third copy of the top bar and saving CSS | low | Real duplication, but the pattern predates this story (GiftScreen.module.css copies LifeGoalScreen), and the spec's code map asks for the copy | defer |
| 5 | blind-hunter | Look set hard-coded in several places (regexes, six swatch selectors, two `DEFAULT_LOOK`s) | low | FR-10 and DESIGN fix the set at exactly six hand-defined tokens; the fix is a refactor, and no one meets this in everyday use | reject |
| 6 | blind-hunter | Look fields in state and view are plain `str`, not `LookId` | low | Only the OpenAPI type is wider; values come only through the validated action. The fix touches the generated contracts | reject |
| 7 | blind-hunter | Content check doesn't require distinct look names | low | True, but the six names are authored once in the repo and reviewed; the fix adds a guard | reject |
| 8 | blind-hunter | `AvatarPart.selected` dead logic; the frontend fallback can send an unknown look when `looks` is empty | false | The content model requires exactly six looks, so `looks` is never empty; `selected` reads as the spec's decision (`look-1` preselected) | reject |
| 9 | blind-hunter | The new `test_kernel.py` policy isn't enforced by code | low | The assert logic is unchanged from before; the message names the other case ("any other shape change needs STATE_SCHEMA raised") as the spec asked. A mechanical check would be new complexity | reject |
| 10 | blind-hunter | The e2e "no amount" check `/kr/` is weak | false | `format_kroner` always writes «… kr», so no engine amount appears without it; a stray "kr" match would fail the test, not hide a bug | reject |
| 11 | blind-hunter | AvatarScreen has no network-failure or retry test | false | Retry with the same `request_id` and the transport message live in the shared `sendAction`, tested in `shared/api/game.test.ts`; AvatarScreen only calls it | reject |
| 12 | blind-hunter | The mirror's alt on 07/13 never mentions the look | low | The alt describes the scene and keeps the nickname; the intent doesn't ask for the colour in the alt, and the fix adds a placeholder and content keys | reject |
| 13 | blind-hunter | The HjemStatus "gift before look" test uses inconsistent `state_version`s | low | The store doesn't compare `state_version`, so the test exercises the real path; fixture-only cosmetics | reject |

## Design Notes

The look lives in `life` (the spine's slice map puts the avatar there) and is stored only by an action, like every player input (AD-4). `pending` stays derived: `avatar_done` is a fact from `life.look`, so the precedence table, not a stored step, decides what shows (AD-21). The look is applied by CSS variables on the scene root instead of `document.documentElement` (the mockup's way), so two scenes never fight and a test can read it from the element.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache` -- expected: clean.
- `cd backend && uv run python -m app.cli content check` -- expected: exit 0.
- `cd backend && uv run pytest` (compose db up, `APP_ENV=ci`) -- expected: all pass.
- `cd frontend && npm run lint && npm run lint:selftest && npm run format:check && npm run stylelint && npm run typecheck && npm run tokens:check && npm run api:check && npm test` (every step of the CI frontend job) -- expected: clean.
- `docker compose up -d --build --wait && cd frontend && npx playwright test e2e/avatar.spec.ts e2e/gift.spec.ts e2e/life-goal.spec.ts` -- expected: pass.
