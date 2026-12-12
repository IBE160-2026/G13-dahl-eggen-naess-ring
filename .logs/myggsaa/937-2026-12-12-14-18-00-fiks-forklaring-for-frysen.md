# Fiks: forklaringer før frysen

## 2026-12-12 kl. 14:18 — Myggsaa

### Oppgave
Bygge fiksen `fiks/forklaring-for-frysen` i byggeløkke 3 (Pakke E) med `bmad-build-auto`, uten menneske: utløsere for forklaringene D4, D5, D20 og D21 (#426), og herding av sparemålets bankmeldinger (#473). #471 skulle ikke bygges. Grenen bygger på `fiks/kreditt-for-frysen` (a2695f08, PR #480).

### Plan
- Spec: [spec-fiks-forklaring-for-frysen.md](../../.docs/implementation-artifacts/spec-fiks-forklaring-for-frysen.md).
- Sjekket main (5542ef7d) og basen: alle fire manglet utløser.
- D4, D21 og D5 i banken fra måned 37 (kortets og lånets FR-18-rad åpner), etter D11. D20 på en sjuende skjerm, `crisis`, mens kriseskrittet tilbyr «Del opp hele kortgjelden».
- #473: `MessageCandidate.carry` (standard true); sparemålet foreslår med `carry=False`, så en melding som ikke får plass droppes og foreslås på nytt neste måned for målet som er festet da.
- Implementering i en underagent, fire review-lag, rettelser, verifisering.

### Resultat
- Commits: `696c2844` (kode, tester, genererte filer), `6b2f6142` (spec, PRD FR-25/FR-40/FR-55, spine «Messages», epics 7.3/9.3/9.5, EXPERIENCE «Disclosure» og «Crisis»).
- Endret: `explain/engine/disclosures.py`, `explain/engine/savings_target.py`, `shared/engine/selection.py`, `CrisisStep.tsx`, `HjemStatus.tsx`; generert `openapi.json`, `schema.d.ts`, `state_schema.json`, view-fixturene `ci-siste.json` og `ci-ferdig.json` (D4, D21, D5 i banken), på skrapdatabasen `lifemode_fx_e`.
- Ingen nye tekster (D-tekstene finnes: T-653, T-654, T-669, T-670). T-910–T-919, M-280–M-289 og ordre 142–149 er ubrukt.
- Tester: underagenten 1208 + 153 bestått (inkl. `test_seed`); jeg: ruff, lint-imports, explain- og meldingstester (142), vitest credit/hjem/Disclosure (194, så 183 etter rettelse), typecheck, eslint, prettier. Innholdssjekken bestått med samme WARN-linjer for v1 som før (`months_without_event` 14, `months_without_invitation` 3, `follow_ups_per_run` 2.17).
- Review: 20 funn, 6 rettet (dokumentasjon og én testfixture), 14 avvist, ingen utsatt.
- Grenen pushes til `origin/fiks/forklaring-for-frysen`; ingen PR.

### Åpne punkter
Foreslått til hovedøkta (issues ikke opprettet herfra, etter løkkas regel):
- Gruppa avgjør om `selection.py` regnes som «kjernen» som ikke skulle endres i denne runden; fiksen for #473 legger ett felt og ett filter der (#473).
- Måned 37 gir fire «Forenklet»-merknader på rad i banken (D11, D4, D21, D5); gruppa kan vurdere om lånets to skal vente (#426).
- D20s utløser speiler kredittens regel for nedbetalingsplanen for hånd; én kjernetest binder dem sammen.
- Skrapdatabasene `lifemode_fx_e*` ligger igjen på den lokale Postgres.
