# Story 2.8: Spill videre på dårlig nett og på en annen enhet

## 2026-12-06 kl. 19:30 — Myggsaa

### Oppgave
Brukeren ville vite hvor prosjektet står i BMad, hente ned main og sjekke at alt eget arbeid var pushet og hadde PR. Deretter skulle Story 2.8 bygges, siden 2.6 allerede er tatt.

### Plan
- Kjørte `bmad-help` og `git pull` på main. Main var 45 commits foran den lokale kopien.
- Gikk gjennom alle lokale grener og worktrees og sammenlignet commits med main (`git cherry` og titler).
- Laget en `Logg:`-PR for 2.5-loggen, som bare lå lokalt.
- Bygget Story 2.8 med `bmad-build`:
  - kompilerte Epic 2-konteksten på nytt, fordi planleggingsdokumentene var nyere;
  - skrev spec og fikk den godkjent;
  - en subagent implementerte;
  - review i tre lag (blind, edge case, verifikasjonsgap);
  - fem patch-runder og full verifikasjon.
- Spec: [spec-2-8-keep-playing-on-a-bad-connection-and-on-another-device.md](../../.docs/implementation-artifacts/spec-2-8-keep-playing-on-a-bad-connection-and-on-another-device.md)

### Resultat
- **Gjennomgang av upushet arbeid:** alt var i main, bortsett fra sesjonsloggen fra bygget av 2.5 (`5648f56`). Den ligger nå i PR #253 (`logg/story-2-5-velg-i-hendelse`), med løpenummeret endret fra 961 til 960 fordi 961 var tatt av loggen til Story 1.9. Det finnes også et ucommittet utkast til spec for 2.9 i worktreen `.claude/worktrees/story-2.9`.
- **Story 2.8:** commit `bc25036` på grenen `story/2.8-darlig-nett-og-ny-enhet`, pushet med PR #255 (venter på review fra en annen i gruppa).
  - **Spillklienten** (`frontend/src/shared/api/`):
    - prøver tapte svar på nytt med samme `request_id` etter 2, 5 og 10 s, så hvert 30. s (pause mens fanen er skjult);
    - timeout på 15 s, og stopp ved andre `internal_error`;
    - «Prøver fortsatt …» med «Prøv igjen» etter `saving_notice_s`;
    - offline-flagg, klientsekvensnummer og sjekk av `state_version`;
    - det ventende valget ligger i storen, så en skjerm som monteres på nytt viser «Lagrer …»;
    - henter spillet før neste valg etter fanebytte eller `idle_refetch_s`;
    - tursvar og endret spill viser «Spillet ble oppdatert på en annen enhet.».
  - **Grensesnitt:** ny `OfflineBar` på `/hjem`, og de fire skjermene i Epic 2 er oppdatert.
  - **E2e:** ny `frontend/e2e/connection.spec.ts`, som dekker tapt svar, offline og to enheter.
  - **Kilder oppdatert:**
    - spinen AD-18: ingen egen «lagret»-melding, 15 s timeout, pausen mens fanen er skjult, og hvor lenge en GET venter;
    - EXPERIENCE, raden Offline: «Du er på nett igjen.» (besluttet av brukeren);
    - `deferred-work.md`.
  - **Verifisert:** lint, typecheck, stylelint og prettier er grønne, og 374 enhetstester passerer. 45 av 45 e2e-tester for spillklienten passerte i Chromium, Firefox og WebKit etter review-rettingene. Subagenten kjørte hele e2e-suiten før review: 170 av 171, med én Firefox-krasj i `sign-up.spec.ts` som passerte ved ny kjøring (jf. #200).
  - **Review:** 28 funn, hvorav 6 ble rettet og 22 avvist med begrunnelse (se Review Triage Log i specen). Rettet:
    - `getGame` venter ikke lenger ubegrenset bak et valg som lagres;
    - «Prøv igjen» starter sjekken på nytt;
    - mocken i testene er lik den ekte klienten;
    - to nye tester;
    - spinen er oppdatert.
  - **Issues:** #203 (remount viser «Lagrer …») og #235 (Epic 2-konteksten) er løst på grenen. Begge har fått en kommentar og lukkes når PR-en merges.

### Åpne punkter
- Story 2.6 sin «Fortsett» må låses offline og vise «Lagrer …» eller «Prøver fortsatt …» fra `pendingAction`. Den som bygger 2.6 bør også vite om konfliktene i `game.ts`, `store.ts` og `HjemStatus.tsx` (#254).
