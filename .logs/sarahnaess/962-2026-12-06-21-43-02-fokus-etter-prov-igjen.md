# Fokus etter «Prøv igjen» (#259)

## 2026-12-06 kl. 21:43 — sarahnaess

### Oppgave
Rette #259. Når «Prøv igjen» forsvinner mens knappen har fokus, og gaten ikke bytter, havner tastatur- og skjermleserfokus på `<body>`. Funnet kom fra reviewen av PR #255.

### Plan
- `bmad-build`, oneshot-ruten. EXPERIENCE avgjør hvor fokus skal («Nothing re-renders the control that has focus without restoring it», og nærmeste stabile overskrift), så det var ingen spørsmål til brukeren. Ingenting irreversibelt, og liten endring.
- Spec: [spec-gh-259-focus-after-retry.md](../../.docs/implementation-artifacts/spec-gh-259-focus-after-retry.md)
- Gren `fix/gh-259-fokus-etter-prov-igjen` fra main etter merget av PR #255.
- Review med Blind Hunter, og triage i specen.
- Forrige økt: [963-2026-12-06-21-25-35-review-story-2-8.md](963-2026-12-06-21-25-35-review-story-2-8.md).

### Resultat
Commit `a4fbe13`:
- **Ny `frontend/src/shared/gates/focusFallback.ts`:** en ref-callback med cleanup (React 19). Fjernes knappen mens den har fokus, og fokus faller til `<body>`, får sidens `h1` fokus. Ved gatebytte flytter `FocusManager` fokus som før.
- **Bruk:** «Prøv igjen» i `ChromeLine.tsx` og `OfflineBar.tsx` har fått `ref={focusFallback}`, og header-kommentarene er oppdatert.
- **EXPERIENCE:** ny rad i Focus moves-tabellen for dette tilfellet. Tabellen hadde ingen rad for det fra før.
- **Tester:**
  - `focusFallback.test.tsx`: gatebytte i samme commit, sammen med `FocusManager`, og en `h1` som beholder sin egen `tabindex`;
  - `OfflineBar.test.tsx`: fokus går til `h1`, og fokus blir der det er når knappen ikke har fokus;
  - `ChromeLine.test.tsx`: knappen byttes ut med transportlinja;
  - e2e-offline-testen i `connection.spec.ts` sjekker at `h1` får fokus når nettet kommer tilbake.

  Enhetstestene feiler uten ref-en.
- **Review:** Blind Hunter ga 12 funn. 5 ble rettet (EXPERIENCE-raden, kommentarer, timing-notatet og to tester) og 7 avvist med begrunnelse i specens Review Triage Log.
- **Verifisert:** `lint`, `typecheck` og `format:check` er grønne, Vitest gir 383 bestått, og `connection.spec.ts` ga 9/9 i Chromium, Firefox og WebKit mot en compose-stack bygd på nytt.
- **Push og merge (brukeren ba om det):** PR #260 er åpnet og CI var grønn på `e278f8a`. PR-en er merget til main som `20efdd9`, og #259 er lukket.
- **Uten gruppereview:** PR #260 ble merget uten review fra en annen i gruppa. Brukeren besluttet det fordi endringen er liten, og det står i review-boksen i PR-en.

### Åpne punkter
Ingen.
