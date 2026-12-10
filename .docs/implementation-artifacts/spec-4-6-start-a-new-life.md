---
title: 'Story 4.6: Start a new life'
type: 'feature'
created: '2026-12-10'
baseline_commit: 'a97483594ad3f4ac601a4e95218f4f5302a56e6c'
baseline_revision: 'a97483594ad3f4ac601a4e95218f4f5302a56e6c'
status: 'in-progress'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - 'C:/Users/Dahl/Desktop/Ibe160-prosjektmappe/.claude/worktrees/story-4.6/.docs/implementation-artifacts/epic-4-context.md'
  - 'C:/Users/Dahl/Desktop/Ibe160-prosjektmappe/.claude/worktrees/story-4.6/.docs/implementation-artifacts/spec-4-4-reach-one-of-four-endings-at-20.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** A finished life is a dead end: the ending's «Spill på nytt» is locked, the server refuses a start while any playthrough row exists, and nothing lets a player end a life early from the menu, so no one can play again or start over (FR-43, FR-9, FR-11, FR-50; NFR-7; AD-4, AD-5, AD-15, AD-17, AD-18, AD-21; UX-DR5, UX-DR21, UX-DR33, UX-DR34).

**Approach:** A kernel action `end_early` sets an active life `ended`; the existing `start` action, sent on a `completed` or `ended` row that it names, replaces that row in one transaction (on-action hooks with the old state as `before`, delete, insert). In the client «Spill på nytt» and the menu's «Start et nytt liv» set the page session's `playAgain` (or send `end_early` after a confirm on an active life), and the start screens follow.

