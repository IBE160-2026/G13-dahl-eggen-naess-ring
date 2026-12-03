# Herding: sju sesjonslogg-issues

## 2026-12-04 kl. 00:34 — sarahnaess

### Oppgave
Etter at 2.3 (#209) og 1.8 (#191) var merget: lag en egen gren og løs de åpne sesjonslogg-issuene som ikke hører til en story. Det gjelder #185 (login-race), #184 (cookie på avviste spillforespørsler) og #194 (beløp i spilltekster), pluss andre relevante småissues.

### Plan
- `bmad-help` for å finne status: epic 1 mangler bare 1.9, og 2.4 er neste story. Herdingen tas før 2.4.
- `bmad-build` på grenen `herding/sesjonslogg-issues`. Valgt: alle sju issuene (#185, #184, #194, #210, #198, #186, #168) i én spec og én PR, med underagenter.
- Spec: [spec-gh-185-herding-sesjonslogg-issues.md](../../.docs/implementation-artifacts/spec-gh-185-herding-sesjonslogg-issues.md). Beslutninger: #210 får en synlig statuslinje («Venter på svar …», «Henter kallenavnet …»). Specen er på ca. 2 000 tokens, og det ble godtatt.
- Implementasjonen ble gjort av en underagent. Review med tre uavhengige lag: blind, edge case og hull i verifiseringen.

### Resultat
- 14 commits på `herding/sesjonslogg-issues`, pushet. PR #217 lukker de sju issuene ved merge:
  - første runde: `19c2ffd`, `7da686b`, `ec94bcf`, `5bd13c2`, `98f3006`, `3ecf7f4`, `9ba2623`
  - rettinger etter review: `66151f8`, `6385765`, `44b71bd`, `215485b`, `5afc46d`, `2c3f659`
  - specen: `9831642`
  - Commit-meldingene har `Closes #N`.
- Rettet per issue:
  - **#185:** innloggingen låser `users` og leser hashen på nytt etter bcrypt. En test sjekker låserekkefølgen.
  - **#184:** den fornyede cookien følger med på `AppError`-avvisninger, men ikke på `not_logged_in`.
  - **#194:** beløpsregelen dekker kr, kroner og NOK, «500,-», millioner, tusenskilletegn og tall med 5 eller flere sifre.
  - **#210:** statuslinjen og `aria-describedby` er på plass, og raden sier også fra når den første spillsjekken feiler. Den siste delen var ditt valg i reviewen.
  - **#198 og #186:** de manglende testene er lagt til.
  - **#168:** AD-1 er utvidet med flere moduler og forbud mot `uuid4`/`uuid1`.
- Kilder oppdatert: spine AD-1 og `.memlog.md`, EXPERIENCE.md («Menu waiting»), spec-1-4 og spec-1-10 (Spec Change Log), og `deferred-work.md` (punktene er merket løst).
- Review: 16 funn. 2 var feil, 5 ble avvist som lave, og resten ble rettet. Triage-loggen står i specen.
- PR #217 er merget til `main` (`bbd6450`) etter grønn CI (Backend, Frontend og Compose smoke test). De sju issuene er lukket.
- Verifisert: backend 810 tester, ruff, format, lint-imports (4 kontrakter) og content check. Frontend 264 tester, lint, format, stylelint og typecheck. Alt er grønt.

### Åpne punkter
- Den innebygde `open()` er ikke forbudt i motorpakkene (#216).
