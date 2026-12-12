# Fiks: innholdssjekk-frø (#455, #440)

## 2026-12-12 kl. 14:39 — sarahnaess

### Oppgave
Pakke F, før innholdsfiksen: gi hvert seedet løp i innholdssjekken sitt eget frø, så månedens trekk ikke lander likt i alle løp (#455), og rapporter careless 21c også med katalogens beste gratisaktiviteter, slik `set_wellbeing` gjør for 17bs grenseløp (#440). Kjørt med `bmad-build-auto`, uten å stoppe for spørsmål.

### Plan
- Spec: [spec-fiks-innholdssjekk-fro.md](../../.docs/implementation-artifacts/spec-fiks-innholdssjekk-fro.md).
- Frøet søkes fra et startpunkt avledet av løpets navn (SHA-256) til pengegaven er `pengegave_min`, så regneeksempel 20s 10 000 kr holder. Mål 1 og mål 3 deler frø, parene beholder sine faste frø.
- 21c som satt tilstand (`RUN_21C_SET`) i `set_results`, og de tre fyllene på 21c-REPORT-linja.
- Innholdssjekken før og etter, fire review-lag, patcher.

### Resultat
- Commit `5d01b6b7` på `fiks/innholdssjekk-fro`: `backend/app/seeded_runs.py` (`run_seed_from`, `gift_seed` erstatter `reference_seed`, `catalogue(seeds)`, `RUN_21C_SET`), `backend/tests/test_seeded_runs.py`, `backend/tests/test_upcoming.py` (ny API; et ekstra løp på det gamle frøet 20 261 283 holder familielånsjekken), epics 8.11 og PRD FR-58 «As built».
- Innholdssjekken på v1 (før → etter): `months_without_event` 14 → 15, `months_without_invitation` 3 → 3, `follow_ups_per_run` 2,17 → 1,88, gratisandel før 18 år 43 % → 55 %. Exit 0, 0 feilede porter, 15 advarsler begge ganger. 21c som satt tilstand: 57/59/53, 68/70/63, 62/64/57 (57 = eksempelet).
- Spredning, 28 løp på v1: E-282 i måned 28 i 23 → 2 løp, ulike hendelser møtt 34 → 61, E-289 møtt 0 → 8.
- Tester: `test_seeded_runs`, `test_content_check`, `test_upcoming`, `app/shared/tests` 948 passed (testdatabase `lifemode_f1`); ruff og lint-imports rene.
- Kommentar med valget og «Valgt i løkka, gruppa kan snu det før frysen» på #455 og #440. PR lages av hovedøkta.

### Åpne punkter
- Careless e har en tom aktiv måned nesten hvert kvartal, med begge frø: innhold eller eligibility, ikke frøet (#488).
