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
- [ ] Har specen `followup_review_recommended: true`? Da er oppfølgingsreviewen kjørt og lenket her før merge. Lar den et høyt funn stå åpent, har en i gruppa godtatt den risikoen her (spinen, Review, endret 2026-12-14, C5). Slett linja hvis flagget mangler eller er `false`, eller PR-en ikke har noen spec
- [ ] Kom det en commit etter den siste reviewen (en rettelse, eller en merge av `main` med løste konflikter)? Da sier PR-en hvilken commit den siste reviewen dekket (`reviewet på <sha>`), diffen derfra til head har fått en egen kort review før merge, og funnene står i PR-en. Gjelder også PR-er med bare dokumenter (spinen, Review, endret 2026-12-14, H6). Slett linja hvis ingen commit kom etter reviewen
- [ ] Endrer PR-en `content/`, portene (`backend/app/shared/content/check_runner.py`, `backend/app/seeded_runs.py`) eller innholdsskjemaet (`backend/app/shared/engine/content_model.py`): fra `backend/` viser `uv run python -m app.cli content check` ingen WARN for v1 på portene storyen eller issuen nevner, eller på noen v1-port når ingen er nevnt, i tillegg til ingen feil. Gjelder til innholdsfrysen (spinen, Review, endret 2026-12-14, H5). Slett linja hvis PR-en ikke endrer noen av dem, eller etter frysen
- [ ] Grenen er oppdatert med `main`, og CI er grønn på den siste commiten. Da kan forfatteren merge selv (spinen, Review, endret 2026-12-10, #334)
- [ ] Akseptansekriteriene i storyen er dekket av tester
- [ ] `sprint-status.yaml` er oppdatert, eller endringen kommer i byggeløkkas samlede status-PR (README «Slik jobber vi», #335)
- [ ] Passer lagrede spilldata ikke lenger til koden? Det gjelder når PR-en fjerner eller endrer id-en til et innholdselement (for eksempel en hendelse i `content/library/`), flytter om på eller fjerner valg, endrer hva en effekt gjør, eller gir tilstanden en ny form som ingen oppgraderingssteg (AD-5) tar seg av (et felt i en seksjon får ny type eller betydning, eller fjernes). Skriv da her at spilldataene må tømmes med `python -m app.cli clear-game-data` i alle miljøer med gjennomspillinger på den versjonen (lokalt, og playtesten før frysen; CI starter tomt), og at seed-brukerne seedes på nytt. Slett linja hvis ingenting av dette er endret
