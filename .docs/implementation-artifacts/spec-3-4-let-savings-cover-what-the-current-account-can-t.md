---
title: "Story 3.4: Let savings cover what the current account can't"
type: 'feature'
created: '2026-12-10'
baseline_commit: '2046c27b26045f76d9a6ed8744f7380ca200db30'
status: 'done'
baseline_revision: '2046c27b26045f76d9a6ed8744f7380ca200db30'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-3-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-3-3-pay-my-costs-and-choose-how-much-i-spend.md'
warnings: [oversized]
deferred:
  - summary: >-
      The examiner rule `first_free_option` now pays options from savings, so `midt-i-livet` and `siste-maned` empty their savings and show a player below 0; whether the examiner users should prefer options with no cost is the group's call.
    evidence: |-
      Review 2026-12-10 (blind hunter, intent alignment). With savings cover every paid option is unlocked, and the rule picks the first unlocked option, so the examiner lives end with savings 0 (midt-i-livet -1 131 kr at month 30, siste-maned -51 339 kr). These users are what the examiner sees. Settled by the group deciding how the examiner rule plays (for example the first unlocked option with no cost, which FR-17 guarantees), then tightening the ranges to balance >= 0.
    location: >-
      backend/app/features/life/seeds.py
    severity: medium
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

### 2026-12-10 — Review pass
- verdicts: 22 findings — high 0, medium 2, low 17, false 3, maybe-false 0 (the verification-gap layer reported no gaps)
- findings:
  - `[low]` `[reject]` (intent-alignment) No browser test pays an option from savings; e2e only asserts the repair is pickable — the user's rule for this run is no new Playwright tests unless an AC can only be checked in the browser; paying from savings is checked over HTTP (`test_game_api`) and on the real kernel (`test_savings_cover`), and the rendering of a pickable option and of the cover row in Vitest.
  - `[low]` `[reject]` (intent-alignment) The locked-option e2e check was removed — with savings cover the locked state can't be reached by normal play early in a life; the lock and refusal are checked over HTTP and the rendering in Vitest. A SQL helper to empty savings in e2e would be more than a direct fix.
  - `[low]` `[reject]` (intent-alignment) The muted mark is CSS and not asserted; «the month's transactions» aren't in the summary — the `data-key="move"` attribute is asserted; the transactions point is the same as the blind hunter's purchases-row finding below.
  - `[false]` `[reject]` (intent-alignment) The invariant isn't checked after every payment in the worked examples — `pay()` itself raises when a covered payment leaves the current account below 0 with savings left, so every payment of every worked-example test, seed run and replay is checked.
  - `[low]` `[reject]` (intent-alignment) A stored 3.3-interim document with a negative current account and savings isn't corrected on load — 3.3 isn't merged, so no such document exists outside a local dev database; the next covered payment fills the deficit (`test_the_cover_fills_an_interim_documents_deficit_too`), and a state upgrade is excluded (no `STATE_SCHEMA` bump).
  - `[medium]` `[defer]` (intent-alignment) The examiner users keep open balance ranges and end with savings 0 instead of «tightened» ranges — real: the rule now spends savings on paid options. Changing how the examiner users play changes what sensor sees, so it's the group's call; deferred in frontmatter and `deferred-work.md`. avgjort uten menneske 2026-12-10
  - `[false]` `[reject]` (intent-alignment) AC 2/3 parts (no interest on a negative account, income fills the deficit, spending never from savings) aren't tested here — 3.3's tests cover income into a negative balance and the spending cap; this diff adds `test_spending_never_draws_on_savings`; interest is only paid on savings and the BSU; activities and the card don't exist yet.
  - `[low]` `[reject]` (edge-case) No state upgrade for an interim document — same as the intent-alignment finding above.
  - `[low]` `[reject]` (edge-case) The spec's task says four 3.4 notes are resolved but only three are — the fourth is about the hub tile, not savings cover, and the Spec Change Log says so; the fix would edit this build's spec.
  - `[medium]` `[reject]` (blind) The cover row can appear with no summary row for the purchase it paid — real, but UX's month-summary list (EXPERIENCE «Month summary») has no purchases row; adding one is a new UX surface and changes month 1's summary for the gift. The cover row's line «Brukskontoen hadde ikke nok.» and the result screen's savings line explain it. Raised to the group in the result. avgjort uten menneske 2026-12-10
  - `[low]` `[patch]` (blind) Spine AD-9 «Month totals» says `close_month` stores the summary lines — a dated note now says the summary is built from the open month's entries and only totals are stored (8198539).
  - `[low]` `[reject]` (blind) `epic-3-context.md` reads stale once 3.4 lands — it is the context snapshot compiled at the start of 3.4, regenerated by the next story's run when planning docs are newer.
  - `[low]` `[patch]` (blind) T-211's comment describes a share that can't happen — the comment now says the key exists because every system cause needs a share text and this cause never holds one (8198539).
  - `[low]` `[patch]` (blind) T-210 «resten ble flyttet» is wrong for a partial cover or a filled deficit — now «Brukskontoen hadde ikke nok, så penger ble flyttet automatisk fra sparekontoen, så langt sparepengene rakk.» in both libraries (8198539).
  - `[low]` `[patch]` (blind) The completed hub lost its check of the interest chip as a button — `HjemStatus.test.tsx` has a hand-built case again (8198539).
  - `[low]` `[reject]` (blind) No e2e test pays an option from savings — same as the first intent-alignment finding.
  - `[low]` `[patch]` (blind) `penger.spec.ts` comments claim the repair was pickable before the move without asserting it — the claim is removed from both comments (8198539).
  - `[false]` `[reject]` (blind) The offline test in `EventScreen.test.tsx` only proves offline locks an option that was already locked — it asserts the free option «Leve med sprekkene», which isn't locked by the engine, is locked offline, and the locked repair's combined description.
  - `[low]` `[reject]` (blind) `deferred-work.md` marks the seed note resolved though ranges weren't tightened — the resolved line states what changed and why the two examiner ranges stay open; the follow-up is the deferred examiner-rule item.
  - `[low]` `[reject]` (blind) No warning before savings pay for an option — FR-45 and EXPERIENCE ask for none; the result shows the savings change and the bank and Hjem show the transfer. A hint is a new UX decision for the group.
  - `[low]` `[reject]` (blind) Hand-written test states break AD-9's totals — test-only states (`_set_savings`, `_accounts`, `_overdrawn`) that never close a month and assert nothing about totals; documenting each is not a direct fix.
  - `[low]` `[reject]` (blind) Nothing records that 3.4 is built on 3.3 (still in review) — the main session opens the PR after 3.3 merges and merges `main` in then; the PR body states it.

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

