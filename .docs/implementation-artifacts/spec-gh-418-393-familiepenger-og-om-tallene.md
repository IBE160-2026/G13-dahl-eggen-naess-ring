---
title: 'Fix #418 and #393: family money keeps the event open, and «Om tallene» explains the month-end limit of «Hvorfor?»'
type: 'bugfix'
created: '2026-12-13'
status: 'done'
baseline_commit: '120a6417427b7e6772010fc41e6ff36d7eaf3be8'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** (#418) In a regular event, «Spør mamma om hjelp» with an answer that gives money (a loan or a gift) is recorded as the month's choice and closes the event: the money lands in the accounts and the player keeps both the money and the problem (E-004: the cracked screen). (#393) Entries booked at month end (planned activities among them) are emptied by `ledger.open_month` when the next month opens, so they never show in «Hvorfor?» or as a «Tidligere valg» note, and nothing tells the player.

**Approach:** (#418, the group's option (b), decided 2026-12-13) An answer with money no longer answers the event. The money moves at once under `system:family` (as the card warning does since Story 7.4), the event stays open with mum's answer under the option, and the player then picks one of the event's other options, so the family money can pay for the repair. Applies to every regular event with `family_help` (v1: E-004, E-327; test-v1: E-900). (#393, the group's option (a), decided 2026-12-13) Accept the limit for the playtest and say so on «Om tallene» in one short draft text; the real fix (keeping the previous month's entries readable) goes to `deferred-work.md` for after the playtest.

## Boundaries & Constraints

**Always:** asking again in the same event and month reads the stored answer and moves nothing (FR-27); advice, no and owed behave as before; the card warning's and the crisis step's asking stay as they are; new player text is a draft, marked as the repo marks drafts, and listed in the PR.

**Never:** no library v1 content change (E-004/E-327 keep their options); no API or OpenAPI change; no new disclosure id (D1-D26 stay the Rule Set's list); no change to `ledger.open_month`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Loan or gift | E-004 open, answer `lend_all`/`lend_part`/`gift` | Money in the current account under `system:family`; no choice record, no result; event still open; the answer is under the option | N/A |
| Then the repair | after a loan, `event_choice` «Reparere skjermen nå» | The repair is the month's choice; its result shows mum's line | N/A |
| Ask again | money answer already taken | State unchanged | N/A |
| Advice/no/owed | as today | Event open, nothing moves | N/A |
| Refusals | wrong step, no event, bad option | Same codes as today | ActionRefused |

</frozen-after-approval>

## Code Map

- `backend/app/features/credit/engine/family.py` -- `apply_ask_family`: replace the money branch (record_choice, apply_effects, append_result) with `take_money(state, answer, FAMILY_CAUSE)`; update the module docstring and `apply_family_help`'s docstring (nothing applies the effect now); drop unused imports.
- `backend/app/features/credit/engine/warning.py` -- docstring only if it says the event path differs.
- `backend/app/features/credit/engine/view.py` -- `_family_answers` already shows any stored answer while the event is open; `_family_results` already puts mum's line on any result of that event once the money is taken. No logic change expected.
- `backend/app/features/life/engine/event.py:14` -- docstring mentions the money answer.
- `backend/app/features/credit/tests/test_family.py`, `backend/tests/test_family_help.py` -- tests that assert the old «money is the month's choice».
- `frontend/src/features/life/EventScreen.tsx` -- comment only; the announce path already reads the note after any ask.
- `frontend/e2e/familiehjelp.spec.ts` -- the loan test: event stays open, then «Reparere skjermen nå».
- `frontend/src/features/explain/AboutNumbers.tsx` (+ test, + `frontend/e2e/forklaring.spec.ts` h2 list) -- a client-owned section after the groups for #393.
- Docs: PRD FR-27 and FR-38, EXPERIENCE (event option row, surface 27), epics Story 7.4 and 9.1, `spec-7-4-ask-my-family-for-help.md` note, `deferred-work.md`.

## Tasks & Acceptance

**Execution:**
- [x] `family.py` -- money answer: `take_money` under `FAMILY_CAUSE`, return; docstrings.
- [x] backend tests -- rewrite the loan/gift tests to the new behaviour (event open, no record/result, `system:family` entry, ask again unchanged, then `event_choice` on the cost option closes it, its result carries mum's line, cause links clean).
- [x] `AboutNumbers.tsx` -- section «Om forklaringene» with one closed `<details>` (title and text exported constants, marked as drafts); unit test.
- [x] e2e specs -- update `familiehjelp.spec.ts` and `forklaring.spec.ts`.
- [x] docs -- as in the Code Map.

**Acceptance Criteria:**
- Given E-004 open and a loan drawn, when the player asks mum, then the event stays open, the current account rose by the loan, and «Reparere skjermen nå» can then be chosen and is the month's choice.
- Given «Om tallene», when it loads, then after the six groups a section explains that «Hvorfor?» and «Tidligere valg» only cover the open month.

## Design Notes

Option (b) could also hold the money until a cost option is chosen. Rejected: it needs `life`'s `event_choice` to call into `credit` (AD-21 boundary) and a rule for which option is "what the event is about". Paying out at once reuses the card warning's tested path, and a loan is owed whatever the player picks next. The family option's own wellbeing (stress −1) no longer applies; the option picked next carries the month's wellbeing.

The «Om tallene» note is client words, like the page's lead: the page's library rows are the Rule Set's D1-D26, and this note is a temporary game limit, not a simplification of reality, removed when the deferred fix lands.

## Verification

**Commands:**
- `cd backend && uv run pytest app/features/credit/tests/test_family.py tests/test_family_help.py app/features/credit/tests/test_card_warning.py -q` -- pass
- `cd backend && uv run ruff check app && uv run ruff format --check app tests` -- clean
- `cd frontend && npx vitest run src/features/explain src/features/life/EventScreen.test.tsx` -- pass; `npx tsc --noEmit` and lint clean

## Implementation Notes

- Implemented directly in the build session (no separate implementation subagent): the build already ran as a dispatched agent, and a fresh one would re-derive the same investigation.
- `apply_ask_family` now ends in `take_money(state, answer, FAMILY_CAUSE)`, the card warning's call; `take_money` already ignores answers with no money and answers already taken, so advice/no/owed and asking again need no branch. Unused imports dropped.
- `credit/engine/view.py` needed no logic change: `_family_answers` shows any stored answer while the event is open, and `_family_results` puts mum's line on the next option's result once the money is taken. Docstrings updated.
- The test of the repair after a loan lives in `backend/tests/test_family_help.py` (real kernel), since `credit`'s slice tests can't import `life`'s `event_choice`.
- #393: the note is client words in `AboutNumbers.tsx` (drafts: `MONTH_END_HEADING`, `MONTH_END_TITLE`, `MONTH_END_TEXT`), with no `data-disclosure` attribute, so the e2e count of library rows stays. `forklaring.spec.ts` now expects the extra h2 last.
- No library content changed: `content check` passes on v1 with 0 schema errors and 0 failed gates (12 warnings, as on main).

## Spec Change Log

## Review Triage Log

Pass 1 (blind hunter BH, edge case hunter EC, verification gap VG):

- `medium` patch BH: the spine (AD extension-points table, `credit` row) still said a money answer is the month's real choice. Updated in this PR.
- `false` reject BH: the spec is missing from the patch. Deliberate: the spec is the claims file, given only to the edge-case layer.
- `low` patch BH/VG: stale comments (`lists.yaml` family_help, `content_model.own_action`, T-557's header in both libraries, E-004's option comment, `test_kernel._family_answer`). Comments and docstrings only; no text or field changed.
- `low` reject BH/EC/VG: the family option's `stress`, `result` and `marker` can no longer show. Removing them is a library v1 content change and the schema needs them; listed in the PR for the group, and the E-004 comment says so. The PRD sentence now says the option's wellbeing never applies.
- `medium` patch BH: the month-end text said entries «forsvinner» when the next month starts, but `continue` books them and `open_month` empties them in one action (`pipeline.py:260`), so they never show. Text, PRD, epics, EXPERIENCE and deferred-work now say «vises ikke» / never shows.
- `low` patch BH/EC: mum's line also lands on a free option's result after money was taken. Kept (the loan or gift was taken either way); docstring and EXPERIENCE now say so.
- `low` patch BH: keeping the money and picking the free option was not recorded as accepted. The PRD sentence now says so; listed for the group in the PR.
- `low` patch BH: asking no longer shows in `/aaret` or the ending. True by design (asking is not a choice); the PRD sentence now says so.
- `low` reject BH: the e2e doesn't prove the repair is locked before asking. The real-kernel backend test proves it with 1 000 kr; the seeded life in the e2e has savings.
- `medium` patch BH: the new e2e read the state right after the click. It now waits for the action's response first, as `krise.spec.ts` does.
- `low` patch VG/BH: the note's `loaded.kind === "ok"` guard was not asserted. Both the loading and the failed state now assert the note is absent.
- `low` reject BH: the client draft texts aren't in the text approval. They are listed in the PR for the group, as client drafts are (`messages.ts`).
- `low` reject BH: EXPERIENCE's component rows don't repeat the limit. Surface 27, PRD FR-38 and epics 9.1 record it.
- `low` patch BH: a docstring in `test_family_help.py` broke oddly. Rewrapped.
- `low` reject EC: a family option with other effects would skip them. No library has one, and before #418 such effects ran only on a money answer; a content-check rule adds surface for a case no content reaches.
- `low` reject EC: the loan can be paid back while the event is still open. Money actions are allowed in any open month (FR-45), and the card warning works the same way; the result's line about the loan stays true.
- `low` reject EC: `apply_family_help` has no caller. Kept for the effect table's `possible` and amounts; its docstring says no action applies it.
