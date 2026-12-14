# README mot sensorveiledningen

## 2026-12-14 kl. 22:10 — Myggsaa

### Oppgave
Dahl ba om status i BMAD (bmad-help) og om en sjekk av hva repoet mangler mot sensorveiledningen for del 1. Dahl ville også tilbake til `main`. Alt som måtte rettes skulle gjøres av subagenter. README skulle forklare at Nora gikk ut av gruppa, og at gruppa ikke rakk playtesten på grunn av tiden og derfor brukte tiden på å gjøre ferdig resten av appen.

### Plan
- bmad-help: V2-status. #589 er merget inn i `v2/ai-spillmester`, og neste steg der er docs-PR-en #590.
- Bytte til `main` og gå gjennom repoet mot de sju kriteriene i `docs/sensorveiledning/sensorveiledning-ibe160-del1.md`: README, `.gitignore`, hemmeligheter, byggefiler, CI, issues, commit-historikk og proposal mot levert app.
- Funn: proposalen lovet KI og en playtest, men README forklarte ikke avviket. I tillegg var statuslinja utdatert (01.12), README manglet skjermbilde, kodemappeoversikt og versjoner, og CI for siste commit på main var avbrutt.
- Tre subagenter jobbet parallelt: README-PR i en egen worktree, skjermbilder med Playwright og ny CI-kjøring på main.

### Resultat
- **PR #595** (`docs/readme-sensor`, ikke merget), https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring/pull/595:
  - Commit 723163af gjør README-endringene:
    - Statuslinja er oppdatert per 14.12.
    - Ny del «Endret fra proposal»: KI flyttet til V2 (#39, A-26). Playtesten blir ikke kjørt fordi vi ikke rakk den i tide og brukte tiden på epicene, testene og kvalitetssikringen (#568, PR #578). Sluttspill, innlogging, færre livsområder og de fire spillområdene er også med.
    - Ny setning om at Nora gikk ut av gruppa underveis.
    - Ny tabell «Koden og oppsettet».
    - Versjonene for Docker Compose v2 og Python 3.12.
  - Commit 2c7e6de9 legger inn `docs/skjermbilder/hjem-mobil.png` (390×844, skala 2) og `hjem-desktop.png` (1440×900). Testspilleren `midt-i-livet`, juni som 17-åring. Bildene er sett og ser riktige ut.
- **CI på main:** kjøring 49377872950 for f971d979 ble avbrutt. Forsøk 2 er grønt i alle fire jobbene (Railway IaC, Frontend, Backend, Compose smoke test).
- Skjermbilde-agenten startet Docker Desktop og stacken med `DB_PORT=55432`, fordi port 5432 var blokkert. Etterpå stoppet den stacken med `docker compose stop`.
- Det var ellers i orden: ingen hemmeligheter, byggefiler eller avhengigheter i repoet, `.gitignore` er god, og `.env.example` finnes.

### Åpne punkter
- Minsteversjonene for Docker i README har ingen kilde og må sjekkes (#596).
- Statuslinja må oppdateres når #578 er merget, og playtest-punktet utdypes ut fra dokumentet Dahl sender om tidsutfordringen (#597).
- PR #578 (playtesten avlyst) må merges før innleveringen. Ellers sier PRD-en på main fortsatt at playtesten kjøres (#568).
