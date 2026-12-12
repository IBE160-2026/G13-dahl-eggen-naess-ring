---
title: 'Fiks: the payment plan row overflows /penger at 320 px (#466)'
type: 'bugfix'
created: '2026-12-12'
status: 'done'
baseline_revision: 'cd1b0cdee7f7882dc3d254d43802c4b710a05b10'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred:
  - summary: >-
      nedbetalingsplan.spec.ts failed once in WebKit at the payment plan option's month count (line 203), before /penger.
    evidence: |-
      1 failure in 5 WebKit runs on 2026-12-12 at `expect(option.note).toContain(term)`; 4 reruns passed. The assertion compares the note's month count with min(PLAN_TERM, LAST_MONTH - month) from the played path, so it depends on where the path lands; not touched by this CSS fix.
    location: >-
      frontend/e2e/nedbetalingsplan.spec.ts:203
    severity: low
---

<intent-contract>

## Intent

**Problem:** `main` has been red in CI since Story 7.8 (#474): `frontend/e2e/nedbetalingsplan.spec.ts` («a crisis month's payment plan …») fails in WebKit and Firefox (run only on push to main) and in Chromium on Windows, at `expectNoHorizontalScroll` on /penger at 320 px (1 px overflow). The card «Kortgjelda delt opp» (`PaymentPlanPanel.tsx`) has an `AccountRow` titled «Nedbetalingsplan» with the sub «Kortet er sperret til planen er betalt» and the amount «−6 982 kr». Its min-content width is 273 px, the room inside the card is 256 px: the title is one word with no break opportunity and `.amount` is `white-space: nowrap`. `.text { min-width: 0 }` lets the flex item shrink but does not lower the row's min-content contribution, so the card and the bank column (288 px) are stretched to 305 px. Chromium on Linux (the PR job) renders the font a little narrower and passes.

**Approach:** Fix it once in the shared `AccountRow`: the title and sub line may break anywhere (`overflow-wrap: anywhere` on `.text`), the project's existing pattern for text next to a no-wrap amount (Bank `.costTitle`, the «Hvorfor?» panel in DESIGN). Unlike `break-word`, `anywhere` counts in min-content, so the row's min-content becomes icon + gaps + amount and no long Norwegian compound can widen a card again. Add an e2e check that is independent of fonts: at 320 px, a cloned account row with a very long title, sub and amount must not cause horizontal scroll. Record the behaviour in DESIGN.md's «Account row».

IDs: NFR-7 (320 px without horizontal scroll), UX-DR (DESIGN «Account row»). Closes #466 when the test is green in all three browsers.

## Boundaries & Constraints

**Always:** the change lives in `frontend/src/shared/ui/AccountRow/AccountRow.module.css`; the amount keeps `white-space: nowrap` (an amount is never broken); the row layout (icon, text, amount at the right) stays as DESIGN draws it at every width.

**Never:** no change to `belongings`, `seeded_runs.py`, the engine or any text; no per-text fix in `PaymentPlanPanel.tsx`; no `min-width: 0`/`overflow: hidden` on cards or the column (that would hide overflow inside the card rather than remove it); no `hyphens: auto` (it would also hyphenate ordinary multi-word sub lines at line ends, and its dictionaries differ between browsers).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Plan row at 320 px | «Nedbetalingsplan» / «Kortet er sperret …» / «−6 982 kr» | the row fits the card; the title breaks inside the word only if it doesn't fit; no horizontal scroll in Chromium, Firefox, WebKit | none |
| Very long compound | title and sub of 40+ letters without spaces, a long amount | the text wraps inside its column, the amount stays on one line at the right; no horizontal scroll | none |
| Normal rows | «Sparekonto», «Brukskonto» at 390 px and up | unchanged: nothing breaks, the text fits on one line | none |

</intent-contract>

## Code Map

Every path is relative to the worktree root `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe\.claude\worktrees\fiks-planrad` (branch `fiks/planrad-320`).

- `frontend/src/shared/ui/AccountRow/AccountRow.module.css` -- `.text` (grid, `flex: 1`, `min-width: 0`), `.title`, `.sub`, `.amount` (`white-space: nowrap`). The fix goes on `.text`.
- `frontend/src/shared/ui/AccountRow/AccountRow.tsx` -- markup `li.row > span.icon + span.text(span.title, span.sub?) + span.amount` (read-only).
- `frontend/src/features/credit/PaymentPlanPanel.tsx` -- the row that triggers it (read-only).
- Other users of the row: `src/app/(start)/penger/Bank.tsx:411-413` (region «Kontoene dine»), `features/credit/CardPanel.tsx`, `LoanPanel.tsx`, `FamilyLoanPanel.tsx` (read-only; all gain the fix).
- `frontend/src/app/(start)/penger/Bank.module.css:249-252` -- `.costTitle { min-width: 0; overflow-wrap: anywhere; }`, the reuse pattern.
- `frontend/e2e/penger.spec.ts` -- first test opens /penger on a seeded life with the «Kontoene dine» list; `checkEveryWidth` there. `e2e/helpers.ts:46` `expectNoHorizontalScroll`.
- `.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/DESIGN.md:333` -- «Account row».

## Tasks & Acceptance

**Execution:**
- `frontend/src/shared/ui/AccountRow/AccountRow.module.css` -- add `overflow-wrap: anywhere` to `.text` with a comment why -- removes the unbreakable word from the row's min-content.
- `frontend/e2e/penger.spec.ts` -- in the first test, at 320 px on /penger, clone the first «Kontoene dine» row into the same list with a 40+ letter title, a long unbroken sub and a long amount, assert no horizontal scroll and that the clone's amount stays on one line, then remove the clone -- a font-independent guard that also runs in the PR's Chromium job.
- `.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/DESIGN.md` -- «Account row»: the title and sub break anywhere rather than widen the card; the amount never wraps (dated 2026-12-12, this fix).

**Acceptance Criteria:**
- Given a life in a payment plan, when /penger is shown at 320 px in Chromium, Firefox and WebKit, then `nedbetalingsplan.spec.ts` passes (no horizontal scroll).
- Given /penger at 320 px with an account row whose title and sub are one 40+ letter word, when the page is measured, then `scrollWidth` does not exceed `clientWidth`.
- Given the other /penger e2e files (`penger`, `forbrukslan`, `kredittkort`), when run in Chromium, then they pass.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 20 findings — high 0, medium 0, low 9, false 11, maybe-false 0 (Blind Hunter 12, Edge Case Hunter 1, Verification Gap 0, Intent auditor 7)
- findings:
  - `[low]` `[reject]` Blind Hunter: the Intent cites NFR-7, but 320 px without horizontal scroll is NFR-1 (prd.md:1379) — real, but the fix edits this build's spec (frozen intent); the right IDs (NFR-1, UX-DR3, UX-DR23) are recorded under Auto Run Result for the PR.
  - `[low]` `[reject]` Blind Hunter: «UX-DR (DESIGN «Account row»)» has no number — same as above; UX-DR3 (responsive shell) and UX-DR23 (Bank) are named under Auto Run Result.
  - `[false]` `[reject]` Blind Hunter: `amountLines` proves nothing because `.amount` is `nowrap` — it guards the matrix's «the amount never wraps»: if `nowrap` were dropped, «−1 234 567 890 kr» would wrap at its spaces in the narrow row and the check would fail.
  - `[low]` `[patch]` Blind Hunter: the sub line's wrapping is never asserted — added `subLines > 1` (clone sub height ÷ the real sub's height).
  - `[low]` `[patch]` Blind Hunter: the matrix row «Normal rows» has no test — at 390 px each real «Kontoene dine» title is asserted to be one line high (within 1 px of its line-height).
  - `[low]` `[patch]` Blind Hunter: neither DESIGN nor the spec says the real title now breaks mid-word without a hyphen — DESIGN «Account row» now says a word that does not fit breaks inside the word, with no hyphen.
  - `[false]` `[reject]` Blind Hunter: the clone guards the Bank card, not `PaymentPlanPanel`'s — the defect is the row's own min-content contribution, independent of the card around it; the real plan card stays covered by `nedbetalingsplan.spec.ts` at every width, green in all three browsers.
  - `[low]` `[patch]` Blind Hunter + Edge Case Hunter (same root cause): the fallback sub cloned the title span and would measure `.title` styling — the fallback is gone; the clone is made from a real row with a sub line and throws if there is none.
  - `[low]` `[patch]` Blind Hunter: the file's header comment does not mention the #466 step — one sentence added.
  - `[low]` `[reject]` Blind Hunter: the check sits inside a long unrelated test — a separate test would need its own seeded life and sign-up (more setup for no new coverage); a failure there is a real regression either way.
  - `[false]` `[reject]` Blind Hunter: the spec commits an absolute local path — the sibling specs (e.g. `spec-fiks-kreditt-for-frysen.md`) use the same Code Map convention; also a spec edit.
  - `[false]` `[reject]` Blind Hunter: the spec does not say where the three-browser result is recorded — it is recorded under Auto Run Result below; also a spec edit.
  - `[false]` `[reject]` Intent auditor: the guard does not render the real plan row — the real row is covered by the unchanged `nedbetalingsplan.spec.ts`, run green in Chromium, Firefox and WebKit (see Verification results).
  - `[false]` `[reject]` Intent auditor: PR CI runs only Linux Chromium — by design; the clone uses oversize strings so the guard fails there without the fix (checked by turning the fix off for the clone).
  - `[false]` `[reject]` Intent auditor: other shared rows are not changed (reading A2) — every page's `checkEveryWidth` at 320 px stays green in the runs below; the intent asks for the fix in shared CSS of the row or card, which this is.
  - `[false]` `[reject]` Intent auditor: the visual result of «Nedbetalingsplan» is unchecked — the choice is argued in the spec (robust, existing pattern), and DESIGN now states the mid-word break.
  - `[false]` `[reject]` Intent auditor: the test mutates the DOM rather than using app data — intended: it makes the guard font-independent.
  - `[false]` `[reject]` Intent auditor: no vitest — jsdom has no layout; the intent allows e2e.
  - `[false]` `[reject]` Intent auditor: ownership reading E2 — the caller's intent places credit and shared UI in this package's scope; `belongings` and `seeded_runs.py` are untouched.
  - `[low]` `[patch]` (same group as the fallback-sub finding above; Edge Case Hunter's JSON row) — handled by the same fix.

## Verification

**Commands:**
- `cd frontend; npx vitest run src/shared/ui/AccountRow src/features/credit "src/app/(start)/penger"` -- expected: all pass
- `cd frontend; npm run typecheck; npm run lint; npx prettier --check .` -- expected: clean
- With the `lifemode-review` stack on port 8090 built from this worktree: `npx playwright test e2e/nedbetalingsplan.spec.ts` (chromium, firefox, webkit) and `npx playwright test e2e/penger.spec.ts e2e/forbrukslan.spec.ts e2e/kredittkort.spec.ts --project=chromium` -- expected: all pass

## Auto Run Result

Status: done

**Choice and why:** `overflow-wrap: anywhere` on the account row's `.text` (title and sub). It is the project's existing pattern for text beside a no-wrap amount (Bank `.costTitle`, the «Hvorfor?» panel), and unlike `break-word` it lowers the row's min-content, so no one-word Norwegian compound can widen a card or the bank column again, in any font. Rejected: `min-width: 0`/`overflow: hidden` on cards or the column (hides the overflow inside the card, where the title would run under the amount); `hyphens: auto` (also hyphenates ordinary sub lines at line ends, dictionaries differ between browsers, and it does not change min-content on its own); moving the amount under the text (changes DESIGN's row shape for every row at narrow widths). The cost: at 320 px «Nedbetalingsplan» breaks inside the word without a hyphen in browsers whose font is wide enough; DESIGN says so.

