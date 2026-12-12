# Fiks: pengegavens linje på slutten

## 2026-12-12 kl. 20:25 — Myggsaa

### Oppgave
Issue #391 (Story 4.5) har to deler:
- Linja «hadde du valgt annerledes» for pengegaven sammenligner uten renter, mens beløpet har renter (ci-ferdig: «−9 072 kr» og «… 10 938 kr mer …»).
- Lista over utsatte punkter (`deferred`) i spec-en for 4.5 er utdatert.

Triagen foreslo å sammenligne med beløpet med renter, slik linja for månedskostnaden gjør. Oppgaven var å sjekke forslaget mot kilden og følge den. Arbeidet ble gjort med `bmad-build-auto` i worktreet `fiks-pengegave` på grenen `fiks/pengegave-linje`.

### Plan
- Spec: [spec-fiks-pengegave-linje.md](../../.docs/implementation-artifacts/spec-fiks-pengegave-linje.md). Begrunnelsen og hele review-triagen står der.
- Kilden sier det samme som koden:
  - FR-39 sammenligner den *direkte* kroneeffekten og viser forskjellen vokst med sparerente fra måneden etter valget til 20 år. Eksempelet er pengegaven: 15 000 kr blir 17 270 kr.
  - Regneeksempel 28 sier det samme.
  - D15 sier at linja regner «som om alt annet var likt, og som om pengene sto på sparekonto».
  - Koden gjør akkurat dette, med samme metode som linja for månedskostnaden.
- Beløpet er FR-42s kroneeffekt fra hovedboka (AD-9), og den tar med rentene den sparte delen faktisk fikk. Derfor er tallene ulike med vilje. Tar linja med de faktiske rentene, avhenger den av hva spilleren gjorde med sparepengene senere. Det strider mot D15.
- Forslaget ble avvist, og koden er uendret. Beslutningen låses med en test og skrives inn i dokumentasjonen.

### Resultat
- Commit `2877c51c` (`Fiks: pengegavens linje følger FR-39, og utsatt-lista i spec 4.5 er oppdatert (#391)`):
  - `test_choices.py`: ny test. En gave på 19 000 der halvparten er brukt, gir beløpet −9 072 kr og linja «10 938 kr mer».
  - `choices.py`: én setning i docstringen, ingen kodeendring.
  - Spec 4.5: `deferred: []`, en datert linje i Spec Change Log og en note om hvor hvert punkt ble løst (b0405b5e/#388, #389, #391).
  - PRD FR-42: as-built-punktet fikk en datert setning om pengegaven. Det er en presisering; kravet er det samme.
- Review med fire lag ga 16 funn: 7 low og 9 false. 4 ble rettet (bare dokumentasjon) og 12 avvist med begrunnelse.
- View-et er uendret, så fixturene, `openapi.json` og `schema.d.ts` er ikke generert på nytt. `frontend/e2e/` har ingen av tallene.
- Testene:
  - `pytest app/features/year tests/test_ending.py`: 107 passed.
  - `ruff check`, `ruff format --check` og `lint-imports` er rene.

### Åpne punkter
- Gruppa kan gjenåpne valget hvis de vil at spilleren skal se forklaringen ved siden av pengegaven. Da trengs en ny spillertekst (utkast med ny T-ID). I dag forklarer D15 det på den første slutten.
