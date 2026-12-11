---
title: 'Story 7.4: Ask my family for help'
type: 'feature'
created: '2026-12-11'
status: 'in-progress'
baseline_revision: '9b3ebccd7928048a34cfcb892f4391e2007b93d1'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-7-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-7-6-get-a-card-warning.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** A player in trouble can't ask family for help: there is no family answer, no family loan at 0 %, no instalments and no early payoff (FR-27, FR-45, FR-31 (the card warning's options), FR-33 and rule 12 (stress), FR-32b (family loans outside the debt trigger), NFR-2, NFR-4, NFR-7, NFR-8; rules 4, 6, 12, 13; worked example 8; AD-6, AD-7, AD-9, AD-13, AD-16, AD-21; UX-DR24, UX-DR27, UX-DR44).

**Approach:** `credit` adds the effect kind `family_help {amount, months}` for an event option, its own action `ask_family{option}` that answers it, the family answer drawn once per month and source and stored, the family loan (a new ledger balance `family_loan`) with rule 4's instalments at the debt step, the early payoff `pay_family_loan{amount}`, and the card warning's option «Spør mamma om hjelp». The view part `credit.family` carries the answers, the loan and the result lines; Hjem shows the answer under the option, /penger shows the loan.

**Decisions (taken without a human, 2026-12-11, from the story, the PRD, the Rule Set, the spine and the caller's brief):**
- **The answer (FR-27, AD-6):** drawn once from `draws.family_help_key(source)` (`source` = the event id, or `card_warning`) with the config odds `family_help_odds` (lend_all 25, lend_part 15, gift 10, advice 25, no 25; tuning) and stored in `credit.family_answers`. Asking again returns the stored answer and changes nothing. A part loan and a gift are `family_help_part_share` (0.5) of the need, rounded half up; a full loan is the need.
- **One loan at a time:** a drawn `lend_all` or `lend_part` while a loan runs becomes the answer `owed` («Mamma vil ikke låne deg mer …»); advice and a gift still come.
- **The family option in a regular event** is answered by `credit`'s own action `ask_family`, never `event_choice`: `EffectParams.own_action()` (new, default None) names the action, `life` refuses `event_choice` on such an option (`invalid_option`) and the event view names it in the new field `EventOptionView.action`. An answer with money is the month's real choice (the choice is recorded with the option's wellbeing, the effects run under its `choice:<seq>` cause and a result is written); advice, no and owed leave the event open for another option and record nothing.
- **The card warning (7.6's deferred option):** «Spør mamma om hjelp» (`ask_family`) is always offered, before «Ikke gjør noe nå» (indices of the earlier options unchanged). It asks for what is owed after the bill over `family_loan_months` (6) months; the warning stays open and the answer is the option's sub line. Its money moves under the system cause `system:family`, not a choice cause: the warning's record id isn't a library id, and «Hvorfor?» and the year look choice records up in the library.
- **Instalments (rule 4, worked example 8):** `instalments(amount, months)` gives equal instalments rounded half up and a last one that makes the total exact (5 000/6 = 833 × 5 + 835); fewer months when the amount has fewer kroner, and rounded down when rounding up would leave no last instalment. The first comes at month M+1's debt step. `credit`'s debt step order 20 (after the card bill, 10: an unpaid card costs interest, a moved instalment only stress) pays it from current then savings (internal transfer, `system:family`) when they cover all of it; else nothing is paid, it moves to the end, and the fact `family_instalment_postponed` is true for that month.
- **Stress for a moved instalment:** fed through rule 12's existing `postponed_instalment` row (+5, stop at 50) by the fact `family_instalment_postponed`, which `wellbeing.month_inputs` reads; not a `wellbeing.add()` call. Epics 7.4 said `wellbeing.add()`; the row already exists in the kernel, so the fact is the smaller change. Epics updated.
- **`has_family_loan`** is a plain fact (order 104), not a derived flag: a derived flag needs `lists.yaml` flags and the content check in `shared/content`, which this story must not touch.
- **Debt:** `goals.debt` counts the family loan (rule 13: what's left at 20 is debt); the crisis trigger (7.5) never names it.
- **Early payoff (FR-45, UX-DR44):** an amount from 1 to min(left, current + savings); `ledger.pay(row="family_loan")`; it takes the last instalments first. Refusals in order: `wrong_step`, `no_family_loan` (new, 409, AD-13 table), `amount_not_whole`, `amount_not_positive`, `amount_out_of_range`. Null or omitted amount is `422 invalid_input`.
- **Kernel (minimal, additive; `kernel.py` untouched):** `ledger.py` gets the balance `family_loan`, the system cause `family`, `pay()` generalized to debt rows and a new `lend()`; `goals.debt`, `causes` (the balance's parts), `draws.family_help_key`, `facts` (the two declarations), `wellbeing.month_inputs` (the fact), `effects.own_action`, `content_model` (figures, `MONEY_ENTRY_KINDS` `from_family`/`to_family`, credit text keys and placeholders, `EffectParams.own_action`), `refusals` and `api/errors` (`no_family_loan`). `money`'s view maps the two new move kinds.
- **Registrations (`credit/contrib.py`):** month step `debt` order 20; actions `ask_family`, `pay_family_loan`; effect handler `family_help`; facts `has_family_loan` 104, `family_instalment_postponed` 105; hub summary rows 101 (instalment) and 102 (moved). No selection proposer.
- **Content:** texts T-540–T-558 (T-540–T-554 `credit`, T-555–T-556 `money`, T-557–T-558 `explain`; T-559 unused) from the range T-540–T-559 reserved on #294; config figures after `card_fixed_step` in both configs; `lists.yaml` (v1) effect kind `family_help` owned by `credit`; v1's E-004 «Skjermen sprakk» gets a third option «Spør mamma om hjelp» (`family_help` 2 500 kr over 6 months) and the mechanism `family_help`. E-004 keeps version 1 (library v1 is unfrozen), so the e2e `prepareEvent(…, "E-004")` still resolves. No new content ids, no migration.
- **«Hun har allerede lånt deg 500 kr»** (epics' example) belongs to 7.7's crisis steps: in an event an answer with money closes the event, and in the warning the same answer is the option's sub line, so no second ask can show a «she already lent» wording here.
- **Messages:** epics name «family help from events and messages»; messages carry no options with effects yet, so only events and the card warning ask. Open point.

## Boundaries & Constraints

**Always:** one family loan at a time; an instalment is paid whole or not at all and never takes an account below 0; the answer is drawn once per month and source; every money move goes through the ledger with a cause; every text and figure from the view.

**Never:** touch belongings, explain, `shared/content`, `cli.py` or `kernel.py`; interest on a family loan; a crisis step (7.7); a family loan in the debt trigger.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Loan of all | E-004 open, answer `lend_all` | +2 500 kr current, loan 6 instalments, choice and result | — |
| No | answer `no` | answer under the option, event open, nothing moves | `event_choice` on a free option closes it |
| Ask again | answer stored | state unchanged | — |
| Loan running | answer drawn `lend_all` | `owed`, nothing moves | — |
| Partly covered | 800 kr against 833 kr | nothing paid, moved to the end, stress +5 | — |
| Payoff | 1 000 kr, 500 current + 3 000 savings | current 0, savings 2 500, last instalments shortened | above accounts or left: `amount_out_of_range` |
| No loan | `pay_family_loan` | — | 409 `no_family_loan` |
| Card warning | `answer_card_warning{ask_family}` | money under `system:family`, warning stays open, answer as sub | — |

</intent-contract>

## Code Map

- `backend/app/features/credit/engine/family.py` -- new: params, actions, the answer, instalments, the debt step, the payoff, facts.
- `backend/app/features/credit/engine/{section,warning,view}.py`, `credit/contrib.py` -- state, the warning's option, the view part `family`, rows, registrations.
- `backend/app/shared/engine/{ledger,goals,causes,draws,facts,wellbeing,effects,content_model,refusals}.py`, `shared/api/{errors,game}.py` -- the additive kernel changes above.
- `backend/app/features/life/engine/{event,view}.py` -- refuse the family option in `event_choice`; `action` in the option view.
- `backend/app/features/money/engine/view.py` -- the two move kinds.
- `content/config/{v1,test-v1}/figures.yaml`, `content/library/{v1,test-v1}/texts/T-540..T-558.yaml`, `content/library/v1/{lists.yaml,events/E-004.yaml}`.
- `frontend/src/features/credit/{FamilyLoanPanel.tsx,results.ts}`, `frontend/src/features/life/EventScreen.tsx`, `frontend/src/app/(start)/{hjem/HjemStatus.tsx,penger/Bank.tsx}` -- the answer under the option, the result line, the loan panel.
- `frontend/e2e/familiehjelp.spec.ts` -- new.

## Tasks & Acceptance

**Execution:**
- `backend/app/features/credit/tests/test_family.py` -- unit tests on credit's test kernel: worked example 8, each answer, owed, refusals, instalment paid/moved/savings, payoff, facts, the warning's option, the view and rows.
- `backend/tests/test_family_help.py` -- real kernel: life refuses the family option, the view's `action`, an open event after a no, the first instalment at M+1, stress +5 via rule 12, v1's E-004 has another free option.
- `backend/tests/{test_game_api,content_fixtures,test_kernel}.py` -- one valid request per new action; the API tree's E-090; kernel order and state schema regenerated.
- `frontend/src/features/{credit,life}/*.test.tsx` -- the panel, the notes and the send.

**Acceptance Criteria:**
- Given a family loan of 5 000 kr over 6 months, when the instalments run with nothing moved, then they are 833 × 5 + 835 from month M+1.
- Given an event with family help, when family says no, then the month can't continue until another option is chosen.

## Spec Change Log

## Review Triage Log

## Verification

**Commands:**
- `cd backend && uv run pytest app/features/credit app/features/life app/shared/tests tests/test_family_help.py tests/test_kernel.py tests/test_card_warning.py tests/test_savings_cover.py` -- expected: pass
- `cd backend && uv run pytest tests/test_game_api.py tests/test_openapi.py tests/test_seed.py` (DB) -- expected: pass
- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run lint-imports && uv run python -m app.cli content check` -- expected: clean
- `cd frontend && npx tsc --noEmit && npm run lint && npm run api:check && npx vitest run src/features/credit src/features/life "src/app/(start)"` -- expected: pass

## Auto Run Result
