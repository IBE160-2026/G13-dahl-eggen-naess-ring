---
title: 'Story 7.6: Get a card warning'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_revision: '0b3ac67035e385be51ff9693598ed73483f24eda'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-7-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-7-2-use-the-card-for-purchases.md'
warnings: [oversized]
deferred:
  - 'No result screen after the answer: the shared result reads library events, so the hub follows the answer directly (comes with the event item).'
  - 'The card warning as a library event item of the addendum schema (loader, content check, LK20 code, at least one for ages 18-20); Story 7.7 shows the warning''s figures in a crisis month and needs it.'
  - 'Due rule: a card cleared with «Betal ekstra» between two bills, then a new bill not paid in full, brings no warning (the rule reads the stored bills only; closed months keep no per-cause card payments). Needs a stored «cleared since the last bill» mark.'
  - 'A line under «Ikke gjør noe nå» saying the rest keeps earning interest, and the minimum-only row read against «Du skylder nå» (counted on the bill, worked example 7): both need text ids beyond T-530-T-539 and a playtest look.'
  - 'Full-stack checks of `couldnt`, `pay_full` and `use_off` and of the figure values (unit tests cover them; the e2e covers one path).'
  - 'The `credit` view borrows the event screen''s scene alt text (T-020, kind `event`); a `credit` text of its own needs an id.' 
---

<intent-contract>

## Intent

**Problem:** A card bill that isn't paid in full charges interest silently: nothing tells the player what it costs, and the selection step has no card-warning kind (FR-31, FR-46a, FR-46c, NFR-2, NFR-7, NFR-8; rule 5; worked examples 7, 7b; AD-6, AD-8, AD-13, AD-16, AD-21; UX-DR27).

**Approach:** `credit` registers a selection proposer of a new kind `card_warning`, which `EVENT_ORDER` puts before `follow_up`: in the month whose bill left something owed after a month with no bill or a bill that left nothing, the warning is the month's event (any month, so a quiet one turns active), `pending` is `event`, and the action `answer_card_warning` closes it. The view part `credit.card.warning` carries the facts and the options; Hjem shows it at the event gate.

