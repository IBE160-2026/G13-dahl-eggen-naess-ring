---
title: 'Fiks: the loan card says the rest becomes debt at 20 (#493)'
type: 'bugfix'
created: '2026-12-12'
status: 'done'
baseline_revision: '2a8dcd8eaad87d263b7f9d3025d2e5d3d4fd5f28'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred:
  - summary: >-
      The loan offer's sheet («Se hva et lån koster») shows the full-term cost for every term, but says nothing about the rest becoming debt at 20, though every 24- and 36-month loan (the loan opens in month 37) and every 12-month loan taken after month 48 runs past month 60.
    evidence: |-
      Blind Hunter finding 1. `loan.quote(config, amount, term)` doesn't know the month; the player first sees T-795 on the loan card after taking the loan. The intent (#493) covers the running loan's card only; a line in the sheet needs a quote field and a text decision (reuse T-795 or a new draft), which is the group's call (FR-19, FR-25).
    location: >-
      backend/app/features/credit/engine/view.py _loan_offer; frontend/src/features/credit/LoanPanel.tsx LoanSheet
    severity: medium
  - summary: >-
      T-795 (`crisis`/`plan.rest`) now has a second use, on the loan card, but its YAML comment names only the payment plan's; a later rewrite for the plan alone would change the loan card too.
    evidence: |-
      Blind Hunter finding 8. The fix may not edit texts in `content/library/v1` (issue rules), so the second use is recorded in this spec, the PRD (FR-25), EXPERIENCE and the `view.py` docstring; the content lead should know when polishing T-795 (NFR-8).
    location: >-
      content/library/v1/texts/T-795.yaml
    severity: low
---

<intent-contract>

## Intent

