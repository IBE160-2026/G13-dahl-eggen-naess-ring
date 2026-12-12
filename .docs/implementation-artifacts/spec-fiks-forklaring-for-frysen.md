---
title: 'Fiks: forklaringer før frysen (#426, #473)'
type: 'bugfix'
created: '2026-12-12'
status: 'done'
baseline_revision: 'a2695f08c884ecf5ac737618aaf288e42af2fc5f'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: ['multiple-goals', 'oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** (1) The «Forenklet» trigger table (`explain/engine/disclosures.py`) has no row for D4 (credit approval), D5 (consumer loan rate), D20 (payment plan) or D21 (consumer loan), although Epic 7 has built the card, the consumer loan and the crisis step's payment plan; checked on main 5542ef7d and this branch's base a2695f08: all four are missing, so the notes never show and only «Om tallene» has them (#426). (2) A savings-target bank message that doesn't fit the month's message cap is carried to the next month with its params, so it can name a target the player has since replaced or bought; it only happens if `messages_per_month` is tuned below 3 (#473, Story 9.5's rejected review finding 5).

**Approach:** Add the four rows to the trigger table, reading only `app.shared`. D4, D21 and D5 sit on the bank from the month the card's or the loan's FR-18 row opens (month 37), as D11 does. D20 gets a seventh screen, `crisis`: the crisis step shows the note while it offers «Del opp hele kortgjelden». For #473, a message candidate can say it is never carried (`carry=False`); the savings target's candidates do, so one that doesn't fit is dropped, and the proposer proposes the pinned target's threshold again next month.

IDs: FR-25, FR-26, FR-32b, FR-40, FR-43, FR-55, FR-57; NFR-2, NFR-8; AD-8, AD-13, AD-16, AD-21; UX-DR23, UX-DR27, UX-DR28. Rule set: rules 4-6, 15, D4, D5, D20, D21.

Reserved on #294 for this fix: T-910–T-919 (posted). Used: none (D4, D5, D20 and D21 already have their texts, T-653, T-654, T-669, T-670). Message IDs: none needed (M-280–M-289 stay free). Kernel order (explain facts 142–149): none used.

## Boundaries & Constraints

**Always:** a trigger reads only `app.shared` (facts, ledger, the stored selection, the library, the FR-18 table); the trigger table lists each id once; the API change (`DisclosureScreen` gains `crisis`) is regenerated, never written by hand: `openapi.json` with `uv run python -m app.cli openapi --output ../openapi.json`, `schema.d.ts` with `npm run api:types`, `backend/tests/state_schema.json` with `uv run python -m tests.test_kernel`, and the view fixtures with the README's seed and dump commands on a scratch database; the frontend gets the crisis disclosures as a prop from `/hjem`, as the recap does (features don't import each other).

**Never:** change `shared/engine/kernel.py`, `seeded_runs.py`, the `belongings` or `work` slices, or any event or message in `content/library/v1/`; build #471 (the result line and the hub tile's after-plan mark wait for the group); D7 (#419); new texts or tuning figures.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Before 18 | month 36 | no D4, D5, D21 | none |
| Card and loan open | month 37 | bank: … D11, D4, D21, D5 in that order | none |
| Plan offered | crisis open, card owes 4 000 kr, no plan, month 45, the event has the plan's text | D20 on screen `crisis` | none |
| No plan offer | card owes 0, or a plan runs, or month 60, or the event lacks the text, or no crisis open | no D20 | none |
| Target replaced | cap 1, a bank message fills it; target A passes 50 % in month M; the player pins B before M+1 | M+1 gets no message naming A; B's own threshold comes when B passes one and there is room | none |
| Same target, no room | cap 1, a bank message fills month M; A passes 50 % | no carried item; month M+1 proposes A's 50 % again (or a higher one) | none |

</intent-contract>

## Code Map

Paths are relative to the worktree `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe\.claude\worktrees\fiks-forklaring-frys` (branch `fiks/forklaring-for-frysen`). Work only there.