**Decisions (taken without a human, 2026-12-11, from the story, the PRD, the Rule Set, the spine and the caller's brief):**
- **No library event item.** The addendum's card-warning schema is an event type of its own; a new type needs the content loader and check in `shared/content`, which this story must not touch (parallel work). The warning's words are `credit` library texts (T-530–T-539, reserved on #294) and its figures view fields; E-077 stays unused. The addendum gets an «As built» note.
- **Kernel (minimal, additive; `kernel.py` untouched):** `selection.py` gets kind `CARD_WARNING = "card_warning"` in `PROPOSER_KINDS` and `EVENT_ORDER = (CARD_WARNING, FOLLOW_UP, EVENT)`; its step takes the first proposed candidate as is (no draw, no eligibility, no repeat rule: FR-46b «the card warning can repeat»), in any month. When it takes the month, the follow-ups are still scheduled (none is taken, so a due one is pushed out), and in month 60 the waiting ones are dropped (`follow_ups.drop_waiting`, split out of `take_follow_up`: the due ones, checked in `take_follow_up`'s order, get `flag_cleared` or `no_fit` until the first that fits; it and the rest get `no_month`). `pipeline.py` passes `kernel.proposers(CARD_WARNING)`. The stored item is `{source: library, id: "card_warning", version: 1}`.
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
- Given the reason `chose`, when the warning shows, then «Betal hele regningen fremover» is offered and switches the bill to the whole balance from the next bill.

## Spec Change Log

- 2026-12-11, after review: the kernel decision's month-60 sentence now says a due follow-up gets `take_follow_up`'s reason before `no_month` (review row 3); T-537's wording in the ACs is «Betal hele regningen fremover» (row 5). No human was asked (unattended run); both follow the reviewers' evidence.
- 2026-12-11, after the PR's code review (#403): month 60's drop follows `take_follow_up`'s loop exactly (stops at the first due one that fits); `answer_card_warning` refuses `wrong_step` while a library event is open; `year` leaves the warning's record out of the ranking. The kernel decision's sentence is updated to match.

## Review Triage Log

### 2026-12-11 — Review pass

Four reviewers (blind hunter, edge case hunter, verification gap, intent alignment) on the diff from `0b3ac670`. B = blind hunter, E = edge case hunter, V = verification gap, I = intent alignment.

| # | Finding | Source | Disposition | Action |
|---|---|---|---|---|
| 1 | `month_event` returned None for any id missing from the library, hiding real content errors (and `event_choice` then said `wrong_step`) | B, E, V | patch | Only the card warning's id (`selection.CARD_WARNING`, which `WARNING_ID` now is) returns None; any other missing id raises `ContentIdMissing` again. Test added. |
| 2 | An open warning without its bill locked the month silently | B | patch | `open_warning` raises `ValueError`, as `life` does for a missing open event. Test added. |
| 3 | Month 60 dropped every waiting follow-up `no_month`, though `take_follow_up` gives a due one `flag_cleared`/`no_fit` first (the docstring claimed «as `take_follow_up` would have done») | E | patch | `drop_waiting(state, ctx, month)` checks due ones with `_drop_reason` first. Test covers both reasons. |
| 4 | No test that the step still schedules a new follow-up when the warning takes month 60 | V, B | patch | Real-kernel test: opener chosen in month 59 (fixture pair E-010/E-011), the warning takes 60, E-011 is recorded `dropped`/`no_month`, the answer has no `pay_full`, continue ends the life. |
| 5 | «Betal hele regningen fra nå» against its sub-line «Gjelder fra neste regning.» | B | patch | T-537 is «Betal hele regningen fremover» (EXPERIENCE.md, tests). |
| 6 | The teaching line reads as a reproach when the player couldn't pay | B | patch | T-532's second sentence is neutral: «Når hele regningen blir betalt, kommer det ingen renter.» |
| 7 | Docstring «every figure is the stored bill's»; the rate and payoff read the pinned config | B | patch | Docstring says so (AD-6: the config is pinned for the life). |
| 8 | `EVENT_TEXTS` public among private helpers; the view borrows `event`'s scene alt text | B | patch / defer | Renamed `_EVENT_TEXTS`, the borrowing written in the docstring; a `credit` text of its own deferred (needs an id). |
| 9 | Frontend hard-coded «Kortregningen» as the facts card's name | B | patch | The `<dl>` is named by the first row's label from the engine. `SHEET_OK` stays: the same constant as the two other info sheets. |
| 10 | Test fixtures stored the card balance under the interest cause | B | patch | `system:spending` in `test_game_api.py` and `tests/test_card_warning.py`. |
| 11 | The e2e header claimed «a quiet month made active» and had an unwrapped line | B | patch | Reworded and rewrapped. |
| 12 | Extra shifts attributed to Story 8.3 (they are Story 6.6) | I | patch | Addendum, `epics.md` and `warning.py` say 6.6. |
| 13 | Due rule misses interest that starts again after a payoff with «Betal ekstra» between two bills (A-21) | B, E | defer | The rule reads the stored bills; closed months keep no per-cause card payments, so it needs a new stored mark. Recorded in `deferred`. |
| 14 | The minimum-only row is counted on the bill's balance next to «Du skylder nå» | B, I | reject (defer the wording) | Worked example 7 counts it on the bill (26 months, 1 599 kr); the addendum and T-536 say so. A clearer label needs a new text id: deferred with the playtest. |
| 15 | «Ikke gjør noe nå» has no line saying what it does | B | defer | Needs a text id beyond T-530–T-539. |
| 16 | An answer in flight after the player changed the payment or card use in the bank gets `invalid_option` | B | reject | The options are checked against the card now, as every handler checks the state now; the refusal is the right answer and the view re-renders the options. |
| 17 | Month 60 only tested in parts | B | patch | Covered by row 4's test. |
| 18 | No library event item; Story 7.7 depends on one | B, I | defer | Recorded in `deferred` and as an open point. |
| 19 | WE7's figures only asserted on the slice's test kernel with placeholder texts; `couldnt`, `pay_full`, `use_off` not full-stack | I | defer | Unit tests cover the engine figures and every option; the e2e covers one path. Recorded in `deferred`. |
| 20 | FR-31's «from now on» against worked example 7's bill-based payoff | I | reject | Follows worked example 7, written in the addendum's «As built»; the PRD text itself is the group's to adjust. |
| 21 | The answer is an `event` choice record that other readers see | I | reject | Verified by the verification-gap reviewer: explain, money, phone, selection and year either never reach it or tolerate the missing id; a real-kernel test builds the ending's ranking. |
| 22 | `sprint-status.yaml` still `backlog` | I | patch | Set to `review` at the end of the run, as the caller asked. |

### 2026-12-11 — Code review on PR #403

Nits from `/code-review` in the main session, all patched on the branch.

| # | Finding | Disposition | Action |
|---|---|---|---|
| 1 | `drop_waiting` gave every due follow-up its reason, though `take_follow_up` stops at the first that fits and the rest get `no_month` | patch | Same loop (`_due`: by due month, opener's month, id; stop at the first that fits); `take_follow_up` uses `_due` too. Test in `shared/tests/test_follow_ups.py`. |
| 2 | `answer_card_warning` while a library event is open said `already_chosen` | patch | `wrong_step` when `open_event` is another id. Test added. |
| 3 | The answer's `event` record has no library event; `year` (`title`, `event_line`, `tip`) and `explain` (`option_name`, `choice`) call `library.event` | patch | `year._entries` skips records with id `card_warning` (it imports `selection.CARD_WARNING`), so it is never ranked or the hollow win; test added. `explain` is left as it is (Sara's slice): it reaches records only through ledger causes, and the answer moves no money, so no guard is needed. A record type of its own would change the kernel's `ChoiceKind`, which is larger. |
| 4 | `selection.py`'s docstring and the spine's Selection proposers row still said month 60 drops every waiting one `no_month` | patch | Both describe the rule as built. |
| 5 | A ~150-character comment line in `kortvarsel.spec.ts` | patch | Rewrapped. |

## Design Notes

The due rule reads two stored bills only: `left(b) = b.balance + b.interest − b.paid`. Due in M ⇔ `bill(M)` exists with `left > 0` and (`bill(M−1)` is absent or has `left == 0`). Example 7: bill(M) 6 000/113/4 000 → left 2 113 > 0; M−1 paid in full → due. M+1: 2 113 paid, left 0 → not due; M+2 a new bill not in full → due again.

## Verification

**Commands:**
- `cd backend && uv run pytest app/features/credit app/features/life tests/test_card_warning.py tests/test_card_use.py tests/test_kernel.py app/shared/tests` -- pass
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache && uv run python -m app.cli content check` -- pass
- `cd frontend && npm run lint && npm run typecheck && npm run format:check && npm run api:check && npm test -- credit hjem` -- pass

## Auto Run Result

**Summary:** The card warning is built end to end. `credit` proposes it under a new selection kind `card_warning`, first in `EVENT_ORDER`, in the month whose bill left something owed after a month with no bill or one that left nothing (worked examples 7 and 7b); it is the month's event, so a quiet month turns active, and continue waits for `answer_card_warning` (`pay_full`, `use_off`, `nothing`, each only when possible). The view part `credit.card.warning` carries the reason as heading, a teaching line, the facts card (bill, interest, what is owed, yearly rate, minimum-only time and cost with an (i)), and the options; Hjem shows it at the event gate.

**Files:** `backend/app/features/credit/engine/warning.py` (new), `credit/engine/view.py`, `credit/contrib.py`, `life/engine/event.py`, `shared/engine/selection.py`, `follow_ups.py`, `pipeline.py`, `content_model.py`; tests in `credit/tests/test_card_warning.py`, `tests/test_card_warning.py`, `test_kernel.py`, `test_game_api.py`, `shared/tests/test_follow_ups.py`; texts T-530–T-539 in `v1` and `test-v1`; `frontend/src/features/credit/CardWarning.tsx` (+ css, test), `HjemStatus.tsx` (+ test), `frontend/e2e/kortvarsel.spec.ts`; generated `openapi.json`, `schema.d.ts`, `tests/kernel_order.txt`; sources: spine, PRD addendum, `epics.md`, EXPERIENCE.md.

**Review:** 22 findings: 14 patched, 5 deferred (some with a patched part), 4 rejected (see the triage log). `followup_review_recommended: false`: the fixes are small and each has a test or is wording.

**Verification:** backend ruff, format, lint-imports, content check pass; `pytest app/features/credit app/features/life app/shared/tests tests/test_card_warning.py tests/test_card_use.py tests/test_kernel.py` 989 passed; DB tests (`test_game_api` valid-action, `test_openapi`, `test_schema`, `test_savings_cover`, `test_refusals`, `test_seed`) pass. Frontend typecheck, lint, format, stylelint, `api:check` pass; vitest credit/hjem/shared pass. Playwright not run locally (CI).

**Residual risks:** the due rule's payoff gap (deferred row 13); the warning's words are drafts the group polishes; no result screen after the answer.

**Process notes:** step 3 ran in this session, not in a subagent (as in 7.1 and 7.2). IDs: T-530–T-539 all used; M-077, M-078 and E-077 unused; no migration. `kernel_order.txt`: `action answer_card_warning` and `selection_proposer card_warning order=100`. `kernel.py` untouched.