## Auto Run Result

Status: done

**Summary.** `ledger.pay()` now follows FR-45's payment order with the rows `current` (spending, current account only), `choice` (event options and the gift's purchase: covered from savings, raises when both together can't pay) and `always` (costs: covered from savings as far as they reach, then charged even below 0). The cover is one automatic transfer savings → current under the new system cause `savings_cover`, booked right before its payment; `pay()` raises if a covered payment leaves the current account below 0 while savings hold money. `money_for_choices`/`missing_for_choice` are the one function pair the option lock, «Mangler … kr» and the `invalid_option` refusal read (#123). The bank lists each cover as «Flyttet fra sparekontoen» (`savings_cover`), and Hjem's «Hva gikk pengene til?» gets the row `money.cover` (the month's covers summed, «Brukskontoen hadde ikke nok.», muted `move` mark).

**Files changed (main ones).**
- `backend/app/shared/engine/{ledger,view,content_model}.py` — rows, cover, invariant check, the two functions, `MonthSummaryRow.key`, keys.
- `backend/app/features/life/engine/{effects,view,gift,event}.py` — options pay row `choice`; lock and «Mangler» from `missing_for_choice`.
- `backend/app/features/money/engine/{view,costs}.py`, `contrib.py` — entry kind, cover row (order 25).
- `backend/app/features/life/seeds.py` — `CI_LAST_BALANCE` −55 668, examiner range comments.
- Tests: `shared/tests/test_ledger.py`, `life/tests/test_event.py`, `money/tests/test_costs_engine.py`, `tests/test_costs.py`, new `tests/test_savings_cover.py`, `tests/test_game_api.py`; golden files, `openapi.json`, `schema.d.ts`, view fixtures.
- `content/library/{v1,test-v1}/texts/T-210..T-213` new, T-202/T-203 reworded.
- Frontend: `hjem/{MonthSummary.tsx,Hub.module.css}`, `HjemStatus.test.tsx`, `MonthSummary.test.tsx`, `features/life/EventScreen.test.tsx`, `e2e/{event,penger}.spec.ts`.
- Docs: `ARCHITECTURE-SPINE.md` (AD-9, AD-21), `EXPERIENCE.md`, `epics.md` (3.4 «Built»), `deferred-work.md`, `epic-3-context.md` (recompiled), `sprint-status.yaml` (3.4 → review).

**Review findings.** 22 findings from four layers (verification-gap found none): 0 high, 2 medium, 17 low, 3 false. Patched: 5 low (spine AD-9 note on the month summary, T-210 wording, T-211 comment, `penger.spec.ts` comments, the completed hub's chip test). Deferred: 1 medium (the examiner rule now empties savings; the group decides how the examiner users play). Rejected: 16, each with its reason in the Review Triage Log; one medium among them (no summary row for the purchase a cover paid; a purchases row is a new UX surface, raised to the group).

**Follow-up review: not recommended (false).** No high or medium entry was patched on this pass (patched: 0 high, 0 medium, 5 low).

**Verification.** On 2026-12-10, after the patches:
- Backend against a scratch database `lifemode_s34` on `lifemode-db-1` (created and dropped by this run, with its `_test*` databases): the spec's list plus `test_seed`, `test_game_api`, `test_isolation` and `test_bsu` → 1210 passed. `ruff check`, `ruff format --check`, `lint-imports` pass. `test_seed` confirms the committed view fixtures equal a fresh dump.
- Frontend: `typecheck`, `lint`, `prettier --check` (changed folders), `api:check` pass; Vitest on `hjem`, `penger`, `shared`, `features` → 656 passed.
- Not run locally: Playwright (`event.spec.ts`, `penger.spec.ts` changed; `continue.spec.ts` may now pick a paid April option covered from savings) and docker compose. CI runs them.

**Residual risks.**
- The examiner users (`midt-i-livet`, `siste-maned`) now end with savings 0 and a negative current account (deferred).
- The month summary shows the cover with no row for an option purchase it paid (rejected, for the group).
- One summary row sums the month's covers instead of one row per transfer (recorded deviation in `epics.md` and `EXPERIENCE.md`).
- 3.4 is built on 3.3's branch (PR #363, not merged); `CI_LAST_BALANCE` and the fixtures assume 3.3 lands as it is.
- T-210–T-213 and the new T-202/T-203 wording are drafts for the group.
