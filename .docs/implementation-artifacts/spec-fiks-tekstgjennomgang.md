---
title: 'Fiks: tekstgjennomgang 2026-12-14 (20 kommentarer på utkast-tekstene)'
type: 'chore'
created: '2026-12-14'
status: 'done'
baseline_commit: 'ac001500dc74246b1d717cf0f531c1e6c5cbd0cc'
route: 'dispatch'
review_loop_iteration: 2
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Sara read every draft text in `content/library/v1` (NFR-8) in the review page (artifact `eb36931a-a1b8-4eb7-aa68-32ce1ffa7357`, db collection `notes`) and left 20 comments. Some wording is clumsy, some sounds as if the player dies when the game ends, and two BSU texts are unclear or wrong about the rules.

**Approach:** Rewrite the commented texts in `library/v1` per the wording table in Design Notes. Two decisions from the human (2026-12-14): (1) «det minste» becomes «minstebeløpet» everywhere a player reads it about the card, with the (i) sheet kept, and EXPERIENCE.md records the reversal and why; (2) the crisis ending «Du har brukt de tre valgene» is reworded in all seven crisis events, not only E-130.

## Boundaries & Constraints

**Always:** text-only edits in `library/v1` except where noted (E-326's price); keep every `placeholders:` list and `{name}` in a text unchanged; markers stay ≤ 16 characters (`MARKER_MAX_LENGTH`); `content check` shows 0 errors and no WARN for v1 (H5); regenerate the view fixtures (`dump-view-fixtures`) from a throwaway database, never the local game data.

**Never:** change `library/test-v1` (the backend tests' own fixture library keeps its wording); change M-063 («det minste vi kan gi deg» is about hours, not the card); change engine behaviour.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Card info button | card warning or crisis with the (i) | label «Hva er minstebeløpet?», sheet title «Minstebeløpet» | N/A |
| BSU over the cap | deposit cut to the year's cap | «Årets BSU-tak er nådd. Bare {accepted} fikk plass, og {left} ble igjen på brukskontoen.» | N/A |
| Crisis, three choices used | `used_up` ending | starts «Du har ikke flere valg denne måneden.» | N/A |

</frozen-after-approval>

## Code Map

- `content/library/v1/{activities,events,messages,texts}/*.yaml` -- the texts; the leading comment says what each is for.
- `content/library/v1/texts/T-491,T-496,T-499,T-500,T-502,T-535,T-536,T-726.yaml`, `events/E-131.yaml`, `events/E-373.yaml` -- every player-facing «det minste» about the card.
- `backend/tests/test_content_check.py:533` -- asserts A-007's name on v1; update.
- `frontend/e2e/penger.spec.ts:389` -- asserts T-150's v1 wording; update.
- `frontend/src/shared/test/fixtures/views/ci-*.json` -- dumped from v1; `tests/test_seed.py` fails when stale. Regenerate with `python -m app.cli dump-view-fixtures`.
- `frontend/src/app/(start)/hjem/HjemStatus.test.tsx` -- asserts «Slutten kommer snart» (T-030 via `ci-ferdig.json`) and an inline «Hva er det minste?»; update.
- `frontend/src/features/credit/{CardWarning,CrisisStep}.test.tsx` -- inline mock texts with «det minste»; update to the new wording so the mocks match the game.
- Code comments naming «det minste»: `CardWarning.tsx:7`, `CrisisStep.tsx:9`, `Crisis.module.css:102`, `credit/engine/view.py:38,276,634`, `content_model.py:2214`. The docstrings at `view.py:276,634` feed `openapi.json` and `schema.d.ts:706`; regenerate both after editing (`python -m app.cli openapi`, then the frontend's schema script).
- `.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/EXPERIENCE.md:46,118,141,150,160,352` -- the «det minste» decision; reverse it with a dated note.

## Tasks & Acceptance

**Execution:**
- [x] `content/library/v1/...` -- apply the wording table -- Sara's review.
- [x] `events/E-326.yaml` -- option 2 becomes an unworn dress bought from someone who ordered the wrong one, NOK 1,200 (the file's first citation: unworn ones listed at NOK 1,000-2,000) -- a used russedress is unusual.
- [x] `events/E-002.yaml` -- marker «Eget abonnement» too, so the two streaming events match.
- [x] tests, fixtures, code comments, openapi/schema per the Code Map.
- [x] `EXPERIENCE.md` -- «minstebeløpet» with the (i); note: changed 2026-12-14 after the text review, «det minste» read as unclear Norwegian and the (i) sheet explains the word.

**Acceptance Criteria:**
- Given v1, when `grep -ri "det minste" content/library/v1` runs, then only M-063 matches.
- Given v1, when `grep -r "tre valgene" content/library/v1` runs, then nothing matches.
- Given the branch, when backend, frontend and the content check run, then all pass.

## Design Notes

| Id | Field | New text |
|---|---|---|
| A-007 | name / description | «Fotballtrening» / «Du trener med fotballaget ditt. Treningen er betalt gjennom årsavgiften.» |
| A-010 | description | «Et kjent band spiller i en stor arena, og du har sitteplass.» |
| A-014 | description | «Dere deler pizza og brus.» |
| A-016 | description | «Du ser en eliteseriekamp på stadion, med ungdomsbillett.» |
| A-018 | description | «To netter på en turisthytte. Dere betaler medlemspris for ungdom.» |
| A-030 | description | «En dag i fornøyelsesparken med venner.» |
| E-130 | ignored | «Du lot det være denne gangen. Minuset blir med videre, og pengene du får inn senere, går først til å dekke det.» |
| E-130–133, E-372–374 | used_up | «Du har ikke flere valg denne måneden.» + the event's own second sentence, e.g. «Noe mangler fortsatt, men du har gjort det du kunne.» |
| E-131 | title / text / teaching / solved | «Minstebeløpet på kortet er ikke betalt» / «Minstebeløpet på kortregningen er ikke betalt …» / «Minstebeløpet må betales hver måned. …» / «Minstebeløpet er betalt, …» |
| E-373 | text / teaching / solved | «… betale minstebeløpet på kortregningen …» / «Betal minst minstebeløpet hver måned …» / «Minstebeløpet på kortet er betalt.» |
| T-491, 496, 500, 502, 726 | text | «det minste» → «minstebeløpet» |
| T-499 / T-535 / T-536 | text | «Minstebeløpet» / «Hva er minstebeløpet?» / «Minstebeløpet er det laveste banken krever …» |
| E-203 | marker | «Eget abonnement» |
| E-207 | ending_text (opt. 3) | «Er du med på dugnaden i stedet for å betale, beholder du dine egne penger.» |
| E-243 | ending_text (opt. 2) | «En pent brukt mobil gjorde samme nytten, og du har fortsatt resten av pengene.» |
| E-326 | text / opt. 2 | «Noen kjøper en ubrukt dress fra noen som bestilte feil.» / «Kjøpe en ubrukt dress billigere på nett», result «Du kjøpte en ubrukt russedress billigere.», ending «En ubrukt dress fra en annen gjorde samme nytten for mindre penger.»; teaching «Det lønner seg å se etter noe som er like bra som nytt, men billigere.» |
| M-021 | text | «Hei {nickname}! Du er snart ferdig med skolen. …» |
| M-031 | text | «Bandet jeg elsker spiller på en klubb i byen. Skal vi gå?» |
| M-035 | text | «Bowling på fredag? Vi er en gjeng som skal.» |
| T-030 | text | «Du har spilt deg fram til 20 år. Slutten kommer snart.» |
| T-033 | text | «Siste måned. Når du fortsetter, er spillet over.» |
| T-686 | text | «Spillet er avsluttet, så det kommer ingen flere kostnader.» |
| T-077 | text | «BSU er sparing til egen bolig og gir {rate} rente. Bruker du pengene til noe annet enn bolig, må du ta ut alt, og da mister du skattefradraget.» (The game lets a crisis take the BSU out, so «bare til bolig» would be untrue in-game.) |
| T-150 | text | «Årets BSU-tak er nådd. Bare {accepted} fikk plass, og {left} ble igjen på brukskontoen.» |

## Verification

**Commands:**
- `cd backend && uv run python -m app.cli content check` -- 0 errors, 0 failing gates, no WARN for v1.
- `cd backend && uv run pytest` (own test database) -- pass, including `test_seed.py` after the fixture dump.
- `cd frontend && npm run lint && npx tsc --noEmit && npm test` -- pass.

## Implementation Notes

- The view fixtures are dumped from `test-v1`, not v1 (`FIXTURE_VERSIONS` in `app/cli.py`), so the dump from a throwaway database changed nothing, and `HjemStatus.test.tsx`'s two fixture-backed «Livet ditt er ferdig. Slutten kommer snart.» assertions keep test-v1's wording. Only its inline mock (the (i) label and title) changed.
- `test_content_check.py`'s A-007 test checks both libraries, so the expected name is «Fotballtrening» for v1 and «Fotballtrening i idrettslaget» for test-v1.
- E-326: version 2 (the price is mechanics, as in E-203/E-243), marker «Brukt dress» → «Ubrukt dress», and the NOK 600 used-dress citation is removed, since no amount rests on it now.
- The e2e comments in `kortvarsel`, `kortbruk` and `nedbetalingsplan` and the `test_contract.py` docstring say «minstebeløpet» too; those tests play on test-v1, so no assertion changed. `penger.spec.ts`'s BSU test starts a fresh life (v1), so its T-150 assertion changed.
- Matrix coverage: `test_content_check.py::test_repo_v1_has_the_text_reviews_wording` reads v1 (the one file AD-7 lets do so) and asserts all three rows: the (i) label and sheet title through `warning_info`, T-150's template, and that all seven crisis events' `used_up` starts «Du har ikke flere valg denne måneden.». The frontend tests cover the (i) only with mocks, and `penger.spec.ts` is e2e.
- Follow-up decisions by the human (2026-12-14, after review 2), so the leftovers in #570 close with this PR:
  - The engine and UI texts named in #285 and #304 (the BSU error messages, the bank's lock reasons, range hint and interest sheet lines, `Bank.tsx` and `BsuWithdrawSheet.tsx`) and #435's crisis sheet labels («Til banken», «Fortsett likevel») are approved as written.
  - M-007 says «Du har nådd målet ditt på {amount}. Gratulerer!» (#472): «sparemålet» is the pinned savings target, and «målet ditt» matches M-004/M-005. test-v1 keeps its wording.
  - #449's questions: the car's fuel counts like other costs, and a gifted licence stays a message (M-181) only, as built.
  - #570's figures go to the tuning issue #48.
  - T-792 in v1 says «… etter kostnadene og avdragene.» (#494), since the amount also takes off the loans' next repayment (#468). test-v1 keeps its wording.
  - The retro items F1, I1 and J3 (approve Epic 6, 9 and 7's drafts) are set done in `sprint-status.yaml`. C3 and H2 stay open: C3 also names U-001-U-005, which had no draft note and weren't on the review page, and H2's assumed prices are in #48.
- Left as written: the PRD addendum's «As built (Story 7.6, 2026-12-11)» note names «det minste» as what was built then.

## Spec Change Log

## Review Triage Log

Review 1 (2026-12-14): blind hunter, edge-case hunter, verification gap.

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | EXPERIENCE.md still quotes old T-686, T-150, T-033 and T-030 (lines 139, 143, 195, 196) | medium | patch | Read the lines: each quotes the pre-review text; CLAUDE.md wants the UX source updated in the same PR. |
| 2 | PRD addendum:226 names the (i) on «det minste»; the PRD wins over EXPERIENCE | medium | patch | The as-built note stays as history; a dated sentence records the switch to «minstebeløpet». |
| 3 | Engine lock reasons still say «Livet er ferdig, så du kan ikke …» (credit/work/phone/belongings views), T-165/T-738 say «livet» | medium | defer | Real, but these are engine strings and texts nobody commented on; the intent covers Sara's 20 comments. |
| 4 | «Du har spilt deg fram til 20 år» unidiomatic; end-of-game wording mixed | false | reject | T-030/T-033/T-686 are the human's words from the review; the remaining «livet» strings are #3. |
| 5 | T-150 «tak er nådd» beside T-118 «brukt opp» | low | reject | Both read correctly side by side; T-150's words are the human's. |
| 6 | «Du har ikke flere valg denne måneden.» overclaims | false | reject | The wording is in the frozen matrix, chosen by the human. |
| 7 | T-077 says «mister» not «betaler tilbake», drops all-or-nothing | false | reject | Human-owned wording with its stated reason in Design Notes. |
| 8 | No (i) for «minstebeløpet» in the bank; T-500 circular | low | reject | Pre-existing: the bank never had an (i) for «det minste»; decision (1) keeps the (i) where it was. |
| 9 | E-326 «noen … noen», clumsy ending, citation thin | false | reject | Text is the human's; the price rests on the citation the spec names. |
| 10 | No test enforces the acceptance greps | low | reject | The matrix rows are tested; a wording-absence test adds a brittle test for little gain. |
| 11 | No e2e/frontend run on v1 card wording | low | reject | Pre-existing: the e2e and fixtures play test-v1 by design (`FIXTURE_VERSIONS`). |
| 12 | Code Map says fixtures are dumped from v1 | false | reject | Fix would edit this spec; Implementation Notes record the correction. |
| 13 | Design Notes don't list E-002/E-326 marker and version | false | reject | Fix would edit this spec; Implementation Notes record them. |
| 14 | A-007 «betalt gjennom årsavgiften» vs 142 kr per evening | low | reject | Pre-existing: the old text made the same claim. |
| 15 | E-326 v2 is read for lives that met v1 (lookup ignores version) | low | reject | v1 is not frozen (no fingerprint), no playtest lives exist, and E-203/E-243 changed prices the same way. |

Review 2 (2026-12-14, PR #571): adversarial, edge-case hunter, verification gap.

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | The PR closes the approval issues, but the reviewed v1 files still say «A draft the group may polish» | medium | patch | Human's decision (#572): every v1 file whose leading comment called it a draft (504, the review page's set) now says «Approved in the text review 2026-12-14 (#567).»; `lists.yaml`'s group names weren't on the page and keep their note. |
| 2 | #472's «sparemålet» question (approved M-007, not on the review page) isn't carried over | medium | patch | Added to #570. |
| 3 | #435's crisis confirm sheet labels (`ContinueSheet.tsx`) aren't on the review page or in #570 | medium | patch | Added to #570. |
| 4 | #569 and deferred-work miss «Livet er ferdig» in money/engine/view.py, work/engine/view.py and errors.py | medium | patch | grep confirms the three strings; added to deferred-work.md and #569. |
| 5 | E-326 option 1 (unworn, «samme nytten») keeps stress 0 / social 4 against option 0's -1 / 5 | low | patch | Human's decision (#573): keep 0 / 4 and give the reason in the file (someone else's order, so the new dress stays the more social choice). |
| 6 | `penger.spec.ts`'s T-150 assertion hasn't been run | low | defer | Needs the compose stack; CI's e2e job covers it on the PR. |
| 7 | `BankStatus.test.tsx:844` mock keeps the old T-150 sentence (two lenses) | low | patch | Mock updated to v1's T-150, like CardWarning/CrisisStep. |
| 8 | A-007's v1 name departs from the catalogue with no note | low | patch | Dated Fiks comment added. |
| 9 | The current UX mockups still say «det minste» (two lenses) | low | patch | EXPERIENCE.md notes the mockups predate the switch and the table wins; the mockup is left as drawn. |
| 10 | `review_loop_iteration: 0` though a review ran | low | patch | Set to 2. |
| 11 | Log/PR say #570 collects all leftovers, which #2-#4 disprove | low | patch | True after the #569/#570 updates. |
| 12 | v1 run gates only WARN while unfrozen, so «no WARN for v1» is read by eye; E-326's price is the only mechanics change | low | reject | `content check` was run in review: 0 errors, 0 failing gates, no WARN for v1. A WARN-fails gate belongs to the freeze (Story 10.3). |
