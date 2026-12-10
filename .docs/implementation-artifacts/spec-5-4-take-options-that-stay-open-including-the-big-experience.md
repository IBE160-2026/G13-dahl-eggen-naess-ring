---
title: 'Story 5.4: Take options that stay open, including the big experience'
type: 'feature'
created: '2026-12-10'
baseline_commit: '2a1164a98da526c530481b59d001f9576700d1b3'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-5-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-5-3-unlock-options-as-i-grow-up.md'
warnings: [oversized]
deferred:
  - summary: >-
      A held one-at-a-time option (a job, a loan, a gift moped) shows T-341 «Kjøpt.» and the frontend announces «<navn> er kjøpt.», which is wrong for anything not bought.
    evidence: |-
      option_state returns `taken` for a spent or held option and the view uses one text. v1's only option is the experience, which is bought, so no player meets it yet; the first job, loan or moped story (6.3, 7.3, 8.4) adds a `held` status or a per-option status text. Decided without a human 2026-12-10; in deferred-work.md.
    location: >-
      backend/app/features/phone/engine/options.py option_state / _status_text
    severity: low
  - summary: >-
      A one-at-a-time option becomes held only when the owning slice's fact turns its held_flag true; nothing checks that taking the option leads there, so a misbuilt option could be bought again and again.
    evidence: |-
      AD-16: derived flags come from the owning slice's facts, and the check refuses an option effect that sets a derived flag. The owning slice's own effect kind (belongings, credit, jobs in Epics 6-8) must write its section so its fact says held. No v1 option is one-at-a-time. Each option story tests «taken, then not offered or takeable while held». In deferred-work.md.
    location: >-
      backend/app/features/phone/engine/options.py option_state
    severity: low
  - summary: >-
      The bank names an option purchase only by the generic «Kjøp» entry text, and Hjem's «Hva gikk pengene til?» has no purchases row; only «Hvorfor?» names the option.
    evidence: |-
      Event purchases are shown the same way (pre-existing design); naming the bank row by the option would need the money view to read choice records. The thread shows «Kjøpt.» and the purchase is announced. In deferred-work.md.
    location: >-
      backend/app/features/money/engine/view.py _entry_view
    severity: low
---

<intent-contract>

## Intent

