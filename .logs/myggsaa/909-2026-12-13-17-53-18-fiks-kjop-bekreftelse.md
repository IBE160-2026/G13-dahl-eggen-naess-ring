# Fiks: bekreftelsesark før kjøp (#382) og faner på fullført visning (#378)

## 2026-12-13 kl. 17:53 — Myggsaa

### Oppgave
Fikspakke C fra triagen: store kjøp skal få et bekreftelsesark før de går gjennom (#382, retro E2 og Epic 8-retroens R4), og knappen skal si hva som kjøpes. I tillegg punkt 3 i #378: en fullført visning uten `year.ending` viste faner som alle sendte spilleren tilbake til /hjem.

### Plan
- `bmad-build` med spec `.docs/implementation-artifacts/spec-fiks-kjop-bekreftelse.md` (regel, kodekart, review-logg).
- Regel: hver rad i «Kan kjøpes eller selges» som koster penger, spør én gang. Ingen beløpsgrense (billigste betalte rad er 11 645 kr), og ingen ny tuning-figur.
- Motoren sender arket (`confirm`, AD-13), og frontend følger mønsteret fra salgsarket for mopeden.
- Tekst-ID-er T-970–T-979 reservert på #294.

### Resultat
- Commit 92fde1b7 på `fiks/kjop-bekreftelse-382`.
- Backend: `PurchaseConfirmView` og `purchase_confirm` i `shared/engine/open_options.py`. `OptionView.confirm` og `MopedOfferView.confirm` settes bare når raden kan kjøpes nå og koster penger. Mopedradene har egne knappetekster.
- Innhold: utkastene T-970–T-977 i v1 og test-v1, nye plassholdere `current` og `savings`, og nye knappetekster for opplevelsen, mopedlappen og billappen.
- Frontend:
  - `OptionCard` har arket: «Avbryt» først, kjøpet etterpå. Arket er låst mens kjøpet lagres, og viser «Prøver fortsatt …» med «Prøv igjen».
  - Fokus flyttes ikke når spilleren har lukket arket uten nett og gått videre.
  - Banken viser bare én «Prøv igjen».
  - `HjemStatus` har ingen faner på et fullført liv.
- Dokumenter: EXPERIENCE «Open options» og raden for fullført liv, DESIGN «Option row», spinen (åpne valg) og en #382-note i PRD-en.
- `openapi.json` og `schema.d.ts` er laget på nytt.
- Tester:
  - Backend: phone/belongings-visningstester, `tests/test_moped*.py` og 10 innholds- og valgfiler. 410 tester passerte. Én test feiler lokalt fordi den trenger `DATABASE_URL`.
  - Innholdssjekken passerte.
  - Frontend: 266 Vitest-tester grønne. eslint, prettier og tsc er rene.
- Review: tre lag (Blind Hunter, Edge Case Hunter og Verification Gap), med triage i spec-en. De fleste funnene er rettet.
- PR #535. Hadde konflikt med main og fikk ingen CI. origin/main er flettet inn (989c9208): `deferred-work.md` og `test-v1/manifest.yaml` beholder begge sider. `openapi.json` og `schema.d.ts` er laget på nytt, og `api:check` er OK. Innholdssjekken passerte, og 134 backend-tester og 266 Vitest-tester er grønne. CI er grønn: Backend, Frontend, Compose smoke og Railway IaC. Ikke merget; det gjør hovedøkta.

### Åpne punkter
- Ingen «Prøv igjen» på /mobil når kjøpsarket er lukket uten nett mens kjøpet prøver (#533).
- Ingen e2e kjøper gjennom arket, fordi test-v1 mangler valg og moped (#534).
