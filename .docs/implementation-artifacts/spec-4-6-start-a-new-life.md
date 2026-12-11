---
title: 'Story 4.6: Start a new life'
type: 'feature'
created: '2026-12-10'
baseline_commit: 'a97483594ad3f4ac601a4e95218f4f5302a56e6c'
baseline_revision: 'a97483594ad3f4ac601a4e95218f4f5302a56e6c'
status: 'done'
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

- 2026-12-10, review after merge (/code-review, `fiks/review-etter-merge`). **The sheet after a dropped send and a changed life:** a dropped `end_early` keeps the sheet open with the client's chrome line (the Intent said «any other outcome closes it»), and a sheet the life closed stays closed, its failed line moved to the menu's status line. Why: the player must see why nothing happened, and a sheet that opens by itself could end a new life by mistake. See the Review Triage Log's «Etter merge» section.

## Review Triage Log

### 2026-12-10 — Review pass
- Triage decisions: avgjort uten menneske 2026-12-10 (no frozen-block disagreement was found). No earlier triage logs existed for this story.
- verdicts: 31 findings — high 0, medium 0, low 23, false 8, maybe-false 0
- findings:
  - `[low]` `[reject]` (intent a) The play-again path from «Spill på nytt» to the server is never run as one path (client tests mock `postAction`, server tests post the same body) — the two halves are tested against the same request shape (`HjemStatus.test.tsx` asserts the start names the completed id, `test_new_life.py` posts it); an e2e needs a completed life, which the stack can't reach without 60 months or seeded users (Story 10.5), as 4.4 found.
  - `[low]` `[reject]` (intent b) «Completed» is prepared by SQL, without a stored ending or `goal_result` — the replace path reads only the row's status, id and state as `before`; the stored ending changes nothing there. A real month-60 completion is tested in `test_playtest_records.py` (4.4) and the record's `play_again` in this story's record test.
  - `[low]` `[reject]` (intent c) The rollback test fails before the delete, so a delete that already ran is never shown rolled back — the delete and insert run in the request's one transaction (the session commits only on success, AD-4); proving a post-delete failure needs fault injection inside SQLAlchemy, more than a direct test.
  - `[false]` `[reject]` (intent d) «Nothing carries over» is by construction, not by test — the new state comes from `new_state` with a new seed and id; the test asserts month 1, `setup_avatar`, the new goal, a new seed, and the old row and log gone. There are no slice tables with a foreign key to `playthroughs` yet.
  - `[low]` `[reject]` (intent e) A second device's concurrent start isn't tested — the `users` row lock serializes it (AD-4); `test_two_concurrent_starts_make_one_life` covers the same lock for a first start; the second request then names the old id and is `game_changed`, which `test_a_start_not_naming_the_finished_life_is_game_changed` covers.
  - `[low]` `[reject]` (intent f) A tab return in the same page after «Spill på nytt» keeps the start screens, not the ending — the player asked for them in that page; a reload or login clears the page session and shows the ending, as AC 5 asks.
  - `[false]` `[reject]` (intent g) The gift step's hidden row is checked only in a unit test — `MenuActions.test.tsx` covers both setup steps, the e2e the look step, and the server refuses both (`test_end_early_during_setup_is_the_wrong_step`).
  - `[low]` `[patch]` (blind) Spine AD-4 still said «starting, ending early and playing again are members» — ed28c3e: the sentence names the start and end-early members and play again as the start on a finished row.
  - `[low]` `[patch]` (blind) The story's ACs and the spine's «Raise and close» still said «Nytt liv» — ed28c3e: `epics.md` 4.6 ACs and the spine say «Start et nytt liv», the mockup's label the build uses.
  - `[low]` `[reject]` (blind) The spec's frontmatter has absolute worktree paths — the fix is an edit of this build's spec; Story 4.4's spec carries the same worktree paths in its working rules.
  - `[low]` `[patch]` (blind) The menu row was locked offline on a finished life, where it only sets `playAgain` — ed28c3e: the offline lock and its status line apply only on an active life; a test covers the completed life offline.
  - `[low]` `[patch]` (blind + edge 1 + edge 2, one root cause) The sheet stayed open when the held life stopped being active past setup, so a second «Start på nytt» (after `sent`, or after another device ended or replaced the life) sent `end_early` again — ed28c3e: the sheet is open only while the view is an active life past setup; a test turns the view `ended` with the sheet open.
  - `[false]` `[reject]` (blind) `load_state` on every replacing start makes a bad old document block the way out — the same row is already loaded by `_view` for `current` before any start check, so a document that can't load fails the request either way.
  - `[low]` `[patch]` (blind) The spine's serialization note named the playthrough lock — ed28c3e: it names the `users` row lock, taken first under AD-4.
  - `[low]` `[reject]` (blind) No way back to the ending after «Spill på nytt» except a reload — a reload or another login shows the ending again; a back control is new UI beyond the story's ACs and the mockup.
  - `[low]` `[patch]` (blind + verification gap, one root cause) The sheet's logged-out, still-trying and stale-chrome branches had no tests — ed28c3e: three tests added to `MenuActions.test.tsx`.
  - `[low]` `[patch]` (blind) `test_end_early_on_a_finished_life…` left `rows` unused, didn't check the row unchanged after a refusal or the replayed status — ed28c3e: full rows and logs compared before/after, replayed status `ended` asserted. A retried end-early after the row is replaced is `game_changed` by design (the life changed).
  - `[low]` `[patch]` (blind) `complete()` was duplicated in two test files — ed28c3e: moved to `tests/helpers.py`.
  - `[low]` `[reject]` (blind) The menu row appears after the first GET instead of showing locked — the row's kind (sheet or play-again, shown or hidden) depends on the view; a placeholder row adds a branch for a moment's layout shift.
  - `[false]` `[reject]` (blind) E2e misses the finished-life paths — same as intent a: no e2e can reach a completed life without seeded users (10.5); an ended life is reached and checked in `new-life.spec.ts`.
  - `[low]` `[patch]` (blind) The edited header comment in `MenuActions.tsx` ran to ~117 characters — ed28c3e: reflowed to 100.
  - `[false]` `[reject]` (blind) The fixed DOM id `menu-new-life-confirm` — it follows `BsuWithdrawSheet`'s fixed `WITHDRAW_BUTTON_ID`; one sheet of each kind is mounted per page.
  - `[false]` `[reject]` (blind) The «game started» log line can't tell a replacement apart — decided in the Spec Change Log: the log formatter writes only its listed fields, so an extra field would be dropped.
  - `[low]` `[patch]` (verification gap) The new-life sheet's logged-out, still-trying and stale-chrome states had no tests — grouped with the blind finding above; ed28c3e.
  - `[false]` `[reject]` (verification gap, other) The client's setup check (`pending`) and the server's (`gift_done`) are two encodings — the view's `pending` is derived from the same `gift_done` fact (`PENDING_PRECEDENCE`), and the reviewer notes it is not a defect.
  - `[low]` `[patch]` (edge 1) A second press after `sent` sends `end_early` on an ended life — grouped with the sheet fix (ed28c3e): the ended view closes the sheet.
  - `[low]` `[patch]` (edge 2) `end_early` sent on a finished or setup life from an open sheet — grouped with the sheet fix (ed28c3e).
  - `[low]` `[patch]` (edge 3) Outcomes `dropped`, `refetched`, `busy`, `offline`, `aborted` left the sheet open with no line — ed28c3e: only `refused` and `transport` keep it open with the line; the others close it; a `dropped` test.
  - `[low]` `[reject]` (edge 4) With the nickname GET loading or failed, the locked row's description reads the nickname text, not offline — only while the menu's first GET hasn't answered, and then the row isn't shown at all (it needs the view); after a failed GET there is no view either, so the case can't arise for this row. Verdict kept low for the status-line order in general; no change.
  - `[low]` `[reject]` (edge 5) After closing the sheet offline mid-save and leaving `/meny`, a later `sent` pulls the player to `/hjem` — the player confirmed ending the life, and the start screens are where an ended life goes; guarding it needs a mounted/open ref for a rare path.
  - `[false]` `[reject]` (edge 6) The seed CLI's `start_override` could reuse the replaced row's id — the seed command's first request names no playthrough (`view(None, …)`), so with any row present the start is `game_changed` before an id is used.

