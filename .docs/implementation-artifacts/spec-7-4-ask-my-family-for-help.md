---
title: 'Story 7.4: Ask my family for help'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_revision: '9b3ebccd7928048a34cfcb892f4391e2007b93d1'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-7-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-7-6-get-a-card-warning.md'
warnings: [oversized]
deferred:
  - summary: >-
      Messages can't ask family yet: no message carries options with effects.
    evidence: |-
      Epics 7.4 names "family help from events and messages"; the message model has no option effects, so only events and the card warning ask.
    severity: medium
  - summary: >-
      Nothing restricts `family_help` to regular-event options; on an open option, message or crisis option it raises ValueError (500).
    evidence: |-
      apply_family_help needs a stored money answer for the open event; phone/engine/options.py applies open-option effects through apply_effects. Needs a content-check rule in shared/content (off-limits in this story).
    location: backend/app/features/credit/engine/family.py (apply_family_help)
    severity: medium
  - summary: >-
      The content check's free-option rule (FR-17) counts the family option as free.
    evidence: |-
      FamilyHelpParams costs nothing, so Option.is_free is true; an event whose only other option costs money passes the check and can stick open after a no. Guarded for v1 only by test_v1_offers_asking_family_with_another_free_option; the rule belongs in shared/content.
    location: backend/app/shared/content/check.py:321
    severity: medium
  - summary: >-
      The family option shows «0 kr» and never says what is asked for or over how many months.
    evidence: |-
      EventOptionView carries the option's own kroner; the need and term are only in mum's answer. A sub line needs a text id and a UX look.
    severity: medium
  - summary: >-
      In E-004, mum's money isn't tied to the repair: the player keeps the cash and the cracked screen.
    evidence: |-
      family_help moves the money to the current account and closes the event with «Du spurte mamma om hjelp.»; spending the help on the event's purpose (and the part answers that cover only half) needs a design decision.
    location: content/library/v1/events/E-004.yaml
    severity: medium
  - summary: >-
      «Hun har allerede lånt deg 500 kr» (asking again after money) belongs to Story 7.7's crisis steps.
    evidence: |-
      In an event a money answer closes the event, and in the card warning the same answer is the option's sub line, so no second ask can reach that wording here.
    severity: low
---

<intent-contract>

## Intent

**Problem:** A player in trouble can't ask family for help: there is no family answer, no family loan at 0 %, no instalments and no early payoff (FR-27, FR-45, FR-31 (the card warning's options), FR-33 and rule 12 (stress), FR-32b (family loans outside the debt trigger), NFR-2, NFR-4, NFR-7, NFR-8; rules 4, 6, 12, 13; worked example 8; AD-6, AD-7, AD-9, AD-13, AD-16, AD-21; UX-DR24, UX-DR27, UX-DR44).

**Approach:** `credit` adds the effect kind `family_help {amount, months}` for an event option, its own action `ask_family{option}` that answers it, the family answer drawn once per month and source and stored, the family loan (a new ledger balance `family_loan`) with rule 4's instalments at the debt step, the early payoff `pay_family_loan{amount}`, and the card warning's option «Spør mamma om hjelp». The view part `credit.family` carries the answers, the loan and the result lines; Hjem shows the answer under the option, /penger shows the loan.

