---
title: 'Story 3.1: fixes from the second review of PR #284'
type: 'bugfix'
created: '2026-12-08'
status: 'in-review'
baseline_commit: '894302548b57bbff47686e5a1ba73c665fcf4863'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-3-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-3-1-move-money-to-savings-and-earn-interest.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** PR #284 (Story 3.1) conflicts with `main` (Stories 2.6 and 2.9 landed: library `test-v1`, dumped view fixtures, `seed_scenario` kernel lines), so CI has never run on the merged state. A second review by another group member (2026-12-08, 31 findings, three lenses) also found merge gaps, weak tests, view and frontend edge cases, and process slips (3-1 marked `done` before merge; `pay()` changed without a Spec Change Log entry) (FR-22, FR-36, FR-45, NFR-2, NFR-7; AD-6, AD-9, AD-13, AD-17, AD-20, AD-21; UX-DR10, UX-DR16, UX-DR44).

**Approach:** Merge `origin/main` into `story/3.1-sparing-og-rente`, make the merged tree green with regenerated golden files and dumps, then fix every finding on the branch and push to it (approved by the reviewer, 2026-12-08).

**Decisions:**
- **Scope:** all 31 findings, one spec, pushed to Sarah's branch (the reviewer's choice).
- **Merge:** `test-v1` gets T-054…T-077 and the `rate` placeholder; seed and `dump-view-fixtures` are rerun. Row lines in `order_lines()` go before the `seed_scenario` lines; golden files are regenerated, never hand-merged. `test_content_loader` uses `range(1, 55 + len(MONEY_TEXTS))`; `test_month`'s January hub keeps «Første valg.» and gets `chips: []`.
- **Fixtures:** the bank and the interest chip come from the dumped `ci-*` views. Hand-made overrides stay only for states no seed user reaches (a refusal, a changed range); bank tests derive their ranges from the dumped bank.
- **Status:** sprint-status and the 3.1 spec go back to `review` until merge; a follow-up commit flips them, as with Story 2.7.
- **Interest record:** `InterestRecord.rate: Decimal | None = None`, written by the step; the sheet's rate line uses it, falling back to config for older records.
- **Rounded sheet line:** when `basis × rate / 12` isn't whole, the last line reads «≈ 24 kr denne måneden»; exact amounts keep «=». EXPERIENCE (UX-DR16) is updated to say so.
- **Setup lock:** before the gift is done, both directions are locked with «Du kan flytte penger når oppstarten er ferdig.», matching the engine's `wrong_step`.
- **Types:** `TransferSource = Literal["current", "savings"]` is the action's field, with a test that every source has a target. `add_interest` takes `cause` explicitly (3.2 passes `bsu_interest`).
- **Missing entry text:** `_entry_view` falls back to the engine's generic text for the entry's key («Penger inn», «Penger ut», «Rente», «Flyttet») when a pinned library lacks `entry.<kind>`, so GET never 500s on it.
- **Rows:** `ROW_SLOTS` becomes `{slot: row model}`; the kernel checks a row's return type once, and `view()` builds every slot through one function.
- **Seeds:** a `savings` seed fact with an exact target for `ci-stille`.
- **Frontend:**
  - The direction toggles and the field are read-only while saving.
  - The field clears on success only if it still holds the sent text.
  - Announce the newest entry only if it is a `move` of the sent amount; otherwise announce «Pengene er flyttet.».
  - An amount refusal arriving with no bank mounted becomes a chrome notice.
  - An amount refusal whose refused bank differs from the shown one also shows `OTHER_DEVICE_MESSAGE` in chrome.
  - `parseAmount` refuses digit strings above `Number.MAX_SAFE_INTEGER` with «Beløpet er for stort.».
  - The interest sheet stores the chip kind and reads its sheet from the current `hub.chips`, closing when the chip is gone.
- **Pre-3.1 documents:** an empty transaction list for the open month is accepted and noted in the 3.1 spec.
- **Spec Change Log (3.1):** record that `pay()`/`receive()` now record entries and why, and that interest shares count toward a choice's money total (AD-9 «Totals»).

## Boundaries & Constraints

**Always:** int kroner and one rule-2 function; every figure and game text from the engine; each registration updates `kernel_order.txt`; new texts go into both `v1` and `test-v1`; each fix gets a test that fails without it.

