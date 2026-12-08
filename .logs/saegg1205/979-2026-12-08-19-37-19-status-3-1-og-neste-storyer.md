# Status for Story 3.1 og neste storyer

## 2026-12-08 kl. 19:37 — saegg1205

### Oppgave
Sjekke om CI og reviewen av PR #284 (Story 3.1) var ferdige før merge, hente main etter merge, og få en oversikt over hvor langt storybyggingen har kommet. Sette 3.1 til `done` og anbefale hvilke storyer som bør bygges neste. Statuslinjen i Claude Code (kontekst, 5h og 7d) ble også sjekket.

### Plan
- Lese CI, reviews og kommentarer på #284 med `gh`.
- `git pull` på main etter merge.
- Se på #293 (Story 4.1) før review: mergeable-status og simulert merge med `git merge-tree`.
- Lese `sprint-status.yaml` og story-indeksen, epic-notene og story-hodene i `epics.md` for avhengigheter og slicer.
- Status `done` på egen gren, som for 2.5 og 2.7.

### Resultat
- **Statuslinje:** `~/.claude/statusline.ps1` viste allerede kontekst, 5h og 7d. Testet med eksempeldata, ingen endring.
- **#284:** alle fire CI-sjekkene var grønne på `8004ed9`. Reviewet av Myggsaa (bmad-code-review), deretter en andre review og en review av rettingene, og main er flettet inn. Brukeren merget den etter avtale med Myggsaa (`f769cb1`), og main er pullet.
- **#293 (4.1):** konflikter med main i 21 filer etter #284, blant annet `kernel.py`, `view.py`, `ledger.py`, `openapi.json` og `schema.d.ts`, og CI har ikke kjørt. Brukeren utsatte reviewen.
- **Status 3.1:** satt til `done` i `sprint-status.yaml` og i specen for 3.1, på grenen `story/3.1-status-done` (`d59dad6`).
- **Storystatus:** 21 av 74 storyer er ferdige (Epic 1 9/10, Epic 2 10/10, 3.1 og 8.1). 1.9 står i `review`, og 4.1 er i PR #293.
- **Anbefaling for neste storyer:**
  - Bygg 3.2 (BSU), 9.1 («Hvorfor?») og 5.1 (meldinger på mobilen) samtidig, siden de ligger i hver sin slice. Ta 8.11 når noen blir ledig.
  - 3.3–3.6 bør bygges etter hverandre, fordi de deler `money`.
  - 4.2–4.6 venter på 4.1, Epic 6 og 7 venter på 5.3, og 10.1 venter på 4.4.
  - 8.6–8.10 kommer sist som storyer, men skrivingen av hendelser bør starte nå, ved siden av, så snart #249 er avgjort. Biblioteket har 10 av minst 40 hendelser.

### Åpne punkter
- Review av #293 (Story 4.1) når brukeren vil. Myggsaa må løse konfliktene med main først, før CI kan kjøre (#293).
- Gruppa må avgjøre innholdsansvarlig, omfang, priser og mekanismer før hendelsene skrives (#249).
- Gi hver story sin egen rekke med tekst-ID-er før flere bygges samtidig (#294).
