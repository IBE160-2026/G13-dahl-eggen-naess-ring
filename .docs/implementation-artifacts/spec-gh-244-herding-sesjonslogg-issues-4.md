---
title: 'Herding 4: lost delete and reset answers, password-change docstring, review link and merge routine'
type: 'bugfix'
created: '2026-12-06'
status: 'done'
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
- [x] `frontend/src/features/account/DeleteAccountSheet.tsx` + `MenuActions.test.tsx` -- the R1 decision, a new test for check 200 → 401 → `/logg-inn?utlogget=1`, and the existing l. 890 test with an undecided check -- #244 R1
- [x] `frontend/src/features/account/NewPasswordForm.tsx` -- the header comment names the limitation -- #244 R12
- [x] `frontend/src/shared/api/client.ts` -- the docstring: a 204 gives this device a new session and cookie, and logs every other device out; a request still in flight with the old cookie gets 401 -- #245
- [x] `.github/pull_request_template.md` -- a checkbox «Review: lenke til godkjenning eller review-logg fra en annen i gruppa, eller «live med gruppa <dato>». Ingen merger egen PR før denne er fylt ut.» -- #241
- [x] `README.md` -- a bullet in «Slik jobber vi»: after merging `main` into a branch, regenerate `openapi.json` and `schema.d.ts`; the PR that is merged last renumbers its migration; the sprint-status change goes in the story PR; a hardening PR before each epic's retro -- #243
- [x] `epics.md:783`, `spec-1-7-delete-my-user.md` -- the AC changed per the R1 decision, with a dated reason -- #244
- [x] `epic-1-retro-2026-12-06.md` -- note in the R1/R5/R12 rows how each was resolved -- traceability

**Acceptance Criteria:**
- Given the frontend checks, when `npm run lint`, `npm run format:check`, `npx tsc --noEmit` and `npx vitest run` run, then all pass.
- Given the PR, when it is opened, then its body has `Closes #244`, `Closes #245`, `Closes #241` and `Closes #243`, and follows the PR template, including the new review line.

### Review Findings

Code review of PR #250 (2026-12-06, reviewer SE) with `bmad-code-review`: Blind Hunter, Edge Case Hunter, Verification Gap and Acceptance Auditor as independent subagents, against `origin/main...origin/herding/sesjonslogg-issues-4` (`03357c1`). Verification Gap found no gaps.

