# Story 10.4 del 1: NFR-7-tabellen og skjemaet for de manuelle sjekkene

## 2026-12-12 kl. 14:37 — sarahnaess

### Oppgave
Bygge repo-delen (del 1) av Story 10.4 med `bmad-build-auto`, som Pakke F: sammenligne NFR-7s liste med testene og skrive de som mangler, lage skjemaet for de manuelle sjekkene (NFR-1, NFR-2, NFR-9, NFR-10 og øktsjekken), skrive delingen inn i epics.md og sette 10.4 `in-progress`. Ingen PR; hovedøkta lager den.

### Plan
- Fire parallelle søk kartla hvert NFR-7-tilfelle mot testene; hvert testnavn er sjekket mot koden.
- Manglende tester skrevet som tillegg; ingenting i kernel, credit, explain, year, cli, seeds eller innholdet er rørt.
- Spec: `.docs/implementation-artifacts/spec-10-4-check-devices-accessibility-and-speed-by-hand-before-the-playtest.md`.
- Review med fire lag (blind, kanttilfeller, verifikasjonshull, intensjon): 34 funn, 24 rettet, 2 utsatt, 8 avvist.

### Resultat
- `frontend/e2e/nfr-7-coverage.md` (ny): 76 rader, én per tilfelle, med test og nivå (API eller motor). Egen fil ved siden av manual-checks.md fordi den er et levende kart som endres med testene, mens skjemaet fylles ut for hånd.
- Nye tester: `backend/tests/game_api/test_nfr7_cases.py` (valg og planendring for en annen måned, planendring etter fortsett, handling på et erstattet liv, logglinjer uten e-post og passord), `test_plan.py::test_an_activity_before_its_age_is_refused`, `test_shifts.py::test_a_shift_offered_this_month_is_refused_with_no_job`.
- `frontend/e2e/manual-checks.md`: seksjon «Story 10.4», A-G, med kolonner for resultat, hvem, dato og enhet, og fremgangsmåte for struping, telefon og servertid.
- epics.md: delingen og hvordan skjemaet leser fire kriterier. sprint-status: 10.4 `in-progress`.
- Tester: de nye og filene rundt, 63 passert (egen testdatabase); ruff, lint-imports og prettier rene. Hele suiten og Playwright ble ikke kjørt lokalt.
- Commit 49d36bc4 på `story/10.4-manuelle-sjekker`.

### Åpne punkter
- Del 2: kjør skjemaet for hånd etter frysen, og sett 10.4 `done` i PR-en med resultatene (#484).
- Logg handlingstypen i access-linja, så NFR-9 kan måles på ekte trafikk (#485).
- CI-sjekk av at testnavnene i nfr-7-coverage.md finnes (#486).
