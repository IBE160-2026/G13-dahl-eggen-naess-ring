---
title: 'Fiks: bilen i måned 60 og én «Prøv igjen» for et tregt mopedsalg (#458)'
type: 'bugfix'
created: '2026-12-12'
status: 'done'
baseline_revision: '8e71a67fa66caab423046976024dbaf69a442b87'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: ['multiple-goals']
deferred:
  - summary: >-
      A slow BSU withdrawal whose sheet is closed (offline with ×, then back online, or after leaving and coming back to the bank) shows no «Prøv igjen» anywhere: the transfer leaves out its own whenever `bsu_withdraw` is pending.
    evidence: |-
      Pre-existing (Story 3.2), the same shape as the sell-sheet case this fix closed with `sellSheetOpen`. `Bank.tsx` `transferRetry` still has `!withdrawing`, and `BankStatus.tsx:56` gives the offline bar no retry while an action is pending. The fix would track the BSU sheet's open state as the sell sheet's is now.
    location: >-
      frontend/src/app/(start)/penger/Bank.tsx transferRetry
    severity: low
---

<intent-contract>

## Intent

**Problem:** Two follow-ups from Story 8.5 (#458). (1) Month 60 locks «Lån bilen» / «Slutt å låne» in the view only: the backend still accepts `borrow_car` there, and the car's `change_text` then says the pick applies from month 61, a month that never comes. (2) After 8.5 the bank's transfer section hides its own «Prøv igjen» for a slow car send, but not for a slow moped sale: the sell sheet shows «Prøv igjen» and the transfer section shows a second one behind the sheet.

**Approach:** (1) `apply_borrow_car` refuses `invalid_option` in month 60, after its two existing refusals and before any write. (2) The bank's transfer section leaves out its still-trying «Prøv igjen» while a moped sale saves, as it already does for a BSU withdrawal and a car send, so the sheet's line is the only one.

IDs: FR-29, FR-30, FR-34; NFR-7; AD-13, AD-16; UX-DR (EXPERIENCE «Saving state», bank surface 17). Rule set: rule 14. Branch `fiks/bil-maaned-60`, built on `story/10.4-manuelle-sjekker` (PR #487); this fix touches none of 10.4's files. Text IDs: none needed (T-950–T-959 stay unused). Kernel orders: none needed (belongings facts 95–99 stay unused).

## Boundaries & Constraints

**Always:** the refusal is raised before anything changes (NFR-7), in the order `wrong_step` (setup open), `invalid_option` (no car licence), `invalid_option` (month 60); one still-trying «Prøv igjen» on screen at a time; tests for the engine (unit and whole kernel), the API and Vitest.

**Never:** `backend/app/shared/engine/kernel.py`; the `credit`, `explain` and `year` slices; `backend/app/cli.py`; test-player seeds; `shared/content`; `content/library/`; tuning figures (#48); a new refusal code; an API shape change (so no regenerated files); 10.4's files; the e2e suite.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Borrow in month 60 | car licence, month 60, not borrowing | — | `borrow_car{borrow: true}` refused `invalid_option` (422 over HTTP), state unchanged |
| Stop in month 60 | car licence, month 60, borrowing | — | `borrow_car{borrow: false}` refused `invalid_option`, state unchanged |
| Month 59 | car licence, month 59 | pick stored; `change_text` names month 60 (December) | N/A |
| Setup open in 60 | not reachable (the setup ends in month 1) | — | `wrong_step` stays first |
| Slow moped sale | sale sent, 5 s pass | sheet: «Prøver fortsatt …» and its «Prøv igjen»; transfer section: no «Prøv igjen»; exactly one «Prøv igjen» on screen | the sheet's «Prøv igjen» resends `sell_moped` |
| Slow transfer | «Flytt» sent, 5 s pass | transfer section's «Prøv igjen» as before | unchanged |

</intent-contract>

## Code Map

Paths are relative to the worktree `/Users/saranaess/Documents/IBE160/G13-dahl-eggen-naess-ring/.claude/worktrees/bil-maaned-60`.

- `backend/app/features/belongings/engine/car.py` `apply_borrow_car` -- the handler; add the month-60 refusal after the licence check (`section(state, GameCore).current_month >= LAST_MONTH`, both from `app.shared.engine.state`, as `moped_view.py` reads them). Module docstring says «Month 60 is locked in the view only» — update.
- `backend/app/features/work/engine/offers.py:487` `apply_ask_hours` -- precedent: a next-month action refused `invalid_option` when no month is left (spec 6.6 review, same «month 61» bug).
- `backend/app/features/belongings/engine/moped_view.py:313-334` -- the car view: `change_text` from `chosen`, `locked`/`locked_reason` in month 60 (read-only).
- `backend/app/shared/engine/kernel.py` -- not touched: the refusal lives in the slice's handler.
- `backend/app/features/belongings/tests/test_car.py` -- unit tests; helpers `_licensed(month, car=…)`, `_borrow`, `_refused`.
- `backend/tests/test_car.py` -- whole kernel on v1; `_until`, `_borrow`, `_refused`.
- `backend/tests/game_api/test_continue.py` / `support.py` `_play_to`, `_past_gift`; `backend/tests/helpers.py` `borrow_car_body`, `give_car_licence`; `support.assert_game_refusal` -- API test pieces.
- `frontend/src/app/(start)/penger/Bank.tsx:549-556` -- the transfer section's `ChromeLine` shows `onRetry` when `stillTrying && !withdrawing && !borrowing`; add `!selling`.
- `frontend/src/app/(start)/penger/OpenOptions.tsx:188-197`, `frontend/src/features/belongings/OwnedMoped.tsx:148` -- the sell sheet's own still-trying line (read-only; the sheet is locked while the sale saves online).
- `frontend/src/app/(start)/penger/BankStatus.test.tsx` -- «a slow sale reads …» (moped describe) and «a slow car send …» (car describe) tests.
- `.docs/planning-artifacts/architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md` Actions row, Story 8.5 sentence -- lists `borrow_car`'s refusals.

## Tasks & Acceptance

**Execution:**
- `backend/app/features/belongings/engine/car.py` -- refuse `invalid_option` in month 60; docstring -- #458 part 1.
- `backend/app/features/belongings/tests/test_car.py` -- month 60 refuses both directions with the state unchanged; month 59 still picks.
- `backend/tests/test_car.py` -- whole kernel: a licensed life played to month 60 refuses `borrow_car`.
- `backend/tests/game_api/` -- API: `borrow_car` in month 60 answers 422 `invalid_option` with the current view, nothing written.
- `frontend/src/app/(start)/penger/Bank.tsx` -- leave out the transfer section's retry while selling; header comment -- #458 part 2.
- `frontend/src/app/(start)/penger/BankStatus.test.tsx` -- the slow-sale test asserts one «Prøv igjen», none in «Flytt penger».
- Spine Actions row, `deferred-work.md` -- as-built notes.

**Acceptance Criteria:**
- Given a life in month 60 with the car licence, when `borrow_car` is posted, then the answer is 422 `invalid_option` with the view, and no row changes.
- Given a slow moped sale, when 5 seconds pass, then the screen has exactly one «Prøv igjen», in the sheet.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 21 findings — high 0, medium 5, low 14, false 2, maybe-false 0
- findings:
  - `[low]` `[patch]` (Blind) the refusal makes `borrow_car` an exception to the month-60 rule for next-month actions (accepted with no effect), undocumented — PRD FR-49 «Month 60» got an «As built (#458)» sub-bullet naming `borrow_car` and `ask_hours` as refused; the spine row already says so.
  - `[low]` `[reject]` (Blind) the view still lists `borrow_car` in `no_effect_actions` in month 60 while the backend refuses it — real, but no frontend reads `no_effect_actions`, `ask_hours` has the same overlap since 6.6, and the list is built in `shared/engine` (`view.py`/`kernel.py`, the latter frozen this round); a per-action exclusion adds surface for no user-visible harm.
  - `[low]` `[patch]` (Blind) FR-49 not updated, FR-34 cited without use — FR-49 sub-bullet added (same patch as row 1); the ID list is the spec's, not edited (fixes that edit this spec are rejected).
  - `[low]` `[patch]` (Blind) `test_the_refusals_keep_their_order_in_month_60` claims an order it can't observe — renamed `test_in_month_60_the_setup_comes_first_and_no_licence_is_still_refused`, docstring claims only what it checks.
  - `[low]` `[reject]` (Blind) the API test's `borrow=False` is an undo, not a real stop, and `37` is unexplained — the real stop is covered by the unit and whole-kernel tests; making the HTTP player borrow needs another SQL helper for no new code path (the handler refuses before reading the direction).
  - `[low]` `[reject]` (Blind) the spec's Code Map/Verification use a personal path and placeholders — fix edits this spec; the path is the caller's worktree by instruction.
  - `[medium]` `[patch]` (Blind) the offline claim in Design Notes is wrong: a sell sheet closed mid-sale leaves no retry — grouped with the Edge rows below; fixed with `sellSheetOpen`.
  - `[low]` `[reject]` (Blind) two fixes on one branch built on 10.4's unmerged branch — both prescribed by the intent (issue #458 has both items; the caller made the worktree from `story/10.4-manuelle-sjekker`).
  - `[false]` `[reject]` (Blind) empty process sections and no commit prefix — this log and the Auto Run Result are written at finalize; the intent sets the prefix `Fiks: ` and leaves the PR to the main session.
  - `[low]` `[patch]` (Blind) `Bank.tsx` header names only the BSU case — now names the BSU sheet, the sell sheet while open and the car's pill.
  - `[low]` `[patch]` (Blind) `epics.md` 8.5 as-built note lacks the refusal — one sentence added.
  - `[low]` `[reject]` (Verification gap, other) `no_effect_actions` overlap — same as row 2.
  - `[low]` `[reject]` (Intent) `no_effect_actions` overlap at the view contract — same as row 2.
  - `[medium]` `[patch]` (Intent) a sale whose sheet is closed shows no retry — grouped with the Edge rows; fixed.
  - `[low]` `[reject]` (Intent) the API test gives the licence by SQL, not through play — the whole-kernel test covers the real path; the API test's job is the HTTP refusal and that nothing is written.
  - `[low]` `[reject]` (Intent) no test asserts `change_text` never names month 61 — the refusal makes a month-60 pick unreachable, and month 59's «fra desember» is asserted.
  - `[false]` `[reject]` (Intent) changes uncommitted, not pushed — finalize commits; the push follows.
  - `[medium]` `[patch]` (Edge) sale still trying with the sheet closed: no «Prøv igjen» — `transferRetry = stillTrying && !withdrawing && !borrowing && !(selling && sellSheetOpen)`, `OpenOptions` gets `onSheetOpenChange`; new Vitest «a slow sale with its sheet closed (back in the bank) keeps the transfer's «Prøv igjen»».
  - `[medium]` `[patch]` (Edge) offline, Esc, back online while the request is out: no retry — same fix.
  - `[medium]` `[patch]` (Edge) remount during a slow sale: no retry — same fix; the new test remounts.
  - `[low]` `[reject]` (Edge) a document saved in month 60 with `car.chosen` set before the fix can't be undone — only reachable by a raw API call before the deploy (the view locked the control); the life ends at continue, so the stale pick has no effect, and the fix adds a branch.
- deferred (pre-existing, found while fixing): the BSU withdrawal sheet has the same closed-sheet gap (frontmatter `deferred`).

## Design Notes

**Why `invalid_option`.** `wrong_step` means an earlier setup step comes first (409), which isn't true in month 60. `invalid_option` is «not open for this player now» (422), the code `ask_hours` uses for the same month-61 case (spec 6.6) and `place_shift` uses when no income step follows. Both directions are refused, since a stop in month 60 would also only apply from month 61 and the view locks the whole control. Not a game-rule choice: it makes the backend match what the view already shows, so no group decision is needed.

**Why the moped sale case is a bug.** `Bank.tsx` shows the transfer section's «Prøv igjen» while `stillTrying` unless a BSU withdrawal or a car send is out. A moped sale's sheet shows its own («OwnedMoped.tsx»), so two showed. The sheet can't be closed while the sale saves online, but offline it can (and leaving the bank and coming back remounts it closed); the offline bar gives no retry while an action is pending. So the transfer leaves out its «Prøv igjen» only while the sell sheet is open: `OpenOptions` reports the sheet's state (`onSheetOpenChange`) and `Bank` keeps it as `sellSheetOpen` (review pass).

## Verification

**Commands:**
- `cd backend; uv run pytest app/features/belongings/tests/test_car.py tests/test_car.py -q` -- expected: pass.
- `cd backend; APP_ENV=local PUBLIC_BASE_URL=http://localhost:3000 DATABASE_URL=<.env.example's URL with database lifemode_f3> uv run pytest tests/game_api/<the new test> -q` -- expected: pass. Use only the database `lifemode_f3` (it exists; conftest makes `lifemode_f3_test`): another package's tests run against other databases on the same Postgres. Run only the touched tests, never the whole suite.
- `cd backend; uv run ruff check; uv run ruff format --check` -- expected: clean.
- `cd frontend; npx vitest run --project unit "src/app/(start)/penger/BankStatus.test.tsx"` -- expected: pass; the new assertion fails before the fix.
- `cd frontend; npx tsc --noEmit; npx eslint "src/app/(start)/penger"` -- expected: clean.

## Auto Run Result

Status: done

**Summary.** (1) `apply_borrow_car` refuses `invalid_option` in month 60, either direction, after `wrong_step` and the licence check and before any write, as `ask_hours` does for the same month-61 case. (2) The bank's transfer section no longer shows a second «Prøv igjen» behind the open sell sheet during a slow moped sale; it still shows its own when the sheet is closed.

**Files changed.**
- `backend/app/features/belongings/engine/car.py` -- the month-60 refusal and docstring.
- `backend/app/features/belongings/tests/test_car.py` -- month 60 both ways, setup first, month 59 still picks.
- `backend/tests/test_car.py` -- whole kernel on v1: a borrowing life at month 60 is locked and refused.
- `backend/tests/game_api/test_continue.py` -- HTTP: 422 `invalid_option` with the view, no rows changed.
- `frontend/src/app/(start)/penger/Bank.tsx` -- `transferRetry` with `sellSheetOpen`; header comment.
- `frontend/src/app/(start)/penger/OpenOptions.tsx` -- `onSheetOpenChange`.
- `frontend/src/app/(start)/penger/BankStatus.test.tsx` -- one «Prøv igjen» with the sheet open; the transfer's with it closed.
- Spine Actions row, PRD FR-49, `epics.md` 8.5 note, `deferred-work.md` -- as-built notes.

**Review.** 21 findings: 7 entries patched (1 medium entry of 5 grouped findings, 6 low), 1 deferred (pre-existing BSU closed-sheet gap), 11 rejected with reasons in the triage log. Follow-up review recommended: false (patched: medium 1 entry, low 6, high 0).

**Verification.** `uv run pytest app/features/belongings/tests tests/test_car.py` 188 passed; `tests/game_api/test_continue.py -k month_60` 2 passed on `lifemode_f3`; ruff check and format clean; Vitest `src/app/(start)/penger` and `src/features/belongings` 118 passed; `tsc --noEmit`, eslint, prettier clean. Each new test failed with its fix removed (implementer's check). No e2e text changed; no generated file touched.

**Residual risks.** `no_effect_actions` still lists `borrow_car` in month 60 (no reader); the BSU sheet's closed-sheet gap (deferred).

