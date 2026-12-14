# Kodetiltak før frysen (C1, F6, H3, C4)

## 2026-12-14 kl. 12:17 — sarahnaess

### Oppgave
Fortsette på de siste storyene etter Magnus. Story 10.3 del 1 (frys-sjekkene) var merget, og del 2 (selve frysen) gjenstår. Brukeren valgte å gjøre kodetiltakene fra retroen (#529) som skal inn før frysen først, hvert i sin egen «Fiks:»-PR.

### Plan
- Sjekket status: 10.3 og 10.4 står som in-progress, 10.6 som backlog. `content check` på v1 er grønn, og rettelsen for krisemånedene (#488) er alt merget.
- Tok de fire kodetiltakene fra #529 med `bmad-build` (oneshot): C1, F6, H3, C4. Hvert fikk egen gren og spec, Blind Hunter-review, triage, full testkjøring og PR.
- C4 ble bygd i et eget git-worktree (`../g13-c4`, fjernet etterpå) mens H3 var til review.

### Resultat
- **C1, PR #556** (`fiks/c1-regningslinje-moped`, 2c1eb467): regningslinja i måned 37 viser T-980 «Fra nå betaler du mobilen selv. Med moped trenger du ikke månedskort.» når hovedboka ikke har trukket månedskortet. Teksten ligger i v1 og test-v1. EXPERIENCE og `deferred-work.md` har fått `resolved`. Backend ga 4122 bestått.
- **F6, PR #557** (`fiks/f6-vakt-laast-grunn`, b4239113): `/jobb` låser «Til planen» med planens egen grunn (låsen for oppstart eller ferdig liv, eller «For mange timer»). Fulle kvelder låser ikke, siden det er i planen man fjerner en aktivitet. `JobShiftView.locked_reason` er nytt, og openapi, schema.d.ts og visningsfiksturer er laget på nytt. Fiksturene ble dumpet fra en egen database som ble slettet etterpå, så ingen lokale spilldata ble tømt. DESIGN, EXPERIENCE, spec 6.7 og epics er oppdatert. Backend ga 4121 bestått, frontend 1119 bestått.
- **H3, PR #559** (`fiks/h3-sluttips-engangsbelop`, 9879197d): utkast til `ending_text` på 22 alternativer i 18 Epic 8-hendelser (engangslønn, salg og engangskostnader). Det nye vernet `test_an_events_one_off_pay_has_its_own_ending_tip` fant E-394. Content check er grønn uten WARN for v1, og backend ga 4121 bestått.
- **C4, PR #558** (`fiks/c4-moped-utgift-test`, 70e1fe76): `backend/tests/test_moped_expenses.py` bruker hele kjernen på v1 med ekte mopedlapp, kjøp og salg. U-002 til U-005 trekkes med riktig pris, og en moped solgt før måneden gir U-001 med lagret trekning. 5 bestått.
- `sprint-status.yaml`: C1, F6, H3 og C4 står som done, hver i sin PR.
- Reviewfunnene og hva som ble gjort med dem står i triageloggen i hver spec (`spec-fiks-c1-…`, `spec-fiks-f6-…`, `spec-fiks-h3-…`, `spec-fiks-c4-…`).

### Åpne punkter
- Godkjenn utkastene T-980 og slutttipsene i H3 før frysen (#560).
- Vakt for salg og store engangskjøp uten `ending_text` (#561).
- Story 10.3 del 2 (selve frysen) og gruppebeslutningene som skal tas før den (F4, J2, H1, J5, C2 og tekstgodkjenningene) står i #529.
