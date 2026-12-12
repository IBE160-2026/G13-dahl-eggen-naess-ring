# Fiks: innhold for frysen

## 2026-12-12 kl. 15:34 — sarahnaess

### Oppgave
Få `content/library/v1/` gjennom portene som stopper frysen (#488): `months_without_event`, `months_without_invitation` og `follow_ups_per_run`. Det skulle gjøres med ekte innhold og ved å rette årsaken. I tillegg skulle #457 få bilhendelser for `borrows_car`, og jeg skulle sjekke hva som gjenstår av tilbudsporten i #369. Arbeidet ble gjort uten tilsyn med `bmad-build-auto`, som en subagent i worktree-en `innhold-for-frysen`.

### Plan
- Spec: [spec-fiks-innhold-for-frysen.md](../../.docs/implementation-artifacts/spec-fiks-innhold-for-frysen.md), med Design Notes, Review Triage Log og Auto Run Result.
- Finne årsaken til hver port ved å diagnostisere de seedede kjøringene.
- Legge til nye bumerangpar og gjøre om tre årshendelser til åpnere. Strekke oppfølgerne til 19y11m.
- Legge til fem invitasjoner for alle aldre og to bilhendelser for `borrows_car`.
- Review i fire lag (Blind, Edge, Verification gap, Intent), triage, patcher, deretter commit, merge av main og push.

### Resultat
- **Nytt innhold:** E-380–E-395, A-030–A-034 og M-290–M-294.
- **Endret innhold, versjon 2:**
  - E-201, E-203 og E-205 varer nå til 19y11m.
  - E-246, E-286 og E-324 er gjort om til åpnere.
- **Andre filer:**
  - `lists.yaml`: nye flaggblokker for #488 og #457.
  - Fire nye tall i begge `figures.yaml`. Ingen eksisterende tall er endret (#48).
  - `ConfigFigures` i `content_model.py`.
  - Ny test `test_content_for_freeze.py`. Testene for år 3, 4 og 5 og invitasjonstesten er telt opp på nytt.
- **Innholdssjekk for library/v1:**

  | Port | Før | Etter |
  |---|---|---|
  | `follow_ups_per_run` | 1.88 | 3.31 |
  | `months_without_invitation` | 3 | 0 |
  | `random_pair_overlap` / `same_seed_follow_up` | – | 0 / 0 |
  | `offer_messages` | – | 8 av 8 |
  | Gratisvalg før 18 | 55 % | 82 % |
  | Droppede oppfølgere | E-201 ×2 | ingen |

- **Porten `months_without_event`: 15 → 0.** Årsaken lå ikke i innholdet. Kriser ble registrert som måneder uten hendelse i `seeded_runs._record_month`. Etter at #489 ble merget, ga koordinatoren klarsignal til å rette dette. `_record_month` teller nå krisen som månedens hendelse (FR-46b og FR-46c er sitert i specen). En ny test i `test_seeded_runs.py` feiler uten patchen. Ingen WARN-linjer er igjen for library/v1.
- **Review:** 22 funn. 11 er patchet, blant annet E-395, der Reservasjonsregisteret var feil, og en test som låser åpnernes aldre. 3 er utsatt og 8 avvist.
- **Commits:**
  - f8200bde (fiksen)
  - merge-commit «Fiks: fletter inn main». Main hadde da #489, #490 og #491.
- **Tester etter merge:**
  - Raske tester: 1236 passert; etter `_record_month`-patchen 1243 passert (med `test_crisis_check`).
  - ruff og lint-imports: rene.
  - Seed på lifemode_f4: ingen WARNING eller FAILED.
  - `dump-view-fixtures`: ingen diff.
- **Issues:**
  - Tekstsaken er #501.
  - Kommentarer er lagt på #488, #457 og #369.

### Åpne punkter
- E-241, E-243, E-281 og E-288 kan droppes `no_fit` hvis kriser skyver dem ut (#502).
- Gruppa må godkjenne alle nye tekster og fire tall. Gruppa må også bestemme sesong og voksenpris for A-030 og A-031, og daglønn etter 18 for E-394 (#501).