### 2026-12-10 — Etter merge (/code-review)
- A review of #375 after it was merged; each finding checked against the code on `main` and fixed on `fiks/review-etter-merge`.
- findings:
  - `[medium]` `[patch]` Etter merge (/code-review, 2026-12-10): the confirm sheet «Starte et nytt liv?» could open by itself. When the life stopped being active past setup the sheet was only hidden (`open={newLifeOpen && newLifeShown && !lifeOver}`), and `newLifeOpen` stayed true, so it came back once a life was active past setup again (another device starting and playing past setup while /meny is open). `MenuActions` now sets `newLifeOpen` to false during render once the life isn't active past setup. Choice: `newLifeFailed` is reset when the player closes the sheet («Avbryt», Escape) and when it opens, but kept when the life closes it, so a failed send's line can move to the status line (next row); it never shows in a sheet, since every open resets it. Vitest: ended, setup, active again, no dialog.
  - `[low]` `[patch]` Etter merge (/code-review, 2026-12-10): a `dropped` outcome closed the sheet with no visible line, though the store's `chrome` had the reason («another device», or the transport line). A dropped `end_early` now keeps the sheet open with the chrome line, as a refusal or a lost request does, and the player may confirm again; when the life itself changed (ended elsewhere), the sheet closes and the menu's status line shows `game.chrome`. Vitest for both.
  - `[low]` `[patch]` (doc) Etter merge (/code-review, 2026-12-10): the spine, EXPERIENCE and the epics «Built» note said the row is locked offline; the code locks it offline only on an active life (triage row ed28c3e). All three say so now. The Design Notes named the playthrough lock for a second device's start; corrected to the `users` row lock, as the spine says.
  - `[medium]` `[patch]` Review of PR #380 (/code-review, 2026-12-10): the dropped fix above kept the sheet open even when no chrome line came (the recap was raised, or the check couldn't reach the server), so the tap seemed to do nothing and the sheet could sit over the recap. A dropped `end_early` now keeps the sheet open only while `game.chrome` is set, and closes it otherwise as before. The line moved to the status line is tied to the failed life's `playthrough_id` (`newLifeFailed` holds it), so a new life from another device drops it. Two Vitest tests.

