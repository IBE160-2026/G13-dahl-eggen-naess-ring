# Beløpsfelt og spikeliste

## 2026-11-30 kl. 11:22 — Myggsaa

### Oppgave
Finne ut hvor prosjektet står i BMad og hva som gjenstår før Story 1.1, og så ordne de åpne issuene som må tas nå: #151 (beløpsfeltet i UX), #92 (hosting-spiken) og #45 (prosjektforslaget).

### Plan
- Sjekket BMad-status: sprint-status.yaml har alle 72 storyene fra epics.md, og ingenting er bygget ennå. Neste påkrevde steg er `bmad-build` på Story 1.1.
- `git pull`: `docs/apne-issues` var allerede merget i PR #152, og #154 kom inn på main. Ny gren `docs/apne-issues-2` fra oppdatert main.
- #151: la beløpsfeltet (UX-DR44) inn i EXPERIENCE.md ut fra NFR-7, FR-22/25/26/45 og AD-13, og kortet ned UX-DR44 i epics.md til en tabellrad.
- #92: oppdaterte issuet og SOLUTION-DESIGN mot AD-14, slik klarhetsgjennomgangen 2026-11-23 ba om (adversarial 14).

### Resultat
Commit `a45cb62` på `docs/apne-issues-2`:
- `EXPERIENCE.md`: ny rad «Amount entry» under Component Patterns. Grensene `min`, `max` og `step` kommer fra view-et, med stepper når `step` > 1. Klienten sjekker bare at feltet er fylt ut og at beløpet er et helt tall, og serveren sjekker grensene. BSU over taket kuttes, men avvises ikke. Under State Patterns er det to nye rader: «Amount missing or not whole kroner» og «Amount refused» (null eller mindre, utenfor intervallet, ikke i steg). Open Questions har fått en linje om #151.
- `epics.md`: UX-DR44 står nå i Components-tabellen. Seksjonen om UX-gapet og fullteksten er fjernet.
- `SOLUTION-DESIGN.md`: §6 har fått `shifts/`, `lists.yaml` og `library/test-v1/`. §11 har hele spikelisten fra AD-14 (11 punkter) og viser til #92. §12 nevner valideringen og klarhetsgjennomgangen 2026-11-23.
- #92: beskrivelsen har nå hele sjekklisten (14 punkter) og har fått med det som manglet: kostnadsgrensene USD 6/10, at `railway config plan` ikke sletter variabler eller domener, og 403 fra en preview-deploy. Det er også lagt til en kommentar.
- #151 lukkes av PR-en (`Closes #151`).

### Åpne punkter
- Selve hosting-spiken må kjøres i sprint 1 (#92).
- Prosjektforslaget mangler i repoet, så tabellen «Changes from the proposal» kan ikke fullføres før gruppa legger det inn (#45).
