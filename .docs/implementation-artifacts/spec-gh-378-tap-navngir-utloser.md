---
title: 'Fiks #378 punkt 2: a loss names the rule 8 trigger behind it'
type: 'bugfix'
created: '2026-12-14'
status: 'done'
baseline_commit: '55dce91b'
route: 'direct'
review_loop_iteration: 0
context: ['.docs/implementation-artifacts/spec-gh-549-kjop-laast-grunn.md']
---

## Intent

**Problem:** On a loss the ending says that the life was lost, but not which rule 8 trigger caused it (FR-41: a trigger true at the end of both month 59 and month 60). The note under the facts named only a trigger first true at month 60 (Story 4.4, T-379), which is never a loss. #378 point 2.

**Approach:** The engine has the triggers behind a loss already (`EndingRecord.loss_triggers`). The ending view's `note` names them first, one sentence each in rule 8's order, from three new ending texts. A trigger first true at month 60 follows, as on any ending. The frontend already shows `note` (`EndingScreen.tsx`), so no frontend change.

Cites: FR-41, SM-3, NFR-8; AD-13, AD-21; UX-DR34; Story 4.4; #378 point 2.

## Boundaries & Constraints

- Texts (NFR-8, approved by the content lead SE 2026-12-14, #583), reserved on #294:
  - T-990 `loss.below_zero`: «Brukskontoen var i minus ved slutten av begge de to siste månedene.»
  - T-991 `loss.missed_minimum`: «Minstebeløpet på kortet var ikke betalt ved slutten av begge de to siste månedene.»
  - T-992 `loss.debt`: «Gjelden var over grensen for hvor mye du kan skylde ved slutten av begge de to siste månedene.»
- The keys are required (`ENDING_TEXT_KEYS`) and copied to `test-v1`.
- Only a loss gets the trigger sentences. A real win, a hollow win and a goal not reached keep the note as before.
- No change to the rules, the record or the API shape: `note` stays `str | None`.

## Verification

- `app/features/year`: 106 passed, with new tests for each trigger, two triggers in order, and a trigger new at 60 beside a loss.
- Root `tests/test_ending.py`, `tests/test_content_loader.py` and the view-fixture test against a fresh Postgres: passed. `ci-ferdig.json` regenerated: its note now reads «Brukskontoen var i minus ved slutten av begge de to siste månedene.»
- `content check --no-runs`: passed.
- Frontend `features/year` and `app/(start)`: 356 passed.

## Triage

- A loss by debt with the current account first below 0 at month 60: the old note «Brukskontoen var i minus da du fylte 20.» would have been dropped if the loss note replaced it. Kept after the loss sentences (found while writing the spec).
- Fresh review (#581): «de to siste månedene» read as the whole two months, but rule 8 looks only at the two month ends (a crisis skipped in month 60 can still end in a loss). The texts now say «ved slutten av begge de to siste månedene». UX-DR34 added; two stale comments fixed. The debt wording keeps T-727's «grensen for hvor mye du kan skylde» (the crisis line), for SE to judge.
- #378 points 3 and 4: closed as accepted by SE, see the comment on #378.
