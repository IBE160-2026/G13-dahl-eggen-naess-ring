# Fiks: familiepenger til hendelsen og «Om tallene» om månedsslutt (#418, #393)

## 2026-12-13 kl. 20:31 — Myggsaa

### Oppgave
Bygge to av gruppas beslutninger fra 2026-12-13 som én fikspakke.
- #418, alternativ (b): når mamma svarer med penger, skal hendelsen stå åpen, slik at pengene kan gå til det hendelsen handler om (reparasjonen i E-004).
- #393, alternativ (a): godta for playtesten at det som bokføres ved månedsslutt ikke vises i «Hvorfor?» og «Tidligere valg», og forklare det i «Om tallene». Selve rettingen kommer etter playtesten.

### Plan
- `bmad-build` med spec `.docs/implementation-artifacts/spec-gh-418-393-familiepenger-og-om-tallene.md`. Triagen ligger i hovedøktas scratchpad (del-B).
- #418: `apply_ask_family` bruker samme vei som kortvarselet (`take_money` under `system:family`). Det registreres ikke noe valg og ikke noe resultat, og hendelsen står åpen.
- #393: en egen seksjon med klientord etter gruppene på `/om-tallene`, og en post i `deferred-work.md`.
- Review med tre lag: blind hunter, edge case hunter og verification gap.

### Resultat
- PR #540 (`fiks/familiepenger-til-hendelsen-og-om-tallene`) har commit 99dd3f72 med arbeidet og 5a8cd750 som fletter inn origin/main etter at #537 og #539 var merget. Konfliktene i `deferred-work.md` og `EXPERIENCE.md` er løst ved å beholde begge sidene.
- Backend:
  - `credit/engine/family.py`: et svar med penger flytter dem med en gang, og hendelsen står åpen.
  - Docstrings i `view.py`, `content_model.py` og `test_kernel.py` er oppdatert.
  - Kommentarer i `lists.yaml`, E-004 og T-557 (v1 og test-v1) er oppdatert. Ingen tekst eller felt i innholdet er endret.
- Tester:
  - `test_family.py` (pengene kommer, hendelsen står åpen, å spørre igjen endrer ingenting, svaret står under valget)
  - `test_family_help.py` på hele kjernen (reparasjonen er låst før svaret og ulåst etter, og resultatet nevner mammas linje)
  - `AboutNumbers.test.tsx`
  - e2e `familiehjelp.spec.ts` og `forklaring.spec.ts`
- Dokumenter: PRD (FR-27, FR-38), spinen, EXPERIENCE, epics (7.4 og 9.1), endringsloggen i spec 7.4 og `deferred-work.md`.
- Utkasttekster til gruppa, alle i `AboutNumbers.tsx`: «Om forklaringene», «Når en ny måned starter» og ««Hvorfor?» og «Tidligere valg» forklarer bare det som skjer i måneden du er i. Det som skjer når måneden er over, for eksempel aktivitetene du planla, vises ikke der. Pengene er likevel regnet med på kontoene dine.»
- Kjørt lokalt:
  - pytest (`test_family.py`, `test_family_help.py`, `test_card_warning.py`, `test_kernel.py`) er grønn.
  - vitest (explain, EventScreen), tsc, eslint, prettier, ruff og lint-imports er grønne.
  - `content check` ga 0 feil og 0 feilede porter.
- PR-en lukker #418 og #393 når den merges. Den er ikke merget: hovedøkta kjører `/code-review` og merger.

### Åpne punkter
- Familievalgets `stress`, `result` og `marker` i E-004, E-327 og E-900 brukes ikke lenger, og gruppa må velge hva som skal skje med dem (#541).
