---
title: 'Story 3.1: Move money to savings and earn interest'
type: 'feature'
created: '2026-12-07'
status: 'review'
baseline_commit: '7258c105a7c4ffc071425baace25507d41aba2e4'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-3-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The player can't see or move their money. There is no bank (surface 17), no way to move money between the current account and savings, and savings earn no interest, so the game can't teach how saving grows (FR-22, FR-36, FR-45, NFR-7; AD-6, AD-9, AD-13, AD-17, AD-21; UX-DR10, UX-DR16, UX-DR23, UX-DR44).

**Approach:** Add a new `money` slice with a `transfer` money action through `ledger.transfer()`, a `savings_interest` month step (rule 1's place, rule 2's rounding), and a `/penger` bank screen with account rows, the open month's transactions and a transfer that uses the shared amount-entry pattern. Hjem's «Denne måneden» gets an interest chip that opens the interest sheet with the engine's four-line calculation.

**Decisions:**
- **Scope:** kept as one spec and one PR (decided by the human, 2026-12-07).
- **Amount type:** the action field is `StrictInt | StrictFloat`, so its schema type is `number`. A string or a bool gives `422 invalid_input` (request validation). The handler checks in this order:
  1. `wrong_step`
  2. `amount_not_whole` for any float, `12.0` included, never used in arithmetic
  3. `amount_not_positive` for ≤ 0
  4. `amount_out_of_range` for more than the source holds

  The three amount codes are new 422 input refusals that carry the view.
- **Interest step:** this runs at the `savings_interest` slot when a month opens, on the savings balance at that point: `balance × rate / 12` quantized with `ROUND_HALF_UP`. 0 kr makes no ledger call. 10 000 kr in savings over the opens of months 2–13 gives 10 289 kr (WE 2), and 3 000 kr over a year gives 84 kr (FR-22).
- **Interest record:** the step writes `money.interest = {month, basis, amount}` every month, with basis 0 when savings are 0. The chip shows only when `interest.month` is the open month and the basis is above 0, even when the amount is 0 kr ("shown as it is"). With savings at 0 there is no chip.
- **«Denne måneden»:** the sentence stays above the chips until wage and spending exist (Epic 6). EXPERIENCE «Quiet month» is updated to say so.
- **Interest sheet:** what interest is, the four lines («5 048 kr», «× 2,87 %», «÷ 12 måneder», «= 12 kr denne måneden»), the pointer «Vil du ha mer? Spar mer, eller tjen mer med flere timer eller sommerjobb.» and the BSU-rate line, all from the engine. The pointer and the BSU line are plain sentences, not links. The BSU rate comes from config (`bsu_interest_rate`).
- **Causes:** a transfer carries the system cause `transfer` with `carry_parts=True`: the source's cause parts move in proportion, so savings still trace back to the pengegave choice. The keyword defaults to `False`, which keeps the gift's relabel to its choice. Interest is split over the savings parts by largest remainder (AD-9). Each choice's share adds to its money total, keyed by (class, part): `interest/earned` +1, and `interest/charged` −1 for later.
- **Transactions:** the kernel ledger keeps an open-month `entries` list, one entry per ledger call `{flow_class, part, amount, source, target, cause}`, reset by `open_month`. `cause_link_errors` checks these entries too. The `transfer` direction comes from source and target. Interest entries carry `system:savings_interest`.
- **Hjem row:** «Denne måneden» chips come through the spine's view rows (AD-21): `add_row(row_slot, order, build: vctx → ChipView | None)` with one kernel slot, `hub_month`. Hub chips get their own `HubChipKind` (`interest`), so the result chips stay as they are.
- **Gates (AD-17):** `/penger` sends the player to `/hjem` only under full-screen gates (start screens, a setup step). Under the result and event gates the bank is reachable and transfers work, which matters because event options are paid from the current account. The tabs show only when no full-screen gate is up. The engine refuses a transfer during setup with `wrong_step`.
- **A finished life:** with a `completed` life the bank still shows, and both transfer directions are locked with «Livet er ferdig, så du kan ikke flytte penger.». The `bank` part is null with no playthrough.
- **Navigation:** the tab bar and rail show only Hjem and Penger, never links to unbuilt areas. The hub CTA moves above the tab bar. The accounts tile and the bank in the ≥1100 px pane are deferred (`deferred-work.md`), since the hub has no tiles or pane yet.
- **Transfer UI:**
  - **Direction:** two toggle buttons, Til sparekontoen and Til brukskontoen, with one field «Beløp å flytte», «kr» after it, the hint «Fra 1 kr til X kr» and a «Flytt» button.
  - **Nothing to move:** when `max < min`, a locked button shows instead, with «Du har ingen penger å flytte herfra.».
  - **Client check:** accepts digits only after trimming and removing spaces and U+00A0, so «1 000» is fine and leading zeros are fine.
  - **Saving:** the button reads «Lagrer …». It is locked while offline (the existing pattern).
  - **On success:** the field clears and keeps focus, and the newest transaction row's text and amount are announced.
