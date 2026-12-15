# Issue-rydding før leveringen

## 2026-12-15 kl. 08:36 — Myggsaa

### Oppgave
Dahl ville vite hvor prosjektet står i BMAD, om V2 fortsatt ligger på egen gren, og hvilke issues som kan lukkes før V1 leveres. `main` skulle ikke røres.

### Plan
- `bmad-help` for status, og en sjekk av V2-grenen mot `main`.
- Lese de 25 åpne issuene og sjekke dem mot koden og `deferred-work.md`. Lukke dem som ikke trenger noe mer.
- Føre beslutningene om #48, #336 og #546 og restpunktene fra #383, #413 og #419 i dokumentene, på en egen gren med PR.
- En subagent gjør en review av #541 før teksten bygges i en egen PR.

### Resultat
- **V2:** `v2/ai-spillmester` er fortsatt separat, og ingenting derfra er på `main`. To loggcommits som bare lå lokalt, er pushet til `docs/v2-ai-spillmester` (00e2bcd9 og e091f3eb).
- **12 issues lukket**, hver med en begrunnelse: #529 som fullført, og #324, #326, #356, #385, #392, #424, #533, #534, #538, #561 og #563 som «not planned».
- **Dahls beslutninger**, ført i 446b8738:
  - #48: tuningen gjøres ikke. V1 leveres med verdiene slik de står (Rule Set v1, PRD OQ-8 og §4.4, Story 10.3).
  - #336: lagrede spill som ikke lenger passer til innholdet eller koden, tømmes med `clear-game-data`, også i demomiljøet (AD-7). B4 er `done`.
  - #546: regelen om familiepenger før kortet står (PRD).
- **Restpunktene** fra #383, #413 og #419 står i `deferred-work.md`. De seks issuene lukkes når PR-en merges.
- `content check` er kjørt på ee60317c: 0 skjemafeil og 0 porter som feiler. De 12 advarslene gjelder bare test-v1.
- Ingen kode er endret.

### Åpne punkter
- Teksten «Resten ble betalt med kortet.» er godkjent, men ikke bygd. Reviewen var i gang da loggen ble skrevet (#541).
- Hosting-spiken og `DELETE /api/account` gjennom Vercel må sjekkes i demomiljøet (#92, #197).
- Datoen demomiljøet tas ned, må velges (#580).
- Playtest-punktet i README skal utdypes (#597).
