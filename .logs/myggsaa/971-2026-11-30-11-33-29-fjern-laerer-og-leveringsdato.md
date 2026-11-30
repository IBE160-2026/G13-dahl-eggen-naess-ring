# Fjern lærervurdering og leveringsdato

## 2026-11-30 kl. 11:33 — Myggsaa

### Oppgave
Gruppa vil fjerne to åpne punkter: lærervurderingen av quizen (#108) og leveringsdatoen (#73, OQ-13). Issuene skal lukkes, og dokumentene skal ikke lenger omtale dem som åpne.

### Plan
- Fant alle steder som omtaler #108, #73 og OQ-13 som åpne, utenom historikk og reviews.
- Endringene kolliderte med PR #156 (samme tabeller i epics og `.memlog.md`), så grenen `docs/fjern-108-73` er bygd oppå `docs/mopedreparasjoner-43`, og konfliktene er løst.
- Bygger på [mopedreparasjoner](972-2026-11-30-11-28-03-mopedreparasjoner.md).

### Resultat
Commit `2f70c34`, PR #157 (base `docs/mopedreparasjoner-43`):
- PRD §7.1: quizen bruker gruppas egne spørsmål. Lærervurderingen er valgt bort 2026-11-30.
- PRD §8: OQ-13 er fjernet. §4.4 og §7 viser ikke lenger til OQ-13, og det gjør heller ikke tillegget.
- `epics.md`: «Blocked by: #108» er fjernet fra Story 10.1. #108 og #73 er flyttet fra «Still open» til avgjort.
- `playtest/quiz-for-teacher-review.md` har status `not-sent`.
- Beslutningen er logget i PRD-ens `.memlog.md`.
- #108 og #73 er lukket med kommentar, fordi `Closes` i en PR mot en annen gren enn main ikke lukker issues.

### Åpne punkter
Ingen nye. PR-ene må merges i rekkefølgen #155, #156 og #157.
