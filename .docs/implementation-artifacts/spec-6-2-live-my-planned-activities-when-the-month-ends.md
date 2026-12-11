---
title: 'Story 6.2: Live my planned activities when the month ends'
type: 'feature'
created: '2026-12-10'
baseline_commit: '54ca8792b32e000e09073cdc6a81a4b743ee924d'
baseline_revision: '54ca8792b32e000e09073cdc6a81a4b743ee924d'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-6-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-6-1-plan-my-free-evenings.md'
warnings: [oversized]
deferred:
  - summary: >-
      The content check doesn't fail a library below FR-17's invitation minimums (12-20 invitation activities, 6 per game year).
    evidence: |-
      invitation_errors checks links, ages and flags only; v1 meets the minimums today. Belongs with 8.11's content gates; listed in deferred-work.md.
    location: >-
      backend/app/shared/content/check.py
    severity: medium
  - summary: >-
      An applied activity's «Hvorfor?» line is never visible in the bank: open_month empties the entries, as for every month-end entry.
    evidence: |-
      Pre-existing ledger design (ledger.open_month); the acceptance criterion is checked at explain_entry on the copy. The Hjem row «Kveldene i <måned>» shows what was paid. Listed in deferred-work.md.
    location: >-
      backend/app/shared/engine/ledger.py:open_month
    severity: medium
---

<intent-contract>

## Intent

**Problem:** Story 6.1's month plan is never lived: continue ignores it, so planned activities cost nothing and change no wellbeing, no invitation ever arrives, the tile can't show «Vanligvis n», and money's goal card fakes the after-plan figures with its own copy (FR-16, FR-17, FR-33, FR-36, FR-45, FR-49, FR-53, FR-54, FR-55; NFR-4, NFR-7; rule 1, rule 12; worked examples 25, 26; #57, OQ-18; AD-4, AD-6, AD-8, AD-9, AD-13, AD-16, AD-21; UX-DR13, UX-DR15, UX-DR17, UX-DR29).

**Approach:** `work` registers the `planned_activities` month step: at continue each placed activity is rechecked (eligibility, then payment from current account and savings) and either applied as a choice of kind `activity` (cause link, paid `out/activities` on the `choice` row) or dropped with its reason. The kernel's wellbeing step counts applied activities for that month only (rule 12's capped activity sum), and the kernel's `apply_plan` (the continue phase up to wellbeing) runs on a copy for the view, so the tile («Vanligvis n») and the goal card read one after-plan state. Invitations become a message kind linked to an activity, drawn 0-2 a month, at most once per game year; their activity can be placed in that month only, from the plan or the thread's «Legg i planen».

