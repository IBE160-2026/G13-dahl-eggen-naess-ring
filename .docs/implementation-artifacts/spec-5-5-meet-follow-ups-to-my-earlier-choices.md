---
title: 'Story 5.5: Meet follow-ups to my earlier choices'
type: 'feature'
created: '2026-12-10'
baseline_commit: '7dc117c5b183244aae6f08c910f0999145d95d0c'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-5-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-5-4-take-options-that-stay-open-including-the-big-experience.md'
warnings: [oversized]
deferred:
  - summary: >-
      Runtime drops of follow-ups (flag_cleared, no_fit, no_month) are stored in the kernel section follow_ups but no surface reports them yet.
    evidence: |-
      FR-58's «dropped follow-ups» report needs seeded playthrough runs in the content check, which is Story 8.11. The engine keeps every dropped item with its month and reason for it. Decided without a human 2026-12-10.
    location: >-
      backend/app/shared/engine/follow_ups.py FollowUpsSection
    severity: low
  - summary: >-
      The content check doesn't refuse a follow-up whose blocks_flags hold a flag its own opener's option sets, so it would always be dropped as no_fit.
    evidence: |-
      No v1 pair does this. A new check rule beside _follow_up_reach_errors (8.11 or the next content story). In deferred-work.md.
    location: >-
      backend/app/shared/content/check.py _follow_up_reach_errors
    severity: low
  - summary: >-
      Kernel and slice state sections share one order space with no reserved kernel range; follow_ups (10) forced test kernels to move their sections from 10 to 15.
    evidence: |-
      Production slices start at 20, so nothing clashes in the app. A reserved range enforced by add_state_section would stop the next kernel section (7.6/7.7) from clashing in tests. In deferred-work.md.
    location: >-
      backend/app/shared/engine/kernel.py KERNEL_SECTIONS
    severity: low
---

<intent-contract>

## Intent

**Problem:** A boomerang follow-up (E-007) is today just a flag-gated event in the random draw: it can come the month after its opener or never, nothing stores when it is due, nothing orders it before the drawn event, the teaser never hints at it, and the content check can't tell whether a follow-up's age range can be reached from its opener (#179) (FR-46c, FR-46a, FR-46b, FR-15, FR-16, FR-17, FR-58, FR-12; NFR-7 not touched; AD-5, AD-6, AD-7, AD-8, AD-13, AD-16, AD-21; UX-DR31).

**Approach:** `phone` registers a selection proposer of the new kind `follow_up`: one candidate per opener chosen with an option that sets a flag its follow-up requires. The kernel's selection step draws the delay (stored in the draw store at the opener's month), keeps the schedule in a new kernel section `follow_ups`, and picks the month's event in the order (crisis, card warning: later) follow-ups by due order, then the drawn event. The drawn event never includes a follow-up, and an opener is drawable only when its longest delay lands by the last active month. The teaser gets a `boomerang` row between the unlock and the ending. The content check fails an unreachable follow-up and notes LK20 coverage and pushed-out months. Lukker #179.

