# Story 7.8: nedbetalingsplan

## 2026-12-12 kl. 07:28 — Myggsaa

### Oppgave
Starte Story 7.8 «Split my card debt into a payment plan» med `bmad-build`, også #432 (planen skal telle i lånetaket og i nettogjelda for krisevarselet).

### Plan
- `git pull` på main (14 commits bak), og `bmad-help` for status.
- Fant ukommittert arbeid fra Pakke C-løkka i går kveld (sist endret 23:01) i worktreet `.claude/worktrees/story-7.8`, spec med status `in-progress`. Fortsatte derfra i stedet for å starte på nytt.
- Lagret arbeidet som WIP-commit, flettet inn main (8.10, tiltak D6/D7/E4) og bygde epic-7-konteksten på nytt med en subagent.
- Implementering ferdigstilt av en subagent etter specen, så review i tre lag (blind hunter, edge case hunter, verification gap), triage og rettelser.
- Spec: [spec-7-8-split-my-card-debt-into-a-payment-plan.md](../../.docs/implementation-artifacts/spec-7-8-split-my-card-debt-into-a-payment-plan.md)

### Resultat
- Gren `story/7.8-nedbetalingsplan`, commits `ce6958a0` (arbeid i gang), `9c7e375f` (main flettet inn), `32eda3c1`, `8a14ad3b`, `e46d5bf6`. Ikke pushet, ingen PR.
- Flettekonflikt: `tests/test_game_api.py` er delt i `tests/game_api/` på main, så `pay_payment_plan` i `VALID_ACTIONS` ligger nå i `tests/game_api/test_contract.py`.
- Story 8.10 la til krisehendelsene E-372–E-374. De fikk samme valgtekst `payment_plan: Del opp hele kortgjelden` som E-130–E-133. Dette står i specens Spec Change Log.
- Planen er bygget i `credit`: `plan.py`, `plan_view.py`, ledger-gjelden `payment_plan` med `move_debt`, sperret kort (`card_blocked`), førtidsinnfrielse (`pay_payment_plan`), og planen som gjeld i lånetak, nettogjeld, mål og årsaker (#432). Panelet `PaymentPlanPanel` ligger på /penger, og e2e-filen er `nedbetalingsplan.spec.ts`.
- Reviewen ga 19 funn: 8 rettet, 2 utsatt (deferred-work.md) og resten avvist med begrunnelse. Alt står i specens Review Triage Log. Rettelsene:
  - avdraget er minst 1 kr (et kortsaldo på 1–5 kr ga 0 kr og 500 neste måned);
  - T-792 har ny ordlyd;
  - fokus etter innbetaling går til planens overskrift;
  - `quit_job` i e2e sendes bare med jobb;
  - nye tester for kostnadene og måned 60;
  - en kommentar i Bank.tsx.
- Verifisert:
  - backend 780 passed (credit, ledger, kernel, savings_cover, crisis_month, upcoming, money);
  - ruff, format og lint-imports rene;
  - `content check` exit 0;
  - frontend typecheck og lint grønne, vitest credit 77 passed;
  - DB-testene `tests/game_api` og `test_seed.py` mot lifemode-db-1: 188 passed og 1 ustabil (se #469).
- `sprint-status.yaml` er ikke rørt, fordi specen sier det. Status settes i en egen status-PR, som før.
- PR-en skal ha `Closes #432` og vise til #426 (D20-utløseren er utsatt dit).
- Etter `/code-review high` (kl. 09): brukeren valgte å rette funn 11 i 7.8. Avdragene telles bare til måned 60, og den nye teksten T-795 sier at resten blir gjeld når du fyller 20. Commits `684b8ee8` og `ab610c6f` (triage-loggen). Backend 984 passed; ruff, format og lint-imports er rene. #467 er snevret inn til forbrukslånet.
- Pushet og PR #474 åpnet (kl. 10:35). Nettlesertesten feilet først i CI: en krise i måned 54 gir «i 6 måneder», men testen forventet alltid 12. Testen regner nå `min(12, 60 − måneden)` (`dabc9d9f`). Etter det er CI grønn med 87 bestått, `nedbetalingsplan.spec.ts` på første forsøk.

### Åpne punkter
- Nettlesertesten `nedbetalingsplan.spec.ts` kjører og består i CI, men dekker bare Chromium (#466)
- Forbrukslån tatt sent viser avdrag etter måned 60; planen er rettet (#467)
- «igjen hver måned» trekker ikke fra lånenes avdrag (#468)
- Ustabile databasetester i `tests/game_api` (#469)
- Godkjenn utkast-tekstene T-780–T-795 og valget «Del opp hele kortgjelden» (#470)
- D20-utløseren for nedbetalingsplanen følges i #426