- **Refusal texts:**
  - `amount_out_of_range` shows the refused view's `range_error`.
  - `amount_not_positive` shows the server `MESSAGES`: «Skriv et beløp over 0 kr.»
  - `amount_not_whole` shows the server `MESSAGES`: «Skriv beløpet i hele kroner, uten øre.»
  - `range_hint` and `range_error` are engine constants in `money/engine/view.py`, filled with `format_kroner`, never library templates.
  - The amount codes skip the global chrome notice, and the field shows them instead.

## Boundaries & Constraints

**Always:**
- Amounts are `int` kroner and rates are `Decimal` from config as quoted strings, with one rule-2 rounding function.
- Every figure and game text shown comes from the engine (U+00A0, U+2212, «kr»), and every balance change goes through `ledger.py`.
- Each new registration updates `kernel_order.txt`.
- New refusal codes go into `REFUSALS`, `ErrorCode`, `MESSAGES`, `openapi.json`, `schema.d.ts` and the spine's error table.
- Frontend UX work loads the `impeccable` skill.

**Never:**
- BSU accounts, costs, spending, or `ledger.pay()` changes (3.2–3.4).
- Tabs or links to `/plan`, `/mobil` or `/jobb`.
- Figures computed in the frontend, or money colour used as text colour.
- A transfer that counts as a choice.
- A `STATE_SCHEMA` bump. The new fields and section all have defaults (kernel.py:637), so a document from before 3.1 loads, and a test proves it.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Transfer to savings | current 1 000, `transfer{source:"current", amount:400}` | current 600, savings +400 with the parts carried; one entry; no choice used | N/A |
| Above source | savings 300, 301 from savings | unchanged | 422 `amount_out_of_range` + view; the field keeps 301 and shows «Velg et beløp fra 1 kr til 300 kr.» |
| Zero / negative | 0 or −5 | unchanged | 422 `amount_not_positive` |
| Not whole | 12.5 or 12.0 | unchanged | 422 `amount_not_whole` |
| Wrong type | `"12"` or `true` | unchanged | 422 `invalid_input`, `state: null` |
| Setup pending | gift not chosen | unchanged | 409 `wrong_step` |
| Stale / ended / replay | old `month`; completed life; same `request_id` | unchanged / unchanged / same answer | 409 `wrong_month` / 409 `game_ended` / replayed |
| Empty source | current 0 | `max` 0 < `min` 1 | the action is locked with its reason; nothing sent |
| Client check | empty, «12,5», «abc» | nothing sent | «Skriv et beløp.» / «Skriv beløpet i hele kroner, uten øre.», `aria-invalid`, focus |
| WE 2 / FR-22 | 10 000 kr, or 3 000 kr, over 12 opens | 10 289 kr / 3 084 kr | N/A |
| Small / no savings | savings 100 / savings 0 | chip «+0 kr rente», no ledger call / no chip | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/registry.py` -- `SLICES`: add `("money", contribute)`.
- `backend/app/features/life/contrib.py` -- the pattern to copy (order constants, `contribute`). `life/engine/gift.py:75` relies on `transfer` relabelling to its choice, so keep that behaviour.
- `backend/app/features/life/engine/effects.py:120` -- `money_possible` checks the current account only, which is why the bank must work under the event gate.
- `backend/app/shared/engine/kernel.py` -- `add_action(model, handler, starts_next_month=)`, `add_month_step(slot, order, run)` (`savings_interest` is in `MONTH_STEPS`; a step must never raise `ActionRefused`), `add_view_part`, `add_state_section`, `order_lines()`, section defaults at :637. There is no row API.
- `backend/app/shared/engine/ledger.py` -- `transfer` (relabels), `FLOW_PARTS`, `_CHOICE_SIGN` (:53, keyed by class), `_booked` (one cause, :182), `SYSTEM_CAUSES` (:59), `open_month`.
- `backend/app/shared/engine/causes.py` -- `cause_link_errors`, `_causes`.
- `backend/app/shared/engine/actions.py:19` -- `ActionModel` is strict.
- `backend/app/shared/engine/{format.py,view.py,refusals.py,content_model.py}` -- `format_kroner`, `render`, `ChipView`, `HubView`, `hub_for`, `view()`, `REFUSALS`, `ConfigFigures`, `TextKind`, `REQUIRED_TEXT_KEYS`.
- `backend/app/shared/api/{errors.py,game.py}` -- `ErrorCode`, `MESSAGES`, the 409/422 descriptions.
- `content/config/{v1,test-v1}/figures.yaml`, `backend/app/shared/tests/engine_fixtures.py` `_VALUES`, `backend/tests/content_fixtures.py` -- each new config figure goes into all of these.
- `backend/tests/{kernel_order.txt,state_schema.json}` -- regenerate with `uv run python -m tests.test_kernel`. `test_boundaries.py:25` lists the slices. `test_layout.py` checks the slice's `engine/ruff.toml`.
- `frontend/src/shared/gates/gateFor.ts` -- the gate order; `completed` falls through to `hub` until 4.4.
- `frontend/src/shared/ui/AppShell/AppShell.tsx` -- `GAME_TABS` (includes unbuilt routes), `AppShell({tabs,current,pane})`.
- `frontend/src/app/(start)/hjem/{page.tsx,Hub.tsx,Hub.module.css,HjemStatus.tsx}` -- «Denne måneden» and the fixed CTA. `page.tsx` renders `AppShell` on the server.
- `frontend/src/shared/api/{game.ts,store.ts,messages.ts,schema.d.ts}` -- `SendOutcome` is a string union, and `game.ts:281` always calls `notice()`. `npm run api:types`.
- `frontend/src/shared/ui/{Sheet,Button,LockedButton,ResultView,Icon}` -- reuse these. The chip styles are in `ResultView/ResultView.module.css`, and there is no (i) icon. The field markup is inline in `features/account/NicknameSheet.tsx` with `AccountForm.module.css`.
- `frontend/e2e/{helpers.ts,event.spec.ts,manual-checks.md}` -- `checkEveryWidth`, the axe helpers, `prepareEvent`.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/shared/engine/rounding.py` (new), `format.py` -- `round_half_up(Decimal) -> int` (`quantize(Decimal(1), ROUND_HALF_UP)`) and `format_percent` («2,87 %»).
- [x] `backend/app/shared/engine/ledger.py`, `causes.py` -- `add_interest(state, amount, *, account)`, `transfer(..., carry_parts=False)`, `_CHOICE_SIGN` by (class, part), the `entries` list, and `SYSTEM_CAUSES += {transfer, savings_interest}`. `cause_link_errors` scans the entries. Tests go in `shared/tests/test_ledger.py`.
- [x] `backend/app/shared/engine/{kernel.py,view.py}` -- `ROW_SLOTS`, `add_row` with its kernel-order lines and duplicate check, `HubView.chips`, `HubChipKind`, and `HubChipView{kind,amount,text,sheet?{title,intro,lines[4],pointer,bsu}}`.
- [x] `backend/app/shared/engine/refusals.py`, `api/errors.py`, `api/game.py` -- the three amount codes.
- [x] `content/config/*/figures.yaml`, `content_model.py`, the fixtures, `content/library/v1/texts/` -- add the figures `savings_interest_rate: "0.0287"` and `bsu_interest_rate: "0.0561"`, each with `rule_set_row` (Savings account interest / BSU interest), source "SSB table 11018, households, Aug 2026", `seen` and `status: settled`. Add texts for the account names, transaction kinds, chip and sheet, with no live figures.
- [x] `backend/app/features/money/` (new: `__init__`, `contrib.py`, `engine/{ruff.toml,section.py,transfer.py,interest.py,view.py}`, `tests/`) -- the `money` section, `TransferAction`, the interest step, the `bank` part (accounts, entries, two directions with `min/max/step` and their formatted strings, `range_hint`, `range_error`, `locked_reason`) and the `hub_month` row.
- [x] `backend/tests/` -- `test_boundaries.py`, the golden files, `openapi.json`, `test_game_api.py` (every matrix row over HTTP), `test_isolation.py` (two players), `test_refusals.py`, a test that a document from before 3.1 loads, and engine tests for WE 2, FR-22 and the cause shares.
- [x] `frontend/src/shared/api/{schema.d.ts,game.ts,store.ts,messages.ts}` -- the store gets `refusal: {code} | null`, set on a refusal and cleared on the next send. Amount codes skip `notice()`. Add the client amount messages.
- [x] `frontend/src/shared/ui/{AmountField,MoneyChip,AccountRow,TransactionRow}/` (new), `Icon` -- the UX-DR44 field; the chip, with a round key for interest and a cobalt (i) that makes it a button only with a sheet; an `info` icon. `ResultView` reuses `MoneyChip`. Each gets a unit test.
- [x] `frontend/src/app/(start)/penger/{page.tsx,BankStatus.tsx,*.module.css,*.test.tsx}` (new), `AppShell.tsx`, `hjem/{page.tsx,Hub.tsx,Hub.module.css,HjemStatus.tsx}` -- the bank, gate-aware tabs (Hjem and Penger), the chips under the sentence, the interest sheet, and the CTA above the tab bar.
- [x] `frontend/e2e/penger.spec.ts` (new), `manual-checks.md` -- a transfer, a refusal, a transfer under the event gate, the chip and sheet after continue, axe and no horizontal scroll at every width; a Story 3.1 manual section.
- [x] `ARCHITECTURE-SPINE.md` (AD-9 entries, `carry_parts` and choice sign; AD-13 422 row; AD-21 `hub_month`), `EXPERIENCE.md` («Quiet month» chips), `epics.md`, `deferred-work.md` (accounts tile and pane) -- record the decisions above.

