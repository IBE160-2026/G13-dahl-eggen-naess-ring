---
title: 'Story 7.6: Get a card warning'
type: 'feature'
created: '2026-12-11'
status: 'in-review'
baseline_revision: '0b3ac67035e385be51ff9693598ed73483f24eda'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-7-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-7-2-use-the-card-for-purchases.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** A card bill that isn't paid in full charges interest silently: nothing tells the player what it costs, and the selection step has no card-warning kind (FR-31, FR-46a, FR-46c, NFR-2, NFR-7, NFR-8; rule 5; worked examples 7, 7b; AD-6, AD-8, AD-13, AD-16, AD-21; UX-DR27).

**Approach:** `credit` registers a selection proposer of a new kind `card_warning`, which `EVENT_ORDER` puts before `follow_up`: in the month whose bill left something owed after a month with no bill or a bill that left nothing, the warning is the month's event (any month, so a quiet one turns active), `pending` is `event`, and the action `answer_card_warning` closes it. The view part `credit.card.warning` carries the facts and the options; Hjem shows it at the event gate.

**Decisions (taken without a human, 2026-12-11, from the story, the PRD, the Rule Set, the spine and the caller's brief):**
- **No library event item.** The addendum's card-warning schema is an event type of its own; a new type needs the content loader and check in `shared/content`, which this story must not touch (parallel work). The warning's words are `credit` library texts (T-530–T-539, reserved on #294) and its figures view fields; E-077 stays unused. The addendum gets an «As built» note.
- **Kernel (minimal, additive; `kernel.py` untouched):** `selection.py` gets kind `CARD_WARNING = "card_warning"` in `PROPOSER_KINDS` and `EVENT_ORDER = (CARD_WARNING, FOLLOW_UP, EVENT)`; its step takes the first proposed candidate as is (no draw, no eligibility, no repeat rule: FR-46b «the card warning can repeat»), in any month. When it takes the month, the follow-ups are still scheduled (none is taken, so a due one is pushed out), and in month 60 the waiting ones are dropped `no_month` (`follow_ups.drop_waiting`, split out of `take_follow_up`). `pipeline.py` passes `kernel.proposers(CARD_WARNING)`. The stored item is `{source: library, id: "card_warning", version: 1}`.
- **When (rule 5, FR-31):** the bill of month M left something owed (`paid < balance + interest`), and month M−1 had no bill (no balance at its debt step) or a bill that left nothing. Example 7's next month, paid in full, brings none; a later bill not paid in full brings it again (A-21).
- **Reason:** `couldnt` when the accounts paid less than the payment choice asked (`paid < due`), else `chose`. Example 7 is `couldnt`, 7b `chose`.
- **Figures (FR-31, worked examples 7, UJ-4):** the bill («Kortregningen», the balance before interest), this month's interest, what is owed after the bill, the yearly rate, and the minimum-only payoff of the bill's balance with total and interest (7.1's `payoff_text`): 6 000 kr gives 26 months and 1 599 kr in interest, as example 7 states; 10 000 kr gives 51 and 5 508 kr (UJ-4). All from the stored `CardBill`, so later purchases don't move them.
- **Options (only when possible):** `pay_full` (reason `chose` and month < 60: the payment choice becomes the whole bill from the next bill), `use_off` (card use is on: turns it off now), `nothing` (always). Asking family (7.4), extra shifts and selling (8.3) are added by the stories that build them; `credit` can't import `work` or `belongings`. Epics 7.6 and the addendum say so.
- **The answer** `answer_card_warning{option}` (a `Literal` of the three; null, omitted or unknown is `422 invalid_input`): `wrong_step` while a setup step is pending, `already_chosen` when no warning is open, `invalid_option` for an option not offered now. It records an `event` choice (`event_id` `card_warning`, `option` the index in `pay_full, use_off, nothing`, wellbeing 0, so it is the month's real choice) and changes the card with no money and no result entry. The ending's ranking and «Hvorfor?» never look it up: it has 0 kr and 0 wellbeing and no cause points at it.
- **`life`:** `month_event` returns None when the stored item isn't a library event, so `build_event` is null and `event_choice` is refused `wrong_step` while the warning is open.
- **Never starts a crisis:** the warning adds no fact and no trigger; rule 8 reads facts only.
- **View:** `CardView.warning: CardWarningView | None` (inside `card`, so the CI view fixtures don't change): `heading` (the reason text, also the page title), `teaching`, `reason`, `rows` [{label, value}], `info` {label, title, text} for the (i) on «det minste», `options` [{option, text, sub}] (`sub`: «Gjelder fra neste regning.» for `pay_full`, the off sub line for `use_off`), `scene_alt`, `marker`. Non-null only while the warning is open.
- **Frontend:** `credit`'s `CardWarning` (surface 20, mockup `V.kort`): timeline, dimmed mirror, h1, the teaching line, the facts card with the (i) sheet, and the options as `EventOption`s; a tap sends once and the hub follows. `HjemStatus` composes it at the `event` gate when `view.event` is null. No result screen (the shared result reads library events); deferred.
- **Registrations (`kernel_order.txt`):** `selection_proposer card_warning order=100 owner=credit`; `action answer_card_warning`. No fact (100–103 stay 7.1/7.2's), no row, no migration, no content id.

## Boundaries & Constraints

**Always:** Every refusal before anything changes, each with its own test, null and omitted apart. Every text in both libraries and the engine fixtures. `credit` imports only itself and `shared`. Generated files by their scripts. No scolding (NFR-8).

**Never:** the crisis (7.7), triggers (7.5), family help (7.4); touching belongings, explain, `shared/content`, `cli.py`, `kernel.py`, `work`; a new content event type.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| WE 7 | full, bill 6 000, money 4 000, last month paid in full | pays 4 000, interest 113, owes 2 113; warning `couldnt`, payoff 26 months, 1 599 kr interest; no `pay_full` | — |
| WE 7 next | owes 2 113, money enough | paid in full, no interest, no warning | — |
| WE 7b | minimum, bill 3 000, money 20 000 | interest 57, pays 300, owes 2 757; warning `chose` with `pay_full`; payoff 12 months, 357 kr | — |
| Streak | bill not in full after a bill not in full | no warning | — |
| Quiet / active | warning due in month 41 / in active month 43 | month 41 gets it; month 43 gets it and no drawn event or follow-up | — |
| Month 60 | warning `chose` in 60 | no `pay_full`; waiting follow-ups dropped | — |
| Answer | `pay_full` / `use_off` / `nothing` | mode full / use off / nothing; pending none | — |
| Refusals | setup / no warning / option not offered / null / omitted | `wrong_step` / `already_chosen` / `invalid_option` / 422 / 422 | nothing saved |

</intent-contract>

## Code Map

- `backend/app/shared/engine/selection.py:84-94,415-436` -- kinds, `EVENT_ORDER`, `select_month`; add `CARD_WARNING`, `_triggered_event`, follow-ups scheduled when an earlier kind takes the month.
- `backend/app/shared/engine/follow_ups.py:203-260` -- `take_follow_up`'s month-60 tail becomes `drop_waiting`.
- `backend/app/shared/engine/pipeline.py:131-138` -- pass `kernel.proposers(CARD_WARNING)`.
- `backend/app/shared/engine/content_model.py:1623` -- `CREDIT_TEXT_KEYS` gets the ten `warning.*` keys.
- `backend/app/features/life/engine/event.py:44-67` -- `month_event` None for a non-library item; `event_choice` refuses `wrong_step`.
- `backend/app/features/credit/engine/warning.py` (new) -- due rule, reason, options, proposer, action, handler.
- `backend/app/features/credit/engine/{section,bill,rules,card}.py` -- `CardBill`, `payoff`, `credit_section`, `card_balance` (read-only reuse).
- `backend/app/features/credit/engine/view.py` -- `CardWarningView` in `CardView`; reuse `payoff_text`, `_text`, row texts `row.interest`, `row.rate`, `row.minimum_cost`, `applies`, `use.off`, `mode.minimum`.
- `backend/app/features/credit/contrib.py` -- the proposer (order 100) and the action.
- `backend/app/shared/engine/choices.py` -- `record_choice` (kind `event`); `year/engine/choices.py:185-210` and `explain/engine/view.py:196-210` read-only evidence that a 0 kr, 0-wellbeing record is never looked up.
- `backend/app/shared/tests/engine_fixtures.py:388` -- texts come from `CREDIT_TEXT_KEYS`.
- `backend/tests/test_card_use.py` -- the real-kernel test pattern (`_with_card`).
- `backend/tests/test_game_api.py:1762` -- `VALID_ACTIONS`.
- `backend/tests/{kernel_order.txt,state_schema.json}` -- regenerate.
- `frontend/src/features/life/EventScreen.tsx`, `src/shared/ui/{EventOption,GateTop,Timeline,Scene,Sheet}` -- the layout and pieces to reuse; `src/features/life/WellbeingTile.*` -- the (i) pattern.
- `frontend/src/app/(start)/hjem/HjemStatus.tsx:184-224,270` -- compose the warning at the `event` gate.
- `frontend/e2e/kortbruk.spec.ts` -- the API path to month 37 and the card; month 38's bill there now brings a warning (it reloads `/penger`, which the event gate doesn't leave, so its expectations hold).

## Tasks & Acceptance

**Execution:**
- `backend/app/shared/engine/{selection,follow_ups,pipeline,content_model}.py` -- kind, order, scheduling, keys.
- `backend/app/features/life/engine/event.py` -- the non-library guard.
- `backend/app/features/credit/engine/{warning,view}.py`, `contrib.py` -- the warning.
- `backend/app/features/credit/tests/test_card_warning.py` -- WE 7, 7b, the due rule, reason, options, refusals, view.
- `backend/tests/test_card_warning.py` -- on the real kernel: quiet and active month, follow-up pushed, month 60, answer, `event_choice` refused, no trigger.
- `backend/tests/test_game_api.py`, golden files, `openapi.json`, `frontend/src/shared/api/schema.d.ts` -- registered and regenerated.
- `content/library/{v1,test-v1}/texts/T-530…T-539.yaml` -- texts.
- `frontend/src/features/credit/CardWarning.{tsx,module.css,test.tsx}`, `HjemStatus.tsx` (+ test) -- the screen.
- `frontend/e2e/kortvarsel.spec.ts` -- month 38's warning on `/hjem`, the (i), an answer, the hub.
- Spine (selection proposers, Actions), PRD addendum (card-warning schema as built), `epics.md` 7.6, EXPERIENCE «Card warning», `sprint-status.yaml` 7.6.

**Acceptance Criteria:**
- Given a bill not paid in full after a month with no bill or a bill paid in full, when that month opens, then `/hjem` shows the card warning as the month's event, also in a quiet month, before the next bill.
- Given the warning open, when the player answers it, then the hub follows and continue is allowed; until then continue is refused.
- Given the reason `chose`, when the warning shows, then «Betal hele regningen fra nå» is offered and switches the bill to the whole balance from the next bill.

## Spec Change Log

## Review Triage Log

## Design Notes

The due rule reads two stored bills only: `left(b) = b.balance + b.interest − b.paid`. Due in M ⇔ `bill(M)` exists with `left > 0` and (`bill(M−1)` is absent or has `left == 0`). Example 7: bill(M) 6 000/113/4 000 → left 2 113 > 0; M−1 paid in full → due. M+1: 2 113 paid, left 0 → not due; M+2 a new bill not in full → due again.

## Verification

**Commands:**
- `cd backend && uv run pytest app/features/credit app/features/life tests/test_card_warning.py tests/test_card_use.py tests/test_kernel.py app/shared/tests` -- pass
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache && uv run python -m app.cli content check` -- pass
- `cd frontend && npm run lint && npm run typecheck && npm run format:check && npm run api:check && npm test -- credit hjem` -- pass
