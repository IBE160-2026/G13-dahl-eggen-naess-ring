---
title: 'Story 7.3: Take a consumer loan'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_revision: '3d6a3e148d28f168299f3a889eba516d306b3af0'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-7-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-7-4-ask-my-family-for-help.md'
warnings: ['oversized']
deferred:
  - summary: >-
      The consumer loan's month-49 offer message (M-130, FR-18/FR-55/FR-19), the D5/D21 disclosures and the rule 8 debt trigger's consumer-loan share are not built.
    evidence: |-
      FR-25's «If left out» names the month-49 offer message; D21 is «shown at the first loan offer». The message needs `phone` (`OWN_ACTION_OPTIONS`, `PhoneStatus.tsx`), the disclosures `explain`'s triggers, and the trigger is Story 7.5's net debt, all outside this story's slice during parallel builds.
    location: >-
      backend/app/features/phone/engine/options.py; backend/app/features/explain/engine/disclosures.py
    severity: medium
---

<intent-contract>

## Intent

**Problem:** From 18 a player with a steady wage should be able to see what a consumer loan costs and take one (FR-25, Extension), but the `credit` slice has no loan: no quote, no annuity, no instalments, no early payoff, and `has_consumer_loan` has no provider.

**Approach:** Build the loan in the `credit` slice: one rule module (eligibility, cap, annuity schedule, quote) that the take action, the view, the debt step and the read-only `GET /api/game/quote` all call; a third debt balance `consumer_loan` in the ledger; a loan section on `/penger` with the UX-DR25 sheet.

