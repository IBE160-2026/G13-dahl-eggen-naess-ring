---
title: 'Fiks: kreditt før frysen (#431, #467, #468, #414, #412)'
type: 'bugfix'
created: '2026-12-12'
status: 'done'
baseline_revision: '5542ef7dbbcd7cae54f77ed190b1bb0c52ab7745'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: ['multiple-goals', 'oversized']
deferred:
  - summary: >-
      A consumer loan taken late now shows «Avdrag igjen» capped at month 60, but the loan card has no line saying the rest becomes debt at 20, as the payment plan's T-795 does.
    evidence: |-
      Blind Hunter finding 8. Adding the line needs a new text (T-890) and a field on `LoanCurrentView`, so an API change (openapi.json, schema.d.ts, fixtures) and a frontend change; the missing line predates #467.
    location: >-
      backend/app/features/credit/engine/view.py _loan_current
    severity: medium
---

<intent-contract>

## Intent

**Problem:** Five open credit issues before the content freeze. (1) The consumer loan's month-49 offer message M-130 was never built, so the content check's playtest minimum reports `offer rows with a message [offer_messages]: 7 (minimum 8)` (#431). (2) A consumer loan taken late counts «Avdrag igjen» past month 60, though what is left at 20 is debt (rule 13; #467, the payment plan's half was fixed in Story 7.8). (3) The payment plan's «igjen hver måned» leaves out the consumer and family loans' instalments, so it is too high with a loan running (#468). (4) The card warning doesn't come when interest starts again after the card was paid to 0 with «Betal ekstra» between two bills (A-21, #414). (5) The card panel's minimum-only payoff and the bill use two minimum rules (#412).

**Approach:** One branch `fiks/kreditt-for-frysen`, backend `credit` slice plus one message. Add M-130 as a plain bank offer message, blocked by `has_consumer_loan`. Stop the loan's instalment count at month 60 with the same helper the plan uses. Subtract the loans' next instalments in `left_each_month`. Mark the card as paid down when a payment outside the bill takes it to 0, and let the next bill start the warning afresh. Put the «at least the interest + 1 kr» guard into `rules.minimum()` so every caller shares it.

IDs: FR-18, FR-19, FR-25, FR-26, FR-31, FR-32b, FR-45, FR-48, FR-55; NFR-4, NFR-7, NFR-8; AD-7, AD-8, AD-9, AD-13, AD-16, AD-21; UX-DR24, UX-DR25, UX-DR27. Rule set: rules 4, 5, 13, 15, A-21.

Reserved on #294 for this fix: T-890–T-909, M-130, M-280–M-289. Used: M-130 only. Kernel order (if needed): credit facts 108–112, none used.

## Boundaries & Constraints

**Always:** pure engine functions in `backend/app/features/credit/engine/`; every refusal and figure stays as it is for v1's and test-v1's figures except where an issue says otherwise; new state fields have defaults (no `STATE_SCHEMA` step, AD-21), and `backend/tests/state_schema.json` is rewritten with `uv run python -m tests.test_kernel`, never by hand; every new text is a draft (NFR-8).

**Never:** change `shared/engine/kernel.py`, `seeded_runs.py`, the `belongings` or `work` slices, or any event or message in `content/library/v1/` other than M-130; no option item for the consumer loan (see Design Notes); no API shape change; no tuning figure.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| M-130 arrives | v1, month 49, no loan held | M-130 from the bank in the inbox, outside the cap | none |
| M-130 blocked | a consumer loan runs in month 49 | no M-130 | none |
| Late loan count | loan of 20 000 kr / 12 taken in month 55, open month 56 | «Avdrag igjen» 4 (57–60), not 11 | none |
| Loan count before 60 | loan taken in month 37 / 12 | unchanged (12) | none |
| Left each month | wage after tax 2 500, costs 0, a consumer loan with next instalment 1 805 | `plan.left` 695 kr, and `plan.short` when below the plan's instalment | never below 0 |
| Warning after payoff | bill M−1 left owed; «Betal ekstra» to 0; new purchases; bill M pays only the minimum | warning in M (A-21) | none |
| No payoff | bill M−1 and bill M both leave owed, no payoff to 0 between | no warning in M (as before) | none |
| Minimum guard | a config whose rounded minimum equals the rounded interest | bill, panel and payoff all charge interest + 1 kr | capped at the balance after interest |

</intent-contract>

## Code Map

Every path is relative to the worktree root `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe\.claude\worktrees\fiks-kreditt-frys` (branch `fiks/kreditt-for-frysen`). Work, run commands and edit files only there, never in `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe` itself. Do not commit; the caller commits.

- `content/library/v1/messages/M-130.yaml` -- new offer message (pattern: `M-070.yaml`, arrival `{type: offer, option: consumer_loan, blocks_flags: [has_consumer_loan]}`).
- `backend/app/shared/content/check_runner.py:309-321` -- `offer_gate`, counts FR-18 rows with an offer message (read-only).
- `backend/app/features/phone/engine/messages.py:141` `propose_offer_messages`; `phone/engine/view.py:233-239` -- an offer with no item gets no `option`, so `PhoneStatus.tsx` shows the bubble only (read-only).
- `backend/app/features/credit/engine/loan.py` -- `is_last`, `instalment_due`, `loan_interest`, `next_instalment`; add `instalments_by_last(...)` shared counter.
- `backend/app/features/credit/engine/plan.py:134-152` -- `instalments_left` (already stops at 60), `left_each_month` (add loans, needs `config`).
- `backend/app/features/credit/engine/view.py:950-962` -- `_instalments_left`, the loan's count with no stop at 60.
- `backend/app/features/credit/engine/crisis_view.py:194` -- the only caller of `left_each_month`.
- `backend/app/features/credit/engine/section.py:28-63` -- `Card` and `CardBill` (add defaulted fields).
- `backend/app/features/credit/engine/card.py:197-212` `apply_pay_card`; `crisis_month.py:303-325` `_pay_overdue`; `plan.py:166-183` `start_plan` -- payments that can take the card to 0 outside the bill.
- `backend/app/features/credit/engine/bill.py:53-119` -- the bill; resets the mark and copies it to the bill.
- `backend/app/features/credit/engine/warning.py:91-100` -- `warning_bill`.
- `backend/app/features/credit/engine/rules.py:45-79` -- `minimum`, `fixed_min`, `minimum_only`.
- Tests: `credit/tests/test_card_warning.py`, `test_loan.py`, `test_plan.py`, `test_credit_engine.py`; `backend/tests/state_schema.json`.

## Tasks & Acceptance

**Execution:**
- `content/library/v1/messages/M-130.yaml` -- add the offer message (draft text) -- closes the offer gate (#431).
- `backend/app/features/credit/engine/loan.py` -- add `instalments_by_last(month, balance, rate, payment, last_of_term)` counting instalments until nothing is left or month 60 -- one rule for both counters (#467).
- `backend/app/features/credit/engine/view.py`, `plan.py` -- `_instalments_left` and `plan.instalments_left` call it -- #467.
- `backend/app/features/credit/engine/plan.py`, `crisis_view.py` -- `left_each_month(state, facts, config)` subtracts the consumer loan's `next_instalment` and the family loan's next stored instalment -- #468.
- `backend/app/features/credit/engine/section.py`, `card.py`, `crisis_month.py`, `plan.py`, `bill.py`, `warning.py` -- `Card.paid_down: bool = False` set when a payment outside the bill leaves the card at 0; the bill copies it to `CardBill.fresh: bool = False` and clears it; `warning_bill` ignores last month's bill when `fresh` -- #414.
- `backend/app/features/credit/engine/rules.py` -- `minimum()` returns at least the month's interest + 1 kr (capped at the balance after interest); `minimum_only` drops its own guard -- #412.
- `backend/tests/state_schema.json` -- rewrite with `uv run python -m tests.test_kernel`.
- Tests in `credit/tests/` for each row of the matrix.
- PRD FR-25/FR-55 «As built» lines, epics 7.3 «As built», `deferred-work.md` -- say M-130 is built and the plain-message choice; note #412's guard under FR-26.

**Acceptance Criteria:**
- Given library v1, when `uv run python -m app.cli content check` runs, then `offer_messages` is 8 of 8 and no WARN line names it.
- Given a CI user (test-v1), when `tests/test_seed.py` runs, then the committed view fixtures still match (or are regenerated with the README's command).

## Spec Change Log

- 2026-12-12, implementation: the library check's open-option rule (`option_errors` in `backend/app/shared/content/check.py`, Story 5.4) refused an offer message whose option has no item in `options/`, so M-130 failed to load. It now exempts the FR-18 rows in `PLAIN_OFFER_OPTIONS` (only `consumer_loan`), which keeps the Design Notes' choice of no option item. M-130's arrival tests run on the whole kernel in `backend/tests/test_loan_offer.py`, since `credit`'s tests can't import `phone`.

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 21 findings — high 0, medium 2, low 13, false 6, maybe-false 0 (three test-helper rows from the Edge and Verification layers share the Blind row's root cause)
- findings:
  - `[low]` `[patch]` (Blind) FR-19 still says the loan's offer message carries the tip, teaching point and cost — added an «As built (#431)» line under FR-19.
  - `[low]` `[patch]` (Blind) M-130's «til det du trenger» invites borrowing and claims every player can borrow — text reworded to «Du kan søke om forbrukslån hos oss. Under Penger ser du hva lånet koster i alt, og om du kan få det, før du bestemmer deg.» (still a draft, NFR-8); test updated.
  - `[low]` `[patch]` (Blind) FR-31 doesn't name the paid-down case of A-21 — added an «As built (#414)» line under FR-31.
  - `[low]` `[patch]` (Blind) Rule 5 in the Rule Set (brief addendum) doesn't name the interest + 1 kr floor — one «As built (#412)» sentence added to rule 5.
  - `[medium]` `[patch]` (Blind) `PLAIN_OFFER_OPTIONS` exempts the loan from the open-option rule with nothing outside the code saying so — the spine has no text on that rule (checked); the PRD's FR-25/FR-55/FR-19 lines and deferred-work now say the offer is plain. The exemption names one option; other options without an item still fail (existing loader tests). No code change.
  - `[low]` `[patch]` (Blind) `test_loan_offer.py`: «outside the cap» check is weak, `ids[0]` depends on order, the blocked test never checks the loan still runs — now `OFFER in ids` with at most 3 others, and the blocked test asserts the loan runs in month 49.
  - `[low]` `[reject]` (Blind) the helper `_to_month_49` crashes with IndexError if an event has no free option — test-only, fails loudly on a content change; the fix adds branches.
  - `[low]` `[reject]` (Blind) no test for «paid to 0, no purchases» and the plan's mark looks dead — unobservable (no bill is stored, so the next bill warns anyway); the plan's mark is consistent with the rule («paid to 0 outside a bill») and harmless.
  - `[medium]` `[defer]` (Blind) a late loan's «Avdrag igjen» has no line that the rest becomes debt at 20 — needs a new text, a view field and a frontend change; deferred (frontmatter `deferred`, deferred-work.md).
  - `[low]` `[reject]` (Blind) `minimum()` derives the interest from `after_interest - balance` — every caller passes `balance + interest` or `balance`; an assert or extra parameter adds surface for no current harm.
  - `[false]` `[reject]` (Blind) the diff leaves out the spec and `state_schema.json` — the spec goes to the edge-case layer as the claims file by design; `state_schema.json` is generated by `python -m tests.test_kernel` and checked by `test_kernel.py`.
  - `[low]` `[patch]` (Blind) the PRD and epics say M-130 is both built and not built — the old lines in FR-25, FR-55 and epics 7.3 are marked superseded (D5 and D21 still not built).
  - `[false]` `[reject]` (Blind) «left each month» isn't in FR-32 or epics 7.8, and the family instalment can be postponed — FR-32b has no definition to update (the definition is spec 7.8's and this spec's); a postponed family instalment is still owed, so counting it is the honest figure for «Avdraget trekkes hver måned».
  - `[false]` `[reject]` (Edge) `fixed_min` passes no interest, so the fixed amount's lower bound can be below the bill's minimum — the bill pays `max(fixed, minimum + overdue)` (bill.py), so a fixed setting never pays below the minimum; `fixed_min` is #163's «minimum now» bound, unchanged.
  - `[false]` `[reject]` (Edge) `left_each_month` in month 60 subtracts instalments month 61 never charges — the plan option is hidden in month 60 (`lands_month` 61 > 60), so the note is never built then.
  - `[low]` `[reject]` (Edge) test helper fragile on content changes — same as the Blind row above.
  - `[low]` `[patch]` (Edge) `ids[0] == OFFER` depends on order — same fix as the Blind row above.
  - `[false]` `[reject]` (Edge, claim) «every caller shares the guard» is wrong for `fixed_min` — `fixed_min` shares the same function; with no interest the guard is 1 kr by definition, and the bill enforces the real minimum.
  - `[low]` `[patch]` (Verification gap, other) «outside the cap» assertion is weak — same fix as the Blind row above. No verification gaps filed.
  - `[false]` `[reject]` (Intent) #431 loosens a shared rule outside `credit` (`shared/content/check.py`) — Pakke E owns the gates in `shared/content` (shared rules for Pakke E); the exemption is the smallest way to keep «no item» and is in the Spec Change Log.
  - `[low]` `[defer]` (Intent) FR-55/FR-48's «shows what's missing» moves from the thread to Penger — the task allowed no item; recorded as an open point in deferred-work.md and the PRD (FR-19, FR-25).

## Design Notes

**M-130 without an option item (#431).** An item would make the loan an open option: `OWN_ACTION_OPTIONS` in `phone`, a thread answer in `PhoneStatus.tsx` showing the loan offer under the bubble, `take_loan` recording the item's version, and the open-option gate's FR-48 checks. That is not small, so it is left out (allowed by the task: «Lag option-itemet bare hvis det er lite»). M-130 is a plain bank offer: the message points to Penger, where the loan offer already shows the cost in kroner from the engine, the teaching point and the tip (FR-19, NFR-4), and why it can't be taken (FR-48/FR-55). The thread itself shows no loan card; that is an open point.

**The paid-down mark (#414).** Only three paths outside the bill pay the card: `pay_card` («Betal ekstra»), the crisis month's overdue payment and `start_plan`. Each sets `Card.paid_down` when the ledger's card balance is 0 after it. The bill always clears the mark and stores it as `CardBill.fresh`; `warning_bill` then treats a fresh bill as the first bill after a bill that left nothing. Both fields default to `False`, so stored documents load as before.

**One minimum (#412).** `minimum(balance, after)` = `min(max(share, floor, after − balance + 1), after)`. With v1's and test-v1's figures the share or the floor is always above the interest + 1 kr, so no figure moves.

**Left each month (#468).** Wage after tax − the open month's booked `out/costs` − the consumer loan's next instalment − the family loan's next instalment, never below 0. The text T-792 («… igjen av lønna hver måned etter kostnadene») is left as it is (another content owner's approved draft); a wording that names the instalments is an open point for the content lead.

## Verification

**Commands:**
- `cd backend; uv run pytest app/features/credit/tests tests/test_kernel.py app/features/phone/tests -q` -- expected: pass.
- `cd backend; uv run ruff check; uv run ruff format --check; uv run lint-imports --no-cache` -- expected: clean.
- `cd backend; uv run python -m app.cli content check` -- expected: no `offer_messages` WARN.

## Auto Run Result

Status: done

**Summary.** #431: M-130, a plain bank offer for the consumer loan in month 49 (blocked by `has_consumer_loan`, no option item; the library check's open-option rule exempts `consumer_loan`), so `offer_messages` is 8 of 8. #467: `loan.instalments_by_last` counts the loan's and the plan's «Avdrag igjen», none after month 60. #468: `plan.left_each_month` takes off the consumer loan's and the family loan's next instalments. #414: `Card.paid_down` (set by «Betal ekstra», the crisis month's overdue payment and `start_plan` when the card ends at 0) becomes `CardBill.fresh` at the next bill, and `warning_bill` then warns again (A-21). #412: `rules.minimum` is at least the month's interest + 1 kr; `minimum_only` uses it as is.

**Files.** `credit/engine/{bill,card,crisis_month,crisis_view,loan,plan,rules,section,view,warning}.py` (the fixes); `shared/content/check.py` (`PLAIN_OFFER_OPTIONS`); `content/library/v1/messages/M-130.yaml` (new); `backend/tests/state_schema.json` (generated); tests in `credit/tests/`, `tests/test_content_check.py`, `tests/test_content_loader.py`, `tests/test_loan_offer.py` (new); PRD (FR-19, FR-25, FR-26, FR-31, FR-55), epics 7.3, the Rule Set's rule 5 (brief addendum), deferred-work.md.

**Review.** 21 findings: 9 rows patched (1 medium, 8 low: docs, tests and M-130's wording), 2 deferred (1 medium, 1 low), 10 rejected (6 false, 4 low not worth the complexity). Patches applied in the parent session, not by the implementation subagent.

**Follow-up review:** false (one medium patched, docs only; no high).

**Verification.** `ruff check`, `ruff format --check`, `lint-imports --no-cache` clean. Implementation subagent: full backend suite on a local Postgres (`-n 8`, without `test_month_p90`), 3836 passed, 1 failed (`tests/test_jobs.py::test_one_failing_account_is_skipped_and_the_others_deleted`, passed alone; unrelated), `test_seed.py` included, so the view fixtures and seed targets still match. Parent: credit tests, `test_kernel`, `test_content_check` 409 passed; `test_loan_offer.py` 2 passed after the review patches; `python -m app.cli content check` passed, 0 errors, `offer_messages` 8 of 8.

**Residual risks.** M-130's thread shows no loan card (open point); T-792's wording names only the costs; the late loan has no «rest becomes debt» line.

