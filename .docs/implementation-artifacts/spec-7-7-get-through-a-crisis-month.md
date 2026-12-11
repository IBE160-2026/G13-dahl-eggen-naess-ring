---
title: 'Story 7.7: Get through a crisis month'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_revision: 'e973951d9725c60fa792aebc34c94d65fcab468a'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/.docs/implementation-artifacts/epic-7-context.md'
warnings: [oversized]
deferred:
  - summary: >-
      The per-trigger crisis gate (#406) is a report line only, not a failing gate.
    evidence: |-
      The gate list is `check_runner.GATE_KINDS` in shared/content, which this story must not touch; the content check reports «crisis events per trigger and age» instead (v1: every trigger and age fits).
    location: >-
      backend/app/shared/content/check_runner.py
    severity: medium
  - summary: >-
      The gift-count check is skipped for a library with crisis events.
    evidence: |-
      The loader keeps only Event/GiftEvent in the check context, so a CrisisEvent in the library skips that check; the fix is in shared/content, outside this story.
    location: >-
      backend/app/shared/content (loader, check context)
    severity: medium
  - summary: >-
      «i-gjeld»'s targets are not hard-asserted by a test; test_seed reports an examiner scenario's misses as WARNINGs.
    evidence: |-
      A pure replay test like test_savings_cover's for «nesten-18» would assert that Jonas stops one continue before a crisis month (month 17 with −160 kr on v1 after the Story 8.6 and 8.7 merges; it moves with content) and check `crisis.check.status`.
    location: >-
      backend/app/features/credit/seeds.py
    severity: medium
  - summary: >-
      The crisis end screen leaves out savings and is computed live, so actions later in the same month change its lines.
    evidence: |-
      crisis_view compares the run's start snapshot (current, overdue, card, net debt) with the state now; a savings line needs a new crisis text key in v1 and test-v1.
    location: >-
      backend/app/features/credit/engine/crisis_view.py
    severity: low
  - summary: >-
      A duplicate crisis option id is caught only at runtime, and three id lists can drift (CrisisOptionId, section.CrisisStepOption, CrisisEngineOptions).
    evidence: |-
      all_options raises KernelError on a duplicate when a step is built, not when the kernel is built; the three lists are separate literals.
    location: >-
      backend/app/shared/engine/crisis_options.py
    severity: low
  - summary: >-
      Gaps in the seeded-run coverage: CAREFUL_CRISIS never takes withdraw_bsu or take_job, and crisis stress is not checked end to end.
    evidence: |-
      The careful policy's order in seeded_runs.py is ask_family, card_off, lower_spending, extra_shifts, sell, ignore; the unit tests cover the other options.
    location: >-
      backend/app/shared/content/seeded_runs.py
    severity: low
  - summary: >-
      A content gap changes the rules (the cooldown starts with no crisis event), and CRISIS_TRIGGER_AGES is hard-coded.
    evidence: |-
      Recorded in the Spec Change Log; v1 covers every trigger and age, so no player meets the gap today.
    location: >-
      backend/app/features/credit/engine/crisis_month.py
    severity: low
  - summary: >-
      The card warning's (i) info sheet is computed in the crisis step's warning but not rendered.
    evidence: |-
      CrisisStep.tsx renders the warning's rows, not its info button and sheet; the card warning has them (CardWarning.tsx), so the code can be reused.
    location: >-
      frontend/src/features/credit/CrisisStep.tsx
    severity: low
  - summary: >-
      When asking family clears every trigger, the crisis ends solved and family's answer (loan or gift) is not shown.
    evidence: |-
      The end screen lists «Du valgte: Spør mamma om hjelp» and the money lines, not the answer itself; the loan shows on the card page.
    location: >-
      frontend/src/features/credit/CrisisEnd.tsx
    severity: low
---

<intent-contract>

## Intent

**Problem:** Since Story 7.5 a due crisis month that survives its opening recheck opens as an ordinary month: no crisis event, no steps, no way to fix it, no crisis stress, and the content check's seeded runs stop at a crisis. Story 7.7 builds the crisis month itself (FR-32b, FR-32c; FR-31's collision; FR-27 in crisis months) and the kernel points it needs.

**Approach:** The kernel gets two generic, additive points, the crisis options and the after-action hooks, and the selection step a `crisis` kind first in `EVENT_ORDER`. `credit` owns the crisis: its proposer picks the crisis event, its action `crisis_choice{option}` takes a step, its after-action hook applies rule 8's money-in order and the recheck that ends the crisis, and its `crisis` view part shows the step and the end screen. `money`, `work` and `belongings` register their crisis options in their own slices. Frontend: a Hjem crisis gate and end screen. Seeds, seeded-run policy, starter content and e2e follow.

