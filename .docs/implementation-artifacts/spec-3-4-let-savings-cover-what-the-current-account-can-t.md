---
title: "Story 3.4: Let savings cover what the current account can't"
type: 'feature'
created: '2026-12-10'
baseline_commit: '2046c27b26045f76d9a6ed8744f7380ca200db30'
status: 'in-progress'
baseline_revision: '2046c27b26045f76d9a6ed8744f7380ca200db30'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-3-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-3-3-pay-my-costs-and-choose-how-much-i-spend.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** Since Story 3.3 the bills from month 37 and the everyday costs take the current account below 0 while savings still hold money, and an event option is pickable only if the current account alone covers it, so from month 37 every option that costs money locks. FR-45 says savings cover what the current account can't, and the money a choice can use is the current account plus savings (FR-45, FR-23, NFR-7; rules 5, 16; AD-6, AD-9, AD-13, AD-21; UX-DR29; #123).

**Approach:** `ledger.pay()` gets FR-45's payment order: before a payment that would take the current account below 0, an automatic transfer from savings covers the rest as far as savings reach (row `always`, costs), or covers it whole (new row `choice`, event options). One ledger function says what a choice can use and what it lacks, and both the option's lock and «Mangler … kr» and the refusal read it. Hjem's «Hva gikk pengene til?» shows the month's automatic transfers.

