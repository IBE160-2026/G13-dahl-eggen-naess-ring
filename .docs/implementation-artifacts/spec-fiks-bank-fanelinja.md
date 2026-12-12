---
title: 'Fiks: the bank and the fixed tab bar (#504, #325, #324, #286)'
type: 'bugfix'
created: '2026-12-12'
status: 'done'
baseline_revision: '9214e366901c63fd34d29d6dc5a61497f208f37f'
review_loop_iteration: 0
followup_review_recommended: true
context: []
warnings: ['multiple-goals']
deferred:
  - summary: >-
      The original #324 sighting (macOS, Chrome, 320 px and 200 % zoom) was not reproduced; the tab's own ring is the inferred cause.
    evidence: |-
      Playwright against a separate stack found no bank, hub, plan or year control under the tab bar at 320 x 640 or 160 x 320 in Chromium or Firefox, before or after the change. What matches "the ring over the Penger tab" is the selected tab's ring 7 px outside the whole tab. Settled by tabbing /penger by hand in Chrome on macOS at 320 px and 200 % zoom after merge.
    location: >-
      frontend/src/shared/ui/AppShell/AppShell.module.css
    severity: medium (unverified)
---

<intent-contract>

## Intent

**Problem:** Four small bank and tab-bar defects. #504: a slow BSU withdrawal whose sheet is closed (offline with ×, or after leaving the bank and coming back) shows no «Prøv igjen» anywhere: `transferRetry` in `Bank.tsx` leaves the transfer's out for every withdrawal, and the offline bar has none while an action waits. #325: the BSU withdrawal sheet has no accessible description, so a screen reader hears only «Ta ut hele BSU-en?». #324: at 320 px and 200 % zoom in Chrome the focus ring was seen «over the Penger tab», away from the control. #286: on the hub the interest chip sits behind the fixed CTA and tab bar until the player scrolls.

**Approach:** #504 mirrors #458's sell sheet: the transfer's «Prøv igjen» is left out only while the BSU sheet is open (`confirming`, the existing open state, is the `withdrawSheetOpen` the triage asked for). #325 points the sheet's `describedBy` at the figures (`dl`) and the sentence. #324 and #286 share one root cause, hard-coded bar sizes: the tab bar is 66 px, not the 57 px the hub's CTA assumes, and its ring is drawn 7 px outside the whole tab, so it is cut by the screen's edge and spills over the page. One set of CSS variables in `global.css` (`--tabbar-height`, `--cta-height`, `--focus-clear-bottom`) now sets the bar's height, places the CTA and sets every tab page's focus clearance, and the tab's ring is drawn inside the tab.

IDs: FR-22, FR-45 (BSU withdrawal), NFR-2 (WCAG 2.2 AA: 2.4.7, 2.4.11), AD-19 (tokens, CSS Modules), UX-DR3 (responsive shell), UX-DR12 (focus ring), UX-DR32 (sheet), UX-DR38 (hub), UX-DR44.

## Boundaries & Constraints

**Always:** one «Prøv igjen» on screen at a time; the sheet keeps its locks; every page with the tab bar keeps at least EXPERIENCE's 150 px clearance; the global focus ring stays as it is everywhere except inside the tab bar; DESIGN and EXPERIENCE say what the code does.

**Never:** no new player text, no change to `content/`, the engine or `kernel.py`; no JavaScript measuring of the bars (CSS only); no change to the page paddings (`.main`, `.hub`), which already leave room to scroll everything clear.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Sheet open, still trying | withdrawal pending > 5 s, sheet open | only the sheet's «Prøv igjen» | — |
| Sheet closed offline | offline, × closes the sheet, back online, still trying | the transfer section's «Prøv igjen», which resends `bsu_withdraw` | — |
| Back in the bank | withdrawal still trying, bank remounted, sheet closed | the transfer section's «Prøv igjen» | — |
| Sheet description | sheet opened | dialog's description: payout line, clawback line, sentence | — |
| Tab focused | Tab reaches the tab bar at 320 × 640 and 160 × 320 | each tab's ring inside the tab and on screen | — |
| Hub CTA | below 768 px | CTA 12 px (`--space-3`) above the tab bar | — |

</intent-contract>

## Code Map

- `frontend/src/app/(start)/penger/Bank.tsx` -- `transferRetry` (~l. 247); `confirming` is the BSU sheet's open state; header comment l. 47-51.
- `frontend/src/app/(start)/penger/BsuWithdrawSheet.tsx` -- `Sheet` takes `describedBy` (see `features/belongings/OwnedMoped.tsx` `MopedSellSheet`); header comment wrongly said the offline bar has its own «Prøv igjen» (`BankStatus.tsx`: `onRetry={pendingAction ? undefined : retryNow}`).
- `frontend/src/app/(start)/penger/BankStatus.test.tsx` -- BSU tests (~l. 930-1170); the sell-sheet pair at ~l. 1690-1760 is the pattern for #504.
- `frontend/src/shared/styles/global.css` -- `:root` variables; the global `:focus-visible` ring (`!important`).
- `frontend/src/shared/ui/AppShell/AppShell.module.css` -- `.tabbar`, `.tab`, the selected tab's `outline-offset: 7px`.
- `frontend/src/app/(start)/hjem/Hub.module.css` -- `.cta` bottom `57px + space-3`; `.hub :focus` clearance.
- `Bank.module.css`, `Job.module.css`, `Plan.module.css`, `Phone.module.css`, `YearScreen.module.css` -- each `scroll-margin-bottom: 150px`.
- DESIGN.md «Focus ring» (l. 312), EXPERIENCE.md «Focus not obscured (2.4.11)» (l. 264).

