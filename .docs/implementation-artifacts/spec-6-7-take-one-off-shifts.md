---
title: 'Story 6.7: Take one-off shifts'
type: 'feature'
created: '2026-12-11'
baseline_commit: 'fc194c54c00df36e22e9fdc63b84518350895a49'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-6-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-6-6-ask-for-more-or-fewer-hours-and-take-extra-shifts.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** A player with a job can't take a one-off shift: the employer offers none, the plan's Jobb filter says «Ingen vakter denne måneden.», the job view lists none, and no income step pays one (FR-47, FR-52, FR-21, FR-36, FR-56, NFR-4, NFR-7; rules 1, 2, 3, 8, 10, 12; worked example 29a-e; AD-4, AD-6, AD-8, AD-9, AD-13, AD-16, AD-21; UX-DR14, UX-DR19, UX-DR40).

**Approach:** `work` draws up to 2 of config's one-off shifts each month a job runs (not month 60), stores them, and lets the player place one on a free evening with a new plan action. The pay is rounded once when placed and stored; next month's income step pays it with the wage (taxed there), under its own system cause. The plan's Jobb filter and the job view list the month's shifts.

**Decisions (taken without a human, 2026-12-11, from the PRD, the Rule Set, the spine and the caller's brief):**
- **Catalogue in config, not `library/shifts/`.** `figures.yaml` gets `one_off_shifts` (rows `{id, hours, age: {from, to}}`, ids from the code's `ShiftId` like `JobOption`) and `one_off_shifts_per_month` (2), after 6.6's keys; names are `work` texts `shift.<id>` (required keys). Why: a `shifts/` folder needs `shared/content` (loader, check), which this story may not touch while 8.11 builds there; jobs already follow this pattern (hours in config, names in texts). The spine's layout line and the PRD addendum's schema get an «as built» note. Flags and a per-shift version aren't modelled (no content needs flags; the config version pins the catalogue; placed shifts store hours and pay).
- **Drawn in a `work` month step, not a selection proposer.** `one_off_shifts` (slot `income`, order 30, after 6.6's 20): when a job runs in M and M < 60, it draws `min(per_month, eligible)` shifts without replacement among the shifts whose age range holds the age in M, sorted by id, one draw key per slot (`one_off_shift:<slot>`, `draws.py`), and stores `ShiftOffer{month, shift, hours}`. Why: AD-6 gives the draw to the unit that applies it, 6.6 drew its extra-shift offer the same way, and the selection step and pipeline stay untouched while 7.4, 8.11 and 9.4 build in parallel. Story 6.7's «Extension points» and spine AD-8 get an «as built» note. No fact or proposer is added (fact-order 73-79 and message-order 33-39 stay free).
- **Placing** `place_shift{shift, slot?, plan_version}` (`plan_action=True`, this month): refuses `wrong_step`, then `invalid_option` when: not one of this month's offers, already placed, no job runs in M, month 60, no free evening (or `slot` not free), or this month's hours with it pass rule 10's cap (`job twelfths + summer job twelfths paid in M + 12 × (placed shift hours + hours) > 12 × monthly_cap(M)`: 52 h in grunnskole, 173 h after). It stores `PlannedShift{slot, shift, hours, pay}` on the month's plan with `pay = round_half_up(hours × hourly_rate(M))`. `remove_activity{slot}` also removes a shift; `repeat_plan` never repeats shifts.
- **Evenings:** shifts and activities share the month's evenings (fixed when it opened: shift hours never enter the wage record's twelfths, so rule 12's free time ignores them). «n planlagt», `free`, the recap and the Plan dot count both; «Aktivitetene koster» counts activities only (FR-52).
- **Paying:** the income step of M+1 pays the stored pays of M's placed shifts, also with no job running then (a quit in M), as one `ledger.receive` `in/wage` under the new system cause `one_off_shift`, and adds them to M+1's `WageRecord.amount` (not its twelfths), so tax (rule 3), rule 8's facts and spending read them in the month paid. Month 60 has no income step after it, so month 59's shifts are the last paid.
- **Cause link (FR-36):** the system cause `one_off_shift` (its explain texts `system.one_off_shift`/`share.one_off_shift`), not a choice record. Why: a new choice-record kind needs `year` and `explain` to name it (both off-limits here, as in 6.6); recorded in `deferred-work.md` and the spine's AD-9 note.
- **Views:** `plan.shifts` (each: id, title, meta «6,5 t · +906 kr lønn i januar», pay, placed, locked_reason: turn lock, then full evenings, then «For mange timer: du kan jobbe høyst 52 t i oktober.»), `PlanEveningView.shift` for a shift's evening (title and the same meta); `job.shifts` («Vakter du kan ta i november» and rows with `placed`), null with no offers this month. Words are view constants (as 6.1/6.3/6.6).
- **Frontend:** Jobb filter lists the shifts with «+ Legg til» or the placed check; a shift's evening has the × (`remove_activity`); /jobb lists them with «Til planen» (link to `/plan#jobb`, which opens Plan with Jobb pressed) or the chip «I planen».
- **Texts:** T-480–T-489 reserved on #294; uses T-480–T-485 (explain 2, shift names 4). Content ids M-065… unused.

## Boundaries & Constraints

**Always:** `work` imports no slice; hours compared exactly in twelfths; pay rounded once per shift through rule 2's function; every figure config (both configs, both fixture sets; new keys after 6.6's block); every registration in `kernel_order.txt`; new state fields defaulted (no upgrade step); OpenAPI client regenerated with the project's command.

**Never:** belongings, explain code, `shared/content`, `cli.py`, `kernel.py`, `selection.py`, `pipeline.py`; a choice record for a shift; shift hours in free time, evenings or a wage record's twelfths; repeating shifts; shifts in month 60.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 29a/a2 | 10 h job, month 36 (17), «Varetelling» 6.5 h placed | stored pay 906; month 37 receives 8 452 + 906 = 9 358 | — |
| 29b | year 4 wages 124 829 + 906 | year 4 tax 6 521 (not 6 295); rule 8 counts 906 in month 37 | — |
| 29c | month 10 (15), 10 h, two 4 h shifts | both fit (616 ≤ 624), 546 + 546 = 1 092 in month 11 | third: `invalid_option` |
| 29c2 | month 56, 37.5 h, 6.5 h shifts | first fits, 1 268 in 57 | second refused; at 40 h none fits |
| 29d | 29c with both placed | free time 80, 4 evenings, 2 free | — |
| 29e | month 59 shift; month 60 | paid in 60; none drawn in 60 | place in 60: `invalid_option` |
| Quit | shifts placed, job quit in M | paid at M+1 as stored | — |
| Full | no free evening | — | `invalid_option`; view lock FULL_TEXT |
| No job | no job runs in M | no shifts drawn; Jobb says «Du har ingen jobb ennå.» | `invalid_option` |

</intent-contract>

## Code Map

- `backend/app/shared/engine/content_model.py` -- `ShiftId`, `OneOffShift`, `ConfigFigures.one_off_shifts`/`one_off_shifts_per_month` + `_shifts_ok`; `WORK_TEXT_KEYS` + `shift.<id>`.
- `backend/app/shared/engine/draws.py` -- `one_off_shift_key(slot)`.
- `backend/app/shared/engine/ledger.py:145 SYSTEM_CAUSES` -- add `one_off_shift` (after `tax`).
- `backend/app/features/work/engine/section.py` -- `ShiftOffer`, `PlannedShift`, `MonthPlan.shifts`, `WorkSection.shift_offers`.
- `backend/app/features/work/engine/shifts.py` (new) -- draw step, `PlaceShiftAction`, pay, cap check, lookups.
- `backend/app/features/work/engine/plan.py` -- free evenings count shifts; `_with_plan` keeps shifts; `remove_activity` removes a shift.
- `backend/app/features/work/engine/income.py` -- pays last month's shifts.
- `backend/app/features/work/engine/plan_view.py`, `view.py` -- `plan.shifts`, evening `shift`, counts; `job.shifts`.
- `backend/app/features/work/contrib.py`, `backend/tests/kernel_order.txt`, `state_schema.json`.
- Content: `content/config/{v1,test-v1}/figures.yaml`, `content/library/{v1,test-v1}/texts/T-480…T-485.yaml`; fixtures `backend/app/shared/tests/engine_fixtures.py`.
- Frontend: `frontend/src/app/(start)/plan/Plan.tsx`, `frontend/src/app/(start)/jobb/Job.tsx`, `frontend/src/shared/api/messages.ts`; view fixtures; `openapi.json`, `schema.d.ts`; `frontend/e2e/one-off-shifts.spec.ts` (new).

## Tasks & Acceptance

**Execution:**
- [x] shared additions (content model, draws, ledger cause), configs, texts, fixtures.
- [x] `work`: section, `shifts.py`, plan, income, views, contrib; tests `work/tests/test_shifts.py` for every matrix row and the views.
- [x] goldens (kernel order, state schema), OpenAPI client, view fixtures.
- [x] frontend Plan and Job, vitest; e2e `one-off-shifts.spec.ts`.
- [x] docs: spine (AD-8, AD-9, layout, registrations), PRD addendum schema note, EXPERIENCE surfaces 15/16, epics «As built», `deferred-work.md`, `sprint-status.yaml` (`review`).

**Acceptance Criteria:**
- Given a job and this month's shifts, when the player opens /jobb, then «Vakter du kan ta i <måned>» lists each with «6,5 t · +906 kr lønn i januar» and «Til planen», which opens /plan with Jobb pressed.
- Given the Jobb filter, when the player places a shift, then an evening shows it with its hours and pay, the list shows the check, /jobb shows «I planen», and the next month's wage includes its pay.

## Spec Change Log

### 2026-12-14 — Fiks F6 (#529, Epic 6 retro R2)
- `/jobb`'s shift rows now carry `locked_reason` from the plan's own lock (`plan_view._shift_lock`, through `shift_locks`): the turn lock or «For mange timer: …». «Til planen» is then a locked pill with the reason under the row's meta line. Full evenings lock nothing on /jobb, since the plan is where an activity is removed to make room. Why: the link sent the player to shifts the plan refused (401 of 1 936 rows in the retro's simulation). Spec: `spec-fiks-f6-vakt-laast-grunn.md`.

- 2026-12-11 (implementation): restocking is 4 t, not 3 t, so the four shifts hold worked example 29c's two 4 h shifts at 15 (the source's other lengths are tuning values; the PRD addendum note says so). The grunnskole cap check covers every shift offered at 15 or 16 (`GRUNNSKOLE_LAST_AGE`), not only from 15. `plan._with_plan` became the public `with_plan` (keeps the month's shifts unless given), so `shifts.py` writes the plan through the one function. The kernel's handler test (`tests/test_kernel.py`) and the API's one-valid-request test (`tests/test_game_api.py`) gained a `place_shift` member with a prepared job and offer. /plan#jobb is read with `useSyncExternalStore` (see the review log).

## Review Triage Log

### 2026-12-11 — Review pass (inline)
- verdicts: 11 findings — high 0, medium 1, low 7, false 3
- Note: the four layers (blind hunter, edge-case hunter, verification gap, intent alignment) were run inline by the build agent, not by subagents: this harness runs subagents in the background only, and a fresh one would start in the main folder, which the caller forbade touching. Same for step 3's implementation.
- findings:
  - `[medium]` `[patch]` (edge case) /plan#jobb read the hash in a lazy `useState`: after «Til planen»'s client navigation the router writes the new URL in the commit, after the plan's first render, so Jobb would not be pressed — the hash is read with `useSyncExternalStore` (re-read after the commit), and the player's own pick wins once made.
  - `[low]` `[patch]` (verification gap) `test_kernel.py`'s handler test didn't list `place_shift` — added with a prepared job and offer in month 1.
  - `[low]` `[patch]` (verification gap) `test_game_api.py`'s one-valid-request-per-member test didn't list `place_shift` — added.
  - `[low]` `[patch]` (verification gap) no vitest for the Jobb filter's shifts, the shift's ×, the lock or /jobb's rows — added in `Plan.test.tsx` and `Job.test.tsx`.
  - `[low]` `[patch]` (edge case) e2e strict mode (the caller's note on 6.6's «Du sa ja takk.» twice): every locator in `one-off-shifts.spec.ts` is scoped to its region, list or evening.
  - `[false]` (intent) the recap's «Planlagt» row might count activities only — `build_plan_row` counts the shifts too (they take an evening).
  - `[low]` `[defer]` (intent) «linked to the shift as its cause»: a placed shift writes no choice record, so its pay is `system:one_off_shift` — `deferred-work.md`, as 6.6's answers.
  - `[low]` `[defer]` (intent) the PRD addendum's shift schema (version, flags, source, description) isn't modelled; the shifts are config rows — `deferred-work.md` and the addendum note.
  - `[low]` `[reject]` (blind) the job card's «timer denne måneden» leaves the shifts out — it is the job's own hours (rule 10's twelfths); the shifts are listed in their own card with their hours.
  - `[false]` (blind) `repeat_plan` never places last month's shifts — by design: the shifts are drawn for each month, and «Samme kvelder» repeats activities (spec Design Notes).
  - `[false]` (edge case) `live.py` rewrites the month's plan at continue and could drop the shifts — it uses `model_copy`, which keeps them; 29a's test pays the shift after continue.

### 2026-12-11 — /code-review on PR #408
- verdicts: 3 findings — high 0, medium 1, low 2 (two of them in Story 6.6's code, fixed here since 6.7 builds on it)
- findings:
  - `[medium]` `[patch]` An open extra-shift offer whose `room_terms` is None (an hours yes this month used the room) fell back to the offered terms: status `open`, «Ja takk» live and the Jobb dot on, but a yes is `invalid_option` — `_work_offer` now locks both answers with «Ekstravaktene får ikke plass ved siden av timene du har fra neste måned.», shows no preview or summer warning, and `dot` counts only open cards with no lock (`test_offers.py::test_an_open_extra_shift_card_with_no_room_is_locked_and_gives_no_dot`).
  - `[low]` `[patch]` An hours yes after an extra-shift yes in the same month didn't keep rule 10 with the extra shifts (`weekly_in` capped silently, so the card showed hours not paid) — `offers.accepted` (now with `config`) cuts the extra shifts running from next month to the room the new hours leave, and ends them after the month when none is left (`test_an_hours_yes_after_an_extra_shift_yes_keeps_rule_10`).
  - `[low]` `[patch]` Next month's previews (`_preview`, used by every job, quit, summer, offer and end preview) left out the one-off shifts placed this month, which next month pays — `_preview` adds `income.shift_pay_for(work, month)` to the wage before tax and spending; free time is unchanged (`test_shifts.py::test_next_months_previews_count_the_shifts_placed_this_month`).

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports` -- clean
- `cd backend && uv run pytest app/features/work app/shared -n auto` -- pass
- `cd backend && uv run python -m app.cli content check` -- 0 errors
- `cd frontend && npm run lint && npm run typecheck && npx vitest run "src/app/(start)/plan" "src/app/(start)/jobb" src/shared` -- pass

## Auto Run Result

**Status:** done (2026-12-11): implemented, reviewed inline (four layers), review patches applied, committed on `story/6.7-enkeltvakter`.

**Built:** `work/engine/shifts.py`: the income-slot month step `one_off_shifts` (order 30; draws `one_off_shifts_per_month` shifts by age under `one_off_shift:<slot>` into `work.shift_offers`, with a job running and before month 60) and the plan action `place_shift{shift, slot?, plan_version}` (offered, free evening, rule 10's cap with the job's, the summer job's and the month's other shifts' twelfths; pay rounded once at the month's rate and stored in `MonthPlan.shifts`). `remove_activity` removes a shift, `repeat_plan` skips them, and the next `income` pays them under the new system cause `one_off_shift` (in the `WageRecord`'s amount, not its twelfths). Views: `plan.shifts`, each evening's `shift`, `job.shifts`. Config `one_off_shifts` (4 rows) and `one_off_shifts_per_month` (2) after the 6.6 block, checked in `_shifts_ok`. Texts T-480–T-485 (T-486–T-489 unused). Frontend: Jobb filter with shift rows, shift evenings with ×, /plan#jobb, /jobb's card with «Til planen» / «I planen»; e2e `one-off-shifts.spec.ts`.

**Files:** backend `work/engine/{shifts.py (new),section.py,plan.py,plan_view.py,income.py,view.py}`, `work/contrib.py`, `work/tests/test_shifts.py` (new); `shared/engine/{content_model.py,draws.py,ledger.py}`, `shared/tests/engine_fixtures.py`; `tests/{kernel_order.txt,state_schema.json,test_kernel.py,test_game_api.py}`; both configs and both libraries' texts; frontend `plan/{Plan.tsx,Plan.test.tsx}`, `jobb/{Job.tsx,Job.module.css,Job.test.tsx}`, `shared/api/{messages.ts,schema.d.ts}`, view fixtures, `e2e/one-off-shifts.spec.ts` (new); `openapi.json`; spine, PRD addendum, EXPERIENCE, epics «As built», `deferred-work.md`, `sprint-status.yaml`.

**Review:** 11 findings (1 medium): 5 patched, 2 deferred, 1 rejected, 3 false. Follow-up review: not recommended (the medium is a small client fix with a test).

**Verified:** `ruff check`, `ruff format --check`, `lint-imports`, `content check` (0 errors); `pytest app/features app/shared` and `tests/test_kernel.py`; DB-backed `test_game_api`, `test_openapi`, `test_refusals`, `test_seed` against a scratch database on 127.0.0.1; OpenAPI regenerated with the project's command, `api:types`; frontend eslint, typecheck, prettier, vitest (plan, jobb, shared). Not run locally: Playwright (CI).

**Residual risks:** the e2e writes the job and offer with psql and hasn't run yet; the shift names, lengths and count are drafts and tuning values for the group; placed shifts make no choice record (deferred).
