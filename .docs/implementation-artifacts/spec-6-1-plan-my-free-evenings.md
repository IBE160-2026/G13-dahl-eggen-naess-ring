---
title: 'Story 6.1: Plan my free evenings'
type: 'feature'
created: '2026-12-10'
baseline_commit: '5df027d9a2c8dd1b8f890e4ef4d4788f9211ebe4'
baseline_revision: '5df027d9a2c8dd1b8f890e4ef4d4788f9211ebe4'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-6-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-6-4-work-a-summer-job.md'
warnings: [oversized]
deferred:
  - summary: >-
      No browser test of /plan: axe and the keyboard on the Plan tab's dot, the 1100 px switch between the sheet and the side list, and focus from 1100 px run only in jsdom.
    evidence: |-
      The story's AC says the dot is "checked with axe and the keyboard". Playwright isn't run locally (the build brief's speed rules), and an unrun e2e spec risks a red CI for the main session. Existing e2e specs with axe now see the tab bar with Plan, but none visits /plan. Proposed as an issue: frontend/e2e/plan.spec.ts with place, remove, repeat, the sheet below 1100 px, the side list from 1100 px, axe and a keyboard walk.
    location: >-
      frontend/e2e/ (no plan.spec.ts)
    severity: medium
  - summary: >-
      PRD FR-53 «Once a month: the same activity can be planned at most once a month (configuration)» is a fixed rule in the engine, not a config figure.
    evidence: |-
      apply_place_activity refuses a second placement of the same activity with a fixed check (plan.py), and no config figure holds the limit. Behaviour matches v1 (1 a month); only the configurability is missing. Adding it touches ConfigFigures, both configs and the engine fixtures, so it is left for the group to decide (issue proposal).
    location: >-
      backend/app/features/work/engine/plan.py (apply_place_activity)
    severity: medium
  - summary: >-
      A placed activity that money spent later no longer covers still counts in «Aktivitetene koster», while the goal card's after-plan copy skips it.
    evidence: |-
      missing_for and money's after_plan pay the placed costs in evening order and skip one that no longer fits; PlanPart.total sums every placed cost and the evening row shows no hint. What happens to such an activity at month end (dropped with a note) is Story 6.2's step, which can then mark it.
    location: >-
      backend/app/features/work/engine/plan_view.py (build_plan total)
    severity: low
  - summary: >-
      The draft texts of A-006 and A-007 describe payment models the engine doesn't play: a gym card «med binding» paid once for one evening, and football «betalt som en del av årsavgiften» priced from the senior fee.
    evidence: |-
      A-006 uses price_gym_month (349, the binding price) for one evening with no binding modelled; A-007 uses price_football_training (1,700/12 from Sunde IL's senior fee) for a 15-19-year-old. Both are listed as drafts for the group; the wording and the price source are the group's call (catalogue #57).
    location: >-
      content/library/{v1,test-v1}/activities/A-006.yaml, A-007.yaml
    severity: medium
---

<intent-contract>

## Intent

**Problem:** The player has no month plan: no activities in the library, no free evenings to fill, no `/plan`, and `plan_version` is only ever 0, so FR-52/FR-53's planning, the recap's planned row (FR-16) and the bank's after-the-plan goal progress (FR-9c) don't exist (FR-9c, FR-16, FR-45, FR-49, FR-52, FR-53; NFR-2, NFR-4, NFR-7; rule 12; #57, #123; AD-4, AD-6, AD-7, AD-9, AD-13, AD-16, AD-17, AD-18, AD-21; UX-DR14, UX-DR40).

**Approach:** The `work` slice owns the plan: the 7 basic activities of catalogue #57 become a new library kind `activities/` (A-001–A-007), the month's free evenings come from rule 12's free time of the open month's paid hours, three plan actions place, remove and repeat last month's activities (no money moves), and the kernel checks and raises `plan_version` for them. A `plan` view part feeds a new `/plan` route with the Plan tab and its «, noe nytt» dot; the recap gets a «Planlagt» row and the bank's goal card pays the planned costs on a copy.

**Decisions (taken without a human, 2026-12-10, from the PRD, the spine, UX and the caller's brief):**
- **Kernel, `plan_version`:** `add_action(..., plan_action=True)` marks a member that carries `plan_version: int` (the kernel refuses a plan action model without it). The pipeline, after `game_ended`, refuses a stale one with `409 plan_changed` before the handler, and raises `core.plan_version` by 1 after the handler succeeds (only the pipeline writes `core`). Golden line suffix ` plan_action`.
- **Actions (`work`, effect now, `starts_next_month=False`):** `place_activity{activity, slot?, plan_version}` (slot 1-based, «Kveld n»; without it the first free evening), `remove_activity{slot, plan_version}`, `repeat_plan{plan_version}` («Samme kvelder som i <måned>»). None is a choice; none moves money or writes wellbeing.
- **Refusals (no new codes):** each handler: `wrong_step` during the setup, then `invalid_option` (422) for every other case: unknown or ineligible activity (availability, age in the open month, flags), already placed this month, slot outside 1..evenings or already filled, no free evening, can't be paid (missing > 0); remove: slot empty or out of range; repeat: nothing of last month's left to place, or no free evening. Each case has its own test (NFR-7).
- **Evenings:** `evenings(free_time(school_hours(M), weekly paid hours of M's wage record), config)`, worked out on read; fixed for the month because the wage record is written once at the income step.
- **State:** `work.plans: tuple[MonthPlan, ...]`, `MonthPlan{month, placed: tuple[PlannedActivity{slot, activity, version, cost}], not_placed: tuple[NotPlaced{activity, reason, missing}]}`, defaulted (old documents load). `cost` is resolved from config when placed. `not_placed` is set by `repeat_plan` and cleared by the next place or remove. A new month has no plan (empty evenings).
- **Paying check (FR-45, FR-53):** pay the placed activities in evening order from `ledger.money_for_choices` (each whole, skipping one that no longer fits), then the new one: missing = max(cost − what is left, 0); a free activity always fits. The card joins in Epic 7.
- **Repeat:** last month's placed activities in last month's evening order; one already placed now is skipped silently; each other is placed on the first free evening if it passes the placement checks, else listed in `not_placed` with reason `no_evening`, `not_available` or `missing` (with the amount).
- **Activities content:** `Activity{id A-NNN, version, availability: basic, kind (lists `activity_kinds`), mechanism, age, requires_flags, blocks_flags, price: config int figure name | None (free), card_payable, stress, social (each within ±10), name, description}`; a free one isn't card-payable. Library rule when `activities/` exists: ≥5 basic and ≥2 free general basic activities. `activities/` is optional (engine fixtures, old trees). Config gets `price_swimming_pool` 40, `price_cafe` 129, `price_football_training` 142 (gym reuses `price_gym_month` 349). Both libraries get A-001–A-007 and the kinds.
- **Fact `planned_costs`** (`work`): the open month's placed costs in evening order. `money`'s goal card builds `after` by paying them on a copy (`ledger.pay(row="choice")`, each only if it fits), so «Etter planlagte aktiviteter» shows. 6.2 may replace this with its step on the copy.
- **View `plan`:** title «Kveldene i <måned>», summary «3 frie kvelder · 1 planlagt», evening rows («Kveld n», title, «−129 kr · Sosialt +4 · Stress −1» / «Gratis · Stress −5»), the locked line («Skole tar resten av uka», «Skole og jobb …», «Jobb …», none in a month with neither), the eligible basic activities with `placed` and `locked_reason` (turn lock, then «Alle de frie kveldene er fylt opp. Fjern en aktivitet først.», then «Mangler <kr>»), total («Aktivitetene koster»), `repeat_text` (shown when free evenings remain and some of last month's activities aren't placed), `not_placed`, `free` count, turn lock for every control. Recap row `work.plan` (order 40): «Planlagt» / «1 av 3 frie kvelder».
- **Texts:** T-300–T-319 reserved on #294; uses T-300 (`recap` `fact.planned`, «Planlagt») in both libraries. Content IDs: A-001–A-007.
- **Frontend:** route `/plan` (surface 15) and the Plan tab between Hjem and Mobil; below 1100 px «+ Legg til» opens the add list in a sheet titled «Kveld n» (+ places on that evening), from 1100 px the list is always beside the evenings and + places on the first free one (CSS only); Fritid | Jobb toggle (`aria-pressed`; Jobb reads «Du har ingen jobb ennå.» / «Ingen vakter denne måneden.» until 6.7); focus after place → the filled row, after remove → that evening's «Legg til» (or the list heading from 1100 px); every change announced. The Plan tab (and rail) shows a bare coral dot named «Plan, noe nytt» while free evenings remain.

## Boundaries & Constraints

**Always:** `work` imports no slice; `money` reads only the fact. Every figure config, every kroner `int`, no float. Every registration in `kernel_order.txt`; every figure in both configs and fixture sets; texts in both libraries and the engine fixtures; new state fields defaulted. Player strings formatted by the engine (AD-13); labels in the frontend are UI chrome.

**Never:** applying activities at continue, their wellbeing effect, «Vanligvis n», dropped-activity notes, invitations (6.2); one-off shifts (6.7); card payment (Epic 7); disclosure D26, the hub sticker «Planlegg n kvelder», playtest CM-4 counts (deferred); a new refusal code; changing continue's refusal order.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Evenings | month 20, no job / 10 h / 25 h job (prepared) | 4 / 4 / 2 evenings; July 4 | — |
| Place | 500 kr, place A-005 (129) without slot | Kveld 1 holds it; balances unchanged; plan_version 1 | — |
| Twice | A-005 placed, place A-005 | unchanged | 422 `invalid_option` |
| No evening | all evenings filled, place free | unchanged | 422 `invalid_option` |
| Can't pay | 100 kr, nothing placed, place A-006 (349) | view «Mangler 249 kr»; refused | 422 `invalid_option` |
| Cumulative | 400 kr, A-006 placed, place A-005 | missing 78 | 422 `invalid_option` |
| Free at 0 kr | 0 kr, place A-001 | placed | — |
| Remove | remove slot 1 | evening empty, money unchanged, version +1 | empty slot: 422 `invalid_option` |
| Stale | place/remove/repeat with old plan_version | nothing changes | 409 `plan_changed` |
| Repeat, fewer evenings | last month 4 placed, now 2 evenings | first 2 placed in last month's order; 2 listed `no_evening` | — |
| Repeat, age | last month A-004 at 17y11m, now 18 | A-004 listed `not_available` | — |
| Setup / ended | gift not done / life ended | unchanged | `wrong_step` / `game_ended` |

</intent-contract>

## Code Map

**Where to work:** every path in this spec is relative to the worktree `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe\.claude\worktrees\story-6.1` (branch `story/6.1-planlegg-kveldene`). Edit, run git and run tests only there, with absolute paths; never touch `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe` itself or other worktrees. Don't commit (the build loop commits). DB-backed tests and golden regeneration use the scratch database `postgresql://lifemode:lifemode@127.0.0.1:55432/lifemode_s61` with `APP_ENV=ci` (create it with `docker exec lifemode-db-1 psql -U lifemode -d postgres -c "create database lifemode_s61"`); touch no other database. Don't run the whole backend suite; `test_playtest_export` fails on Windows (#340) and is known. Playwright isn't run locally: search `frontend/e2e/*.spec.ts` for changed texts and tab lists and update them. Regenerate goldens with: `uv run python -m app.cli openapi --output ../openapi.json`, `npm run api:types`, the seed dump in `tests/test_seed.py` (`REGEN`), and the kernel goldens as `tests/test_kernel.py` says.

- `backend/app/shared/engine/kernel.py` -- `ActionRegistration` (:166) + `plan_action`; `add_action` (:659) validates `plan_version`; `order_lines` (:497) suffix.
- `backend/app/shared/engine/pipeline.py` -- `apply` (:182): plan action check before the handler, bump after (`_continue` :153 is the pattern).
- `backend/app/shared/engine/content_model.py` -- ids (:110), `Expense` (:1166) as the pattern for `Activity`; `Lists.expense_kinds` (:640) → `activity_kinds`; `ConfigFigures` prices (:343); `LibraryVersion` (:1834) + `activities`, sorted check, `activity()` lookup; recap keys (:1597, :1744).
- `backend/app/shared/content/{check.py,loader.py,fingerprint.py}` -- `Kind`/`MODELS` (:89), `_expense_errors` (:852) and `expense_errors` as pattern; loader optional folder (:299), items for the fingerprint (:357).
- `backend/app/shared/engine/facts.py` -- declare `planned_costs`.
- `backend/app/features/work/engine/{section.py,plan.py (new),plan_view.py (new)}`, `contrib.py` -- state, actions, evenings, paying check, repeat, fact (order 73), `plan` part, recap row (RECAP_FACTS 40). Reuse `wellbeing.evenings/free_time/school_hours`, `hours.weekly_paid_hours`, `income.wage_in`, `selection.age_in_months`, `facts.event_flags_set`, `ledger.money_for_choices`, `format_*`.
- `backend/app/features/money/engine/view.py:836-850` -- `after` = planned costs paid on a copy.
- Tests: `features/work/tests/test_plan.py` (new); `shared/tests/engine_fixtures.py` (activities, prices, kinds, T recap row); `tests/content_fixtures.py`; `tests/test_content_check.py`, `test_content_loader.py` (text list), `test_kernel.py`, `test_game_api.py` (409 plan_changed over HTTP); goldens `kernel_order.txt`, `state_schema.json`, `openapi.json`, `frontend/src/shared/api/schema.d.ts`, view fixtures.
- Content: `content/library/{v1,test-v1}/activities/A-001…A-007.yaml`, `lists.yaml`, `texts/T-300.yaml`; `content/config/{v1,test-v1}/figures.yaml`.
- Frontend: `src/shared/ui/AppShell/AppShell.tsx` (tabs, `dots`), `src/shared/ui/Icon/Icon.tsx` (`plus`), `src/shared/api/{store.ts,messages.ts}`, `src/app/(start)/plan/{page,PlanStatus,Plan}.tsx` + CSS + tests, the five status pages' `dots`; e2e tab lists (`continue`, `event`, `gift`, `penger` specs).

## Tasks & Acceptance

**Execution:**
- [x] kernel + pipeline -- `plan_action` and the version check/bump; kernel tests.
- [x] content model, check, loader, fingerprint, lists, configs, fixtures -- activities kind, prices, kinds, library rule; content check tests.
- [x] `features/work/**` -- state, `plan.py`, `plan_view.py`, fact, contrib; `test_plan.py` for every matrix row.
- [x] `features/money/engine/view.py` -- after-plan copy; test.
- [x] content -- A-001–A-007 ×2, T-300 ×2.
- [x] goldens + loader/kernel/API tests.
- [x] frontend -- route, tab, dot, Plan, sheet, Vitest; e2e tab lists.
- [x] docs -- spine (AD-4/AD-16/AD-21), EXPERIENCE (surface 15 built, nav), epics «As built», `epic-6-context.md`, `deferred-work.md`, `sprint-status.yaml` (`review`).

**Acceptance Criteria:**
- Given month 20 with 4 evenings and 500 kr, when the player opens `/plan` and places «Kafé med en venn», then «Kveld 1» shows it with «−129 kr · Sosialt +4 · Stress −1», the total reads «129 kr», the bank still shows 500 kr and the goal card reads «Etter planlagte aktiviteter».
- Given two devices on the same plan, when one places and the other then removes with the old plan, then the second gets 409 `plan_changed` and reloads.
- Given free evenings left, then every game tab bar shows Plan with a dot named «Plan, noe nytt»; with none left, no dot.
- Given the recap opens, then it lists «Planlagt» «1 av 4 frie kvelder».

## Spec Change Log

- 2026-12-10, implementation. **The plan's chrome lines are engine constants in `plan_view.py`:** «Kveldene i <måned>», «4 frie kvelder · 1 planlagt», «Kveld n», «Tom», «Gratis», «Sosialt +n» / «Stress −n», the locked lines, «Aktivitetene koster», «Samme kvelder som i <måned>», the full and missing locks, the not-placed notes («Ingen fri kveld igjen.», «Kan ikke planlegges nå.», «Mangler 78 kr.»), the recap value «1 av 4 frie kvelder» and the two turn locks. Only the recap label is a library text (T-300). Why: like 6.3's job view, these are formatted strings with figures (AD-13), not authored game text; a text per line would spend the T-300–T-319 block on chrome. The frontend's own labels (the tab, «Legg til», «Velg i lista →», the filters, «Planlagt», the × name, the announcements) are in `messages.ts`.
- 2026-12-10, implementation. **Repeat's check order per activity:** `not_available` (no longer eligible), then `no_evening` (none left), then `missing` (with the amount). Why: an activity that can't be placed at all should say so even when the evenings ran out; the matrix's age case and fewer-evenings case both hold.
- 2026-12-10, implementation. **The after-the-plan copy in `money`:** `view.after_plan(state, facts)` pays each cost in `planned_costs` that is above 0 and fits (`ledger.missing_for_choice` is 0) with `pay(row="choice", flow_class="out", part="activities")` under the cause `choice:0` on the copy only; the stored state is never written. Why: a cause is required by the ledger and no choice exists for a planned activity; the copy is thrown away after the view.
- 2026-12-10, implementation. **Both libraries get the activities, so every CI view changed:** the seed users play `test-v1`, so the dumped view fixtures (`frontend/src/shared/test/fixtures/views/*.json`) gain the `plan` part and the recap row `work.plan`. The engine fixtures (`engine_fixtures.py`) carry the same seven activities and prices, with `price_gym_month` now 349 as in config. Tests that list the recap's rows (`tests/test_recap.py`, `RecapScreen.test.tsx`, `e2e/recap.spec.ts`) and every tab list (`AppShell.test.tsx`, `HjemStatus.test.tsx`, the four e2e specs) are updated.
- 2026-12-10, implementation. **The Plan tab's dot is a prop beside the count:** `AppShell` gets `dots` (a bare coral dot with an ink ring, `aria-hidden`, the link named «Plan, noe nytt»; a count wins over a dot), and `store.tabDots(view)` gives `{Plan: plan.free > 0}` to all six game pages. The tab icon is the calendar (`cal`), and `Icon` gets `plus`.
- 2026-12-10, implementation. **Focus after remove from 1100 px:** the frontend asks the evening's «Legg til» `checkVisibility()`; where CSS hides it (from 1100 px) focus goes to the list's heading «Legg til en aktivitet». Where the browser can't tell (jsdom), it is taken as shown. After «Samme kvelder» focus goes to the first evening (the spec named none).

## Review Triage Log

### 2026-12-10 — Review pass
- verdicts: 26 findings — high 0, medium 7, low 15, false 4, maybe-false 0
- findings:
  - `[medium]` `[defer]` (intent-alignment) The story's browser-level clauses (sheet below 1100 px, list from 1100 px, axe and keyboard on the dot, focus from 1100 px) are only exercised in jsdom; no e2e visits /plan — deferred with the Blind Hunter's matching row: Playwright isn't run locally per the build brief, and an unrun spec risks a red CI; issue proposal for `frontend/e2e/plan.spec.ts`.
  - `[low]` `[reject]` (intent-alignment) The after-plan copy pays only the planned costs, not the spine's December step and rule 8 — not caused by this change: before it the copy was the bare state; the fuller copy is recorded for 6.2 in the spine, epic-6-context and deferred-work, as the brief's «keep the plan clean for 6.2» asks.
  - `[low]` `[patch]` (intent-alignment) The 409 test checks only the chrome line, and Plan.tsx says the client «refetches» — the shared `sendAction` applies the view the refusal carries (game.ts, tested in the store tests); the comment in Plan.tsx now says the refusal brings the current plan.
  - `[medium]` `[patch]` (verification-gap) The Plan tab's dot is only asserted on /plan; dropping `dots` on the other five pages fails nothing — added «Plan, noe nytt» ×2 on the January hub and «Plan» ×2 on a completed life in HjemStatus.test.tsx.
  - `[medium]` `[patch]` (verification-gap) The focus-to-heading branch after × from 1100 px never runs (jsdom has no checkVisibility) — new Plan.test.tsx case defines checkVisibility so the evening's «Legg til» reads hidden and asserts the «Legg til en aktivitet» heading gets focus.
  - `[low]` `[patch]` (edge-case) `tabDots` shows «noe nytt» on a life that is over while free evenings remain — tabDots now also needs `plan.locked_reason` null; asserted on the finished-life Plan test and the completed hub.
  - `[low]` `[patch]` (edge-case) A repeat whose every candidate fails succeeds, bumps plan_version and stays offered — `to_repeat` now leaves out what the current plan's `not_placed` lists, so the button hides and a second repeat is refused until the next place or remove; test `test_a_repeat_that_placed_nothing_isnt_offered_again_until_the_plan_changes`.
  - `[low]` `[patch]` (edge-case) After a repeat that placed nothing the screen reader hears «Planen er fylt ut» — `repeatedMessage(summary, placed, notPlaced)` says «Ingen av aktivitetene kom med.» when nothing was placed; Plan.tsx counts the filled evenings before and after; new Vitest case.
  - `[low]` `[patch]` (edge-case) The goal card shows «Etter planlagte aktiviteter» on a life that is over — `build_bank` uses `after_plan` only while the life is active; test in test_goals_view.py.
  - `[low]` `[reject]` (edge-case) An activity's `price` may name a non-price int figure (start_year) — a content author's slip the content review catches; guarding it adds a naming rule to the check, and no such item exists.
  - `[low]` `[patch]` (edge-case) The loader docstring says a library «with `activities/`» has at least 5 basic activities, but an empty folder loads with none — the docstring now says «a library with any activity», which is what `activity_errors` checks.
  - `[medium]` `[defer]` (blind) No e2e or axe test for /plan, and the 1100 px switch is untested in a browser — same root cause as the first row; deferred there.
  - `[medium]` `[patch]` (blind) «Samme kvelder» can be offered forever and announces «fylt ut» when nothing was placed — the same two defects as the edge-case rows above, patched there.
  - `[medium]` `[defer]` (blind) PRD FR-53's «at most once a month (configuration)» is hard-coded — real deviation in configurability only (v1's value is 1 either way); adding a figure touches ConfigFigures, both configs and engine fixtures, so it is deferred as an issue proposal.
  - `[low]` `[patch]` (blind) The empty evening's «Legg til» opener ignores the turn lock and opens a sheet where everything is locked — it is now `locked` with `aria-describedby` the lock line and ignores clicks under the turn lock; asserted in the finished-life test.
  - `[low]` `[patch]` (blind) The Plan dot ignores the turn lock — same defect as the edge-case `tabDots` row, patched there.
  - `[low]` `[defer]` (blind) «Aktivitetene koster» counts a placed activity the goal card's copy skips once money spent later no longer covers it — what happens to it at month end is 6.2's step; deferred to 6.2.
  - `[medium]` `[defer]` (blind) A-006 «med binding» and A-007 «del av årsavgiften» (senior fee) describe payment models the engine doesn't play — draft texts and the catalogue's price sources are the group's call (#57); deferred as an issue proposal.
  - `[low]` `[patch]` (blind) The «not placed» list has no name, and the locked line is a list item among the evenings — the list is now named «Kom ikke med» (`NOT_PLACED_LABEL`); the locked line stays in the evenings' list, as the mockup's slot list has it, and the test asserts it.
  - `[false]` `[reject]` (blind) The spec says `in-progress` with an empty triage log — the review was running; this entry and status `done` are its record.
  - `[false]` `[reject]` (blind) The recap example reads «1 av 4» in the spec and EXPERIENCE but «0 av 4» in the epics — two states, both rendered by the same format (1 placed / nothing placed); the tests check each in its own state.
  - `[low]` `[patch]` (blind) The 409 Vitest case doesn't prove the reload — same root as the intent-alignment 409 row; the refusal's view is applied by shared code tested elsewhere; the comment is corrected.
  - `[false]` `[reject]` (blind) The ten view fixtures are missing from the diff — they were left out of the review diff on purpose as generated files; they are staged in the worktree and checked by the backend fixture tests, which pass.
  - `[low]` `[patch]` (blind) The spine's AD-21 cell runs the 6.1 note on after the 6.4 sentence without a full stop — added the full stop.
  - `[false]` `[reject]` (blind) The copy's payments reuse `choice:0` as cause — the copy is never stored, and `_life_goal` reads only its balances; no reader of its entries exists.
  - `[low]` `[reject]` (blind) `NotPlaced.missing` is frozen at repeat time — it records what that repeat found and is cleared by the next place or remove; working it out on read adds state lookups for a note that lives one change.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports` -- clean
- `cd backend && uv run pytest app/features/work app/features/money app/shared -n auto` -- pass
- `cd backend && uv run pytest tests/test_kernel.py tests/test_content_check.py tests/test_content_loader.py tests/test_openapi.py tests/test_game_api.py tests/test_seed.py tests/test_recap.py` (scratch DB, dropped after) -- pass
- `cd backend && uv run python -m app.cli content check` -- 0 errors
- `cd frontend && npm run api:check && npm run typecheck && npm run lint && npm run format:check && npx vitest run src/shared/ui/AppShell "src/app/(start)/plan" "src/app/(start)/hjem" "src/app/(start)/jobb" "src/app/(start)/penger"` -- pass

## Auto Run Result

**Summary:** The month plan is built (Story 6.1). Seven basic activities (A-001–A-007) are a new library kind `activities/`, with three new config prices and the library rule (at least 5 basic, 2 free general). `work` adds three plan actions (`place_activity`, `remove_activity`, `repeat_plan`), which the pipeline checks and raises `plan_version` for (`plan_action=True`, 409 `plan_changed`). The open month's free evenings come from rule 12 and its wage record. A paying check runs in evening order. A repeat lists what it couldn't place and why. State is `work.plans`. The fact `planned_costs` lets the bank's goal card pay the plan on a copy. The view part `plan`, the recap row «Planlagt» (T-300), the route `/plan`, and the Plan tab with its «noe nytt» dot complete it.

**Files changed:**
- `backend/app/shared/engine/{kernel,pipeline}.py`: the plan-action flag, the version check before the handler and the raise after it.
- `backend/app/shared/engine/{content_model,facts}.py` and `backend/app/shared/content/{check,loader}.py`: the `Activity` kind, `activity_kinds`, the library rule, the prices, `planned_costs` and `recap.fact.planned`.
- `backend/app/features/work/engine/{section,plan,plan_view,facts}.py` and `contrib.py`: state, actions, evenings, paying check, repeat, view part, recap row and fact.
- `backend/app/features/money/engine/view.py`: `after_plan`, the copy the goal card reads (only while the life is active).
- `content/{config,library}/{v1,test-v1}`: three price figures, A-001–A-007, `activity_kinds` and T-300.
- Goldens: `openapi.json`, `schema.d.ts`, `state_schema.json`, `kernel_order.txt` and the CI view fixtures.
- `frontend/src/app/(start)/plan/*`: the `/plan` route, `Plan.tsx`, its CSS and its tests.
- `frontend/src/shared/{api/messages.ts,api/store.ts,ui/AppShell,ui/Icon}`: chrome, `tabDots`, tab dots and the `plus` icon.
- Six status pages pass `dots`.
- Tests:
  - backend: `test_plan.py`, `test_goals_view.py`, `test_kernel.py`, `test_game_api.py`, `test_month_loop.py`, `test_content_*`, `test_recap.py`;
  - frontend: `HjemStatus.test.tsx`, `RecapScreen.test.tsx`;
  - e2e tab lists and recap rows.
- Docs:
  - the spine: dated notes on AD-4, AD-16 and AD-21;
  - EXPERIENCE: surface 15 marked built;
  - epics «As built»;
  - `epic-6-context.md`, `deferred-work.md`, and `sprint-status.yaml` (6-1 set to review).

**Review findings:** 26 findings. 15 were patched:
- the dot on other pages tested;
- focus to the heading from 1100 px tested;
- the dot hidden under the turn lock;
- a failed repeat no longer offered again, and its announcement corrected;
- no after-plan on a life that is over;
- the loader docstring corrected;
- the evening opener locked under the turn lock;
- the not-placed list named;
- the 409 comment corrected;
- the spine full stop added.

Four were deferred: the browser and axe test of `/plan`, FR-53's configurable once-a-month limit, the plan total against the copy (6.2), and the A-006/A-007 texts and price sources. Seven were rejected:
- the non-price figure guard (low, a content slip);
- `NotPlaced.missing` frozen at repeat time (low, a one-change note);
- the after-plan copy's December step (not caused here; recorded for 6.2);
- four false: spec status, the recap examples, the fixtures left out of the review diff, and `choice:0`.

**Follow-up review recommendation:** false. Patched by verdict: medium 3 (two test gaps and the repeat entry), low 12. Every patch is covered by a new or extended test that passes, so no unverified risk remains. The build brief also skips the follow-up when post-review fixes are small.

**Verification:**
- Backend:
  - `ruff check`, `ruff format --check` and `lint-imports` (4 contracts kept) are clean.
  - `content check`: 0 errors, 10 warnings that were there before.
  - pytest on `app/features/work app/features/money app/shared`: 1207 passed.
  - DB tests (`test_kernel`, `test_content_check`, `test_content_loader`, `test_openapi`, `test_game_api`, `test_seed`, `test_recap`) on the scratch DB `lifemode_s61`: 451 passed.
- Frontend:
  - `api:check`, `typecheck`, `lint` and `format:check` pass.
  - The full Vitest suite: 817 passed.
- The Matrix Test Audit is done: every one of the 12 I/O rows has a passing test in `test_plan.py`.
- Playwright isn't run locally; the e2e tab lists and recap rows were updated by search.

**Residual risks:**
- No browser or axe run of `/plan`. The 1100 px switch and the focus target there are tested only with a stubbed `checkVisibility`.
- The CI view fixtures all changed (the `plan` part and the recap row).
- Money's after-plan copy stands in until 6.2's `apply_plan`.
- The activity texts and chrome lines are drafts.

