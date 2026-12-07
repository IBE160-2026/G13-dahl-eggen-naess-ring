---
title: 'Story 2.7: See how I am doing'
type: 'feature'
created: '2026-12-07'
status: 'done'
baseline_commit: '950f56c2115d6b91abc2e6a5568a810b2bcff003'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-2-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Every option stores a stress and social-life effect, but nothing applies it, and the player never sees their wellbeing. So choices seem to change only money. Story 2.7 adds rule 12's wellbeing step to continue, the wellbeing tile on the hub, and the wellbeing chip on a result (FR-33, FR-13, FR-49; AD-1, AD-4, AD-9, AD-13, AD-16, AD-21; UX-DR13).

**Approach:** `shared/engine/wellbeing.py` is the one writer of the usual stress and social life and the store of each closed month's figures. Its pure rule 12 function runs as a kernel step after `planned_activities`, and the view calls the same function for the open month. `life` adds a `wellbeing` view part with `{value, band}` figures and engine texts. The hub shows it as the tile, and `render_result` adds a chip per non-zero part.

**Decisions:**
- **Rule 12 in full, inputs as built:** the pure function takes every rule 12 input (weekly hours, spending level, debt interest, a postponed family-loan instalment, crisis, activities) and is tested against worked examples 17a and 26. The step passes what exists now: school hours from rule 11 (30 h in school months: months 1-18 and 20-54, July excepted), work hours 0, and the month's choice effects. Every other input is off. Later stories feed their own.
- **Order:** the month's choice effects, then the rows in rule 12's order (spending; debt interest +5; free time under 50: +5 stress and −5 social; social under 20: +5; postponed instalment +5; each rise stops at 50 and never lowers stress; crisis +10 with no stop), then the fall of 5 (not below 20) when no rise's condition held (a rise whose condition holds blocks the fall even when the stop at 50 makes it add 0; crisis counts as a rise; a choice effect never does), then 0-100 on each part. Activities after that count for the month only: each within ±10, their sum capped at ±15 per part, then 0-100. Weekly hours are the month's hours × 12/52, kept exact (`Fraction`), and free time is rounded half up once. Score = weights × (100 − stress, free time, social), rounded half up (rule 2).
- **Start values:** the section stores `None` until the first step. `None` reads as config's start values, so a game started before this story needs no upgrade step. Adding the section with defaults needs none either (the rule in `tests/test_kernel.py`, as `ledger.closed` in 2.6).
- **Open month in the view:** the figures are this month's rule 12 result, choices included, computed but not stored. A choice moves the tile before continue. A completed life shows month 60's stored figures; an ended life (end early) has no `wellbeing` part.
- **Average (decided by the human, 2026-12-07):** over the closed months from 19 (19..M−1), rounded half up and banded; `null` until month 19 is closed, so it first shows on month 20's hub. This follows FR-33, the spine (AD-13 «null until month 19 is calculated») and EXPERIENCE; the epic's «from month 19» is reworded to match in the same PR.
- **Bands:** one engine function sets `bad` (v < threshold), `good` (v ≥ threshold + offset) and `warn` otherwise. For stress, v = 100 − stress, while `value` stays the raw stress.
- **Tile (DESIGN «Wellbeing tile», mockup V.hjem):** «Trivsel» with an (i) that opens a sheet on the trivselsmål; the score «/100» with a pill (dot and word); three bars (Stress, Fritid, Sosialt), each with a dot, its value and a word. The footer reads «Trivselsmålet er 50.», with «Snittet ditt er n.» in front once month 19 is closed. The evenings sentence comes with Story 6.1, and «Vanligvis n» with 6.2. The tile is full width under «Denne måneden» until Epic 3's bank tile sits beside it. Every word comes from a new text kind, `wellbeing`, as drafts the group may polish. The dot is `aria-hidden`, and the word is always there.
- **Chip:** one per non-zero part, kinds `stress` and `social`, «Stress −2», «Sosialt +4» (U+2212 or +), with a neutral key colour. A part of 0 gets no chip, and both 0 gives none (decided by the human, 2026-12-07; the mockup's «Stress uendret» is dropped, and DESIGN/EXPERIENCE say so in the same PR). It shows on every result rendered from now on, the pengegave's included.
- **One writer, called once:** `event.py` and `gift.py` stay as they are (the choice record keeps the effect). At continue, `apply_month` writes the usual stress and social once from `rule12`, appends the month's figures, and calls `wellbeing.add(state, part, delta, cause)` once per choice record of month M with the option's effect before clamping. `add` keeps a running stress and social total per `choice:<seq>` cause, for FR-42's ranking later; the cause-link check reads it. The spine's `scope` argument comes with activities (Story 6.2).
- **Old games:** a game started before this story has no stored months before it; the average is over the months stored, as the spine's partial window for `lowest_available_from_49`. Only development data can hit this.

## Boundaries & Constraints

**Always:** the engine stays pure (AD-1); only `wellbeing.py` writes the parts; the view and the step use one rule 12 function, and the frontend never computes or bands a figure (AD-13); refusals before the first write; colours only from tokens (`status-*` for wellbeing only); nothing by colour alone.

**Never:** work hours, the spending level, debt interest, crises or activities as real inputs (Epics 3, 6 and 7); «Vanligvis n», usual values with no band, or the evenings sentence (Stories 6.1 and 6.2); the year-end or ending averages (Epic 4); «Hvorfor?» (Epic 9); any wellbeing in the view before the pick.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Start month | goal save_big, month 1, gift option stress 0, social 0 | tile 80: stress 20 good, free time 100 good, social 60 good; average null | N/A |
| Choice applied | month 4 from 20/60, option stress +3, social −5; continue | usual stress 20 (23, then the fall: a choice is no rise), social 55 stored; month 4's figures appended | N/A |
| Choice from 30 | stress 30, option +3 | 28 | N/A |
| Fall back to 20 | stress 30, no rise | 25, and 20 at the lowest | N/A |
| Social under 20 | social 22, option −5 | social 17, stress +5 (stops at 50) | N/A |
| Clamp | stress 95, option +20 | 100 (115, falls to 110, then clamps; clamping first would give 95) | N/A |
| Rise at the stop | stress 50 + debt interest / 60 + debt interest | 50 / 60, no fall | N/A |
| Crisis | stress 30 + crisis / 48 + crisis | 40 / 58, no stop at 50 | N/A |
| Worked example 17a | each row's inputs | each row's stress, free time, social and score | test fails on a difference |
| Worked example 26 | cases a, b and none | 74, 73, 68; December starts at 25/55 | test fails on a difference |
| Bands | threshold 50, offset 10 | 49 bad, 50 warn, 59 warn, 60 good; stress 41 warn, 40 good | N/A |
| Average | month 19 open / month 20 open / month 21 open | null / month 19's score / round-half-up mean of 19 and 20 | N/A |
| Completed | after month 60 | month 60's stored figures, not recomputed | N/A |
| No goal yet | before the goal step, or no row | `wellbeing` part null | N/A |

</frozen-after-approval>

## Code Map

**Engine** (`backend/app/shared/engine/`)
- `wellbeing.py` (new): `WellbeingSection` (`stress`, `social`: `int | None`; `months: list[MonthWellbeing]` with month, stress, free_time, social, score; `choice_totals: dict[str, PartTotals]`), `usual()`, `MonthInputs`, `rule12()`, `month_figures(state, config, facts, month)`, `add()`, `apply_month(state, ctx, month)` (the step), `band()`, `average_from_19()`. `Decimal` with `ROUND_HALF_UP`; weights are `Rate` (`content_model.py:88`) in `WellbeingWeights` (`:139`). The figures are `wellbeing_*` (`content_model.py:165-170`, `content/config/{v1,test-v1}/figures.yaml:47-86`).
- `kernel.py:54-60` adds `("wellbeing", WellbeingSection, CORE_SECTION_ORDER + 6)` to `KERNEL_SECTIONS`. `MONTH_STEPS` `:74-88` adds `(CONTINUE, KERNEL_STEP, "wellbeing")` after `planned_activities`, and the comment `:66-72` says so. `pipeline.py:95-102` `_kernel_step` gets a `wellbeing` branch.
- `causes.py:22-34` yields `wellbeing.choice_totals` keys.
- `view.py`: `ChipKind`/`CHIP_KINDS` `:83-85` add `stress` and `social`, and the `amount` comment covers points. `render_result` `:294` takes the entry's `ChoiceRecord` (look it up by `entry.choice` in `ChoicesSection`; its caller `:377-380` passes it) and adds the chips after the money chips. `format.py` gets `format_points(int)` («+4», «−2», «0»).
- `content_model.py:679-758`: `TextKind` adds `wellbeing`; `REQUIRED_TEXT_KEYS` adds the result keys `chip.stress` and `chip.social` (placeholder `points`) and the wellbeing keys `label`, `info_label`, `info_title`, `info_body` (`threshold`), `part.{stress,free_time,social}`, `score.{good,warn,bad}`, `level.{good,warn,bad}`, `stress.{good,warn,bad}`, `footer.threshold` (`threshold`), `footer.average` (`average`); placeholders in both tables. `content/library/v1/lists.yaml:55` adds `points`, `threshold` and `average`.
- `content/library/v1/texts/T-034…` (new): one file per key, written as in T-029. The wording comes from the mockup (`index.html:734`, `:741-748`, `:1224`) and EXPERIENCE `:195`.

**`life`** (`backend/app/features/life/`)
- `engine/view.py`: `WellbeingFigure {value, band, word}`, `WellbeingPart` (label, info texts, score, stress, free_time, social, part labels, average: figure or null, footer), `build_wellbeing(vctx)`: null with no state, no goal, or status `ended`; `completed` reads month 60's stored figures.
- `contrib.py:80`: `builder.add_view_part("wellbeing", WellbeingPart, build_wellbeing)`.

**Generated:** `backend/tests/{kernel_order.txt,state_schema.json}` (`uv run python -m tests.test_kernel`), `openapi.json`, `frontend/src/shared/api/schema.d.ts` (`npm run api:types`).

**Frontend** (`frontend/src/`)
- `features/life/WellbeingTile.tsx` + `.module.css` (new): mockup CSS `index.html:229-247` (`.tile`, `.bars`, `.bar`, `.sdot`, `.pill`, `.wb-foot`) on tokens (`--color-status-*`, `--color-status-*-soft`, `--font-amount-*`, `--font-pill-*`, `--color-hairline-soft`). The tile is a `<section aria-labelledby>` with «Trivsel» as its h2, a sibling of «Denne måneden»; it is not a link, so no hover outline. Each bar is plain text (label, then value and word) with the dot `aria-hidden`, the pill's dot too; the warn dot keeps the mockup's inset ring (`index.html:240`); the bar track is decorative. The (i) is a 24px button, `aria-haspopup="dialog"`, labelled with `info_label`, and opens `shared/ui/Sheet`.
- `shared/ui/Icon/Icon.tsx`: add `info`. `app/(start)/hjem/Hub.tsx:65-68`: render the tile after the month section when `view.wellbeing` is set.
- `shared/ui/ResultView/ResultView.module.css:42-50`: `stress` and `social` keep the neutral key (no rule needed; check it).
- Fixtures `shared/test/fixtures/envelopes.ts` (`HUB_VIEW` `:176`, `QUIET_VIEW` `:297`, `COMPLETED_VIEW` `:367`, every `PlayerView` gets `wellbeing`). Tests: `Hub.test.tsx`, new `WellbeingTile.test.tsx`, `ResultView.test.tsx`. E2E: `frontend/e2e/continue.spec.ts`.

**Tests (backend):** `app/shared/tests/test_wellbeing.py` (new); `app/shared/tests/test_month_loop.py` (the step in continue); `tests/test_game_api.py:1006-1007` and `app/features/life/tests/test_event.py:126-131` search the whole view for "stress"/"social" and will fail on the new part and chip kinds: rewrite them to check that the event part's options carry no stress or social field; `app/features/life/tests/test_life_engine.py` (the view part); `tests/test_game_api.py` (the hub view over HTTP); `tests/test_replay.py` stays green.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/shared/engine/wellbeing.py`, `kernel.py`, `pipeline.py`, `causes.py` -- the section, rule 12, the step, bands, average, `add` -- the writer.
- [x] `backend/app/shared/engine/{view,format,content_model}.py`, `content/library/v1/{lists.yaml,texts/}` -- the chips, `format_points`, the text kind and texts -- engine text.
- [x] `backend/app/features/life/engine/view.py`, `contrib.py` -- the `wellbeing` part -- the view.
- [x] `backend/app/shared/tests/test_wellbeing.py` -- every matrix row, 17a row by row, 26 a/b/none, each rise's stop at 50, crisis with no stop, the spending rows, rule 11's school months (7, 18, 19, 20, 54, 55) -- rule 12.
- [x] Backend tests -- continue stores the month and the usual values; replay equal; the view part (null cases, completed, average); the chips (both, one, none, the pengegave); cause links; regenerated golden files and contracts.
- [x] `frontend/src/features/life/WellbeingTile.tsx`, `Hub.tsx`, `Icon.tsx`, fixtures -- the tile, (i) and sheet -- UX-DR13.
- [x] Vitest -- the tile shows the score, pill word, three parts with words, the footer with and without the average; the (i) opens the sheet and focus returns; the hub with no `wellbeing` shows no tile; result chips render with unique keys.
- [x] `frontend/e2e/continue.spec.ts` -- through the gift: the tile on the hub; after April's choice, the result's wellbeing chip; axe and no horizontal scroll at 320/390/900/1280 px.
- [x] Sources -- `epics.md` Story 2.7 (the average once month 19 is closed); EXPERIENCE and DESIGN (no chip for a 0 part; the tile until Epic 3 and 6.1: footer and full width) and the spine (AD-21's continue phase lists the kernel step `wellbeing`; `add` without `scope` until 6.2; AD-4: until 6.x the view calls `month_figures` directly, and 6.x keeps one path when it runs `apply_plan` on a copy); `sprint-status.yaml` `2-7` → `in-progress`, then `review`.

**Acceptance Criteria:**
- Given a month is open, when the hub loads, then the wellbeing tile shows the score out of 100 with its pill and the three parts, each with a bar, a dot and a word, all from the view.
- Given a hub at 320 px, when the tile shows, then the pill sits beside the score, or wraps under it when the tile is too narrow for both (DESIGN «Wellbeing tile»), and there is no horizontal scroll.
- Given the repo, when backend and frontend checks run, then all pass and the generated files are current.

### Review Findings

Code review of PR #270, 2026-12-07 (Blind Hunter, Edge Case Hunter, Verification Gap, Acceptance Auditor; findings that repeat a rejection in the Review Triage Log were dropped unless they brought new evidence, per retro action A4).

- [x] [Review][Decision] Rule 12's monthly changes and the activity caps are hard-coded — PRD FR-33 and the epic's Story 2.7 AC want them in config. Decided by the human (2026-12-07): move them now. They are the config figures `wellbeing_changes` (rise 5, stop 50, crisis 10, fall 5, floor 20, spending 2, free time under 50: 5, social under 20) and `wellbeing_activity_limits` (each 10, total 15) in `content/config/{v1,test-v1}/figures.yaml`, with a new Rule Set v1 row «Wellbeing monthly changes»; `rule12` takes them as arguments, and tests with other sizes prove they are read.
- [x] [Review][Patch] e2e `event.spec.ts` fails in CI in all three browsers: the whole-view check for «stress»/«social» now hits the `wellbeing` part [frontend/e2e/event.spec.ts:69]
- [x] [Review][Patch] The band offset is never tested with a value other than 10 (triage #21 covered only the threshold); add a test with `wellbeing_band_offset=5` where social 55 turns `good` [backend/app/features/life/tests/test_life_engine.py:221]
- [x] [Review][Patch] `test_gift.py` lost its whole-view FR-13 check; search the view without `wellbeing` and `results`, as triage #6 did for `test_event.py` and `test_game_api.py` [backend/app/features/life/tests/test_gift.py:139]
- [x] [Review][Patch] Spine AD-21 row still says `add` «is the one writer of its three parts», and the new note says it is called «once per choice»; the code writes the usual values and months in `apply_month`, and `add` keeps only `choice_totals`, once per choice per part [.docs/planning-artifacts/architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md:38]
- [x] [Review][Patch] Spine AD-4: «Until Epic 6 builds `apply_plan` (Story 2.7)» reads as if 2.7 builds `apply_plan`; move the story reference [.docs/planning-artifacts/architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md:92]
- [x] [Review][Patch] The pill's font size is 13px, but DESIGN `status-pill` uses `{typography.pill}` (15px); use `var(--font-pill-size)` [frontend/src/features/life/WellbeingTile.module.css:78]
- [x] [Review][Patch] The module docstring breaks mid-sentence and stacks two parentheticals: «… `wellbeing`\n(Story 2.7) (PRD addendum «Event …»; reflow it [backend/app/shared/engine/content_model.py:12]

**Rejected:**
- false: `apply_month` run twice for one month: same claim as triage #1; continue runs the step once per month.
- false: the result view drops chips when a choice has no record: same claim as triage #3; `causes.py` flags it.
- false: wellbeing is in the view before the pick: the matrix's «Start month» and «No goal yet» rows define a month-1 tile; «before the pick» is about the options' effects (FR-13), and no option effect leaks.
- false: the spec says `done` while sprint-status says `review`: this is the convention (Story 2.5's spec was `done` in its story commit, and sprint-status goes to `done` after the merge).
- false: the diff under review is incomplete: the generated files and the spec were left out on purpose, and `ResultView.tsx`'s only change is the comment.
- low: nothing enforces that only `wellbeing.py` writes the section: the kernel's non-core sections are open to handlers by design (AD-21, as for the ledger), and no handler writes it.
- low: games started before 2.7 restart from start values and have a partial average: the spec's «Old games» decision; only development data.
- low: a chip («Stress +4») can disagree with the tile when the fall of 5 swallows the choice: the spec's chip and order decisions (a choice never counts as a rise); fixing it would change the spec. Worth raising with the group before the playtest.
- low: the average's band and word are sent but not shown: the Code Map defines `average` as a figure, and the spec's footer shows only the number.
- low: the wellbeing chips share the «saved» chip's neutral key: the spec's choice, as in triage #11.
- low: T-039 implies wellbeing alone wins the life: same text as triage #13; the texts are drafts the group polishes.
- low: «Skjønner» is a frontend constant: noted in Implementation Notes, like the hub's other chrome; a text key adds content and contract for no visible change.
- low: `LAST_MONTH_VIEW` has month 1's wellbeing: the tile ignores status, and the footer with the average is tested.
- low: a screen reader reads «80/100» as «80 skråstrek 100»: still understandable, and the fix needs a visually-hidden helper the frontend doesn't have yet.

## Implementation Notes

- Implemented by a fresh subagent from this spec. Verified afterwards: ruff, lint-imports, `content check` (exit 0, 4 old warnings), full `pytest` (1198 passed), frontend lint, format, `tsc`, `vitest` (442 passed), `api:check`, and the generated files regenerate unchanged. `e2e/continue.spec.ts` passed in chromium, webkit and firefox; the full e2e suite was not run (sign-up rate limit, 429).
- The (i) is opened by keyboard in e2e, because WebKit's click doesn't focus a button, so `Sheet` has no opener to return focus to. This gap is in the shared `Sheet`, not new here.
- The sheet's «Skjønner» is a frontend constant, like the hub's other chrome; `info_body` names the ages 16 and 20 as content text.

## Spec Change Log

- 2026-12-07, code review of PR #270: rule 12's monthly changes and the activity caps move from constants in `wellbeing.py` to config (`wellbeing_changes`, `wellbeing_activity_limits`), as FR-33 and the epic AC say (decided by the human). The spine's AD-21 row now says so, and the Rule Set v1 parameter table gets the row «Wellbeing monthly changes». KEEP: v1's values are unchanged, so worked examples 17a and 26 give the same figures.
- 2026-12-07, implementation check: the 320 px criterion said the pill always wraps under the score. That assumed the mockup's half-width tile beside the bank tile; the tile is full width until Epic 3 (Decisions), and in the mockup the tile is full width below 360 px too, so «82/100 · Det går bra» fits on one line. DESIGN says the pill wraps «when the tile is narrow», and the CSS does that (`flex-wrap`). The criterion now says so. KEEP: no horizontal scroll at 320 px.
- 2026-12-07, implementation check: added a test that a choice with stress and social both 0 gets no wellbeing chip (matrix: chips «none»), `test_event.py`.

## Review Triage Log

| # | Layer | Location | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|---|---|
| 1 | edge, blind | `wellbeing.py` `apply_month` | The step for a month already stored appends it twice and double-counts choice totals | false | reject | Continue runs the step once for M and then opens M + 1 in the same action; replay re-runs from the start state, so no path runs the step twice for one month |
| 2 | edge | `wellbeing.py` `stored_month` | Two stored copies of month 60 read the stale one | false | reject | Depends on #1, which can't happen |
| 3 | edge | `engine/view.py` `render_result` | A result whose choice has no record drops its wellbeing chips silently | false | reject | `causes.py` already flags `results[id].choice` with no choice record, and the engine tests run the cause-link check after every effect |
| 4 | edge, blind | `e2e/continue.spec.ts:161` | The «at least one wellbeing chip» check fails if April's option has stress 0 and social 0 | low | reject | No option in library v1 is 0/0 (checked); adding one would fail loudly with a clear message, and a conditional check would weaken the test |
| 5 | edge | `wellbeing.py` `apply_month` | `add` is called per part, not once per choice | false | reject | `add(state, part, delta, cause)` takes a part, as the spec's signature says; once per record per part is the spec's meaning |
| 6 | edge | `test_event.py`, `test_game_api.py` | The FR-13 check was narrowed from the whole view to the event part, so a leak into another part is missed | low | patch | Direct test fix: search the view without `wellbeing` and `results` |
| 7 | blind | `wellbeing.py` `_half_up` | Negative halves round one way for `Fraction` and another for `Decimal` | low | reject | The only negative input is free time before its 0-100 clamp, where both give 0; scores and averages are never negative |
| 8 | blind | `engine/view.py`, `test_life_engine.py` | No test checks that the open month's tile equals what continue stores | low | patch | Holds by construction today (one function); a test guards AD-4's one path for 6.x |
| 9 | blind | `wellbeing.py` `school_hours` | Calendar month is computed twice (here and `calendar_for`) | low | reject | Month 1 is always January (config has only `start_year`), and rule 11 is defined on game months; no caller diverges |
| 10 | blind | `engine/view.py` `ChipView.amount` | `amount` holds kroner or points with no schema marker | low | reject | The spec chose to widen the comment; the frontend shows `text` only and never sums amounts |
| 11 | blind | `ResultView.tsx` header | The comment lists only saved, spent, received | low | patch | Direct comment correction; the neutral key for `stress`/`social` is the spec's choice |
| 12 | blind | `life/engine/view.py` `build_wellbeing` | The footer joins two texts in code, and numbers go through `str()` | low | reject | The spec defines the footer as «Snittet ditt er n.» in front of «Trivselsmålet er 50.»; whole numbers under 100 need no grouping |
| 13 | blind | `texts/T-039.yaml` | The sheet text hard-codes 16 and 20 and promises a result | low | reject | The text is the approved mockup's copy word for word (`mockups/index.html:1224`), a draft for the group to polish |
| 14 | blind | `format.py` `format_points` | No direct unit test | low | patch | Direct test addition, as for `format_kroner` |
| 15 | blind | `e2e/continue.spec.ts` | Axe never sees the bad band | low | reject | The tile uses the shared `status-*` tokens; a bad-band state in e2e would need a staged game state |
| 16 | blind | `WellbeingTile.module.css` | Sizes and gaps in px, not tokens | low | reject | The rule is colours only from tokens; the px values are the mockup's, and stylelint passes |
| 17 | blind | `wellbeing.py` `apply_month` | `add` records 0 deltas | low | reject | Harmless entries; FR-42's ranking (later) reads totals, and a 0 total ranks last |
| 18 | blind | `life/engine/view.py`, `wellbeing.py` | `facts["life_goal"]` vs `.get`, and a goal with no weights | low | reject | `default_facts` always has `life_goal`; the config loader requires weights for every goal |
| 19 | blind | `Hub.tsx` | The tile pushes the chrome line further down at 320 px | low | reject | The CTA itself shows «Lagrer…» / the still-trying text, so the state stays visible; the spec places the tile under «Denne måneden» |
| 20 | verification-gap | `wellbeing.py` `weights_for` | Score weights are only tested with save_big or equal weights, so a wrong goal's weights go unnoticed | medium | patch | Pre-verified gap; fixture weights are equal for all goals in engine tests, and HTTP and e2e run save_big only |
| 21 | verification-gap | `life/engine/view.py` `build_wellbeing` | Threshold and band offset only tested at 50/10 | medium | patch | Pre-verified gap; no view test with another threshold |
| 22 | verification-gap | `wellbeing.py` `month_figures` | School hours have no visible effect while work hours are 0 | low | reject | Rule 11 is unit-tested; the wiring becomes visible with work hours (Epic 3), whose tests cover it |

## Design Notes

The open month is never stored: the step writes month M's figures once, at continue, and the view computes the same function on the live state. Activities (6.x) will then pass their effects as an input to that one call. The usual values carry over and the month-only values don't, as rule 12 says. Example:

```
rule12(stress=50, social=50, school=30, inputs=MonthInputs(weekly_hours=20, spending="low"),
       effects=[(0, +10)], weights=save_big)
→ usual (45, 58), month (45, 60, 58), score 57   # 17a, W+6
```

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache` -- expected: clean.
- `cd backend && uv run python -m app.cli content check` -- expected: exit 0.
- `cd backend && uv run pytest` (compose db up, `APP_ENV=ci`, `DATABASE_URL` with `127.0.0.1`) -- expected: all pass.
- `cd frontend && npm run lint && npm run format:check && npx tsc --noEmit && npx vitest run` -- expected: clean.
- `cd frontend && npx playwright test e2e/continue.spec.ts` (stack up) -- expected: pass.
