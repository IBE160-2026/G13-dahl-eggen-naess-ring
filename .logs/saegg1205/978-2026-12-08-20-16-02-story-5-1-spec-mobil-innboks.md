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

## 2026-12-09 kl. 16:49 — saegg1205

### Oppgave
Sara ba om å kjøre `bmad-build` med den godkjente specen for Story 5.1, og om svar på norsk fra nå av.

### Plan
- `bmad-build` fra steg 3, siden specen var `ready-for-dev`. Spec: [spec-5-1-read-my-messages-on-the-phone.md](../../.docs/implementation-artifacts/spec-5-1-read-my-messages-on-the-phone.md).
- Gjennomføringen:
  1. En underagent bygde etter specen.
  2. Jeg leste diffen og sjekket oppgavene og kanttilfelle-tabellen mot den.
  3. Tre reviewere gikk gjennom koden: blind hunter, edge-case hunter og verification gap.
  4. Funnene ble sortert, og underagenten rettet dem.
  5. Hele verifiseringen ble kjørt på nytt.

### Resultat
- **Commit:** `a8719bbab54d67cf615f32f8873b1af45ec7c0fd` «Story 5.1: mobil med innboks, tråd og varsel» på `story/5.1-mobil-innboks`. 83 filer, ikke pushet.
- **Backend:**
  - Ny slice `features/phone` med `PhoneSection`/`ArrivedMessage` og visningsdelen `PhonePart`. Lagrede meldinger og kopier av hendelser med avsender vises som rader.
  - `Message` er ny innholdstype i `messages/`, med M-001–M-003 i `v1` og `test-v1`.
  - Ny teksttype `phone`: T-120 «Nye i {month}» og T-121 «Tidligere».
  - Innholdssjekken stopper eierform etter `{nickname}` og plassholdere i `sender.text` utenom `{nickname}` og `{month}`.
- **Frontend:**
  - Nye ruter `/mobil` og `/mobil/[id]`, og Mobil-fanen med teller.
  - Mobil-klistremerket på huben.
  - Varselet (toast) under 1100 px og innboksen i høyre rute fra 1100 px, på Hjem og Penger.
  - Hva som er åpnet, og lukket varsel, huskes bare i sidesesjonen.
- **Review:**
  - 14 funn rettet: blant annet at opplesningen ble gjentatt ved måned 60, rund tilbake-knapp på `/mobil`, skjermlesertekst i varselet og radene, og sju manglende tester.
  - Ett punkt utsatt til 5.2 (#309).
  - 10 avvist med begrunnelse i specens Review Triage Log.
- **Sara bestemte:** regelen for `sender.text` er ført inn i PRD-tillegget («Event schema», `sender`-raden) med dato og begrunnelse. Det sikrer kriterium 1 i sensorveiledningen: avvik fra planen skal være forklart.
- **Dokumentasjon:** EXPERIENCE (navigasjon, ≥1100-raden, ordtabellen), `deferred-work.md`, `epic-5-context.md`, specen (`done`) og `sprint-status.yaml` (5.1 `review`, epic-5 `in-progress`).
- **Verifisering etter rettelsene:**
  - Backend: 1423 tester består, og ruff, lint-imports og innholdssjekken er rene.
  - Frontend: 556 Vitest-tester består, og lint, format, stylelint, typecheck, tokens og api-sjekken er rene.
  - E2e: 198 av 198 består mot ombygd stack, med `--workers=3`.
- **Nummerkollisjon, løst:** #307 (Story 3.2) brukte først T-109–T-124, som overlappet med T-120 og T-121 i 5.1 (#308). Sarah flyttet 3.2 sine tekster til T-150–T-154 (commit 45a22cf), fordi 5.1 hadde reservert T-120–T-139 på #294 først. Sjekket 2026-12-09: ingen andre pushede grener bruker numre i rekka, så 5.1 beholder T-120 og T-121.
- **Flettet inn `main` to ganger**, med sikkerhetskopi utenfor repoet først. Begge sider er beholdt i alle konfliktene:
  - `95d6af4`: Story 4.1, 4.2 og 10.1 (13 filer). Mobil-fanen har teller også på Året. Opplesningen på huben tar med både «Ferdig for nå»-linja og den nye meldingen.
  - `5245268`: Story 4.3, 10.2 og herding 5 (10 filer). Gjensynet er en fullskjermsport, så `/mobil` sender spilleren til `/hjem` mens det vises, og nye meldinger leses opp først når gjensynet lukkes. To nye tester dekker dette.
- **Verifisering av `5245268`:**
  - Frontend: 639 Vitest-tester består, og lint, format, stylelint, typecheck, tokens og api-sjekken er rene.
  - Backend: 1562 av 1563 tester består på Windows. Den ene er eksporttesten fra Story 10.2, som krever filrettigheten `0600` (#340). Hele testfila består i en Linux-container (18 av 18).
  - E2e: 210 av 210 består mot ombygd stack i Chromium, Firefox og WebKit.
- Sara godkjente push av grenen og PR mot `main`.

### Åpne punkter
- Story 5.2 må sikre at lagrede meldinger har alle tallene teksten bruker, og avklare hva som skjer ved versjonsavvik (#309).
- Gruppa bør godkjenne utkast-tekstene for mobilen (#310).
- `test_playtest_export` feiler på Windows, fordi filrettigheten `0600` ikke finnes der (#340).