**Decisions (taken without a human, 2026-12-11, from the story, the PRD, the Rule Set, the spine and the caller's brief):**
- **The answer (FR-27, AD-6):** drawn once from `draws.family_help_key(source)` (`source` = the event id, or `card_warning`) with the config odds `family_help_odds` (lend_all 25, lend_part 15, gift 10, advice 25, no 25; tuning) and stored in `credit.family_answers`. Asking again returns the stored answer and changes nothing. A part loan and a gift are `family_help_part_share` (0.5) of the need, rounded half up; a full loan is the need.
- **One loan at a time:** a drawn `lend_all` or `lend_part` while a loan runs becomes the answer `owed` («Mamma vil ikke låne deg mer …»); advice and a gift still come.
- **The family option in a regular event** is answered by `credit`'s own action `ask_family`, never `event_choice`: `EffectParams.own_action()` (new, default None) names the action, `life` refuses `event_choice` on such an option (`invalid_option`) and the event view names it in the new field `EventOptionView.action`. An answer with money is the month's real choice (the choice is recorded with the option's wellbeing, the effects run under its `choice:<seq>` cause and a result is written); advice, no and owed leave the event open for another option and record nothing.
- **The card warning (7.6's deferred option):** «Spør mamma om hjelp» (`ask_family`) is offered while the card owes something and the month isn't 60 (review of #409: a loan's instalments start the month after), before «Ikke gjør noe nå» (indices of the earlier options unchanged). It asks for the smaller of what the bill left owed and what the card owes now over `family_loan_months` (6) months; the warning stays open and the answer is the option's sub line. Its money moves under the system cause `system:family`, not a choice cause: the warning's record id isn't a library id, and «Hvorfor?» and the year look choice records up in the library.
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

- 2026-12-13, after merge (#418, the group's decision): an answer with money in a regular event is no longer the month's real choice. The money moves at once under `system:family` (as in the card warning) and the event stays open, so the option picked next can spend it on what the event is about. The frozen block above describes the behaviour as built in this story; the change is in `spec-gh-418-393-familiepenger-og-om-tallene.md`.

## Review Triage Log

### 2026-12-11 — Review pass
- verdicts: 31 findings — high 0, medium 14, low 11, false 6, maybe-false 0
- note: the caller's brief says never to halt, so findings that the rules would route to intent_gap are deferred with their evidence instead (E-004's money).
- findings:
  - `[false]` `[reject]` (intent) `ledger.pay`'s card path is not covered by a new test — the existing `pay_card` and card-bill tests in `test_credit_engine.py` and `test_card_warning.py` run `pay(row="card")` and pass.
  - `[low]` `[defer]` (intent) «Hun har allerede lånt deg 500 kr» is not built — a money answer closes the event; the wording is 7.7's crisis steps (deferred).
  - `[false]` `[reject]` (intent) the stop at 50 is untested — it is rule 12's existing row, tested in `wellbeing`'s tests; this story only feeds the fact.
  - `[low]` `[reject]` (intent) the warning's ask is always shown and skips the 500 kr minimum — the minimum is the addendum's limit for content values; the warning's need is the engine's figure, and asking is always possible (FR-32b).
  - `[medium]` `[defer]` (intent) messages can't ask family — no message carries option effects yet (deferred).
  - `[false]` `[reject]` (intent) family loans outside the debt trigger are untested — rule 8's debt trigger is Story 7.5's and still false (`triggers.py`).
  - `[false]` `[reject]` (intent) the spec still says in-progress — the status moves through the workflow; a fix would edit this spec.
  - `[low]` `[patch]` (verification) `from_family`/`to_family` never asserted — added `test_family_money_is_listed_as_lent_and_paid_back` in `test_money_engine.py`.
  - `[medium]` `[patch]` (verification) `_family_ok` has no refusal cases — added seven cases to `test_figure_refusals`.
  - `[medium]` `[patch]` (verification) the e2e covers one branch at random — `familiehjelp.spec.ts` now stores mum's answer in the draw store with psql and runs both paths (a no; a loan, then «Betal ned lånet»).
  - `[low]` `[patch]` (verification) announcing the answer after `ask_family` is untested — `EventScreen.test.tsx` mocks `announce` and the store and checks both the open and the closed case.
  - `[medium]` `[patch]` (verification) the card warning's ask gives no spoken feedback and its header says the hub follows — `CardWarning` announces the ask_family sub line after a sent ask; header updated; two tests.
  - `[medium]` `[defer]` (verification) `family_help` outside a regular event raises (500) — needs a content-check rule in `shared/content` (deferred).
  - `[medium]` `[defer]` (blind) the free-option check counts the family option — rule belongs in `shared/content` (deferred; v1 guarded by a test).
  - `[medium]` `[defer]` (blind) same as the `family_help`-outside-events row (deferred).
  - `[medium]` `[defer]` (blind) the family option shows «0 kr» with no need or term — needs a text id and a UX look (deferred).
  - `[false]` `[reject]` (blind) a month-60 loan sinks goal 2 — rule 13 counts what is left at 20 as debt, and `pay_family_loan` pays it off at once in month 60 (starts now, no fee).
  - `[low]` `[reject]` (blind) the warning's loan skips the 500 kr minimum and lands on the current account — as above; the money pays the card through the next bill or «Betal ekstra», as any money on the account.
  - `[medium]` `[patch]` (blind) `CardWarning.tsx` not updated — same fix as the verification row.
  - `[medium]` `[patch]` (blind) the e2e is not deterministic — same fix as the verification row.
  - `[low]` `[reject]` (blind) an `owed` answer goes stale after a payoff in the same month — needs paying the whole loan off and then asking in the same open event; re-evaluating breaks "drawn once and stored".
  - `[low]` `[patch]` (blind) the spine is only partly updated — added the month-step (debt 20), effect handler (`own_action`), 422 (`invalid_option` reason) and view-part (`credit.family`, `EventOptionView.action`, rows 101/102) notes.
  - `[low]` `[patch]` (blind) EXPERIENCE's month summary misses the rows, and the instalment row is signed — row documented; the instalment row is now unsigned and muted like the other move rows (`format_kroner`), test updated.
  - `[low]` `[reject]` (blind) `FamilyLoanPanel` hard-codes its heading and labels — chrome strings, as `CardPanel`'s «Kredittkort» and «Beløp å betale»; the loan's own name and rows come from the view.
  - `[low]` `[reject]` (blind) the spec's bookkeeping is inconsistent — a fix edits this spec; filled by the workflow.
  - `[low]` `[patch]` (blind) weak or missing tests — the drawn-once test now asserts both branches from the stored roll; added a payoff after a moved instalment.
  - `[medium]` `[defer]` (edge) the free-option check — same as the blind row (deferred).
  - `[medium]` `[defer]` (edge) `family_help` on an open option crashes — same as the verification row (deferred).
  - `[medium]` `[defer]` (edge) E-004: mum's money isn't spent on the repair — a design decision (spend the help on the event's purpose; part answers), routed to defer because the caller's brief forbids halting.
  - `[medium]` `[patch]` (edge) the card warning announces nothing after asking — same fix as the verification row.
  - `[false]` `[reject]` (edge) a month-60 loan never runs an instalment — rule 13 counts it as debt and the payoff clears it at once.

### 2026-12-11 — Review pass (/code-review on PR #409)
- verdicts: 6 findings — high 0, medium 2, low 4, false 0, maybe-false 0
- findings:
  - `[medium]` `[patch]` the family option counts as an event's free option, so an event with only [money, family_help] passes the content check and can stick open after a no — `Option.is_free` (shared/engine/content_model.py) is now false for an option with an effect that has `own_action`; test in `test_family_help.py` (the content check reports FR-17). Closes the deferred free-option item.
  - `[medium]` `[patch]` `take_option` applies a `family_help` effect on an open option and fails with a 500 — `apply_take_option` refuses `invalid_option` when `own_action(item.effects)` is set, as `event_choice` does; test in `phone/tests/test_options.py`. Closes the deferred crash item for open options (a content-check rule for messages and crisis options stays open with them).
  - `[low]` `[patch]` the seed rules send `event_choice` on the first unlocked option even when it has `action` — `life/seeds.py` and `credit/seeds.py` skip options with `action`; test in `test_family_help.py`, `test_seeds.py`'s helper gets `action=None`.
  - `[low]` `[patch]` the warning offers asking family in month 60, where instalments never come — `ask_family` is hidden in `LAST_MONTH`, as `pay_full`; tests updated.
  - `[low]` `[patch]` the warning asks for `left_after(bill)` even after an extra card payment the same month — `family_need` is the smaller of that and the card's balance now; with nothing owed the option isn't offered; test.
  - `[low]` `[patch]` `family_instalment_postponed` and the moved row stay true after the loan is paid off in the same month — both now need the loan to still run; test.

## Verification

**Commands:**
- `cd backend && uv run pytest app/features/credit app/features/life app/shared/tests tests/test_family_help.py tests/test_kernel.py tests/test_card_warning.py tests/test_savings_cover.py` -- expected: pass
- `cd backend && uv run pytest tests/test_game_api.py tests/test_openapi.py tests/test_seed.py` (DB) -- expected: pass
- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run lint-imports && uv run python -m app.cli content check` -- expected: clean
- `cd frontend && npx tsc --noEmit && npm run lint && npm run api:check && npx vitest run src/features/credit src/features/life "src/app/(start)"` -- expected: pass

## Auto Run Result

- **Summary:** family help in events (E-004) and the card warning: the answer drawn once and stored, the family loan at 0 % with rule 4's instalments at the debt step (moved and +5 stress when the accounts can't cover all of it), the early payoff, the view part `credit.family`, the event screen's answer line and the bank's loan panel. Review: 31 findings, 13 patched, 9 deferred rows (6 deferred items), 9 rejected.
- **Files:** `credit/engine/family.py` (new), `credit/engine/{section,warning,view}.py`, `credit/contrib.py`; additive kernel changes in `shared/engine` and `shared/api`; `life` (refuse the family option, `action` in the view), `money` (move kinds); config figures, texts T-540–T-558, `lists.yaml`, E-004; frontend `FamilyLoanPanel`, `results.ts`, `EventScreen`, `CardWarning`, `HjemStatus`, `Bank`; tests in `credit/tests/test_family.py`, `tests/test_family_help.py`, the API, content-model and money tests, Vitest and `e2e/familiehjelp.spec.ts`; generated `openapi.json`, `schema.d.ts`, view fixtures, `kernel_order.txt`, `state_schema.json`; spine, epics, PRD addendum and EXPERIENCE.
- **Verification:** see the commands above; Playwright runs in CI.