**Files changed:**
- `frontend/src/shared/ui/AccountRow/AccountRow.module.css` -- `overflow-wrap: anywhere` on `.text`, with the reason.
- `frontend/e2e/penger.spec.ts` -- at 320 px a cloned «Kontoene dine» row with a 47-letter title, a 50-letter sub and «−1 234 567 890 kr»: title and sub wrap, the amount stays one line flush right, no horizontal scroll; at 390 px the real titles are one line. Header comment updated.
- `.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/DESIGN.md` -- «Account row»: title and sub break anywhere (inside a word, no hyphen) rather than widen the card; the amount never wraps.

**IDs for the PR:** NFR-1 (every screen size, no horizontal scroll; the Intent's «NFR-7» is a slip), UX-DR3 (responsive shell), UX-DR23 (Bank). Closes #466.

**Review:** 20 findings; 5 patch groups applied (sub-line assertion, «Normal rows» check, real-sub clone without fallback, header comment, DESIGN note on mid-word break), 0 deferred from review, the rest rejected with reasons in the triage log. Patched by verdict: high 0, medium 0, low 5. Follow-up review: false.

**Verification (2026-12-12, Windows, `lifemode-review` on 8090 built from this worktree):**
- vitest `AccountRow`, `features/credit`, `app/(start)/penger`: 11 files, 182 tests pass. typecheck, lint (0 warnings), prettier: clean.
- `nedbetalingsplan.spec.ts` + `penger.spec.ts`: 12 passed (Chromium, Firefox, WebKit). Before the fix `nedbetalingsplan` failed here in all three.
- `forbrukslan`, `kredittkort`, `kortbruk`, `kortvarsel` in Chromium: 4 passed.
- The new guard was checked to fail in Chromium with the fix turned off for the clone.

**Residual risks:** one of five WebKit runs of `nedbetalingsplan.spec.ts` failed earlier, before the payment plan, at `expect(option.note).toContain(term)` (line 203, the plan's month count on /hjem); four reruns in WebKit and all Firefox/Chromium runs passed. It is unrelated to this CSS change (deferred below). #466 should be closed once main's push run is green in all three browsers.