## Design Notes

Deleting before inserting keeps `uq_playthroughs_user_id` satisfied inside the one transaction; the `users` row lock, taken first under AD-4's order, serializes a second device's start, which then sees the new row and is `game_changed` (it named the old id). (Corrected after merge, 2026-12-10: this note named the playthrough lock; the code and the spine take the `users` row lock, triage row ed28c3e.)

## Verification

**Commands:**
- `cd backend && uv run pytest -q app/shared app/features/playtest app/features/year tests/test_kernel.py && uv run ruff check . && uv run ruff format --check . && uv run lint-imports` -- expected: pass.
- Scratch DB on `lifemode-db-1` (`lifemode_s46`, dropped after with its `_test*` databases): `tests/test_new_life.py tests/test_game_api.py tests/test_isolation.py tests/test_playtest_records.py tests/test_openapi.py` -- expected: pass.
- `cd frontend && npm run typecheck && npm run lint && npm run format:check && npx vitest run src/features/year src/features/account src/shared "src/app/(start)/hjem" && npm run api:check` -- expected: pass.

**Working rules for this run:** work only in `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe\.claude\worktrees\story-4.6` (branch `story/4.6-nytt-liv`, from Story 4.4's branch). Commit messages start `Story 4.6: ` (Norwegian) and end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. No Playwright locally, no full suite. `test_playtest_export` fails on Windows (#340). Decide open questions from PRD, spine and UX; record each in the Spec Change Log as «avgjort uten menneske 2026-12-10». Don't edit the `<intent-contract>` block.

## Auto Run Result

Status: done

**Summary.** A new kernel action `end_early` sets an active life `ended` (refused `wrong_step` during setup and `game_ended` on a finished life). The existing `start`, sent on a `completed` or `ended` row that it names, replaces that row in one transaction: the on-action hooks run with the old state as `before`, the old row is deleted (its `action_log` cascades), the new one is inserted. The playtest record counts a new life after `completed` as `play_again` and after `ended` as `start_over`. In the client the ending's «Spill på nytt» is live and sets the page session's `playAgain`, so the life-goal screen shows over the completed life and only its confirm sends the start; the menu's «Start et nytt liv» (mockup wording) opens a confirm sheet on an active life and sends `end_early`, or sets `playAgain` on a finished one, and is hidden during setup.

**Files changed (main ones).**
- `backend/app/shared/engine/{actions,kernel,pipeline}.py` — `end_early`.
- `backend/app/shared/persistence/game.py`, `backend/app/shared/api/game.py` — replacing start; 409 description.
- `backend/app/features/playtest/records.py` — start kinds.
- Tests: `tests/test_new_life.py` (new), `tests/{helpers,test_game_api,test_isolation,test_playtest_records}.py`, `app/features/life/tests/test_month.py`, `app/features/playtest/tests/test_records.py`, `app/shared/tests/{test_engine,test_month_loop}.py`; `kernel_order.txt`, `openapi.json`, `schema.d.ts` regenerated.
- `frontend/src/shared/api/store.ts`, `shared/gates/gateFor.ts`, `features/year/EndingScreen.tsx`, `features/account/MenuActions.{tsx,module.css}`, `shared/ui/Icon/Icon.tsx` (`past`), `app/(start)/hjem/HjemStatus.tsx`, their tests, and `frontend/e2e/new-life.spec.ts` (new).
- Docs: `ARCHITECTURE-SPINE.md`, `EXPERIENCE.md`, `epics.md`, `sprint-status.yaml` (4.6 → review).

**Review.** 31 findings: 13 rows patched in 10 entries (all low; ed28c3e), 0 deferred, 18 rejected (8 false, 10 low), each with its reason in the Review Triage Log. No frozen-block disagreement.

**Follow-up review recommended:** false — only low entries were patched (patched entries by verdict: high 0, medium 0, low 10).

**Merge.** `origin/main` (Stories 6.3, 6.5 and 4.4, #372–#374) was merged in (ed58794): conflicts in the 409 description, the spine's 409 row and action row were joined by hand (6.3's `job_held`/`no_job` kept beside 4.6's text); `openapi.json` and `schema.d.ts` were regenerated, and `kernel_order.txt`/`state_schema.json` were regenerated unchanged.

**Verification (after the merge).** Backend: `pytest app/shared app/features tests/test_kernel.py` → 1592 passed; `ruff check`, `ruff format --check`, `lint-imports` pass. On a scratch database (`lifemode_s46` on `lifemode-db-1`, dropped after with its `_test*` databases): `test_new_life`, `test_game_api`, `test_isolation`, `test_playtest_records`, `test_openapi`, `test_ending`, `test_seed`, `test_content_loader` → 468 passed. Frontend: `typecheck`, `lint`, `format:check`, `api:check` pass; Vitest on `src/features`, `src/shared`, `src/app/(start)` → 751 passed. Not run: Playwright (CI), the full suite.

**Residual risks.** `frontend/e2e/new-life.spec.ts` has not been run (CI runs it). The epic-4 context was used as cached although 4.4 changed planning docs after it was compiled (16 lines: 4.4's own Built notes), read alongside that diff instead of recompiled. T-380–T-389 (reserved on #294) and the M/E/U/A ids were not used: every new label is UI chrome.
