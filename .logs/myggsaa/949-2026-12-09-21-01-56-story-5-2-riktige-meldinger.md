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
