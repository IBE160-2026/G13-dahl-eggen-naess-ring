---
title: 'Story 3.2: Save in a BSU'
type: 'feature'
created: '2026-12-08'
status: 'done'
baseline_commit: 'c25beb9b42558c3f3215a0b1a098ef53c3f75559'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-3-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-3-1-move-money-to-savings-and-earn-interest.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The player can't open or save in a BSU. There is no BSU account, no deposit or withdrawal, no BSU interest and no December deduction, so the game can't teach how tax-favoured saving works (FR-22, FR-45, NFR-7; rule 9, worked examples 6 and 14; AD-6, AD-9, AD-13, AD-16, AD-21; UX-DR23, UX-DR44).

**Approach:** Add a `bsu` balance to the kernel ledger and two money actions to the `money` slice: `bsu_deposit` (a `transfer()` from the current account, cut to the year's cap) and `bsu_withdraw` (a new `ledger.withdraw_all()` that takes back the deductions received and moves the rest to the current account, closing the BSU). BSU interest runs at the `savings_interest` slot. A `december_bsu` step pays and records the rule 9 deduction from a new `tax_this_year` fact (default 0). The bank shows the BSU, and the year end gets an expected-deduction line through a new `year_end.money` row slot.

**Decisions:**
- **Scope:** one spec and one PR, the year-end line included (decided by the human, 2026-12-08).
- **Deposit placement:** a third toggle «Til BSU» in the existing «Flytt penger» transfer, reusing its one field, refusal routing and focus handling (decided by the human, 2026-12-08). The three toggles may wrap at 320 px.
- **Opening:** the first deposit opens the BSU; there is no separate open action (the PRD lists only deposit and withdraw). `has_bsu` = opened and not closed.
- **Calendar year:** game month 1 is January. One shared helper, `ledger.year_of(month)` = `(month − 1) // 12`, is used beside `_first_of_year`, never a second copy. `money.bsu` keeps `{opened, closed_month, deposit_year, deposited, deductions_received, last_deposit}`. `bsu_deposited_this_year` is `deposited` when `deposit_year` is this year, else 0. A deposit in a new `deposit_year` sets `deposited = accepted` (not `+=`), so no reset step is needed.
- **Deposit:** `max` is the current account. Refusal order: `wrong_step` → `bsu_closed` → `amount_not_whole` → `amount_not_positive` → `bsu_cap_used` (cap left is 0) → `amount_out_of_range` (above the current account, so also any deposit from an account at or below 0). Then the amount is cut to the cap left (worked example 14: 10 000 with 7 500 left puts in 7 500), and `last_deposit = {month, requested, accepted}` is stored. Ledger: `transfer(current → bsu, cause system:bsu_deposit, internal/transfer, carry_parts=True)`.
- **Withdrawal:** refusal order `wrong_step` → `bsu_closed` → `no_bsu`. `withdraw_all(source="bsu", cause=system:bsu_withdrawal, clawback=deductions_received)` takes the clawback out of the BSU as `out/bsu_deduction` (only when above 0), then moves the rest to the current account with `carry_parts` (skipped when the rest is 0). The clawback reduces the BSU's parts in proportion by largest remainder, like `pay()`, and leaves `choice_money` untouched, since the deduction came in under a system cause. The clawback comes from the BSU, not the current account, so a negative current account can't break it. Then `closed_month` is set. This differs from the spine's «a BSU withdrawal is `receive()`»: `receive()` books money from outside and can't reduce the BSU, so the spine is updated.
- **December step:** at `december_bsu` (order 10), for an open BSU: deduction = `min(round_half_up(rate × min(deposited this year, cap)), tax_this_year)`. Above 0, it goes to `receive(in/bsu_deduction, system:bsu_deduction)` and adds to `deductions_received`. One engine function, `expected_deduction(state, facts, config)`, serves the step and the year end. This stands in for AD-4's «the view runs the December step on a copy»: the step has no other input, so the two are equal, and AD-4 records it. A BSU closed earlier in the year gets nothing, since a closed BSU never does. In month 60 the step runs in the continue phase, before `after_last` (rule 9: before the rule 13 check).
- **New refusal codes:** `bsu_cap_used` (422 input, an amount refusal shown at the field: «Årets BSU-tak er brukt opp.»), `bsu_closed` (409 turn: «BSU-en er avsluttet.») and `no_bsu` (409 turn: «Du har ingen BSU å ta ut.»).
- **Config:** `bsu_yearly_cap: 27500` (validated ≥ 1) and `bsu_deduction_rate: "0.10"` (validated in [0, 1) in `ConfigFigures`, like the interest rates), both with `rule_set_row: BSU deduction`, the rule set's Skatteetaten source and `status: settled`. The 300 000 kr lifetime cap is left out: 5 × 27 500 can never reach it.
- **Facts:** declare `bsu_closed` (bool, False), `bsu_deposited_this_year` (int, 0) and `tax_this_year` (int, 0, no provider until Story 6.5; tests register a stub provider on a test kernel through `KernelBuilder.add_fact`). `money` provides `has_bsu`, `bsu_closed` and `bsu_deposited_this_year`.
- **Interest:** the BSU interest step (`savings_interest` slot, order 20, `system:bsu_interest`) writes no `InterestRecord` and never touches `money.interest`. The hub chip's sheet therefore still describes savings only, and its invariant becomes «the last line equals the savings interest credited this month» (the docstring and the test say so). The year end's interest chip sums `interest/earned`, so it includes BSU interest, on purpose.
- **Bank view:** the `bank` part gets a third account row, «BSU», once the BSU is opened. Its sub line is «5,61 % rente i året», or «Avsluttet» once closed. Every direction gets a unique `id` (`to_savings`, `to_current`, `to_bsu`) and a `kind`, the action type it sends (`transfer` or `bsu_deposit`). The deposit is the third direction («Til BSU», id `to_bsu`, kind `bsu_deposit`, source `current`, target `bsu`), and a direction locks whenever `locked_reason` is set, not only when `max < min`. It also carries `cap_left: int | None` (null for transfers). Its hint is «Fra 1 kr til X kr. Igjen av årets BSU-tak: Y kr.», and its locked reasons are life ended, setup, «BSU-en er avsluttet.», «Årets BSU-tak er brukt opp.» and «Du har ingen penger å sette inn.». `bank.bsu_withdraw` is null with no open BSU, else `{payout, clawback, payout_text, clawback_text, sentence}`. When the open month's last deposit was cut, `bank.bsu_note` reads «Bare 7 500 kr fikk plass under årets BSU-tak. 2 500 kr ble igjen på brukskontoen.»
- **Bank UI:** the toggle state, React keys, refs and lookups use the direction `id`, never `source`; `move()` sends the direction's `kind`. `game.ts` `sourceMax` also handles `bsu_deposit`, and compares `cap_left` too, so a cap used up on another device counts as changed. After a deposit, the success announcement is `bsu_note` when present, else the newest row. «Ta ut hele BSU-en» is a secondary button under the accounts, locked like «Flytt»: offline, while saving, a life that has ended, or setup. It opens a confirm sheet with the payout, the clawback and «BSU-en avsluttes for resten av spillet.». The buttons are «Avbryt» first and «Ta ut hele BSU-en» second, safe first as in EXPERIENCE «Crisis check». While it saves, the sheet stays open with «Lagrer …». On success the sheet closes, focus goes to the BSU row's heading (the accounts section), and «BSU-en er tatt ut: X kr» is announced from the newest `from_bsu` row. A refusal closes the sheet and shows the server's message as a chrome line. Transactions: `to_bsu`, `from_bsu`, `out_bsu_deduction` and `interest_earned_bsu` (BSU interest is named by its target).
- **Year end:** a `year_end.money` kernel row slot, with rows `{id, text}`, sits under the year's money chips (Story 6.5's tax line will use it too). `money` adds `money.bsu_deduction` for an open BSU only, from `money` texts with placeholders filled by `format_kroner` and `format_percent`. `deduction.no_tax` (tax 0): «Forventet BSU-fradrag: {amount}. Du har ingen skatt å redusere, men BSU-en lønner seg likevel med høyere rente: {bsu_rate} mot {savings_rate} på sparekontoen.» `deduction.no_deposits` (tax above 0, nothing deposited this year): «Forventet BSU-fradrag: {amount}. Du har ikke satt inn noe på BSU-en i år.» `deduction.amount` (otherwise): «Forventet BSU-fradrag: {amount}. Det kommer inn på brukskontoen når du fortsetter.» A closed BSU, or no BSU, gets no row.

