# Review av PR #274 (Story 2.9, seed-testspillere)

## 2026-12-07 kl. 18:47 — saegg1205

### Oppgave
Review av PR #274 fra sarahnaess. Den gjelder Story 2.9: testspillere som seedes gjennom pipelinen, og Vitest-fixturer som dumpes fra motoren. Brukeren ville ha en gjennomgang og en maskinell review, med godkjenning av valg underveis.

### Plan
- **bmad-walkthrough:** orientering, gjennomgang langs seks tema, fem risikopunkter som ble avklart ett for ett, og manuell test.
- **bmad-review:** tre linser (adversarial, edge-case-hunter og verification-gap) på diffen `37aba2b..2d7419e`. Diffen var uten `library/test-v1`, de dumpede JSON-filene og `.logs/`. Funnene fra forfatterens egen triage (20 rader i spec-en) var holdt utenfor.
- **Posting:** funnene ble triagert i tre grupper (krav, forslag og avvist), godkjent av brukeren og postet som én review.

### Resultat
- **Lokal gren:** `review/pr-274-seed-testspillere` ble laget fra PR-hodet `2d7419e`, uten commits. Compose-stacken er bygd fra den.
- **Risikopunktene:**
  - Start-overstyringen: OK.
  - Vernet med `APP_ENV`: OK, med et spørsmål om `DATABASE_URL`.
  - Rekkefølgen mot #275: et verifisert funn, se under.
  - Halvt spilte testspillere: et forslag om `seed --fresh`.
  - Fixturer justert for hånd (`stage()` og januar-resultat i april): OK.
- **Verifisert konflikt med #275:**
  - `content check` fra #275 på innholdet fra begge PR-ene gir `ERROR library/test-v1/texts: kind 'hub' has no text with the key 'summary_first'`. Da starter ikke backend etter at begge er merget.
  - `git merge-tree`: #274 med #275 gir konflikt i `envelopes.ts`. #274 med #270 gir konflikt i `kernel.py`, `life/contrib.py`, `envelopes.ts` og `sprint-status.yaml`.
  - `main` er ikke beskyttet, og CI krever ikke at grenen er à jour.
  - Brukeren valgte at #274 merges først, og at brukeren selv synker #275 etterpå.
- **Manuell test** på lokal compose:
  - `seed` laget alle 12 brukerne og traff alle mål.
  - `midt-i-livet` står i måned 30, 17 år, «Hjem, juni».
  - `hendelse-venter` har en hendelse som venter i april.
  - `ci-hendelse` har «Mangler 2 500 kr» på det låste valget.
  - Når `seed` ble kjørt på nytt, kom det bare «exists».
  - Testen med tom database (`down -v`) ble valgt bort. CI-jobben «Compose smoke test» dekker den, og der ble backend klar på 16 sekunder.
  - `library/test-v1` er identisk med `v1`, bortsett fra manifestet.
- **Maskinell review:** 20 funn, som ble 15 ulike saker.
  - **Krav i reviewen:**
    - sensorbrukerne er ikke dekket av noen test som kan feile;
    - `dump-view-fixtures` sletter alle `.json` i `--output`, og sletter før den skriver;
    - `test_seed.py:346` krever at v1 er ufrosset, og blir rød i Story 10.3;
    - `epic-2-context.md` motsier PR-en (frozen `test-v1`, seed fra `secrets`);
    - `plan_version` fylles bare på `continue`.
  - **Forslag:** seks stykker (exit-koden, sjekk av seeden i compose-jobben, det låste valget som mål, sensorområder som ikke kan feile, `sh -c` i README og kallenavnet i dumpen).
  - **Avvist:** fire stykker (tid ved oppstart, gammel fane etter ny seed, fixtur-tautologi, inaktivitetsjobben og brudd i forbindelsen).
- **Review postet** som «Request changes»: https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring/pull/274#pullrequestreview-6226578922
- **Synken av #275 er forberedt lokalt** på `story/2.6-januartekst-synk`. Grenen er laget fra #275, med grenen til #274 merget inn. Den er ikke pushet.
  - `35eb655`: merge, med konflikten i `envelopes.ts` løst mot de dumpede visningene. `FIRST_SUMMARY` og `QUIET_SUMMARY` er beholdt som faste tekster.
  - `77d6b90`: T-034 er kopiert til `library/test-v1`, og visningene er dumpet på nytt i en engangsdatabase. Bare januar-setningen i `ci-start`, `ci-gave` og `ci-resultat` endret seg. Setningen ligger også i oppsettvisningene, men huben vises ikke under oppsettet (`HjemStatus.tsx`).
  - Tester: backend 1142 passed (uten p90-testen), ruff rent, `content check` uten feil og med 8 advarsler. Frontend lint, typecheck og format rene, Vitest 434 passed.
