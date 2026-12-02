# Story 1.8: bare inviterte testere kan melde seg på

## 2026-12-02 kl. 22:51 — saegg1205

### Oppgave
Hente siste `main` og ta en ledig story. myggsaa har 2.2 og sarahnaess har 1.5. Sara valgte Story 1.8 (bare inviterte testere kan lage bruker i playtesten). Den ligger mest i en egen slice, så den gir lite flettekonflikt med 1.5, og 1.9 bygger på den.

### Plan
- `git pull` på `main`, og ny gren `story/1.8-inviterte-testere`.
- `bmad-build`:
  - spec: [spec-1-8-let-only-invited-testers-sign-up-in-the-playtest.md](../../.docs/implementation-artifacts/spec-1-8-let-only-invited-testers-sign-up-in-the-playtest.md)
  - review av spec-en, der 14 funn ble lagt inn
  - godkjenning
  - implementering
  - code review med tre reviewere
  - rettelser
- Beslutninger:
  - Testerlista er CSV `email,code`.
  - Spec-en beholdes hel, selv om den er lengre enn anbefalt.

### Resultat
- **Commit `e36a863` på `story/1.8-inviterte-testere`, pushet, PR #191.** Den har 39 filer.
- **Ny slice `playtest`:**
  - `tester_codes` med RLS og en UNIQUE på `code` som sjekkes først ved commit.
  - `sign_up_guard` med `FOR SHARE`.
  - CLI-kommandoene `playtest load-codes <fil|->` og `playtest mark-test <e-post>…`. Begge nekter når bryteren er av, gjør alt eller ingenting, og skriver aldri ut adresser eller koder.
- **Kjernen:**
  - Nye extension points for sign-up-vakter og CLI-kommandoer.
  - `kernel_order.txt` med en generell test.
  - `users.is_test`.
  - E-postfunksjonene flyttet til `shared/api/email.py`.
  - `hide_parameters` på CLI-motoren.
- **Påmelding:** med `PLAYTEST_RECORDS` på får en adresse som ikke står på lista `403 sign_up_closed` på e-postfeltet, før sjekken av om e-posten er i bruk.
- **Migrering:** `0003_playtest`.
- **Arkitektur:** AD-15 og raden for shell hooks i `ARCHITECTURE-SPINE.md` er oppdatert. Bryteren sjekkes når påmeldingen kjører, fordi kjernen bygges uten settings.
- **Verifisert lokalt:**
  - Backend: ruff, format og lint-imports (4 kontrakter holder). pytest: 299 passerte.
  - Frontend: lint, format, stylelint, tsc, `tokens:check`, `api:check`, Vitest (110) og `lint:selftest` (23).
  - Playwright: passerte i Chromium og Firefox. Noen WebKit-tester feilet på Windows, også i filer storyen ikke rører. CI avgjør.
- **Code review:** 23 funn. 11 er rettet og 12 avvist. Begrunnelsene står i spec-ens Review Triage Log.
- **Sprintstatus:** 1.8 er satt til `review`.
- **#182:** 1.8-delen stemmer nå. Kommentar er lagt inn, og issuet står åpent for 1.7.

### Åpne punkter
- Migreringen `0003` kolliderer med Story 1.5. Den som merger sist, gir sin migrering nummer `0004` (#192).
- Den manuelle sjekken av lukket påmelding med `PLAYTEST_RECORDS=true` står i `frontend/e2e/manual-checks.md` og er ikke kjørt (#193).
