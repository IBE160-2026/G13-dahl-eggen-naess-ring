# Tekstgjennomgang for frysen

## 2026-12-13 kl. 21:01 — saegg1205

### Oppgave
Hente `main`, få oversikt over hva som gjenstår, og ta oppgaver som verken Myggsaa eller sarahnaess har gjort eller holder på med. Valgt: godkjenning av tekstene i #501, #447, #451 og #449, og tekstfiksen i #462.

### Plan
- `git pull` på `main`, deretter status fra `sprint-status.yaml`, åpne PR-er, issue-tildelinger og ferske grener.
- Tildele #501, #447, #451 og #449 til Sara-se-dev (#462 var tildelt fra før).
- Gå gjennom tekstene mot NFR-8 og «Voice and Tone» i EXPERIENCE.md, og prisene mot kildene i `content/config/v1/figures.yaml`.
- Legge ut gjennomgangene som kommentarer, rette rene ordlydsfeil på egne grener og åpne PR-er.

### Resultat
- **#501:** gjennomgangen er lagt ut som kommentar. Fire rettelser er gjort i PR #542 (gren `fiks/tekster-501`, commit `cf265127`):
  - E-385 «Stod over» → «Sto over»
  - E-391 tekst
  - E-387 og E-392, valg 3: resultat som var likt effektlinja
  - A-034 «gymsalen på skolen» → «en gymsal»
  - «Konsert!» i E-385 er beholdt, fordi E-325 og E-328 bruker samme markør.
  - `content check` med seedede løp: 0 schema errors, 0 failed gates.
- **#447 (år 1), #451 (år 2) og #449 (bilen):** gjennomgangene er lagt ut som kommentarer. Alle tekstene og prisene er godkjent, med to valgfrie forslag: læringspoenget i E-247 og en kortere T-829. «Kjøp» på billappen er ikke vurdert, fordi #535 endrer den.
- **#462:** E-132 sier «det du tjener» i stedet for «lønna» (tekst og læringspoeng, v1 og test-v1), i PR #543 (gren `fiks/e-132-lonna-462`, med `Closes #462`). `content check --no-runs` er grønn.

### Åpne punkter
- Forslaget til nytt læringspoeng i E-247 venter på gruppa (#451).
- Forslaget til kortere T-829 venter på gruppa (#449).
- Om bensinen skal telle med på slutten (FR-42), og om en billapp i gave skal synes, er gruppas beslutning (#449). Mopedtallene fra #423 er ikke vurdert (#449).
- Tallene i #501, og om skikortet skal ha voksenpris fra 18 år, avgjøres i justeringen før frysen (#48, Myggsaa).
- Den nye ordlyden i E-132 må godkjennes av innholdsansvarlig (#462, PR #543).