IDs: FR-32a, FR-32b, FR-32c, FR-31, FR-27, FR-33, FR-41, FR-46c, FR-49; NFR-6, NFR-7, NFR-8; AD-4, AD-6, AD-7, AD-8, AD-9, AD-13, AD-16, AD-21; UX-DR26, UX-DR27. Issues: #384, #406 (policy part), #434, #413 (read only). Reserved IDs (posted on #294): T-740–T-779, E-130–E-139, M-150–M-159.

## Boundaries & Constraints

**Always:**
- `backend/app/shared/engine/kernel.py` changes **only by additions** (Story 7.7 is the only Pakke C story that touches it). The exact additions are listed under Design Notes; record them in the Spec Change Log if they differ.
- After-action hooks are generic (Story 9.5 uses them next): `(order, after_action(state, action, ctx) -> state)`, run by `pipeline.apply()` after every **slice** action handler succeeded (never after start, continue or end early, never when the handler refused), each with a fresh `KernelContext` of the state it runs on, each checked with `check_sections` against its owner.
- «Selg mopeden» lives in a **new file** in `belongings` (`backend/app/features/belongings/engine/crisis.py`) and is registered with **one line** in `belongings/contrib.py` (a `register_crisis_options(builder)` call that adds the effect handler and the provider). Nothing else in `belongings` changes.
- Crisis facts use orders 121–129. Text IDs T-740–T-779, events E-130–E-139, messages M-150–M-159 only.
- Every amount is `int` kroner, every draw keyed and stored first (AD-6), every balance change through `ledger.py` (AD-9), every refusal before any write and with its own test (NFR-7, `null` and omitted fields tested apart).
- New texts are drafts (NFR-8): one file per text, kind `crisis`, comment «(Story 7.7.) A draft the group may polish.»; list them in the PR for the approval issue.
- Commit messages start with `Story 7.7: ` (Norwegian description). Commit this spec with the code. Push `story/7.7-krise`; do not open a PR.