**Decisions:**
- **Rows:** `PayRow = Literal["current", "choice", "always"]`, default `current`. `current` (spending) takes money only from the current account and raises above it, as before. `choice` (event options and the gift's purchase; open options and activities later) covers from savings, then pays, and raises when current + savings (counted ≥ 0) can't cover it. `always` (fixed and everyday costs; tax, instalments and unexpected expenses later) covers from savings as far as they reach, then charges, even below 0. BSU never pays. The card (Epic 7) and the card bill row come later.
- **Cover:** when `amount > current`, `cover = min(savings, amount − current)`. With a negative current account (a document from 3.3's interim) this also fills the deficit, so after any covered payment the current account is below 0 only when savings are 0. The cover is one `transfer(savings → current, carry_parts=True, cause=system:savings_cover, internal/transfer)`, booked right before its payment's entry. A choice's money total doesn't change (internal).
- **One function (#123):** `ledger.money_for_choices(state) = max(current + savings, 0)` and `ledger.missing_for_choice(state, cost) = max(cost − money_for_choices(state), 0)`. `life`'s `money_possible` is `missing_for_choice(...) == 0`; the event view's «Mangler» uses `missing_for_choice` too. The card joins `money_for_choices` in Epic 7.
- **Invariant:** `pay()` raises `LedgerError` if a covered row (`choice`, `always`) leaves the current account below 0 while savings are above 0, so every payment of every run is checked. Tests also assert it after each step of the WE 15 run, the option-cost run, and a pure replay of every seed scenario.
- **Bank:** a cover entry is kind `savings_cover` («Flyttet fra sparekontoen»), key `move`, so the frontend never takes it for the player's own «Til brukskonto» move.
- **Month summary:** one `hub_summary` row `money.cover` (money order 25, between the costs and the bills line), shown when the open month has cover entries: title `entry.savings_cover`, the sum of the month's covers unsigned («2 500 kr», a move), meta `summary.cover` («Brukskontoen hadde ikke nok.»), EXPERIENCE «Automatic transfer». One row with the month's total, not one row per transfer: a row-slot builder returns one row, and the costs row sums the same way. `MonthSummaryRow` gets `key: Literal["out", "move"] = "out"`; the cover row is `move`, so Hjem marks it like the bank's moves (muted), not as money out.
- **Texts (T-210–T-219 reserved on #294):** T-210 `explain/system.savings_cover`, T-211 `explain/share.savings_cover`, T-212 `money/entry.savings_cover`, T-213 `money/summary.cover`. T-202 and T-203 (`system.mobile`, `system.transport`) are reworded: the bill is taken each month, and savings cover what the current account lacks. No placeholders. Drafts the group may polish. T-214–T-219 stay unused.
- **Seeds:** with cover, the CI users' current account stays ≥ 0 while savings last. `CI_LAST_BALANCE` and the examiner ranges are recomputed from a run; an examiner user whose savings run out may end below 0, so its range becomes `balance ≥ 0` only where the run shows it holds, else stays open with the reason. The CI user `ci-hendelse`'s E-004 repair is no longer locked (9 569 kr in savings), so the Vitest test that read «Mangler» from that fixture builds a locked option itself, and `e2e/event.spec.ts` asserts the repair is pickable (no «Mangler») instead.

## Boundaries & Constraints

**Always:**
- Every balance change goes through `ledger.py`. Amounts are `int` kroner.
- Every text and figure comes from the engine (AD-13). New texts go into both libraries and the engine fixtures; `SYSTEM_CAUSES` gets `savings_cover` with both explain keys.
- Each registration updates `kernel_order.txt`; schema changes regenerate `openapi.json`, `schema.d.ts` and the view fixtures.
- A document from before 3.4 loads (no new state field).

**Never:**
- The card, the card bill row, loans, unexpected expenses (3.5), activities or open options (Epic 6), or a `STATE_SCHEMA` bump.
- Spending drawing on savings or taking the current account below 0.
- The BSU paying for anything.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Cost, enough on current | current 1 000, savings 5 000, cost 537 | current 463, no cover entry | N/A |
| Cost, cover part | current 100, savings 5 000, cost 537 | cover 437 (`internal/transfer`, savings→current, `system:savings_cover`), then pay; current 0, savings 4 563 | N/A |
| Cost, savings short | current 0, savings 200, cost 537 | cover 200, current −337, savings 0 | N/A (charged anyway) |
| Cost, no money | current 0, savings 0, cost 537 | no cover, current −537 | N/A |
| Interim document | current −500, savings 10 000, cost 300 | cover 800, current 0, savings 9 200 | N/A |
| Option covered | current 0, savings 9 569, E-004 repair 2 500 | pickable; cover 2 500, pay; current 0, savings 7 069; result lines show both accounts | N/A |
| Option short | current 0, savings 1 000, cost 2 500 | locked, «Mangler 1 500 kr» | 422 `invalid_option` |
| Option, negative current | current −300, savings 0, cost 100 | locked, «Mangler 100 kr» | 422 `invalid_option` |
| Row `choice` above both | `pay(choice)` 2 500 with 1 000 total | nothing changes | `LedgerError` (a bug) |
| Spending | wage stub 10 000, current 0, savings 5 000 | nothing spent, savings untouched | N/A |
| BSU | current 0, savings 0, BSU 5 000, cost 537 | current −537, BSU untouched | N/A |
| Summary | month with covers 437 and 238 | row `money.cover`: «Flyttet fra sparekontoen», «675 kr», «Brukskontoen hadde ikke nok.», key `move` | N/A |

</intent-contract>

## Code Map

- `backend/app/shared/engine/ledger.py` -- `PayRow` (:118), `pay` (:349), `transfer` (:375), `SYSTEM_CAUSES` (:98). Add the `choice` row, the cover before `choice`/`always`, the postcondition, `money_for_choices`, `missing_for_choice`, `savings_cover`. Update the module docstring. Tests: `app/shared/tests/test_ledger.py`.
- `backend/app/shared/engine/view.py:193` -- `MonthSummaryRow` gets `key`.
- `backend/app/shared/engine/content_model.py:977,1024` -- `MONEY_ENTRY_KINDS` gets `savings_cover`; a `summary.cover` key next to `MONEY_SPENDING_KEYS`. Explain keys follow `SYSTEM_CAUSES`.
- `backend/app/features/life/engine/effects.py:120` -- `money_possible` via `missing_for_choice`; `apply_money` pays row `choice`. Docstring.
- `backend/app/features/life/engine/gift.py:85` -- the gift's purchase pays row `choice`.
- `backend/app/features/life/engine/view.py:275-301` -- `_option_view`'s `missing` via `missing_for_choice`; drop the `current` param. `event.py` docstring (:7-10).
- `backend/app/features/money/engine/view.py` -- `entry_kind` (:315) returns `savings_cover` for an `internal/transfer` under `system:savings_cover`; new `build_cover_row` beside `build_costs_row` (:753); docstring. `contrib.py`: `COVER_ROW_ORDER = 25`.
- `backend/app/features/money/engine/costs.py:63` -- already row `always`; nothing to change but its comment.
- `content/library/{v1,test-v1}/texts/T-210..T-213.yaml` new; `T-202.yaml`, `T-203.yaml` reworded in both.
- `backend/app/shared/tests/engine_fixtures.py:258` -- `summary.cover` in `MONEY_TEXTS`.
- `backend/tests/test_costs.py` -- the WE 15 run now covers from savings (month 37: current 0, savings down 537, summary has `money.cover`); the invariant helper asserts current < 0 only with savings 0.
- New `backend/tests/test_savings_cover.py` -- plays every seed scenario's actions/rule purely (kernel + `load_content(CONTENT_ROOT, …)`, like `cli._play_seed` without the database) and asserts the invariant after every action; plus an option paid from savings on the real kernel.
- `backend/app/features/life/seeds.py:145-150,240-280` -- `CI_LAST_BALANCE`, the examiner ranges and their comments.
- `backend/tests/{kernel_order.txt,state_schema.json}`, `openapi.json` (repo root), `frontend/src/shared/api/schema.d.ts`, `frontend/src/shared/test/fixtures/views/*.json` -- regenerate.
- `frontend/src/app/(start)/hjem/{MonthSummary.tsx,Hub.module.css}` -- `data-key` on the row's mark; `move` is muted (`--color-ink-muted`, as `TransactionRow`).
- `frontend/src/app/(start)/hjem/HjemStatus.test.tsx:445-457` -- the «Mangler» check builds a locked option on `EVENT_VIEW`; a MonthSummary test for the cover row.
- `frontend/e2e/event.spec.ts:1-10,99-102`, `frontend/e2e/penger.spec.ts:161` -- the repair is pickable with the gift on savings; comments.

## Tasks & Acceptance

**Working rules:** work only in the worktree `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe\.claude\worktrees\story-3.4` (branch `story/3.4-sparing-dekker`), with absolute paths. Commit after each task below, with a message starting `Story 3.4: ` and a short Norwegian description (e.g. `Story 3.4: sparedekning i ledger.pay()`); the first commit includes this spec file. Never push, open a PR, or merge. Don't change 3.3's line in `sprint-status.yaml`. Don't run docker compose, Playwright or the whole backend suite; `test_playtest_export` fails on Windows (#340) and is ignored. Use only text IDs T-210–T-219.

**Execution:**
- [x] `backend/app/shared/engine/{ledger.py,view.py,content_model.py}` + `app/shared/tests/test_ledger.py` -- rows, cover, postcondition, the two functions, `MonthSummaryRow.key`, keys; tests for every ledger matrix row.
- [x] `content/library/*/texts/`, `engine_fixtures.py` -- T-210–T-213 and the two rewordings.
- [x] `backend/app/features/life/**` -- `money_possible`, `apply_money`, gift, view; tests in `life/tests/` (option short, negative current, covered option).
- [x] `backend/app/features/money/**` -- entry kind, cover row, contrib; tests in `money/tests/`.
- [x] `backend/tests/test_costs.py`, new `test_savings_cover.py`, golden files -- runs and invariant.
- [x] `seeds.py`, regenerate `openapi.json`, `schema.d.ts`, view fixtures against a scratch database.
- [x] `frontend` -- MonthSummary key, HjemStatus test, e2e specs.
- [x] Docs: `ARCHITECTURE-SPINE.md` AD-9 (rows, cover, functions, invariant, cause), AD-21 (row), `EXPERIENCE.md` (screen 12 lock wording, month summary built note, «Automatic transfer»), `epics.md` (3.4 «Built» note), `deferred-work.md` (resolve the four 3.4 notes), `sprint-status.yaml` (`3-4-…: review`).

**Acceptance Criteria:**
- Given an event option that costs more than the current account and the current account plus savings cover it, when the player opens the event, then the option is pickable; when picked, savings cover the rest and Hjem's «Hva gikk pengene til?» shows «Flyttet fra sparekontoen» with the amount.
- Given current account plus savings can't cover an option, when the event is shown, then it is locked with «Mangler <price − money>», and picking it is `422 invalid_option`.
- Given the WE 15 run to month 37 and every seed scenario's run, when each action is applied, then the current account is below 0 only when savings are 0, and AD-9's totals hold.
- Given month 37 with savings, when the bills are charged, then the current account ends at 0 or above and the bank lists «Flyttet fra sparekontoen» before each covered bill.

## Spec Change Log

- 2026-12-10, seeds: the replay gives `CI_LAST_BALANCE = −55 668` (savings 0 at month 60; the CI life's 9 753 kr in savings pay its bills until they run out). The examiner rule now also picks paid options that savings cover, so `midt-i-livet` (−1 131 kr at month 30) and `siste-maned` (−51 339 kr) empty their savings: both keep the open balance range and `savings ≥ 0`, with the reason in `life/seeds.py`. `hendelse-venter` keeps `balance ≥ 0`. A pure replay in `tests/test_savings_cover.py` also checks every scenario's targets, and it matched the Postgres `seed` run exactly.
- 2026-12-10, tests outside the Code Map: `tests/test_game_api.py` sets savings by hand (`_set_savings`) for the locked-option view and the `invalid_option` refusal (saving the whole gift now pays E-001's option), its event-gate transfer test now asserts the option stays pickable, and a new HTTP test pays an option from savings. `HjemStatus.test.tsx` no longer finds month 60's interest chip (ci-ferdig's savings are 0 then), and `features/life/EventScreen.test.tsx` builds a locked option from `EVENT_VIEW` for its lock and offline tests, as the HjemStatus «Mangler» test does.
- 2026-12-10, `e2e/penger.spec.ts`: the 1 500 kr move under the event gate stays (the interest sheet's basis later reads it); only the comments change, since the repair is pickable before the move too. Playwright was not run (working rules).
- 2026-12-10, `deferred-work.md`: three notes name Story 3.4's savings cover (the seed interim, T-202/T-203, `money_possible`), and all three are resolved. The fourth mention of 3.4 (Story 3.1's hub accounts tile, «the savings target, which comes with Story 3.4 (FR-57)») is about the tile, not savings cover, so it stays open.

## Review Triage Log

## Design Notes

The cover is a real transfer, so every reader that already understands moves keeps working: the bank lists it, «Hvorfor?» names its rule, AD-9's totals ignore it (internal), and the result lines read both balances around the choice. `carry_parts=True` keeps savings' cause parts (FR-39): the payment then takes from the merged parts in proportion, as `pay()` always has.

```python
need = amount - book.current.amount
if row != "current" and need > 0 and book.savings.amount > 0:
    state = transfer(state, min(need, book.savings.amount), source="savings", target="current",
                     cause=system_cause("savings_cover"), flow_class="internal",
                     part="transfer", carry_parts=True)
```

## Verification

**Commands:**
- `cd backend && uv run pytest -q app/shared app/features/money app/features/life tests/test_kernel.py tests/test_costs.py tests/test_savings_cover.py tests/test_refusals.py tests/test_content_check.py tests/test_content_loader.py tests/test_openapi.py tests/test_explain.py && uv run ruff check . && uv run ruff format --check . && uv run lint-imports` -- expected: all pass.
- Postgres tests (`test_seed`, `test_game_api`, `test_isolation`) and the view fixtures: against a scratch database `lifemode_s34` on `lifemode-db-1` (127.0.0.1:55432), created and dropped by this run; else left to CI. There is no `.env`: set `DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:55432/lifemode_s34` (and the other settings `.env.example` lists, with test values) in the shell for these runs only. Never touch the dev database `lifemode` or any other container. View fixtures: `uv run python -m app.cli clear-game-data && uv run python -m app.cli seed && uv run python -m app.cli dump-view-fixtures` against that scratch database.
- `cd frontend && npm run typecheck && npm run lint && npx vitest run src/app/\(start\)/hjem src/app/\(start\)/penger src/shared && npm run api:check` -- expected: all pass.
