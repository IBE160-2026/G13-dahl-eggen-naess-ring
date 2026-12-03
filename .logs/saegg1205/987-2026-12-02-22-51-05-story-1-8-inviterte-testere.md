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

## 2026-12-03 kl. 22:11 — saegg1205

### Oppgave
Gjøre PR #191 klar, slik at review fra en annen deltaker blir det eneste som gjenstår. Natt til i dag ble 1.5, 1.6, 1.7, 1.10 og 2.2 merget inn i `main`. Det ga konflikter i 14 filer, og CI hadde aldri kjørt.

### Plan
- Sikkerhetskopi av grenen i `backup/story-1.8-pre-merge`, deretter merge av `origin/main` uten commit.
- Løse konfliktene, gi migreringen nytt nummer, lage de genererte filene på nytt og kjøre alle sjekkene.
- Vise løsningen før commit og push, og følge CI til den var grønn.

### Resultat
- **Merge-commit `2508a83`, pushet til `story/1.8-inviterte-testere`.**
- **Migreringen** heter nå `0005_playtest` og bygger videre på `0004_game`. PR-en lukker #192 ved merge.
- **Kjernen:** sign-up-vaktene og CLI-kommandoene er flyttet inn i kjernen fra 2.2 og 1.7 (`_slice_owner()` og `order_lines()`), og `kernel_order.txt` er laget på nytt. Grenens `test_kernel_order.py` er fjernet, fordi `tests/test_kernel.py` på `main` dekker det samme.
- **Sletting:** `delete_account` (1.7) sendte alltid `is_test=False`. Nå sender den den ekte verdien fra `users.is_test`, med en ny test i `test_delete_account.py`.
- **Tester:** testene for lukket påmelding bruker fixturene fra `main` og bygger kjernen med `KernelBuilder`.
- **Verifisert lokalt:** pytest (656 passerte), ruff, format og lint-imports, alle frontend-sjekkene, Vitest (236) og `lint:selftest` (23).
- **CI på `2508a83`:** Backend, Frontend og Compose smoke test (med Playwright) passerte. WebKit-feilene fra i går var bare på Windows.
- **PR #191:** beskrivelsen er oppdatert, og alle tre punktene i sjekklista er krysset av. Den kan merges uten konflikter, og venter bare på review.

- **Manuell sjekk (#193):**
  - Den lokale databasen hadde kjørt grenens gamle `0003`, så backenden stoppet på `0005`. Rettet uten å røre brukerne: fjernet `tester_codes` og `users.is_test`, satte versjonen til `0002` og migrerte på nytt. Dette gjaldt bare den lokale maskinen.
  - Med `PLAYTEST_RECORDS=true` ble lista lastet med `load-codes -`. En ny lasting fjernet én adresse, som da hadde bruker men ikke sto på lista.
  - Sjekket i Chromium (Playwright 1.65.1, kjørt av Claude fordi Chrome-utvidelsen ikke var koblet til). Alle tre radene er OK: tekst på e-postfeltet med fokus, ingen lenker og ingen ny bruker. Samme tekst for adressen med bruker, og den inviterte kom til `/hjem`.
  - Commit `manual-checks.md` er pushet. PR #191 har «Closes #193», så issuet lukkes først når PR-en er reviewet og merget.

### Åpne punkter
Ingen. Review av PR #191 fra en annen i gruppa gjenstår, og #192 og #193 lukkes ved merge.
