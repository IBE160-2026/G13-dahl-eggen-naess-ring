# Story 5.2: Riktige meldinger hver måned

## 2026-12-09 kl. 21:01 — Myggsaa

### Oppgave
Brukeren ba om status i BMad og deretter om noe å bygge, og valgte Story 5.2 «Get the right messages each month». Økta planla storyen med `bmad-build` og stoppet etter at spec-en var godkjent («Approve and stop»), slik at en ny økt implementerer.

### Plan
- Hovedkopien står midt i en fletting av `main` (med Story 9.1) inn i `story/3.2-bsu` (Sarahs PR #307). Den ble ikke rørt. 5.2 bygges i en egen worktree, `.claude/worktrees/story-5.2`, på grenen `story/5.2-riktige-meldinger` fra `origin/main` (06df9a2), uten upstream.
- Epic 5-konteksten ble bygd på nytt av en subagent, fordi planleggingsdokumentene var nyere.
- To subagenter undersøkte kravene (PRD, brief, spine, UX) og koden.
- Spec-en: [`spec-5-2-get-the-right-messages-each-month.md`](../../.docs/implementation-artifacts/spec-5-2-get-the-right-messages-each-month.md)

### Resultat
- **Spec:** `status: ready-for-dev`, godkjent av brukeren. De viktigste beslutningene:
  - Meldingene lagres i en ny kjerneseksjon `messages` (`arrived`, som bare får nye rader, og `carried`), fordi AD-8 sier at bare selection-steget skriver det som kommer. `PhoneSection` fra 5.1 fjernes, og spinens AD-8-rad oppdateres.
  - Kjernen bruker taket på 3 nye meldinger og fyllrekkefølgen bank → invitasjoner → info. Info trekkes uten tilbakelegging, med én trekknøkkel per plass, og bankmeldinger som ikke får plass, kommer neste måned.
  - Bankterskler for mål 1 sammenlignes på eksakte beløp mot `net_savings`. Rentemeldingen kommer når opptjent rente så langt er over 50 kr. En minimal `goals.py` lages for dette.
  - Brukeren valgte:
    - maks 1 info-melding i måneden (`info_messages_per_month`)
    - lagrede meldinger før hendelseskopien i toasten
    - å beholde hele spec-en på rundt 2 400 tokens
  - T-180–T-189 er reservert til 5.2 (kommentert på #294).
- `epic-5-context.md` er bygd på nytt.
- `sprint-status.yaml`: 5.2 står som `ready-for-dev` på storygrenen.
- Spec, kontekst og sprint-status er ikke committet. De committes sammen med koden når 5.2 bygges.
- Kommentert på #346, #347 og #309: spec-en avgjør dem, og de lukkes av 5.2-PR-en. Kommentert også på #299: 5.2 legger ikke noe til i playtest-recorden.

### Åpne punkter
- BSU-saldoen må inn i `goals.net_savings` når både 3.2 og 5.2 er flettet (#352).
- Implementeringen av 5.2 fortsetter i en ny `bmad-build`-økt fra spec-en i worktreen (sprint-status `ready-for-dev`, ingen eget issue).

## 2026-12-10 kl. 03:40 — Myggsaa

### Oppgave
Implementere Story 5.2 fra den godkjente spec-en med `bmad-build` i worktreen, og deretter committe og lage PR. Brukeren spurte også om en løkke med `bmad-build-auto` og `/loop` som bygger, tester og merger flere storyer etter hverandre. Løkka ble droppet, og økta tok bare 5.2. Merge gjør gruppa selv.

### Plan
- `bmad-build` steg 3–5 fra spec-en: [`spec-5-2-get-the-right-messages-each-month.md`](../../.docs/implementation-artifacts/spec-5-2-get-the-right-messages-each-month.md).
- En subagent implementerte. Jeg sjekket selv diffen mot oppgavene og I/O-matrisen og kjørte testene.
- Review med tre lag: blind hunter, edge case hunter og verification gap. Rettelsene ble sendt tilbake til den samme subagenten.
- Før push ble `main` flettet inn (Story 3.2 BSU hadde kommet dit).
- Tolkninger jeg tok på brukerens vegne, som står i spec-ens Implementation Notes:
  - Recap-tallet teller ikke hendelseskopien.
  - `{amount}` i terskelmeldingene er målbeløpet.

### Resultat
- **Commits på `story/5.2-riktige-meldinger`:**
  - `f4ca98c`: storyen og review-rettelsene.
  - `584f40d`: fletten med main. Konfliktene i `content_model.py`, begge `figures.yaml`, EXPERIENCE og `e2e/helpers.ts` var tillegg på samme sted, og begge sider er beholdt.
  - `79d07f9`: `goals.net_savings` tar med BSU (regel 13). M-008 sier «Sparingen din …» fordi rentesummen nå også har BSU-renten. View-fixturene er dumpet på nytt.
- **PR #358** «Story 5.2: Riktige meldinger hver måned». Den lukker #309, #346, #347 og #352 ved merge. Den er ikke merget og venter på review fra gruppa.
- **Review:** 21 funn.
  - 10 ble rettet, blant annet:
    - M-002 kom 36 ganger i én gjennomspilling og er nå en engangsmelding.
    - Det manglet tester for de tre nye konfigurasjonsreglene.
    - M-010 var for tidlig ute.
  - 1 ble utsatt, og så løst etter fletten (BSU-renten).
  - 10 ble avvist.
  - Loggen står i spec-ens Review Triage Log.
- **Verifisert før fletten:**
  - Backend: ruff, lint-imports og `content check` er rene. pytest: 1665 passerte, og 1 feilet på Windows-rettigheten (#340).
  - Frontend: lint, typecheck og `api:check` er rene. Vitest: 636 av 636 passerte.
  - e2e: 210 av 210 passerte etter ny kjøring av 11 Firefox-tester som feilet fordi maskinen sov.
- **Verifisert etter fletten:** 77 tester for telefonen, meldingene og seed, pluss `content check`. CI tar resten.
- **Testmiljø:** e2e kjørte mot en egen stack, `lifemode-s52` (port 8092, DB 55492), og databasene `lifemode_s52` og `lifemode_s52_test` på den delte Postgres-en (55432). Brukerens `lifemode`-stack ble ikke rørt. Merk at `e2e/helpers.ts` bruker `docker compose exec db`, så e2e mot en annen stack trenger `COMPOSE_PROJECT_NAME`.

### Åpne punkter
- Utkast-tekstene for meldingene må godkjennes av gruppa (#359).
