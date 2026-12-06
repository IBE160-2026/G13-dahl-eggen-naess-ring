# Herding sesjonslogg-issues 4

## 2026-12-06 kl. 15:13 — sarahnaess

### Oppgave
Fikse det som kan fikses nå etter Epic 1-retroen ([retro-epic-1](966-2026-12-06-14-55-59-retro-epic-1.md)): #244, #245, #241 og #243, på en egen herding-gren. Story 2.5 er til review og røres ikke.

### Plan
- `bmad-build`, frihåndsspor, inline og uten subagenter, som i de tidligere herdingrundene.
- Spec: [spec-gh-244-herding-sesjonslogg-issues-4.md](../../.docs/implementation-artifacts/spec-gh-244-herding-sesjonslogg-issues-4.md).

### Resultat
- Grenen `herding/sesjonslogg-issues-4` er laget fra `main` (`ff96575`).
- Undersøkelsen fant at retrofunn R1 ikke var en ren feil. Story 1.7 har et eget akseptansekriterium (`epics.md:783`) om at en 401 på et nytt forsøk etter et tapt svar betyr at kontoen er slettet. Det ble derfor en beslutning, ikke en direkte retting.
- Brukerens beslutninger (2026-12-06):
  - **Slett-arket:** en 200 på sjekken etter et tapt svar betyr at kontoen ikke er slettet, så en senere 401 går til innloggingssiden. AC-en i 1.7 endres i samme PR.
  - **Reset-skjemaet (R12):** ingen endring, begrensningen dokumenteres i kommentaren.
- Specen er godkjent med «Godkjenn og stopp», committet som `b579bda` med status `ready-for-dev`. Ingen kode er endret ennå. Grenen er ikke pushet.

### Åpne punkter
- Bygg specen: kjør `bmad-build` med specfila på `herding/sesjonslogg-issues-4` (#244, #245, #241, #243)