**Decisions:**
- **Play again is the start action.** No separate `play_again` member: the life-goal screen sends the same `start` (AD-17: «only the life-goal screen sends the start»), with the shown view's `playthrough_id`. The shell accepts it when the row is `completed` or `ended` and `body.playthrough_id == row.id`; an `active` row, a row not named, or a stale library stays `409 game_changed` (Story 2.2's AC), then `wrong_month`. The spine's «play again» member is recorded as this.
- **Replacing (shell, `persistence/game.py`):** after every refusal: `before = load_state(row)`, the new state is built and applied as now, the on-action hooks run with `before` (while `PLAYTEST_RECORDS` is on), then `DELETE` of the old row (its `action_log` cascades), then the `INSERT` of the new row and its log row. One request transaction: any failure rolls all three back. A repeat of the start finds its `request_id` in the new row's log (replayed).
- **End early (`end_early`, kernel member, no fields, `starts_next_month=False`, handled in `pipeline.apply`):** on a non-active life `game_ended` (existing check); during setup (fact `gift_done` false) `409 wrong_step`, so the pengegave can't be redrawn; else only `core.status = "ended"` (month kept). The shell logs it on the ended row as any action; `on_action` runs as for any action.
- **Playtest start kind (10.1 change):** `_start_kind(before)`: `completed` → `play_again`, otherwise (`ended`, or `active` defensively) → `start_over`; today an ended life would count as `play_again` (10.1 triage #12).
- **Client:** `PageSession.playAgain?: boolean`; the store's `playAgain()` sets it while the held view is `completed` or `ended`. `gateFor`: start when `status` is `none` or `ended`, or `playAgain` with `completed`. A new `playthrough_id` clears the record, so the flag ends with the new start. The ending's «Spill på nytt» becomes a live primary `Button` calling `playAgain()`.
- **Menu (surface 26):** row «Start et nytt liv» (mockup wording and `past` icon, after «Dette lagrer vi»), shown when the store's view is `active` past setup, `completed` or `ended`; hidden with no life and during setup. Active: a confirm sheet as the mockup's `nytt` (title «Starte et nytt liv?», «Livet du har nå, slettes og kan ikke hentes tilbake.», danger «Start på nytt», then «Avbryt»); confirm sends `end_early` through `sendAction` (locked sheet, «Lagrer …»), and on `sent` goes to `/hjem`. Completed or ended: `playAgain()` and `/hjem`. Locked while offline, while a game action or a menu flight is out.
- **Texts:** T-380–T-389 are reserved on #294; no game text is needed (the sheet and button labels are UI chrome, AD-13), so none is used. No M/E/U/A ids are used.

## Boundaries & Constraints

**Always:** Lock order and the single pipeline unchanged (AD-4); every refusal before the first write; the start's checks keep their order (row/naming/version → month). `year` imports only `app.shared`. Golden files, `openapi.json`, `schema.d.ts` regenerated when they change. Tests: replacing completed and ended rows, the rollback, end-early refusals, records' start kinds, a two-player isolation case.

**Never:** No new tables, no `STATE_SCHEMA` bump, no new game texts. Not Story 9.3's seen disclosures (they are user-keyed already), not 4.5's choices, not 10.5's seeded users, no Epic 6 code.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Play again | `completed` row, start naming it | new row, `pending` `setup_avatar`, new gift drawn; old row and log gone | N/A |
| Start over | `ended` row, start naming it | as above; record entry `start_over` | N/A |
| Start on active | `active` row | nothing written | `409 game_changed` with the view |
| Start not naming | completed row, `playthrough_id` null or other | nothing written | `409 game_changed` |
| Hook fails | completed row, failing on-action hook | old row, log and record unchanged | `500 internal_error` |
| Repeat start | same `request_id` after success | `replayed`, nothing written | N/A |
| End early | active, past setup | `status` `ended`, view shows start texts | N/A |
| End early in setup | look or gift step | nothing written | `409 wrong_step` |
| End early again | `ended` or `completed` | nothing written | `409 game_ended` (a repeat id replays) |

</intent-contract>

## Code Map

- `backend/app/shared/engine/actions.py` -- add `EndEarlyAction{type: Literal["end_early"]}`; docstring.
- `backend/app/shared/engine/kernel.py:635-636` -- `add_action(EndEarlyAction, starts_next_month=False)`.
- `backend/app/shared/engine/pipeline.py:170-192` -- `apply`: `EndEarlyAction` → `_end_early` after the `game_ended` check (`merged_facts(state, kernel)["gift_done"]`); docstring.
- `backend/app/shared/persistence/game.py:302-364` -- the start branch: accept a completed/ended named row; hooks with `before`; `delete(Playthrough)` before the insert; module docstring (`:6-19`).
- `backend/app/shared/api/game.py:96-101` -- 409 description: `game_ended`/`wrong_step` cover end early; no new code.
- `backend/app/features/playtest/records.py:103-110` -- `_start_kind`; docstring line 23.
- `backend/app/features/playtest/tests/test_records.py:47-55` -- the kinds test (`ended` → `start_over`).
- `backend/tests/helpers.py` -- add `end_early_body(playthrough_id, month=1, **overrides)`.
- `backend/tests/test_game_api.py:1673-1689` -- `VALID_ACTIONS["end_early"]` (a life past the gift); `test_a_second_start_on_an_existing_row_is_game_changed` stays valid for an active row.
- `backend/tests/test_new_life.py` (new) -- the matrix on Postgres; completed rows prepared with `UPDATE playthroughs SET status='completed', state = jsonb_set(state,'{core,status}','"completed"')`.
- `backend/tests/test_playtest_records.py:364-417` -- the failing-hook pattern (kernel with a `test` slice hook) for the replace rollback and the record's `play_again`/`start_over`.
- `backend/tests/test_isolation.py:154-178` -- an `end_early` naming the other player's game is `game_changed`.
- `backend/tests/kernel_order.txt`, `openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate (`uv run python -m tests.test_kernel`; the openapi test's update path; `npm run api:gen` or as `api:check` says).
- `frontend/src/shared/api/store.ts:10-44, 260-280` -- `playAgain` in `PageSession`, `playAgain()`.
- `frontend/src/shared/gates/gateFor.ts:26-30` (+test) -- the start gate rule.
- `frontend/src/features/year/EndingScreen.tsx` (+test) -- live «Spill på nytt».
- `frontend/src/features/account/MenuActions.tsx` (+`MenuActions.test.tsx`, `MenuActions.module.css`) -- the row and sheet; `useGame`, `sendAction` from `@/shared/api/game`; the BSU sheet (`app/(start)/penger/BsuWithdrawSheet.tsx`) is the saving-sheet pattern.
- `frontend/src/shared/ui/Icon/Icon.tsx` -- add `past` (mockup symbol `i-past`).
- `frontend/src/app/(start)/hjem/HjemStatus.tsx` (+test) -- no logic change expected; header comment; test that «Spill på nytt» shows the life-goal screen with focus.
- `frontend/e2e/new-life.spec.ts` (new) -- month 1 hub → menu → confirm → «Hei, …» start screen → a new start reaches the look step. Existing specs don't count menu rows (checked `login`, `nickname`, `delete-account`, `change-password`, `shared-pc`, `recap`).

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/shared/engine/{actions,kernel,pipeline}.py` -- `end_early`.
- [x] `backend/app/shared/persistence/game.py`, `backend/app/shared/api/game.py` -- replace on start.
- [x] `backend/app/features/playtest/records.py` + `tests/test_records.py` -- start kinds.
- [x] `backend/tests/{helpers,test_new_life,test_game_api,test_isolation,test_playtest_records}.py` + golden files, `openapi.json`, `schema.d.ts`.
- [x] `frontend/src/shared/api/store.ts`, `shared/gates/gateFor.ts(+test)`, `features/year/EndingScreen.tsx(+test)`, `shared/ui/Icon/Icon.tsx`, `features/account/MenuActions.{tsx,test.tsx,module.css}`, `app/(start)/hjem/HjemStatus.{tsx,test.tsx}`, `frontend/e2e/new-life.spec.ts`.
- [x] Docs: `ARCHITECTURE-SPINE.md` (play again = start on a finished row; end early's refusals; records' start kind), `EXPERIENCE.md` (the locked-button row superseded; menu row wording), `epics.md` (Built note), `sprint-status.yaml` (4.6 → review).

**Acceptance Criteria:**
- Given a completed life on `/hjem`, when the player presses «Spill på nytt», then the life-goal screen shows with focus on its h1 and no request is sent; confirming a goal starts a new life at the look step, and `GET /api/game` no longer returns the old playthrough.
- Given an active life past setup, when the player confirms «Start på nytt» in the menu, then the row is `ended`, `/hjem` shows the start screens, and a login later shows them too (no ending).
- Given an active life on a setup step, when `/meny` shows, then «Start et nytt liv» is not there.

## Spec Change Log

- 2026-12-10, engine tests: `end_early`'s matrix rows (ended and month kept, `wrong_step` on the look and the gift step, `game_ended` on an ended or completed life, the start texts in the ended view) are tested in `life/tests/test_month.py` on the real `life` slice, since `gift_done` is `life`'s fact. The kernel-member lists in `shared/tests/test_engine.py` and `test_month_loop.py` (not in the Code Map) gain `end_early`. avgjort uten menneske 2026-12-10
- 2026-12-10, logging: a replacing start logs the same «game started» line as a first start; the log formatter writes only its listed fields, so a «replaced» field would be dropped. avgjort uten menneske 2026-12-10
- 2026-12-10, «Spill på nytt»: `EndingScreen` gets an `onPlayAgain` prop and `HjemStatus` passes the store's `playAgain`, the pattern of the recap's `onContinue` (`closeRecap`); the button needs no offline lock, since it sends nothing. avgjort uten menneske 2026-12-10
- 2026-12-10, the menu row: `aria-haspopup="dialog"` only on an active life, where it opens the sheet; on a finished life it goes straight to `/hjem`. Leaving uses `router.replace("/hjem")`, as the menu's other exits replace. Offline, the status line under the rows reads the offline bar's text («Ingen nett. …», EXPERIENCE «Offline»), and while a game action is out «Venter på svar …» (EXPERIENCE «Menu waiting»); the menu's own waiting lines come first. avgjort uten menneske 2026-12-10
- 2026-12-10, a refused or lost end-early (spec silent): the sheet stays open and shows the game client's chrome line (the server's message or the transport line), and «Prøv igjen» while it is still trying, as the BSU sheet does. Only an outcome of this sheet's own request shows a line, so an older chrome line never shows when the sheet opens. avgjort uten menneske 2026-12-10
- 2026-12-10, the sheet's text «Livet du har nå, slettes …» is the mockup's: the ended row is deleted by the next start, and it can't be resumed in between, so the sentence holds for the player. avgjort uten menneske 2026-12-10
- 2026-12-10, e2e: `new-life.spec.ts` also checks that a reload after ending early shows the start screens (AC 2's «a login later») and that the row is hidden on the look step (AC 3). It was not run locally (no Playwright, the working rules); CI runs it. avgjort uten menneske 2026-12-10

## Review Triage Log

## Design Notes

Deleting before inserting keeps `uq_playthroughs_user_id` satisfied inside the one transaction; the playthrough lock already taken on the old row serializes a second device's start, which then sees the new row and is `game_changed` (it named the old id).

## Verification

**Commands:**
- `cd backend && uv run pytest -q app/shared app/features/playtest app/features/year tests/test_kernel.py && uv run ruff check . && uv run ruff format --check . && uv run lint-imports` -- expected: pass.
- Scratch DB on `lifemode-db-1` (`lifemode_s46`, dropped after with its `_test*` databases): `tests/test_new_life.py tests/test_game_api.py tests/test_isolation.py tests/test_playtest_records.py tests/test_openapi.py` -- expected: pass.
- `cd frontend && npm run typecheck && npm run lint && npm run format:check && npx vitest run src/features/year src/features/account src/shared "src/app/(start)/hjem" && npm run api:check` -- expected: pass.

**Working rules for this run:** work only in `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe\.claude\worktrees\story-4.6` (branch `story/4.6-nytt-liv`, from Story 4.4's branch). Commit messages start `Story 4.6: ` (Norwegian) and end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. No Playwright locally, no full suite. `test_playtest_export` fails on Windows (#340). Decide open questions from PRD, spine and UX; record each in the Spec Change Log as «avgjort uten menneske 2026-12-10». Don't edit the `<intent-contract>` block.