**Acceptance Criteria:**
- Given a player on the hub, when they open the Penger tab, then `/penger` shows Brukskonto and Sparekonto with engine-formatted amounts, this month's transactions and the transfer.
- Given a successful transfer, when the view returns, then the balances, the hint and the transactions update, and the newest row is announced.
- Given savings above 0, when the player continues, then «Denne måneden» shows the interest chip, and activating it opens a sheet whose last line equals the ledger's `interest/earned` for the month.
- Given any refusal, when the server answers, then the state is unchanged and the field keeps the typed value with the code's text linked.

### Review Findings

Code review of PR #284, 2026-12-07 (blind hunter, edge case hunter, verification gap, acceptance auditor). All five patches applied; each new test fails when its fix or the code it guards is removed.

- [x] [Review][Patch] An amount refusal that arrives after the player has left `/penger` comes back as a stale field error on the next visit [frontend/src/app/(start)/penger/Bank.tsx:103] — `Bank` clears the refusal only on unmount; a transfer still saving when the player taps Hjem resolves afterwards, `attemptAction` calls `setRefusal` (game.ts, the amount branch) and skips `notice()`, so the next visit opens a field marked `aria-invalid` with the old text — the case triage #4 meant to close. Clear it on mount as well.
- [x] [Review][Patch] A non-amount refusal and a slow save on `/penger` have no test [frontend/src/app/(start)/penger/BankStatus.test.tsx] — deleting the `ChromeLine` block or the `stillTrying` label in `Bank.tsx:238-245` leaves every test green; copy HjemStatus's «refused continue shows the server's message» and «Prøver fortsatt … with Prøv igjen» cases.
- [x] [Review][Patch] Focus after moving a whole balance is untested [frontend/src/app/(start)/penger/Bank.tsx:127-129] — no test empties a source, so removing the toggle fallback drops focus to `<body>` unnoticed (NFR-2).
- [x] [Review][Patch] The Enter-key path that announces a field error is untested [frontend/src/app/(start)/penger/Bank.tsx:125] — every client-check test clicks «Flytt», so the `announce` branch for a field that already has focus never runs.
- [x] [Review][Patch] `/hjem`'s setup steps aren't checked to hide the tabs [frontend/src/app/(start)/hjem/HjemStatus.tsx:135] — only the start gate asserts no navigation; changing the check to `gate === "start"` passes every test.
- [x] [Review][Defer] The interest chip sits partly behind the fixed CTA and the tab bar at 390 px before scrolling [frontend/src/app/(start)/hjem/Hub.module.css:9] — deferred: already tracked in #286; the fix is a hub layout choice (padding vs. CTA placement).

