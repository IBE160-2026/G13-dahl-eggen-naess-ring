<!-- Story-PR: tittelen starter med «Story X.Y: …». Andre PR-er: «Område: …» som før, og slett det som ikke passer. -->

## Story

Story X.Y: <tittel fra epics.md>

- Krav: FR-…, NFR-…
- Arkitektur: AD-…
- UX: UX-DR…
- Avhenger av: #…
- Spec: `.docs/implementation-artifacts/<story-key>.md`

## Hva er gjort

<!-- Kort: hva endret seg for spilleren eller for koden. -->

## Avvik fra planen

<!-- «Ingen», eller hva som ble annerledes enn storyen, hvorfor, og hvilket dokument som er oppdatert i samme PR (PRD, spine, UX, epics). -->

## Slik sjekker du

- [ ] CI er grønn
- [ ] Review: funnene og rettelsene fra den automatiske reviewen (`bmad-code-review` eller `bmad-review`) står i PR-en, eller lenke til godkjenning fra en annen i gruppa, eller «live med gruppa <dato>»
- [ ] Endrer PR-en kode (`backend/`, `frontend/`, `content/`, CI eller oppsettet for deploy): `/code-review` med friske øyne er kjørt før merge, av en økt eller agent som ikke bygde endringen, og funnene og rettelsene står i PR-en (spinen, Review, endret 2026-12-11, D4). Slett linja hvis PR-en bare har dokumenter, logger eller sprintstatus
- [ ] Grenen er oppdatert med `main`, og CI er grønn på den siste commiten. Da kan forfatteren merge selv (spinen, Review, endret 2026-12-10, #334)
- [ ] Akseptansekriteriene i storyen er dekket av tester
- [ ] `sprint-status.yaml` er oppdatert
- [ ] Fjerner eller endrer PR-en id-en til et innholdselement (for eksempel en hendelse i `content/library/`)? Skriv da her at spilldataene må tømmes med `python -m app.cli clear-game-data` (kommer i Story 2.2) i alle miljøer med gjennomspillinger på den versjonen (lokalt, og playtesten før frysen; CI starter tomt), og at seed-brukerne seedes på nytt. Slett linja hvis ingen id er fjernet eller endret
