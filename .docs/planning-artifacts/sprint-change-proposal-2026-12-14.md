---
title: Sprint Change Proposal — no playtest before the delivery
status: approved
created: 2026-12-14
trigger: '#568'
scope: moderate
mode: batch
---

# Sprint Change Proposal: no playtest before the delivery (#568)

## 1. Issue Summary

**What changed.** The team does not have time to run the playtest before the December delivery (session log `.logs/sarahnaess/935-2026-12-14-15-19-02-tekstgjennomgang.md`, issue #568). The plan still treats the playtest as the point everything counts towards. PRD §4.4 sets the checkpoints from its start on 8 Dec. §7.1 measures the success metrics on testers. NFR-1, NFR-2, NFR-9, NFR-10 and NFR-11 depend on it: for example, NFR-2's hand test runs "before each playtest", and NFR-10 is measured "against the playtest environment". Four stories are open only because of it: 1.9 (review), 10.3 and 10.4 (in progress), and 10.6 (backlog).

**Why it matters.** The examiner checks that what was left out is explained (criteria 1 and 2), and lists "the planning documents describe another app than the one delivered" among the warning signs. Without a recorded decision, the PRD promises measurements that never happen, and Epic 1 and Epic 10 stay open at the delivery with no reason given.

**What was found while preparing this proposal (2026-12-14).** #568 assumes nothing is deployed. In fact the environment is partly up: a `playtest` branch exists, PR #576 (merged today) points `frontend/vercel.json` at Caddy's Railway domain, and `/caddy-health` on that domain answers `200`. Railway runs on the **Free** plan, not Hobby as AD-14 says. PR #576 states that this and the missing playtest belong in a correct course, which is this proposal.

**Decisions taken with the user (2026-12-14):**
1. **Story 1.9 is finished as a demo environment, not cut.** The hosted environment stays up without testers, the spike checklist is filled in with what is measured, and Free instead of Hobby is recorded as a deviation.
2. **The content freeze (10.3 part 2) is dropped. Tuning (#48) stays, if there is time.** No tester plays a locked version, so the freeze protects nothing. v1 stays `frozen: false`.
3. Batch review of this proposal.

## 2. Impact Analysis

### Checklist

`[x]` checked, `[!]` needs a change, `[N/A]` doesn't apply.

| # | Item | Status | Finding |
|---|---|---|---|
| 1.1 | Triggering story | [x] | Epic 10 as a whole. Stories 1.9, 10.3, 10.4 and 10.6 |
| 1.2 | Core problem | [x] | A scope change on time grounds: the playtest is cancelled, not delayed |
| 1.3 | Evidence | [x] | #568, the session log above, PR #576, the live `/caddy-health` |
| 2.1 | Current epic | [!] | Epic 10 can't finish as written: three of its six stories assume testers |
| 2.2 | Epic-level changes | [!] | Epic 1 and Epic 10 keep their scope but their goals change (below) |
| 2.3 | Remaining epics | [N/A] | Epics 2-9 are done. None depend on the playtest |
| 2.4 | New or obsolete epics | [x] | None added. None removed: Stories 10.1, 10.2 and 10.5 are built and stay valid |
| 2.5 | Order or priority | [x] | 10.4 part 2 no longer waits for the freeze |
| 3.1 | PRD conflicts | [!] | §0 status, §4.4, §5.16 FR-50, NFR-1/2/3/5/9/10/11, §7.1, OQ-14 |
| 3.2 | Architecture conflicts | [!] | AD-7 (freeze), AD-14 (host plan, cost, spike), AD-15 (no testers), SOLUTION-DESIGN §11 |
| 3.3 | UX conflicts | [N/A] | EXPERIENCE.md's playtest copy (closed sign-up, team reset links) describes behaviour that is still built and still runs in the demo environment |
| 3.4 | Other artifacts | [!] | README line 39, `PRODUCT.md` line 34, `sprint-status.yaml`, `docs/playtest/spike-results.md`, `frontend/e2e/manual-checks.md` |
| 4.1 | Direct adjustment | [x] | Viable. Document edits, plus the ops work already planned for 1.9 |
| 4.2 | Rollback | [N/A] | No code is reverted. FR-50, the tester-only sign-up and the export stay, built and tested |
| 4.3 | MVP review | [x] | The product scope is unchanged. Only the validation step (§7.1) goes |
| 4.4 | Path chosen | [x] | Direct adjustment |
| 5 | Proposal parts | [x] | This document |
| 6 | Approval and handoff | [x] | Approved by the user 2026-12-14. Handoff in §5 |

### Epic impact

- **Epic 1** closes once 1.9 is done as a demo environment. Story 1.9's goal ("testers can reach it at one address") becomes "the team can show that the app runs hosted, and the team has checked the hosting assumptions".
- **Epic 10** closes with three stories done as built (10.1, 10.2, 10.5) and three changed: 10.3 done without the freeze, 10.4 run against the demo environment, 10.6 shrunk to taking the demo environment down.

### Story impact

| Story | Now | After |
|---|---|---|
| 1.9 | review | Done when the spike PR (`Story 1.9: spike-resultater`) fills in `spike-results.md` against the demo environment. No testers are loaded. Only the team's own addresses are on the tester list, and their accounts are marked `is_test` |
| 10.3 | in-progress | Done with part 1 as built. Part 2's freeze is cut. Tuning (#48) is done if there is time, otherwise recorded as not done |
| 10.4 | in-progress | Part 2 runs against the demo environment with no freeze first. The "aggregated playtest results" criterion is dropped |
| 10.6 | backlog | Shrunk: take down the demo environment and the daily check by the date the group sets (#580; see §6). There is no tester data to delete |

### Technical impact

- **No code changes are required.** The demo environment runs the code as built, with `PLAYTEST_RECORDS=true` and a tester list holding only the team's addresses, so sign-up stays closed to the public.
- `seeded_runs._record_month`'s fix for crisis months (needed only to make the freeze go green) was planned to move to `deferred-work.md`, but it was already fixed on 2026-12-12 (#488, PR #503; see §6).
- Railway Free instead of Hobby: the spike must record whether Free sleeps or limits the services, since NFR-10 and AD-14 assume no sleeping. If Free does either, the deviation is written down, not fixed.

## 3. Recommended Approach

**Direct adjustment.** Keep every built feature. Change what the plan says the playtest-related stories must prove, and record what was not measured and why.

- **Rationale:** the product is complete. Only the validation step goes, so cutting code or re-planning epics would cost time and lose evidence. Keeping the environment up as a demo turns work already done (1.9, #576) into evidence for criteria 2 and 6, at no cost on the Free plan.
- **Effort:** low. One documentation PR (about half a day). The 1.9 spike PR (the ops work, which was planned anyway). The 10.4 hand checks (about 2 hours). The 10.6 takedown (under an hour).
- **Risk:** low. The main risk is the Free plan sleeping or failing under the spike, which only changes what the spike reports. If the demo environment can't be made to work in time, the fallback is the original #568 path: cut 1.9 and take the environment down. The PR that does it also changes the README, `PRODUCT.md`, PRD §0, FR-50, NFR-5 and NFR-11, architecture AD-14 and AD-15, the Epic 1 notes and Story 1.9's note, which say the demo environment runs.
- **Timeline:** everything fits before the delivery. 10.6 is the last step.

## 4. Detailed Change Proposals

Wording follows the source documents' style. Line references are as of `main` at `520a6043`.

### 4.1 PRD (`prds/prd-IBE160-G13-2026-10-22/prd.md`)

**Front matter and §0 Status**

OLD: `updated: 2026-11-29`
NEW: `updated: 2026-12-14`

Add after the §0 **Status** paragraph:

> **No playtest (2026-12-14, #568):** the team did not have time to run the playtest before the delivery. The features that serve it (FR-50, the tester-only sign-up, the export) are built and tested, and the playtest environment (NFR-11) runs as a demo environment with no testers. The success metrics in §7.1 are therefore not measured. Each section below that depends on the playtest says what applies instead. The change proposal is `.docs/planning-artifacts/sprint-change-proposal-2026-12-14.md`.

**§4.4 Cut order: the checkpoint table**

OLD:
| Playtest starts (3 days) | 8 Dec 2026 | — |

NEW:
| Playtest starts (3 days) | Cancelled 2026-12-14 (#568) | No playtest before the delivery. §7.1 is not measured |

**§4.4: the content freeze paragraph.** Add at its end:

> *(2026-12-14, #568)* The content freeze isn't done, because no tester plays the game. v1 stays `frozen: false`, and its size and variety gates keep warning instead of failing. The freeze checks themselves are built (Story 10.3 part 1). Tuning (OQ-8, #48) is still done if there is time before the delivery.

**§5.16 FR-50.** Add after the requirement's first paragraph:

> *(2026-12-14, #568)* Built and tested (Stories 1.8, 10.1, 10.2), but never run with testers. In the demo environment the setting is on, so sign-up stays closed. Only the team's own addresses are on the tester list, and their accounts are marked as test users, so no records are kept.

**NFR-1, Verified by**

OLD: "the main flow, from creating a user to the ending, is tested on Safari on an iPhone, Chrome on an Android phone, a tablet, and Chrome or Edge on a Windows laptop."
NEW: "the main flow, from creating a user to the ending, is tested on Safari on an iPhone, Chrome on an Android phone, a tablet, and Chrome or Edge on a Windows laptop, against the demo environment (NFR-11; Story 10.4)."

**NFR-2, Verified by**

OLD: "…and a test by hand before each playtest, with a keyboard alone and with a screen reader on a phone."
NEW: "…and a test by hand before the delivery (Story 10.4), with a keyboard alone and with a screen reader on a phone."

**NFR-3.** Add after the **Playtests:** paragraph:

> *(2026-12-14, #568)* No playtest was run, so no tester data was collected, and the playtest data holder, the tester list and the form answers described here were never needed. The demo environment holds only the team's own test accounts. The rules above stay as the design for a later playtest.

**NFR-5**

OLD: "The hosted playtest environment (NFR-11) may have a low cost while it exists, from the sprint-1 hosting spike to the end of the analysis (about two months), which the team covers."
NEW: "The hosted playtest environment (NFR-11) may have a low cost while it exists, which the team covers. *(2026-12-14, #568)* It runs on Railway's Free plan as a demo environment, so it costs nothing, and it is taken down by the date the group sets (Story 10.6)."

**NFR-9**

OLD: "The results of manual tests (NFR-1, NFR-2) and the aggregated playtest results are kept in the repo."
NEW: "The results of manual tests (NFR-1, NFR-2) are kept in the repo. No playtest was run, so there are no playtest results (§7.1, #568)."

**NFR-10, Verified by**

OLD: "measurement on a mid-range phone on a throttled 4G connection, against the playtest environment (NFR-11)."
NEW: "measurement on a mid-range phone on a throttled 4G connection, against the demo environment (NFR-11; Story 10.4)."

**NFR-11.** Add at the end:

> *(As run, 2026-12-14, #568)* No testers were invited. The environment runs as a demo environment so the team can show the hosted app and check the hosting assumptions (OQ-14). It runs on Railway's **Free** plan, not Hobby. The spike results in `docs/playtest/spike-results.md` record whether Free sleeps or limits the services, and any difference from the bullets above is written there as a deviation. The daily check runs while the environment exists.

**§7.1.** Add directly under the heading:

> **Not measured (2026-12-14, #568).** The team did not have time to run the playtest before the delivery, so none of SM-1 to SM-12 or CM-1 to CM-5 was measured. The metrics, their definitions and the rubric stay as the plan for a later playtest. What the team has instead: the seeded reference runs and the content check, which show that the goals can be reached and that a hollow win is caught (FR-9b, FR-33, FR-58), and the lessons from building and simulation in the design-thinking write-up (#64, PR #577). These say whether the game works as designed, not whether players learn from it.

**§8, OQ-14.** Add to the Blocks cell:

> *(2026-12-14)* No playtest. Verified on the demo environment in Story 1.9, with Railway Free instead of Hobby (NFR-11).

### 4.2 Architecture spine (`architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md`)

**Front matter:** `updated: '2026-12-04'` → `updated: '2026-12-14'`.

**AD-7, Freeze.** Add after "The PR that opens the playtest sets `frozen: true`…":

> *(2026-12-14, #568)* No playtest, so v1 isn't frozen: it stays `frozen: false` and its gates warn as before. The freeze checks stay built and tested (Story 10.3 part 1), and the examiner users' end check stays strict.

**AD-14, Playtest host.**

OLD: "Railway Hobby in EU West (Amsterdam), Serverless (sleeping) off for every service."
NEW: "Railway Hobby in EU West (Amsterdam), Serverless (sleeping) off for every service. *(As run, 2026-12-14, #568)* No playtest was run. The environment runs as a demo environment on Railway **Free**, and the spike records whether Free sleeps or limits the services."

**AD-14, Cost.** Add:

> *(2026-12-14)* On Free the demo environment costs nothing. It is taken down by the date the group sets (Story 10.6).

**AD-14, Sprint-1 spike.** Add:

> *(2026-12-14)* Run against the demo environment. Results in `docs/playtest/spike-results.md`. The database fallback switch (#317) isn't exercised, because there is no tester data to move.

**AD-15.** Add after **Binds**:

> *(2026-12-14, #568)* Built and tested, never run with testers. In the demo environment `PLAYTEST_RECORDS` is on with only the team's addresses on the list, all marked `is_test`.

**SOLUTION-DESIGN.md §11:** one line under the spike checklist: "Run against the demo environment, 2026-12-14 (#568). See AD-14."

### 4.3 Epics (`epics.md`)

**Epic 10 summary (line 541) and section intro (line 2745).** Add:

> **Changed 2026-12-14 (#568):** no playtest before the delivery. 10.1, 10.2 and 10.5 stand as built. 10.3 is done without the freeze, 10.4 runs against the demo environment, and 10.6 takes the demo environment down. See `sprint-change-proposal-2026-12-14.md`.

**Story 1.9.** Add under the title:

> **Changed 2026-12-14 (#568):** no testers are invited. The environment is finished as a demo environment on Railway **Free** (not Hobby; AD-14). Done when the spike results are in the repo. Only the team's addresses are on the tester list, marked `is_test`. Also checked in the spike: deleting a user through the Vercel proxy, since the request carries a JSON body (#197). The database fallback (#317) isn't exercised. The player information's named data holder (#181) and the delete sheet's playtest wording (#218) aren't needed, because no player outside the team signs up.

**Story 10.3.** Add after **As built (2026-12-12, part 1)**:

> **Changed 2026-12-14 (#568):** part 2's freeze is cut, because no tester plays the game. v1 stays `frozen: false`. The tuning (#48) is done if there is time and recorded in Rule Set v1's parameter table, or recorded there as not done. The story is done with part 1 as built. The `seeded_runs._record_month` fix for crisis months moves to `deferred-work.md`.

**Story 10.4.** Add after the split note:

> **Changed 2026-12-14 (#568):** part 2 runs against the demo environment, with no freeze first and no invitations after it. The criterion "the aggregated playtest results added to the repo afterwards" is dropped. If Railway Free sleeps, «the server was asleep» is measured as written. Otherwise a restart of `backend` stands in, as before.

**Story 10.6.** Replace the acceptance criteria with:

> **Changed 2026-12-14 (#568):** no playtest, so there are no tester codes, records, exports or form answers to delete.
>
> **Given** the date the group sets for taking the demo environment down
> **When** the team cleans up
> **Then** the Railway, Vercel and Supabase projects are deleted, `daily-check.yml` is disabled and its secrets and the Railway token revoked, the repository variables `PLAYTEST_URL` and `CADDY_URL` removed, and the date is written in `docs/playtest/runbook.md` (NFR-3, NFR-5)

### 4.4 Other files

- **README.md line 39.** OLD: "Playtesten kjører det samme oppsettet på Vercel, Railway og Supabase." NEW: "Det samme oppsettet kjører som et demomiljø på Vercel, Railway og Supabase. Playtesten ble ikke kjørt før innleveringen (#568), så registrering der er stengt for andre enn teamet." The rest of the line stays.
- **PRODUCT.md line 34.** OLD: "**Playtest:** 18-20-year-old testers, planned from about 8 Dec 2026, …" NEW: "**Playtest:** cancelled before the delivery (#568). The app runs hosted as a demo environment with sign-up closed."
- **`sprint-status.yaml`:** `10-3-…: done` now. `1-9-…`, `10-4-…` and `10-6-…` are set by their own PRs. A comment on `epic-10` points to this proposal. The retro action items tied to the 10.3 tuning (`epic-6-retro-item-41-f4…`, `epic-7-retro-item-53-j2…`) stay open, because they belong to the tuning, which stays optional, not to the freeze.
- **`deferred-work.md`:** add the `seeded_runs._record_month` crisis-month fix, with a reference to #568.

### 4.5 Issues

| Issue | Action |
|---|---|
| #568 | Closed by the documentation PR |
| #92 | Closed by the 1.9 spike PR |
| #197 | Checked in the 1.9 spike, closed by that PR |
| #181, #218 | Closed: no player outside the team signs up (#568) |
| #317 | Closed: the fallback isn't exercised, since there is no tester data to move (#568) |
| #484 | Updated: run against the demo environment with no freeze first. Closed by the 10.4 results PR |
| #48 | Stays open as optional tuning. Closed by the tuning or by a note in Rule Set v1 that it wasn't done |
| #538 | Relabelled as later work, since it was waiting for playtest feedback |

**Done on 2026-12-14, before the review:** #181, #218 and #317 were closed as not planned (18:13 UTC), and #48, #92, #484 and #538 got a comment that points here. #538 kept its labels: the comment marks it as later work, and that comment stands in for the relabelling that the table and §5's success criterion name. If the review changes a decision, the issue is reopened.

## 5. Implementation Handoff

**Scope: Moderate.** The backlog is reorganised and the documents in §4 and §6 change. The product doesn't change.

| Step | Who | Deliverable |
|---|---|---|
| 1 | Developer (Claude) on branch `correct-course/ingen-playtest-568` | One PR with every edit in §4.1-4.4, `sprint-status.yaml` for 10.3, and `deferred-work.md`. Closes #568 |
| 2 | The team member running the deploy (Railway, Vercel, Supabase) | The PR `Story 1.9: spike-resultater` against the demo environment. Sets 1.9 to `done`, closes #92 and #197 |
| 2b | *Changed 2026-12-15 (#92)* | Step 2 is closed with a deviation: only part of the checklist is measured. 1.9 is `done` and #92 is closed, but #197 wasn't checked then. It was checked by hand later the same day and is closed |
| 3 | The group | The 10.4 hand checks (#484) against the demo environment. The PR `Story 10.4: resultatene fra de manuelle sjekkene` |
| 3b | *Changed 2026-12-15 (#484)* | Step 3 is dropped for lack of time. 10.4 is done with part 1, and the checks are recorded as not run |
| 4 | Optional, if there is time | Tuning (#48) |
| 5 | The group, on its chosen date | Story 10.6 takedown. Then the Epic 10 retro (optional) |

**Success criteria:**
- No planning document promises a playtest result, a freeze or tester data that won't exist at the delivery. Each place that did says what applies instead and links #568.
- At the delivery, `sprint-status.yaml` shows Epic 1 and Epic 10 as done, or names the one step left with its date.
- The issues in §4.5 are closed or relabelled with a reason.

## 6. Changed in review (2026-12-14)

§4 is the wording approved on 2026-12-14. What was applied is the PR #578 diff and the review's PR, `fiks/review-578-correct-course` (it replaced `correct-course/ingen-playtest-568-review`, which never merged). Where §2–§4 differ from them, the target documents win. The review (`bmad-review`: adversarial, edge-case, structure and prose lenses) changed:

- **AD-7:** the note stands at the end of the Freeze bullet, names the test that stays strict (`backend/tests/test_ending_players.py`, #495) and says which gates fail while v1 is unfrozen.
- **PRD §0** lists the sections with a #568 note. New notes in §4.4 (the core-checkpoint rule), FR-58 and §7.1 (testers, dates). §4.4's freeze note names the gates that fail.
- **Epics:** the note also stands under the Epic 10 section intro and in Epic 1 (summary and section). Story 1.9's note changes its «So that».
- **AD-14 Cost and NFR-5:** Free is an assumption the spike checks. USD 6/10 apply only on Hobby. «The analysis» is replaced by the takedown date.
- **Story 10.3:** each criterion has a #568 note. The tuning is tracked in #48 *(the merge rule was left out; see the end of this section)*. The status line of `spec-10-3-del-1-frys-sjekker.md` is updated. The retro items F4, J2, H1, H2, H7 and I3 have new due points.
- **`seeded_runs._record_month`** was already fixed on 2026-12-12 (#488, PR #503), so it isn't deferred: `deferred-work.md` marks the old entry resolved, and the lines in §2 and §4.4 about moving it no longer apply.
- **§7.1** cites the content check on v1 (2026-12-14): `goal_reachability` 0, `hollow_win` 46, `months_without_event` 0.
- **Story 10.6:** steps in order, the local `koder*.csv` deleted, and the README, `PRODUCT.md` and NFR-11 updated at the takedown. AD-14, NFR-5 and the runbook point to #580 for the date.
- **`docs/playtest/runbook.md`:** a #568 note at the top, and «Etter analysen» became «Ta ned demomiljøet (Story 10.6)».
- **README and `PRODUCT.md`:** sign-up is closed to anyone outside the team, so the examiner runs the app locally; the takedown date is #580's.
- **FR-50, AD-15 and Story 1.9:** the order is sign-up, then `mark-test`, then play. NFR-3 no longer says that the tester list was never needed.
- **§3 and §4.5:** the fallback names the documents it must change, and §4.5 records the issue actions already done.
- **This document:** §1 says which NFRs use the quoted words, §2 quotes Story 1.9's goal, §5 no longer counts four documents, and the checklist has a key.
- **Wording:** «isn't done» became «is dropped» (PRD §4.4), «plays» became «will play» (PRD §4.4, Story 10.3), «finished» became «completed» (Story 1.9), and the Epic 10 note says «Stories 10.1, 10.2 and 10.5».
- **Notes:** «As run» and «Verified» became plans (NFR-11, OQ-14, AD-14, AD-15). Every note carries the date and #568. The story notes stand under each story's title, and NFR-3's note stands at the end of NFR-3.

**Second check (2026-12-15).** A check of the fixes (adversarial and edge-case lenses) changed:

- **§7.1** says what `goal_reachability` 0 means: the reference runs reach goals 1, 2 and 3, and the careless runs miss them.
- **AD-7** names `schema` and `basic_activities` as always failing, and says the month-59 test covers goal bands too.
- **Takedown (Story 10.6, runbook):** if the date comes before the delivery, the PR recording it merges before the delivered commit. A running Daily check run is cancelled, and `~/playtest-data/` and the vault entries are deleted. One list of documents is updated, the same as for the fallback.
- **AD-14 Cost:** if Free's credit runs out before the delivery, the environment is taken down early, not moved to Hobby.
- **Tuning:** a tuning PR also needs the examiner users' range assertions to pass. If #48 isn't tuned, the group records «not done» and closes it before the delivery. *(left out; see the end of this section)*
- **Notes:** every #568 note has a date, and the NFR lines say what changed.
- **Other places:** Story 10.3's «14 on v1 today» has a #488 note; SOLUTION-DESIGN, the spine's technology table and both v1 manifests have #568 notes. PRD §0 keeps the «for the playtest» decisions (#393, #415) as delivered behaviour.
- **Retro items:** A10 has a new due point (B4's was left out; see below). `deferred-work.md` closes the data-holder item (#181).

**Moved onto `main` after #578 was merged (2026-12-15).** The review's changes went into a PR of their own (`fiks/review-578-correct-course`). Story 10.4's hand checks were dropped meanwhile (#484, Story 10.4's note), so the review's changes to Story 10.4 and `frontend/e2e/manual-checks.md` were left out. The tuning wasn't done (decided 2026-12-15, #48), and retro item B4 was decided (#336); both are recorded in #599, so the review's rule for a tuning PR and its note on B4 were left out. #538 was closed as not planned (2026-12-15, 07:32 UTC), and #48 as completed by #599 (07:50 UTC). The spike results are in `docs/playtest/spike-results.md` (Story 1.9, #92).

**Third check (2026-12-15).** A third check (adversarial and edge-case lenses), on `main` after #599 and #604, changed:

- **Story 10.3:** stored games are cleared as AD-7's #336 note says, and the #488 fix is one sentence; spec 10.3 says the tuning wasn't done (#48).
- **Takedown (Story 10.6, runbook):** also when Free's credit runs out or Story 1.9 is cut. The runbook checks that no Hobby plan is active, #92 and #197 are closed if still open, and the list of documents includes the spine's technology table and SOLUTION-DESIGN's hosting table. AD-14 names the three projects.
- **Spike:** the sentences about the spike follow #604, which closed Story 1.9 with a deviation (#92).
- **PRD:** §7.1 includes goal 3, NFR-9 says only the BSU part was checked by hand (#484), and §0's reading rule and §4.4's gate sentence are split up.
- **AD-7** separates the range assertions in `cli seed` from the pytest `test_ending_players.py`.
- **This document:** §6 names the branch that merges, §2–§4 yield to the target documents, and the bullets left out are marked. README, `PRODUCT.md`, AD-15's «As run» note and NFR-3's note are left as on `main`: who may use the demo environment is #605's.
- **Retro item I3** is due after the delivery, on the local stack if the demo environment is gone.
- **`deferred-work.md`** keeps the #568 section, marked resolved.

**Story 1.9** was closed with a deviation in #604 (#92); see its note in `epics.md`.