Rejected:
- Spec `status: 'done'` before merge (false: `bmad-build` step 5 sets it; sprint-status `review` is the tracker).
- Spec Change Log empty for `HubChipView` and `refusal {code,message}` (the fix edits the spec; both are refinements the spine records).
- Verification commands need `APP_ENV`/`DATABASE_URL` and a sign-up limit (repo-wide convention; the fix edits the spec).
- `parseAmount` says «uten øre» for «-5», «abc», very long numbers (low: the numeric keyboard has no minus, the matrix asks for «uten øre» on «abc», and huge numbers were rejected in build triage #6).
- T-066 «Faste utgifter» for `out/costs`, and the rate figures' source text (text and sources are the group's, approval in #285).
- Range texts, locked reasons and sheet lines are engine constants (by decision: Refusal texts).
- `deferred-work.md` entry lacks a `decision:` line and #280 (low, doc nit).
- The bank's month heading has no year (low: matches the hub's «Hjem, januar»).
- A document from before 3.1 shows an empty list mid-month (low: one month, dev data only).
- Stale line numbers in the Code Map (low; the fix edits the spec).
- A value typed while saving is cleared on success; an old range error after a direction unlocks; the interest sheet keeps an earlier view's calculation (low and rare; each fix adds state or guards).
- No limit on transfers per month, so `entries` grows (low: one month, reset at open; a limit adds public surface).
- `ledger.pay()` was edited despite «Never» (false: it only records the entry the Transactions decision requires; order and refusals unchanged).
- Bank labels («Til sparekontoen», «Flytt», …) are frontend constants (false: the spec's Transfer UI names them as UI chrome).
- Non-amount refusals show as chrome, not at the field (false: Decisions; build triage #9).
- `amount_not_positive` and `amount_not_whole` aren't shown at the field in any test (false: `BankStatus.test.tsx` has an `it.each` for both codes at the field).
- No record that `impeccable` was loaded (maybe-false, low: process evidence, not code).

## Design Notes

The kernel's `entries` list lets later stories' costs and spending show up in the bank without changing the money slice. Carrying cause parts on a transfer keeps FR-39's ending line («pengegaven … vokste til») intact. Relabelling would cut that link at the first transfer.

## Verification

**Commands:**
- `cd backend && uv run pytest -q && uv run ruff check . && uv run lint-imports` -- expected: all pass.
- `cd frontend && npm run lint && npm run stylelint && npm run format:check && npm run typecheck && npm test && npm run api:check && npm run tokens:check` -- expected: all pass.
- `docker compose up -d && cd frontend && npx playwright test penger` -- expected: pass in all three browsers.

## Implementation Notes

- **Before you start (noted 2026-12-07, at planning):** Story 2.7 (PR #270, `story/2.7-trivsel`) is open and overlaps this spec in several files:
  - `view.py` (`ChipKind`, `render_result`)
  - `format.py` (`format_points`)
  - `content_model.py` (text kinds)
  - `Icon.tsx` (a new icon)
  - `ResultView`
  - a `ROUND_HALF_UP` quantize in its wellbeing code

  Rebase this branch on `main` after #270 is merged. Then move 2.7's rounding into `shared/engine/rounding.py` as the one rule-2 function, rather than adding a second one, and reuse its icon and sheet pattern for the (i).

## Spec Change Log

- **2026-12-08, second review of PR #284** (`spec-3-1-pr-284-review-fixes.md`):
  - **Status:** back to `review` (here and in `sprint-status.yaml`) until PR #284 is merged; a follow-up commit sets `done`, as with Story 2.7. Build step 5 had set `done` before the merge.
  - **`pay()` and `receive()` record entries.** «Never: `ledger.pay()` changes» meant no change to the payment order or its refusals, and there is none. The Transactions decision needs one entry per ledger call, so `pay()` and `receive()` now pass `source`/`target` to `_booked`, which appends the entry. Without it, the gift's purchase and an event's payment wouldn't show in the bank.
  - **Interest counts toward a choice's money total.** Interest is booked under a system cause, but each choice's share of it (by the savings parts, largest remainder) adds to that choice's total as `interest/earned` (AD-9 «Totals», updated in the spine). A saved gift's interest therefore counts for the gift's choice (FR-39, FR-42).
  - **Interest record:** `money.interest` also keeps the `rate` the step used (`InterestRecord.rate: Decimal | None = None`); the sheet's rate line reads it, and the config's for a record written before. A rate changed in config mid-month can't make the lines disagree.
  - **Sheet's last line:** «= 12 kr denne måneden» only when balance × rate / 12 is whole kroner, else «≈ 12 kr denne måneden» (the decision's example, 5 048 kr, is 12,07 kr, so it reads «≈»). EXPERIENCE «Info button» (UX-DR16) says so.
  - **Setup lock:** before the gift is done, both directions are locked with «Du kan flytte penger når oppstarten er ferdig.», matching the engine's `wrong_step` (build triage #7 had rejected this because `/penger` redirects then; the view no longer offers an open direction the engine refuses).
  - **Types:** the action's `source` is `TransferSource = Literal["current", "savings"]`, so `bsu` stays `422 invalid_input` after Story 3.2 adds it to `Account`. `add_interest` takes `cause` explicitly (3.2 passes `bsu_interest`).
  - **Missing entry text:** `_entry_view` falls back to the engine's generic text by key («Penger inn», «Penger ut», «Rente», «Flyttet») when a pinned library lacks `entry.<kind>`, so `GET /api/game` never fails on it.
  - **Rows:** `ROW_SLOTS` is `{slot: row model}`; `build()` checks each row's declared return type once, and `view()` builds every slot through `Kernel.build_rows` (spine AD-21).
  - **Frontend:** the toggles and the field are read-only while saving; the field clears on success only if it still holds the sent text; the newest row is announced only when it is this move, else «Pengene er flyttet.»; an amount refusal with no bank on screen is a chrome notice; a refused bank that differs from the shown one also shows `OTHER_DEVICE_MESSAGE`; `parseAmount` refuses amounts above `Number.MAX_SAFE_INTEGER` with «Beløpet er for stort.» (build triage #6 had rejected this); the interest sheet keeps the chip kind and reads its lines from the current view.
  - **Documents from before 3.1:** such a document has no `entries`, so the open month's transaction list is empty until the next month opens. This is accepted: one month, and only on documents made before this PR (the I/O matrix's pre-3.1 row covers the load, not the list).

## Review Triage Log

Review iteration 1 (blind hunter, edge case hunter, verification gap), 2026-12-07.

| # | Finding | Verdict | Evidence | Route |
|---|---------|---------|----------|-------|
| 1 | `add_row`'s unknown-slot and duplicate-order refusals have no test (VG, BH) | medium | A search for `add_row`/`ROW_SLOTS`/`view-row slot` in the tests finds only the golden listing, which holds one row; removing either check in `build()` leaves the suite green, so a later story's clashing or misspelled row would ship silently. | patch |
| 2 | The bank's `out` entry view (key, sign, «−… kr») isn't asserted (VG) | low | `test_money_engine.py` and `test_game_api.py` check only `move` and `in` rows; the e2e saves the whole gift. Real `out` entries already exist (gift purchases, paid events). | patch |
| 3 | `MONEY_ENTRY_KINDS` is a hand copy of `FLOW_PARTS` with no test tying them (BH) | medium | No test references `MONEY_ENTRY_KINDS`; a part added to `FLOW_PARTS` without its `entry.*` text makes `library.text()` raise in `build_bank`, and `view()` builds every part, so GET /api/game fails. | patch |
| 4 | An amount refusal stays in the store and shows again after leaving and returning to `/penger` (VG, EC, BH) | medium | `refusal` is cleared only by `sendAction` and `dismissRefusal`; `Bank` remounts with an empty field and reads the old refusal as its error with `aria-invalid`. | patch |
| 5 | `setRefusal` runs before the playthrough check, so an amount refusal from another playthrough shows at the field and in chrome (EC) | low | `game.ts` `attemptAction` sets the refusal unconditionally, then calls `notice()` when the playthrough differs; `Bank` reads any amount refusal. Rare, but the fix is moving one call. | patch |
| 6 | `parseAmount` has no upper bound: 22+ digits serialise as `1e+21` or `null` (EC, BH) | low | True for absurd inputs only (above 2^53 the server would refuse out of range anyway); the fix adds a guard and a message. «-5»/«abc» → «uten øre» is the matrix's own expectation. | reject |
| 7 | The `bank` part shows an open direction during setup, when the transfer is refused `wrong_step` (EC) | false | `/penger` redirects to `/hjem` under the setup gate (`FULL_SCREEN_GATES`), so no UI shows that direction; the engine still refuses with `wrong_step`. | reject |
| 8 | `Bank` crashes when `bank.directions` is empty (EC) | false | `build_bank` always returns both directions (`for source in TARGETS`). | reject |
| 9 | A non-amount refusal doesn't show at the field, against the AC «any refusal» (EC) | false | Intent Decisions: only the amount codes skip the chrome notice and show at the field; a finished life locks both directions by decision. The typed value is kept (no `setValue` on refusal). | reject |
| 10 | Moving the whole balance sends focus to the direction toggle, not the field (EC) | low | The field is removed by design when `max < min` (Decisions «Nothing to move»), so it can't keep focus; the toggle is the nearest control. | reject |
| 11 | `add_interest` hard-codes `system:savings_interest` for any account (BH) | false | No current caller passes another account; the signature is the spec's (`add_interest(state, amount, *, account)`). BSU interest is Story 3.2's to extend. | reject |
| 12 | Locked reasons and sheet lines are Norwegian constants in engine code, not library texts (BH) | low | They render correctly from the engine (AD-13); the spec puts range texts in the engine and lists only account names, kinds, chip and sheet as library texts. Moving them adds content surface. | reject |
| 13 | The hub CTA's `bottom: calc(57px …)` hard-codes the tab bar height (BH) | low | Browser zoom scales px with the tab bar, so the offset holds; only text-only zoom could grow the tab. The fix adds a shared custom property. | reject |
| 14 | Tabs render only on the client, so the layout shifts from plain to app on load (BH) | low | One shift per load; the gate, and so whether tabs show, is unknown until GET /api/game answers. Before 3.1 `/hjem` had no tabs at all. | reject |
| 15 | The pengegave shows in the bank as a generic «Penger inn» (BH) | false | The label is correct for `in/other`; neither the spec nor DESIGN «Transaction row» asks for cause-named rows, and the FR-39 trace lives in the balance parts (`carry_parts`), which is intact. | reject |
| 16 | Moving the rounding changed −2.5 from −2 to −3 (BH) | false | No caller can reach a negative half: `free_time`'s exact value has denominator 13 and is clamped, scores and averages are ≥ 0; `ROUND_HALF_UP` on `Decimal` was already away from zero. | reject |
| 17 | Spec says `in-review` while sprint-status says `in-progress`; logs empty; `amount_out_of_range` message unasserted in `test_refusals` (BH) | false | The workflow syncs sprint-status at presentation and fills these logs now; the out-of-range message never shows in the UI (the field shows `range_error`), so the missing assertion is negligible. | reject |
