# Fiks: playtest-record

## 2026-12-12 kl. 20:39 — Myggsaa

### Oppgave
#299: playtest-recorden mangler CM-4-tellingene, tiden spilleren bruker på planen, og invitasjonene. Punkt 4 i #385 (Story 6.1) gjelder den samme delen.

Arbeidet ble gjort med `bmad-build-auto` i worktreet `fiks-playtest-record` på grenen `fiks/playtest-record`.

### Plan
- Spec: [spec-fiks-playtest-record.md](../../.docs/implementation-artifacts/spec-fiks-playtest-record.md), med kodekartet, I/O-matrisen, reviewloggen og Auto Run Result.
- FR-50 sier hva som skal telles: måneder med minst én gjennomført aktivitet, måneder der aktivitetene er ulike måneden før, tiden fra første planendring til fortsett, og hvor mange av de mottatte invitasjonene som fikk aktiviteten sin gjennomført. CM-4 og §7.1 «Planning time» leser tallene.
- Playtest-mappa (quizen og rubrikken) sier ingenting om CM-4.

### Resultat
- **Recorden:** hver gjennomspilling (`PlaythroughEntry`, JSONB) har fått seks felt med standardverdien null:
  - `months_with_activities`
  - `months_activities_changed`
  - `invitations_received`
  - `invitations_applied`
  - `plan_seconds`
  - `months_planned`
- **Gamle rader og migrasjon:** gamle rader valideres og eksporteres med null i de nye feltene. Det trengs ingen migrasjon.
- **Aktivitetstellingene:** hooken teller dem fra kjernens `choices`.
- **Plantiden:** hooken teller den fra kjernens `plan_version` og serverens `now`. Den teller bare pausene på 10 minutter eller mindre, slik sesjonslengden gjør.
  - En måned telles som planlagt første gang hooken ser at planen er endret.
  - En ekstravakt teller som en planendring, fordi den tar en kveld i planen.
- **Invitasjonene:** `planned_activities`-steget i `work` lagrer tallene per levd måned (`WorkSection.invitations`), fordi bare det steget har biblioteket. Faktaene `invitations_received` (142) og `invitations_applied` (143) leser dem.
- **NFR-3:** recorden lagrer bare tall, ingen aktivitets- eller meldings-id.
- **Kildene:** PRD FR-50 sier nå hvordan pauser teller i plantiden, og addendumet har en rad for #299. Spinen AD-16 har de to faktaene.
  - `epics.md` har akseptkriterier på 6.1 og 6.2 og et notat i 5.2s «As built».
  - 10.1s «Left to later» er markert som gjort, og deferred-work-oppføringen er markert som løst.
- **Review i fire lag:** 29 funn.
  - 18 er rettet. De største: plantid kunne telles uten at måneden ble telt, og ingen test sjekket hookens invitasjonsfakta med andre tall enn 0.
  - 11 er avvist, med grunn i spec-en. Ingenting er utsatt.
- **Kjørt:** Postgres 17 i en egen container (port 55922), som er slettet etterpå.
  - playtest, work, kernel og playtest-eksport, -records og -cli: 333 passed. `test_playtest_export` passerte også her.
  - game_api, bsu, card use, krise, seed, after-plan, explain, phone og shared: 1201 passed.
  - ruff, ruff format og lint-imports er grønne.
- **`/code-review high` på PR #520:** hovedøkta fant ett middels funn, og det er rettet.
  - En måned kunne fortsatt få plansekunder uten å telles. Det skjedde når den siste registrerte handlingen i måneden kom før en planendring som ikke ble registrert, for eksempel når bryteren ble slått av og på igjen.
  - Nå husker feltet `planned_month` hvilken måned som er telt. Det er et arbeidsfelt, og eksporten tar det ikke med.
  - To nye tester. Etter rettelsen: 335 passed på Postgres, og ruff og lint-imports er grønne.
- **PR-tekst:** `pr-playtest-record.md` i skrapmappa. Hovedøkta lager PR-en.

### Åpne punkter
- En gjennomspilling som er i gang når dette deployes, får for lave invitasjonstall fra månedene før deployen, og plantiden telles først fra deployen. Hvis playtesten allerede har spillere midt i et liv, bør analysen ta hensyn til det.
- Hvordan «differs from the month before» leses, er gruppas valg. Nå teller måned 1 mot en tom måned 0, og en måned uten aktiviteter etter en med aktiviteter teller som endret.
- PR-en bør ha `Closes #299` og «Delvis #385 (punkt 4)».
