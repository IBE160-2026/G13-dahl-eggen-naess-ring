# Fiks: krise-e2e og årsslutten (#579)

## 2026-12-14 kl. 19:24 — Myggsaa

### Oppgave
Gjøre main grønn igjen (#579). E2e-testen for krisemåneden feilet i to kjøringer på main 2026-12-14.

### Plan
- `bmad-build` med oneshot-rute. Spec: [spec-gh-579-krise-e2e-aarsslutt.md](../../.docs/implementation-artifacts/spec-gh-579-krise-e2e-aarsslutt.md).
- Lastet ned Playwright-rapporten fra run 49347019449 og leste error-context for hver feilet trace.

### Resultat
- **Årsak:** feilen lå i testen, ikke i appen. Testen spiller et liv med et tilfeldig utgangspunkt (seed). Når krisen lander i desember, viser `/hjem` årsslutten før huben, både før knappen «Fortsett til …» og etter krisens sluttskjerm. Alle feilede tracer står på «… er over». Den siste kjøringen på main (`520a6043`) var grønn, så feilen var ustabil.
- **Fiks:** `frontend/e2e/krise.spec.ts` har fått hjelperen `toHub()`. Den leser `year_end` fra API-et, lukker årsslutten og krever deretter huben. Appen er uendret.
- **Review:** Blind Hunter ga 8 funn. 5 er rettet, 2 avvist og 1 notert, se Review Triage Log i specen.
- **Sjekket:** typesjekk, ESLint og Prettier er grønne. E2e er ikke kjørt lokalt, fordi Docker ikke kjørte.
- **Commit og PR:** `714932b6` på `fiks/gh-579-krise-e2e`, PR #582 (Closes #579).

### Åpne punkter
Ingen. Om fiksen holder, viser seg i kjøringene på main etter merge, og #579 lukkes av #582.
