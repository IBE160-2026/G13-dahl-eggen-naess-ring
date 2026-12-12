---
title: 'Fiks #299: the playtest record counts the month plan and the invitations (CM-4)'
type: 'feature'
created: '2026-12-12'
status: 'done'
baseline_revision: 'ea9c178441c342a082e55bb3ea3db495b2e9165b'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/planning-artifacts/prds/prd-IBE160-G13-2026-10-22/prd.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** FR-50 says the playtest record counts, for the month plan and the phone, the months with at least one applied activity, the months whose applied activities differ from the month before, the time from the first change to the month plan to continuing, and how many of the invitations received had their activity applied. PRD §7.2 CM-4 and §7.1 «Planning time» read them. `PlaythroughEntry` in `backend/app/features/playtest/records.py` has none of them (#299; #385 point 4 for Story 6.1's part), and Stories 5.2, 6.1 and 6.2 have no acceptance criterion for them.

**Approach:** Six new defaulted fields on `PlaythroughEntry` (JSONB, so no migration), filled by the records hook: the activity month counts from the kernel's `choices` section, the plan time and planned months from the kernel's `plan_version` and the server's `now`, and the invitation counts from two new `work` facts that `work`'s `planned_activities` step makes possible by storing, per lived month, how many invitations arrived and how many had their activity applied. FR-50, NFR-3, AD-15, AD-16, AD-21; PRD §7.1, §7.2 CM-4 and CM-5. No UX-DR.

## Boundaries & Constraints

**Always:**
- Every new field has a default (None), so a record written before still validates and exports; the export keeps taking every `Record` field by itself.
- The hook reads only `GameCore`, the kernel's `choices` section and merged facts, never another slice's section (AD-15, AD-21); it stores counts and seconds only: no activity or message ids, no choice (NFR-3).
- Plan time counts gaps of at most `SESSION_GAP` (10 minutes), as session length does, so a break isn't planning.
- `kernel.py`, the manifest, the tuning figures and `content/library/v1` are untouched; the generated `kernel_order.txt` and `state_schema.json` are regenerated, never hand-edited.

**Never:** a migration (the fields live in the JSONB `playthroughs`); a change to the hook's signature; storing anything the view or game reads from the new `work` field (it serves the facts only).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Plan time | Month M: an event choice at t0, `place_activity` at t1, `remove_activity` at t1+2 min, continue at t1+5 min | `plan_seconds` += 300, `months_planned` += 1; the time before the first plan change isn't counted | — |
| Break while planning | Gap above 10 min between two actions after the first plan change | That gap isn't counted; the others are | — |
| No plan change | Continue with `plan_version` 0 | `plan_seconds` and `months_planned` unchanged | — |
| Activity months | Applied activity records in months 1 {A}, 2 {A}, 3 {}, 4 {B}; month 5 open | `months_with_activities` 3, `months_activities_changed` 3 (months 1, 3, 4; month 1 against an empty month 0) | — |
| Invitations | Month M had invitations for Kino and Arena, only Kino placed and applied; no plan in M+1 with one invitation | `invitations_received` 3, `invitations_applied` 1 once both months are lived | — |
| Old row | A stored entry without the six fields | Validates with None; the next action on that playthrough fills the five derived from state and starts the plan time | — |
| New life | Start of a new playthrough | The new entry starts at 0 for all six; the old entry keeps its values | — |

</intent-contract>

## Code Map

- `backend/app/features/playtest/records.py` -- `PlaythroughEntry` (l. 68–84) gets the fields; `updated()` fills them; `on_action` passes the two invitation facts. Module docstring lists what serves which metric.
- `backend/app/features/playtest/export.py` -- `entry()` dumps every `Record` field: nothing to change, old rows validate through the defaults.
- `backend/app/shared/engine/choices.py` -- `ChoicesSection.records`, `ACTIVITY_CHOICE`: kind `activity` records are the applied activities, one per activity and month (`event_id` the activity id).
- `backend/app/shared/engine/state.py` -- `GameCore.plan_version`: raised by every plan action (`pipeline.apply`, l. ~291), 0 when a month opens.
- `backend/app/features/work/engine/section.py` -- `WorkSection`: add `invitations: tuple[MonthInvitations, ...] = ()` (defaulted, no `STATE_SCHEMA` bump).
- `backend/app/features/work/engine/plan.py` -- `invitations_in` (l. 149): dedupes by activity; add `invitation_messages_in` (every invitation message of the month) and build `invitations_in` on it.
- `backend/app/features/work/engine/live.py` -- `apply_planned_activities`: also store the month's invitation counts, in a month with no plan too.
- `backend/app/features/work/engine/facts.py`, `backend/app/features/work/contrib.py` -- facts `invitations_received` (142) and `invitations_applied` (143).
- `backend/app/shared/engine/facts.py` -- declare the two facts (int, 0).
- `backend/app/features/playtest/tests/test_records.py`, `backend/app/features/work/tests/test_live.py`, `backend/tests/test_playtest_records.py` -- tests.

## Tasks & Acceptance

**Execution:**
- `backend/app/features/work/engine/section.py`, `plan.py`, `live.py`, `facts.py`, `contrib.py`, `backend/app/shared/engine/facts.py` -- the per-month invitation counts and the two facts.
- `backend/app/features/playtest/records.py` -- the six fields and their filling.
- `backend/tests/kernel_order.txt`, `backend/tests/state_schema.json` -- regenerate with `uv run python -m tests.test_kernel`.
- Tests -- pure tests for every matrix row in `test_records.py`; the step and facts in `test_live.py`; one API test on Postgres that places an activity, continues and reads the record.
- `.docs/planning-artifacts/epics.md` -- ACs on 6.1 (plan time) and 6.2 (activity months, invitations), a note on 5.2, and 10.1's «Left to later stories» closed; `.docs/implementation-artifacts/deferred-work.md` note; PRD FR-50 and spine AD-16 updated (see Design Notes).

**Acceptance Criteria:**
- Given `PLAYTEST_RECORDS` is on, when a tester places an activity and continues, then the record's current entry shows `months_with_activities` 1, `months_activities_changed` 1, `months_planned` 1 and the plan seconds from the place to the continue.
- Given a record stored before this change, when it is exported, then the export succeeds and the new fields are null.
- Given any record, then it holds no activity id, message id, choice, email, code or nickname.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- Run as `bmad-code-review` (four layers: verification-gap, acceptance auditor, edge-case hunter, blind hunter). The implementation was done in the main session, not a subagent, because the user asked for the whole job to be done in that session; the patches below were applied there too.
- verdicts: 29 findings — high 0, medium 9, low 16, false 4, maybe-false 0
- findings:
  - `[medium]` `[patch]` (verification-gap) The hook's passing of the invitation facts is only tested with 0/0, so a swap or a dropped argument passes — added `test_the_hook_records_works_invitation_counts_in_their_places` (Postgres): the stored state gets `work.invitations` 2/1 and 1/0, a continue records 3 and 1.
  - `[medium]` `[patch]` (verification-gap, other) The docstring says the four state-derived counts cover the whole playthrough; the invitation counts only cover months lived since #299 — docstring corrected (the Design Note's «From state» line overstates it the same way; the code is right).
  - `[medium]` `[patch]` (acceptance) Plan time accrues for a month `months_planned` never counts when its first change came before the hook saw it — a month now counts the first time the hook sees it changed, and its gaps count only after that; `test_a_month_first_seen_with_its_plan_changed_counts_once_its_seen`.
  - `[low]` `[patch]` (acceptance) `place_shift` counts as a plan change, unstated — stated in the docstring and 6.1's AC: a one-off shift takes an evening of the plan.
  - `[false]` `[reject]` (acceptance) The matrix row says «five» fields from state, the code four — the fix is a spec edit inside the frozen intent; the code and docstring are right.
  - `[low]` `[patch]` (acceptance) The invitations row isn't tested as written — `test_a_lived_months_invitations…` now runs it: November 2/1, December with no plan 1/0, facts 3/1.
  - `[low]` `[patch]` (acceptance) 6.1's and 6.2's «As built» still list the CM-4 counts as left — marked done with #299.
  - `[low]` `[reject]` (acceptance) AC3's test only checks `A-001` — the six fields are ints by type, and `test_a_record_holds_no_email_code_nickname_or_choice` covers email, code and nickname; no message id can be stored.
  - `[medium]` `[patch]` (edge-case) Plan seconds while `months_planned` stays 0 — same root cause and fix as the acceptance row above.
  - `[medium]` `[patch]` (edge-case) Invitation undercount for playthroughs running at deploy — documented in the docstring; the earlier months can't be rebuilt (the hook gets no library).
  - `[low]` `[reject]` (edge-case) The end-early click counts as plan time — documented: a month not continued counts its plan time so far; a guard for one click isn't worth a branch.
  - `[low]` `[reject]` (edge-case) Two invitations for one applied activity both count — v1 has one invitation message per activity, and «each invitation had its activity applied» reads per invitation; documented in `invitation_messages_in`.
  - `[medium]` `[patch]` (edge-case, claim) Docstring claim on old entries — same fix as the verification-gap «other» row.
  - `[medium]` `[patch]` (edge-case, claim) Design Notes claim — same root cause; the docstring is corrected, the spec's Design Note is left as written and this row records it.
  - `[medium]` `[patch]` (edge-case, claim) Old-row plan time vs `months_planned` — same fix as the acceptance row.
  - `[medium]` `[patch]` (blind) Plan time without `months_planned` — same fix.
  - `[low]` `[patch]` (blind) Docs overstate the invitation coverage — same fix as above.
  - `[false]` `[reject]` (blind) «five» in the matrix — spec edit, as above.
  - `[low]` `[reject]` (blind) `months_activities_changed` counts month 1 against an empty month 0 and a drop to nothing — the reading is stated in 6.2's AC and the addendum row; a month where the player stops planning is a change the metric should see.
  - `[low]` `[reject]` (blind) The denominators are only in the docstring and spec — they are also in 6.2's AC (lived months) and the records docstring, which defines the export's fields.
  - `[low]` `[patch]` (blind) One-off shifts as plan changes unstated — same fix as the acceptance row.
  - `[low]` `[patch]` (blind) 6.1/6.2 «As built» and the deferred-work summary not marked done — both marked.
  - `[low]` `[patch]` (blind) The hook's invitation wiring untested with non-zero values — same fix as the verification-gap row.
  - `[low]` `[patch]` (blind) The December expectation came from the function under test — now literal (`[INVITES[PIZZA]]`, 1/0).
  - `[low]` `[reject]` (blind) AC3 only partly checked — as the acceptance row.
  - `[false]` `[reject]` (blind) The Verification command misses the export test — it was run (`tests/test_playtest_export.py` passed); the fix would be a spec edit.
  - `[false]` `[reject]` (blind) `_count` raising would block play — the facts are declared int and provided as sums of ints; a non-int is a programming error, and failing loudly is AD-15's rule for a broken hook.
  - `[low]` `[reject]` (blind) Two invitations for one activity — as the edge-case row.
  - `[low]` `[patch]` (blind) 5.2's AC asserts nothing — moved to 5.2's «As built» note.

### 2026-12-12 — `/code-review high` on PR #520 (main session)
- verdicts: 1 finding — high 0, medium 1
- findings:
  - `[medium]` `[patch]` `counted` took `record.last_month == month` as proof the month was counted, but it also holds when the month's last recorded action came before its first plan change and that change wasn't recorded (the switch off and on, or `is_test` set and cleared, in one month): the next action added plan seconds with `months_planned` unchanged — `PlaythroughEntry.planned_month` (a working field, left out of the export by `export.ENTRY_WORKING_FIELDS`) now keeps the month counted; gaps count only for that month, and any other month with `plan_version` above 0 is counted first. Tests: `test_a_first_change_the_hook_missed_after_a_recorded_action_still_counts_the_month`, `test_the_working_field_planned_month_is_never_exported`.

## Design Notes

- **Counts, not lists:** per playthrough, totals are enough for CM-4's thirds; the denominator for the activity counts is the lived months (`highest_month - 1`, or 60 when completed), and `months_planned` is the one for plan time («Planning time», §7.1).
- **From state, not diffs:** the activity and invitation counts are recomputed from the state on every action, so a record switched on mid-life still gets the whole playthrough. Plan time and planned months can only be timed live, so they count from the action the hook first sees.
- **"Differs":** the set of applied activity ids in month M against M−1, month 0 being empty; evening order doesn't count. Two empty months don't differ.
- **Invitations:** the hook gets no content (AD-15's signature, `kernel.py` frozen), and which messages are invitations is in the library. So `work`'s `planned_activities` step, which has the library, stores `MonthInvitations{month, received, applied}` for a lived month with at least one invitation; `received` counts every invitation message of the month, `applied` those whose activity was applied that month. The view's after-the-plan copy runs it too and is never stored.
- **Source updates:** PRD FR-50's plan time gets «gaps above 10 minutes left out, as in session length», since the text didn't say how a break counts. Spine AD-16 gets the two facts. Epics' 10.1 extension point named `applied_activity_count` and `invitation_applied`; the activity counts come from the kernel's `choices` instead (no fact needed), and the invitation facts are `invitations_received` and `invitations_applied`.

## Verification

**Commands:**
- `cd backend && uv run pytest app/features/playtest app/features/work/tests/test_live.py tests/test_kernel.py tests/test_playtest_records.py` -- expected: pass (DB tests on an own Postgres container).
- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run lint-imports` -- expected: clean.

## Auto Run Result

Status: done

- **Change:** the playtest record's playthrough entries get `months_with_activities`, `months_activities_changed`, `invitations_received`, `invitations_applied`, `plan_seconds` and `months_planned` (null by default; no migration). `work` stores each lived month's invitation counts (`WorkSection.invitations`) and provides the facts `invitations_received` (142) and `invitations_applied` (143).
- **Files:** `playtest/records.py` (fields, `activity_months`, plan time); `work/engine/section.py`, `plan.py` (`invitation_messages_in`), `live.py` (`_with_invitations`), `facts.py`, `contrib.py`; `shared/engine/facts.py`; regenerated `kernel_order.txt`, `state_schema.json`; tests in `playtest/tests/test_records.py`, `work/tests/test_live.py`, `tests/test_playtest_records.py`, `tests/test_playtest_export.py`; docs: PRD FR-50, addendum row #299, spine AD-16, epics 5.2/6.1/6.2/10.1, deferred-work.
- **Review:** 18 findings patched (9 medium, 9 low; they share five root causes), 4 false and 7 low rejected with reasons above, nothing deferred. Follow-up review: false (no high patched; the medium ones share two root causes, the plan-time count and the invitation coverage, both fixed and tested).
- **Verification:** pytest on Postgres 17 in an own container: playtest, work, kernel, playtest export/records/cli 333 passed; game_api, bsu, card use, crisis, seed, after-plan, explain, phone, shared 1201 passed. ruff check, ruff format, lint-imports clean.
- **After `/code-review high` on PR #520:** the plan-time count keys on `planned_month`; playtest, work, kernel and playtest export/records/cli tests 335 passed on Postgres 17; ruff and lint-imports clean.
- **Residual risk:** playthroughs running at deploy undercount invitations from months lived before it, and their plan time starts at deploy.