- [x] [Review][Decision] PRD addendum decision 44 still says a 401 on the retry always means deleted — `.docs/planning-artifacts/prds/prd-IBE160-G13-2026-10-22/addendum.md:794` reads «a `401` on the retry means the account is deleted». This PR narrows the rule in `epics.md:783` and `spec-1-7-delete-my-user.md`, but not in the PRD addendum, so the PRD and the code now disagree (CLAUDE.md «Storyarbeid»: update the source in the same PR). The Boundaries list only named epics.md and spec-1-7. (medium) **Resolved by the reviewer (SE), 2026-12-06:** the PRD must agree. `prd.md` FR-44 is unchanged and the code fits it; the addendum's row 44 gets a dated *Changed* note in its own style (as at l. 630), pointing to the same narrowing as Story 1.7.
- [x] [Review][Patch] The R12 limitation comment is wrong for a device logged in as the same user [frontend/src/features/account/NewPasswordForm.tsx:8-11] — a reset that lands deletes every session of that user (`reset_api.py:289`), and the lost answer took the new cookie with it, so the check gets 401: a reset that worked is shown as a transport failure, and «Prøv igjen» meets `410 reset_link_invalid`. Only when the reset did not land does the check get 200 and read as success. The comment's «gets 200 either way» hides the first case. (Matrix row 5 in the frozen block says the same; not edited.)
- [x] [Review][Patch] `changePassword`'s docstring overstates the in-flight 401 [frontend/src/shared/api/client.ts:128-129] — only a request that is authenticated after the change commits gets 401; one that passed the session check before finishes normally.
- [x] [Review][Patch] The delete sheet's comments say a 200 «proves» the user was not deleted, without the accepted race [frontend/src/features/account/DeleteAccountSheet.tsx:8-10,62-63,140] — a delete still running on the server can commit after the check, and its 401 is then shown as a logout. The decision accepts this; the comments should say so, so it is not read as an invariant.
- [x] [Review][Patch] «a 401 after a lost delete and then a wrong password goes to the login page» no longer tests what it was written for [frontend/src/features/account/MenuActions.test.tsx:929] — with the default check (200), `previousLost` is already false, so the wrong-password step in the middle has no effect. The check must answer `transport` for the test to prove that a non-401 attempt clears the flag.
- [x] [Review][Patch] The retro's action rows weren't updated with the outcome [.docs/implementation-artifacts/epic-1-retro-2026-12-06.md:96,128-137] — R12 says «Resolved» though nothing was fixed (the retro's word for that is **accept**). A7 still asks for a `NewPasswordForm` fix. A1, A3 and A9 have no note that herding 4 did them, and A10 is only half done (#181, #197 and #218 are still open) although `Closes #243` will make it look finished.
- [x] [Review][Patch] The README's migration step is incomplete [README.md:108] — the renumbering also renames the file (`0005_playtest.py`), the real condition is two new migrations with the same `down_revision` (not only the same number), and there is no way given to check that there is one head.
- [x] [Review][Patch] The README's merge routine leaves out `deferred-work.md` and `uv.lock` [README.md:108] — retro P5 lists both as recurring conflict files (#243 names `deferred-work.md`): keep both sides in `deferred-work.md`, and regenerate `uv.lock` with `uv lock`.
- [x] [Review][Defer] spec-1-7's frozen block and triage C10 still state the old 401 rule [.docs/implementation-artifacts/spec-1-7-delete-my-user.md:69,107,224] — deferred: the frozen block needs the human's renegotiation (see A2, #242); only the Spec Change Log points to the new rule.

All seven patches applied by the reviewer on `herding/sesjonslogg-issues-4-review`. Frontend `npm run lint`, `npm run format:check` and `npx tsc --noEmit` are clean, and `npx vitest run` gave 342 of 342 passed.

Rejected:
- `false` R1's source column cites line numbers that moved with this diff (Blind Hunter): the retro's source column is a snapshot of the code at the retro, like every other row.
- `false` The PR template's review line is vague and the spine's Review row wasn't updated (Blind Hunter): the line says «fra en annen i gruppa», which excludes the author's own review, and the spine's Review row (no merge without review) is not contradicted.
- `false` `Closes #244` closes the issue without saying R12 was accepted, and the session log has no open points (Blind Hunter): the PR body says R12 is no code change and why, and it is linked from the closed issue. The session log is the author's.
- `low` The «another refusal» case uses `refused(503, "unavailable")`, which the real client turns into `transport` (Edge Case Hunter): the test drives the component's `refused` branch, which is what it must cover. `GET /api/game` has no realistic refusal besides 401 to use instead.
- `low` The spec's matrix has no row for a refused check or a multi-attempt sequence, and the Spec Change Log is empty (Blind Hunter): the fix edits the spec under review; the multi-attempt case is correct code and needs a new test for an unlikely path.
- `low` Brittle fixtures: `toHaveBeenCalledTimes(2)` counts the menu's mount call, and `as unknown as GameApiResult` (Blind Hunter): cosmetic; the fixtures have the right shape and the tests pin the outcome.
- `low` The PR template line has no full stop, unlike the spec's text (Acceptance Auditor): it matches the other checklist lines.

## Implementation Notes

- The matrix rows for a lost reset answer (logged out before, logged in before) share one code path and one test, `NewPasswordForm.test.tsx` «asks GET /api/game once, and a 200 means the reset worked»: the client can't tell the two apart, which is the documented limitation.
- The new test's name says «retro R1» rather than «#244»: the colour-literal lint rule (AD-19) reads `#244` in a test string as a hex colour.

## Spec Change Log

## Review Triage Log

Inline review by the implementing session, not by independent subagents: the user chose inline work. The adversarial, edge-case and verification-gap lenses were applied in turn.

| # | Finding | Verdict | Evidence / route |
|---|---------|---------|------------------|
| R1 | A delete that commits on the server after the check's `200` makes the retry's 401 go to `/logg-inn?utlogget=1` although the user is deleted | low | Real, but the frozen decision accepts exactly this trade-off (a false «logged out» is only confusing). Rejected by intent. |
| R2 | A check refused with another status (e.g. 503) while the user exists still lets a later 401 count as «deleted» | low | Real, and the frozen decision names «another refusal» as undecided on purpose. Rejected by intent. |
| R3 | Only `transport` was tested as the undecided check; «another refusal» had no test | low | Verified gap. Patch: the l. 890 test is an `it.each` over transport and a 503 refusal. |
| R4 | The new check-200 test didn't pin that «Brukeren er slettet.» is never announced | low | Verified gap. Patch: asserts `announce` was called exactly once, with the transport message. |
| R5 | README's renumbering bullet doesn't say what `down_revision` must point to | low | Direct correction. Patch: it points at the migration merged first. |
| R6 | The README link `#tester-og-sjekker-for-utviklere` may not resolve | false | GitHub's slug for «Tester og sjekker (for utviklere)» is exactly that. |
| R7 | The new docstring's claim that an in-flight request with the old cookie gets 401 | false | `api.py:517-525` deletes every `UserSession` row before creating the new one, so the old JWT's session is gone. |
| R8 | The R12 comment's «the old password then still works» | false | If the reset never landed, nothing on the server changed and the link is unused. |

## Verification

**Commands:**
- `cd frontend && npx vitest run src/features/account` -- expected: green
- `cd frontend && npm run lint && npm run format:check && npx tsc --noEmit` -- expected: clean
