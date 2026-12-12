---
title: 'Fiks: Esc and then Enter right after loses the sheet''s reopen (#343)'
type: 'bugfix'
created: '2026-12-12'
status: 'done'
baseline_revision: '9214e366901c63fd34d29d6dc5a61497f208f37f'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred:
  - summary: >-
      When the browser closes a locked sheet anyway (a non-cancelable `cancel`, Android's back pressed twice), `handleClose` reopens it with `showModal()`, which moves focus to the first control rather than where the player was.
    evidence: |-
      Pre-existing in `handleClose` since Story 3.2's lock; this fix does not change that path. The lock test checks only that the sheet is open. Settle it by remembering `document.activeElement` before the reopen and focusing it again, with a vitest assertion.
    location: >-
      frontend/src/shared/ui/Sheet/Sheet.tsx:171-174
    severity: low
---

<intent-contract>

## Intent

**Problem:** Herding 6 (#314) made `Sheet` do its close work at once for × and the scrim, but Esc still closes it through the browser's late `close` event. Chromium gives focus back to the opener while closing, so Enter on the opener before that event does nothing (the parent's `open` is still true), and the late event then calls `onClose`: the reopen is lost (#343, `deferred-work.md` from the review of spec-gh-337).

**Approach:** Handle the dialog's `cancel` event (Esc, and Android's back gesture) like × and the scrim: when the sheet is not locked, prevent the browser's own close and call `closeHere()`, so focus returns and `onClose` runs inside the key's task. A locked sheet keeps today's behaviour. The `close`-event path stays for a close the browser does without a `cancel`.

IDs: NFR-2 (WCAG 2.2 AA, keyboard), AD-19 (shared UI primitives), AD-20 (focus moves checked in Playwright), UX-DR32 (Sheet; EXPERIENCE «Sheet»: «focus moves in and returns, Esc closes»). Closes #343.

## Boundaries & Constraints

**Always:** the fix lives in `frontend/src/shared/ui/Sheet/Sheet.tsx`; Esc on an unlocked sheet closes it, returns focus to the opener (or the heading) and calls `onClose` exactly once; a locked sheet (`lockedBy` set) is not closed by Esc, and if the browser closes it anyway it opens again; the late `close` event after a reopen is ignored.

**Never:** no change to the callers of `Sheet`; no Esc handling at `keydown` for the unlocked case (the `cancel` event also covers the back gesture); no weakened assertions in existing tests; no change to EXPERIENCE/DESIGN (the behaviour they describe is unchanged).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Esc, then Enter at once | unlocked sheet opened from a button; Esc; Enter on the opener before the browser's `close` event | the sheet closes, focus is on the opener, `onClose` ran once; Enter opens it again; the late event leaves it open | none |
| Esc, no reopen | as above, no Enter | closed, `onClose` once; the late event does nothing more | none |
| Locked sheet | `lockedBy` set, Esc | stays open, `onClose` not called | a non-cancelable `cancel` (browser anti-abuse) lets the browser close it, and `handleClose` opens it again |
| Non-cancelable `cancel` on an unlocked sheet | Chromium without user activation since the last prevented cancel | `closeHere()` still closes it at once; the browser's own close finds it closed | none |

</intent-contract>

## Code Map

Paths relative to the worktree `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe\.claude\worktrees\fiks-sheet-esc` (branch `fiks/sheet-esc-enter`).

- `frontend/src/shared/ui/Sheet/Sheet.tsx:196-198` -- `onCancel` today only prevents the cancel when locked. `closeHere()` (118-124) sets `closedHereRef`, calls `dialog.close()` and `finishClose()`; `handleClose()` (156-170) ignores a late event while open or after `closeHere`, reopens a locked sheet, else `finishClose()`. `handleKeyDown` (173-175) stops Esc at the key when locked. Header comment 14-21 explains the #314 design and names Esc as the browser-started close: update it.
- `frontend/src/shared/test/setup.ts:72-79` -- the jsdom polyfill: Esc keydown on the document dispatches a cancelable `cancel` on the top dialog and calls `close()` if not prevented (read-only).
- `frontend/src/shared/ui/Sheet/Sheet.test.tsx:143-185` -- the #314 test: mocks `HTMLDialogElement.prototype.close` to hold the `close` event back (`late`, `fireLate`). Reuse that pattern for Esc. `:204-237` -- the lock test (Esc keydown prevented; browser close reopens).
- `frontend/e2e/nickname.spec.ts:121-144` -- «the sheet takes focus, and the scrim and × close it …», the e2e for #314 (keyboard opener, `row`, `sheet`, `waitForSheet`, `focusInSheet`). Its comment says Esc is covered by the test above it.
- Callers (read-only, none handle Esc themselves): `grep -rl "<Sheet" frontend/src`.

## Tasks & Acceptance

**Execution:**
- `frontend/src/shared/ui/Sheet/Sheet.tsx` -- in `onCancel`, `preventDefault()` always, and call `closeHere()` when not locked; update the header comment and the `handleClose` comment (the browser-started close is now only one without a `cancel`) -- Esc goes the same way as × and the scrim.
- `frontend/src/shared/ui/Sheet/Sheet.test.tsx` -- a test like the #314 one for Esc: with `close` held back, Esc closes at once (focus on opener, `onClose` once), Enter reopens, the late event leaves it open; plus a non-cancelable `cancel` on an unlocked sheet closes it once, and a locked sheet stays open after a non-cancelable `cancel` followed by the browser's close -- fails without the fix.
- `frontend/e2e/nickname.spec.ts` -- a new test next to the #314 one: open by keyboard, hold the browser's first `close` event back in the page, press Escape and then Enter, release the held event, and assert the sheet is open with focus inside -- the real-browser check (changed at review from extending the #314 test: two presses can't force the race by timing).

**Acceptance Criteria:**
- Given the new vitest test, when run against the code before the fix, then it fails; with the fix, `npx vitest run src/shared/ui src/features src/app` passes.
- Given `npm run typecheck` and `npm run lint` in `frontend/`, when run, then both pass.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 16 findings — high 0, medium 4, low 8, false 4, maybe-false 0 (Intent auditor 4, Verification Gap 1, Edge Case Hunter 2, Blind Hunter 9)
- findings:
  - `[medium]` `[patch]` Intent auditor: the e2e step may not reproduce the race (separate key presses), so it isn't shown to tell old code from new — patched: a new e2e test holds the browser's first `close` event back in the page (capture listener on `window`), presses Escape then Enter, then releases it; run against the baseline `Sheet.tsx` it fails in Chromium, Firefox and WebKit, with the fix it passes.
  - `[false]` `[reject]` Intent auditor: the e2e covers one opener only — every caller renders the same `Sheet`, and the behaviour lives in that component; the vitest tests cover it directly.
  - `[false]` `[reject]` Intent auditor: preventing every `cancel` changes the Android back gesture and consumes history-action activation — the back press is taken by the dialog's close watcher whether or not the cancel is prevented, and the only effect of the consumed activation is that a later `cancel` may be non-cancelable, which an unlocked sheet doesn't need and a locked one handles (keydown guard; `handleClose` reopens). Opening the next sheet takes a tap or key, which restores activation.
  - `[false]` `[reject]` Intent auditor: nothing is committed, pushed or logged yet — the review runs before finalisation; commit, push and the session log follow.
  - `[medium]` `[patch]` Verification Gap: the e2e leaves the key/`close` order to timing and may pass against the old code — same root cause as the first row; patched the same way.
  - `[low]` `[patch]` Edge Case Hunter: a bubbling `cancel` from a child (a dismissed file picker) would now close the sheet — patched: `handleCancel` returns unless `event.target === event.currentTarget`; new vitest case.
  - `[medium]` `[patch]` Edge Case Hunter: the e2e usually passes without the fix — same as the first row.
  - `[low]` `[patch]` Blind Hunter: `deferred-work.md` still lists the #343 item as open — patched: marked resolved 2026-12-12.
  - `[false]` `[reject]` Blind Hunter: `preventDefault()` on an unlocked sheet's `cancel` is a cost with no benefit (back gesture gets a non-cancelable cancel next time) — see the third row: a non-cancelable `cancel` on an unlocked sheet still closes it at once through `closeHere()` (vitest covers it), and the locked case is unchanged.
  - `[low]` `[patch]` Blind Hunter: no target check in `handleCancel` — same root cause as the Edge Case Hunter row; patched there.
  - `[medium]` `[patch]` Blind Hunter: nothing shows the e2e step fails without the fix — same as the first row; now shown in all three browsers.
  - `[low]` `[patch]` Blind Hunter: the #314 e2e test's title no longer matched its scope — patched: the #314 test is back as on the baseline, and #343 has its own test.
  - `[low]` `[patch]` Blind Hunter: the non-cancelable-`cancel` test doesn't hold `close` back — patched: it runs inside `holdCloseEvents()`, fires the late event, and checks a later browser-started close still calls `onClose` once more.
  - `[low]` `[defer]` Blind Hunter: the lock test doesn't check where focus lands after `handleClose` reopens a locked sheet — pre-existing behaviour of `handleClose` (Story 3.2), not changed here; deferred.
  - `[low]` `[patch]` Blind Hunter: comments overstate the prevention and don't name the closes left to the `close` event — patched: header and `handleClose` comment say «where the browser lets it» and name a non-cancelable `cancel` on a locked sheet and a `<form method="dialog">` submit.
  - `[low]` `[patch]` Blind Hunter: `handleKeyDown`'s docstring no longer explains why the keydown guard stays — patched: it says the guard keeps a locked sheet's Esc from ever reaching `cancel`.

### 2026-12-12 — /code-review (high) on PR #513
- verdicts: 1 finding — high 0, medium 1, low 0, false 0, maybe-false 0
- findings:
  - `[medium]` `[patch]` Esc, Enter and Esc again before the first `close` event called `onClose` twice and moved focus to the `h1`: `closedHereRef` was one flag, reset on reopen, so the first late event used it up and the second ran `finishClose()` with no opener. The hole was there for × and the scrim after #314; Esc now makes it easy to hit. — patched: `pendingClosesRef` counts the sheet's own closes whose event is still to come (up in `closeHere`, down in `handleClose`, checked before the «open again» test and not reset on reopen); new vitest cases for Esc, Enter, Esc and ×, Enter, × with both events held back fail without it. Checked in a real browser that Chromium, Firefox and WebKit fire one `close` per `close()` also after a reopen, so the count can't leak.

## Design Notes

`preventDefault()` on a cancelable `cancel` makes the browser skip its own close; with a non-cancelable one (Chromium's close-watcher anti-abuse) the browser goes on to close a dialog that `closeHere()` already closed, which is a no-op by spec. So `closeHere()` alone would also work, but preventing makes the sheet the only closer where the browser lets it. Preventing consumes Chromium's history-action activation, which only decides whether a later `cancel` is cancelable; an unlocked sheet doesn't need that, and a locked one stops Esc at `keydown` already.

## Verification

**Commands:**
- `cd frontend && npx vitest run src/shared/ui src/features src/app` -- expected: all pass
- `cd frontend && npm run typecheck && npm run lint` -- expected: no errors

## Auto Run Result

Status: done

**Summary:** `Sheet` handles the dialog's own `cancel` (Esc, Android's back gesture) like × and the scrim: unless the sheet is locked, it prevents the browser's close where it can and calls `closeHere()`, so focus is back on the opener and `onClose` has run before the browser's late `close` event. Enter on the opener right after Esc opens the sheet again. A locked sheet is unchanged; a `cancel` that bubbles from a child is ignored.

**Files changed:**
- `frontend/src/shared/ui/Sheet/Sheet.tsx` -- `handleCancel` (target check, `preventDefault`, `closeHere()` when unlocked); header, `handleClose` and `handleKeyDown` comments.
- `frontend/src/shared/ui/Sheet/Sheet.test.tsx` -- `holdCloseEvents()` and `uncancelableCancel()` helpers; tests for Esc then Enter (#343), a non-cancelable `cancel`, a bubbling child `cancel`, and a non-cancelable `cancel` on a locked sheet.
- `frontend/e2e/nickname.spec.ts` -- new test «Esc and Enter right after open the sheet again (#343)».
- `.docs/implementation-artifacts/deferred-work.md` -- the #343 item marked resolved.

**Review:** 16 findings. Patched: 1 medium entry (the e2e didn't force the race; 4 rows), the bubbling-`cancel` guard (2 rows), `deferred-work.md`, the #314 test's scope, the held-back non-cancelable test, and two comment fixes. Deferred: focus after a locked sheet is reopened by `handleClose` (pre-existing, low). Rejected as false: caller coverage, the cost of `preventDefault` on an unlocked sheet (2 rows), and «not committed yet».

**Follow-up review recommended:** false -- one medium entry and no high were patched, and the patched e2e was run against both the old and the new code.

**Verification:**
- `npx vitest run src/shared/ui src/features src/app` -- 72 files, 852 tests pass. Against the baseline `Sheet.tsx` the new Esc tests fail.
- `npm run typecheck`, `npm run lint` -- clean.
- `npx playwright test e2e/nickname.spec.ts` (Chromium, Firefox, WebKit) on an own compose project (`sheetesc929`, port 18929, taken down with `down -v`) -- 15 passed. With the baseline `Sheet.tsx` built into the frontend, the #343 test fails in all three browsers at the wait for the reopened sheet.

**IDs:** NFR-2, AD-19, AD-20, UX-DR32. Closes #343.

**Residual risks:** a browser that closes the dialog on Esc without firing `cancel` still goes the old way (the late `close` event); none of the three tested browsers does.

**After PR review (2026-12-12, /code-review high):** `closedHereRef` became the count `pendingClosesRef` (see the triage log). Vitest: 72 files, 854 tests pass; typecheck and lint clean. The two new cases fail with the earlier flag.