**Never:** a `STATE_SCHEMA` bump; content figures changed; history files (`.logs/`, reviews) edited; force-push to Sarah's branch.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Setup bank | gift not chosen | both directions locked with the setup reason | transfer still 409 `wrong_step` |
| Huge amount | «1» + 21 zeros | nothing sent; «Beløpet er for stort.» | N/A |
| Edit while saving | type during «Lagrer …» | field read-only; no input lost | N/A |
| Refused after leaving | refusal lands off `/penger` | chrome notice | no stored field error |
| Other device | refused bank max ≠ shown max | field shows the new range; chrome says another device changed it | N/A |
| Rate changed mid-month | config rate edited | sheet uses the record's rate; lines add up | N/A |
| Missing entry text | pinned library lacks `entry.x` | generic text by key | no 500 |
| `source: "bsu"` | after 3.2 adds `bsu` to `Account` | 422 `invalid_input` | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/features/money/engine/{section.py,interest.py,view.py,transfer.py}` -- `InterestRecord`, `apply_savings_interest`, `build_interest_chip`/`SHEET_*`, `_direction`/`build_bank`/`_entry_view`, `TransferAction.source`, `TARGETS`.
- `backend/app/shared/engine/ledger.py:346` `add_interest` (hard-coded cause); `SYSTEM_CAUSES`.
- `backend/app/shared/engine/{kernel.py,view.py}` -- `ROW_SLOTS` (kernel.py:103), `order_lines()` row loop (:397), `build()` checks (:639); `view()` row loop (view.py:439).
- `backend/app/features/life/seeds.py` (main) -- seed facts, ranges and targets.
- `content/library/test-v1/{lists.yaml,texts/}` (main) -- add `rate` and T-054…T-077.
- `frontend/src/app/(start)/penger/Bank.tsx` -- `pick`, `move` (`setValue("")` :155, announce :156–159), refusal effect :104.
- `frontend/src/shared/api/game.ts:295` -- amount branch of `attemptAction`.
- `frontend/src/shared/ui/AmountField/AmountField.tsx` `parseAmount`; `frontend/src/shared/api/messages.ts`.
- `frontend/src/app/(start)/hjem/Hub.tsx:61` -- `sheet` state.
- `frontend/src/shared/test/fixtures/envelopes.ts` (both sides), `views/ci-*.json`, `BankStatus.test.tsx`, `HjemStatus.test.tsx`, `game.test.ts`, `gateFor.test.ts`.
- Docs in conflict: `deferred-work.md`, `sprint-status.yaml`, `EXPERIENCE.md` -- keep both sides.

## Tasks & Acceptance

**Execution:**
- [x] Merge `origin/main`; resolve the eight conflicts per Decisions; copy texts and `rate` to `test-v1`; regenerate `kernel_order.txt`/`state_schema.json`, seed dumps and `openapi.json`/`schema.d.ts`; rebuild the frontend fixtures on the dumps. Commit as one merge commit.
- [x] Backend fixes: interest record rate, «≈» line, setup lock, `TransferSource`, `add_interest(cause=)`, entry-text fallback, `ROW_SLOTS` mapping, seed `savings` fact. Tests for each.
- [x] Frontend fixes per Decisions, with tests, including the range test refused with a different bank (max 300 kr).
- [x] Docs: 3.1 spec (status `review`, Spec Change Log, pre-3.1 note), sprint-status `review`, EXPERIENCE «≈», spine AD-9 «Totals» and AD-21 rows if wording changes.

**Acceptance Criteria:**
- Given the merged branch, when CI runs, then backend, frontend, seed and e2e jobs pass.
- Given each finding, when its fix is reverted, then at least one test fails.

## Implementation Notes

Done 2026-12-08 in three commits after the merge commit (`Story 3.1: merge main …`, backend fixes, frontend fixes) and one for the documents. Choices the Decisions left open:

- **Merge:** `deferred-work.md` keeps main's Story 2.9 entry under its own heading (spec-gh-256's, as on main) and both 3.1 entries after it. `envelopes.ts` is main's, plus `BANK` (ci-resultat's bank), `INTEREST_CHIP` (ci-stille's chip), `EMPTY_SOURCE_REASON`, and a `bank(current, savings, entries)` helper that takes the dumped bank as its template for the states no seed user reaches (after a transfer, another device's 300 kr). The completed-life bank test reads ci-ferdig's dumped bank. Two HjemStatus tests now expect month 60's interest chip as a button.
- **Rows:** the kernel checks a row's return type once, at `build()`, from its declared return annotation (`typing.get_type_hints`), which must be exactly `Model | None`; an unannotated row is refused. `Kernel.build_rows(vctx)` is the one function `view()` builds slots through, so there is no check per render. `kernel_order.txt` now names the slot's model (`row_slot hub_month HubChipView`).
- **«≈»:** `interest.is_whole(basis, rate)` decides it from the unrounded `basis × rate / 12`. The e2e sheet check picks `=` or `≈` from the basis (`basis × 287 % 120 000`).
- **Refusal routing:** `holdAmountField()` in `game.ts` counts the amount fields on screen (the bank holds one while mounted). "The refused bank differs" compares the refused view's `bank` with the shown view's (JSON). With no field held, an amount refusal is `notice(refusalMessage(…))`, the server's message.
- **Read-only while saving:** the field gets `readOnly`, the toggles `aria-disabled="true"` and `pick()` ignores them; the success path clears with `setValue(now => now === sent ? "" : now)`. The test for that guard sends a change past the read-only field with `fireEvent.change`, since a browser blocks typing there.
- **Interest sheet:** `Hub` keeps the chip kind and finds the sheet in `hub.chips`; when the chip is gone `Sheet` closes and its `onClose` clears the kind, so a later chip doesn't reopen it.
- **«Pengene er flyttet.»** is `MOVED_MESSAGE` in `Bank.tsx` (bank chrome), and «Beløpet er for stort.» is `AMOUNT_TOO_LARGE_MESSAGE` in `messages.ts`.
- **Seeds:** `seed_facts` reads `savings`; ci-stille targets 9 523 kr (9 500 kr + 23 kr interest).

Verification (local, 2026-12-08, against a throwaway Postgres and a separate compose project on port 8097): backend `pytest` 1 345 passed, `ruff check`, `ruff format --check` and `lint-imports` clean; frontend lint, stylelint, format, typecheck, Vitest (506), `api:check` and `tokens:check` clean; Playwright 190 of 192 passed in all three browsers, and the two failures (`reset.spec.ts` /glemt-passord axe in WebKit, `continue.spec.ts` in Firefox) passed on a rerun. Not pushed: `gh pr checks 284` waits for the push.

## Spec Change Log

## Review Triage Log

## Verification

**Commands:**
- `cd backend && uv run pytest -q && uv run ruff check . && uv run lint-imports` -- all pass.
- `cd frontend && npm run lint && npm run stylelint && npm run format:check && npm run typecheck && npm test && npm run api:check && npm run tokens:check` -- all pass.
- `gh pr checks 284` after push -- green.
