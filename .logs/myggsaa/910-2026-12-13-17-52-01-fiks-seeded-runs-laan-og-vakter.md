# Fiks: seedede kjøringer låner og tar vakter

## 2026-12-13 kl. 17:52 — Myggsaa

### Oppgave
Fikspakke D fra retroene 2026-12-13 (#528): retrotiltak J1 og F3. Innholdssjekkens kjøringer av hele liv skal låne (kort, forbrukslån, nedbetalingsplan) og ta ekstravakter og enkeltvakter. Da ser helt-liv-portene og tuningen i 10.3 (#48) Epic 6 og 7. Kjørt av en agent uten mennesker, med `bmad-build` (oneshot og Blind Hunter-review). Agenten merger ikke.

### Plan
- Spec: `.docs/implementation-artifacts/spec-gh-48-seeded-runs-laan-og-vakter.md`. Valgene og triagen av reviewen står der.
- Nye felt i `Policy`, alle av som standard. Nedbetalingsplan og jobb legges til i den forsiktige kriserekkefølgen. Fire nye kjøringer i `EXTRA_RUNS` med en egen rapportlinje. Forbrukslånet legges til i `_takeable`.
- Innholdssjekken kjøres før og etter.

### Resultat
- PR #532 (`fiks/seeded-runs-laan-og-vakter`), commit `f3388234`.
- Endret:
  - `backend/app/seeded_runs.py`
  - `backend/tests/test_seeded_runs.py`: 70 passed
  - as-built-notater i PRD (FR-9b, FR-58) og epics (8.11)
  - `deferred-work.md`
- Innholdssjekken før og etter: 0 skjemafeil, 0 porter som feiler og 12 WARN (alle test-v1). Antall kjøringer gikk fra 42 til 46, og hub-proben fra 2 215 til 2 398 hubber, med 0 nekt. Referansekjøringene, de uforsiktige kjøringene, NOK 0-andelen (82 %) og 21c er uendret.
- De nye kjøringene på v1:
  - Kortlåneren møter 0 kriser og har 9 838 kr i gjeld ved 20.
  - Kortlåneren som mister jobben, møter 9 kriser (3 før kortet) og tar 1 nedbetalingsplan (måned 47). Den har 2 468 kr i gjeld ved 20 og taper.
  - Forbrukslåneren tar 20 000 kr over 36 måneder i måned 37 og har 8 280 kr i gjeld ved 20.
  - Vaktsamleren sier ja til ekstravakter 3 ganger og legger inn 77 enkeltvakter, som betaler 63 473 kr. Lønna er 92 397 kr over referansens, og netto sparing er 126 577 kr.
- Valg:
  - NOK 0-kjøringen tar aldri jobb i en krise. Ellers ville FR-17-rapporten flyttet seg.
  - Låneren som mister jobben, sparer ingenting. Ellers kom krisen først i måned 60, der planen er skjult.
- `test_upcoming.py`-testen over alle kjøringene er grønn med de nye kjøringene.

### Åpne punkter
- J2: en kortlåner som beholder jobben, møter aldri en krise. Om de forsiktige kjøringene skal beholde et senket forbruk etter «Senk forbruket», er også et spørsmål til tuningen. Begge står som en kommentar på #48 (#48).
