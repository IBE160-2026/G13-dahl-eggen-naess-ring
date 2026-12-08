# Story 5.1: spec for mobilens innboks

## 2026-12-08 kl. 20:16 — saegg1205

### Oppgave
Sara ville starte på neste story og ba om en anbefaling. Vi valgte Story 5.1 (les meldingene på mobilen) og kjørte `bmad-build` fram til en godkjent spec. Selve bygget skal skje i en ny økt.

### Plan
- Valgte 5.1 framfor 3.2 og 9.1. Grunnene:
  - 5.1 → 5.3 åpner for Epic 6 og 7.
  - `phone` kolliderer ikke med Myggsaas åpne PR-er, #293 (4.1) og #295 (10.1).
  - 3.2 får et desembersteg i samme område som #293 og bør vente på den.
- Laget grenen `story/5.1-mobil-innboks` fra main (`e8e3f9096cc926d02323d9cbebbb7a2901b0f45a`).
- `bmad-build`, med underagenter godkjent for denne kjøringen:
  1. Sammendrag av Epic 5 (`epic-5-context.md`).
  2. Kartlegging av koden.
  3. Spec.
  4. Review av specen.
  5. Funnene rettet.
- Spec: [spec-5-1-read-my-messages-on-the-phone.md](../../.docs/implementation-artifacts/spec-5-1-read-my-messages-on-the-phone.md).

### Resultat
- Ny fil: `.docs/implementation-artifacts/epic-5-context.md`.
- Ny fil: `.docs/implementation-artifacts/spec-5-1-read-my-messages-on-the-phone.md`, med status `ready-for-dev`.
- Sara bestemte:
  - **Høyre rute fra 1100 px (1a):** ruten viser innboksen på Hjem og Penger, og en rad åpner `/mobil/[id]` i midten. Mønsteret der områdene åpnes inni ruten blir utsatt, slik banken ble i 3.1 (#280).
  - **Én spec og én PR:** tekstsjekken for kallenavn i eieform blir med.
- Andre beslutninger i specen:
  - Ingen ny måte for meldinger å komme inn på. Det kommer i 5.2.
  - Testene legger meldinger rett i tilstanden.
  - I vanlig spill vises bare kopier av hendelser som har en avsender.
  - Tekst-ID-ene er T-120–T-139.
- Review av specen: alle 11 funn tatt inn. De to alvorlige var:
  - Klistremerket lå i kjernen, i strid med `shared-no-slices`. Nå bygges det i `Hub.tsx`.
  - Skjermleserbeskjeden ville overskrevet `FocusManager`s. Nå sendes den som `message`.
- Ingenting er committet. Spec og sammendrag skal committes sammen med koden på grenen.

### Åpne punkter
- T-120–T-139 er reservert for 5.1. Dette er ikke skrevet på #294 ennå. (#294)
