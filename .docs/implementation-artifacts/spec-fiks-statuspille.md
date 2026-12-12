---
title: 'Fiks #383: one shared status pill, and seen disclosures survive «Spill på nytt»'
type: 'refactor'
created: '2026-12-12'
status: 'done'
baseline_revision: '2a8dcd8eaad87d263b7f9d3025d2e5d3d4fd5f28'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred:
  - summary: >-
      No check pins the status pill's computed look (band fill, dot colour, warn ring) on the hub or the ending.
    evidence: |-
      Unit tests check attributes and classes only, and the e2e checks text; this was true before the move too. A toHaveCSS probe like room.spec.ts's in continue.spec.ts and ending.spec.ts would settle it.
    location: >-
      frontend/src/shared/ui/StatusPill/StatusPill.module.css
    severity: low
---

<intent-contract>

## Intent

**Problem:** Issue #383 (from the 2026-12-10 ten-story loop) lists four leftovers from Stories 4.4, 4.6 and 9.3. The ending's wellbeing status pill (Story 4.4) is a copy of the hub's wellbeing tile pill, CSS and markup both, against AD-21 (a piece with several users lives in `shared/ui/`). Story 9.3 promised a test that the account's seen «Forenklet» disclosures survive a new life; the existing test covers only the start-over path (an `ended` life), not «Spill på nytt» on a `completed` one. Point 2 (e2e for the ending and «Spill på nytt») is already covered by `frontend/e2e/ending.spec.ts` (#461). Point 1 (a way back from the life-goal screen to the ending) has no text or pattern in EXPERIENCE.md.

**Approach:** Move the pill and its dot into `frontend/src/shared/ui/StatusPill/` (one component, one CSS module, the same markup), and use it from `WellbeingTile` and `EndingScreen`. Add a backend test in `test_disclosures.py` that marks disclosures, completes the life, plays again from the completed life and checks the record and the new view. Leave point 1 to the group, with a draft text.

## Boundaries & Constraints

**Always:** The rendered markup stays the same: a `span` with `data-band` holding an `aria-hidden` dot `span` with the same `data-band`, then the word; the band comes from the view (AD-13), never computed. Look as DESIGN's `status-pill` token (soft band fill, `ink-muted` text, pill font, 8px dot, warn dot with the thin ink ring). The wellbeing tile's bar dots use the same dot. Existing tests keep their assertions.

