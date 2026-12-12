# fiks-ustabile-tester

## 2026-12-12 kl. 19:20 — Myggsaa

### Oppgave
Gjøre to ustabile tester stabile:
- #492: `LoanPanel.test.tsx` og `PaymentPlanPanel.test.tsx` i `frontend/src/features/credit/` feilet i CI etter 3 s, med «expected vi.fn() to be called at least once» og `toHaveFocus`.
- #507: `frontend/e2e/nedbetalingsplan.spec.ts` linje 203 feilet én av fem ganger i WebKit.

Finn årsaken og rett den, uten lengre ventetid som fiks.

### Plan
- Kjørt med `bmad-build-auto` i worktreet `fiks-ustabile` på grenen `fiks/ustabile-tester`.
- Spec: [spec-fiks-ustabile-tester.md](../../.docs/implementation-artifacts/spec-fiks-ustabile-tester.md), med årsak, valg, reviewlogg og Auto Run Result.

### Resultat
- **#492, årsak:** testene var ikke trege. Når et kredittpanel betaler, flytter det fokus i et `requestAnimationFrame` etter render. Testen var ferdig før det framet kjørte, og `cleanup()` avbryter ikke frames. Framet kjørte derfor i neste test i samme fil, med samme jsdom-vindu. Der fokuserte det neste tests overskrift via id, mellom klikket i `user.type` og første tast. Feltet ble tomt, `parseAmount("")` sa nei, ingenting ble sendt, og ventingen gikk ut etter 3 s. En probe med trege frames ga nøyaktig CI-feilen.
- **#492, fiks:** `src/shared/test/setup.ts` sporer frames og avbryter dem som fortsatt venter når testen slutter, før `cleanup()`. Den nye `setup.test.ts` låser dette.
  - Komponentene er ikke endret. Fallbacken til overskriften er riktig når lånet eller planen er nedbetalt.
  - `asyncUtilTimeout` er ikke endret.
  - Samme lekkasje fantes i FamilyLoanPanel, CardPanel, CardOffer og LoanSheet, og fiksen dekker dem.
- **#507, årsak:** appen har rett. I måned 59 skriver motoren «i 1 måned», men testen ventet «i 1 måneder». 80 stier mot API-et:
  - Planen ble først tilbudt i månedene 39–59, 2 ganger i måned 59.
  - 6 liv nådde måned 60 uten tilbud og feilet med 409 `game_ended`.
  - Ingen race.
- **#507, fiks:** testen bruker motorens ord, og spiller en ny konto og et nytt liv (opptil 3) bare når et liv når måned 60 uten planen. Påstandene om planen er de samme som før.
- **Review i fire lag:** 24 funn.
  - Rettet: 2 middels og 3 lave.
  - Utsatt: 1, der et sendekall blir ferdig etter at testen er slutt.
  - Resten avvist, med grunn i spec-en.
- **Kjørt (alt grønt):**
  - Vitest på credit og setup med `--pool=threads --maxWorkers=16`: 83/83, flere ganger, også ved siden av hele suiten.
  - Hele unit-suiten: 1064/1064, to samtidig.
  - Proben: 80/80 med fiksen, og CI-feilen uten.
  - `npm run typecheck` og `npm run lint`.
  - e2e mot egen stakk (`-p fiksustabile`, port 8187): WebKit `--repeat-each=5` 5/5, Chromium og Firefox 2/2, og ett tvunget ekstra liv i WebKit. Stakken er tatt ned med `down -v`.
- **Commit:** d8d15893 på `fiks/ustabile-tester`. PR lages av hovedøkta.

### Åpne punkter
- Utsatt fra review: en test som slutter mens et mocket sendekall ennå ikke er ferdig, kan be om et frame under neste test.
  - Ingen credit-test gjør dette.
  - Kandidater å sjekke: `MenuActions.test.tsx:1442,1605` og `AvatarScreen.test.tsx:133`.
- Grenen i måned 59 og et tredje liv er bare kjørt i proben mot API-et eller lest i koden. Ingen full e2e-kjøring har landet der av seg selv.
- Spec-en anbefaler en ny reviewrunde, fordi to middels funn ble rettet.
- PR-en bør ha `Closes #492` og `Closes #507`.
