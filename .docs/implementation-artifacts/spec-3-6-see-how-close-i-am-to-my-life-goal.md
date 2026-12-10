---
title: 'Story 3.6: See how close I am to my life goal'
type: 'feature'
created: '2026-12-10'
baseline_commit: 'e4a4ffc507d092dcfeb0fce99f377c885a1cae61'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-3-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-3-3-pay-my-costs-and-choose-how-much-i-spend.md'
warnings: [oversized]
deferred:
  - summary: >-
      A life completed before Story 3.6 loads with goals.goal_result None, which Story 4.4's ending will read.
    evidence: |-
      The goals section defaults on load and goal_check only runs in month 60's continue; no ending reads goal_result until 4.4, so 4.4 must run check on read or handle None.
    location: >-
      backend/app/shared/engine/goals.py (goal_result)
    severity: low
---

<intent-contract>

## Intent

**Problem:** The player can't see how close they are to their life goal, and nothing in the engine measures rule 13: `goals.py` has only `net_savings` (Story 5.2), the buffer goal's lowest month-end is never kept, the check after month 60 doesn't exist (Story 4.4's ending reads its result), and the playtest record's net savings at 20 stays null (#299) (FR-9a, FR-9c, FR-49, FR-50, FR-57; rule 13; NFR-2, NFR-4; AD-4, AD-5, AD-9, AD-13, AD-15, AD-16, AD-21; UX-DR23).

**Approach:** Build rule 13 in the kernel's `goals.py` (`debt`, `available_money`, `net_savings`, `record_month_end`, `progress`, `check`) with a new kernel section `goals`, two kernel month steps, and a life-goal card in the bank with a progress bar from `goals.progress`. The playtest record stores net savings when the life completes.