**Problem:** Options open by the FR-18 table (5.3), but nothing can be taken: there is no open-option content, no take action, no option row in the bank or the thread, no expired state, no one-at-a-time rule, and no provider of `experience_bought`, so goal 3 can never be reached (FR-48, FR-9a, FR-18, FR-55, FR-45, NFR-7, rule 13; AD-6, AD-8, AD-9, AD-13, AD-16, AD-21; UX-DR17, UX-DR23, UX-DR31; #83, #369).

**Approach:** A new content kind `options/`, one item per open option, keyed by its FR-18 option name. `phone` gets one action, `take_option{option}`, that refuses before it changes anything, records a choice (kind `option`, not the month's real choice), pays the row's price with `ledger.pay(row="choice")` and applies the item's effects through their handlers. One `OptionView` is built per option and shown in the bank's list and in its offer message's thread, so the terms are the same everywhere. v1 gets the experience item and its month-44 offer message.

**Decisions (taken without a human, 2026-12-10, from PRD, spine, 5.3 and the caller's brief):**
- **Item id:** the FR-18 option name (`experience`), not a new `O-NNN` range: FR-48 has exactly one item per option, the offer message already names the option (5.3), and no content-ID range was reserved for options. File `options/experience.yaml`.
- **Months and price stay in the table:** the item has no `opens`, `expires` or price keys (PRD addendum «Open option schema»): `unlocks.py` already owns the months (`opens_at`, `closes`) and the row names its price figure (`unlock_price`). One source, so they can't disagree.
- **Item fields:** `id`, `version`, `rule` (`once` | `one_at_a_time` | `one_card`), `held_flag` (a derived flag; needed for `one_at_a_time`), `requires` (list of `{flag, missing}`: a derived flag that must be set and the Norwegian line shown when it isn't), `name`, `description`, `action` (the button label), `tip`, `effects` (typed by their handlers, as an event option's). Blocked reasons are inline content, not per-flag system texts, so no text key depends on which flags content uses (deviation from the addendum, recorded there).
- **Rule table:** `OPTION_RULES` in `content_model.py` maps each option to its FR-48 rule (moped licence, car licence, experience: `once`; moped, consumer loan, part-time, summer and full-time job: `one_at_a_time`; credit card: `one_card`). `savings_bsu` and `part_time_job_after_school` aren't open options, so they can't have an item. The check fails an item whose rule differs.
- **Taken / held:** `once` and `one_card` are spent by an earlier `option` choice record for that option (or `held_flag` set); `one_at_a_time` is held while `held_flag` is set. A spent or held option isn't listed, its offer isn't proposed (`propose_offer_messages` drops it), and taking it is refused.
- **Choice record:** `ChoiceRecord` gets `kind: Literal["event", "option"] = "event"`; for `option`, `event_id`/`event_version` hold the option's id/version, `option` is 0 and stress/social 0. It isn't the month's real choice (`open_event` compares event ids). «Hvorfor?» names it with the existing `explain.choice` text and the item's `name`. Defaulted, so no schema bump.
- **No result screen:** taking an option appends no result entry; the bank row and «Hvorfor?» carry the cause link.
- **Money:** `missing` = price − `ledger.money_for_choices` (FR-45); for the experience (rule 13, `AFTER_DEBT_OPTIONS`) price − `goals.available_money`, so debt counts and a loan can't pay it. Never the card.
- **Refusals:** all «can't take» cases reuse `invalid_option` (422), as 5.3 decided for `require_open` and as event options refuse an unaffordable pick: no new error code, no API change for it. Order: `wrong_step` (setup open), `invalid_option` for no item, not open (`require_open`: before its month, other goal, after `closes`), spent/held, a missing condition, can't pay, an effect not possible.
- **View:** `OptionView{option, name, description, tip, price, price_text, status, status_text, action_label, locked}`, `status` ∈ `locked` (before its month: «fra 18 år»), `available`, `missing_money` («Mangler 12 000 kr»), `blocked` (the condition's line), `taken`, `expired`. `PhonePart.options` lists the player's goal's options with an item that are neither taken nor expired (the bank's «Kan kjøpes eller selges», EXPERIENCE «Open options»); an offer `MessageRowView` carries `option: OptionView | None` with any status.
- **`/aaret` after `closes` (5.3 deferral):** a row whose `closes` has passed leaves the unlock list instead of showing open.
- **Texts:** T-340–T-359 reserved on #294. Used: T-340 `phone:option.missing` (`{amount}`), T-341 `phone:option.taken`, T-342 `phone:option.expired` (`{month}`), in v1 and test-v1. The bank heading and the announcement are frontend chrome. Content IDs: M-040 (the experience's offer message).
- **Job view:** `/jobb` doesn't exist until 6.3; it lists the same `OptionView`s then.

## Boundaries & Constraints

**Always:** Only `unlocks.py` reads the table's months. `phone` reads facts and kernel sections only. Balances change only through `ledger.py`. Every refusal happens before anything changes and has its own test. `kernel_order.txt`, `state_schema.json`, `openapi.json` and `schema.d.ts` are regenerated. Figures in the view come from `format_kroner`; texts hold no amount.

**Never:** Building other options' content or effects (6.3/6.4, 7.1, 7.3, 8.2-8.5), lønn, the job view, a card payment, a confirm sheet, an e2e test, or a new error code.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Buy | goal 3, month 44-56, 40 000 current + 30 000 savings | 60 000 paid (current, then 20 000 moved from savings), choice record kind `option`, `experience_bought` true, offer row shows `taken`, bank list drops it | N/A |
| Can't pay | goal 3, month 50, 59 999 available | `missing_money`, «Mangler 1 kr», stays listed | `invalid_option` |
| Debt | as Buy but `goals.debt` stubbed to 20 000 | `missing_money` | `invalid_option` |
| Too early | goal 3, month 43 | bank shows `locked` «fra 18 år» | `invalid_option` |
| Expired | goal 3, month 57 | thread shows `expired`; not in the bank list; not on `/aaret` | `invalid_option` |
| Other goal | goal 1 or 2, month 44 | no offer message, not listed | `invalid_option` |
| Twice | experience bought, take again | unchanged | `invalid_option` |
| One at a time | prepared `moped` item, `owns_moped` true | not listed, offer not proposed | `invalid_option`; open again when false |
| Blocked | prepared item requiring `has_job`, false | `blocked` with its line | `invalid_option` |
| Effect | prepared item with `flag_set` | flag set under the choice's cause | N/A |
| Setup | gift not done | — | `wrong_step` |
| No item | an option with no `options/` item | — | `invalid_option` |
| Bad content | rule ≠ FR-48, `one_at_a_time` without `held_flag`, a non-derived flag, an offer message for an option with no item, an item for `savings_bsu` | check fails naming the file | CI fails |

</intent-contract>

## Code Map

- `backend/app/shared/engine/content_model.py` -- `UnlockOption` (:214), `Message`/`OfferArrival` (:958-1017), `Expense` (pattern for a new kind, :1025), `REQUIRED_TEXT_KEYS["phone"]` (:1327), `TEXT_KIND_PLACEHOLDERS`/`TEXT_KEY_PLACEHOLDERS` (phone entries), `LibraryVersion` (:1527: add `options`, sort check, `option(id)`); add `OptionRule`, `OPTION_RULES`, `OptionCondition`, `OpenOption`
- `backend/app/shared/content/loader.py:246-360` -- `_load_library`: read optional `options/` like `expenses/`; library-level `option_errors`
- `backend/app/shared/content/check.py` -- `Kind`/`MODELS` (:85), `typed_effects` (:204, generalise to a list of refs for reuse), `check_item` (:824): `_open_option_errors` (rule, held flag, conditions' flags derived and listed, effect kinds listed, texts); `option_errors(options, messages)`: an offer message's option has an item
- `backend/app/shared/engine/choices.py` -- `ChoiceRecord.kind`, `record_choice(kind=)`
- `backend/app/shared/engine/unlocks.py` -- add `row_for(config, option, goal)` and `has_closed(row, month)` so callers never read months
- `backend/app/shared/engine/ledger.py:476-487` -- `money_for_choices`, `missing_for_choice` (reuse); `pay(row="choice", part="purchases")`
- `backend/app/shared/engine/goals.py:103-112` -- `debt`, `available_money` (reuse)
- `backend/app/shared/engine/effects.py` -- `option_possible`, `apply_effects` (reuse)
- `backend/app/features/phone/engine/options.py` (new) -- `TakeOptionAction`, `apply_take_option`, `option_state`/`option_view`, `taken_before`, `provide_experience_bought`, `AFTER_DEBT_OPTIONS`
- `backend/app/features/phone/engine/messages.py:184` -- `propose_offer_messages`: skip spent/held options
- `backend/app/features/phone/engine/view.py` -- `MessageRowView.option`, `PhonePart.options`, `_stored_row` builds the offer's `OptionView`
- `backend/app/features/phone/contrib.py` -- `add_action(TakeOptionAction, …, starts_next_month=False)`, `add_fact("experience_bought", 60, …)`
- `backend/app/features/explain/engine/view.py:155` -- `_Texts.choice` names an option record by the item's name
- `backend/app/features/year/engine/view.py:316` -- `_unlocks` drops a closed row
- `backend/app/features/life/engine/gift.py` -- the pattern for record → pay under `choice_cause(seq)`
- Content: `content/library/v1/options/experience.yaml`, `content/library/v1/messages/M-040.yaml`, `content/library/{v1,test-v1}/texts/T-340..T-342.yaml`, `lists.yaml` header comment
- Tests: `app/shared/tests/engine_fixtures.py` (`_message`, `UNLOCK_TABLE`, library builders), `app/features/phone/tests/` (new `test_options.py`), `app/shared/tests/{test_content_model,test_unlocks}.py`, `backend/tests/test_content_check*.py`, `app/features/explain/tests`, `app/features/year/tests/test_year_view.py`, `app/features/money/tests/test_goals_view.py` (stub → real provider where useful)
- Goldens: `backend/tests/kernel_order.txt`, `backend/tests/state_schema.json`, `openapi.json`, `frontend/src/shared/api/schema.d.ts`
- Frontend: `frontend/src/features/phone/Thread.tsx` (+test), `app/(start)/mobil/PhoneStatus.tsx` (pass view, saving, offline), new `frontend/src/features/phone/OptionCard.tsx` (+test), `app/(start)/penger/Bank.tsx` + new `OpenOptions.tsx` (+test; pattern: `EverydayCosts.tsx`), `shared/api/messages.ts`, `shared/test/fixtures/envelopes.ts`

## Tasks & Acceptance

**Execution:**
- [x] `content_model.py`, `choices.py`, `unlocks.py` -- `OpenOption` and friends, `LibraryVersion.options`, text keys, `ChoiceRecord.kind`, `row_for`/`has_closed`; model tests
- [x] `loader.py`, `check.py` -- load and check `options/`, the open-option gate rules; failing-content tests for each Bad-content row
- [x] `features/phone/engine/options.py`, `messages.py`, `view.py`, `contrib.py` -- action, view, fact, offer filter; tests for every matrix row (one per refusal)
- [x] `explain/engine/view.py`, `year/engine/view.py` -- option records in «Hvorfor?», closed rows off `/aaret`; tests
- [x] content v1/test-v1 -- experience item, M-040, T-340–T-342; content check passes
- [x] goldens -- `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts`
- [x] frontend -- `OptionCard`, `Thread`, `PhoneStatus`, `OpenOptions` in `Bank`; Vitest for available, missing, locked, expired and the sent action
- [x] docs -- spine (options kind, `take_option`, `ChoiceRecord.kind`, phone view part, `experience_bought`), PRD addendum «Open option schema» (as built), `epics.md` 5.4 «As built», `deferred-work.md`, `sprint-status.yaml` (`review`)

**Acceptance Criteria:**
- Given a goal-3 playthrough in month 44, when the month opens, then M-040 arrives, its thread shows the same name, price and status as the bank's row, and «Kjøp» on either sends `take_option` with the same result.
- Given the experience was bought, when month 60 ends, then `goals.check` sees `experience_bought` true from `phone`'s provider.

## Spec Change Log

## Review Triage Log

### 2026-12-10 — Review pass
No earlier triage logs exist for this story. Layers: intent alignment (IA), blind hunter (BH), edge case hunter (EC), verification gap (VG). Rows marked «avgjort uten menneske» were settled by the loop on the caller's instruction to keep building.
- verdicts: 30 findings — high 0, medium 2, low 17, false 11, maybe-false 0
- findings:
  - `false` `reject` IA1: the #83 family loan and payment plan have no rule — FR-48 says they aren't open options (an event or crisis gives them), so they come with 7.4/7.8; the story's AC3 builds the rules «with the experience and prepared options».
  - `low` `patch` IA2: an option whose effect isn't possible shows `available` while the action refuses — grouped with EC1; the check now refuses money effects on an open option, and the remaining kinds (flags, monthly cost) are always possible.
  - `false` `reject` IA3: rule 13 tested only with a monkeypatched debt — `goals.debt` is 0 until Epic 7 by design (3.6); the stub proves the experience reads `available_money` after debt.
  - `false` `reject` IA4: expired shows only in the thread — FR-48: «the message shows the offer as expired»; the bank lists what can be taken.
  - `false` `reject` IA5: every refusal is the generic `invalid_option` — the spec's decision (as 5.3 and event options); what's missing is shown before the tap as the locked button's reason.
  - `false` `reject` IA6: the change reaches past `phone` — the kernel parts (content kind, `ChoiceRecord.kind`, `unlocks` helpers) are shared by design (AD-21) and recorded in the spine.
  - `false` `reject` IA7: the bank lists the experience locked before month 44 — EXPERIENCE «Open options»: «or a lock with the age».
  - `false` `reject` IA8: no `/jobb` rows — the story's AC3: «the job view comes in 6.3»; `OptionView` is ready for it.
  - `low` `defer` BH1: a held option shows «Kjøpt.» even for a job, a loan or a gift — no v1 option can be held; deferred to the option stories, avgjort uten menneske.
  - `false` `reject` BH2: `taken` wins over `locked`/`expired` — a held option is neither listed nor offered, so no thread shows it before it opens; after closing, «Kjøpt.» is the right line for a bought experience (now pinned by a test).
  - `low` `defer` BH3: taking a one-at-a-time option can't set its held flag itself — by AD-16 the owning slice's fact does; grouped with EC3, deferred with the contract written down.
  - `false` `reject` BH4: `/aaret` shows the experience open after it is bought — `/aaret`'s post-its say when an option unlocked by age (UX-DR31), not whether it was bought; a bought one stays unlocked.
  - `low` `defer` BH5: the purchase is named only «Kjøp» in the bank and has no Hjem summary row — same as event purchases today; deferred.
  - `medium` `patch` BH6: DESIGN «Option row» and EXPERIENCE «Open options» weren't updated though the build adds a description and a button — dated «Built» notes added to both.
  - `low` `patch` BH7: `require_open` has no production caller although the spec names it — `apply_take_option` calls it after the item lookup.
  - `low` `patch` BH8: M-040 says «ut sommeren», repeating `closes` — the sentence is dropped; the sender `bank` is kept (rejected part: the group may polish drafts).
  - `low` `reject` BH9: locked «Kjøp» in the thread has no description while saving, or on a finished life — the bank's other controls have the same gap while another action saves; the window is short and the fix needs a new reason element; avgjort uten menneske.
  - `low` `reject` BH10: refusals untested above the engine — the pipeline maps every engine refusal to its envelope generically, tested with other actions; each refusal has its engine test.
  - `false` `reject` BH11: the option list lives in the phone part — the story's extension points put the option rows in `phone`'s view part; the spine records it.
  - `low` `reject` BH12: `TakeOptionAction.option` accepts `savings_bsu` — refused with `invalid_option` (no item); narrowing the type adds API surface for no player gain.
  - `low` `reject` BH13: the end-to-end test adds money under the pengegave cause — test-only state with no wage before Epic 6; the cause-link check passes, and no view in the test reads that cause.
  - `low` `patch` BH14: no test for `taken` against `expired` — added: bought in 50, the thread shows `taken` in 57 and the bank doesn't list it.
  - `medium` `patch` EC1: a money effect on an option isn't in the status and can raise a LedgerError (500) after the price is paid — the content check refuses an open-option effect with money; test added.
  - `low` `patch` EC2: `option_possible` is judged before the payment — same root as EC1; with no money effect, the remaining kinds don't depend on the balance.
  - `low` `defer` EC3: a one-at-a-time item whose effects never make its held flag true can be bought repeatedly — grouped with BH3; deferred.
  - `low` `patch` EC4: «Hvorfor?» looks the option up with its stored version, so a version bump breaks the view — looks it up by id, like the event branch.
  - `low` `reject` EC5: available but `locked` (setup open) has no reason — the phone and the bank aren't reachable under the setup gates; a finished life is the BH9 case.
  - `low` `reject` EC6: the thread passes no `savingId` — grouped with BH9.
  - `false` `reject` EC7: the spec's refusal order puts «not open» before «spent» — every case refuses with the same `invalid_option`, and `require_open` now runs first anyway.
  - `low` `patch` VG1: the bank's pending `take_option` (Flytt keeps its label, locked) has no test — added to `BankStatus.test.tsx`.

### 2026-12-10 — Etter merge (/code-review)
- A review of the stories merged after 5.4 (#372–#376) found one 5.4 leftover; fixed on `fiks/review-etter-merge`.
- findings:
  - `[low]` `[patch]` (doc) Etter merge (/code-review, 2026-12-10): `explain/engine/view.py`'s module docstring and `test_explain.py`'s test docstring still said the item's name comes «from the pinned library at the stored version», but EC4's patch looks the option up by id alone, like the event branch. Both docstrings now say it is looked up by id in the pinned library and the record's `event_version` isn't checked. No code changes.

## Design Notes

```python
def apply_take_option(state, action, ctx):
    if not ctx.facts["gift_done"]: raise ActionRefused("wrong_step")
    item = ctx.content.options.get(action.option)      # None -> invalid_option
    status = option_state(state, ctx.config, ctx.facts, item, month)
    if status.kind != "available": raise ActionRefused("invalid_option")
    if not option_possible(state, item.effects, ctx.effects, ctx): raise ...
    state, seq = record_choice(state, kind="option", event_id=item.id, ...)
    cause = ledger.choice_cause(seq)
    if price: state = ledger.pay(state, price, cause=cause, flow_class="out", part="purchases", row="choice")
    state, _ = apply_effects(state, item.effects, cause, ctx)
```

`option_state` is the one place that decides the status; the action, the bank list, the thread and the offer filter all call it.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports && uv run python -m app.cli content check` -- expected: clean (offer gate warns 7 of 8)
- `cd backend && uv run pytest app/shared app/features/phone app/features/year app/features/explain app/features/money tests/test_kernel.py tests/test_content_check.py tests/test_messages.py` -- expected: pass
- `cd frontend && npm run api:check && npm run typecheck && npm run lint && npx vitest run src/features/phone "src/app/(start)/penger" "src/app/(start)/mobil"` -- expected: pass

## Auto Run Result

Status: done (2026-12-10).

**Summary:** Open options can be taken. A new content kind `options/` (`OpenOption`, keyed by the FR-18 option name) holds each option's FR-48 rule, held flag, conditions, texts and effects; months and price stay in the FR-18 row. `phone` adds `take_option{option}` (refuses `wrong_step`, then `invalid_option` before anything changes; records a choice of kind `option`; pays with `ledger.pay(row="choice")`; applies effects), one `option_state` used by the action, the bank's «Kan kjøpes eller selges», the offer's thread and the offer proposer, and the `experience_bought` fact. The experience is paid only when `goals.available_money` covers it (rule 13). v1 gets the experience item and its month-44 offer M-040, so goal 3 can be reached. `/aaret` drops a row after its `closes` (5.3's deferral).

**Files changed:**
- `backend/app/shared/engine/content_model.py` -- `OpenOption`, `OptionCondition`, `OPTION_RULES`, `LibraryVersion.options`, phone text keys `option.missing/taken/expired`
- `backend/app/shared/engine/choices.py`, `selection.py` -- `ChoiceRecord.kind` (default `event`), `event_records()`
- `backend/app/shared/engine/unlocks.py` -- `row_for`, `has_opened`, `has_closed`, `last_month`
- `backend/app/shared/content/loader.py`, `check.py` -- load and check `options/` (FR-48 rule, held flag, derived conditions, typed effects without money or derived flags, a table row, no placeholders; an offer message needs its item)
- `backend/app/features/phone/engine/options.py` (new), `messages.py`, `view.py`, `contrib.py` -- action, status, view, fact, offer filter
- `backend/app/features/explain/engine/view.py` -- «Hvorfor?» names an option choice by the item's name
- `backend/app/features/year/engine/view.py` -- closed rows leave `/aaret`
- content: `v1/options/experience.yaml`, `v1/messages/M-040.yaml`, T-340–T-342 in v1 and test-v1, `lists.yaml` comments
- frontend: `features/phone/OptionCard.tsx` (new), `Thread.tsx`, `mobil/PhoneStatus.tsx`, `penger/OpenOptions.tsx` (new), `Bank.tsx`, `shared/api/messages.ts`, fixtures
- tests: `phone/tests/test_options.py` (new) and updates in shared, year, explain, content check/loader, kernel, messages, game API, Vitest
- goldens: `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts`, nine `ci-*.json` views
- docs: spine, PRD addendum «Open option schema» (as built), DESIGN «Option row», EXPERIENCE «Open options» and «Message», `epics.md` (5.4 as built), `deferred-work.md`, `sprint-status.yaml` (`review`)

**Decisions without a human (2026-12-10):** the cached `epic-5-context.md` was used although planning files changed after it was compiled (stories 3.4-3.6 and 5.3); the changes are in those specs, which were read, so it wasn't recompiled. The intent-alignment layer got the skill's short invocation plus the epics.md story text, since the invocation alone only named the story. The other decisions are in the Intent.

**Review:** 30 findings (high 0, medium 2, low 17, false 11). Patched: 2 medium entries (UX documents updated; the check refuses money effects on an open option) and 5 low entries (`require_open` called, «Hvorfor?» lookup by id, M-040 no longer names its last month, a taken-vs-expired test, a pending-take bank test). Deferred: the «Kjøpt.» text for held options, the held-flag contract for one-at-a-time options, naming the purchase in the bank. Rejected: 11 false and 8 low, each with its reason in the triage log.

**Follow-up review:** not recommended. Two medium entries were patched, but both are verified (the documents were read back; the new check test ran green), so no unverified risk can be named. Patched counts: medium 2 entries, low 5 entries.

**Verification:** `ruff check`, `ruff format --check`, `lint-imports` (4 kept), `app.cli content check` (passed, 10 warnings incl. the offer gate: v1 has 1 of 8 offer messages); pytest `app/shared app/features/phone app/features/year app/features/explain app/features/money tests/test_kernel.py tests/test_content_check.py tests/test_messages.py` -- 1197 passed. The implementer also ran `test_game_api`, `test_content_loader`, `test_openapi`, `test_seed` and 14 other API test files against a local Postgres before the review fixes (549 passed). Frontend: `api:check`, `typecheck`, `lint`, `prettier --check` pass; Vitest on phone, penger and mobil -- 107 passed (the implementer's full `npm test`: 720 passed). Left to CI: the whole backend suite, the whole Vitest run after the fixes, and Playwright.

**Residual risks:** No test plays library v1 itself to month 44 and buys the experience (the end-to-end test uses fixture content); the frontend's option tests use hand-built views. Only the experience is a real option, so the held/one-at-a-time paths are proven only with prepared options. The purchase isn't confirmed by a sheet.