## Boundaries & Constraints

**Always:**
- Amounts are `int` kroner. Rates and the cap come from config, and the one rule 2 function rounds. Every balance change goes through `ledger.py`.
- Every figure and game text comes from the engine (library texts, filled by `format_kroner` and `format_percent`).
- Each registration updates `kernel_order.txt`. Each new refusal code goes into `REFUSALS`, `ErrorCode`, `MESSAGES`, `openapi.json`, `schema.d.ts` and the spine's error table. Each new figure goes into both configs and both fixture files.
- Frontend UX work loads the `impeccable` skill.

**Never:**
- The BSU pays for an option, an activity, a cost or a payment, or covers one. The `money` effect's `possible` stays current-account only.
- Partial withdrawals, a hub chip for BSU interest, tax (6.5), FR-40 disclosure cards (D22/D24 come with the disclosure story), or a `STATE_SCHEMA` bump. The new fields default, so a document from before 3.2 loads, and a test proves it.
- A BSU deposit or withdrawal counting as a choice.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| First deposit | current 5 000, `bsu_deposit{amount:2000}` | BSU opens with 2 000; current 3 000; `has_bsu` true; one `to_bsu` entry | N/A |
| Cut to cap (WE 14) | 20 000 deposited this year, current 12 000, deposit 10 000 | 7 500 in; 4 500 stays; `bsu_note` shown | N/A (non-refusal, own test) |
| Cap used | 27 500 deposited this year | unchanged; direction locked | 422 `bsu_cap_used` |
| New year | 27 500 deposited last year, deposit in January | accepted; cap left 27 500 | N/A |
| Above current / current ≤ 0 | current 800, deposit 900; or current 0 | unchanged | 422 `amount_out_of_range` |
| Not whole / ≤ 0 / setup | 12.5; 0; gift not chosen | unchanged | 422 `amount_not_whole` / 422 `amount_not_positive` / 409 `wrong_step` |
| Withdraw | BSU 10 576, deductions received 0 | current +10 576; BSU 0 and closed; `has_bsu` false, `bsu_closed` true | N/A |
| Withdraw with deductions | BSU 5 000, deductions received 124 | 124 `out/bsu_deduction`; current +4 876 | N/A |
| After close | deposit or withdraw | unchanged | 409 `bsu_closed` |
| No BSU | withdraw | unchanged | 409 `no_bsu` |
| WE 6 | 10 000 in the BSU over 12 opens | 10 576 | N/A |
| Deduction (rule 9) | 1 235 deposited, tax stub 5 000 | December pays 124, recorded | N/A |
| Deduction, no tax | deposits, `tax_this_year` 0 | no ledger call; year end shows the 0 kr line | N/A |
| Closed this year | deposit in March, withdraw in June | no December deduction; no year-end row | N/A |
| Month 60 | 27 500 deposited in year 5, tax stub 9 000 | the December step pays 2 750 before `after_last` | N/A |
| BSU never pays | BSU 20 000, savings 0, current 100, option costs 500 | option not possible (missing 400); savings kept at 0, because savings cover comes with 3.4 | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/shared/engine/ledger.py` -- `Account` gets `"bsu"`; `LedgerSection.bsu: Balance = Balance()`; `FLOW_PARTS["out"]` gets `bsu_deduction`; `SYSTEM_CAUSES` gets `bsu_deposit`, `bsu_withdrawal`, `bsu_interest` and `bsu_deduction`; new `withdraw_all`. `add_interest(account=, cause=)` already works for any account. `transfer` with `carry_parts` is reused as is.
- `backend/app/shared/engine/facts.py` -- `FACTS`: add the three declarations (`has_bsu` is already in `DERIVED_FLAGS`).
- `backend/app/shared/engine/kernel.py:106-117` -- `ROW_SLOTS` gets `YEAR_END_MONEY: YearMoneyRow`; the `december_bsu` slot already exists, and `pipeline.py:121` runs it in Decembers only.
- `backend/app/shared/engine/view.py:96,189` -- `YEAR_END_CHANGED` and `ChangedRow` are the pattern for `YEAR_END_MONEY = "year_end.money"` and `YearMoneyRow{id, text}`.
- `backend/app/shared/engine/{refusals.py,content_model.py}` -- `REFUSALS`; `ConfigFigures` (:287); `MONEY_ENTRY_KINDS` (:850; add `to_bsu`, `from_bsu`, `out_bsu_deduction`, `interest_earned_bsu`); `REQUIRED_TEXT_KEYS["money"]` and the placeholder map (:1042).
- `backend/app/features/money/engine/` -- `section.py` (add `BsuRecord`), `transfer.py` (`TransferSource` stays current/savings), `interest.py` (`monthly_interest`), `view.py` (`entry_kind`, `_direction`, `_locked_reason`, `build_bank`; `TransferDirectionView` gets `kind`). New files: `bsu.py` (actions, interest step, December step, `expected_deduction`, facts) and the year-end row in `view.py`.
- `backend/app/features/money/contrib.py` -- the pattern for the registrations; add the two actions, `savings_interest` order 20, `december_bsu` order 10, three facts and the `year_end.money` row.
- `backend/app/features/year/engine/view.py` -- `YearEnd` gets `money_rows: list[YearMoneyRow]` from `vctx` rows (see how `changed` is filled).
- `backend/app/features/life/engine/effects.py:120` -- `money_possible` reads the current account only. Don't change it; test it.
- `backend/app/shared/api/{errors.py,game.py}`, `backend/tests/{test_refusals.py,test_game_api.py,test_isolation.py,kernel_order.txt,state_schema.json,openapi.json}` -- regenerate the golden files with `uv run python -m tests.test_kernel`.
- `content/config/{v1,test-v1}/figures.yaml`, `backend/app/shared/tests/engine_fixtures.py` `_VALUES`, `backend/tests/content_fixtures.py` -- the two new figures.
- `content/library/{v1,test-v1}/texts/` and `backend/app/shared/tests/engine_fixtures.py` `MONEY_TEXTS` (:213) -- every new `money` key (account `bsu`/`bsu_sub`/`bsu_closed_sub`, the new entry kinds, the range hint, locked reasons, the note, the withdrawal sentence and the three `deduction.*`) goes into all three, with its placeholders in `content_model.py`'s placeholder map (:1042). Find the items with `grep -l "kind: money"`.
- `frontend/src/app/(start)/penger/{Bank.tsx,BankStatus.test.tsx,Bank.module.css}` -- `DIRECTION_LABELS`, `ACCOUNT_ICONS` (pick an icon for `bsu`), and `move()` sends by direction `kind`.
- `frontend/src/shared/api/{game.ts,messages.ts,schema.d.ts}` -- `AMOUNT_REFUSALS` gets `bsu_cap_used`; `sourceMax` (:245) handles `bsu_deposit`; `npm run api:types`.
- `frontend/src/shared/ui/{Sheet,Button,AccountRow}` -- reuse these for the confirm sheet and the row.
- `frontend/src/features/year/YearEndScreen.tsx` -- render `money_rows` under the chips.
- `frontend/e2e/penger.spec.ts`, `frontend/e2e/manual-checks.md` -- extend them.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/shared/engine/ledger.py`, `facts.py`, `refusals.py`, `kernel.py`, `view.py`, `content_model.py` -- the BSU balance, `withdraw_all`, the parts, causes, facts, codes, the `year_end.money` slot, figures and text keys. Ledger tests go in `shared/tests/test_ledger.py`.
- [x] `content/config/*/figures.yaml`, the fixtures, `content/library/v1/texts/` -- figures and texts.
- [x] `backend/app/features/money/engine/{section.py,bsu.py,view.py}`, `contrib.py` -- the section, the actions, the steps, the facts, the bank view and the year-end row. The tests in `money/tests/` cover every matrix row, WE 6, WE 14 and rule 9's 1 235 → 124 kr.
- [x] `backend/app/features/year/engine/view.py` -- `money_rows`.
- [x] `backend/tests/` -- the golden files, `openapi.json`, HTTP tests for the deposit, the cut, each refusal and the withdrawal, isolation, a load test for a document from before 3.2, and the life-effect test that the BSU never pays.
- [x] `frontend/src/shared/api/*`, `penger/*`, `features/year/YearEndScreen.tsx` -- the deposit, the BSU row, the withdrawal confirm sheet and the year-end rows, with unit tests.
- [x] `frontend/e2e/penger.spec.ts`, `manual-checks.md` -- a deposit, a cut deposit, a withdrawal, axe and no horizontal scroll at every width.
- [x] `ARCHITECTURE-SPINE.md` (AD-9 `withdraw_all` and the BSU balance; AD-13 error rows; AD-16 facts; AD-21 `year_end.money`), `EXPERIENCE.md` (year end: the BSU line from 3.2; the BSU withdrawal confirm; «No amount possible» locks whenever there is a reason, and adds «Du har ingen penger å sette inn.» and «BSU-en er avsluttet.»), AD-4 (`expected_deduction` stands in for the copy), `epics.md` (3.2 «Built» note) -- record the decisions above.

