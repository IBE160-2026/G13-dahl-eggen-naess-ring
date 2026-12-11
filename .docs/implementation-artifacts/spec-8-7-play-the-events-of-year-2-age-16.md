---
title: 'Story 8.7: Play the events of year 2 (age 16)'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_revision: '44142e46d5c9a9c04312fa7a25a687d24d912a94'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/spec-8-6-play-the-events-of-year-1-age-15.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** Year 2 (months 13-24, age 16) meets FR-17's minimum on paper (9 regular, flag-free, non-follow-up events cover age 16; 13 invitations), but all 9 are the generic E-001–E-010 events that span 15-19, so age 16 has nothing written for it: the runs have only 2 drawn events left at the year's last month, v1 has 4 of the 8 boomerang pairs FR-17 wants (#386), the NOK 0 run meets few events with two free options (36 %, #446), and no event before 18 teaches `tax` or `saving_and_bsu` (#249).

**Approach:** Write 8 draft events for age 16 in `content/library/v1/events/` (E-240–E-247): 6 regular events that need no flags, two of them boomerang openers, and their 2 follow-ups; 7 of the 8 have at least two free options. Add their 2 content flags, 4 new sourced or marked figures, and the record (epics «As built», sprint status). Content + config only.

Cites: FR-17, FR-19, FR-58 (content check); NFR-7 (sourced, dated prices), NFR-8; AD-7 (amounts trace to config figures), AD-13 (no amounts, years or months in game text), AD-16 (content sets only content flags), AD-21 (typed effects); UX-DR: none (no screen changes).

## Boundaries & Constraints

**Always:** Content ids only from #294's 8.7 row: E-240–E-279 (used E-240–E-247), M-220–M-239, A-120–A-139, U-120–U-139, T-850–T-859 (none of these four used). Every text is a draft (NFR-8): plain Norwegian a 15-year-old understands, options as actions, nothing scolds, no tobacco/alcohol, no brand, no year, month name or typed amount. Each event has LK20 codes from `lists.yaml`, a teaching point, `source` params whose values equal every amount, a wellbeing effect on every option, and every follow-up's age covers every month its opener can make it due. New figures sit next to related keys in both `content/config/v1/figures.yaml` and `content/config/test-v1/figures.yaml` (every `ConfigFigures` field is required) with source, date and status, and get a typed field in `ConfigFigures`. New content flags go in their own `# Story 8.7` block in `lists.yaml` (after 8.6's block, not at the end).

**Never:** Touch `kernel.py`, the `credit` slice, `explain`, the `belongings` slice code (Story 8.5 works there), year-4 content, other stories' events (E-001–E-010, E-200–E-208), `content/library/test-v1`, or shared e2e files. No crisis events (Story 7.7 isn't merged; noted for 8.10). No new invitations, messages, activities, expenses or texts (year 2 has 13 invitations, minimum 6; no unlock row is added, so #369 doesn't apply). No tips (FR-19 is Extension). No e2e file.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Year gate | `python -m app.cli content check` on v1 | `events at age 16` 15 (was 9), `boomerang pairs` 6 (was 4), 0 schema errors, 0 failed gates | A schema or gate error fails the check |
| Pair reach | E-240 drawn in months 13-24, delay 2-4; E-242 delay 4-8 | E-241 (16y2m-17y11m) and E-243 (16y4m-17y11m) cover every due month; no follow-up is blocked by its opener's flag | The check's `age: ... misses month(s)` error |
| Amounts | Every money amount in E-240–E-247 | Equals a cited param: 750, 9490, 3500, 143, 400, 399, 1045 | `isn't the value of a cited param` error |
| Phone in the room | E-242/E-243 «Kjøpe en ny mobil» | Clears `phone_cracked` and `phone_used` (room: whole phone); E-243 «Kjøpe den brukte mobilen» sets `phone_used` | — |

</intent-contract>

## Code Map

- `content/library/v1/events/E-240.yaml`..`E-247.yaml` -- **drafts already written during planning** and present in the working tree (uncommitted); check them against Design Notes and the content check, fix what fails.
- `content/library/v1/lists.yaml` -- `# Story 8.7` flag block (already drafted after the `# Story 8.6` block): `paid_unknown_seller`, `saving_for_phone`.
- `content/config/v1/figures.yaml`, `content/config/test-v1/figures.yaml` -- already drafted, identically in both: `pay_extra_help_day` after `pay_babysitting_evening`; `price_used_clothes_sold`, `price_skin_care_set` after `price_game_currency`; `price_phone_used` after `price_phone_newest`.
- `backend/app/shared/engine/content_model.py:~406-480` `ConfigFigures` -- **still to do**: one `Figure[int]` field per new figure, next to the related fields (8.6's pattern: price fields after `price_game_currency`, `pay_extra_help_day` after `pay_babysitting_evening`, `price_phone_used` next to `price_phone_new`/`price_phone_newest`), with a `# Story 8.7:` comment.
- `backend/app/shared/content/check.py` (`_effect_rule_errors` free option, `_amount_errors`, `_boomerang_errors`, `_follow_up_reach_errors`, `_text_errors`) and `check_runner.py:262` `_drawable_in_year` -- the rules the drafts must pass; read-only.
- `backend/tests/test_content_check.py`, `backend/tests/test_seeded_runs.py` -- use test trees or `>=` bounds, no hard v1 counts found (`test_content_check.py:328-332` uses `>= 1`); rerun, recompute only if a count breaks.
- `frontend/src/shared/test/fixtures/views/` -- CI users play stored choices on test content (`envelopes.ts` header); `backend/tests/test_seed.py` fails if stale. Regenerate with `python -m app.cli dump-view-fixtures` only if it fails.
- `frontend/e2e/` -- only E-004 is named, as a stored event (`event.spec.ts`, `familiehjelp.spec.ts`, `penger.spec.ts`); new v1 draws don't change them.
- `.docs/planning-artifacts/epics.md` (after Story 8.7's criteria, ~l.2462) and `.docs/implementation-artifacts/sprint-status.yaml` (8.7 line only).

## Tasks & Acceptance

**Execution:**
- `backend/app/shared/engine/content_model.py` -- add the 4 `ConfigFigures` fields -- the drafts' amounts must trace to typed figures (AD-7).
- `content/library/v1/events/E-240..E-247.yaml`, `lists.yaml`, both `figures.yaml` -- run the content check; fix any failure in the drafts without changing their design (Design Notes) -- FR-17 year-2 content.
- `.docs/planning-artifacts/epics.md` -- add an «As built (2026-12-11, spec 8.7)» note under Story 8.7 in 8.6's style (content, counts before → after, figures and status, choices, open points) -- trace (kriterium 1).
- `.docs/implementation-artifacts/sprint-status.yaml` -- 8.7: `review` (not done) -- trace.
- Tests: run the Verification commands; recompute any library count a test pins; regenerate view fixtures only if `test_seed.py` says they are stale.

**Acceptance Criteria:**
- Given `python -m app.cli content check`, when it runs, then it passes with 0 schema errors and 0 failed gates, `events at age 16` is at least 8 (expected 15), `invitations at age 16` at least 6 (13), and `boomerang pairs` 6.
- Given the v1 library, when the regular events before 18 are counted, then at least half have two options with no cost (expected 19 of 27; E-240–E-247: 7 of 8), and every event has a free option.
- Given each of E-240–E-247, when read, then its age range is within 16y0m-17y11m, its regular (non-follow-up) events cover 16y0m-16y11m exactly, its LK20 codes are from `lists.yaml`, and every option has `stress` and `social`.

## Spec Change Log

## Review Triage Log

### 2026-12-11 — Review pass
- verdicts: 25 findings — high 0, medium 3, low 15, false 7, maybe-false 0
- findings:
  - intent-alignment:
    - `[false]` `[reject]` Under a «written for age 16» reading only 6 new events count and the total of 15 leans on the generic E-001–E-010 — the AC is a library count of events covering the year (`check_runner.py:262`), and the 6 new ones alone would almost meet it; the choice is recorded in Design Notes 1.
    - `[medium]` `[patch]` E-242/E-243 clear `phone_cracked`, which drops a waiting E-201 (8.6's follow-up) with `flag_cleared` (`follow_ups.py:195`) — E-242 now has `blocks_flags: [phone_cracked]`; E-243 can't meet a waiting E-201 either (E-200 is age 15 only, so the crack is set before E-242, which is then blocked). Epics note updated. Content check: dropped follow-ups none.
    - `[false]` `[reject]` The two-free-options rule should be the NOK 0 run share (#446), not a library count — the story criterion is a library property (8.6's settled reading); the run's share is a report and rose 36 % → 55 %.
    - `[low]` `[patch]` `tax`/`saving_and_bsu` coverage is by tag, not running mechanics — the epics note now says coverage is by tag and teaching point: the game doesn't tax E-247's pay and no money moves to savings.
    - `[low]` `[patch]` E-247's cash option had lower stress than the contract at the same pay — contract now stress −1/social 0, cash stress 1/social 1 (a trade-off, neither dominates).
    - `[false]` `[reject]` No test asserts the year-2 numbers — `tests/test_content_check.py:322` runs the content check on the real repo content and fails on any item error; the gates are warn-only by policy while v1 is unfrozen.
    - `[low]` `[reject]` `epic-8-context.md` is generated and already stale against 8.7 (status line, pair count) — it is build-auto's planning cache, compiled by its generator before 8.7; the next story's run recompiles it because `epics.md` is newer. Not worth a hand edit.
    - `[low]` `[reject]` The baseline is the unmerged 8.6 branch — by the caller's setup (worktree from 8.6's branch); merge order and the PR base are the main session's job and are stated in the hand-off report.
    - `[false]` `[reject]` LK20 validity and price assumptions are only labelled — that is what the intent asked for (codes from `lists.yaml`, prices `partly_sourced`/`assumption` like 8.6).
  - blind hunter:
    - `[low]` `[reject]` Spec and epics don't say 8.7 stacks on unmerged 8.6 — same as the baseline row; reported in the hand-off.
    - `[low]` `[reject]` `epic-8-context.md` is out of date within the diff — same as the cache row above.
    - `[low]` `[reject]` The Code Map reads as a plan and Verification lists no results — its fix is an edit of this spec; results are recorded under Auto Run Result.
    - `[medium]` `[patch]` Buying a phone silently drops E-201, and «din begynner å bli treg» ignores a cracked screen — same root as the intent-alignment row; the block also keeps cracked-phone players out of E-242's text.
    - `[false]` `[reject]` `flag_clear` texts read wrong when the flag wasn't set — each text holds in every state («Den nye mobilen har hel skjerm.», «Den gamle mobilen er lagt bort.», «Du er ferdig med å spare til mobilen.»), which is why they were worded so.
    - `[low]` `[patch]` E-241 «Legge det bak deg» had stress 0/social 0 and the marker «Glemt» — now stress −1, social 0, marker «Videre».
    - `[low]` `[patch]` Wellbeing rewards the option the teaching point warns against — patched for E-247 (no in-game downside, same pay); E-240, E-242, E-246 keep theirs: spending trades money for wellbeing by design (as E-002, E-005), and E-240's payer meets the scam follow-up.
    - `[low]` `[patch]` E-247 teaches tax the game never applies; its 7.5 h bypass the job hours limit — tax wording fixed in the epics note (same as the coverage row); the hours limit governs jobs, and one-off pay events (8.6's E-206) are not job hours.
    - `[low]` `[patch]` Mechanism coverage claimed for mechanics that never run — same fix as the coverage row.
    - `[low]` `[patch]` Weak price sources — `price_phone_used`'s self-contradicting clause reworded in both configs; `price_skin_care_set` stays, labelled `assumption` for the content lead.
    - `[false]` `[reject]` E-243's card rules are inconsistent; the matrix quotes a shortened option text — a used phone from a private seller is paid by transfer, not card (as E-240); the matrix wording is a spec edit.
    - `[low]` `[patch]` No sesjonslogg for 8.7 — written in `.logs/` at the end of the run (CLAUDE.md).
  - edge-case hunter:
    - `[medium]` `[patch]` E-201 dropped when E-242/E-243 clear `phone_cracked` — same fix (`blocks_flags`).
    - `[false]` `[reject]` FLAG_CLEAR lines show for a flag never set — the texts hold whatever the state was (see above); no engine change in this content story.
    - `[low]` `[patch]` The epics note says every option has a wellbeing effect while E-241's third has none — fixed by the E-241 patch.
  - verification gap:
    - `[low]` `[reject]` No gaps; other finding: `epic-8-context.md` is stale against the diff — same as the cache row.

## Design Notes

Events (all `type: regular`, drafts; regular ones 16y0m-16y11m):
- E-240 «Billett til utsolgt konsert» (opener `ticket_scam`, delay 2-4; `everyday_spending`; SAK01-01; sender Emma): pay the stranger now (−`price_arena_concert`, `flag_set paid_unknown_seller`), ask to meet and pay on delivery, skip the concert.
- E-241 «Billetten kom aldri» (follow-up, 16y2m-17y11m): report it to the police, warn others on the site, put it behind you — each clears the flag, none costs.
- E-242 «Alle har ny mobil» (opener `phone_saving`, delay 4-8; `everyday_spending, saving_and_bsu`; MAT01-06; `blocks_flags: [phone_cracked]`, added in review so it never drops 8.6's E-201): buy a new phone now (−`price_phone_new`, card-payable, clears `phone_cracked` and `phone_used`), start saving (`flag_set saving_for_phone`), keep the phone.
- E-243 «Spart til ny mobil» (follow-up, 16y4m-17y11m): buy new (−9 490, clears saving and both phone flags), buy the used one (−`price_phone_used`, clears saving and `phone_cracked`, sets `phone_used`), keep the old one (clears saving). One free option.
- E-244 «Bursdagen til Amir» (`everyday_spending`; SAF01-05; sender Ida): give a cinema ticket (−`price_cinema`), make a playlist and a card, invite him to a film night at home.
- E-245 «Klær du ikke bruker» (`everyday_spending`; MAT01-06): sell them online (+`price_used_clothes_sold`), give them to a second-hand shop, swap with friends.
- E-246 «Rabattkode som haster» (`everyday_spending`; SAK01-01, commercial pressure): buy the skincare set (−`price_skin_care_set`), wait a week, scroll on.
- E-247 «Jobb uten kontrakt» (`wages_and_hours, tax`; SAF01-05): one Saturday's work with a contract (+`pay_extra_help_day`) or for cash without one (same amount: under the frikort limit no tax is withheld either way), or say no.

Choices made unattended (and why):
1. 8 events, not more: year 2 already meets the gate (9); the new ones are written for 16 and lift it to 15, a bit above minimum (the caller asked for quality over quantity).
2. Two pairs, not three: the library goes 4 → 6, leaving 2 of FR-17's 8 for Stories 8.8-8.10. A tax-refund pair was dropped because 16-year-olds get a frikort automatically (skatteetaten.no, read 2026-12-11), so «forgot the tax card, 50 % withheld» isn't realistic; a club-fee/reminder pair was dropped because its follow-up has no honest free option.
3. `tax` before 18 is covered by E-247, whose teaching point is the frikort and the rights a contract gives; the cash option is shown neutrally (NFR-8: nothing scolds).
4. `saving_and_bsu` on the phone pair: saving up first is what it teaches, though no money moves to savings (no effect kind does that).
5. New prices: `pay_extra_help_day` (1 045, derived from the sourced minimum wage × 7.5 h assumed) `partly_sourced`; `price_phone_used` (3 500) and `price_used_clothes_sold` (400) from finn.no/tise ads `partly_sourced`; `price_skin_care_set` (399) an `assumption` for the content lead (#249).
6. No new invitations (13 at age 16), no texts or messages, no tips, no e2e (content only; CI users play test content).
7. No crisis events: Story 7.7 isn't merged — for Story 8.10.

## Verification

**Commands:**
- `cd backend && APP_ENV=ci uv run python -m app.cli content check` -- expected: passes; gates as in the ACs.
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode_d2 uv run pytest tests/test_content_check.py tests/test_seeded_runs.py tests/test_content_loader.py tests/test_seed.py -q` -- expected: green (never the plain `lifemode` database; not the full suite, not `test_month_p90.py`).
- `cd backend && uv run ruff check app tests && uv run ruff format --check app tests` -- expected: clean.

## Auto Run Result

**Summary:** 8 draft events for age 16 (E-240–E-247): 6 regular events that need no flags, two of them boomerang openers (`ticket_scam`: a ticket paid to a stranger; `phone_saving`: saving up for a new phone), and their 2 follow-ups. 7 of 8 have two free options. Buying a new phone clears the room's phone flags; E-242 is blocked while the phone is cracked so it never drops 8.6's E-201. 4 new figures in both configs and `ConfigFigures`; 2 content flags.

**Year 2 before → after:** regular, flag-free, non-follow-up events covering age 16: 9 → 15; invitations at age 16: 13 → 13; boomerang pairs (library): 4 → 6; regular events before 18 with two free options: 12 of 19 → 19 of 27; NOK 0 run report: 36 % → 55 %; drawn events left at year 16's last month: 2 → 8.

**Files:** `content/library/v1/events/E-240..E-247.yaml` (events); `content/library/v1/lists.yaml` (`# Story 8.7`: `paid_unknown_seller`, `saving_for_phone`); `content/config/v1/figures.yaml`, `content/config/test-v1/figures.yaml` (`pay_extra_help_day`, `price_used_clothes_sold`, `price_skin_care_set`, `price_phone_used`); `backend/app/shared/engine/content_model.py` (their fields); `.docs/planning-artifacts/epics.md` (8.7 «As built»); `sprint-status.yaml` (8.7: review); `epic-8-context.md` (recompiled after 8.6 by build-auto's generator).

**Review:** 25 findings: patched 3 medium (one root: E-242 `blocks_flags`) and 9 low (as 5 fixes: E-241 wellbeing, E-247 wellbeing, the epics coverage wording, the phone price source, the sesjonslogg); rejected 6 low (the planning cache's staleness ×3 and the stacked baseline ×2, both outside this content; one whose fix is a spec edit) and 7 false (see the log). Nothing deferred. Patched by verdict: high 0, medium 3, low 9. Follow-up review: false (no high patched; the three mediums share one root).

**Verification:** `content check` passes (0 schema errors, 0 failed gates; dropped follow-ups none). Targeted pytest (`test_content_check`, `test_seeded_runs`, `test_content_loader`, `test_seed`, `test_room`) against `lifemode_d2_test`: 371 passed. `ruff check`, `ruff format --check`: clean. Not run: the full backend suite, `test_month_p90.py`, mypy (not in the worktree venv; the code change is 4 typed field declarations), e2e (none written; e2e names only E-004 as a stored event).

**Residual risks:** the branch is behind `origin/story/8.6-hendelser-aar-1` (8.6's E-004/E-200 review fix and a main merge with Story 8.9's content and its `lists.yaml` block): merge before the PR, expect a small `lists.yaml` neighbour conflict. All texts are drafts (NFR-8); four prices need the content lead (`price_skin_care_set` assumption, three `partly_sourced`). No crisis events (Story 8.10, after 7.7). E-243 has one free option by design.
