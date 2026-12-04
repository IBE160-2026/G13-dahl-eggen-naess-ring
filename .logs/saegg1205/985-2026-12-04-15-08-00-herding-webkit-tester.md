# Herding: WebKit-testene og skjema før hydrering

## 2026-12-04 kl. 15:08 — saegg1205

### Oppgave
Under Story 2.10 feilet noen e2e-tester lokalt i WebKit og Firefox, også med `main`s kode. Brukeren ville ha dem løst før Story 2.10 ble committet, med egen spec og review til slutt, og ville ha det på en egen gren fra `main`. Story 2.10 er logget for seg: [986-…-story-2-10-bare-eget-spill.md](986-2026-12-04-15-07-00-story-2-10-bare-eget-spill.md).

### Plan
- Finne årsaken til hver feil i stedet for å legge på retries.
- Rette den ene ekte feilen i appen (tittelen, #215), gjøre de nettleseravhengige sjekkene i #204 robuste uten å svekke dem på CI, og gi lange tester mer tid bare der de trenger det.
- Kjøre hele e2e-pakken med to workers for å fremkalle feilene som bare kom under last.
- Spec skrevet i etterkant (brukeren godkjente intent): [spec-gh-204-herding-webkit-tester.md](../../.docs/implementation-artifacts/spec-gh-204-herding-webkit-tester.md).
- Review med tre linser (adversarial, edge-case hunter, verification gap) som subagenter.

### Resultat
Grenen `herding/webkit-tester` fra `main`, seks commits:
- `4d337a5` #215: Next skriver sidens metadata-tittel («Hjem») omtrent 100 ms etter at fokusmanageren har satt gate-tittelen (sett i WebKit). `FocusManager.tsx` følger nå med på `<head>` mens gaten vises og setter tittelen tilbake. Det er tre nye Vitest-tester pluss en test for opprydding.
- `d8d081e` #204: Playwrights WebKit på Windows hopper over lenker med Tab (Safaris innstilling). Bare WebKit på Windows får gå via `focus()`, og `:focus-visible` og ringen sjekkes fortsatt. Ringen må være nøyaktig 3px i Chromium og WebKit. Firefox får over 2px og høyst 3px fordi skalerte skjermer runder ned.
- `5fda8de` Ekte feil funnet via #200: klikk på «Fortsett», «Logg inn» eller «Send lenke» før React hadde hydrert siden sendte skjemaet som GET, så e-post og passord havnet i adressen (sett i Chromium). Skjemaene for Lag bruker, Logg inn og Glemt passord har fått `method="post"`. Den nye e2e-testen blokkerer sidens skript og krever POST uten query. Den feilet («GET») uten rettelsen i alle tre nettleserne. `waitForHydration` er lagt i `e2e/helpers.ts`.
- `811cf77` `test.slow(browserName === "webkit")` for `reset.spec.ts:97`, `login.spec.ts:132` og `change-password.spec.ts:80` (gikk over 30 s), og venting på hydrering før utfylling i `login`- og `reset`-specen.
- `3c98ee9` og `fe2e538`: specen, med triage-loggen fra reviewen (28 funn: 11 rettet, 6 avvist, 1 falsk etter probe i tre nettlesere).
- Verifisert: lint, format, typecheck, Vitest (295 tester med Story 2.10, 292 på grenen alene) og hele e2e-pakken med `--workers=2 --retries=0`: 156 passed. E2e ble kjørt med begge grenenes endringer samlet, før oppdelingen.
- PR-en lukket først #204, #215 og #200. #200 ble tatt ut igjen (se under).

### Resultat, kl. 18:50: PR, merge av main og code review før merge
- PR #229 åpnet. `ac2aad6` merget `main` inn (Story 2.4), og etter det trengte to tester endring:
  - `a4d0c56`: avatar-testen hopper over «Meny»-lenken bare i WebKit på Windows (#204)
  - `50cbce9`: pengegavetesten får `test.slow` i WebKit, siden avatar-steget gjør den lengre
- `bc7a501`: #200 ble tatt ut av «Closes». `sign-up.spec.ts:81` får av og til «Page crashed» i Firefox, bare lokalt på Windows, og bare når testen venter på hydrering. Funnene står i #200.
- Code review før merge med fire lag (blind, edge, verification, acceptance) som subagenter. Det ga 8 rettelser, 1 utsatt (#200) og 9 avvist. Triagen står i specen under «Review Findings».
- `9b5b48b` rettet funnene:
  - Fokusmanageren sammenligner tittelen slik `document.title` leser den tilbake. Før kunne en overskrift med dobbelt mellomrom gi en evig løkke som hengte siden. En ny Vitest-test bekrefter feilen: uten rettelsen ble tittelen skrevet over 20 ganger.
  - Firefox-toleransen for ringen gjelder bare på Windows, så CI krever 3px igjen.
  - POST-testen krever 200, adresse uten query og skjemaet tilbake.
  - Breddetesten venter på hydrering, og kommentarene viser til #200.
  - Frakoblingstesten sjekker selve head-observatøren.
- PR-beskrivelsen har fått kravene NFR-3, NFR-2 og AD-17.
- Verifisert på grenen alene: lint, format, typecheck, Vitest (294 tester) og hele e2e-pakken med `--workers=2 --retries=0`: 156 passed. CI på PR #229 var grønn før rettelsene.

### Åpne punkter
- Firefox krasjer av og til i `sign-up.spec.ts:81` lokalt på Windows (#200).