**Acceptance Criteria:**
- Given an open BSU, when the player opens `/penger`, then the BSU row shows its engine-formatted balance and «Ta ut hele BSU-en» is offered.
- Given a cut deposit, when the view returns, then the note says how much went in and how much stayed, and it is announced.
- Given a confirmed withdrawal, when the view returns, then the BSU row reads «Avsluttet», «Til BSU» is locked with «BSU-en er avsluttet.», and the withdrawal button is gone.
- Given December with an open BSU, when the year end shows and the player continues with no money action between, then the line's amount equals what the December step pays.

## Implementation Notes

Done 2026-12-08 on `story/3.2-bsu`. Choices the Decisions left open:

- **Ledger:** `withdraw_all` takes `source: Literal["bsu"]` (its clawback is always `out/bsu_deduction`), and refuses a negative or non-int clawback and a clawback above the balance with a `LedgerError`. `Account` gains `bsu`; the transfer action keeps `TransferSource = Literal["current", "savings"]`, so `{"type": "transfer", "source": "bsu"}` stays `422 invalid_input`. `causes.py` checks the BSU's parts like the other balances.
- **Facts:** `has_bsu`, `bsu_closed` and `bsu_deposited_this_year` are registered at orders 50–52 (30 was taken by `life`'s `gift_done`).
- **Texts:** the 16 BSU texts are T-109 to T-119 and T-150 to T-154 in both libraries, keyed in `MONEY_BSU_PLACEHOLDERS` in `content_model.py` and required in `REQUIRED_TEXT_KEYS["money"]`. Their placeholders `min`, `max`, `cap_left`, `accepted`, `left`, `bsu_rate` and `savings_rate` are added to both `lists.yaml` files and both fixture lists. Entry kinds `to_bsu`, `from_bsu`, `out_bsu_deduction` and `interest_earned_bsu` join `MONEY_ENTRY_KINDS`.
- **View:** each entry carries `kind` (the transaction kind the frontend matches on, such as `to_bsu`), and `bsu_withdraw` carries `locked_reason` beside the spec's fields, so «Ta ut hele BSU-en» is locked with the engine's reason on a finished life or during setup, as «Flytt» is.
- **Fixtures:** the `ci-*` view dumps were regenerated against the `lifemode_test` database, so the dev database kept its data. No seed user has a BSU; `envelopes.ts` gets `withBsu(bank, amount, {clawback, closed, capLeft})` for the BSU states, and `withMax` keeps a direction's own locked reason.
- **Frontend:** «Til BSU» takes a row of its own below 440 px of card width (container query on the transfer card); the track rounds to the sheet radius then, so the two rows read as one control. The accounts card gets a visible h2 «Kontoene dine» (`tabIndex=-1`), the focus target after a withdrawal. The confirm sheet stays mounted with the withdrawal it was opened for, so it can close and hand focus on after the view drops `bsu_withdraw`. While the withdrawal saves, «Flytt» is locked and described by the sheet's button, and the transfer's «Prøver fortsatt …» line is the sheet's. The cut deposit's `bsu_note` also shows as a muted line under the field while «Til BSU» is picked. The confirm button is primary, not danger: DESIGN keeps danger for destructive account actions.
- **e2e:** `setBsuDeposited(email, kroner)` in `e2e/helpers.ts` sets this year's deposits through psql, as `prepareEvent` does, to reach the cap without a 27 500 kr gift.

## Spec Change Log

- **2026-12-08, build:**
  - **BSU sub line:** the library text is «Gir {rate} rente i året» («Gir 5,61 % rente i året»), matching the savings row's «Gir 2,87 % rente i året»; the Decisions' «5,61 % rente i året» is the engine-fixture wording, which stays «{rate} rente i året» as the savings fixture does.
  - **`bsu_withdraw.locked_reason`** and **`EntryView.kind`** are added to the view (see Implementation Notes); `openapi.json` and `schema.d.ts` carry them.
  - **Live figures as placeholders:** the BSU's range hint (cap left), `bsu.note` and the year end's `deduction.*` lines fill live figures into their templates when the view is built, which AD-13's game-text rule («never placeholders in its template») didn't allow. This follows the Decisions (texts filled by `format_kroner`/`format_percent`, as 3.1's range hint already is) and is recorded as a dated exception in AD-13.
  - **Sources updated in this PR:** the spine (AD-4, AD-9, AD-13, AD-16, AD-21), EXPERIENCE (Amount entry, Year end, BSU withdrawal, No amount possible) and the epics' 3.2 «Built» note.
- **2026-12-09, text IDs (#308):** T-120–T-124 (`bsu.note`, `bsu.withdraw_sentence`, `deduction.no_tax`, `deduction.no_deposits`, `deduction.amount`) are renumbered to T-150–T-154. Story 5.1 reserved T-120–T-139 on #294 before this PR was built, and 4.3 holds T-140–T-149, so the overlap would have failed the content check on duplicate IDs whichever PR merged last. Texts are looked up by key, so only the file names and `id:` lines change.
- **2026-12-09, merge with Story 9.1 (#345):** «Hvorfor?» wants an `explain` rule text and share label for every name in `SYSTEM_CAUSES`, and 3.2 adds four (`bsu_deposit`, `bsu_withdrawal`, `bsu_interest`, `bsu_deduction`). They are T-171–T-178 in both libraries, drafts the group may polish. `system.bsu_interest` names config's BSU rate and `system.bsu_deduction` the deduction rate through `{rate}`, as `system.savings_interest` does (`EXPLAIN_RATE_KEYS` in `content_model.py`, `_Texts.rule` in `explain/engine/view.py`). The deduction text says «ved årets slutt», since game text can't name a month.

## Review Triage Log

Review 1 (2026-12-08): blind hunter (B), edge-case hunter (E), verification gap (V).

| # | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|
| B1 | Clawback taken from the BSU's parts in proportion, not from the deduction's own part | false | The frozen Decisions require exactly this («reduces the BSU's parts in proportion … leaves `choice_money` untouched»); `cause_link_errors` stays empty in the tests. | reject |
| B2 | `withdraw_all(source: Account)` accepts `savings` but always books `out/bsu_deduction` | low | Only caller is the BSU; a future savings caller would mis-book a «BSU deduction». Narrowing the type is a direct correction. | patch |
| B3 | BSU texts carry live figures as placeholders (`bsu.range_hint` cap left, `bsu.note`, the year-end deduction line), against AD-13's rule, and the spine doesn't record it | medium | AD-13 says live figures are «never placeholders in its template»; the frozen Decisions chose placeholder texts, but the spine wasn't updated, so the next story meets a contradiction. | patch (spine) |
| B4 | `epic-3-context.md` still says a BSU withdrawal is `receive()` and 3.2 is in the backlog | low | Read in the file; spine and code now say `withdraw_all`. Text correction. | patch |
| B5 | No year-end text for a deduction cut by the tax limit | low | Unreachable until Story 6.5 (`tax_this_year` has no provider, so `no_tax` always wins); the frozen Decisions list three texts. Fix is a new text and branch. | reject |
| B6 | Focus lost when a withdrawal is refused and the button unmounts (`bsu_closed` from another device) | low | `withdrawAll` closes the sheet on `refused` without `focusAccountsOnClose`; the opener is gone with `bsu_withdraw: null`. One-line fix. | patch |
| B7 | «Avbryt» stays active while the withdrawal saves | low | Decisions: «While it saves, the sheet stays open with «Lagrer …»»; «Avbryt» is not locked in `BsuWithdrawSheet.tsx`. Locking it is direct. | patch |
| B8 | Clawback line always shows 0 kr; label is frontend text | false | The frozen Decisions require the sheet to show the payout and the clawback; labels are UI chrome under AD-13. | reject |
| B9 | Announcement relies on direction id = entry kind | low | Both literals are pinned in backend and frontend tests; a rename is unlikely, and the fix adds view surface. | reject |
| B10 | Two tests don't test what their names say | low | `test_a_bsu_never_pays_for_a_choice_through_the_money_section` only checks balances; the ledger test only asserts constants. Renaming is direct. | patch |
| B11, E5 | Hub chip docstring still says the sheet's last line equals `interest/earned`; no test of the savings-only invariant | medium | `money/engine/view.py:33` unchanged; with an open BSU `interest/earned` includes BSU interest, so the docstring is false. The Decisions ask for the docstring and a test. | patch |
| B11b | No test that the year end's interest chip includes BSU interest | low | Behaviour is intentional and comes from summing `interest/earned`; no harm shown. | reject |
| B12 | Generated files missing from the review diff; Code Map paths wrong | false | The review diff left out generated files on purpose; `api:check` and the golden tests verify them. The path fix would edit this spec. | reject |
| B13 | Cut-deposit note shows for the rest of the month | false | The Decisions define `bsu_note` as the open month's state and AC 2 says «the note says». | reject |
| B14 | No e2e of the year-end line or the withdrawal announcement | low | Covered on the real kernel (`tests/test_bsu.py`) and in unit tests; an e2e December setup adds complexity. | reject |
| E1 | Confirm does nothing if `bsu_withdraw` turns null while the sheet is open | low | Needs a refetch from another device during the open sheet; fix adds a branch. | reject |
| E2 | Sheet stays open on dropped/refetched/transport outcomes | low | Staying open is wanted for retry; the stale-figure case is E1's rare path. | reject |
| E3 | `bsu_note` still shows after a withdrawal in the same month | low | `_bsu_note` has no `is_open` check, so the note shows under «Til BSU» beside «BSU-en er avsluttet.». One condition. | patch |
| E4 | 0 kr deduction with tax above 0 says «kommer inn» | low | Unreachable until Story 6.5 (tax always 0 → `no_tax`), and follows the Decisions' text choice. | reject |
| V1 | Slow withdrawal («Prøver fortsatt …», «Prøv igjen», «Flytt» locked) has no test | gap (pre-verified) | Filed evidence: no test reaches still-trying for `bsu_withdraw`. | patch |

Review 2 (2026-12-09, PR #307, by saegg1205 with Claude; the fixes approved by the human before they were made):

| # | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|
| R1 | The sheet still closes by ×, Esc and the scrim while the withdrawal saves, and «Lagrer …», «Prøver fortsatt …» and «Prøv igjen» go with it (B7 locked only «Avbryt») | medium | Decisions: «While it saves, the sheet stays open». `Sheet` gets `lockedBy`. Preventing `cancel` alone isn't enough: Chromium, WebKit and Firefox all close on the third Esc, so the key is stopped too. | patch |
| R2 | After a second `internal_error`, or a withdrawal dropped because another device changed the game, the sheet stays open and the message shows only behind it (E1, E2) | medium | New evidence against the E1/E2 rejections: the player sees no message, and in the dropped case the button does nothing. The sheet now closes, as on a refusal. | patch |
| R3 | Focus falls to the page when a deposit is refused with `bsu_closed` (another device), since the field goes | low | `move()` moved focus only on an amount refusal. Focus goes to «Til BSU» unless the player has moved it. | patch |
| R4 | No test of a `bsu_deposit` with `amount` omitted | low | The story rules ask for `null` and omitted to be tested apart; only `null` was. | patch |
| R5 | The sub line reads «Gir 5,61 % rente i året», the Decisions say «5,61 % rente i året» | decision | Explained in the Spec Change Log, and the same form as the savings row. | kept as built (decided by the human, 2026-12-09) |


Review 3 (2026-12-09, PR #349, by Myggsaa with Claude; fixed in the follow-up PR after #307 was merged):

| # | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|
| D1 | Offline while the withdrawal saves, the locked sheet traps the player: the action retries forever and the page behind is inert | decision | Decided by the human, 2026-12-09: unlock ×, Esc and the scrim while offline; «Avbryt» stays locked, since it would not cancel the withdrawal. EXPERIENCE «BSU withdrawal» updated. | patch |
| P1 | R3's focus check missed WebKit, which leaves focus on `<main tabindex="-1">` after a tap on «Flytt» | low | Focus on `<main>` now counts as lost; a test puts focus there. | patch |
| P2 | The lock tests couldn't tell «never closed» from «closed and reopened» | gap | BankStatus and e2e count the dialog's `close` events (0); e2e also clicks × in a real browser. | patch |
| P3 | The lock wasn't checked while the sheet reads «Prøver fortsatt …» | gap | The slow-withdrawal test checks × locked, described by «Prøver fortsatt …», and Esc. | patch |
| P4 | DESIGN's Sheet didn't record the locked × | low | DESIGN «Sheet» updated. | patch |
| — | Rejected: a `refetched` withdrawal closes with no message; reopen moves focus to ×; E1's own path; deny-list of outcomes; rarer closing paths untested; spec wording; lock scope; R3 rAF after `aborted`; log evidence | low/false | Rare, speculative or disproved; see the review of #349 in the session log. | reject |
## Design Notes

Taking the clawback from the BSU before the payout keeps `withdraw_all` independent of the current account's sign, which matters once Story 3.4 lets the current account go below 0. `carry_parts` on both the deposit and the payout keeps FR-39's trace from the pengegave through the BSU and back.

## Verification

**Commands:**
- `cd backend && uv run pytest -q && uv run ruff check . && uv run lint-imports` -- expected: all pass.
- `cd frontend && npm run lint && npm run stylelint && npm run format:check && npm run typecheck && npm test && npm run api:check && npm run tokens:check` -- expected: all pass.
- `docker compose up -d && cd frontend && npx playwright test penger` -- expected: pass in all three browsers.