**Decisions (taken without a human, 2026-12-10, from PRD FR-46c, spine AD-8 and the caller's brief):**
- **Schedule in a kernel section:** `follow_ups` (`FollowUpsSection{items: [ScheduledFollowUp]}`, order 10), written only by the selection step, as `messages` is (5.2): `phone` can't write a kernel section. An item is `{source, id, version, opener, opened, due, status: waiting|arrived|dropped, month, reason}`; `reason` ∈ `flag_cleared`, `no_fit`, `no_month`. Defaulted, so no `STATE_SCHEMA` step. Dropped items stay: that is the engine's report, which 8.11's seeded-run report (FR-58 «dropped follow-ups») reads.
- **When the delay is drawn:** at the first month opening after the pick, by the step, under `follow_up:delay:<follow-up id>` stored at the opener's month; the store holds the delay in months (min + index). A delay is ≥ 2, so the due month is never past by then, and the draw is the same whatever month makes it (AD-6).
- **Opener chosen:** a `kind: event` choice record for an opener whose chosen option's effects set (typed through the effect handlers) a flag the follow-up requires. E-006's «Si nei» opens nothing.
- **Which months a follow-up may take:** an active month, or any month after the last active month (59 and 60 by default: «makes month 59 or 60 active»). There, the waiting follow-ups due by now are checked in (due, opened, id) order: a required flag not set drops it (`flag_cleared`); an age out of range or a blocking flag set drops it (`no_fit`; never shown out of range); the first that fits is the month's event and becomes `arrived`; the rest wait (pushed out). In month 60 the ones still waiting and due are dropped (`no_month`). A month a follow-up took gets no drawn event.
- **Crisis and card warning:** 7.6/7.7 add their kinds before `follow_up` in `EVENT_ORDER` (a comment marks the place); nothing else changes then.
- **Drawn events:** `eligible_events` skips a follow-up (FR-46b «never drawn at random») and an opener whose `month + delay.max` is past the last active month.
- **Teaser:** kind `boomerang`, a generic sentence (T-390 `teaser:boomerang`), no name, age or price, so no yellow post-it (UX-DR31: yellow means locked). Shown when no unlock is left and a scheduled follow-up waits; before the ending teaser. Teaser rows get the state. An opener chosen in the open month is scheduled at the next month's opening, so the hint starts then.
- **#179:** the check fails a follow-up whose age range misses a month its opener can make it due in on the regular schedule (each drawable opener month × each delay, the first active month at or after), and an opener with no drawable active month. It notes, without failing, the months a pushed-out follow-up would be dropped in, and which `lists.yaml` LK20 aims the events cover. Lukker #179.
- **Texts:** T-390–T-409 reserved on #294; used T-390 (v1 and test-v1). No new content ids (the library's one pair, E-006/E-007, passes the new check as tuned).

## Boundaries & Constraints

**Always:** Proposers never draw; the step alone decides and stores. Flags come from facts. The view never carries a follow-up that hasn't arrived. Regenerate `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts` and any changed `ci-*.json`.

**Never:** Echo badges (FR-37, 5.13), crisis or card-warning logic (7.6/7.7), seeded-run reports (8.11), new events, a `STATE_SCHEMA` bump, touching 6.4 or 4.6 files.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Opened | opener picked in month 4 with the flag option, delay drawn 4 | month 5 stores `waiting` due 8; month 10 (first active ≥ 8) gets the follow-up | N/A |
| Not opened | opener's other option | nothing scheduled | N/A |
| Flag cleared | flag cleared before its month | `dropped flag_cleared`; month gets a drawn event | N/A |
| Out of range | due month past the follow-up's age | `dropped no_fit`, never stored as event | N/A |
| Two due | two follow-ups due by month 58 | earlier due takes 58, the other takes 59 (made active) | N/A |
| None left | follow-ups still waiting in month 60 after one took it | `dropped no_month` | N/A |
| Not drawn | follow-up eligible by flags, not scheduled | never in the drawn pool | N/A |
| Late opener | opener whose month + max > last active | not drawable | N/A |
| Teaser | no unlock left, a follow-up waiting | year end and recap teaser `boomerang` | N/A |
| Bad content | follow-up's range misses a reachable due month; opener never drawable | check fails naming the file | CI fails |

</intent-contract>

## Code Map

- `backend/app/shared/engine/selection.py` -- `select_month` (:325, add follow-ups before the draw), `eligible_events` (:172, skip follow-ups, opener rule), `is_active_month` (:194), `PROPOSER_KINDS` (:65), `StoredItem`
- `backend/app/shared/engine/follow_ups.py` (new) -- `FollowUpCandidate`, `ScheduledFollowUp`, `FollowUpsSection`, `last_active_month`, `first_active_from`, `schedule`, `take_follow_up`, `waiting`
- `backend/app/shared/engine/draws.py` -- add `follow_up_delay_key(id)`
- `backend/app/shared/engine/kernel.py:80-97` -- `KERNEL_SECTIONS` add `follow_ups`; docstring
- `backend/app/shared/engine/pipeline.py:116` -- pass `kernel.proposers(FOLLOW_UP)`
- `backend/app/shared/engine/content_model.py` -- `LibraryVersion.boomerang_pair(pair)`; `REQUIRED_TEXT_KEYS["teaser"]` (:1566) add `boomerang`
- `backend/app/shared/engine/view.py:264-452` -- `TeaserKind` add `boomerang`, `_boomerang_teaser`, rows take the state, `teaser_for(..., state=None)`
- `backend/app/features/year/engine/view.py:449,490` -- pass the state to `teaser_for`
- `backend/app/features/phone/engine/follow_ups.py` (new) -- `propose_follow_ups`; `contrib.py` registers it (`follow_up`, order 10)
- `backend/app/shared/content/check.py:584` -- `_follow_up_reach_errors` beside `_boomerang_errors`; `check_runner.py` -- `CheckReport.notes`, `follow_up_notes`, `lk20_note`
- Content: `content/library/{v1,test-v1}/texts/T-390.yaml`
- Tests: `app/shared/tests/engine_fixtures.py` (`library(extra_events=)`, a fixture pair), new `app/shared/tests/test_follow_ups.py`, `app/features/phone/tests/test_proposers.py`, `app/features/life/tests/test_month.py` (E-007 test), `app/shared/tests/test_unlocks.py` (teaser), `backend/tests/test_content_check.py`, `tests/test_content_loader.py` (T-390), `tests/test_kernel.py`
- Goldens: `kernel_order.txt`, `state_schema.json`, `openapi.json`, `frontend/src/shared/api/schema.d.ts`
- Frontend: `src/features/year/Teaser.tsx` needs no change (no name → no post-it); add a Vitest case in `YearEndScreen.test.tsx`

## Tasks & Acceptance

**Execution:**
- [x] `follow_ups.py`, `draws.py`, `selection.py`, `kernel.py`, `pipeline.py` -- schedule, take order, drawn-pool rules; tests for every matrix row
- [x] `features/phone/engine/follow_ups.py`, `contrib.py` -- the proposer; tests
- [x] `view.py`, `year/engine/view.py`, `content_model.py`, T-390 -- boomerang teaser; tests
- [x] `check.py`, `check_runner.py` -- reachability errors, notes; failing-content tests
- [x] goldens, content loader text list, frontend Vitest
- [x] docs -- spine AD-8 and AD-21 rows, PRD FR-46c/FR-15 as built, `epics.md` 5.5 as built, `deferred-work.md` (#179), `sprint-status.yaml` (`review`)

**Acceptance Criteria:**
- Given library v1 and a playthrough that lends Jonas money in month 4, when months open, then E-007 arrives in the first active month at or after the drawn due month and never before, and choosing it clears the flag.
- Given a recap in month 56 (nothing left to unlock from 54) and a waiting follow-up, when the view is built, then `year.recap.teaser.kind` is `boomerang`; with none waiting it is `ending`; before month 54 the unlock still wins.

## Spec Change Log

## Review Triage Log

### 2026-12-10 — Review pass
No earlier triage logs exist for this story. Layers: intent alignment (IA), verification gap (VG), edge case hunter (EC), blind hunter (BH). The intent-alignment layer got the skill's short invocation plus the epics.md story text and the caller's #179 ask. The diff given to the layers left out the regenerated goldens (`openapi.json`, `schema.d.ts`, `state_schema.json`) and this spec. Rows marked «avgjort uten menneske» were settled by the loop on the caller's instruction to keep building.
- verdicts: 31 findings — high 0, medium 0, low 19, false 12, maybe-false 0
- findings:
  - `low` `patch` IA1: the year-end boomerang hint can't show in play (every December before 60 has an unlock ahead; month 60 drops what waits) — grouped with VG2 and BH3; documented in epics «As built», the PRD FR-15 note and EXPERIENCE's Recap row.
  - `low` `reject` IA2: the hint shows while a waiting follow-up's flag is cleared — grouped with EC2 and BH6; only E-007 clears v1's flag, so nobody meets it, and the fix needs the facts in every teaser row; avgjort uten menneske.
  - `low` `defer` IA3: runtime drops are reported on no surface — FR-58's seeded-run report is Story 8.11; the engine stores every drop with its reason (deferred).
  - `false` `reject` IA4: openapi, schema.d.ts and state_schema.json missing — they are regenerated in the worktree and left out of the review diff on purpose; grouped with BH1.
  - `false` `reject` IA5: the pair opens by the option's declared effects, not the live flag — the AC «a boomerang opener is chosen, when its flag is set» is the pick of the flag-setting option; a flag set by another event isn't an opener being chosen.
  - `false` `reject` IA6: the never-drawable opener error and the LK20 note go beyond #179 — #179 names both reachability and LK20 coverage; the caller allowed deferring LK20, not forbade it.
  - `low` `patch` VG1: a dropped follow-up being proposed again was untested — added `test_a_dropped_follow_up_is_never_scheduled_again` (the code already skipped it).
  - `low` `patch` VG2: year-end hint undocumented as unreachable — grouped with IA1.
  - `low` `patch` EC1: a kind in `EVENT_ORDER` with no step is skipped silently — grouped with BH10; `select_month` now raises `SelectionError`.
  - `low` `reject` EC2: hint for a follow-up that will be dropped — grouped with IA2.
  - `low` `reject` EC3: the proposer schedules on any required flag, the drop rule needs all — grouped with BH5; dropping is right (FR-46c), only the reason reads `flag_cleared` for a flag never set; no v1 follow-up requires a second flag; avgjort uten menneske.
  - `low` `defer` EC4: a follow-up blocked by its own opener's flag passes the check — no v1 pair does it; deferred as a new check rule.
  - `false` `reject` EC5: late scheduling (an opener chosen before 5.5) gives a past due or one after 58 — a past due is taken in the next month a follow-up may take, and one after 58 waits for 59/60, which `may_take` allows; the hint is then true. Docstring now says so (EC8).
  - `false` `reject` EC6: StopIteration in the acceptance test when every option is locked — the test plays fixed v1 content with money for every option it meets; a failure there is a test failure either way.
  - `false` `reject` EC7: month 60 drops a not-yet-due item as `no_month` — no month is left for it, which is what `no_month` says; due after 60 only comes from an opener chosen before 5.5.
  - `low` `patch` EC8: the docstring's «the due month is never past» doesn't hold for an opener chosen before 5.5 — docstring corrected.
  - `false` `reject` BH1: files missing from the patch — grouped with IA4.
  - `low` `patch` BH2: PRD FR-15 «From month 55 … points to the ending» now contradicts the hint winning — the as-built note says the hint wins over the ending from 55 too.
  - `low` `patch` BH3: year-end hint unreachable, undocumented — grouped with IA1.
  - `low` `patch` BH4: `take_follow_up` checked and dropped items waiting behind the month's winner — it now stops at the winner, so the rest are checked in the month they may take; test added; spine and epics say so.
  - `low` `reject` BH5: proposer any vs drop all — grouped with EC3.
  - `low` `reject` BH6: the hint can promise what won't come; «snart» loose — grouped with IA2; «snart» and the comma dropped from T-390 (BH14).
  - `low` `patch` BH7: no view-exclusion test for the new section — the recap test now dumps the whole view with E-011 waiting and asserts no follow-up id, opener or `follow_up` key.
  - `low` `patch` BH8: EXPERIENCE and the Teaser comment don't mention the hint — dated note in EXPERIENCE's Recap row, `Teaser.tsx` comment updated; a RecapScreen test rejected (the shared `Teaser` is tested through the year end).
  - `low` `defer` BH9: kernel and slice section orders share one space — production slices start at 20; deferred.
  - `low` `patch` BH10: `EVENT_ORDER` ignores unknown kinds — grouped with EC1.
  - `low` `patch` BH11: the notes print a line for every follow-up and scan regular months — a note only when a pushed-out month drops it, scanned after the latest regular month; tests updated.
  - `false` `reject` BH12: `no_fit` covers a missing or other-version follow-up — the library is pinned for the playthrough, so the item is always there at its version.
  - `low` `patch` BH13: epics note hard-codes month 58 — now «the last active month (config; 58 by default)».
  - `low` `patch` BH14: T-390's comma between subject and verb — «Noe du valgte tidligere kan komme tilbake til deg.» in v1 and test-v1.
  - `false` `reject` BH15: `ScheduledFollowUp` has no range checks — only the selection step writes it from checked inputs; bounds would add surface with no reachable bad value.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports && uv run python -m app.cli content check` -- expected: clean
- `cd backend && uv run pytest app/shared app/features/phone app/features/life app/features/year tests/test_kernel.py tests/test_content_check.py` -- expected: pass
- `cd frontend && npm run api:check && npm run typecheck && npm run lint && npx vitest run src/features/year` -- expected: pass

## Auto Run Result

Status: done (2026-12-10).

**Summary:** Boomerang follow-ups are scheduled instead of drawn. `phone` proposes one `follow_up` candidate per opener chosen with the option that sets the follow-up's flag. The kernel's selection step draws the delay (stored at the opener's month), keeps the schedule in the new kernel section `follow_ups`, and picks the month's event in `EVENT_ORDER` (follow-ups in due order, then the drawn event; 7.6/7.7 add the crisis and the card warning first). Pushed-out follow-ups take the next month they may take (an active month, or 59/60); a cleared flag, an age or blocking flag that doesn't fit, or no month left drops one, and the drop is stored with its reason for 8.11. The drawn pool never holds a follow-up, nor an opener whose longest delay lands past the last active month. The teaser gets a generic `boomerang` hint (T-390) between the unlock and the ending. The content check fails an unreachable follow-up or a never-drawable opener and notes pushed-out drops and LK20 coverage. Lukker #179.

**Files changed:**
- `backend/app/shared/engine/follow_ups.py` (new) -- section, schedule, take order, month helpers
- `backend/app/shared/engine/selection.py`, `draws.py`, `kernel.py`, `pipeline.py`, `state.py` -- kind `follow_up`, `EVENT_ORDER`, drawn-pool rules, delay key, section, `age_in_months` moved to `state.py` (to avoid an import cycle)
- `backend/app/shared/engine/content_model.py`, `view.py`; `features/year/engine/view.py` -- `boomerang_pair`, teaser key and row, rows take the state
- `backend/app/features/phone/engine/follow_ups.py` (new), `contrib.py` -- the proposer
- `backend/app/shared/content/check.py`, `check_runner.py` -- reachability errors, NOTE lines
- content: `T-390` in v1 and test-v1
- tests: `test_follow_ups.py` (new), proposers, unlocks/teaser, year view, content check, loader text list, kernel acceptance test on v1; three test kernels' sections moved from 10 to 15
- goldens: `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts` (no `ci-*.json` changed)
- frontend: `YearEndScreen.test.tsx` (boomerang case), `Teaser.tsx` comment
- docs: spine AD-8/AD-13/AD-21, PRD FR-15 and FR-46c as built, EXPERIENCE Recap row, `epics.md` 5.5 as built, `deferred-work.md` (#179 resolved, new deferrals), `sprint-status.yaml` (`review`)

**Decisions without a human (2026-12-10):** the cached `epic-5-context.md` was used although planning files changed after it was compiled; the changes (stories 3.3-6.5) don't touch follow-ups, and the follow-up rules were read straight from PRD FR-46 and spine AD-8. The intent-alignment layer got the invocation plus the epics story text. The review's patches were applied by this loop, not the implementer. The other decisions are in the Intent.

**Review:** 31 findings (high 0, medium 0, low 19, false 12). Patched: 13 low rows in 9 entries (year-end hint documented, dropped-not-rescheduled test, unknown kind raises, docstring, PRD FR-15 wording, take loop stops at the winner, view-exclusion test, UX note and Teaser comment, notes only when something drops, epics wording, T-390 text). Deferred: runtime drop report (8.11), own-opener blocking check, section order range. Rejected: 12 false and 4 low, each with its reason above.

**Follow-up review:** not recommended. No high or medium entry was patched; patched counts: low 9 entries.

**Verification:** `ruff check`, `ruff format --check`, `lint-imports` (4 kept), `app.cli content check` (passed, 10 warnings, LK20 NOTE lines); pytest `app/shared app/features/phone app/features/life app/features/year tests/test_kernel.py tests/test_content_check.py` -- 1009 passed after the fixes; `tests/test_seed.py tests/test_content_loader.py` against a scratch Postgres database (dropped afterwards) -- 220 passed, so the `ci-*.json` views are unchanged. The implementer ran the whole backend suite on a scratch database before the review fixes: 2659 passed. Frontend: `api:check`, `typecheck`, `lint`, `prettier --check` pass; Vitest `src/features/year` -- 25 passed. Playwright runs in CI; no e2e spec names E-006/E-007 or the teaser's boomerang hint.

**Residual risks:** Only v1's one pair plays end to end (to month 30); the 58-60 collisions are proven on fixture pairs in the kernel test. The year end's hint is wired but not met in play with v1's table. Old saves with an opener already chosen get their follow-up scheduled at the next month's opening.
