---
title: 'Herding 4: lost delete and reset answers, password-change docstring, review link and merge routine'
type: 'bugfix'
created: '2026-12-06'
status: 'ready-for-dev'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'ff96575978fe11b55b492909d408e1ed77f09bde'
context:
  - '{project-root}/.docs/implementation-artifacts/epic-1-retro-2026-12-06.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The Epic 1 retrospective left four open sesjonslogg issues that need no group decision beyond this spec:
- **#244** (retro R1, R12): after a lost answer, the delete sheet and the new-password form read a later answer as proof of something it doesn't prove. The delete sheet sends the player to `/` as deleted on a 401, even when the check after the lost answer got `200`. The new-password form reports success on a `200` from `GET /api/game`, even if the device was already logged in before.
- **#245** (R5): `changePassword`'s docstring says the cookie is unchanged, but since the code review of PR #207 the server issues a new session and cookie.
- **#241** (A1, P2): the PR template has no line for the review. Story 1.1 was merged without a review, and 1.7 was reviewed after merge.
- **#243** (A3, A10, P5–P7): the merge routine (regenerating files, migration numbers, sprint status in the story PR, a hardening PR before each retro) isn't written down.

**Approach:** One commit per issue on `herding/sesjonslogg-issues-4`, following PRs #217, #220 and #227. Frontend fixes come with Vitest tests. Process text goes in `README.md` («Slik jobber vi») and `.github/pull_request_template.md`.

Requirements: FR-3, FR-4, FR-44, NFR-3. Architecture: AD-18 (lost answers, single flight, never retried). Retro: `epic-1-retro-2026-12-06.md` R1, R5, R12, A1, A3, A9, A10.

Decisions made by the user, 2026-12-06:
- Work inline, without subagents, as in the earlier hardening rounds.
- Story 2.5 (in review) is not touched.
- **Delete sheet (R1): a `200` on the check after a lost delete means "not deleted".** `previousLost` is set only when the check couldn't decide (transport or another refusal). A later 401 then goes to `/logg-inn?utlogget=1` like any logout. Story 1.7's AC (`epics.md:783`) changes to "a retry that gets 401 after a lost delete whose check couldn't decide". Reason: a false "deleted" breaks a privacy promise (FR-44, NFR-3), while a false "logged out" (a delete still running on the server that committed after the check) is only confusing.
- **New-password form (R12): unchanged, with the limitation documented** in the form's header comment. It needs a device that is already logged in, opens a reset link and loses the answer. #244 is closed with that reason for this part.

## Boundaries & Constraints

**Always:**
- AD-18 holds: never re-send a lost write automatically. One check after a lost answer, at most.
- If the delete-sheet rule changes, `epics.md:783` (Story 1.7 AC) and the frozen-free parts of `spec-1-7-delete-my-user.md` are updated in the same branch, with the reason.
- The README review text agrees with the spine's Review row (`ARCHITECTURE-SPINE.md:387`) and #132 (after a live review, the author may merge).

**Never:**
- No backend change. No change to the server's response codes.
- No new texts in `messages.ts` beyond what the decision needs.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Lost delete, the check says gone | delete → transport; `GET /api/game` → 401 | `reset()`, `/`, no message (unchanged) | N/A |
| Lost delete, then 401 on retry, check was undecided | delete → transport; check → transport; retry → 401 | `/`, no message (unchanged) | N/A |
| Lost delete, check 200, then 401 on retry | delete → transport; check → 200; retry → 401 | `reset()`, `/logg-inn?utlogget=1` (changed) | N/A |
| Lost reset answer, device logged out before | complete → transport; check → 200 | success, `/hjem` (unchanged) | N/A |
| Lost reset answer, device logged in before | complete → transport; check → 200 | success, `/hjem` (unchanged; documented limitation) | N/A |

</frozen-after-approval>

## Code Map

- `frontend/src/features/account/DeleteAccountSheet.tsx:95-140` -- `onSubmit`: `afterLoss`/`previousLost` (l. 100-101, 113, 120-121, 134-135). Change: `previousLost.current = game.kind !== "ok"` on l. 135.
- `frontend/src/features/account/MenuActions.test.tsx:856-927` -- the lost-delete tests. «after a lost delete, a 401 on «Prøv igjen» means it was done» (l. 890) uses check 200 (the menu's default `getGame`). It must set the check to `transport` to keep its meaning, and a new test covers check 200 → 401 → `/logg-inn?utlogget=1`.
- `frontend/src/features/account/NewPasswordForm.tsx:1-7,110-120` -- the header comment and the transport branch. `NewPasswordForm.test.tsx:240-270` -- the check tests.
- `frontend/src/shared/api/client.ts:126-131` -- `changePassword`'s docstring (#245). Truth: `backend/app/features/account/api.py:517-527`, `epics.md:853`.
- `.github/pull_request_template.md` -- «Slik sjekker du»: add a review line (#241).
- `README.md:103-108` -- «Slik jobber vi»: the review rule (#132) and a new merge-routine bullet (#243). The commands already exist: `README.md:70` (openapi), `:84` (`npm run api:types`), `:52-60` (migrations).
- `.docs/planning-artifacts/epics.md:783` and `spec-1-7-delete-my-user.md` -- update the AC and the spec's notes (R1 decision).

## Tasks & Acceptance

**Execution:**
- [ ] `frontend/src/features/account/DeleteAccountSheet.tsx` + `MenuActions.test.tsx` -- the R1 decision, a new test for check 200 → 401 → `/logg-inn?utlogget=1`, and the existing l. 890 test with an undecided check -- #244 R1
- [ ] `frontend/src/features/account/NewPasswordForm.tsx` -- the header comment names the limitation -- #244 R12
- [ ] `frontend/src/shared/api/client.ts` -- the docstring: a 204 gives this device a new session and cookie, and logs every other device out; a request still in flight with the old cookie gets 401 -- #245
- [ ] `.github/pull_request_template.md` -- a checkbox «Review: lenke til godkjenning eller review-logg fra en annen i gruppa, eller «live med gruppa <dato>». Ingen merger egen PR før denne er fylt ut.» -- #241
- [ ] `README.md` -- a bullet in «Slik jobber vi»: after merging `main` into a branch, regenerate `openapi.json` and `schema.d.ts`; the PR that is merged last renumbers its migration; the sprint-status change goes in the story PR; a hardening PR before each epic's retro -- #243
- [ ] `epics.md:783`, `spec-1-7-delete-my-user.md` -- the AC changed per the R1 decision, with a dated reason -- #244
- [ ] `epic-1-retro-2026-12-06.md` -- note in the R1/R5/R12 rows how each was resolved -- traceability

**Acceptance Criteria:**
- Given the frontend checks, when `npm run lint`, `npm run format:check`, `npx tsc --noEmit` and `npx vitest run` run, then all pass.
- Given the PR, when it is opened, then its body has `Closes #244`, `Closes #245`, `Closes #241` and `Closes #243`, and follows the PR template, including the new review line.

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Verification

**Commands:**
- `cd frontend && npx vitest run src/features/account` -- expected: green
- `cd frontend && npm run lint && npm run format:check && npx tsc --noEmit` -- expected: clean