- **Kommentar på #274:** `dump-view-fixtures` skriver CRLF på Windows (`cli.py:559`), og `newline="\n"` foreslås: https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring/pull/274#issuecomment-7491421519
- **#275 synket med main** etter at #270 (Story 2.7) ble merget, i `76ff6ca` på `story/2.6-januartekst`, som er pushet.
  - #270 brukte T-034 til «Stress {points}», så januarteksten har fått **T-054**.
  - Konfliktene i `content_model.py` (hub og wellbeing), `test_content_loader.py` (T-001–T-054) og `HjemStatus.test.tsx` (FIRST_SUMMARY og (i)-knappen) er løst. Spec 2.6 nevner den nye ID-en.
  - Tester: backend 1202 passed, `content check` uten feil, ruff rent, frontend rent og Vitest 442 passed.
  - PR-teksten til #275 er oppdatert, og det er lagt en kommentar i #281.
  - Synk-grenen har fortsatt T-034 i `test-v1`, og den må byttes til T-054.
- **Rettelsene i #274 er gjort av revieweren** etter avtale med forfatteren, på `story/2.9-review-rettelser`, og pushet rett til `story/2.9-seed-testspillere` (`2d7419e..63807a1`):
  - `4dcc7a8`: synk med main etter #270 (#272). `test-v1` har fått T-034–T-053 og `lists.yaml`, visningene er dumpet på nytt, og `WELLBEING_LATE` overstyrer tallene på trivselen fra `ci-ferdig`.
  - `323345a`: `dump-view-fixtures` skriver først, sletter bare `ci-*.json`, skriver LF og bruker scenarioets kallenavn.
  - `821a147`: `plan_version` fylles på alle handlinger som har feltet.
  - `35103cb`: sensorregelen testes på `test-v1` med nyeste bibliotek fryst (sjekket med mutasjon), testene tåler frysingen, og exit-kode 1 er testet.
  - `63807a1`: `epic-2-context.md`, README og spec 2.9 (rad 21–30).
  - Tester: backend 1240 passed, Vitest 442 passed, og alle lint- og formatsjekker rene.
  - Kommentar på PR-en: https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring/pull/274#issuecomment-7493122007
  - #274 kan merges. #272 er lukket.
- **#274 er godkjent** ([Approve](https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring/pull/274#pullrequestreview-6228066977)), og «Changes requested» er erstattet. Sarahnaess har godtatt rettelsene over Teams uten å se over dem på nytt. saegg1205 tok over PR-en og merget den (`3c03f33`). CI og review er krysset av i PR-teksten. Story 2.9 er satt til `done` i `sprint-status.yaml`.
- Den lokale synk-grenen `story/2.6-januartekst-synk` er foreldet, fordi #275 har fått T-054 og #274 er endret. Synken (#281) gjøres rett på #275 etter merge.
- **#275 er synket med main etter #274** (`9e86d12`): T-054 ligger i `library/test-v1`, og visningene er dumpet på nytt. Bare januarsetningen endret seg (`ci-start`, `ci-gave`, `ci-resultat`), og `envelopes.ts` bruker mains dumpede visninger. Tester: backend 1241 passed, Vitest 442 passed, og alle lint- og formatsjekker rene. PR-teksten er oppdatert med `Closes #281`.
- **Januarteksten i #275 heter nå T-078** (`4491073`). Story 3.1 (#284) bruker T-054–T-077 til banken, så de to PR-ene ville kollidert på T-054. Endret i `v1` og `test-v1` og i spec 2.6. PR-teksten er oppdatert. Innholdssjekken er grønn, og testene for innlasting, seed, måned og API består.
- Funnet i #284 (Story 3.1): main gir konflikter i fem filer (`sprint-status.yaml`, `deferred-work.md`, `kernel.py`, `kernel_order.txt` og `envelopes.ts`). I tillegg ligger de 24 nye tekstene bare i `v1`, og de må også inn i `library/test-v1` når grenen synkes, ellers feiler innholdssjekken.

### Åpne punkter
- #275 trenger review fra en annen i gruppa. #281 lukkes når den merges. (#281)
- Beslutning til gruppa: slå på «Require branches to be up to date before merging» for `main`. Det krever en admin. (#282)
- #284 (Story 3.1) må synkes med main. Tekstene T-054–T-077 må kopieres til `library/test-v1`, og visningene må dumpes på nytt. Grenen er sarahnaess sin, og hun har fått en kommentar på PR-en. (#284)