**Never:** No new player text and no back button on the life-goal screen (point 1 is the group's UX choice). No change to `kernel.py`, `manifest.yaml`, tuning numbers or `content/library/v1`. No status colours outside wellbeing (DESIGN: the status tints belong to the wellbeing pill).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Pill on the hub | `wellbeing.score.band = good`, word «Det går bra» | Pill with `data-band="good"`, hidden dot, the word | No error expected |
| Pill on the ending | Wellbeing fact with `band` | Same pill inside the fact's `dd` | No error expected |
| Fact without band | `fact.band = null` | Plain text, no pill | No error expected |
| Play again keeps seen | D26 marked on month 1, life completed, D15 marked on the ending, start naming the completed life | New playthrough; `seen_disclosures` still D15 and D26; new life's view shows D26 seen | No error expected |

</intent-contract>

## Code Map

- `frontend/src/features/life/WellbeingTile.tsx` + `.module.css` -- the original pill (`.pill`, `.dot`, local `Dot`); the bars also use `.dot`, the tracks `.fill`.
- `frontend/src/features/year/EndingScreen.tsx:103-110` + `.module.css:65-112` -- the copied pill and dot.
- `frontend/src/shared/ui/ChromeLine/ChromeLine.tsx` -- shape of a small shared primitive with `className` for layout only.
- `frontend/src/features/year/EndingScreen.test.tsx:85`, `frontend/src/features/life/WellbeingTile.test.tsx:13-30` -- tests that read the pill's markup; must stay green unchanged.
- `backend/tests/test_disclosures.py:142` -- `test_a_new_life_keeps_the_record` (start over from `ended`); helpers `past_gift`, `disclosures`, `seen_rows`; `tests.helpers.complete` prepares a completed life.
- `backend/tests/test_new_life.py:69` -- `play_again`'s start body (`start_body(..., playthrough_id=old)`).
- `.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/EXPERIENCE.md:197,368` -- «Spill på nytt» shows 05 and sends nothing; no back path is described.

## Tasks & Acceptance

**Execution:**
- `frontend/src/shared/ui/StatusPill/StatusPill.tsx` + `StatusPill.module.css` -- new `StatusPill` (`band`, `children`, optional `className` for layout) and `StatusDot` (`band`), CSS from the tile's pill and dot -- one pill for both screens (AD-21).
- `frontend/src/shared/ui/StatusPill/StatusPill.test.tsx` -- band on pill and dot, dot hidden, word present, extra className added.
- `frontend/src/features/life/WellbeingTile.tsx` + `.module.css` -- use `StatusPill` for the score and `StatusDot` for the bars; drop `.pill` and `.dot` CSS, keep `.fill` and the pill's `align-self: center` as a layout class.
- `frontend/src/features/year/EndingScreen.tsx` + `.module.css` -- use `StatusPill`; drop the copied CSS.
- `backend/tests/test_disclosures.py` -- add the play-again-from-completed test.

**Acceptance Criteria:**
- Given the hub and the ending, when they render a wellbeing band, then both use `shared/ui/StatusPill` and no other module defines the pill or the dot CSS.
- Given the existing EndingScreen and WellbeingTile tests, when vitest runs, then they pass unchanged.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 17 findings — high 0, medium 1, low 11, false 5, maybe-false 0
- findings:
  - `[low]` `[patch]` (blind) The spine's AD-21 bullet says shared pieces are never moved to `shared/ui/` later, and the pill is not listed — added a dated #383 sentence to the Components bullet; the code comments keep AD-21, the rule the code now follows.
  - `[false]` `[reject]` (blind) #383 only half done, e2e still waits on 10.5 — point 2 is covered by `frontend/e2e/ending.spec.ts` (#461); point 1 is left to the group and the PR says «Delvis #383».
  - `[medium]` `[patch]` (blind) The new backend test never ties D15 to the ending — now asserts D15 is in the completed view unseen before the post and seen after a re-fetch.
  - `[low]` `[reject]` (blind) The new test repeats the start-over test; parametrize — readability only; the file keeps one test per path, and the completed case has its own checks.
  - `[low]` `[reject]` (blind) Two unrelated changes in one diff — the issue bundles them; the PR text maps each part to its #383 point.
  - `[low]` `[reject]` (blind) StatusPill test: textContent check is a tautology, dot order unchecked — the textContent check also proves the dot is empty; order adds no user-facing guarantee.
  - `[low]` `[reject]` (blind) StatusDot test checks less than the pill's — it checks band and hidden, the two things a dot carries.
  - `[false]` `[reject]` (blind) StatusDot has no className — no caller needs one; the bars place it with their own flex row.
  - `[low]` `[reject]` (blind) Nothing enforces «className carries only layout» — documented in the component, the same contract as ChromeLine; a guard adds complexity for no current caller.
  - `[low]` `[reject]` (blind) StatusBand is derived from the wellbeing score's type — both views use the same generated `"good" | "warn" | "bad"` union and tsc checks the ending's call.
  - `[low]` `[patch]` (blind) Comment says «tracks» for `.fill` — reworded to «fills».
  - `[false]` `[reject]` (blind) EndingScreen and WellbeingTile tests check the pill's insides — they check what the screen renders, which the spec requires to stay unchanged.
  - `[false]` `[reject]` (blind) YearEndScreen's `data-band` not checked — those are the year end's change rows, not a pill or dot user; not touched by this change.
  - `[low]` `[patch]` (blind) `// width.` alone on a line — header paragraph rewrapped.
  - `[low]` `[patch]` (verification-gap) The bars' dots are not pinned — the bars test now asserts one hidden dot per bar with its band (warn, good, bad).
  - `[low]` `[defer]` (verification-gap) No computed-style check of the pill on either screen — pre-existing; deferred in frontmatter.
  - `[false]` `[reject]` (intent) Point 1 under the wider reading (the phone's back-link pattern plus a draft text) — the caller's rules say not to build it when a new player text or UX choice is needed; the draft is in Design Notes. The intent layer's other notes (point 4's client surface: `disclosures.test.ts` already shows the view's `seen` hides the note; process steps) are descriptive and covered.

## Auto Run Result

- **Change:** the wellbeing status pill and its dot are one shared component, `frontend/src/shared/ui/StatusPill/` (`StatusPill`, `StatusDot`), used by the hub's wellbeing tile (score pill and bar dots) and the ending's facts card; the copied CSS is gone from both modules. A backend test shows that seen «Forenklet» disclosures survive «Spill på nytt» from a completed life. Point 1 of #383 is left to the group (Design Notes); point 2 was already covered (#461).
- **Files:** `StatusPill.tsx`/`.module.css`/`.test.tsx` (new); `WellbeingTile.tsx`/`.module.css`/`.test.tsx`; `EndingScreen.tsx`/`.module.css`; `backend/tests/test_disclosures.py`; `ARCHITECTURE-SPINE.md` (dated #383 note on AD-21's bullet).
- **Review:** 17 findings; 5 patched (1 medium, 4 low), 1 deferred (low), 11 rejected with reasons above. Follow-up review: false (one medium patched, no high).
- **Verification:** vitest StatusPill + life + year 91/91, plus /hjem 129/129 before the patches; tsc and eslint clean; pytest `test_disclosures.py` + `test_new_life.py` 24 passed on an own Postgres 17 container (removed after); ruff check/format clean.
- **Residual risk:** the pill's look is checked only by eye (deferred item).

## Design Notes

Point 1 left to the group: EXPERIENCE.md says «Spill på nytt» shows the life-goal screen (05) and sends nothing, but it has no back control there, and the only back links in the sources (the phone's «Tilbake til Hjem», «Tilbake til meldingene») belong to other screens. A back control needs a new player text and a UX choice (where it sits, whether «Start et nytt liv» from the menu on an `ended` life gets it too, where focus goes). Draft for the group: a round back link above the h1 on 05, shown only while the page session's `playAgain` is set over a `completed` life, labelled «Tilbake til slutten», which clears `playAgain` (nothing sent) and puts focus on the ending's h1.

## Verification

**Commands:**
- `cd frontend && npx vitest run src/shared/ui/StatusPill src/features/life/WellbeingTile.test.tsx src/features/year/EndingScreen.test.tsx` -- expected: all pass
- `cd frontend && npm run lint && npx tsc --noEmit` -- expected: clean
- `cd backend && uv run pytest tests/test_disclosures.py` (own Postgres) -- expected: all pass