**Decisions (taken without a human, 2026-12-10, from the PRD, the spine, UX and the caller's brief):**
- **Records:** `ChoiceRecord.kind` gains `activity` (`event_id`/`event_version` the activity's, `option` the evening, `stress`/`social` the activity's effects). `event_records` stays `event` only, so it is never the month's real choice. `MonthPlan` gains `applied: tuple[AppliedActivity{slot, activity, version, cost, choice_seq}]` and `dropped: tuple[DroppedActivity{slot, activity, version, reason: not_available|missing, missing}]`, defaulted. Readers (4.5's FR-42 ranking) read the `activity` records and `applied`.
- **Wellbeing:** `month_effects` leaves out `activity` records; `month_figures` passes their effects as `MonthInputs.activities`, so rule 12's existing capped sum (config `wellbeing_activity_limits`, ±10 each, ±15 total) counts them for the month only; the usual values never include them. `apply_month` still adds every record's effect to its cause's totals (FR-42). `wellbeing.add` gets no `scope` parameter: the record kind carries it (spine note updated).
- **`apply_plan` (kernel):** `pipeline.apply_plan(state, content, kernel)` runs the `continue` phase's `planned_activities` slot and the `wellbeing` kernel step for the open month, nothing after it (no December step, no rule 8), with no draws (seed 0; no step in it draws). `_continue` runs the same steps. `view()` runs it once on a copy while the life is active and passes it as `ViewContext.after_plan`; it is never stored. The December step is left out because it would mark the goal card «Etter planlagte aktiviteter» in every December with no plan; the spine is updated.
- **Goal card:** money's own `after_plan` and the fact `planned_costs` are removed; `build_bank` reads `vctx.after_plan`.
- **Tile:** `build_wellbeing` (active) reads the copy's stored month figures and usual values (one path with the step); `WellbeingFigure.usual_text` «Vanligvis 50» on stress and social when the month's value differs from the usual one, else null. A completed life shows none.
- **Invitations:** `Message.kind` adds `invitation` with `activity: ActivityId` (only on invitations); an invitation's arrival is `drawn` with `once: false`. `Activity.availability` adds `invitation`. Selection: an invitation message is eligible only if it hasn't arrived in the same game year; config `invitations_per_month` (2, 0..`messages_per_month`) caps them inside the 3-message cap, after bank and before info. An invitation activity is available in month M only when an invitation for it arrived in M (age and flags as before). Content check: an invitation message's activity exists and is `invitation`, the message's age range lies inside the activity's, its required and blocking flags include the activity's; every invitation activity has an invitation message; invitations are drawn and not one-off.
- **Content (v1 only):** the catalogue's 15 invitation activities as A-008–A-022 with messages M-030–M-039 and M-050–M-054 from the four friends (OQ-18); six new config prices (`price_club_concert` 400, `price_pizza_evening` 169, `price_burger` 172, `price_football_match` 200, `price_escape_room` 395, `price_cabin_trip` 445) in both configs and the fixtures. `test-v1` gets no invitations, so the CI seeds and e2e keep their messages. No library texts are added: the new lines are engine chrome like 6.1's (T-320–T-339 stay reserved on #294, unused).
- **Views:** phone rows of kind `invitation` carry `activity`; `PlanActivityView.invitation` «Invitasjon fra Emma»; `PlanEveningView.warning` from the copy's drops («Blir ikke noe av: mangler 78 kr.»); `PlanPart.dropped` the «Ble ikke noe av» notes of last month (active) or month 60 (completed); hub summary row `work.evenings` (order 40) «Kveldene i mars» with the total and a meta of each activity and its cost («Kino −143 kr · Slappe av hjemme gratis»).
- **Frontend:** «Vanligvis n» under the stress and social bars; the invitation thread shows the activity with «Legg i planen» (sends `place_activity`, locked by the plan's reason) and «Nei takk» (back to the inbox, nothing sent), «Lagt i planen.» once placed, «Invitasjonen gjaldt bare i <måned>.» after its month; Hjem shows note cards «Ble ikke noe av»; the ending screen lists month 60's drops; the plan shows the invitation line and an evening's warning.

## Boundaries & Constraints

**Always:** `work` imports no slice; `money` and `life` read the copy, never `work`. Kroner `int`, figures config. New state fields defaulted (no `STATE_SCHEMA` bump). Every registration in `kernel_order.txt`. A month step never refuses. Each refusal case its own test (NFR-7).

**Never:** card payment (7.2); one-off shifts (6.7); the FR-58 invitation-per-year report and seeded-run gate; playtest CM-4 counts; invitations in `test-v1`; a new refusal code or action; changing continue's refusal order.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Applied | 2 364 kr, A-arena (750), pizza (169), rest (0) planned; continue | current 1 445; 3 `activity` records; `applied` 3; `out/activities` 919 | — |
| Dropped, money | 364 kr, concert then pizza; continue | concert dropped `missing` 386; pizza paid, 195 left; next month's `plan.dropped` names the concert | — |
| Dropped, eligibility | activity placed, its flag cleared before continue | dropped `not_available`, no money, no record | — |
| Wellbeing | WE 26 a/b (prepared stress 30, social 55) | month 20/68 → 74; b 23/70 → 73; usual 25/55 carry | — |
| Tile | open month with A-003 (−5 stress) planned | stress shown −5 lower, `usual_text` «Vanligvis n» | — |
| Invitation draw | 2 eligible invitations, no bank | the month draws a count 0-2 (stored, AD-6) and that many arrive; neither again that game year (changed 2026-12-11, review of #389: was «both arrive»; PRD FR-55 «0-2 a month are drawn» goes before the spec) | — |
| Place invited | invitation arrived this month | `place_activity` succeeds; next month refused | 422 `invalid_option` |
| Month 60 drop | month 60, unpayable planned; continue | life completed; `plan.dropped` lists it | — |

</intent-contract>

## Code Map

**Where to work:** worktree `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe\.claude\worktrees\story-6.2` (branch `story/6.2-lev-aktivitetene`), absolute paths only. DB-backed tests use the scratch DB `postgresql://lifemode:lifemode@127.0.0.1:55432/lifemode_s62` (`APP_ENV=ci`), dropped after. Don't run the whole backend suite; Playwright runs in CI only. Create it with `docker exec lifemode-db-1 psql -U lifemode -d postgres -c "create database lifemode_s62"` and drop it the same way at the end; touch no other database. If Docker isn't up, run `docker start lifemode-db-1` (Docker Desktop may need a minute); if the DB still can't be reached, skip the DB-backed tests and say so (CI runs them). Commit after each finished task in Tasks & Acceptance with a message starting `Story 6.2: ` (short Norwegian description) and tick the task's box in the same commit, so work survives a dead session (resumed run, 2026-12-11: the first session died with the work uncommitted; it is now in commit `81639e5` and main is merged in `3042d5f`). `test_playtest_export` fails on Windows (#340) and is known. Regenerate goldens with `uv run python -m app.cli openapi --output ../openapi.json`, `npm run api:types`, the seed dump in `tests/test_seed.py` (`REGEN`) and the kernel/state goldens as `tests/test_kernel.py` and `tests/test_schema.py` say; regenerate only what CI checks and only when it changed. Playwright isn't run locally: search `frontend/e2e/*.spec.ts` for texts and figures this story changes and update them.

- `backend/app/shared/engine/choices.py` -- `ChoiceKind` + `activity`.
- `backend/app/shared/engine/wellbeing.py` -- `month_effects` (event/option only), `activity_effects`, `month_figures` feeds `MonthInputs.activities`.
- `backend/app/shared/engine/pipeline.py` -- `_phase(..., stop_after)`, `apply_plan`.
- `backend/app/shared/engine/context.py` -- `ViewContext.after_plan`.
- `backend/app/shared/engine/view.py:646` -- `view()` computes the copy (lazy import: kernel imports view).
- `backend/app/shared/engine/selection.py` -- `message_eligible` once-per-game-year for invitations, `invitations_per_month` room.
- `backend/app/shared/engine/content_model.py` -- `Message.kind`/`activity` (:1142), `ActivityAvailability` (:1234), `ConfigFigures` prices (:354) and `invitations_per_month` (:388) with validation (:473).
- `backend/app/shared/content/check.py` -- invitation link rules beside `activity_errors`.
- `backend/app/shared/engine/facts.py` -- drop `planned_costs`.
- `backend/app/features/work/engine/{section.py,plan.py,live.py (new),plan_view.py,facts.py}`, `contrib.py` -- records, `available` with invitations, step, view fields, summary row.
- `backend/app/features/money/engine/view.py:818-872` -- remove `after_plan`, read `vctx.after_plan`.
- `backend/app/features/life/engine/view.py:389` -- tile from the copy, `usual_text`.
- `backend/app/features/explain/engine/view.py:148` -- an `activity` record's text is the activity's name.
- `backend/app/features/phone/engine/view.py` -- `RowKind` + `invitation`, `activity`.
- Tests: `features/work/tests/test_live.py` (new), `test_plan.py`, `money/tests/test_goals_view.py`, `shared/tests/test_wellbeing*.py`, selection tests, `tests/test_content_check.py`, `shared/tests/engine_fixtures.py` + `tests/content_fixtures.py` (figures); goldens `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts`, view fixtures.
- Content: `content/library/v1/{activities/A-008…A-022,messages/M-030…M-039,M-050…M-054}.yaml`; `content/config/{v1,test-v1}/figures.yaml`.
- Frontend: `features/life/WellbeingTile.tsx`, `features/work/InvitationAnswer.tsx` (new), `app/(start)/mobil/PhoneStatus.tsx`, `app/(start)/hjem/Hub.tsx`, `features/year/EndingScreen.tsx`, `app/(start)/plan/Plan.tsx`, `shared/api/messages.ts`, tests beside each.

## Tasks & Acceptance

**Execution:**
- [x] kernel: choices, wellbeing, pipeline `apply_plan`, view copy, context -- tests for WE 26 and the copy.
- [x] content model + check + selection + configs + fixtures -- invitations and prices; check and selection tests.
- [x] `features/work/**` -- step, availability, records, view fields, summary row, contrib; `test_live.py` for every matrix row.
- [x] money, life, explain, phone views -- copy, tile, activity cause text, invitation rows.
- [x] content v1 -- A-008–A-022, the 15 messages.
- [x] goldens.
- [x] frontend -- tile, invitation thread, Hjem notes, ending list, plan lines; Vitest.
- [x] PR #379 review fixes (coordinator, 2026-12-10): (1) `plan_view.py` `build_plan`: «Aktivitetene koster» sums only what the after-plan copy pays (the `applied` costs in `vctx.after_plan`'s plan, the same evening-order payment loop), and an evening the copy drops gets `warning`; (2) `frontend/src/shared/api/messages.ts` `repeatedMessage`: «Planen er fylt ut.» only when `free` is 0 after the repeat, else a neutral lead («Aktivitetene fra forrige måned er lagt inn.»); (3) `frontend/src/app/(start)/plan/Plan.tsx`: the sheet counts as open only while its evening's `activity` is null (a newer view that filled it closes it); (4) `backend/app/shared/content/check.py` `_activity_errors`: an activity's `price` must name an `int` figure whose name starts with `price_`. Each with a test.
- [x] docs -- spine (AD-4, AD-16, AD-21 notes), EXPERIENCE, epics «As built», `epic-6-context.md`, `deferred-work.md`, `sprint-status.yaml` (`review`).

**Acceptance Criteria:**
- Given a planned «Kafé med en venn» and 500 kr, when the player continues, then the next month's hub summary row `work.evenings` reads «Kveldene i <måned>» with «−129 kr», and the step's `out/activities` entry has the cause `choice:<seq>` whose «Hvorfor?» line (`explain_entry`) is «I <måned> valgte du «Kafé med en venn».».
- Given an invitation that arrived this month, when the player opens its thread and taps «Legg i planen», then the activity lands on the first free evening and the thread reads «Lagt i planen.»; «Nei takk» returns to the inbox and sends nothing.
- Given a planned activity that can't be paid at continue, then the next month's Hjem shows a «Ble ikke noe av» note naming it.

## Spec Change Log

- 2026-12-11, implementation (resumed run). **The note cards are a shared UI component:** `frontend/src/shared/ui/NoteCards/` (DESIGN «Note card (dropped)») with `droppedNotes(view)`, used by Hjem (`Hub.tsx`, under «Denne måneden») and the ending (`EndingScreen.tsx`, before «Spill på nytt»). Why: `features/year` may not import `features/work` (AD-21), and both read only the shared `PlayerView`'s `plan.dropped`. The lists are named «Aktiviteter som ikke ble noe av» (chrome, `DROPPED_NOTES_LABEL`).
- 2026-12-11, implementation. **`InvitationAnswer` lives in `features/work/`** and is passed to `Thread` as `answer` by `PhoneStatus`, as the spec's Design Notes say. «Legg i planen» is locked by the plan's turn lock first, then the activity's own `locked_reason`. «Nei takk» is a link to `/mobil`. An invitation whose month is over, or (rarely) whose activity isn't in the open month's list, reads «Invitasjonen gjaldt bare i <måned>.» (the second case is listed in `deferred-work.md`).
- 2026-12-11, implementation. **The activity price check's order (PR #379 fix 4):** not a config figure, then not whole kroner, then not named `price_…`, then not above 0. Why: an `int` figure that isn't a price (`start_year`) gets the new error while a non-`int` one keeps its own, so both stay tested.
- 2026-12-11, implementation. **The first acceptance criterion runs on v1 in `backend/tests/test_explain.py`:** the copy's `out/activities` entry is checked with `explain_entry` (the open month's «Hvorfor?» only explains the open month's entries, and the entry is booked in the month that closes), then next month's `work.evenings` row after continue.

## Review Triage Log

### 2026-12-11 — Review pass
- verdicts: 30 findings — high 0, medium 3, low 20, false 7, maybe-false 0
- note: the run was resumed after a dead session; the caller's brief («DU SKAL IKKE STOPPE») means no finding halts the loop: a frozen-block disagreement is logged as needing a human and left as it is.
- findings:
  - `[low]` `[patch]` Intent alignment: no test shows the tile and the goal card reading one copy built by `work`'s real step — added `backend/tests/test_after_plan.py` (v1, real kernel: A-003 then A-005 placed, tile −5/−6 and +4 with «Vanligvis n», goal card «Etter planlagte aktiviteter» 9 871 kr in the same view).
  - `[low]` `[patch]` Intent alignment: matrix row «Tile» tested only through a stand-in step — same test as above.
  - `[false]` `[reject]` Intent alignment: «422 invalid_option» for a next-month invited place is tested at the engine refusal only — the HTTP mapping of `invalid_option` is generic and already tested in `tests/test_game_api.py`; no new code path.
  - `[low]` `[reject]` Intent alignment: no test draws an invitation and then places it — selection, the proposer (now tested) and placement are each tested; a chained test adds no new path.
  - `[false]` `[reject]` Intent alignment: «once per game year» is per message id, not per activity — the intent says «an invitation message is eligible only if it hasn't arrived in the same game year».
  - `[low]` `[reject]` Intent alignment: the thread shows «gjaldt bare i» in its own month when the activity isn't listed — only a flag change within the month reaches it; already in deferred-work.md; the fix needs a new line and branch.
  - `[false]` `[reject]` Intent alignment: the plan total from the copy goes beyond the contract — it is the spec's task «PR #379 review fixes» (1).
  - `[false]` `[reject]` Intent alignment: the copy is gated on `gift_done` — the spec's Design Notes say so.
  - `[low]` `[patch]` Verification gap: no test that `propose_drawn_messages` proposes an invitation as category `invitation` — added `test_an_invitation_is_proposed_as_a_drawn_invitation_candidate` in `phone/tests/test_proposers.py`.
  - `[low]` `[patch]` Verification gap: `apply_repeat_plan` with an invitation activity untested — added `test_a_repeat_places_an_invitation_activity_only_when_invited_again` (not invited → `not_available`; invited again → placed).
  - `[low]` `[patch]` Verification gap (other): the proposer's docstrings still say every drawn message is `info` — both docstrings fixed.
  - `[false]` `[reject]` Edge case: an `activity` record the pinned library lacks crashes «Hvorfor?» — the step records only activities found at their stored version in the playthrough's pinned library; after merging #388 the branch uses 4.5's `activity_name`, which falls back anyway.
  - `[low]` `[reject]` Edge case: a placed activity the copy drops as `not_available` still counts in another activity's «Mangler» lock — needs a flag cleared mid-month while another activity is being placed; the fix adds eligibility to `missing_for` and the place check.
  - `[low]` `[reject]` Edge case: a «Gratis» evenings row carries the `out` key — the key marks the row's category (spending), not the sign; a free row still belongs there.
  - `[low]` `[reject]` Edge case: invitation thread in its own month without its activity — same as the intent-alignment row above.
  - `[low]` `[reject]` Edge case: `sheetSlot` isn't reset when a newer view fills the evening, so emptying it later reopens the sheet — needs a second device filling and then emptying the same evening while the sheet's page stays open; the fix adds an effect.
  - `[medium]` `[defer]` Edge case: the activity's «Hvorfor?» line is never visible because `open_month` empties the entries — pre-existing ledger design for every month-end entry; the AC checks `explain_entry`; deferred (frontmatter, deferred-work.md).
  - `[medium]` `[defer]` Blind: invitations fill the cap every month until the year's pool runs out, against FR-55's «0-2 a month» and its gate — the frozen matrix row «2 eligible → both arrive» says fill to the cap, so frozen block and code agree; blocked on a human decision, neither changed (retro A2); deferred.
  - `[medium]` `[defer]` Blind: the content check doesn't enforce FR-17's invitation minimums — the gates belong to 8.11 (FR-58); v1 meets them; deferred.
  - `[false]` `[reject]` Blind: the spec's bookkeeping (status, deferred, triage log) disagrees with the PR — the reviewed diff was mid-run; finalization sets them.
  - `[low]` `[patch]` Blind: the branch is behind main and conflicts in sprint-status.yaml — main merged twice (#387 and #388), 6-1 kept `done` from main, 6-2 `review`.
  - `[false]` `[reject]` Blind: worked example 26 case b untested — `test_the_activities_count_in_rule_12_for_their_month_only` is parametrized over a and b.
  - `[low]` `[patch]` Blind: nothing backs «no step in apply_plan draws» — added `test_apply_plan_draws_nothing` (draws patched to raise; the copy's draw store equals the state's).
  - `[low]` `[reject]` Blind: `view()` runs `apply_plan` on every view and an error there fails the view — the intent's design (the tile reads the copy's month figures even with nothing planned); a step that errors would fail continue too.
  - `[low]` `[patch]` Blind: the `invitations_per_month` range check is untested — two cases added to the config error table in `app/shared/tests/test_content_model.py`.
  - `[low]` `[patch]` Blind: repeat with an invitation activity untested — same test as the verification-gap row.
  - `[low]` `[patch]` Blind: «Vanligvis n» hard-codes 12px/600 — `.usual` uses the caption tokens.
  - `[low]` `[reject]` Blind: «Invitasjonen gjaldt bare i <måned>» has no year and is built in the frontend — the phone's rows already name months without a year, and the frontend holds the plan's other chrome templates; a year-old invitation is rare.
  - `[low]` `[patch]` Blind: the string "activity" is repeated in three places — one `ACTIVITY_CHOICE` beside `ChoiceKind`, used everywhere (kept through the #388 merge).
  - `[low]` `[reject]` Blind: `NoteCards` holds `droppedNotes(view)` and `InvitationAnswer` borrows `Job.module.css` — both are in the shared view's shape or the same slice; no caller diverges.

### 2026-12-11 — /code-review på #389
- verdicts: 6 findings — high 0, medium 2, low 3, false 1, maybe-false 0
- note: findings from the coordinator's /code-review of PR #389, fixed on the branch without a human; the coordinator asked for the FR-55 change to the frozen matrix row, since the PRD goes before the spec for what the game does (CLAUDE.md).
- findings:
  - `[false]` `[reject]` Plan.tsx: the sheet keeps `sheetSlot` after a newer view fills its evening, so it would reopen when the evening is emptied — the `Sheet` calls `onClose` when its parent sets `open=false`, and `onClose` sets `sheetSlot` to null, so it can't reopen. A render-time reset was tried and showed no difference (the test passes without it), so the code is unchanged; the regression is now covered in `Plan.test.tsx` («an open sheet closes when a newer view fills its evening»: the evening emptied again leaves the sheet closed).
  - `[medium]` `[patch]` wellbeing.py `apply_month`: each `activity` record added its full effect to its cause's totals while rule 12 let only the capped sum through, so 4.5's ranking overstated activities — new `activity_shares`: each applied activity gets its share of what the month actually got (month value − usual, after clamping), in proportion to its effect capped at ±10, whole points by largest remainder (earliest first, by size for a fall), summing exactly; tests: four evenings of +8 → 4, 4, 4, 3; a share table; WE 26 b's arena now 7 (8, 5, 4 = 17 through a cap of 15).
  - `[low]` `[patch]` plan_view.py `build_plan`: a completed life showed «Blir ikke noe av …» (future tense) on month 60's evenings — the warnings come only from `vctx.after_plan`, never from a month already lived; test updated.
  - `[low]` `[patch]` InvitationAnswer.tsx: «Invitasjonen gjaldt bare i <måned>.» showed in its own month when the activity was missing from the list — that line is now for `!current` only; in its own month the thread gives the plan's `locked_reason`, else «Du kan ikke legge denne i planen nå.» (`INVITATION_UNAVAILABLE`); test in `PhoneStatus.test.tsx`; EXPERIENCE surface 11 updated; the deferred-work item is removed.
  - `[low]` `[patch]` plan_view.py `lived_month`: None for an ended life — it now returns `current_month − 1` from month 2 for any life that isn't completed; test «month 1 has no notes and an ended life keeps last month's».
  - `[medium]` `[patch]` selection.py: invitations filled `invitations_per_month` every month and clustered in the first half of the game year, against PRD FR-55 «0-2 a month are drawn» — the month's count is drawn from 0 to `invitations_per_month` (draw key `selection:invitations`, stored like every draw, AD-6), only in a month with an eligible drawn invitation, so `test-v1` and the CI seeds keep their draws (test_seed passes unchanged). The frozen matrix row «Invitation draw» is changed with date and reason; spine (AD-21 note) and epics «As built» say so; the deferred item is removed from the frontmatter and `deferred-work.md`. Tests: counts 0/1/2, a stored count that spreads over 12 seeded months, no count drawn without an invitation.

## Design Notes

- `view()` can't import `pipeline` at module level (`kernel` imports `view`): import `apply_plan` inside `view()`. Build the copy only for an active life past the setup (`gift_done`); otherwise `after_plan` is None and readers use the state.
- The step module is `work/engine/live.py`: `apply_planned_activities(state, ctx, month)`, registered `add_month_step("planned_activities", 10, ...)`. Per placed activity in evening order: library item at the stored version and `available(...)` (else `not_available`), then `ledger.missing_for_choice(state, cost)` (else `missing` with the amount), then `record_choice(kind="activity", option=slot, stress, social)` and, above 0 kr, `pay(row="choice", flow_class="out", part="activities", cause=choice_cause(seq))`. Then store `applied`/`dropped` on the month's `MonthPlan`.
- `available(activity, month, facts, invited)`: basic as before; `invitation` needs its id in `invited` = the activities of the invitation messages in `MessagesSection.arrived` with `month == M` (looked up in the pinned library at the stored version).
- The hub summary row is one `MonthSummaryRow` (a slot builder returns one row): id `work.evenings`, title «Kveldene i mars», amount −total, amount_text the total («−1 048 kr», or «Gratis» when 0), meta each applied activity in evening order («Kino −143 kr · Slappe av hjemme gratis»); None when last month applied nothing.
- Tests that need invitations build a library variant (`library.model_copy(update=...)` with an invitation activity and its message) instead of adding messages to `engine_fixtures.py`, so existing seeded message draws don't move.
- The phone thread's invitation card is passed through `Thread`'s `answer` prop from `PhoneStatus` (the phone slice never imports `work`), like 6.3's job offer: find `view.plan.activities` by `row.activity` when `row.month` is the open month.
- 4.5 (built in parallel) reads applied activities through `ChoiceRecord.kind == "activity"` (+ the library's `activity.kind` for the group) and `MonthPlan.applied`.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache && uv run pytest tests/test_boundaries.py` -- clean
- `cd backend && uv run pytest app/features/work app/features/money app/features/life app/features/phone app/features/explain app/shared -n auto` -- pass
- `cd backend && uv run pytest tests/test_kernel.py tests/test_content_check.py tests/test_content_loader.py tests/test_openapi.py tests/test_game_api.py tests/test_seed.py tests/test_recap.py` (scratch DB) -- pass
- `cd backend && uv run python -m app.cli content check` -- 0 errors
- `cd frontend && npm run api:check && npm run typecheck && npm run lint && npm run format:check && npx vitest run` -- pass

## Auto Run Result

Status: done (resumed run, 2026-12-11)

**Summary:** planned activities are lived at continue (`work`'s `planned_activities` step: recheck, pay `out/activities` on the `choice` row, `activity` choice records with `activity_kind`, drops with reasons), count in rule 12 for their month only, and the view runs `pipeline.apply_plan` on a copy that the tile («Vanligvis n»), the goal card and the plan read. Invitations are a message kind with an activity (v1: A-008–A-022, M-030–M-039, M-050–M-054). Frontend: «Vanligvis n», the invitation thread («Legg i planen» / «Nei takk»), «Ble ikke noe av» notes on Hjem and the ending, the plan's warning and invitation lines. PR #379's four review fixes are in. Main was merged three times (#379, #387, #388); the #388 merge reconciles with Story 4.5: one `ChoiceKind` «activity» (`ACTIVITY_CHOICE`), `activity_kind` filled on every lived activity, 4.5's `activity_name` in «Hvorfor?», `lists.activity_kinds` kept as `{id, name}`, and a test that two lived cafés become the ending's `group:friends`.

**Files (main groups):** `backend/app/shared/engine/{choices,wellbeing,pipeline,context,view,selection,content_model,facts}.py` (kernel); `backend/app/shared/content/{check,loader}.py`; `backend/app/features/work/engine/{live (new),plan,plan_view,section,facts}.py`, `work/contrib.py`; `money`, `life`, `explain`, `phone` views; content v1 activities/messages and both configs; tests (`work/tests/test_live.py`, `tests/test_after_plan.py` new, and others); goldens (`openapi.json`, `schema.d.ts`, view fixtures, `state_schema.json`, `kernel_order.txt`); frontend (`WellbeingTile`, `features/work/InvitationAnswer.tsx` new, `shared/ui/NoteCards/` new, `PhoneStatus`, `Hub`, `EndingScreen`, `Plan`, `shared/api/messages.ts`); docs (spine, EXPERIENCE, epics, epic-6-context, deferred-work, sprint-status 6-2 `review`).

**Review:** 30 findings. Patched 11 rows (all `low`; 9 entries). Deferred 3 (`medium`: invitation spread needs a human decision; FR-17 invitation minimums; «Hvorfor?» for month-end entries). Rejected 16 (7 `false`, 9 `low`), each with its reason in the triage log.

**Follow-up review recommended:** false (no `high` patched, no `medium` patched). The /code-review of #389 (2026-12-11) then patched two `medium` (activity shares in the cause totals, the drawn invitation count) and three `low`; one finding was false (see the triage log).

**Verification:** ruff check and format, lint-imports (4 contracts kept), `app` tests + `tests/test_after_plan.py` + `test_boundaries` (1788 passed); DB-backed set on scratch DB `lifemode_s62` (test_kernel, test_schema, test_content_check, test_content_loader, test_openapi, test_game_api, test_seed, test_recap, test_explain, test_ending, test_goals, test_after_plan, test_messages, test_replay, test_year_end: 517 passed), scratch DBs dropped; `content check` 0 errors; frontend api:check, typecheck, lint, format:check, Vitest 835 passed. Playwright not run (CI); no e2e spec contains the changed texts.

**Residual risks:** invitations cluster in the first half of each game year (needs a human decision); `test-v1` has no invitations, so the thread and note cards are tested in jsdom only; the year end has no line for December's planned activities; the new texts are drafts for the group.