## Tasks & Acceptance

**Execution:**
- `Bank.tsx` -- `transferRetry` leaves out the transfer's «Prøv igjen» for a withdrawal only while `confirming`; comments updated.
- `BsuWithdrawSheet.tsx` -- ids on the `dl` and the sentence, `describedBy` on the `Sheet`; header comment corrected.
- `BankStatus.test.tsx` -- `toHaveAccessibleDescription` on the dialog; two tests for #504 (closed offline, back in the bank).
- `global.css` -- `--tabbar-height` (67 px + safe area), `--cta-height` (56 px), `--focus-clear-bottom` (max of 150 px and the tab bar + 24 px).
- `AppShell.module.css` -- `.tabbar` height from the variable, `.tab` line-height 18 px; tab ring inside the tab (outline offset -3 px, inset 9 px halo).
- `Hub.module.css` -- CTA from `--tabbar-height`; `.hub` sets `--focus-clear-bottom` with the CTA added.
- The five other page CSS files -- `scroll-margin-bottom: var(--focus-clear-bottom)`.
- `frontend/e2e/fanelinje.spec.ts` -- new: tab through /hjem (February, with the chip) and /penger at 320 × 640 and 160 × 320: no focused control or its ring under a fixed bar; each tab's ring inside the screen and the bar; CTA 12 px above the bar. Chromium and Firefox (WebKit skips links on Tab).
- DESIGN.md, EXPERIENCE.md -- the tab ring and the clearance.

**Acceptance Criteria:**
- Given the bank below 768 px, when the player tabs to the end of the page and into the tab bar, then no focused control is under the tab bar and the focused tab's ring is fully visible inside the bar.
- Given an iPhone with a home indicator, when a hub control is focused, then it scrolls clear of the CTA and the tab bar (the clearance includes the safe area).

## Design Notes

Root cause of #324, found with Playwright against a separate stack (port 18930): no bank control was under the tab bar at 320 × 640 or 160 × 320 in Chromium or Firefox, before or after; the 150 px clearance already worked. What matches «the ring over the Penger tab» is the tab's own ring: the selected tab had `outline-offset: 7px` around the whole 66 px tab, so the ring spilled 10 px over the page and its bottom and side edges fell off the screen. Drawing it inside the tab keeps DESIGN's rule (outline outside the halo) and keeps it whole. The tab bar's real height (66 px, not 57) also put the hub's CTA 3 px above the bar instead of 12, and on iOS the hub's clearance (150 px) was less than tab bar + safe area + gap + CTA (~180 px). For #286 the chip at 390 × 844 now lies wholly below the fold (the scene fills the first screen), the page has room to scroll it clear, and focus scrolls it clear of the CTA.

## Verification

