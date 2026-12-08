# Review av PR #275: Story 2.6, januarteksten

## 2026-12-08 kl. 06:20 — Myggsaa

### Oppgave
Brukeren ba om code review av PR #275 (Story 2.6: egen setning for januar på hjem-siden, #257, av Sara-se-dev), og deretter om å rette funnene på grenen hennes og pushe.

### Plan
- `bmad-code-review` mot `origin/main...origin/story/2.6-januartekst`, full modus mot `spec-2-6-continue-to-the-next-month.md`, med fire lag (Blind Hunter, Edge Case Hunter, Verification Gap og Acceptance Auditor).
- Egen arbeidskopi i `../wt-pr275` (git worktree), siden `story/8.1-eiendeler-i-rommet` står midt i en merge av main. Funnene ble ikke skrevet inn i spec 2.6, og sprint-status ble ikke endret: spec-en ligger på Saras gren, og 2.6 står allerede som `done`.

### Resultat
- Triage: 3 patch-funn (alle lave), 0 decision, 0 defer og 11 avvist.
  - Patch: `QUIET_SUMMARY` og `FIRST_SUMMARY` i `envelopes.ts` var skrevet inn som faste strenger. Da kunne `not.toHaveTextContent`-sjekkene passere uten å teste noe hvis teksten i test-v1 endres.
  - Patch: kommentaren over `REQUIRED_TEXT_KEYS` i `content_model.py` var brukket midt i en setning.
  - Patch: PR-beskrivelsen siterer UX-DR6 (tidslinjen), men endringen gjelder «Denne måneden» på huben, som er UX-DR38.
  - Avvist, men verdt å nevne for Sara: `hub_for` velger `summary_first` hver gang måned 1 er åpen, også før pengegaven er valgt. `ci-start.json` og `ci-gave.json` inneholder derfor «Du fikk pengegaven …». Spilleren ser det ikke, fordi `HjemStatus` viser oppsett-skjermen. Spec-en sier også «while month 1 is open», så koden følger spec-en.
- Commit `0541070` på `story/2.6-januartekst`, pushet: `QUIET_SUMMARY` leses fra `QUIET_VIEW.hub!.summary` og `FIRST_SUMMARY` fra `HUB.summary`, og kommentaren er brukket om. Commiten er rebaset på Saras `4491073` (januarteksten heter nå T-078, fordi #284 bruker T-054 til T-077).
- Verifisert etter rebase:
  - Vitest for `hjem`: 44/44.
  - Prettier, eslint og tsc er rene.
  - Backend: ruff er ren, og `test_content_loader.py` og `test_month.py` gir 145 bestått. Én test (`test_missing_id_in_a_request_is_internal_error_with_one_log_line`) stopper i oppsettet fordi worktreet mangler `.env` (`app_env`). Den har ingenting med endringen å gjøre.
- Ikke gjort: UX-DR6 er ikke byttet til UX-DR38 i PR-beskrivelsen. Brukeren ba bare om push, og beskrivelsen er Saras.

### Åpne punkter
- Ingen.
