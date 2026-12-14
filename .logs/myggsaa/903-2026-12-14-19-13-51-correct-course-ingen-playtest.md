# Correct course: ingen playtest før innleveringen

## 2026-12-14 kl. 19:13 — Myggsaa

### Oppgave
Finne ut hvor prosjektet står i BMAD, og hva som er viktigst for at alt i sensorveiledningen er dekket før innleveringen. Deretter kjøre `bmad-correct-course` for #568: gruppa rekker ikke playtesten, så beslutningen skal dokumenteres, og 1.9, 10.3, 10.4 og 10.6 skal avsluttes.

### Plan
- `bmad-help`: lese sprint-status og åpne issues. Stand: 70 av 74 storyer er ferdige. De fire som gjenstår handler alle om playtesten.
- Sjekke repoet mot sensorveiledningen: CI på main, README, filer i roten.
- Correct course i batch-modus. Lese PRD, spine, epics og issuene, og avklare med brukeren:
  - Story 1.9 fullføres som **demomiljø**. #568 antok at ingenting var deployet, men Caddy svarer på Railway (Free-planen, #576).
  - Frysen (10.3 del 2) droppes, og tuningen (#48) beholdes hvis det er tid.
- Plandokument: [sprint-change-proposal-2026-12-14.md](../../.docs/planning-artifacts/sprint-change-proposal-2026-12-14.md).

### Resultat
- **Forslaget** er godkjent og skrevet: `.docs/planning-artifacts/sprint-change-proposal-2026-12-14.md`.
- **PR #578** (`correct-course/ingen-playtest-568`, commit `9db7ee02`), «Correct course: ingen playtest før innleveringen (#568)». Ingen kode er endret. Den oppdaterer:
  - PRD: §0, §4.4, FR-50, NFR-1/2/3/5/9/10/11, §7.1 (ikke målt, og hva som finnes i stedet), OQ-14
  - spinen: AD-7, AD-14 (Railway Free i stedet for Hobby), AD-15
  - SOLUTION-DESIGN §11, og epics (Epic 10, 1.9, 10.3, 10.4 og 10.6, der 10.6 har nye akseptansekriterier)
  - README linje 39, PRODUCT.md, sprint-status (10.3 → `done`) og deferred-work (`seeded_runs._record_month`)
  - Lukker #568 ved merge.
- **Issues:**
  - #181, #218 og #317 er lukket som «not planned», med begrunnelse.
  - #484, #538, #48 og #92 har fått kommentar om hva som gjelder nå.
- **Funn mot sensorveiledningen:** CI er rød på main fordi krise-e2e feiler (#579). README-statusen er fra 01.12 og har ikke noe skjermbilde. `overlevering-2026-12-10.md` ligger ucommittet i roten. Disse ble meldt til brukeren, men er ikke rettet i denne økten.
- **CI på #578:** var i gang da loggen ble skrevet. Compose-jobben vil trolig feile av samme grunn som main (#579).

### Åpne punkter
- Main er rød: krise.spec.ts feiler i alle nettlesere (#579).
- Story 10.6: gruppa velger datoen demomiljøet tas ned (#580).
- Story 1.9: spike-resultatene mot demomiljøet, levert av den som har satt opp deployen (#92, #197).
- Story 10.4 del 2: de manuelle sjekkene mot demomiljøet (#484).
- Tuningen er valgfri (#48).