**Commands:**
- `npx vitest run --project unit "src/app/(start)/penger" "src/app/(start)/hjem" src/shared/ui/AppShell` -- all pass.
- `npm run typecheck`, `npm run lint`, `npm run stylelint`, `npx prettier --check "src/**/*.{ts,tsx,css}"` -- clean.
- `E2E_BASE_URL=http://localhost:18930 npx playwright test fanelinje` against `docker compose -p fanelinja930` -- passes in Chromium and Firefox.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 22 findings — high 0, medium 4, low 11, false 6, maybe-false 1
- findings:
  - `medium` `patch` (blind) The 67 px tab bar is a fixed `height`, so a change to the tab's parts clips it instead of growing — `.tabbar` now `min-height: var(--tabbar-height)`, `.tab` `line-height: 1.5`.
  - `medium` `patch` (blind) Fixed px height and line-height break text-only enlargement (1.4.4) — same fix: the bar grows with larger text.
  - `low` `reject` (blind) The inset halo is partly painted under a badge, a dot or the 44 px pill at 160 px — the 3 px ink outline stays whole on every edge, so focus stays visible; covering the halo too would need per-child stacking.
  - `false` `reject` (blind) #286 is not fixed at rest and the CTA now covers more — covered height from the bottom is 66+56 = 122 px before and 67+56 = 123 px after, with the 12 px gap now showing page; at rest a fixed CTA (DESIGN) always sits over something, the page has room to scroll the chip clear, and at 390 x 844 the chip is wholly below the fold.
  - `low` `reject` (blind) Acceptance criteria do not restate #504, #325, #286 in Given/When/Then — fix edits this spec; the I/O matrix covers them and the tests pin them.
  - `low` `reject` (blind) The iPhone safe-area criterion is never verified — Playwright and jsdom cannot set `env(safe-area-inset-bottom)`; fix edits the spec; named as a manual device check in the PR.
  - `false` `reject` (blind) Reopening the sheet while the withdrawal is still trying is unspecified — «Ta ut hele BSU-en» is `locked={offline || saving}` and its onClick returns while saving (Bank.tsx), so it cannot reopen.
  - `low` `reject` (blind) e2e covers /hjem and /penger only — the other pages' value is `max(150px, 67px + safe area + 24px)` = 150 px, as before; a probe of /plan and /aaret at both sizes found nothing covered.
  - `low` `reject` (blind) The spec says 66 px, the code 67 px — fix edits this spec; 66 px is the measured old bar, 67 px the new one with the 18 px line.
  - `false` `reject` (blind) DESIGN.md's focus-ring entry contradicts itself — inside the tab the outline is still on the outside of the halo, as the entry's ink-filled rule says.
  - `false` `reject` (blind) UX-DR44 is mis-cited — `transferRetry` is the «Prøv igjen» of the transfer's amount entry, whose Saving state EXPERIENCE «Amount entry» (UX-DR44) defines.
  - `low` `patch` (blind) The hub's clearance ignores the 768 px breakpoint — `.hub` sets `--focus-clear-bottom: 150px` in the existing media block.
  - `low` `patch` (blind) The e2e `covered` check adds the ring's reach vertically only — `across` now adds it on both sides; the hard-coded 6 px halo part is rejected (reading the spread from the computed shadow string adds parsing for a value DESIGN fixes).
  - `medium` `patch` (edge) Fixed px bar and line clip under text-only enlargement — same fix as the first row.
  - `low` `reject` (edge) A CTA label wrapping past 56 px makes the hub clearance too small — the CTA is `min-height: 56px` with a 1.2 line height, so it needs three lines to grow; at 160 px wide it measured 56 px.
  - `low` `patch` (edge) The ring's reach is not applied sideways in the e2e check — same fix as above.
  - `medium` `patch` (verification-gap) The hub's own clearance is untested; with safe area 0 the global 150 px also passes — the e2e test now asserts on /hjem that each focused control's `scroll-margin-bottom` is at least the fixed CTA's distance from the bottom plus 24 px, and that the CTA is found.
  - `maybe-false` `defer` (intent) The #324 diagnosis (the tab's own ring) is not established against the reporter's macOS Chrome — needs a manual check on macOS Chrome; deferred.
  - `false` `reject` (intent) #286's first-view symptom is not asserted — as the blind row on #286.
  - `low` `reject` (intent) The other tab pages are not in the e2e test — as the blind row on coverage.
  - `low` `reject` (intent) The safe-area criterion is untested — as the blind row on the safe area.
  - `false` `reject` (intent) #504's offline bar still has no «Prøv igjen» while an action waits — the issue is that none shows anywhere; the transfer section's now does, and two «Prøv igjen» on screen is what #458 removed.

## Auto Run Result

Status: done

**Summary:** #504: the transfer's «Prøv igjen» is left out for a BSU withdrawal only while its sheet is open. #325: the withdrawal sheet is described by its figures and sentence. #324 and #286: CSS variables in `global.css` for the tab bar's height, the CTA and the focus clearance; the tab bar is at least that height, the hub's CTA sits 12 px above it, the hub's clearance adds the CTA, and the tab's focus ring is drawn inside the tab.

**Files:** `Bank.tsx` (retry rule), `BsuWithdrawSheet.tsx` (description), `BankStatus.test.tsx` (description + two #504 tests), `global.css` (variables), `AppShell.module.css` (bar height, label line, tab ring), `Hub.module.css` (CTA, clearance), `Bank/Job/Plan/Phone/YearScreen` CSS (shared clearance), `e2e/fanelinje.spec.ts` (new), DESIGN.md and EXPERIENCE.md.

**Review:** 4 patched entries (2 medium: the bar's text growth, the hub clearance test; 2 low: the desktop clearance, the sideways ring reach); 1 deferred (the macOS Chrome check); 17 rejected rows, reasons in the triage log.

**Follow-up review recommended: true** (2 medium patched on a first pass). Unverified risk: with text-only enlargement the bar can now grow past `--tabbar-height`, which shrinks the CTA's gap and the clearance; no browser check covers text-only zoom.

**Verification:** vitest penger, hjem and AppShell 211/211; typecheck, lint, stylelint and Prettier clean; `fanelinje.spec.ts` against the stack `fanelinja930` on port 18930 passes in Chromium and Firefox (WebKit skipped); the two #504 tests fail with the old rule.

**Residual risks:** the iPhone safe area and the macOS Chrome sighting need a manual check; WebKit is not covered by the new e2e test.