**Never:**
- Don't touch `backend/app/shared/content/` (loader, check, check_runner), `backend/app/cli.py`, content for years 1–3 (Stories 8.6–8.8), other stories' events, `sprint-status.yaml`, or shared e2e files.
- Don't hand-edit `openapi.json`, `frontend/src/shared/api/schema.d.ts`, `backend/tests/kernel_order.txt`, `backend/tests/state_schema.json` or the view fixtures: regenerate them (commands under Verification).
- No payment plan (Story 7.8), no card-warning library item (#413), no D-disclosure triggers (#426).
- No separate `credit` continue guard: `life`'s `choice_guard` (order 20) already refuses continue while `pending` isn't `none`, so the new `crisis_step` pending row gives `409 cannot_continue` (reason `crisis_step`). Record this in the epics/spine as built.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Crisis opens | month M due, a trigger true at the opening recheck | `selection.crisis` stores the event (no `selection.event`), `pending` `crisis_step`, crisis stress (`crisis_rise`) in M's rule 12 | — |
| Event choice | below_zero + debt true, events for both, age fits | event for `below_zero` (rule 8 order); among fitting ones the one seen longest ago (never seen first), ties drawn under `selection_key("crisis")`, stored | — |
| Fallback | no event fits the most urgent trigger | next true trigger's event, then a `general` one; none at all: the month opens ordinary (no crisis run, no stress) and the content check's report names the gap | — |
| Card warning same month | warning due in M and M is a crisis month | crisis takes the month; its step view shows the warning's figures first; no warning event this or next month | — |
| Step | `crisis_choice{option}` offered and possible | option applied (effect handler or `credit`'s own), step count +1, then the hook rechecks | — |
| Solved | after a step or a money action no trigger is true | crisis ends `solved`; continue allowed | — |
| Ignore | `crisis_choice{ignore}` | ends `ignored` at once | — |
| Third step | 3 steps taken, a trigger still true | ends `used_up` | — |
| Repeat family | `ask_family` asked earlier in this crisis | shows the stored answer, moves nothing, uses no step | — |
| Money action in crisis | e.g. `transfer` savings→current, current ends > 0, card overdue > 0 | hook pays `min(current, overdue)` to the card (`internal/transfer`, card payment cause), then rechecks | — |
| Month 60 | crisis in month 60 | options landing in month 61 (lower spending, extra shifts, take job) not shown | — |
| Continue while open | `continue` | — | `409 cannot_continue`, reason `crisis_step` |
| Bad step | no open crisis / option not offered now / unknown / null / omitted | — | `409 wrong_step` (no crisis or setup) · `422 invalid_option` · `422 invalid_input` at the request |
| Event choice in crisis | `event_choice` / `answer_card_warning` / `ask_family` | — | existing refusals (`already_chosen`/`wrong_step`), never a 500 |

</intent-contract>

## Code Map

- `backend/app/shared/engine/kernel.py` -- registration tables; add the two points (Design Notes). `ContinueGuard`, `add_continue_guard` stay unused by credit.
- `backend/app/shared/engine/crisis_options.py` (new) -- `CrisisOptionId` Literal (`sell`, `extra_shifts`, `take_job`, `lower_spending`, `withdraw_bsu`, `payment_plan`, `card_off`, `ask_family`, `ignore`, in that order), `CrisisOption` model (`id`, `possible: bool`, `lands_month: int`, `effect: EffectRef | None`, `amount: int | None` = what it brings now, shown), `CrisisOptions = Callable[[BaseModel, Any], Sequence[CrisisOption]]`. Imports only `content_model`.
- `backend/app/shared/engine/context.py` -- add `crisis_options: tuple[CrisisOptions, ...] = ()` to `KernelContext` and `ViewContext`; `pipeline._context` and `view()` fill it from `kernel.crisis_option_providers`.
- `backend/app/shared/engine/pipeline.py:257` `apply` -- after a slice handler (and the plan-version bump), run `kernel.after_action_hooks` in order (life still `active`), fresh context each, `check_sections(kernel, before, after, hook.owner)`. `_kernel_step` passes `kernel.proposers(CRISIS)` to `select_month`.
- `backend/app/shared/engine/selection.py:130-139,553` -- `CRISIS = "crisis"` in `PROPOSER_KINDS`; `EVENT_ORDER = (CRISIS, CARD_WARNING, FOLLOW_UP, EVENT)`; `SelectionSection` gains `crisis: StoredItem | None = None` (defaulted: no schema bump); the crisis kind draws one index among the proposers' candidates (sorted by id) under `selection_key(CRISIS)` (draw store first) and stores it in `crisis`, `event` stays None, follow-ups pushed as for the warning (`_follow_ups_pushed`). Add `crisis_item(state, month) -> StoredItem | None`.
- `backend/app/shared/engine/view.py:116,382` -- `PENDING_PRECEDENCE` gets `("crisis_step", facts["crisis_open"])` after the setup rows, before `event`.
- `backend/app/shared/engine/facts.py` -- declare `crisis_open: bool = False`.
- `backend/app/shared/engine/wellbeing.py:339` `month_inputs` -- `crisis=` true when `selection.crisis` is stored for `month` (kernel data only).
- `backend/app/shared/engine/triggers.py` -- read-only reuse: `crisis_in`, `true_triggers`, `debt_line`, `TRIGGERS`.
- `backend/app/shared/engine/content_model.py:1363-1393,2039` -- add `CrisisEvent` (`type: crisis`) to `AnyEvent`; add crisis text keys to `CRISIS_PLACEHOLDERS`. The loader parses it through `AnyEvent` with no `shared/content` change (`check.py:167` adapter); `check_item` skips non-Event/GiftEvent items, so put the crisis rules in the model's validators.
- `backend/app/features/credit/engine/crisis.py` -- today: fact `net_debt_excl_family`, `apply_crisis_recheck`, `CrisisPart`. Extend, or split new code into `credit/engine/crisis_month.py` (proposer, action, hook, step/end views).
- `backend/app/features/credit/engine/section.py` -- `CreditSection` gains `crises: tuple[CrisisRun, ...] = ()`.
- `backend/app/features/credit/engine/family.py:170,199,256` -- reuse `ask(..., source=<crisis event id>, need, months)` and `take_money(..., FAMILY_CAUSE)`; `apply_ask_family` must refuse (not 500) while a crisis holds the month (it already says `already_chosen` when `open_event` is None).
- `backend/app/features/credit/engine/card.py:191` `apply_pay_card` -- the overdue arithmetic to reuse in the money-in hook.
- `backend/app/features/credit/engine/warning.py:87` `warning_bill`, `credit/engine/view.py` warning builder -- the warning's figures inside the crisis step.
- `backend/app/features/credit/contrib.py` -- register proposer (`crisis` 100), action, after-action hook, fact `crisis_open` (121), view part already `crisis`.
- `backend/app/features/money/engine/bsu.py:143`, `spending.py:63,114` -- BSU withdrawal (`ledger.withdraw_all`, `BSU_WITHDRAWAL_CAUSE`, close the record) and the next spending level; new `money/engine/crisis.py` with effect kinds `crisis_lower_spending`, `crisis_withdraw_bsu` and a provider.
- `backend/app/features/work/engine/offers.py:539-562` -- existing `extra_shifts` effect (lands month + 1); `work/engine/jobs.py:127` take-job logic; new `work/engine/crisis.py` with effect kind `crisis_take_job` and a provider offering `extra_shifts` and `take_job`.
- `backend/app/features/belongings/engine/moped.py:171,361,368` -- `resale_value`, `can_sell`, `apply_sell_moped` (records its own `option` choice and books the sale under it); new `belongings/engine/crisis.py` reuses them.
- `backend/app/features/life/engine/month.py:24` `choice_guard` -- gives `cannot_continue` for any pending; no change.
- `backend/app/features/credit/seeds.py` -- add the seed user; `backend/app/features/life/seeds.py:102` `seed_facts` keys (`balance`, `pending`, ...).
- `backend/app/seeded_runs.py:489` `next_action` -- answers `crisis_step`; `run_reports` (line 1320) -- add the crisis coverage report.
- `content/library/{v1,test-v1}/events/`, `texts/` -- starter crisis events and texts.
- `frontend/src/shared/gates/gateFor.ts`, `frontend/src/shared/api/store` (page session), `frontend/src/app/(start)/hjem/HjemStatus.tsx`, `frontend/src/features/credit/CardWarning.tsx` (pattern for the new `CrisisStep.tsx`, `CrisisEnd.tsx`).
- `frontend/e2e/kortvarsel.spec.ts` -- pattern: play the path through the API, then check the UI; new file `frontend/e2e/krise.spec.ts`.

## Tasks & Acceptance

**Execution:**
1. `kernel.py`, `crisis_options.py`, `context.py`, `pipeline.py`, `selection.py`, `facts.py`, `view.py`, `wellbeing.py` -- the kernel points, the `crisis` selection kind, `selection.crisis`, the `crisis_step` pending row and crisis stress, as in Code Map/Design Notes -- the generic base.
2. `content_model.py` -- `CrisisEvent`: `id`, `version`, `type: crisis`, `trigger: below_zero|missed_minimum|debt|general`, `title`, `text`, `mechanisms`, `age`, `teaching_point`, `lk20`, `source = []`, `steps: list[Text]` 1–3 (placeholder `owed` only), `engine_options` (one optional `Text` per `CrisisOptionId` except `payment_plan` may be absent; `ask_family` and `ignore` required; no digits in them), `endings{solved, ignored, used_up}`; validators: before 18 years only `below_zero` or `general` (`missed_minimum`/`debt` need `age.from` ≥ 18y0m). Add `LibraryVersion.crisis_events` (id order). New `crisis` text keys (step counter, owed line, lands now/later, the warning heading inside a crisis, end-screen lines, the end button, the family note reuse if needed) in `CRISIS_PLACEHOLDERS`.
3. `credit` -- `CrisisRun{month, event_id: str | None, version: int | None, start: CrisisSnapshot{current, savings, card, overdue, net_debt}, steps: tuple[CrisisStep{option, month}], ended: None|solved|ignored|used_up}`; `apply_crisis_recheck` appends a run (snapshot) when `crisis_in(state, month)` after the recheck; proposer (kind `crisis`, order 100): when `crisis_in` is set, the crisis events fitting `true[0]` and the age, else the next true trigger, else `general`, keeping only those whose last run month is oldest (never run first); action `crisis_choice{option: CrisisOptionId}` (`starts_next_month=False`); hook (order 10): in a crisis month, money-in order then, while open, the recheck (`solved`, else `used_up` after 3 steps); fact `crisis_open` (121: the open month's run exists, `selection.crisis` is stored for the month, and the run hasn't ended); `CrisisPart` gains `step` and `ended` (Design Notes). The run is made in the `crisis_recheck` slot, before the selection step picks the event, so `event_id`/`version` start empty and the hook fills them from `selection.crisis` the first time it runs in the month (every crisis ends through a slice action, since continue is refused while it is open); the proposer's «seen longest ago» reads the earlier runs' `event_id`.
4. `money/engine/crisis.py`, `work/engine/crisis.py`, `belongings/engine/crisis.py` + one registration call each in their `contrib.py` -- providers and effect handlers (Design Notes). Not listed in `lists.yaml` (content can't use them).
5. Content -- `E-130` below_zero 15y0m–19y11m, `E-131` missed_minimum 18y0m–19y11m, `E-132` debt 18y0m–19y11m, `E-133` general 15y0m–19y11m, in `v1` and `test-v1`; new texts T-740+ in both; calm, non-scolding Norwegian (NFR-8).
6. Seeds -- `credit/seeds.py`: examiner user «i-gjeld» (nickname «Jonas») on `EXAMINER_SEED`, a rule that plays into debt (e.g. no job and the pengegave spent, so costs from 18 push the current account below 0, or another path that works on v1) and stops (returns None) at the first open month whose view shows `crisis.check.status == "now"` with `pending` `none`; targets `status: active`, `pending: none`, ranges that prove the trigger (e.g. `balance: (None, -1)`). `tests/test_seed.py` asserts it (NFR-6).
7. `seeded_runs.py` -- `Policy.crisis: "careful" | "ignore"` (default careful; careless runs `ignore`); careful takes the first offered of `ask_family` (only before it was asked), `card_off`, `lower_spending`, `extra_shifts`, `sell`, then `ignore`; the crisis end needs no action. Report «crisis events per trigger and age (rule 8)»: for each trigger and each age year it can occur (below_zero 15–19, others 18–19), whether an event fits, else via fallback, else the gap. Update the module docstring and the 8.11 note; recount tests that count the library.
8. Frontend -- `gateFor`: `crisis` when `pending === "crisis_step"` (before `event`), `crisisEnd` when `state.crisis?.ended` and the page session hasn't closed it for that month (after `event`, before `yearEnd`); neither full-screen (tabs stay). `CrisisStep.tsx` (title, text, «Valg n av maks 3», three step pills, owed, warning figures first when present, triggers, options with lands text, family note under «Spør mamma om hjelp»), `CrisisEnd.tsx` (heading = ending text, outcome list better/worse/same, «Fortsett»). Vitest for both and for `gateFor`.
9. E2e -- `frontend/e2e/krise.spec.ts`: play a path to a true trigger through the API; on /penger the band says «Krise i …»; the hub's continue opens the confirm sheet (#434); «Fortsett likevel» opens the crisis step; «Ikke gjør noe»/ignore ends it; the end screen's «Fortsett» shows the hub. Four widths, axe, one live region, no horizontal scroll, as `kortvarsel.spec.ts`.
10. Tests (backend) -- one per I/O row; F4 one test per trigger (each trigger alone starts a crisis month and picks its event); the 3-step cap; ignored debt starting new crises after each cooldown; the loss ending on a played state (ignore every crisis on test-v1 until months 59 and 60 hold the same trigger, `year.ending` kind `loss`); kernel tests for the two points (order uniqueness, golden lines, hooks never after kernel actions, never after a refusal, owner check); `apply_ask_family`/`event_choice`/`answer_card_warning` in a crisis month refuse.
11. Docs -- epics.md Story 7.7 «As built (2026-12-11, spec 7.7)» note; spine AD-21 rows «Crisis options», «After-action hooks», «Continue guards» and the selection proposer row get their as-built lines; PRD addendum crisis schema «As built» line (trigger `general`, no extra options yet); `credit/contrib.py` docstring. Regenerate golden files.

**Acceptance Criteria:**
- Given a crisis month, when /hjem loads, then the crisis gate shows «Valg 1 av maks 3», three step pills, what is owed, the triggers, and only possible options each with when it lands, always «Spør mamma om hjelp» and ignore.
- Given an open crisis, when the player uses /penger (transfer, card payment, BSU) and the triggers clear, then the crisis ends `solved` and the end screen lists what changed.
- Given `content check` on v1, when it runs, then no run stops on a crisis, `open_options` passes, and the report line names crisis coverage per trigger and age.
- Given CI, when the seed tests run, then «i-gjeld» meets its targets.

## Design Notes

**kernel.py additions (exact, nothing else changes):** (1) a docstring sentence «Story 7.7 adds the crisis options (`add_crisis_options(order, provide)`, `provide(state, ctx) -> [CrisisOption]`) and the after-action hooks (`add_after_action(order, hook)`)»; (2) import `CrisisOptions` from `crisis_options`; (3) frozen dataclasses `CrisisOptionProvider(order, provide, owner)` and `AfterActionHook(order, after_action, owner)`; (4) `Kernel` fields `crisis_option_providers: tuple[CrisisOptionProvider, ...] = ()` and `after_action_hooks: tuple[AfterActionHook, ...] = ()`, both sorted by order; (5) `order_lines` lines `crisis_options order=… owner=… <qualname>` and `after_action order=… owner=… <qualname>` (after the `continue_guard` lines); (6) `KernelBuilder` lists, `add_crisis_options` and `add_after_action` (slice owner only), `_unique_orders` for both in `build()`. A duplicate crisis option id across providers is a `KernelError` when credit collects them.

**Options** (credit collects providers via `ctx.crisis_options`, adds its own `card_off`, `ask_family`, `ignore`; shows an option only when the event has its text, it is `possible`, and `lands_month ≤ 60`):

| id | owner | possible | lands | effect |
|---|---|---|---|---|
| sell | belongings | owns a moped and `can_sell` | now | sale as `apply_sell_moped` (its own `option` record, money under it); `amount` = resale value |
| extra_shifts | work | `extra_shifts_possible` | M+1 | existing `extra_shifts` |
| take_job | work | no job held; first of `JOB_OPTIONS` open now and within the hour cap | M+1 | as `apply_take_job` for that option |
| lower_spending | money | next month's level above `low` | M+1 | one level down, as `set_spending_level` |
| withdraw_bsu | money | BSU open with money | now | as `apply_bsu_withdraw`; `amount` = what reaches the current account |
| card_off | credit | card use on | now | use off |
| ask_family | credit | always | now | `ask(source=event id, need=owed, months=family_loan_months)` then `take_money`; repeat = no step |
| ignore | credit | always | now | ends `ignored` |

Effects apply through `effects.apply_effects` with cause `system:family` for family and the handler's own cause elsewhere (sell/job make their own records). The crisis step itself makes **no choice record** (AD-9 deviation, record it): the underlying actions keep their own records, so «Hvorfor?», the ending and `explain` never meet a record whose id is a crisis event.

**Owed** (shown, and family's `need`): `max(-current, 0) + max(card overdue, max(net_debt - floor(debt_line), 0))` on the state now (review: money above 0 both pays the overdue and lowers net debt, so they share it).

**View** `CrisisPart.step` (null unless `crisis_open`): `event_id`, `title`, `text`, `step_text` (step n's text, the last one past its length, `owed` filled), `step` (1–3), `steps_max` 3, `counter` («Valg 1 av maks 3»), `owed` (int + formatted), `triggers` (texts of the triggers true now), `warning` (the card-warning figures when `warning_bill` is due this month, else null), `options[{id, label, lands, amount, amount_text, note, action: {type: crisis_choice, option}}]`. `CrisisPart.ended` (the open month's run ended): `outcome`, `heading` (the event's ending), `lines[{text, tone: better|worse|same}]` comparing the run's snapshot with now (current, overdue, card, net debt; only non-zero ones) plus one line per step taken. Every figure formatted by AD-13's formatter.

**Deviations to record in the epics/spine (same branch):** no separate `credit` continue guard (`life`'s pending guard); the crisis is stored in `selection.crisis`, not as the month's event; crisis steps aren't choice records; trigger `general` added to the crisis schema; the per-trigger crisis **gate** (#406) needs a `GATE_KINDS` id in `shared/content/check_runner.py`, which Pakke C may not touch: report only now, gate as an open point.

## Verification

**Commands** (in `backend/` unless noted; DB is docker `lifemode-db-1` on 55432):
- `uv run python -m tests.test_kernel` -- regenerates `kernel_order.txt`/`state_schema.json`; then `uv run pytest tests/test_kernel.py -q` passes.
- `uv run pytest -q tests/test_seed.py tests/test_seeded_runs.py tests/test_content_check.py app/features/credit app/features/money app/features/work app/features/belongings tests/test_family_help.py tests/test_replay.py tests/test_savings_cover.py` plus every new test file -- all pass.
- `uv run ruff check . && uv run ruff format --check . && uv run lint-imports` -- clean.
- `uv run python -m app.cli content check` -- exit 0, no stopped runs.
- `APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:55432/lifemode uv run python -m app.cli openapi --output ../openapi.json`, then in `frontend/` `npm run -s api:types`.
- Fixtures: `clear-game-data`, `seed`, `dump-view-fixtures` (same env) -- then grep `frontend/e2e/` for changed texts.
- `frontend/`: `npm run -s typecheck && npm run -s lint && npx vitest run` -- pass; `npx playwright test e2e/krise.spec.ts` if the stack runs.

## Spec Change Log

- 2026-12-11 (build): **Owed** rounds the debt line down (`math.floor`), not up: net debt is whole kroner and must come to the line or under it, and `ceil` can show 0 owed while the debt trigger is true when the line is fractional.
- 2026-12-11 (build): the crisis run (`CrisisRun`) is made by the opening recheck with the money as it opened; its event id is filled in by the after-action hook (the selection step that picks the event runs after the recheck). With no crisis event at all the month opens as an ordinary month (no `selection.crisis`, so `crisis_open` stays false and no crisis stress comes), though the cooldown started at the recheck.
- 2026-12-11 (build): `ignore` is recorded as a step of the run (it shows on the end screen as «Du valgte: …») and ends the crisis `ignored` at once.
- 2026-12-11 (build): the options' effects go through `apply_effects` with the unused cause `system:transfer`; family is asked directly (`family.ask` + `take_money` under `system:family`), not through an effect. New effect kinds `crisis_sell` (belongings), `crisis_take_job` (work), `crisis_lower_spending` and `crisis_withdraw_bsu` (money) aren't in `lists.yaml`, so no content can use them; extra shifts reuses `extra_shifts`.
- 2026-12-11 (build): the crisis end view and the step carry `scene_alt` and `marker` (the mirror needs a marker); the step has labels (`owed_label`, `triggers_label`, `options_label`) as `crisis` texts. New texts T-740–T-752; `lists.yaml` gains the placeholders `owed` and `step` in a Story 7.7 block (v1 and test-v1).
- 2026-12-11 (build): `test-v1` now has crisis events, so the CI users that go below 0 meet crises: `ci-siste` ignores the crises of months 27, 30, …, 57 and 60 (`life/seeds.py` `ignoring_crises`; money unchanged, wellbeing lower), and the examiner rule ignores a crisis (also one open in its last month). Its month-60 view now holds a crisis end screen, so the Vitest fixture `LAST_MONTH_VIEW` closes it and `LAST_MONTH_CRISIS_VIEW` keeps it. Test helpers that continue through months (`test_moped`, `test_ending`, `test_replay`) answer a crisis; `test_upcoming` compares only `COMPARED` rows on both sides, as its docstring says (the careful policy now asks family, so the runs hold family loans whose instalment may be postponed).
- 2026-12-11 (build): the per-trigger crisis gate is a report only («crisis events per trigger and age (rule 8)»: fits / via fallback / gap per age year); the gate needs `check_runner.GATE_KINDS`. Open point. Also open: the loader keeps only `Event`/`GiftEvent` in the check context, so the gift-count check is skipped for a library with crisis events (`shared/content`, not touched here).
- 2026-12-11 (review): the after-action hook leaves an ended run alone (no money-in order after `solved`/`ignored`/`used_up`); «owed» is `max(-current, 0) + max(overdue, debt above the line)`, since money above 0 both pays the overdue and lowers net debt. The step-2 text in E-130–E-133 says «Du har to valg igjen.» (after one step, two remain).
- 2026-12-11 (/code-review of PR #453): the step texts of E-130–E-132 use neutral words for `{owed}` («Det som må dekkes for å komme ut av krisen, er …»), since owed mixes the deficit, the overdue and the debt above the line. The end screen shows family's answer after «Du valgte: Spør mamma om hjelp» (deferred item resolved), and the step's card-warning rows have the warning's (i) and sheet (deferred item resolved). `check.py` gets a `CrisisEvent` branch (sources, mechanisms, LK20, text rules; only added lines). `keeps_a_job` ignores a crisis as the other seed rules do. `test_upcoming`'s seeded runs check each listed family instalment against the debt step's record. `krise.spec.ts` waits for each action's response before reading the state.

## Review Triage Log

### 2026-12-11 — Review pass
- verdicts: 26 findings — high 0, medium 9, low 17, false 0, maybe-false 0
- findings:
  - `[low]` `[reject]` Intent: the continue guard is the pending row through `life`'s `choice_guard`, not a `credit` continue guard (R3, not R2) — the behaviour is the AC's (`409 cannot_continue`, reason `crisis_step`); the deviation is recorded in the spec, the spine and epics.
  - `[medium]` `[patch]` Intent: the after-action hook isn't tested through a /penger action — added `test_a_money_action_that_clears_the_triggers_solves_the_crisis_with_no_step` and `..._leaves_a_trigger_true_keeps_the_crisis_open` (`transfer`).
  - `[low]` `[patch]` Intent: epics «As built» says the step pills aren't built, but they are — note fixed in epics.md.
  - `[medium]` `[defer]` Intent: «i-gjeld»'s targets aren't hard-asserted (test_seed gives WARNINGs for an examiner scenario) — deferred (a pure replay test as for «nesten-18»).
  - `[low]` `[reject]` Intent: no direct test that a crisis never ends the game before 20 — the loss-ending test plays test-v1 ignoring every crisis to month 60, and the cooldown test continues through three crises; both would fail on an early end.
  - `[low]` `[patch]` Blind: the spec's `context` held a local temp path with a user name — removed.
  - `[low]` `[patch]` Blind: the epics step-pills note — same fix as above.
  - `[medium]` `[defer]` Blind: the gift-count check is skipped for a library with crisis events — the fix is in shared/content (not touched here); deferred, an open point.
  - `[medium]` `[patch]` Blind: no test of a /penger action solving the crisis — same tests as above.
  - `[medium]` `[patch]` Blind: the end screen leaves out savings, is live, and the hook pays the overdue after `ended` — the hook now returns before `_pay_overdue` when the run has ended (`test_an_ignored_crisis_never_pays_the_card_afterwards`); savings and the live lines deferred.
  - `[low]` `[reject]` Blind: `ask_family` is offered in month 60, unlike the card warning — FR-32b (prd.md «Options that work») says asking family and ignoring are always offered, and its money lands now; the PRD wins over the card warning's Story 7.4 choice. A comment in `_own_options` says so.
  - `[low]` `[defer]` Blind: a duplicate crisis option id is caught at runtime only, and three id lists can drift — deferred.
  - `[low]` `[patch]` Blind: weak tests — the refusal test asserts `already_chosen` exactly; the run-wait test is renamed and asserts no run, no stored crisis and no step; the loss loop's dead `card_warning` branch (invalid option `minimum`) now answers the warning (pending `event` with no event view) with `nothing`. The warning test that adds the bill after opening is kept: it is a view test, and the view reads the bills as stored.
  - `[low]` `[reject]` Blind: `test_upcoming` `_listed` was loosened — it now compares the `COMPARED` rows on both sides, as its docstring says (the careful policy asks family, so family-loan instalments may be postponed); recorded in the Spec Change Log.
  - `[low]` `[defer]` Blind: CAREFUL_CRISIS skips withdraw_bsu/take_job, i-gjeld's targets don't check `crisis.check.status`, crisis stress isn't checked end to end — deferred.
  - `[low]` `[defer]` Blind: a content gap changes the rules (cooldown with no crisis), `CRISIS_TRIGGER_AGES` hard-coded — deferred; v1 has no gap (the content check's report).
  - `[low]` `[defer]` Blind: the warning's (i) info is computed but not rendered in CrisisStep — deferred.
  - `[low]` `[patch]` Blind: E-131 «to måneder på rad» and step 2 «ett eller to valg igjen» — the first is right (`missed_minimum` is two months in a row, `triggers.py`); step 2 now says «Du har to valg igjen.» in E-130–E-133, v1 and test-v1.
  - `[medium]` `[patch]` Verification gap: an ordinary `transfer` during an open crisis that solves it — added (see above).
  - `[medium]` `[patch]` Verification gap: `select_month` with a crisis pushing out a due follow-up and dropping the waiting ones in month 60 — added `test_a_crisis_month_pushes_a_due_follow_up_out_and_stores_no_event` and `test_a_crisis_in_month_60_drops_the_waiting_follow_ups_as_no_month` (test_follow_ups.py).
  - `[low]` `[patch]` Verification gap: the epics step-pills mismatch — fixed (see above).
  - `[medium]` `[patch]` Edge: `crisis_month.py` hook pays the overdue when `run.ended` — guard moved before `_pay_overdue`.
  - `[medium]` `[patch]` Edge: `owed` counts the overdue twice with the debt excess — now `max(-current, 0) + max(overdue, excess)`; `test_owed_...` covers both orders.
  - `[low]` `[reject]` Edge: `ask_family` in month 60 — rejected as above (FR-32b: always offered).
  - `[low]` `[patch]` Edge: the loss loop's dead `card_warning` branch with the invalid option `minimum` — fixed (see above).
  - `[low]` `[defer]` Edge: asking family that clears every trigger ends the crisis with family's answer not shown — deferred.

## Auto Run Result

**Summary.** The crisis month (FR-32b, FR-32c): two additive kernel points (crisis options, after-action hooks), the selection kind `crisis` first in `EVENT_ORDER`, `credit`'s crisis run, step action, money-in hook and view, option providers in `money`, `work` and `belongings` («Selg mopeden» in `belongings/engine/crisis.py`), the Hjem gates `crisis` and `crisisEnd`, four starter crisis events (E-130–E-133, T-740–T-752) in v1 and test-v1, the seed user «i-gjeld», the seeded-run crisis policy and coverage report, and `e2e/krise.spec.ts`.

**Files** (generated files regenerated, not edited): `shared/engine/kernel.py` (additions only, listed in Design Notes), `crisis_options.py` (new), `context.py`, `pipeline.py`, `selection.py`, `view.py`, `wellbeing.py`, `facts.py`, `content_model.py`; `credit/engine/crisis_month.py`, `crisis_view.py` (new), `crisis.py`, `section.py`, `view.py`, `contrib.py`, `seeds.py`; `money|work|belongings/engine/crisis.py` (new) and their `contrib.py`; `life/seeds.py`; `seeded_runs.py`; content events/texts and `lists.yaml`; frontend `CrisisStep.tsx`, `CrisisEnd.tsx`, `Crisis.module.css`, `gateFor`, `store.ts`, `HjemStatus.tsx`; tests (`test_crisis_month.py`, `test_crisis_points.py` new; others adjusted); docs (epics, spine, PRD addendum).

**Review.** 26 findings: 14 patched (medium 7, low 7, duplicates counted), 7 deferred (9 frontmatter items, with #406 and the rest of the end-screen finding), 0 false, 5 rejected with reasons above (the continue-guard route, the no-early-end test, `_listed`, and asking family in month 60 twice: FR-32b says always). Follow-up review recommended: **true**: 7 medium patches; the unverified risk is that the new «owed» formula changes family's `need` and the seeded runs' careful policy, and the hook no longer pays the overdue after a crisis ends. Unit tests and the content check pass, but no end-to-end play has checked them.

**Verification.** ruff check/format clean; lint-imports 5 kept; full backend `pytest -n 4`: 3622 passed, 1 failed (`test_month_p90`: one 480 ms month under 4-worker load; passes alone, p90 33.9 ms); affected backend tests after the patches: 2630 passed, and 453 passed after the month-60 revert; `content check`: passed (0 schema errors, 0 failed gates, 23 warnings; crisis coverage: every trigger and age fits); frontend typecheck, lint, vitest 1042 passed. e2e `krise.spec.ts` not run: the compose stack isn't running here.

**Residual risks.** The per-trigger crisis gate is a report only (#406); the gift-count check is skipped with crisis events; e2e not run locally.