**Decisions:**
- **Measures** (balances only, never month totals): `debt(state)` is 0 until Epic 7 adds the card, loans, payment plans and family loans to the ledger (the one definition lives here). `available_money = current + savings − debt`; `net_savings = current + savings + bsu − debt`. Belongings never count.
- **Kernel section `goals`** (`GoalsSection`, order `CORE + 8`, every field defaulted, no `STATE_SCHEMA` bump): `lowest_available_from_49: int | None = None`, `partial_window: bool = False`, `goal_result: GoalResult | None = None`. The spine's `state.goal_result` is `section(state, GoalsSection).goal_result`.
- **`record_month_end(state, month)`**: kernel step `record_month_end` after `close_month` in the continue phase. Does nothing before month 49 (`BUFFER_FROM_MONTH`, rule 13's fixed window, a constant). From 49 it keeps `min(lowest, available_money)`. **Partial window:** if `lowest` is still None when a month after 49 closes, month 49's close was never recorded, so the document was stored before this code (the section took its default): it sets `partial_window = True` and records from this close. No upgrade function is needed.
- **`check(state, facts, config) → GoalResult | None`**: kernel step `goal_check` in `after_last`, before the `ending` slot; it stores the result. None with no `life_goal`. `GoalResult{goal, reached, measure, target, debt, lowest_available_from_49, partial_window, bought: bool | None}`. Goal 1: measure net savings, target `goal_target_save_big`, reached when `measure ≥ target`. Goal 2: measure is the buffer measure below, target `goal_buffer_debt_free`, reached when `debt == 0` and `measure ≥ target`. Goal 3: measure available money, target 0, `bought` = fact `experience_bought`, reached when bought and `measure ≥ 0`. Equal counts as reached.
- **`progress(state, facts, config) → GoalProgress | None`**: `{goal, percent, measure, target, debt, bought}`, the same measure functions `check` uses. Goal 2's measure is available money, or `min(lowest_available_from_49, available money)` once a month from 49 is recorded (so in open month 49 it is this month's figure). Goal 3 before purchase: available money against `experience_price`; after: `percent` 100 if available money ≥ 0, else 0. **Percent** = `0` when measure ≤ 0, else `min(100, measure × 100 // target)`: floored, so 100 % shows only when the target is reached (5.2's threshold rule, `net × 100 ≥ t × target`, agrees).
- **Bank card (`bank.life_goal`, null with no goal):** `LifeGoalView{goal, heading, percent, percent_text, rows: [GoalRowView{label, amount, amount_text}], note, after_plan, before_plan}`. Rows: goal 1 «Spart» net savings, «Målet» target. Goal 2 «Tilgjengelig» (or «Lavest fra januar» once a month from 49 is recorded) the measure, «Målet» buffer, «Gjeld» debt (always, 0 kr too); note = the buffer rule. Goal 3 not bought: «Tilgjengelig», «Målet» price; bought: «Tilgjengelig» only, note = the bought sentence. `percent_text` via `format_percent` («42 %»). Placed after the accounts card (DESIGN «Progress»: 10px ink fill on a hairline-soft track, percentage at the right of the heading).
- **After the plan (6.1 builds planning):** `build_bank` computes progress on `after = state` (one named spot, «Story 6.1 runs `apply_plan` on a copy here», as the spine says) and on `state`. When the two differ in available money or net savings, the view shows the after figure with `after_plan` «Etter planlagte aktiviteter» and `before_plan` «Før planen: 40 %.». The helper takes both states, so a test with a lower after-state checks the marking without building 6.1.
- **`experience_bought`:** keeps its default (false) until Story 5.4. Goal 3 after a purchase is tested with a stub provider on a test kernel (Story 2.6's pattern).
- **Playtest record (#299):** `PlaythroughEntry.net_savings_at_20` (already defaulted to None) is set to `goals.net_savings(after)` by the action that makes the playthrough `completed`, and kept after. No new field. Story 3.6's epics text gets this AC.
- **Texts:** T-230–T-239 (reserved on #294), kind `money`: `goal.heading` «Livsmål: {goal}» (the goal name from `start`'s `goal_name.<goal>`), `goal.saved` «Spart», `goal.available` «Tilgjengelig», `goal.lowest` «Lavest fra {month}», `goal.target` «Målet», `goal.debt` «Gjeld», `goal.buffer_rule` «Fra {month} teller den laveste summen ved slutten av hver måned, og du må være uten gjeld når du fyller 20.», `goal.bought` «Opplevelsen er kjøpt. Nå må du unngå å gå i minus før du fyller 20.», `goal.after_plan` «Etter planlagte aktiviteter», `goal.before_plan` «Før planen: {percent}.». Drafts the group may polish. `{month}` is `format_month(49, open_month, start_year)`.

## Boundaries & Constraints

**Always:**
- `goals.py` reads ledger balances and facts only; `ledger.py` never calls it. `money` reads goals only through `goals.py` and facts, and never imports another slice.
- Every figure and text comes from the engine (AD-13); the frontend shows `percent_text`, never computes it. The bar has `role="progressbar"` with `aria-valuenow`, min 0, max 100 and the heading as its label (NFR-2).
- Every registration and section updates `kernel_order.txt` and `state_schema.json`; each new text goes into both libraries and both fixture files; `openapi.json`, `schema.d.ts` and the view fixtures are regenerated.
- A document from before 3.6 loads (the section defaults), with a test.

**Never:**
- `ledger.pay()` or the payment order (Story 3.4 is changing it in parallel), debt balances (Epic 7), the experience purchase or its offer (5.4/5.3), the ending (4.4), planning (6.1), the savings target (9.5), a `STATE_SCHEMA` bump.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Goal 1 exact | net 100 000 of 100 000 | 100 %, reached | N/A |
| Goal 1 just under | 99 999 | 99 % | N/A |
| Negative | current −437, savings 0 | 0 % | N/A |
| BSU counts | current 1 000, savings 2 000, BSU 7 000, goal 1 | measure 10 000 (net savings) | N/A |
| Goal 2 before 49 | available 15 000, buffer 30 000 | 50 %, row «Tilgjengelig» | N/A |
| Goal 2 window | lowest 20 000 from 49, available now 40 000 | measure 20 000, 66 %, row «Lavest fra januar» | N/A |
| Record | months 48, 49, 50 close at 50 000, 31 000, 45 000 | lowest None, 31 000, 31 000 | N/A |
| Partial window | doc without `goals` at month 52 closes | lowest set, `partial_window` true | N/A |
| Goal 2 check | lowest 30 000, debt 0 | reached; lowest 29 999 → not reached | N/A |
| Goal 3 not bought | available 30 000, price 60 000 | 50 %; check: not reached | N/A |
| Goal 3 bought (stub) | bought, available 0 / −1 | 100 % reached / 0 % not reached | N/A |
| After month 60 | continue in month 60 | `goal_result` stored before `ending`, life completed | N/A |
| After plan | after-state 2 000 lower | after percent, «Etter planlagte aktiviteter», «Før planen: N %.» | N/A |
| Record at 20 | continue in month 60 | entry's `net_savings_at_20` = net savings; earlier rows without it validate | N/A |

</intent-contract>

## Code Map

- `backend/app/shared/engine/goals.py` -- extend: measures, `GoalsSection`, `GoalResult`, `GoalProgress`, `record_month_end`, `check`, `progress`, `percent`. `net_savings` keeps its signature (`phone/engine/messages.py:99` calls it).
- `backend/app/shared/engine/kernel.py:88-117` -- add `("goals", GoalsSection, CORE_SECTION_ORDER + 8)` to `KERNEL_SECTIONS`; add `(CONTINUE, KERNEL_STEP, "record_month_end")` after `close_month` and `(AFTER_LAST, KERNEL_STEP, "goal_check")` before `ending`; fix the comment at :93 (the check is 3.6's).
- `backend/app/shared/engine/pipeline.py:99-108` -- `_kernel_step` runs the two steps; `ctx.facts`/`ctx.config` feed `check`. Update the docstring.
- `backend/app/shared/engine/content_model.py:999-1048, 1127-1260` -- `MONEY_GOAL_PLACEHOLDERS` (`goal.heading: {goal}`, `goal.lowest`/`goal.buffer_rule: {month}`, `goal.before_plan: {percent}`, the rest empty) into `REQUIRED_TEXT_KEYS["money"]`, the kind's union and `TEXT_KEY_PLACEHOLDERS`.
- `backend/app/features/money/engine/view.py:281-303, 621-666` -- `GoalRowView`, `LifeGoalView`, `BankPart.life_goal`, `_life_goal(vctx, before, after)`; the start text lookup `library.text("start", f"goal_name.{goal}")`.
- `backend/app/features/money/tests/test_costs_engine.py:46-71` -- the stub-kernel pattern to copy for a new `test_goals_view.py` (stub `life_goal`, `experience_bought`).
- `backend/app/features/playtest/records.py:72-77, 147-154` -- set `net_savings_at_20` in `updated`; docstring. Tests: `playtest/tests/test_records.py`.
- `backend/app/shared/tests/engine_fixtures.py`, `backend/tests/content_fixtures.py` -- the 10 texts. `content/library/{v1,test-v1}/texts/T-230..T-239.yaml`.
- `backend/tests/{kernel_order.txt,state_schema.json}`, `openapi.json` (repo root) -- regenerate with `uv run python -m tests.test_kernel` and the openapi script 3.3 used.
- `frontend/src/app/(start)/penger/{Bank.tsx,Bank.module.css}` -- new `LifeGoal.tsx` after the accounts card; `LifeGoal.test.tsx`. `frontend/src/shared/api/schema.d.ts` (`npm run api:types`), `frontend/src/shared/test/fixtures/{envelopes.ts,views/*.json}`.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/shared/engine/{goals,kernel,pipeline}.py` + `shared/tests/test_goals.py` -- rule 13, the section, the two steps; tests for every engine row of the matrix, a month-loop run from 48 to after 60 on a test kernel, and a pre-3.6 document.
- [x] `content_model.py`, both fixture files, `content/library/*/texts/T-230..T-239.yaml` -- the texts.
- [x] `backend/app/features/money/engine/view.py` + `money/tests/test_goals_view.py` -- the card per goal, the window label, the bought stub, the after-plan marking.
- [x] `backend/app/features/playtest/records.py` + tests -- net savings at 20.
- [x] `backend/tests/` golden files, `openapi.json`, view fixtures (scratch Postgres if reachable, else CI).
- [x] `frontend/src/app/(start)/penger/*`, `shared/api/schema.d.ts`, fixtures -- the card with Vitest.
- [x] `ARCHITECTURE-SPINE.md` (section `goals`, the step names, partial-window detection, `debt` = 0 until Epic 7, floored percent), `EXPERIENCE.md` (bank life-goal card note), `epics.md` (3.6 Built note and the #299 AC), `deferred-work.md` (#299's 3.6 part done) -- record the decisions.
- [x] `.docs/implementation-artifacts/sprint-status.yaml` -- `3-6-see-how-close-i-am-to-my-life-goal: review`.

**Acceptance Criteria:**
- Given a life with goal 1 and 42 000 kr in net savings, when `/penger` is shown, then the card «Livsmål: Spare til noe stort» shows «42 %» beside the heading, a progress bar at 42, «Spart 42 000 kr» and «Målet 100 000 kr».
- Given goal 2 in month 55, when the bank is shown, then the measure is the lower of the lowest recorded month-end from 49 and today's available money, labelled «Lavest fra januar», with «Gjeld 0 kr».
- Given month 60 is continued, when the life completes, then `goals.goal_result` holds the same measure `progress` showed for an unchanged month, and the playtest entry has `net_savings_at_20`.

## Spec Change Log

- 2026-12-10, view model name: the bank's card is `LifeGoalCardView`, not `LifeGoalView`. The `life` slice already has a `LifeGoalView` (the start's goal), and two models with one name would collide in `openapi.json`'s schemas. Same fields as the intent. avgjort uten menneske 2026-12-10
- 2026-12-10, placeholders: the content check wants every placeholder listed in `lists.yaml`, so `goal` and `percent` are added there (v1, test-v1 and both fixture files), next to `MONEY_GOAL_PLACEHOLDERS`. avgjort uten menneske 2026-12-10
- 2026-12-10, `goals.py`'s shape: `check(state, facts, config)` stays pure, and the kernel step calls `store_check(state, facts, config)`, which writes its result to `goal_result`; `goal_result(state)` reads it (the spine's `state.goal_result`). The spine's `check(state, facts, content)` is now `config`, as the intent says, and the spine says so. avgjort uten menneske 2026-12-10
- 2026-12-10, `net_savings` is now `available_money + bsu`, so it subtracts `debt` (0 until Epic 7) as the intent's formula says; the signature is unchanged and Story 5.2's caller gets the same figures. avgjort uten menneske 2026-12-10
- 2026-12-10, goal 3 after the purchase: `progress`'s `target` is 0 (the check's), and the bar is 100 or 0. Goal 2's row label («Tilgjengelig» or «Lavest fra januar») is read from the section (`lowest_from_49`), not from a new `GoalProgress` field, so `GoalProgress` keeps the intent's fields. avgjort uten menneske 2026-12-10
- 2026-12-10, the goal name in the heading is the start's `goal_name.<goal>` rendered with the nickname (the start kind's only placeholder), as `life`'s view renders it. avgjort uten menneske 2026-12-10
- 2026-12-10, `tests/test_playtest_records.py`'s completed-life test expected `net_savings_at_20` to stay null; it now expects the bank's accounts summed (current + savings + BSU, no debt yet). A real-kernel test (`backend/tests/test_goals.py`) covers the v1 words of AC 1, the month-55 window of AC 2, and AC 3 for all three goals. avgjort uten menneske 2026-12-10
- 2026-12-10, frontend: the card is `penger/LifeGoal.tsx` after the accounts card; the bar's fill width and `aria-valuenow` are the view's `percent` (an inline width, as the wellbeing tile's bars), `aria-valuetext` is `percent_text`. The marking after the plan follows the mockup: «Etter planlagte aktiviteter» in ink inside a meta line, then `before_plan`. The fixture helper `bank()` in `envelopes.ts` keeps the dumped card when it changes balances (the bank tests that use it don't read the card); `withGoal` builds the other goals' cards from v1's words. avgjort uten menneske 2026-12-10

## Review Triage Log

### 2026-12-10 — Review pass
- Triage decisions: avgjort uten menneske 2026-12-10 (no frozen-block disagreement was found).
- verdicts: 29 findings — high 0, medium 0, low 18, false 11, maybe-false 0
- findings:
  - `[low]` `[patch]` (a499f83) (blind) Goal 3's month-56 purchase deadline isn't enforced in `check`/`progress`, and an unbought goal 3 after month 56 still fills toward the price — the purchase and its window are Story 5.4's (no purchase exists yet, so `experience_bought` can only become true inside 5.4's window); recorded in `deferred-work.md` for 5.4 with the card's "too late" state.
  - `[low]` `[patch]` (a499f83) (blind) Month 60 is a December: the BSU deduction books before `goal_check`, so the month-60 card and `goal_result` diverge once tax exists (6.5) — the comment at `after = state` in `money/engine/view.py` now says 6.1 builds `after` as the spine's copy (apply_plan, the December step, rule 8); `deferred-work.md` notes it for 6.1/6.5.
  - `[false]` `[reject]` (blind) The after-plan mark compares money, not the shown percent — the story's AC ties the mark to having planned payments («Given I have planned payments … shown after those payments and marked … with the figure before them beside it»), not to the percent changing; a plan can't move the BSU.
  - `[low]` `[reject]` (blind) A partial window is stored but the card still says «Lavest fra januar» — only development data stored before 3.6 can reach it (spine), and a new label branch is more than a direct correction.
  - `[low]` `[patch]` (a499f83) (blind) The spine's engine row kept the old `check(state, facts, content) → GoalResult(…)` sentence beside the new paragraph, and named neither `store_check` nor `goal_result` — the original sentence is edited in place.
  - `[low]` `[reject]` (blind) `epic-3-context.md` calls 3.3 done while `sprint-status.yaml` still has 3.3 at review — 3.3 is merged on main (e4a4ffc); this run must not change another story's status, and the context file is the epic's recompiled context, committed with the spec.
  - `[low]` `[patch]` (a499f83) (blind) T-237 «Nå må du unngå å gå i minus før du fyller 20.» states rule 13 wrongly (it only needs ≥ 0 at 20) — reworded in both libraries and the fixtures.
  - `[low]` `[reject]` (blind) `GoalResult` for goal 3 has target 0 and loses the price — an explicit decision in this spec (the check's own target); Story 4.4 reads the price from config.
  - `[low]` `[reject]` (blind) An unknown or missing goal gives `goal_result = None` silently — every start requires `life_goal`, so it can't be reached in play; a raise adds a guard for an unshown state.
  - `[low]` `[reject]` (blind) Goals 2, 3 and the plan mark have no real-engine frontend fixture — new seed scenarios are more than a direct correction; the engine side is tested on the real library and the component on hand-built cards.
  - `[low]` `[patch]` (a499f83) (blind) The real-library test skipped goal 2's note — `backend/tests/test_goals.py` now asserts the v1 T-236 sentence with «januar».
  - `[low]` `[patch]` (a499f83) (edge) Month-60 December BSU deduction before the check — same root cause as the blind month-60 finding; patched there.
  - `[low]` `[reject]` (edge) Goal 3 unbought shows 100 % while `check` says not reached — this is the story's AC («available money against the experience price until it is bought»); 5.4 adds the buy action and the "can afford" state (noted in `deferred-work.md`).
  - `[false]` `[reject]` (edge) Goal 2 at 100 % with debt > 0 — `debt()` is the constant 0 until Epic 7, so the trigger can't occur; noted for Epic 7 in `deferred-work.md`.
  - `[false]` `[reject]` (edge) «Lavest fra januar» shows today's figure when it is below the recorded lowest — that figure *is* the lowest since January (FR-9c: the lowest so far, with this month's after-plan figure, spine AD-4).
  - `[low]` `[defer]` (edge) A life completed before 3.6 loads with `goal_result` None, which Story 4.4's ending will read — 4.4 isn't built and no ending reads it yet; deferred to 4.4 (frontmatter `deferred`, `deferred-work.md`).
  - `[low]` `[patch]` (a499f83) (edge) The after-plan progress uses the before-state's facts — today `after = state`; the comment now tells 6.1 to pass the copy's `merged_facts`.
  - `[false]` `[reject]` (verification-gap, other) The plan mark can show the same percent before and after — same claim as the blind after-plan finding; refuted there.
  - `[low]` `[reject]` (intent) No real-app test at `/penger`; goals 2, 3 and the plan mark in Vitest use hand-built cards — Playwright is out of scope for this run; same as the blind fixture finding.
  - `[low]` `[reject]` (intent) Recording over real continues 49-60 is tested only on a test kernel — that kernel runs the real pipeline and `goals.py`; a 60-month real-kernel run adds time for no new path.
  - `[false]` `[reject]` (intent) «The same function the check after month 60 runs» is two functions — the spine names `progress` and `check` as two functions; they share each goal's measure function, and the month-60 tests show equal measures.
  - `[false]` `[reject]` (intent) The after-plan mark can't trigger in production — the AC is about Story 6.1's planned payments; the branch is built and tested with a lower after-state, as the intent asks.
  - `[false]` `[reject]` (intent) Debt is a constant 0 — debt balances don't exist until Epic 7, which the story's Never list excludes.
  - `[low]` `[patch]` (a499f83) (intent) Goal 3's month-56 deadline isn't checked — same root cause as the blind deadline finding; patched there.
  - `[false]` `[reject]` (intent) «Upgraded to this schema» has no `STATE_SCHEMA` bump — the section's defaults load an older document, the partial window is inferred, and the spine and epics say so; a bump is in this spec's Never list.
  - `[false]` `[reject]` (intent) The percent is floored, not just clamped — floor keeps 100 % for a reached target (rule 13: equal counts) and agrees with 5.2's threshold rule; recorded in the spine.
  - `[false]` `[reject]` (intent) The card sits after the accounts, not below the savings target — the savings target (9.5) doesn't exist; EXPERIENCE's new row records the placement.
  - `[false]` `[reject]` (intent) The playtest record's net savings at 20 isn't in 3.6's original AC — #299 asks 3.6 to fill it, and the AC is added to 3.6 in `epics.md` in this branch.
  - `[low]` `[reject]` (intent) `epic-3-context.md` vs `sprint-status.yaml` on 3.3 — same as the blind finding; rejected for the same reason.

## Design Notes

Detecting the partial window from `lowest is None` at a close after 49 needs no upgrade step: every close from 49 records, so a missing value there can only mean the section was absent when month 49 closed.

`check` and `progress` share one measure function per goal, so the bar and the verdict after month 60 cannot drift (FR-9c «worked out the same way»).

## Verification

**Run 2026-12-10:** against a scratch Postgres database (`lifemode_s36` on `lifemode-db-1`, port 55432; created for this run, its `_test` and `_test_seed_*` databases dropped with it after): the whole backend suite without `test_playtest_export` before the fixtures were regenerated gave 1884 passed and 4 failed (the 3 stale-fixture `test_seed` tests, and `test_month_p90`, a timing bound that passed on its own rerun). After `seed` and `dump-view-fixtures`, the spec's backend command plus `tests/test_goals.py`, `test_playtest_records.py` and `test_seed.py` gave 1097 passed; `ruff check`, `ruff format --check` and `lint-imports` pass. Frontend: `typecheck`, `lint`, `prettier --check`, `api:check` and the whole Vitest suite (721 passed).

**Commands:**
- `cd backend && uv run pytest -q app/shared app/features/money app/features/life app/features/phone app/features/playtest tests/test_kernel.py tests/test_content_check.py tests/test_content_loader.py tests/test_openapi.py && uv run ruff check . && uv run ruff format --check . && uv run lint-imports` -- expected: all pass (`test_playtest_export` is excluded, #340).
- View fixtures: only against a scratch database (e.g. `lifemode_s36` on the local Postgres at 127.0.0.1:55432), created and dropped by this run.
- `cd frontend && npm run typecheck && npm run lint && npx vitest run "src/app/(start)/penger" src/shared && npm run api:check` -- expected: all pass.

**Working rules for this run:**
- Work only in the worktree `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe\.claude\worktrees\story-3.6` (branch `story/3.6-livsmaal`), with absolute paths. Never touch the main checkout or other worktrees. Story 3.4 is changing `ledger.pay()` in another worktree at the same time: keep out of `ledger.py`'s payment code.
- Commit after each Execution task, so nothing is lost; the spec file goes in with the code. Messages start `Story 3.6: ` with a short Norwegian description and end with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Never push, open a PR or merge.
- Run only the tests this story touches (the commands above). No docker compose, Playwright or full suite. `test_playtest_export` fails on Windows (#340): ignore it. A missing `.env` is fine.
- Postgres tests and the view fixtures: a scratch database on the running `lifemode-db-1` container (127.0.0.1:55432; read its credentials from `docker inspect lifemode-db-1`), created for this run and dropped after, never the dev database `lifemode`. If that takes more than a few minutes, leave those tests to CI and say so.
- Decide open questions yourself from the PRD, spine, UX and ruleset, and record each choice and why in the Spec Change Log (dated 2026-12-10, «avgjort uten menneske 2026-12-10»). Don't stop for questions.

## Auto Run Result

Status: done

**Summary.** Rule 13 is built in the kernel's `goals.py`: `debt` (0 until Epic 7), `available_money`, `net_savings`, the buffer measure, a floored 0-100 `percent`, `record_month_end` (kernel step after each close from month 49, with the partial window inferred from a missing value), `check`/`store_check` (kernel step `goal_check` after month 60, before the ending) and `progress`, in a new kernel section `goals` with defaults (no `STATE_SCHEMA` bump). The bank shows a life-goal card after the accounts: «Livsmål: <mål>» with the percentage, a `role="progressbar"` bar, rows per goal («Spart», «Tilgjengelig» / «Lavest fra januar», «Målet», «Gjeld»), the buffer rule or the bought sentence, and the «Etter planlagte aktiviteter» / «Før planen: N %.» mark from one `after = state` spot Story 6.1 fills. The playtest record stores `net_savings_at_20` when the life completes (#299).

**Files changed (main ones).**
- `backend/app/shared/engine/{goals,kernel,pipeline,content_model}.py` — rule 13, the section, two kernel steps, the goal text keys and placeholders.
- `backend/app/features/money/engine/view.py` — `LifeGoalCardView`, `GoalRowView`, `bank.life_goal`.
- `backend/app/features/playtest/records.py` — net savings at 20.
- `content/library/{v1,test-v1}/texts/T-230..T-239.yaml`, both `lists.yaml` (placeholders `goal`, `percent`), both fixture files.
- Tests: `shared/tests/test_goals.py`, `money/tests/test_goals_view.py`, `backend/tests/test_goals.py`, `playtest/tests/test_records.py`, `tests/test_playtest_records.py`; golden `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts`, the 9 view fixtures.
- `frontend/src/app/(start)/penger/{LifeGoal.tsx,LifeGoal.test.tsx,Bank.tsx,Bank.module.css,BankStatus.test.tsx}`, `shared/test/fixtures/envelopes.ts`.
- Docs: `ARCHITECTURE-SPINE.md`, `EXPERIENCE.md`, `epics.md` (the #299 AC and a Built note), `deferred-work.md`, `epic-3-context.md`, `sprint-status.yaml` (3.6 → review).

**Review.** 29 findings: 7 patched (all low; a499f83: T-237 wording, the spine's engine row, the after-plan comment, `deferred-work.md` notes for 5.4/Epic 7/6.1/6.5/4.4, the v1 note assertion), 1 deferred (4.4: a life completed before 3.6 has no `goal_result`), 21 rejected with reasons in the Review Triage Log (11 false, 10 low).

**Follow-up review recommended:** false — only low entries were patched, all documentation or test assertions.

**Verification.** Backend: `pytest` on `app/shared`, `money`, `life`, `phone`, `playtest`, `test_kernel`, `test_content_check`, `test_content_loader`, `tests/test_goals.py` → 1041 passed (one `test_content_loader` case needs DB settings); against a scratch database (`lifemode_s36v`, created and dropped): `test_openapi`, `test_goals`, `test_playtest_records`, `test_seed`, `test_game_api`, `test_isolation`, `test_costs` → 250 passed; `content check` passes; `ruff check`, `ruff format --check`, `lint-imports` pass. Frontend: `typecheck`, `lint`, Vitest on `penger` and `shared` (376 passed), `api:check` in sync. The implementer's full scratch-DB run gave 1884 passed before the fixtures were regenerated; `test_month_p90` failed once on timing and passed on rerun. Not run locally: docker compose, Playwright, the full suite (CI).

**Residual risks.** The seeded lives end with a negative current account until Story 3.4, so their dumped cards show 0 %. The T-230–T-239 texts are drafts. Goal 3 can't be bought until 5.4, so a goal-3 player's bar can reach 100 % without the goal being reached (deferred to 5.4).

