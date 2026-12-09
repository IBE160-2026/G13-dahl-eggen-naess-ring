---
title: 'Herding 5: hub sentence, sheet focus in WebKit, guard on macOS, review rules and Epic 2 cleanup'
type: 'bugfix'
created: '2026-12-08'
status: 'done'
route: 'dispatch'
baseline_commit: 'c25beb9b42558c3f3215a0b1a098ef53c3f75559'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-1-retro-2026-12-06.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Before the Epic 2 retro (README «Slik jobber vi», #243), these open `sesjonslogg` issues and Epic 2 deferrals can be fixed without a group decision:
- **#273:** the hub says «Det skjedde noe denne måneden, og du tok et valg.» while the month's event still waits.
- **#269:** a sheet opened by a click in WebKit doesn't return focus to its opener, because WebKit doesn't focus a clicked button.
- **#234:** `check-playtest-mode.sh guard` needs GNU `timeout`, so it stops with exit 127 on macOS.
- **#301:** the README's e2e section doesn't say that a stack under another compose project needs `COMPOSE_PROJECT_NAME`.
- **#242 (retro A2, A4):** the agreed review rules aren't in `_bmad/custom/`. The frozen 401 rule in `spec-1-7-delete-my-user.md` still says what herding 4 narrowed.
- **Tracking:** four Epic 2 entries in `deferred-work.md` are already met but not marked. `sprint-status.yaml` lists retro items that are done as `open`, and `epic-2` as `in-progress`.

**Approach:** One commit per issue on `herding/sesjonslogg-issues-5`, as in herding 1–4 (PR #250).

Decisions (the user, 2026-12-08: «do what's best» on the proposed triage):
- **#273:** the event sentence (`summary_event`, T-032) shows only once the month's event has been answered. While it waits, the hub uses the quiet `summary`. The event gate hides the hub then, so a player never sees it.
- **#269:** the fix stays inside `Sheet`. It remembers the last clicked control. When the sheet opens and focus is on the page or on a container around that control, that control is the opener. A focused opener (keyboard) still wins, and a control inside a `<dialog>` is never the opener. No caller changes. (Amended 2026-12-08 with the user's approval; see the Spec Change Log.)
- **#242:** the spec 1.7 frozen line («If the previous attempt … ended in a transport failure, go to `/`») is narrowed to match herding 4's Spec Change Log entry, with a new change-log line. The user approved this here (A2: settle frozen lines in the same session).
- **#286 is left out:** the chip is content below the fold, and fixing it means choosing what to shrink on the hub, which is a design choice. #277, #280, #288, #289, #290, #294 and #299 stay open: each needs a group decision or a later story.

## Boundaries & Constraints

**Always:**
- Each issue is closed by the PR (`Closes #…`). A resolved deferral keeps its entry, with «(Resolved 2026-12-08 in herding 5 …)» at the start of its summary.
- `ci-*.json` fixtures that change are regenerated with `dump-view-fixtures`, not edited by hand.

**Never:**
- No new texts, no content edits, no state-schema bump, no migration.
- No change to Story 4.2's branch or PR #302.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Event waiting | month 4, event stored, not chosen | hub summary is the quiet `summary` | N/A |
| Event answered | the same event chosen this month | `summary_event` | N/A |
| Click opener in WebKit | a pointer press on a button that opens a sheet; `activeElement` is `body` | closing returns focus to that button | the opener is gone → the screen's h1 (unchanged) |
| Keyboard opener | the button has focus | unchanged: focus returns to it | N/A |
| macOS guard | no `timeout`, `gtimeout` present | `guard` uses `gtimeout` | neither present → one line saying `guard` needs `timeout` (Linux/CI) or coreutils' `gtimeout`, exit 1 |

</frozen-after-approval>

## Code Map

- `backend/app/shared/engine/view.py:405-437` -- `hub_for`: `held_event` (l. 426) only checks the stored event. Use `open_event` from `app/shared/engine/selection.py:70` (None once chosen), passing the state or a flag from the caller at l. 582. Keep month 1 and month 60's overrides.
- `backend/app/features/life/tests/test_month.py:240-283` -- the hub summary tests. Add «stored, not chosen → quiet».
- `frontend/src/shared/test/fixtures/views/ci-hendelse.json` -- the hub's `summary` changes. Regenerate with `cd backend && uv run python -m app.cli dump-view-fixtures` against a running compose stack. `tests/test_seed.py` compares the fixtures.
- `frontend/src/shared/ui/Sheet/Sheet.tsx:40-80` -- `openerRef` is set from `document.activeElement` (l. 55-56). Add a module-level `pointerdown` listener, in the capture phase and registered once, that remembers the nearest `button, a[href], [tabindex]` ancestor of the target. Use it only when `activeElement` isn't focusable. Update the header comment.
- `frontend/src/shared/ui/Sheet/Sheet.test.tsx` -- add the matrix rows: a pointer press then open with `body` focused → focus returns there.
- `frontend/e2e/continue.spec.ts:128-139`, `frontend/e2e/penger.spec.ts:167-169` -- these open the sheet by keyboard because of #269. Make them `click()` and drop the workaround comments.
- `infra/check-playtest-mode.sh:37-39` -- `refused()` calls `timeout 60`. Pick `timeout` or `gtimeout` once, near the top. With neither, fail with one line. POSIX sh, `set -eu`.
- `README.md:126` -- add: a stack started with `docker compose -p <navn>` needs `COMPOSE_PROJECT_NAME=<navn>` for `npm run e2e` too, because `prepareEvent` (`frontend/e2e/helpers.ts:80-112`) runs `docker compose exec db`. Norwegian, in the paragraph's style.
- `_bmad/custom/bmad-build.toml`, `bmad-build-auto.toml` -- append two `persistent_facts`.
  - A2: when review finds the frozen block disagrees with the code, ask the human and update the block in the same session, with a Spec Change Log line. Not a later issue.
  - A4: give every review layer the story's earlier Review Triage Log, so rejected findings aren't raised again.
- New `_bmad/custom/bmad-code-review.toml` and `bmad-review.toml` -- the same two facts under `[workflow] persistent_facts` (arrays append: `.claude/skills/bmad-code-review/customize.toml:9`, `bmad-review/customize.toml:13`).
- `.docs/implementation-artifacts/spec-1-7-delete-my-user.md:69` -- the frozen 401 line. Narrow it to "ended in a transport failure and the check after it couldn't decide". Append a Spec Change Log line (l. 183+) citing #242 and this decision. Matrix row l. 107 stays (that check says gone).
- `.docs/implementation-artifacts/deferred-work.md` -- mark these resolved:
  - 2.3's gift-event entry: `month.py:21` draws only `regular_events`.
  - 2.3 code review's setup fallback: the branch is gone from `HjemStatus.tsx`.
  - 2.10's `epic-2-context.md` entry: the line is gone.
  - 2.6 review 2's `ledger.month` entry: no code change, because the playtest database is created at the 1.9 deploy (#92, #237 decided live) and holds no row from before 2026-12-03. Reset local stacks.
  - 2.9's `summary_event` entry: this PR.
- `.docs/implementation-artifacts/sprint-status.yaml` -- `action_items`:
  - A1, A2, A3, A4, A6, A7 and A9 → `done`.
  - A10 → `in-progress`.
  - `epic-2` → `done`.
- `.docs/implementation-artifacts/epic-1-retro-2026-12-06.md:128-137` -- in the actions table, add «*Done 2026-12-08 in herding 5.*» to A2 and A4, and «*Decided 2026-12-06 (#237): live with a database.*» to A6.

## Tasks & Acceptance

**Execution:**
- [x] `view.py`, `test_month.py`, `ci-hendelse.json` -- #273, with a test for each matrix row.
- [x] `Sheet.tsx`, `Sheet.test.tsx`, `continue.spec.ts`, `penger.spec.ts` -- #269.
- [x] `infra/check-playtest-mode.sh` -- #234.
- [x] `README.md` -- #301.
- [x] `_bmad/custom/*.toml`, `spec-1-7-delete-my-user.md` -- #242.
- [x] `deferred-work.md`, `sprint-status.yaml`, `epic-1-retro-2026-12-06.md` -- the tracking.

**Acceptance Criteria:**
- Given the hub after an answered event, when it shows, then «Denne måneden» still has the event sentence.
- Given WebKit, when the trivselsmål (i) or the interest chip is clicked and its sheet is closed, then focus is back on it (e2e, three browsers).
- Given Linux with `timeout`, when `guard` runs in CI, then it behaves as before.

## Implementation Notes

- **#273:** `hub_for` takes `event_waiting` (keyword, from `open_event(state)` in `view()`), so `summary_event` needs a stored event that is no longer open. `content_model.py`'s comment on the hub keys says the same. Only `ci-hendelse.json` changed when the fixtures were dumped (against a separate compose project, `-p h5`, so no other stack's lives were cleared).
- **#269, the opener rule is wider than the Decision first said (approved, see the Spec Change Log):** in Playwright's WebKit, a click on the trivselsmål (i) doesn't leave focus on `body`. WebKit focuses the nearest focusable ancestor, `<main tabindex="-1">`, so "only when `activeElement` isn't focusable" still returned focus to `main`, and both e2e tests failed in WebKit. `Sheet` now takes the control just clicked as the opener when focus is on the page *or on a container around that control*. The review moved the record from `pointerdown` to a capture-phase `click` (a screen reader's activation has no pointer events), and the click is cleared once read and after its own task, so a later open from code never picks up a stale control; a focused opener of its own (keyboard) still wins, and a control inside a `<dialog>` is never an opener. The matrix rows hold as written. A unit test covers the container case.
- **#234:** `guard` stops with `FAIL: guard needs timeout (Linux/CI) or coreutils' gtimeout (macOS)` before any `docker run`; the other groups don't need either.
- **Also resolved in `deferred-work.md`:** the herding 4 code-review entry on spec 1.7's frozen block, since #242 settles it here.
- `frontend/e2e/nickname.spec.ts` still opens its sheet by keyboard with a WebKit comment (l. 93, 127). It wasn't in the Code Map, so it is unchanged.

## Spec Change Log

- **2026-12-08, review of herding 5 (approved by the user, Myggsaa):**
  - **Trigger:** Edge Case Hunter's claim and the implementation notes. The frozen #269 Decision ("when nothing focusable has focus") doesn't fix WebKit in this app. WebKit focuses `<main tabindex="-1">` on the click, so focus went back to `main` and both e2e tests failed.
  - **Amended:** the Decision now covers focus on a container around the control, a focused opener winning, and no opener from inside a `<dialog>`. It says "clicked", because the review also moved the record from `pointerdown` to `click` (a screen-reader activation sends a click without a press).
  - **Avoided:** a frozen line that disagrees with the code (retro A2).
  - **KEEP:** the code stays as built. No revert or re-derivation, since it already met the amended intent.

## Review Triage Log

| # | Layer | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|---|
| 1 | edge-case (claim) | `currentOpener()` is wider than the frozen #269 Decision | medium | WebKit focuses `<main tabindex="-1">` on the click, so the Decision as written fails the e2e tests in WebKit | intent_gap: the human approved widening the Decision (Spec Change Log); the code stays |
| 2 | blind, edge-case | `lastPressed` is never cleared, so a screen-reader click or a later programmatic open picks a stale control | medium | `pointerdown` is recorded and never reset; a VoiceOver activation sends `click` without `pointerdown` | patch: recorded on `click`, cleared after the click's task and once read; two tests |
| 3 | verification-gap | No test that a control inside a closed sheet is never the opener | low | Removing `!closest("dialog")` fails no test | patch: test (b) |
| 4 | verification-gap | The macOS `gtimeout` path and the missing-tool line run in no workflow | low | CI runs `guard` on Linux only | defer |
| 5 | blind | The A2 fact can't be followed in unattended `bmad-build-auto` | low | There is no human to ask in the loop | patch: the auto file stops and records it as blocked |
| 6 | blind | `hub_for(event_waiting=False)` defaults to the old behaviour | low | A future caller that leaves it out brings #273 back | patch: required keyword |
| 7 | blind | Spec 1.7's change-log line names no approver, and the herding 4 line quotes the old wording as current | low | Trace for sensor (A2) | patch |
| 8 | blind | The README has no PowerShell form, and the reset command needs the project name | low | The same paragraph gives PowerShell forms | patch |
| 9 | blind | The `ledger.month` resolution names no reset command | low | "Reset a local stack" with no command | patch: `docker compose down -v` |
| 10 | blind | The guard's failure line has no install hint | low | The hint was only in a comment | patch |
| 11 | blind | The e2e clicks don't say they are the WebKit regression check | low | A later edit could switch back to the keyboard | patch: comments, and `nickname.spec.ts`'s keyboard path is labelled deliberate |
| 12 | blind | The frozen 401 line uses "couldn't decide" without defining it | false | `epics.md:783` (the source AC) uses the same words, and the herding 4 log defines them | reject |
| 13 | blind | The `ledger.month` resolution depends on a deploy that hasn't happened | false | The playtest database doesn't exist yet, so it can't hold a row from before 2026-12-03 | reject |
| 14 | blind | Listener HMR duplicates, shared test state, and the selector matches `[tabindex="-1"]` containers | low | Dev-only, the listener sets one variable, and a container that is also focused returns itself | reject |
| 15 | edge-case | The selector leaves out `input`, `select`, `summary` and `[role=button]` openers | low | No sheet in the app opens from those | reject |
| 16 | blind | The same two rules are copied into four TOML files | low | No named drift; the header comments say they're the same | reject |
| 17 | blind | Retro A10 and `epic-2-retrospective` aren't tied to herding 5 | false | A10's row already says "partly done" (`in-progress`), and the retro stays `optional` until it runs | reject |
| 18 | edge-case | Keyboard focus return is no longer tested in a real browser | false | `nickname.spec.ts` opens its sheet by keyboard in three browsers | reject |

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache && uv run pytest` -- all pass (`APP_ENV=ci DATABASE_URL=…` for the DB tests)
- `cd frontend && npm run lint && npm run format:check && npm run stylelint && npm run typecheck && npm test` -- clean
- `cd frontend && npx playwright test continue.spec.ts penger.spec.ts` (compose stack up) -- passes in three browsers
- `sh -n infra/check-playtest-mode.sh` -- clean; `sh infra/check-playtest-mode.sh guard` with the stack up -- passes