- `backend/app/features/explain/engine/disclosures.py` -- `TRIGGERS`, `_Now`, `DisclosureScreen`; add rows and the `crisis` screen; module docstring names the rows.
- `backend/app/shared/engine/selection.py:186` `MessageCandidate`; `:462-508` `select_messages` (the bank's `carried`); `:233` `crisis_item` (read by D20).
- `backend/app/shared/engine/content_model.py:1454` `CrisisEngineOptions.text`; `LibraryVersion.event`.
- `backend/app/features/credit/engine/crisis_month.py:209` `_own_options`, `plan.py:181` `plan_option` -- the plan option's rule, read-only (mirrored, not imported).
- `backend/app/features/explain/engine/savings_target.py:305` `propose_savings_target_messages` -- `carry=False`; docstring «Bank messages».
- Tests: `backend/app/features/explain/tests/test_explain.py` (disclosure rows, the trigger-table test at the end), `test_savings_target.py`; `backend/app/shared/tests/test_messages.py` (the bank fill and carrying); `backend/tests/test_disclosures.py`, `tests/test_savings_target.py` (whole kernel).
- `frontend/src/features/credit/CrisisStep.tsx` (+ `.test.tsx`, `Crisis.module.css`) -- `disclosures` prop, `HeadingRow` + `DisclosureInfo` by the h1, `DisclosureNote` under the event's text.
- `frontend/src/app/(start)/hjem/HjemStatus.tsx:335` -- passes `disclosuresFor(view, session, "crisis")`.
- `frontend/src/shared/ui/Disclosure/Disclosure.tsx` -- header comment lists the screens.

## Tasks & Acceptance

**Execution:**
- `disclosures.py` -- rows D4/D21/D5 on bank after D11 (`opened("credit_card") or opened("consumer_loan")`, `opened("consumer_loan")` twice); D20 on `crisis` with `_Now.plan_offered` -- #426.
- `selection.py` -- `MessageCandidate.carry: bool = True`; `select_messages` carries only candidates with `carry` -- #473.
- `savings_target.py` -- candidates with `carry=False` -- #473.
- `openapi.json`, `schema.d.ts`, `state_schema.json`, view fixtures -- regenerate.
- `CrisisStep.tsx`, `HjemStatus.tsx`, `Disclosure.tsx` -- the crisis screen's note and (i).
- Tests for each matrix row (backend explain and selection, vitest for `CrisisStep`).
- Docs: PRD FR-25 and FR-40 «As built» lines, epics 7.3 and 9.3 «As built», EXPERIENCE.md's disclosure row (the crisis step is a seventh screen), Story 9.5's spec note is history (not edited).

**Acceptance Criteria:**
- Given an active life in month 37, when `GET /api/game` builds `explain.disclosures`, then D4, D21 and D5 are listed for `bank` after D11.
- Given the crisis step offers the payment plan, when /hjem renders `CrisisStep`, then the D20 note shows under the event's text, and after «Skjønner» it sits behind the (i) by the h1.
- Given library v1, when `uv run python -m app.cli content check` runs, then it passes with the same WARN lines as before.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 20 findings — high 0, medium 1, low 12, false 7, maybe-false 0
- findings:
  - `[low]` `[reject]` (Verification gap, other) `carry=False` changes priority: a carried message went before this month's bank messages, a re-proposed threshold comes after `phone`'s (order 20), so with a cap below 3 that is filled every month it could keep losing — only below v1's cap of 3 (the same condition as #473), and `phone`'s bank messages are threshold messages that run out; a priority rule adds a branch to the shared fill. Recorded under Design Notes.
  - `[low]` `[patch]` (Intent 1) `selection.py` can be read as «the kernel» (spine: «the kernel's `selection.py` and `pipeline.py`»), which the task said to route around — the task names `kernel.py`; the change is one defaulted field and one filter, needs no `explain` knowledge, and is recorded under Design Notes and as a group decision (#473).
  - `[medium]` `[patch]` (Intent 2, Blind 1) PRD FR-55, the spine's messages bullet and epics 9.5 still say a bank message that doesn't fit is carried — added «As built (#473)» to PRD FR-55, the spine's «Messages (Story 5.2)» bullet and epics 9.5.
  - `[false]` `[reject]` (Intent 3) #473's tests are unit-level, not where the player sees the message — they run the real `select_messages` with the real proposer, and `messages.arrived` is what the phone shows; at cap 3 nothing changes, as the issue says.
  - `[low]` `[patch]` (Intent 4, Blind 3) `HjemStatus.forenklet.test.tsx` builds a crisis step the engine can't produce (claims month 60, no `payment_plan` option) — the step now has the `payment_plan` option and the comment no longer claims month 60.
  - `[false]` `[reject]` (Intent 6) D21/D5 from month 37, D4 regardless of credit use, are the diff's own choices — documented in Design Notes, PRD FR-25/FR-40, epics 7.3/9.3; listed as group decisions in the run's report (#426).
  - `[low]` `[reject]` (Edge 1) same priority/starvation claim as the Verification-gap row — same reason.
  - `[low]` `[reject]` (Edge 2) an older document's carried savings message (`carry` true) can still name a replaced target — needs a document saved with the cap below 3, which v1 never had; dropping it would put `explain`'s group knowledge into the shared step.
  - `[low]` `[patch]` (Blind 1) see Intent 2's row.
  - `[false]` `[reject]` (Blind 2) no acceptance criterion for #473 — the fix is an edit of this spec; the matrix's two #473 rows are tested.
  - `[low]` `[patch]` (Blind 3) see Intent 4's row.
  - `[low]` `[reject]` (Blind 4) nothing guards D20's mirror of `credit`'s rule — `test_crisis_month.py` checks D20 against `_offered` on the real kernel (offered and taken), and the module docstring says it mirrors the rule; a full cross-check grid adds tests for a rule nobody is changing before the freeze. Residual risk.
  - `[false]` `[reject]` (Blind 5) D4's `or` can't be told apart in v1 — no bad outcome: both rows open in 37; the `or` says what D4 covers (card and loan) and stays right if the table is tuned.
  - `[false]` `[reject]` (Blind 6) the «bought» case of #473 is untested — a bought target clears the pin, so the proposer proposes nothing (Story 9.5's cleared tests), and with `carry=False` nothing is carried; no new path.
  - `[low]` `[reject]` (Blind 7) starvation, and a threshold passed then lost before there is room is never sent — first part as the Verification-gap row; the second is the proposer's rule (it sends the highest threshold passed now), unchanged from 9.5.
  - `[false]` `[reject]` (Blind 8) the Verification section and Code Map don't match the diff — the fix edits this spec; the real commands run are in the Auto Run Result.
  - `[low]` `[patch]` (Blind 9) EXPERIENCE.md's «Crisis» row doesn't mention the note — one «(2026-12-12, #426)» sentence added.
  - `[low]` `[patch]` (Blind 10) PRD FR-25's 7.3 bullet still says D5 and D21 are not built — pointer «Superseded for D5 and D21 by the #426 line below.» added.
  - `[low]` `[reject]` (Blind 11) month 37 queues four notes on the bank (D11, D4, D21, D5) — one at a time by Story 9.3's rule, each gone after «Skjønner»; whether the loan's two could wait is a UX choice for the group (#426), not a defect.
  - `[false]` `[reject]` (Blind 12) D20's note on a decision screen isn't checked at 320 px or for two (i)s — `krise.spec.ts` and `nedbetalingsplan.spec.ts` reach the real step (where D20 now shows) and run `checkEveryWidth` (axe and horizontal scroll at every width) in CI; the card warning's (i) is named by `warning.info.label`, the disclosure's «Forenklet: <titles>», and the focus after «Skjønner» is tested in `HjemStatus.forenklet.test.tsx`.

## Design Notes

**D4's screen (#426).** The brief gives D4 no «shown first when». As for D1, D2 and D6, it sits on the screen with its figures: the bank, where the card and the loan are offered from 18 (month 37). D4 also names family loans, but those are D7's (#419), so D4 doesn't follow them.

**D5 and D21 at month 37, not M-130 in month 49.** The loan offer is on Penger from the month its FR-18 row opens (Story 7.3), as the card's is; D11 already follows the row, not the message. Order on the bank: D11, D4, D21, D5 (the card first, as before; then the rule for both; then the loan's two).

**D20 on its own screen.** The plan is offered only in the crisis step, a /hjem gate that hides the hub, so a hub or bank note would show only after the offer is gone. The trigger mirrors `plan_option` and `step_options` from shared data: `crisis_open`, the stored crisis event has the `payment_plan` text, the ledger's card balance is above 0, no plan runs (`has_payment_plan`), and the open month is before 60.

**#473 without a kernel change.** The proposer runs every month on the stored state and the pin, so carrying adds nothing for the savings target: a message that doesn't fit is better proposed again next month for the target pinned then. The flag lives on the candidate, so `selection.py` (the shared selection step, not `kernel.py`) needs no knowledge of `explain`. A message carried in an older document keeps arriving as before (the field defaults to `True`).

**Accepted trade-off (#473).** A carried message went before this month's bank messages; a re-proposed threshold now comes in proposer order (21, after `phone`'s bank messages at 20). With v1's cap of 3 nothing changes. Below 3, a threshold can wait longer; it is never wrong. The reading of «`kernel.py` endres ikke» as the file, not the whole shared selection step, is this run's choice and is the group's to overturn (#473).

## Verification

**Commands:**
- `cd backend; uv run pytest app/features/explain/tests app/shared/tests tests/test_kernel.py tests/test_explain.py tests/test_disclosures.py tests/test_savings_target.py -q` -- expected: pass (DB tests need `APP_ENV=ci` and `DATABASE_URL`; the local Postgres is `127.0.0.1:55432`, credentials as in `compose.yaml`; use a scratch database such as `lifemode_fx_e`, never the developer's own `lifemode`). On WinError 10055 run the test alone (#477). Do not run the whole backend suite.
- `cd backend; uv run ruff check; uv run ruff format --check; uv run lint-imports --no-cache` -- expected: clean.
- `cd backend; uv run python -m app.cli content check` -- expected: passes; WARN lines unchanged.
- `cd frontend; npx vitest run --project unit src/features/credit src/app/(start)/hjem; npm run typecheck; npm run lint` -- expected: pass.

## Auto Run Result

Status: done

**Summary.** #426: the trigger table gets D4 (the card's or the loan's FR-18 row has opened), D21 and D5 (the loan's row has opened) on the bank after D11, all from month 37, and D20 on a seventh screen `crisis`, active while the crisis step offers «Del opp hele kortgjelden» (`_Now.plan_offered`, from shared data only). `CrisisStep` shows D20's note under the event's text and the (i) beside the h1, passed in from /hjem. Only D7 is left (#419). #473: `MessageCandidate.carry` (default true); the savings target proposes with `carry=False`, so a threshold that doesn't fit is dropped and proposed again for the target pinned next month.

**Files.** `explain/engine/disclosures.py` (rows, screen, `plan_offered`), `explain/engine/savings_target.py` (`carry=False`), `shared/engine/selection.py` (the field and the filter); tests in `explain/tests/test_explain.py`, `explain/tests/test_savings_target.py`, `shared/tests/test_messages.py`, `tests/test_crisis_month.py`; generated `openapi.json`, `schema.d.ts`, `backend/tests/state_schema.json`, view fixtures `ci-siste.json` and `ci-ferdig.json` (D4, D21, D5 on the bank); frontend `CrisisStep.tsx` (+ test, CSS), `HjemStatus.tsx` (+ `HjemStatus.forenklet.test.tsx`), `Disclosure.tsx` (comment); docs PRD FR-25, FR-40, FR-55, spine «Messages», epics 7.3, 9.3, 9.5, EXPERIENCE.md «Disclosure» and «Crisis» rows.

**Review.** 20 findings: 6 rows patched (1 medium, 5 low: docs and one test fixture), 0 deferred, 14 rejected (7 false, 7 low not worth the complexity or a group choice). Follow-up review: false (one medium patched, docs only; no high).

**Verification.** Implementation subagent: explain, shared, credit tests plus `test_kernel`, `test_explain`, `test_disclosures`, `test_savings_target`, `test_crisis_month`, `test_messages`, `test_openapi` 1208 passed; `test_seed` (fixtures up to date), `test_seeded_runs`, `test_replay`, `test_loan_offer`, `test_card_warning`, `test_content_check` 153 passed, on the scratch database `lifemode_fx_e`. Parent: `ruff check`, `ruff format --check`, `lint-imports --no-cache` clean; `app/features/explain/tests` and `shared/tests/test_messages.py` 142 passed; vitest credit, hjem, Disclosure 194 passed, then 183 passed (credit, hjem) after the review patch; `npm run typecheck`, eslint and prettier clean; `content check` passed, 0 errors, v1 WARN lines `months_without_event` 14, `months_without_invitation` 3, `follow_ups_per_run` 2.17 (the same as before this branch; `offer_messages` was closed by the base #431). `frontend/e2e/` searched: no assertion names a changed text; `krise.spec.ts` and `nedbetalingsplan.spec.ts` now meet D20's note on the real step (axe and width checks run in CI).

**Residual risks.** D20's trigger mirrors `credit`'s plan rule by hand; one real-kernel test ties them. Four notes in a row on the bank in month 37. The scratch databases `lifemode_fx_e*` remain on the local Postgres.