Cites: FR-25, FR-45, FR-48, FR-19, FR-39 (debt interest share), NFR-4, NFR-7, AD-6, AD-9, AD-13, AD-16, AD-18, AD-21, UX-DR25, UX-DR44. Rule Set rules 2, 4, 6, 13; worked examples 3 (F1), 13, 18g. Text IDs **T-700–T-719** (reserved on #294; this story uses T-700–T-714).

## Boundaries & Constraints

**Always:**
- One eligibility function `loan_cap(state, config, facts)` raises the refusal, in this order: `wrong_step` (setup open) → `invalid_option` (FR-18 row `consumer_loan` not open, or months 59-60) → `loan_held` (409) → `no_steady_wage` (409) → `loan_cap_too_low` (409, cap below `consumer_loan_min`), else returns the cap. The take action, the view's lock reason and the quote route all call it, so they never disagree.
- Cap = floor((`debt_and_loan_multiplier` × `average_wage_3m` − card − payment plan) / `consumer_loan_step`) × step; family loans never count (worked example 13: 25 356 − 4 000 → 21 000).
- Annuity: payment = round_half_up(P·r / (1 − (1+r)^−n)), r = `consumer_loan_rate`/12, Decimal only; each month's interest round_half_up(balance·r); the last instalment is the whole balance after interest.
- Payout now (`ledger.lend`, `internal/transfer`, cause `choice:<seq>` from a `kind="option"` choice record on `consumer_loan`, version 0). From month M+1's debt step: interest (`interest/charged`, `system:consumer_loan_interest`) at `debt` order **5**, before the card bill; the instalment at `debt` order **30** (after card 10 and family 20) on the new ledger row `consumer_loan_instalment`: covered from savings, then charged even below 0. Instalment = the whole balance after interest when it is the term's last or at most the payment, else the payment.
- Early payoff `pay_loan{amount}`: `wrong_step` → `no_loan` (409) → `amount_not_whole` → `amount_not_positive` → `amount_out_of_range` (above min(left, current + savings)); ledger row `consumer_loan` (covered, never below 0), `system:consumer_loan`, no fee; the payment stays and the loan ends sooner. 0 left ends the loan.
- `take_loan{amount, term}` after eligibility: `invalid_option` for a term not in `consumer_loan_terms`; then `amount_not_whole`, `amount_not_positive`, `amount_out_of_range` (below min or above cap), `amount_not_in_steps` (not a multiple of the step).
- Every figure is config (`content/config/{v1,test-v1}/figures.yaml`, after the family-help block): `consumer_loan_rate` "0.15", `consumer_loan_terms` [12, 24, 36], `consumer_loan_min` 5000, `consumer_loan_step` 1000; the cap reads `debt_and_loan_multiplier` 3. (#433, 2026-12-11: built as its own `consumer_loan_cap_multiplier`, then merged with 7.5's `debt_wage_multiplier` into the one figure for the Rule Set row «Debt and loan multiplier», as Magnus decided.)
- `goals.debt` and `causes.py` include the loan; the AD-9 identity checks subtract it.

**Never:** no edits to `shared/engine/kernel.py`, `triggers.py`, belongings, explain code, `shared/content`, `cli.py`; no option item or offer message for `consumer_loan` (it would open a second take path through `take_option`); no quote in the frontend store; no client-side figure arithmetic.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| F1 | 20 000 kr, 12 months | 1 805 × 11 + 1 808 = 21 663, cost 1 663 | — |
| 18g | 50 000 kr / 12 taken in month 58 | none in 58; 4 513 in 59 and 60; 42 175 left (debt at 20) | — |
| Cap 13 | avg 8 452, card 4 000 | cap 21 000 | — |
| Ineligible | under 18 / no wage / 59-60 / loan running / cap < 5 000 | view: no quotes, lock reason; quote = take_loan's code and status | `invalid_option` 422, `no_steady_wage`, `loan_held`, `loan_cap_too_low` 409 |
| Bad quote param | eligible, term 18 or amount 5 500 / 4 000 / above cap, kind ≠ loan | — | 422 `invalid_input` |
| Below 0 | instalment > current + savings | charged; current goes below 0 | — |
| Payoff too big | amount > min(left, money) | nothing changes | 422 `amount_out_of_range` |

</intent-contract>

## Code Map

- `backend/app/shared/engine/ledger.py` -- `Debt`, `LedgerSection`, `PayRow`, `_COVERED_ROWS`, `_DEBT_ROWS`, `pay()` (debt rows, `missing_for_choice` check, `_charged` for `always`), `lend`, `SYSTEM_CAUSES`. Add `consumer_loan`.
- `backend/app/shared/engine/goals.py:103` `debt()`; `causes.py:26` balance list -- add the loan.
- `backend/app/shared/engine/content_model.py` -- `Figures` (card ~l.505, `_card_ok`/`_family_ok` validators ~l.740), `MONEY_ENTRY_KINDS` ~l.1870, `CREDIT_TEXT_KEYS` ~l.1909. `facts.py` already declares `has_consumer_loan` (derived flag), `average_wage_3m` (Fraction), `steady_monthly_wage`.
- `backend/app/shared/engine/refusals.py`, `backend/app/shared/api/errors.py` (ErrorCode + messages ~l.140), `shared/api/game.py` 409/422 descriptions -- new codes.
- `backend/app/features/credit/engine/family.py` -- pattern for payoff, instalment step, `payoff_max`; `card.py` -- `record_choice` with `kind="option"`, `require_open`, `_whole`.
- `backend/app/features/credit/engine/view.py` -- `CreditPart`, `_range`, `_turn_lock`, `AmountRangeView`, `ExtraPaymentView`, `CardRowView`, `build_instalment_row` pattern.
- `backend/app/features/credit/contrib.py` -- registrations and orders; `backend/tests/kernel_order.txt`, `state_schema.json` regenerated by `uv run python -m tests.test_kernel`.
- `backend/app/features/money/engine/view.py:396` `MOVE_KINDS` -- add `from_loan`/`to_loan`.
- `backend/app/shared/persistence/game.py` -- `load_state`, `PLAYTHROUGHS`, `User`; `shared/engine/facts.py` `merged_facts` -- used by the quote route.
- `backend/app/main.py` -- include the credit router.
- `backend/tests/test_kernel.py` (HANDLER_ACTIONS, PREPARED_STATE), `tests/test_game_api.py` (~l.1940 valid request per member), `tests/test_savings_cover.py:74` identity -- extend.
- `backend/app/shared/tests/engine_fixtures.py:1150` figures -- add the loan figures.
- `frontend/src/features/credit/FamilyLoanPanel.tsx` -- pattern for the running loan and payoff; `shared/ui/Sheet`, `AmountField`, `Button`, `LockedButton`, `AccountRow`.
- `frontend/src/app/(start)/penger/Bank.tsx:433` -- compose `LoanPanel` after `FamilyLoanPanel`.
- `frontend/src/shared/api/client.ts` -- add `getLoanQuote` (typed GET, never retried, never in the store).

## Tasks & Acceptance

**Execution:**
- `content/config/{v1,test-v1}/figures.yaml`, `content_model.py`, `engine_fixtures.py` -- the five loan figures with a `_loan_ok` validator (rate 0-1, terms non-empty ascending, min and step positive, min a multiple of step, multiplier ≥ 1).
- `ledger.py`, `goals.py`, `causes.py` -- the `consumer_loan` debt, rows `consumer_loan` and `consumer_loan_instalment`, causes `consumer_loan_interest` and `consumer_loan`.
- `credit/engine/loan.py` (new) -- `LoanQuote`, `annuity_payment`, `quote`, `loan_cap`, `TakeLoanAction`, `PayLoanAction`, handlers, the two debt steps, `has_consumer_loan`. `section.py` -- `ConsumerLoan`, `LoanMonth` records.
- `credit/engine/view.py` -- `CreditPart.loan: LoanPartView | None` (None before the row opens): `name`, `offer` (no loan running: max, rate, quotes per term at the max, amount range, terms, teaching, tip, lock reason; quotes empty when locked) or `current` (left, rows «Rente per år», «Neste avdrag», «Avdrag igjen», «Rente denne måneden», payoff range and lock). Month summary row «Avdrag på forbrukslånet».
- `credit/api.py` (new) -- `build_router(kernel)`: `GET /api/game/quote?kind=loan&amount=&term=` → `{quote, server_time}`; 404 `not_found` with no playthrough, 409 `game_ended` when not active, then `loan_cap`'s code and status, then 422 `invalid_input` for a bad term or amount.
- `contrib.py`, `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts`, view fixtures -- register and regenerate.
- `content/library/{v1,test-v1}/texts/T-700…T-713` -- credit, money and explain texts.
- `frontend/src/features/credit/LoanPanel.tsx` (+ test) -- offer row, the quote sheet (term toggles, amount field, «Se pris», figures, «Ta lånet»), the running loan with «Betal ned lånet».
- `frontend/e2e/forbrukslan.spec.ts` -- at 18 with a wage the loan section shows; the sheet shows quotes; taking a loan shows the running loan.
- Backend tests: `credit/tests/test_loan.py` (rules, examples, refusals incl. null/omitted, step order, payoff), `tests/test_loan_quote.py` (route), kernel/API member tables.

**Acceptance Criteria:**
- Given an eligible player at 18, when `/penger` loads, then the loan section shows «Du kan låne opptil …» and «Se hva et lån koster» opens a sheet with three term toggles and the engine's amount, rate, monthly, last, total and cost.
- Given another amount in 1 000 kr steps, when the player asks for its price, then the figures come from `GET /api/game/quote` and live only in the sheet.
- Given a loan taken in month M, when months run, then M has no interest or instalment and M+1 has both, the bank lists them, and what is left at 20 is debt.

## Spec Change Log

- 2026-12-11 (implementation): the cap subtracts the card only; there is no payment plan on `main` yet, so Story 7.8 adds it to `other_debt` in `credit/engine/loan.py`. The spine's 409 table (AD-13) gains `loan_held`, `loan_cap_too_low` and `no_loan`, and its quote paragraph names the route's order before `invalid_input`. `no_steady_wage`'s message now names both the card and the loan, since `take_loan` gives the same code. Text keys may have only two segments (content check), so the lock texts are `consumer.locked_*`. The repo has no mypy; `ruff`, `ruff format`, `lint-imports` and `content check` ran instead.
- 2026-12-11 (review): the running loan's payoff has its own heading `consumer.payoff` (T-714, «Betal ned forbrukslånet») and field label, since a family loan can run beside it on /penger; the teaching text (T-700) describes an annuity (equal payments, interest first), not equal instalments; in month 60 the running loan shows no «Neste avdrag» or «Avdrag igjen», since none comes.
- 2026-12-11 (merge of main): Story 9.4's upcoming costs are on main, so the loan's next instalment is an upcoming cost (`upcoming_loan`, order 50). The spine said each `credit` instalment provider adds its (flow class, part) to `tests/test_upcoming.py`'s compared pairs; `internal/transfer` is also what savings cover, the card bill and the family loan book, and no catalogue run takes a loan, so `credit/tests/test_loan.py` compares the listed instalment with the one M+1 books instead. The spine row records it.
- 2026-12-11 (code review on PR #429): the running loan also hides «Neste avdrag» and «Avdrag igjen» once the life is no longer active (`end_early` in month 45 showed instalments that never come). When a refetch changes `offer.max` while the sheet shows the view's quotes, the field follows the new most, so «Ta lånet» doesn't lock without a reason. `GET /api/game/quote` is in `tests/test_isolation.py`'s `CASES` with a two-player test (Story 2.10). **Under 18 — choice:** keep the bank without a loan part rather than a locked offer with the age as reason. The FR-18 row opens in month 37 and FR-48 lists only open options; the age already shows where locked options are shown (unlock teaser, `/aaret`, «fra 18 år»), and the take and the quote still refuse with the same `422 invalid_option`. A locked offer from 16 would put a loan in a 16-year-old's bank, which the unlock design keeps out. epics.md (Story 7.3, As built and the last AC) and FR-25 in the PRD now say so. The deferral of M-130 and D5/D21 is written with its reason in epics.md (Story 7.3 As built) and at FR-25 and FR-55 in the PRD («an issue follows»); UX EXPERIENCE.md doesn't name D21, so it is unchanged.

## Review Triage Log

### 2026-12-11 — Review pass
- verdicts: 36 findings — high 4, medium 11, low 12, false 9, maybe-false 0
- findings:
  - `[high]` `[patch]` (blind) The quote list's `aria-live` is a second live region, so e2e `expectOneLiveRegion` fails with the sheet open — removed `aria-live`; an asked quote's figures go through `announce()`.
  - `[high]` `[patch]` (blind) «Ta lånet» sends the last quote's amount after the field was edited without «Se pris» — «Ta lånet» is locked (and `take()` refuses) while the field's amount isn't the shown quote's.
  - `[medium]` `[patch]` (blind) T-700 says a consumer loan is paid «med like store avdrag» (a serielån); an annuity has equal payments — reworded in v1 and test-v1, fixtures regenerated.
  - `[medium]` `[patch]` (blind) The «term's last instalment» rule is written out in the debt step, «Neste avdrag» and «Avdrag igjen» separately, so the rows can drift from what is charged — one `is_last(loan, month)` in `loan.py`, called from all three.
  - `[low]` `[patch]` (blind) `.segmented` hard-codes 3 columns while the terms are config — `grid-auto-flow: column`.
  - `[low]` `[reject]` (blind) The spec lists mypy (the repo has none), points its context into the worktree, and its working notes carry the local compose DB URL — the fix edits this build's spec. Handled at finalization instead: the context paths go back to `{project-root}`, the password is masked (project rule), and the Auto Run Result records what actually ran.
  - `[low]` `[patch]` (blind) No test that a document without the loan fields loads (AD-21) — test added.
  - `[low]` `[patch]` (blind) No test of taking a loan again after paying one off (FR-48 «open again») — test added: take → full payoff → take in the same month.
  - `[low]` `[patch]` (blind) Refusal orders with two failing conditions and the quote's `wrong_step` untested — tests added (`invalid_option` before `loan_held` in month 59; `loan_held` before `no_steady_wage`; quote `409 wrong_step`).
  - `[medium]` `[patch]` (blind) With a family loan and a consumer loan both running, /penger has two fields «Beløp å betale» and two h3 «Betal ned lånet» — the consumer loan gets «Beløp å betale på forbrukslånet» and its own heading, new credit text T-714 `consumer.payoff` «Betal ned forbrukslånet».
  - `[medium]` `[defer]` (blind) PRD items left as open points without issues: the month-49 offer message (M-130), D5/D21 and the Story 7.5 hand-off — the offer message needs `phone` (`OWN_ACTION_OPTIONS`) and `PhoneStatus.tsx`, the disclosures `explain`, both outside this story's slice in a parallel build; proposed as issues in the hand-back. The 9.4 hand-off is no longer open: 9.4 landed on main during the build, and the loan now registers an upcoming-cost provider.
  - `[low]` `[reject]` (blind) PRD «the loan sheet shows what's missing» vs UX «the row is locked with the reason» — the view carries no quotes and the reason, and the locked «Se hva et lån koster» shows that reason, so both read the same.
  - `[medium]` `[patch]` (blind) In month 60 «Neste avdrag» and «Avdrag igjen» describe instalments that never come — both rows left out in the last month.
  - `[low]` `[patch]` (blind) `loan_cap` turns a missing `average_wage_3m` into 0, hiding a wiring bug as `loan_cap_too_low` — reads `facts["average_wage_3m"]` directly.
  - `[low]` `[reject]` (blind) The API and kernel test fixtures build loan states a real take can't (system cause, month 1) — they only exercise the action's plumbing, as the family loan's fixtures do; the engine tests take real loans.
  - `[low]` `[patch]` (blind) `_whole` copied from `card.py` — `card.py`'s is reused.
  - `[high]` `[patch]` (edge) Second live region — same root cause as the first blind finding; same fix.
  - `[high]` `[patch]` (edge) Stale amount on «Ta lånet» — same root cause as the second blind finding; same fix.
  - `[medium]` `[patch]` (edge) «Ta lånet» pressed while a new price loads takes the old quote — locked while asking.
  - `[medium]` `[patch]` (edge) Picking a term while a price request is in flight lets the old-term answer land, and the figures vanish — the pending amount is kept in a ref and asked again with the new term.
  - `[medium]` `[patch]` (edge) Month 60 rows — grouped with the blind month-60 finding; same fix.
  - `[low]` `[patch]` (edge) A loan taken in the month an older one ended shows the old loan's «Rente denne måneden» — the record counts only when the open month is after the loan's taken month; tested.
  - `[low]` `[reject]` (edge, claim) The spec says the rate is «0-1» and the code refuses exactly 1 — a 100 % rate is no config anyone writes; the fix edits this build's spec.
  - `[medium]` `[patch]` (verification-gap) «Neste avdrag» in the term's last month and after a payoff is unverified — tests: 1 808 kr and «1» in month 51; 506 kr after paying 19 500, and the next debt step charges 506.
  - `[medium]` `[patch]` (verification-gap) The running loan's payoff lock is unverified — tests for `locked.no_money` at 0 kr and the ended-life lock.
  - `[medium]` `[patch]` (verification-gap) «Ta lånet»'s refused paths in the sheet are unverified — vitest: an amount refusal keeps the sheet open with the refused view's range error; `loan_held` closes it.
  - `[low]` `[reject]` (verification-gap, other) The Verification block claims mypy — same as the blind spec finding; the fix edits the spec.
  - `[false]` `[reject]` (intent) The diff implements the full-slice reading (R3) — descriptive, no defect.
  - `[false]` `[reject]` (intent) Early payoff follows Story 7.4 rather than the literal «less money than what is left is refused» — the AC says «as for a family loan (Story 7.4)», whose payoff refuses above what the accounts hold, as FR-45's table does.
  - `[false]` `[reject]` (intent) Under 18 the view has no loan part rather than a reason — the FR-18 row isn't open, so the bank has no loan row; the age shows on the teaser and `/aaret` («fra 18 år»), and the take and quote refuse `invalid_option`.
  - `[false]` `[reject]` (intent) The cap subtracts only the card — the payment plan (Story 7.8) doesn't exist yet; `other_debt` is where it joins.
  - `[false]` `[reject]` (intent) Debt at 20 is tested at engine level only — `goals.debt` is the one definition the ending reads, and the ending's own tests cover reading it.
  - `[false]` `[reject]` (intent) «Kept in the sheet, never in the store» is tested by structure only — the quote lives in component state and `getLoanQuote` never touches the store.
  - `[false]` `[reject]` (intent) 18g is tested through the kernel, not HTTP — the kernel's continue is the month loop the API runs.
  - `[false]` `[reject]` (intent) A malformed query gives `invalid_input` before eligibility — the AC keeps «a bad parameter on an eligible player» at `422 invalid_input`, and AD-13 declares the parameters integers.
  - `[false]` `[reject]` (intent) The offer message and the debt trigger are PRD-level, not in the AC — descriptive; the offer message is the deferred row above, and the trigger is Story 7.5's.

## Design Notes

- **Orders:** interest at `debt` 5 (spine: every interest before any instalment or bill), instalment at 30. Facts: `has_consumer_loan` 106. Rows: `hub_summary` 103.
- **Kernel extension point not needed.** Upcoming costs (Story 9.4) had no registration point when the build started; 9.4 landed on `origin/main` during the build (#421), so after merging main the loan registers `upcoming_loan` (`credit/engine/upcoming.py`, order 50) with `kernel.add_upcoming_costs`, reading `loan.next_instalment` like «Neste avdrag».
- **For Story 7.5:** the debt trigger's net debt must add `LedgerSection.consumer_loan`.
- **Disclosures D5/D21** are explain-slice triggers (not touched here): open point.
- **Offer message (month 49, M-130):** left out: no AC asks for it, and an item would need `phone` (`OWN_ACTION_OPTIONS`) and `PhoneStatus.tsx`. Open point.
- **Working rules for the implementer:** work only under the worktree `C:/Users/Dahl/Desktop/Ibe160-prosjektmappe/.claude/worktrees/story-7.3` (absolute paths; never the main checkout). Don't commit. Don't run the whole backend suite. Local DB tests: `DATABASE_URL=postgresql://lifemode:********@127.0.0.1:55432/lifemode` (docker `lifemode-db-1`; use 127.0.0.1, not localhost). Regenerate only what the API/state change moves: `cd backend && uv run python -m tests.test_kernel` (kernel_order.txt, state_schema.json); `APP_ENV=ci DATABASE_URL=… uv run python -m app.cli openapi --output ../openapi.json`; `cd frontend && npm run -s api:types`; `APP_ENV=ci DATABASE_URL=… uv run python -m app.cli dump-view-fixtures` for the view fixtures (they gain `credit.loan`). Playwright is not run locally: grep `frontend/e2e/*.spec.ts` for texts the loan section adds on `/penger` from month 37 (strict mode: a text shown twice fails `getByText`). Text files follow `content/library/v1/texts/T-555.yaml`'s shape, and each new text goes in both `v1` and `test-v1`. Known Windows failure: `test_playtest_export` (#340).

## Verification

**Commands:**
- `cd backend && uv run pytest app/features/credit tests/test_loan_quote.py tests/test_kernel.py tests/test_savings_cover.py app/shared/tests -q` -- pass
- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run lint-imports` -- clean (the repo has no mypy)
- `cd frontend && npx vitest run src/features/credit && npm run -s typecheck && npm run -s lint` -- pass

## Auto Run Result

Status: done

**Summary:** the consumer loan in the `credit` slice (FR-25, Extension): one rule module (`credit/engine/loan.py`: eligibility and cap, annuity schedule and quote, `take_loan`, `pay_loan`, the two debt steps, `has_consumer_loan`, `next_instalment`), a third ledger debt `consumer_loan` with rows `consumer_loan_instalment` (charged even below 0) and `consumer_loan` (payoff), the view's `credit.loan` (offer with a quote per term, or the running loan), the read-only `GET /api/game/quote` (`credit/api.py`), the bank's `LoanPanel` with the UX-DR25 sheet, and the loan's next instalment as an upcoming cost (Story 9.4, merged during the build).

**Files changed (main ones):**
- `backend/app/features/credit/engine/loan.py` (new) -- the loan's rules, actions, debt steps and fact.
- `backend/app/features/credit/engine/upcoming.py` (new) -- the loan's upcoming cost.
- `backend/app/features/credit/api.py` (new), `backend/app/main.py` -- the quote route.
- `backend/app/features/credit/engine/{section,view}.py`, `contrib.py` -- state, view part, registrations.
- `backend/app/shared/engine/{ledger,goals,causes,content_model,refusals}.py`, `shared/api/{errors,game}.py` -- the debt balance, rows, causes, figures, text keys, refusal codes.
- `backend/app/features/money/engine/view.py` -- bank entry kinds `from_loan` and `to_loan`.
- `content/config/{v1,test-v1}/figures.yaml`, `content/library/{v1,test-v1}/texts/T-700…T-714` -- figures and texts.
- `frontend/src/features/credit/LoanPanel.tsx` (+ test, CSS), `frontend/src/app/(start)/penger/Bank.tsx`, `frontend/src/shared/api/client.ts` -- the bank's loan section and `getLoanQuote`.
- `frontend/e2e/forbrukslan.spec.ts` (new) -- e2e (runs in CI only).
- Tests: `credit/tests/test_loan.py`, `tests/test_loan_quote.py`, kernel/API member tables, ledger, money, upcoming order.
- Regenerated: `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts`, view fixtures.
- Docs: spine AD-9 (the loan in the ledger), AD-13 (codes, quote order), AD-21 upcoming-costs row.

**Review findings:** 36 findings (high 4, medium 11, low 12, false 9). Patched: 24 entries (4 high, 9 medium, 11 low, grouped to 18 fixes). Deferred: 1 (offer message M-130, D5/D21, the 7.5 trigger share; outside this slice). Rejected: 11 (9 descriptive intent rows; spec-only fixes; the rate-1 claim; the plumbing fixtures; the PRD/UX locked-state reading), each with its reason in the triage log.

**Follow-up review recommended:** false. This pass patched 4 high entries, but they share two root causes in `LoanPanel.tsx` (the second live region and the stale amount on «Ta lånet»), both now covered by vitest; no unverified risk can be named beyond the e2e, which runs in CI. Patched counts: high 4, medium 9, low 11.

**Verification:** backend pytest on credit, `app/shared/tests`, `test_kernel`, `test_savings_cover`, `test_loan_quote`, `test_upcoming`, `test_seed`, `test_openapi`, `test_content_check` (1 050 passed after the merge); `ruff check`, `ruff format --check`, `lint-imports` (5 kept) clean; frontend vitest on `features/credit`, `features/explain` and `/penger` (163 passed), `typecheck`, `lint`, `prettier --check`, `api:check` clean. Playwright not run locally.

**Residual risks:** `frontend/e2e/forbrukslan.spec.ts` has never run (CI only). Story 7.5's net-debt trigger must add `LedgerSection.consumer_loan`, and Story 7.8's payment plan must join `loan.other_debt`.