**Problem:** A consumer loan whose instalments run past month 60 (any 36-month loan taken from 18, a 24-month loan taken after month 36, a 12-month loan taken after month 48, or a loan paid down too little) shows «Avdrag igjen» counted only to month 60 (#467), but the loan card on `/penger` never says that what is left then becomes debt at 20 (rule 13). The payment plan says it with T-795 in its crisis step (#493).

**Approach:** Add the nullable field `rest_note` to the loan's `current` view (`LoanCurrentView`). It holds the existing crisis text T-795 `plan.rest` («Det som er igjen når du fyller 20, blir gjeld.»), unchanged, while the life is active and the loan would still owe something after the instalments it has left by month 60; otherwise null. `LoanPanel.tsx` shows it under the rows as the card's note. No new text: T-795 already says exactly this and is not tied to the plan in its wording, so no NFR-8 draft is needed.

IDs: FR-25, FR-45, NFR-4, NFR-8, AD-13, AD-16, UX-DR25, UX-DR44. Rule set: rules 4 and 13. Text: T-795 (reused). No T-ID reserved.

## Boundaries & Constraints

**Always:** the condition is computed by the engine with the same month walk as `instalments_by_last` (interest, then the payment, or everything in the term's last month), so the counter and the line never disagree; the frontend only shows the string; `openapi.json`, `schema.d.ts` and the view fixtures are regenerated, never edited by hand.

**Never:** change T-795 or any other text or figure in `content/library/`; touch `kernel.py`, `manifest.yaml`, tuning figures, the payment plan's card, or the inbox (PR #525); add a line after the life is over (the ending shows the debt).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Late loan | 20 000 kr / 12 taken in month 55, open month 56 | «Avdrag igjen» 4 and `rest_note` = T-795 | none |
| Loan ends by 60 | 20 000 kr / 12 taken in month 37 or 40 | `rest_note` null | none |
| 36-month loan | 20 000 kr / 36 taken in month 40 | `rest_note` = T-795 | none |
| Paid down so it ends by 60 | late loan, then `pay_loan` leaves less than the instalments by 60 cover | `rest_note` null | none |
| Month 60 | a loan still running in month 60 (no «Neste avdrag» row) | `rest_note` = T-795 | none |
| Life over | status ended with a loan left | `rest_note` null | none |

</intent-contract>

## Code Map

Paths are relative to the worktree `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe\.claude\worktrees\fiks-laanekort-rest` (branch `fiks/laanekort-rest`).

- `backend/app/features/credit/engine/loan.py:162` `instalments_by_last` -- the month walk to month 60; split out a walker that also returns the balance left after month 60 (as built: `walk_to_last`, returning both), and keep `instalments_by_last`'s signature.
- `backend/app/features/credit/engine/view.py:407` `LoanCurrentView`; `:948` `_instalments_left`; `:960` `_loan_current` -- add the field and fill it; the module docstring's loan paragraph (`:65-71`) names the new line.
- `backend/app/features/credit/engine/crisis.py:57` `CRISIS_TEXTS = "crisis"` -- T-795's kind; `crisis_view.py:207,332` read `plan.rest` the same way.
- `content/library/v1/texts/T-795.yaml`, `content/library/test-v1/texts/T-795.yaml` -- read-only. The test content set renders it «Krise plan.rest» (`test_plan.py:459`).
- `backend/app/features/credit/tests/test_loan.py:450-470` -- the #467 tests and `_rows`/`_months`/`_taken` helpers.
- `frontend/src/features/credit/LoanPanel.tsx` `RunningLoan` -- render the note after the rows with `styles.note` (`Credit.module.css:204`, the card's «full» note).
- `frontend/src/features/credit/LoanPanel.test.tsx:120` `CURRENT` -- the typed fixture.

## Tasks & Acceptance

**Execution:**
- `backend/app/features/credit/engine/loan.py` -- add `walk_to_last(month, balance, rate, payment, last_of_term) -> tuple[int, int]` (the count and what is left), which `instalments_by_last` wraps -- one walk for the counter and the line.
- `backend/app/features/credit/engine/view.py` -- `rest_note: str | None` on `LoanCurrentView`; in `_loan_current`, one `walk_to_last` call gives both «Avdrag igjen» and the rest; T-795 when status is active and the rest > 0, else None; docstring -- the view carries the line (AD-13).
- `backend/app/features/credit/tests/test_loan.py` -- tests for every row of the matrix.
- `openapi.json`, `frontend/src/shared/api/schema.d.ts`, `frontend/src/shared/test/fixtures/views/*` -- regenerate.
- `frontend/src/features/credit/LoanPanel.tsx` (+ test) -- show `current.rest_note` as a note under the rows; test shown and absent.
- `.docs/planning-artifacts/prds/prd-IBE160-G13-2026-10-22/prd.md` (FR-25), `.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/EXPERIENCE.md` («Consumer loan» row), `.docs/implementation-artifacts/deferred-work.md` -- record the behaviour as built and resolve the deferred item.

**Acceptance Criteria:**
- Given a running loan whose instalments by month 60 don't pay it off, when `/penger` renders, then the loan card shows «Det som er igjen når du fyller 20, blir gjeld.» under its rows.
- Given a loan that is paid off by month 60, when `/penger` renders, then no such line shows.

## Spec Change Log

- 2026-12-12 (review pass 1, patch): Blind Hunter noted that `_loan_current` walked the months twice (the counter and the line), though this spec promised one walk. Amended the Code Map and Tasks from `left_after_last` to `walk_to_last` returning both values, called once. Avoids a counter and a line computed by two calls that could drift. KEEP: the line uses the same walk as «Avdrag igjen», is null once the life is over, and shows in month 60.

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 14 findings — high 0, medium 1, low 8, false 3, maybe-false 0 (+ Edge Case Hunter: 0 findings; Verification Gap: no gaps)
- findings:
  - `[medium]` `[defer]` Blind Hunter 1: the offer sheet doesn't warn before a loan that runs past 60 is taken — real (every 24/36-month loan) but outside #493 (the running loan's card); deferred in frontmatter as a group decision.
  - `[low]` `[patch]` Blind Hunter 2: the PRD line made the condition sound rarer (omitted 24-month loans) — PRD now says every 24- or 36-month loan and a 12-month loan taken after month 48.
  - `[low]` `[patch]` Blind Hunter 3: the `last_of_term` boundary (12 months taken in 48 vs 49) was untested — added month 48 to the no-line test and a month-49 test; plus both 24 and 36 months taken in 37.
  - `[low]` `[reject]` Blind Hunter 4: no test at the exact payoff edge — the walk is the same function the counter uses and is tested directly; an exact-kroner edge test needs hand-computed interest and adds little.
  - `[low]` `[patch]` Blind Hunter 5: only status `ended` tested — the life-over test is parametrized over `ended` and `completed`.
  - `[low]` `[patch]` Blind Hunter 6: two walks instead of one — `walk_to_last` returns (count, rest), called once in `_loan_current`.
  - `[false]` `[reject]` Blind Hunter 7: fixtures listed as regenerated but none changed — they were regenerated (seed + dump-view-fixtures against an own Postgres); no CI player has a running loan, so the dump equals the committed files.
  - `[low]` `[defer]` Blind Hunter 8: T-795's second use isn't recorded in the text file — the fix may not edit v1 texts; deferred for the content lead.
  - `[false]` `[reject]` Blind Hunter 9: the deferred-work entry contradicts itself — the «(Resolved …)» prefix on the original summary is the file's pattern (see the #467 entry above it), and the prefix says T-795 was reused.
  - `[low]` `[patch]` Blind Hunter 10: the engine docstring named a view concern — `walk_to_last`'s docstring now says only what it computes; the inline render follows `view.py`'s own `_text` style (that helper is bound to `credit` texts).
  - `[low]` `[patch]` Blind Hunter 11: the frontend test's name claimed month-60 knowledge — renamed «shows no rest note when the view has none».
  - `[low]` `[reject]` Intent audit: no test renders the v1 sentence end to end — the backend test pins the key through the test content set (as `test_plan.py` does for the plan), the frontend test pins the rendering, and the content check loads T-795 in v1.
  - `[low]` `[reject]` Intent audit: the PRD was updated though the coordinator named DESIGN/EXPERIENCE/spine — CLAUDE.md makes the PRD the source for what the game does; adding an as-built line there is the project's practice.
  - `[false]` `[reject]` Intent audit: the issue asked for a new text — the coordinator's instruction makes a new text conditional on no existing text fitting; T-795 fits word for word.

## Design Notes

Why reuse T-795: its words («Det som er igjen når du fyller 20, blir gjeld.») name no plan, so they read right under a loan; a second text with the same words would be two texts to keep in step. It is kind `crisis` (the credit slice owns that kind too, `crisis.py`), so the loan view reads it with `CRISIS_TEXTS`. Its YAML comment names only the plan's use; the file is left as is (no edits to v1 texts), and this spec records the second use.

Why simulate instead of `taken_month + term > 60`: an early payoff keeps the payment, so the loan ends sooner; only the walk knows whether anything is left after month 60.

## Verification

**Commands:**
- `cd backend && uv run pytest app/features/credit/tests -q` -- expected: pass
- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run lint-imports` -- expected: clean
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:********@127.0.0.1:<own port>/postgres uv run pytest tests/test_openapi.py tests/test_seed.py` -- expected: pass after regenerating (own Postgres container, taken down afterwards)
- `cd frontend && npx vitest run src/features/credit/LoanPanel.test.tsx && npm run lint && npx tsc --noEmit && npm run api:check` -- expected: pass

## Auto Run Result

Status: done

**Summary:** A running consumer loan whose instalments by month 60 don't pay it off now says «Det som er igjen når du fyller 20, blir gjeld.» (T-795, reused unchanged) under its rows on `/penger`, also in month 60, and not once the life is over. The engine computes it with the same month walk as «Avdrag igjen».

**Files changed:**
- `backend/app/features/credit/engine/loan.py` -- `walk_to_last` (count and rest), `instalments_by_last` wraps it.
- `backend/app/features/credit/engine/view.py` -- `LoanCurrentView.rest_note`; one walk in `_loan_current`; docstring.
- `backend/app/features/credit/tests/test_loan.py` -- tests for every matrix row, the 48/49 boundary, 24/36-month terms and both finished statuses.
- `openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated (view fixtures regenerated, unchanged).
- `frontend/src/features/credit/LoanPanel.tsx` (+ test) -- the note under the rows (`styles.note`).
- PRD FR-25, EXPERIENCE «Consumer loan», `deferred-work.md` -- as built.

**Review:** 6 patches (all low), 2 deferred (offer sheet, medium; T-795's second use, low), 6 rejected with reasons above. Follow-up review recommended: false (no high, fewer than two medium patched).

**Verification:** credit slice 200 passed; `tests/test_openapi.py` + `tests/test_seed.py` 39 passed; loan offer/quote, game_api contract/money, content check, kernel 166 passed (own Postgres on port 55493, removed afterwards); ruff, format, lint-imports clean; vitest `src/features/credit` 82 passed; tsc, eslint, prettier, `api:check` clean.

**Residual risks:** the offer sheet still says nothing before the loan is taken (deferred).
