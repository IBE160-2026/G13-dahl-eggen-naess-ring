---
title: 'Story 3.3: Pay my costs and choose how much I spend'
type: 'feature'
created: '2026-12-10'
baseline_commit: '50191364f4cd9c1be11c02daa26b83fe3de467bc'
status: 'in-review'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-3-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-3-2-save-in-a-bsu.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** Nothing charges a cost. From the 18th birthday the player should pay mobile and transport, the monthly costs that event options start (stored since Story 2.5, #338) are never charged, and there is no spending level, so the game can't teach what everyday life costs (FR-23, FR-45, NFR-4, NFR-7; rules 1, 12, 14, 16, worked example 15; AD-6, AD-9, AD-13, AD-16, AD-21; UX-DR23, UX-DR29).

**Approach:** `money` charges the fixed costs (mobile, and the transport ticket while `owns_moped` is false) from age 18, the everyday costs that options started, and the month's spending at the open phase's slots, through a new FR-45 «always charged» row in `ledger.pay()` that may take the current account below 0. The bank gets the spending level («Hvor mye bruker du i måneden?») and a list of running everyday costs with «Stopp». Hjem gets the month summary «Hva gikk pengene til?». Spending's social-life effect goes through rule 12's existing spending input.

**Decisions:**
- **Age 18:** config `own_bills_age: 18`. Bills are charged in game month M when `selection.age_in_months(M) >= own_bills_age × 12` (month 37 on, rule 11). The «young» example texts are used below that age, the «adult» ones from it.
- **Fixed costs** (`fixed_costs` slot, money order 10): mobile `cost_mobile: 299` under `system:mobile`, then, when the fact `owns_moped` is false, the ticket `cost_transport_ticket: 238` under `system:transport`. Both `out/costs`, row `always`. Moped insurance and fuel are Story 8.3's (`belongings`, order 20). `money.bills = {month, amount}` records what the step charged; fact `own_bills` (int) is that amount when `month` is the open month, else 0.
- **Everyday costs** (`everyday_costs` slot, money order 10): `life` provides the fact `everyday_costs`, a tuple of kernel `EverydayCost{id, amount, card_payable, binding_months, from_month, stopped_month}` (`id` is the starting choice's cause, `choice:<seq>`, unique since an option has at most one `monthly_cost`). Month M charges each cost with `from_month ≤ M` and (`stopped_month` is None or `M ≤ stopped_month`) under its `id` as cause, `out/costs`, row `always`, in list order. `card_payable` stays stored for Epic 7.
- **#338, costs stored before this story:** a cost whose `from_month` has passed is charged from the first month that opens with this code. Missed months are never charged back. Its binding still counts from `from_month`. Choices with `monthly_cost` stay in the draw.
- **Stop (life action `stop_cost{cost}`, `starts_next_month=True`):** refusal order `wrong_step` (setup open) → `cost_not_running` (409: no running cost with that id, or already stopped) → `cost_bound` (409: binding left). The cost may be stopped in month M when `M ≥ from_month + binding_months − 1`. It sets `stopped_month = M`, so M's charge stays and none follows. `RecurringCost` gets `stopped_month: int | None = None`. The `fixed_costs` fact sums the costs that aren't stopped.
- **Spending level (money action `set_spending_level{level}`, `starts_next_month=True`, level `low|normal|high`):** refusal `wrong_step` while setup is open. `money.spending = {level = "normal", chosen = None}`. Choosing a level other than `level` sets `chosen`, and choosing `level` again clears it. At the spending step, `chosen` (if set) becomes `level` and is cleared first. Fact `spending_level` is `level`.
- **Spending step** (`everyday_costs` slot, money order 20, after the costs): amount = `round_half_up(spending_shares[level] × wage_after_tax)`, capped at `max(current account, 0)` at that point. Above 0 it is `pay(out/spending, system:spending)`, row `current`. `money.spent = {month, level, amount}` (amount 0 included). Fact `spending_this_month` is the level when `spent.month` is the open month and its amount > 0, else None. The fact `wage_after_tax` (int, 0) is declared with no provider until Epic 6. Tests register a stub provider. Config `spending_shares: {low: "0.60", normal: "0.75", high: "0.95"}`, each validated in [0, 1].
- **Wellbeing:** rule 12's spending row is fed through `MonthInputs.spending = facts["spending_this_month"]` and `debt_interest = ledger.interest_charged_this_month(state)` (any `interest/charged` entry in the open month) in `wellbeing.month_figures`. So the hub's figures and the continue step use the same inputs. `wellbeing.add()` is not called: the spine keeps it for choice causes, and a spending level isn't a choice (AD-9). The story's «calls `wellbeing.add()`» line is updated.
- **Ledger, row `always`:** `pay(…, row: PayRow = "current")`, `PayRow = Literal["current", "always"]`. `current` keeps today's behaviour (raises above the current account). `always` takes what positive parts there are and lets the balance go below 0. Story 3.4 adds savings cover in front. New invariant: a balance's parts sum to `max(amount, 0)`, so a negative balance has none. Money added to a negative balance (`receive`, `transfer` with or without `carry_parts`) first fills the deficit, and only the rest is added as parts, split over the incoming shares by largest remainder. New `SYSTEM_CAUSES`: `mobile`, `transport`, `spending`.
- **Bank view:** `bank.spending = {levels: [{level, name, amount, amount_text, examples, current, chosen}], applies_from: str | None («Gjelder fra mars»), note: str | None, locked_reason: str | None}`. `amount` is that level's spending this month's wage would give. `note` is «Du har ingen lønn ennå, så du bruker ingenting.» when `wage_after_tax` is 0. It is locked like «Flytt» (life over, setup). `bank.everyday_costs` lists the running costs that aren't stopped: `{id, title, amount, amount_text, stop_locked_reason}`. `title` is the starting event's title (choice record → library event). `stop_locked_reason` is «Bindingstiden varer ut <måned>.», where the month is `from_month + binding_months − 1`, the first month it can be stopped (`format_month` with the open month), or the turn lock. Bank entries: `out/costs` under `system:mobile` is kind `cost_mobile`, under `system:transport` it is `cost_transport`, and any other is `out_costs`.
- **Month summary:** a kernel row slot `hub_summary` with the row model `MonthSummaryRow{id, title, amount: int | None, amount_text: str | None, meta: str | None}`, shown as `hub.month_summary`. `money` adds three rows. `money.spending` (order 10, when this month's spending > 0): the text «Hverdagsforbruk», minus the amount, and meta from the example text for the level and age. `money.costs` (order 20, when the open month's `out/costs` entries sum above 0): «Faste utgifter», minus their sum, and meta from the entries' names joined by «, » (mobile, ticket, event titles). `money.bills` (order 30, only in the month the player turns `own_bills_age`): the bills text, no amount. The frontend shows «Hva gikk pengene til?» closed under the chips only when the list isn't empty.
- **Texts:** T-190–T-209 are reserved for 3.3 on #294. Used: T-190 `entry.cost_mobile` («Mobilabonnement»), T-191 `entry.cost_transport` («Månedskort»), T-201 `summary.bills` («Fra nå betaler du mobilen og månedskortet selv. Før betalte foreldrene dine dem.»), T-192–T-194 `spending.level.{low,normal,high}`, T-195–T-200 `spending.examples.{low,normal,high}.{young,adult}` (all `money`), T-202–T-204 `system.{mobile,transport,spending}` and T-205–T-207 `share.{mobile,transport,spending}` (`explain`, F10). None has placeholders. They are drafts the group may polish. The examples never name an activity kind (no cinema, concert, bowling, festival, gym).
- **Deferred, a deviation:** option effects that *change* or *stop* a cost, and options that change spending, are not built. No v1 event uses one, and there is no design yet for how an option names the cost it stops. The epics' 3.3 text, the PRD's FR-23 (a dated note) and `deferred-work.md` record this. Starting a cost, and stopping it from the bank, are built.
- **#276:** T-029 and T-032 stay. Story 6.3 removes them when wage chips exist, not 3.3.
- **Interim until 3.4:** with no savings cover yet, an `always` charge can leave the current account below 0 while savings hold money. Seed targets and ranges that assumed a balance ≥ 0 after month 36, or after a cost option, are updated with that reason.

## Boundaries & Constraints

**Always:**
- Amounts are `int` kroner. Shares and costs come from config, and the one rule 2 function rounds. Every balance change goes through `ledger.py`.
- Every figure and game text comes from the engine. Chrome sentences («Gjelder fra …», the no-wage note, the binding reason) are engine constants, like 3.1's locked reasons.
- `money` never imports `life`. It reads costs only through the `everyday_costs` fact and writes only its own section.
- Each registration updates `kernel_order.txt`. Each new refusal code goes into `REFUSALS`, `ErrorCode`, `MESSAGES`, `openapi.json`, `schema.d.ts`, `messages.ts` and the spine's error table. Each new figure goes into both configs and both fixture files. Each new text goes into both libraries and the engine fixtures.
- Every new field defaults, so a document from before 3.3 loads, and a test proves it.
- Frontend UX work loads the `impeccable` skill.

**Never:**
- Savings cover (3.4), the card (Epic 7), moped costs (8.3), wages or tax (Epic 6), the FR-40 disclosure D23 (9.3), upcoming costs (9.4) or a `STATE_SCHEMA` bump.
- A spending change or a cost stop counting as a choice.
- Charging a cost for a month that has already passed.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Before 18 (WE 15) | no job, 10 000 in savings, current 0, months 2–36 | no fixed cost, no spending; current never below 0 | N/A |
| Turning 18 | month 36 → continue | month 37 charges 299 `system:mobile` and 238 `system:transport`; the summary shows the costs row and the bills line | N/A |
| Below 0 | month 37, current 100 | current −437; parts empty | N/A (charged anyway) |
| Moped | `owns_moped` stub true, month 37 | mobile only | N/A |
| Cost started | E-001 option 0 in month 5 | 139 charged from month 6 under `choice:<seq>` | N/A |
| #338 old cost | cost with `from_month` 3, state at month 10, continue | month 11 charges it once; months 3–10 not charged | N/A |
| Stop free cost | running cost, no binding, month 8 | `stopped_month` 8; month 9 charges nothing | N/A |
| Stop bound cost | binding 12, from 6, month 16 / month 17 | refused / stopped | 409 `cost_bound` |
| Stop unknown or twice | `cost` not running | unchanged | 409 `cost_not_running` |
| Stop null or omitted | `cost` null or missing | unchanged | 422 `invalid_input` (each tested) |
| Default level | new life, wage stub 10 000 | normal: 7 500 spent | N/A |
| Level change | `high` in month M, wage 10 000 | M unchanged; M+1 spends 9 500 | N/A |
| Change back | `high` then `normal` in M | `chosen` None | N/A |
| Spending cap | wage 10 000, normal, current 3 000 after costs | 3 000 spent, current 0, savings untouched | N/A |
| No wage | wage 0 | no spending call, no social change | N/A |
| Social | low / high spending month; high with an `interest/charged` entry | social −2 / +2 / 0 | N/A |
| Bad level | `level` "lots", null, omitted | unchanged | 422 `invalid_input` |
| Setup | either action before the gift | unchanged | 409 `wrong_step` |
| Negative then income | current −437, receive 1 000 | current 563, all of it the receiver's part | N/A |

</intent-contract>

## Code Map

- `backend/app/shared/engine/ledger.py` -- `pay` (:349) gets `row`. `_added` (:228) and `_added_parts` (:256) fill a deficit first. `_shares` (:235) checks against `max(amount, 0)`. `SYSTEM_CAUSES` (:98) gets 3 names. New helper `interest_charged_this_month(state)`. Update the module docstring. Tests: `shared/tests/test_ledger.py`.
- `backend/app/shared/engine/causes.py` -- parts of a negative balance are empty, so nothing changes here. Confirm it with a test.
- `backend/app/shared/engine/facts.py` -- declare `spending_level` (`"normal"`), `spending_this_month` (None), `own_bills` (0), `wage_after_tax` (0) and `everyday_costs` (`()`). Put the `EverydayCost` model in a kernel module (for example `shared/engine/costs.py`), so `life` and `money` both import it from `shared`.
- `backend/app/shared/engine/wellbeing.py:250-262` -- `month_figures` builds `MonthInputs(spending=…, debt_interest=…)`. Rule 12 already has both rows (:181-196). Update the docstring (:20-24).
- `backend/app/shared/engine/view.py` -- add `HUB_SUMMARY = "hub_summary"` and `MonthSummaryRow` next to `HUB_MONTH`/`HubChipView` (:156, :174). `HubView` (:255) gets `month_summary`, filled like `chips` (:627).
- `backend/app/shared/engine/kernel.py:127` -- `ROW_SLOTS` gets `HUB_SUMMARY: MonthSummaryRow`.
- `backend/app/shared/engine/selection.py:146` -- `age_in_months`, the age to reuse.
- `backend/app/shared/engine/{refusals.py,content_model.py}` -- `REFUSALS` gets the 2 codes. `ConfigFigures` gets the 4 figures. `MONEY_ENTRY_KINDS` (:957) gets `cost_mobile` and `cost_transport`. `REQUIRED_TEXT_KEYS["money"]` (:1092) gets the level and example keys and `summary.bills`. The explain keys follow `SYSTEM_CAUSES` on their own.
- `backend/app/features/life/engine/{section.py,effects.py,facts.py}`, `contrib.py` -- `RecurringCost.stopped_month`, the `stop_cost` action (new `engine/costs.py`), the `everyday_costs` provider, and `provide_fixed_costs` summing running costs only. `life/engine/view.py:313`: the event's «fact.fixed» becomes `fixed_costs + own_bills`.
- `backend/app/features/money/engine/` -- `section.py` (add `SpendingRecord`, `SpentRecord`, `BillsRecord`). New `costs.py` (the fixed-cost and everyday-cost steps and the `own_bills` fact) and `spending.py` (the action, the step, two facts). `view.py`: `entry_kind` (:215), `build_bank` (:395), and the three summary rows. `interest.py` shows the pattern for a step.
- `backend/app/features/money/contrib.py` -- the pattern. Add the steps `fixed_costs` 10, `everyday_costs` 10 and 20, the action, the 3 facts (`spending_level` 53, `spending_this_month` 54, `own_bills` 55) and the 3 `hub_summary` rows.
- `backend/app/shared/api/{errors.py,game.py}`, `backend/tests/{test_refusals.py,test_game_api.py,test_isolation.py,kernel_order.txt,state_schema.json,openapi.json}` -- regenerate the golden files with `uv run python -m tests.test_kernel`.
- `backend/app/features/life/seeds.py:205-256` -- the `ci-siste`/`ci-ferdig` balance targets and the examiner ranges change with costs (see Interim). `frontend/src/shared/test/fixtures/views/*.json` are regenerated (`test_seed.py`).
- `content/config/{v1,test-v1}/figures.yaml`, `backend/app/shared/tests/engine_fixtures.py` (`_VALUES`, `MONEY_TEXTS`, the explain texts), `backend/tests/content_fixtures.py` -- the figures and texts.
- `content/library/{v1,test-v1}/texts/T-190.yaml`…`T-207.yaml` -- the 18 texts.
- `frontend/src/app/(start)/hjem/{Hub.tsx,Hub.module.css}` -- the closed «Hva gikk pengene til?» under the chips (DESIGN «Month summary», the bank's expandable-row style).
- `frontend/src/app/(start)/penger/{Bank.tsx,Bank.module.css,BankStatus.test.tsx}` -- the spending radio cards (`shared/ui/OptionRadio`) and the everyday costs with «Stopp».
- `frontend/src/shared/api/{game.ts,messages.ts,schema.d.ts}`, `frontend/src/shared/test/fixtures/envelopes.ts` -- the actions, the 2 messages, `npm run api:types`, and fixture helpers.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/shared/engine/{ledger.py,facts.py,costs.py,wellbeing.py,view.py,kernel.py,refusals.py,content_model.py}` -- the row `always`, the negative-balance rule, causes, facts, the `hub_summary` slot, codes, figures and text keys. Tests in `shared/tests/` cover a charge below 0, income into a negative balance (both `receive` and `carry_parts`), and that `current` still raises.
- [x] `content/config/*/figures.yaml`, the fixtures, `content/library/*/texts/` -- figures and the 18 texts.
- [x] `backend/app/features/life/**` -- the stop action, `stopped_month`, the facts and «fact.fixed». Tests in `life/tests/`.
- [x] `backend/app/features/money/**` -- the section, steps, action, facts, bank view and summary rows. Tests in `money/tests/` cover every matrix row, using a stub `wage_after_tax` and stub `owns_moped` on a test kernel.
- [x] `backend/tests/` -- golden files, `openapi.json`, HTTP tests for both actions and each refusal (null and omitted apart), isolation, a load test of a document from before 3.3 with a stored cost (#338), and a run of WE 15 from month 1 to 37 on the real kernel.
- [x] `backend/app/features/life/seeds.py`, `frontend/src/shared/test/fixtures/views/` -- update the targets and ranges, and regenerate the fixtures.
- [x] `frontend/src/shared/api/*`, `hjem/*`, `penger/*` -- the summary, the spending cards and the stop list, with Vitest tests.
- [x] `ARCHITECTURE-SPINE.md` (AD-9 the row `always`, negative-balance parts and the 3 causes; AD-13 error rows; AD-16 the 5 facts; AD-21 `hub_summary`, the 2 actions and the steps; the kernel row on spending through rule 12), `EXPERIENCE.md` (the month summary's costs row and bills line, the hidden empty summary, the stop list in the bank), `prd.md` FR-23 (dated note: option change/stop deferred), `epics.md` (3.3 «Built» note: the deviations and the `wellbeing.add` line), `deferred-work.md` (option change/stop, spending-changing effects) -- record the decisions above.
- [x] `.docs/implementation-artifacts/sprint-status.yaml` -- `3-3-pay-my-costs-and-choose-how-much-i-spend: review`.

**Acceptance Criteria:**
- Given month 37 opens, when the player opens Hjem, then «Hva gikk pengene til?» is closed. Opened, it lists «Faste utgifter» with −537 kr and the names «Mobilabonnement, Månedskort», and the bills line.
- Given a wage stub and the level «Mye» chosen in month M, when `/penger` is shown in M, then «Vanlig» is marked as the current level and «Mye» shows «Gjelder fra <M+1>». When M+1 opens, the summary shows the spending row with the level's examples.
- Given a running everyday cost with binding left, when `/penger` is shown, then its «Stopp» is locked with the binding reason. Without binding, a tap stops it, and it leaves the list.
- Given any month of the WE 15 run and the seeded runs, when each month closes, then AD-9's totals invariant still holds with negative balances.

## Spec Change Log

- 2026-12-10, month 60 (FR-49): a spending level and a cost stop land next month, which never comes after month 60, so in the last month the bank locks the spending cards and every «Stopp» with one engine constant, «Siste måned. Endringer her gjelder fra neste måned, så de får ingen virkning.», and shows no «Gjelder fra …». A finished life or the setup still wins with its own reason. avgjort uten menneske 2026-12-10
- 2026-12-10, a cost isn't running before its `from_month`: `stoppable_in` also requires `from_month ≤ month`, so `stop_cost` in the pick month is `cost_not_running`, and the bank lists only costs with `from_month ≤` the open month that aren't stopped. A cost with no binding is thus charged at least once, the month after the choice, as the epics say. The `cost_not_running` message is now «Denne utgiften er stoppet eller finnes ikke.», since it also answers an id that never existed. avgjort uten menneske 2026-12-10

- 2026-12-10, text keys: the content model allows at most two key segments (`TextItem.key`), so the spending keys are `spending.{low,normal,high}` (T-192–T-194) and `examples.{level}_{young|adult}` (T-195–T-200), not `spending.level.*` and `spending.examples.*.*`. Same texts, same IDs.
- 2026-12-10, transfer and BSU range: with costs the current account can be below 0, and the transfer's and the BSU deposit's `max` would turn negative in the range hint. Both are clamped at 0 (`transfer_max`, `deposit_max`), so the direction is locked with the empty-source reason, as at 0.
- 2026-12-10, seeds (Interim until 3.4): `ci-siste` and `ci-ferdig` now end at −65 596 kr on the current account (bills from month 37, the event options' costs, no savings cover yet). The examiner users `midt-i-livet` and `siste-maned` get an open balance range and `savings ≥ 0` instead of a balance ≥ 0, with a comment that 3.4 tightens them.
- 2026-12-10, `openapi.json` lives at the repo root, not in `backend/tests/` as the Code Map says; it was regenerated there and `schema.d.ts` with `npm run api:types`.
- 2026-12-10, API tests: the test content has no option with a `monthly_cost`, so `test_game_api.py` stores a running cost in `life.costs` directly (`_store_cost`) to test `stop_cost` over HTTP; the real-kernel run in `tests/test_costs.py` starts one from E-001 in the v1 content.
- 2026-12-10, finished-life lock: the spending cards and every «Stopp» reuse the bank's existing finished-life and setup reasons, as the spec says («locked like «Flytt»»). The finished-life text says «flytte penger»; the group may want a broader wording.

- 2026-12-10, frontend: the `impeccable` skill named under Boundaries is not installed in this repo or for the user (only the BMad skills and `sesjonslogg`), so the frontend was built from DESIGN.md and EXPERIENCE.md directly. The month summary is its own component (`hjem/MonthSummary.tsx`), styled as the bank's expandable row; the spending cards and the cost list are `penger/Spending.tsx` and `penger/EverydayCosts.tsx`, placed after the transfer. The cost list's heading «Utgifter hver måned» and the stop announcement «<tittel> er stoppet.» are frontend chrome (AD-13). Refusals of `stop_cost` show the server's message in the chrome line, as other non-amount refusals do, so `messages.ts` needs no per-code text.

## Review Triage Log

## Design Notes

A negative balance with no parts keeps every existing helper valid. `_taken` refuses to take from it, `add_interest` refuses it, and the next income fills the deficit before any cause gets a part. That is FR-45's «paid first by the next income», and it gives Story 3.4 a clean base for its savings cover.

The cost id is the choice's cause key. The bank, the stop action and «Hvorfor?» all name a cost the same way, and no new id counter is needed.

## Verification

**Run 2026-12-10:** backend `uv run pytest -q -n 8 tests app --ignore=tests/test_playtest_export.py` against a scratch Postgres database (`lifemode_s33` on the local `lifemode-db-1` container, port 55432; created for this run and dropped after) → 1837 passed; `ruff check`, `ruff format --check` and `lint-imports` pass. The view fixtures were dumped from that scratch database. Frontend: `typecheck`, `lint`, `prettier --check`, `vitest` on `hjem`, `penger`, `shared` and `features` (all pass) and `api:check` (in sync).

**Commands:**
- `cd backend && uv run pytest -q app/shared app/features/money app/features/life tests/test_kernel.py tests/test_refusals.py tests/test_content_check.py tests/test_content_loader.py tests/test_openapi.py tests/test_explain.py && uv run ruff check . && uv run ruff format --check . && uv run lint-imports` -- expected: all pass. Tests that need Postgres (`test_game_api`, `test_seed`, `test_isolation`, …) run in CI if no local database is reachable.
- View fixtures: regenerate them with `uv run python -m app.cli clear-game-data && … seed && … dump-view-fixtures` only against a scratch database made for this story (for example `lifemode_s33` on a Postgres already running at `127.0.0.1`, created and dropped by this run), never against a dev database `lifemode`. If no Postgres is reachable, leave `test_seed` to CI and say so in the result.
- `cd frontend && npm run typecheck && npm run lint && npx vitest run src/app/\(start\)/hjem src/app/\(start\)/penger src/shared/api && npm run api:check` -- expected: all pass.
