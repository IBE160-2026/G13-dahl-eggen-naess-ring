---
title: 'Fiks F6: /jobb''s shift rows say why the plan won''t take a shift'
type: 'bugfix'
created: '2026-12-14'
status: 'done'
baseline_commit: 'd4dc7db5ea297980037e86eaef4e6f584d0f3423'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `/jobb` lists this month's one-off shifts with «Til planen» for every unplaced shift, but the plan refuses some of them (no free evening, the monthly cap, the setup or a finished life). `JobShiftView` has no lock reason, so the link sends the player to a shift they can't place; in the Epic 6 retro's simulation 401 of 1 936 shift rows were locked (R2, action F6, #529).

**Approach:** The engine gives each `JobShiftView` a `locked_reason`, computed by the same function as the plan's Jobb filter (`plan_view._shift_lock`, through `shift_locks`), so the two never disagree. `Job.tsx` shows «Til planen» as a `LockedButton` with that reason when it is set, and the link otherwise. Cites: FR-47, FR-56, FR-52; AD-13 (the engine's text), AD-21; UX-DR11 (a locked control says why); Story 6.7.

</frozen-after-approval>

## Implementation Notes

- The build differs from the frozen Intent in two places, both from the review below: full evenings lock nothing on /jobb (so /jobb and the plan disagree on purpose there), and the lock is a small pill, not a `LockedButton`. The two notes after this one say why.
- No new texts: the reasons are the plan's engine constants (`TOO_MANY_HOURS`, the plan's `LOCKED_SETUP`/`LOCKED_ENDED`), so /jobb shows the plan's words exactly. The job page's own controls keep their job-worded turn lock; both are true and name what is locked.
- `plan_view._shift_lock` holds the lock once; the plan's `_shift` and the job view's `shift_locks` both call it. The job view passes no free-evening count, so full evenings lock nothing there (review finding: the plan is where the player removes an activity, so a locked link would be a dead end). A placed shift keeps only the turn lock, as in the plan; the row shows «I planen» first.
- `Job.tsx`: a locked row keeps the small `.toPlan` pill (locked look, `aria-disabled`, describedby the reason and the title) and shows the reason as a meta line under the hours and pay, so locked and open rows line up. No `LockedButton`: its full button size and grid wrap would break the row.
- Regenerated `openapi.json`, `schema.d.ts` and the view fixtures (seed and dump on a scratch database, `lifemode_fixtures_c`, then dropped, so no local game data was cleared). The fixture diff is only the new field: `ci-slutt-hul-seier` carries a real «For mange timer» reason on both its rows, the others `null`.
- DESIGN «One-off shift row», EXPERIENCE row 16, Story 6.7's spec (Change Log) and epics.md (a «Changed» note under 6.7's As built) are updated; sprint-status F6 → done.

## Review Triage Log

Blind Hunter, 2026-12-14 (10 findings):
- medium, patched: full evenings locked the link, a dead end on /jobb. The job view now leaves that lock out.
- medium, patched: `LockedButton` didn't match the small pill and wrapped under the title. Replaced by the locked pill with the reason as a meta line; `flex-wrap` removed.
- low, patched: Story 6.7's spec and epics.md weren't updated (CLAUDE.md). Notes added.
- low, rejected: the Epic 6 retro's R2/F6 rows aren't marked done. The retro is a dated record; the status lives in sprint-status, as for the other closed items.
- low, patched: the spec's status and fixture note were wrong.
- low, patched: comments said null when placed, but a placed shift keeps the turn lock. Comments now say so; the plan's behaviour is unchanged.
- low, patched: the test compared with the plan only for full evenings. It now compares the cap, setup and finished-life cases, and asserts the full case differs on purpose.
- false: «the lock doesn't check `can_offer`». Offers exist only in months a job runs (`can_offer` counts the month the job was quit), and month 60 draws none.
- low, rejected: two wordings for the turn lock on one page. Each names what is locked (a job vs the evenings); recorded above.
- low, patched in part: `locks.get` → `locks[...]`. `shift_locks` with no offers is an empty dict, so no guard added.
- low, rejected: no e2e for the locked row. The engine test plays the cases and Vitest checks the markup; a filled month in Playwright would need a new seed user.

/code-review with fresh eyes, 2026-12-14 (reviewed b4239113, 4 findings, no correctness bugs):
- minor, recorded: a shift over the cap is often one that would fit if another placed shift were removed in the plan, which is the same argument as for full evenings. It stays locked on /jobb: the reason is true, the plan locks it the same way, and «Til planen» would send the player to a locked row. Unlocking it when removing a placed shift would make room is a design choice for the group, not part of F6.
- nit, patched: the frozen Intent still names `LockedButton` and «never disagree». The Intent stays as it is; the first Implementation Note now points out the two differences.
- nit, patched: Story 6.7's Change Log entry was a heading that swallowed the 2026-12-11 bullet. It is now a dated bullet after it.
- nit, patched: no test for full evenings and over the cap at once. `test_the_job_views_shift_rows_carry_the_plans_lock` now has it: the plan shows the full-evenings text, /jobb the cap.

## Verification

- Backend suite with the database (4121 passed), ruff, lint-imports (5 kept); frontend typecheck, lint, prettier, stylelint, vitest (1119 passed).
