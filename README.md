# G13 — PromptSquad

Gruppeprosjekt i **IBE160 Programmering med KI** ved Høgskolen i Molde, høsten 2026 (15 studiepoeng).

Repoet inneholder gruppens applikasjon og dokumentasjon av utvikling, testing og kvalitetssikring med KI.

## Medlemmer

- Magnus O Dahl
- Sara Eggen
- Sara H Naess
- Nora Ring

Nora Ring var med i starten, men gikk ut av gruppa underveis, og har derfor ingen commits.

## Appen: LifeMode

LifeMode er et spill om liv og penger for 15–20-åringer i Norge. Spilleren lever fem år av et liv, noen minutter om gangen, og hvert valg får følger senere. Spillet bruker norske regler og tall for 2026, som BSU, frikort, kreditt først fra 18 og mopedlappen fra 16. Trivselen teller også, så å bli rik for enhver pris gir en hul seier. Første versjon har ingen KI. En motor regner ut alle tallene, og hendelsene er skrevet på forhånd.

Skjermbildene er tatt av testspillerne (se [Testspillere](#testspillere)). På mobil, fra venstre: hjemskjermen i juni som 17-åring, en hendelse med to valg, banken, månedsplanen med kveldene og jobben.

<p>
  <img src="docs/skjermbilder/hjem-mobil.png" alt="Hjemskjermen på mobil: Ola i speilet i juni som 17-åring, med knappen «Fortsett til juli»" width="19%">
  <img src="docs/skjermbilder/hendelse-mobil.png" alt="En hendelse på mobil: reklamen i musikkappen, med valgene «Ta Premium» og «Beholde gratisversjonen»" width="19%">
  <img src="docs/skjermbilder/penger-mobil.png" alt="Banken på mobil: brukskontoen, sparekontoen med rente og hva som kommer neste måned" width="19%">
  <img src="docs/skjermbilder/plan-mobil.png" alt="Månedsplanen på mobil: fire ledige kvelder i juni" width="19%">
  <img src="docs/skjermbilder/jobb-mobil.png" alt="Jobben på mobil: butikkmedarbeider med faste timer og lønn for juni" width="19%">
</p>

På desktop: hjemskjermen med meldingene, året med pengene inn og ut per måned, og en av de fire sluttene.

<p>
  <img src="docs/skjermbilder/hjem-desktop.png" alt="Hjemskjermen på desktop: sidemenyen, månedens tall og meldingene på mobilen til høyre" width="32%">
  <img src="docs/skjermbilder/aaret-desktop.png" alt="Året på desktop: stolpediagram over pengene inn og ut for hver måned" width="32%">
  <img src="docs/skjermbilder/slutt-desktop.png" alt="Sluttskjermen på desktop: «Økonomien holdt ikke» som 20-åring" width="32%">
</p>

**Status (15.12.2026):** Epic 2–9 er ferdige, så hele livet fra 15 til 20 år kan spilles lokalt, med årsslutt og fire mulige slutter. Det som leveres, er første versjon (V1), uten KI i spillet. Epic 1 er også ferdig, men med et avvik: demomiljøet (Story 1.9) kjører, og gruppa valgte 15.12.2026 å ikke måle resten av sjekklisten for det, fordi playtesten er avlyst ([#92](https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring/issues/92), se [`spike-results.md`](docs/playtest/spike-results.md)). Playtesten og de manuelle testene på telefon og med skjermleser er ikke kjørt (se [Tester og sjekker](#tester-og-sjekker-for-utviklere)). Story 10.6 gjenstår, fordi den tar ned demomiljøet etterpå. KI som spillmester hører til V2 og er ikke med i leveringen.

## Endret fra proposal

Den godkjente proposalen er [product briefen slik faglæreren leste den 06.10.2026](.docs/planning-artifacts/briefs/brief-Ibe160-prosjektmappe-2026-09-17/proposal-approved-2026-10-06.md). Under står de største forskjellene mellom den og appen som leveres. Hele lista, med begrunnelsen for hver endring, står i PRD-addendumet under [Changes from the proposal](.docs/planning-artifacts/prds/prd-IBE160-G13-2026-10-22/addendum.md#changes-from-the-proposal).

- **KI-genererte hendelser er flyttet til V2.** Proposalen hadde hendelser og dilemmaer laget av KI, og en sjekk av KI-svarene før spilleren ser dem (punkt 3 og 4 under «In»). Faglæreren rådet gruppa til å bygge motoren og et bibliotek med forhåndsskrevne hendelser først, så spillet virker uten KI. Gruppa avgjorde 22.11.2026 at KI kommer i en senere versjon ([#39](https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring/issues/39), A-26 i [PRD-en](.docs/planning-artifacts/prds/prd-IBE160-G13-2026-10-22/prd.md#9-assumptions)). Første versjon bruker derfor forhåndsskrevne hendelser og en deterministisk motor, og et helt liv kan spilles uten ett eneste KI-kall (F6 i [PRD §7.3](.docs/planning-artifacts/prds/prd-IBE160-G13-2026-10-22/prd.md#73-functional-criteria)). V2 er påbegynt på en egen gren, [`v2/ai-spillmester`](https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring/tree/v2/ai-spillmester), men ikke fullført: grenen har designnotatet og planen (Epic 11), og ingen kode. Den er ikke en del av V1 og er ikke merget til `main` ([#594](https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring/pull/594)).
- **Playtesten blir ikke kjørt før innleveringen.** Proposalen skulle måle suksesskriteriene i en playtest med 10–20 testere før leveringen i desember. Vi rakk den ikke. Vi brukte mye tid på research og PRD-en, og trodde at selve byggingen skulle gå fortere enn den gjorde. Vi undervurderte både hvor lang tid det ville ta å bygge løsningen, og hvor mye arbeid vi selv måtte gjøre underveis (human in the loop). Da tiden ble knapp, valgte vi å gjøre ferdig resten av appen: epicene, testene og kvalitetssikringen. Suksesskriteriene fra proposalen er derfor ikke målt. Dette ble en viktig lærdom for oss, og vi skriver mer om den i refleksjonsrapporten. Beslutningen ble tatt ved correct course 14.12.2026 ([#568](https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring/issues/568), [PR #578](https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring/pull/578)).
- **Sluttspillet er med.** Proposalen holdt vinnerbetingelsen, trivselsmåleren og sluttene utenfor første versjon («Out» og «Next»). Appen har tre livsmål, trivsel og fire slutter (FR-9, FR-33, FR-41). Gruppa avgjorde det 03.11.2026 ([#19](https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring/issues/19)), fordi god pengestyring ikke bare handler om å tjene mest mulig.
- **Innlogging er med.** Proposalen hadde ingen innlogging. Et liv fra 15 til 20 tar mer enn én økt, så spilleren må kunne komme tilbake, også på en annen enhet. Derfor har appen innlogging med e-post, passord og kallenavn.
- **Færre livsområder.** Etter råd fra faglæreren har første versjon fem pengemekanismer: lønn, sparing, faste kostnader, kreditt fra 18 og uventede utgifter. Utdanning, studielån, flytting og husleie er flyttet til senere ([PRD §4.3](.docs/planning-artifacts/prds/prd-IBE160-G13-2026-10-22/prd.md#43-later-or-left-out)). Spilleren eier ingen bil: den billige bilen som blir dyr å reparere, er byttet ut med mopeden, og med lappen kan spilleren låne foreldrenes bil (FR-29, FR-30).
- **Fire spillområder.** Gruppa la til månedsplanen med aktiviteter, mobilen med meldinger, jobbvisningen og pengevisningen 10.11.2026, for å gi mer spill og mindre quiz.

## Kjør appen

Du trenger bare [Docker](https://docs.docker.com/get-docker/) med Compose v2, altså kommandoen `docker compose` (ikke den gamle `docker-compose`). Helsesjekkene i [`compose.yaml`](compose.yaml) bruker `start_interval`, som krever Docker Engine 25 eller nyere ([Dockerfile-referansen](https://docs.docker.com/reference/dockerfile/#healthcheck)) og Compose 2.24.0 eller nyere ([v2.24.0](https://github.com/docker/compose/releases/tag/v2.24.0)). Docker Desktop 4.27.0 eller nyere har begge ([release notes](https://docs.docker.com/desktop/release-notes/#4270)). Ingen `.env`, nøkler eller passord.

På Windows: noen filer under `.docs/` har lange stier, så `git clone` stopper med `Filename too long` hvis mappa du kloner inn i, har en lang sti (over rundt 60 tegn, for eksempel under OneDrive). Kjør `git config --global core.longpaths true` først, eller klon til en kort sti som `C:\IBE160`.

```sh
git clone https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring.git
cd G13-dahl-eggen-naess-ring
docker compose up
```

Første gang tar det noen minutter å bygge. Når loggen viser `Application startup complete`, åpner du **<http://localhost:8080>**.

- Helsesjekk: <http://localhost:8080/api/health> svarer `{"status":"ok"}` når databasen svarer.
- API-dokumentasjon: <http://localhost:8080/docs> (bare lokalt).
- Stopp: `Ctrl+C`, eller `docker compose down` hvis du startet med `docker compose up -d`.
- Nullstill databasen: `docker compose down -v` sletter alle data. Neste `docker compose up` starter tomt.
- Opptatt port: stopper oppstarten med `ports are not available` eller `port is already allocated`, bruker et annet program porten. På Windows kan det også stå `access a socket in a way forbidden by its access permissions`. Se hvilken port feilmeldingen nevner, og velg en annen:

  | Porten som er opptatt | Mac, Linux og Git Bash | PowerShell |
  |---|---|---|
  | 5432 (ofte en annen Postgres) | `DB_PORT=5433 docker compose up` | `$env:DB_PORT=5433; docker compose up` |
  | 8080 | `PORT=9090 docker compose up`, og åpne <http://localhost:9090> | `$env:PORT=9090; docker compose up`, og åpne <http://localhost:9090> |

  I PowerShell gjelder verdien til du lukker vinduet.
- Glemt passord: lokalt sendes ingen e-post. E-posten med lenken havner i backend-loggen som en linje merket `[email:mock]`. Lenkene i loggen, den nyeste sist, får du med `docker compose logs backend | grep -o 'http[^"\\]*nytt-passord#token=[A-Za-z0-9_-]*'`, eller i PowerShell med `docker compose logs backend | Select-String -Pattern 'http[^"\\]*nytt-passord#token=[A-Za-z0-9_-]*' -AllMatches | ForEach-Object { $_.Matches.Value }`. Åpne den nyeste i nettleseren. Lenken virker én gang, i 60 minutter. Du kan også lage en lenke direkte med `docker compose exec backend python -m app.cli reset-link <e-post>`, slik teamet gjør i testperioden.

Slik er appen satt sammen: Caddy tar imot alt på port 8080 og sender `/api/*` til backenden (FastAPI) og resten til frontenden (Next.js). Backenden bruker Postgres 17 og kjører databasemigreringene selv før den starter. Alle innstillingene står i [`.env.example`](.env.example).

**Spill i nettleseren:** det samme oppsettet kjører som et demomiljø på Vercel, Railway og Supabase, på **<https://g13-dahl-eggen-naess-ring.vercel.app>**. Playtesten ble ikke kjørt før innleveringen (#568), så bare e-postadresser teamet har lagt inn på forhånd, kan lage bruker der: teamets egne og faglærerens. Står adressen din på lista, trykker du «Lag bruker», skriver adressen og velger et passord selv. Demomiljøet sender ingen e-post, så har du glemt passordet, må teamet lage en ny lenke til deg. Testspillerne under finnes bare når du kjører appen lokalt. Alle andre kan spille hele spillet lokalt med `docker compose up`, som beskrevet over. Hvordan den settes opp og driftes, står i [`docs/playtest/runbook.md`](docs/playtest/runbook.md), og hva som er målt der og hva som ikke er det, i [`docs/playtest/spike-results.md`](docs/playtest/spike-results.md).

### Testspillere

Når `docker compose up` starter, lager backenden testspillerne som mangler, så du kan se spillet midt i et liv uten å spille fra januar. Alle har passordet **`testspiller`**. De lages ved å spille livet fra måned 1 gjennom den vanlige spillmotoren, aldri ved å skrive tilstand rett i databasen (Story 2.9). Det skjer bare lokalt og i CI, aldri i playtesten. Testspillerne lages i bakgrunnen mens appen allerede svarer, så de første minuttene etter oppstart kan noen av dem mangle ennå. Når `docker compose logs backend` viser `seed: finished in … s`, finnes alle. En testspiller kan logges inn på først når livet dens er spilt ferdig. Stoppes stacken før det, spilles livet på nytt fra måned 1 ved neste oppstart. Oppstarten rører aldri en testspiller som er ferdig, så et liv du har spilt videre på, beholdes. En database som ble seedet før denne rettelsen (12. desember 2026), kan likevel ha en testspiller som står fast i en tidlig måned: den gamle seeden ga passordet før livet var spilt, så den regnes som ferdig. Det retter du med `docker compose exec backend sh -c "python -m app.cli clear-game-data && python -m app.cli seed"` (sletter ALLE liv) eller `docker compose down -v`.

Når du logger inn som en testspiller, kommer du først til «Hei igjen». Trykk «Fortsett i …» for å komme til måneden.

For sensor og testing i nettleseren (spiller det nyeste innholdsbiblioteket, så tallene kan endre seg når innholdet endres). De spiller som en forsiktig spiller: de tar deltidsjobben og velger det første de har råd til på brukskontoen, ellers det første som er gratis, så pengene ikke går tomme (D5 i retrospektiven for Epic 4, #368):

| E-post | Tilstand |
|---|---|
| `midt-i-livet@lifemode.test` | Måned 30 (juni, 17 år), på hjemskjermen |
| `hendelse-venter@lifemode.test` | April det første året, en hendelse venter på et valg |
| `siste-maned@lifemode.test` | Måned 60 (desember, 19 år), siste måned |
| `nesten-18@lifemode.test` | Måned 36 (desember, 17 år), deltidsjobb og fast lønn, uten kredittkort. Gå videre forbi årsslutten, trykk «Fortsett til januar», svar på hendelsen som kommer, og åpne Penger for å ta kortet (Story 7.1) |
| `i-gjeld@lifemode.test` | Mai som 16-åring (måned 17), uten jobb og med brukskontoen i minus. Trykk «Fortsett til juni» og så «Fortsett likevel», så kommer krisemåneden (Story 7.7) |

For CI og Vitest (spiller faste valg på testinnholdet `config/test-v1` og `library/test-v1`, så tilstanden er nøyaktig den samme hver gang; kallenavn `Mak`):

| E-post | Tilstand |
|---|---|
| `ci-ny@lifemode.test` | Ingen liv ennå, velger livsmål |
| `ci-start@lifemode.test` | Livsmål valgt, velger utseende |
| `ci-gave@lifemode.test` | Utseende valgt, pengegaven venter |
| `ci-resultat@lifemode.test` | Pengegaven valgt, resultatet i januar |
| `ci-stille@lifemode.test` | Februar, en rolig måned |
| `ci-hendelse@lifemode.test` | April, en hendelse med ett låst valg venter |
| `ci-hendelse-valgt@lifemode.test` | April, etter valget i hendelsen |
| `ci-oppfolger@lifemode.test` | Oktober, Jonas gjør opp: en oppfølger av valget i juli venter, med «Tidligere valg» (#427). Raden i banken kommer når du har svart |
| `ci-kort@lifemode.test` | Januar som 18-åring (måned 37), deltidsjobb og fast lønn, uten kredittkort. Sparepengene står i BSU-en (#413) |
| `ci-aarsslutt@lifemode.test` | Desember det første året, årsslutten |
| `ci-krise-i-desember@lifemode.test` | November som 17-åring (måned 35), brukskontoen i minus: krisen kommer i desember, og årsslutten kommer etter at krisen er over (#579) |
| `ci-krise-i-januar@lifemode.test` | Desember som 17-åring (måned 36), brukskontoen i minus: årsslutten kommer før hjemskjermen, og krisen kommer i januar (#579) |
| `ci-siste@lifemode.test` | Måned 60, siste måned |
| `ci-ferdig@lifemode.test` | Livet er ferdig |

#### Ved hver slutt

Åtte testspillere står i måned 59 (november, 19 år) uten noe som venter, én for hver av de fire sluttene i hvert sett (Story 10.5). Trykk «Fortsett til desember». Kommer det en krise, velger du «Ikke gjør noe nå»; kommer det en hendelse, velger du det første valget du kan ta. Advarer spillet om minus, trykker du «Fortsett likevel». Fortsett så til «Se hvordan det gikk», og du ser slutten uten å spille et helt liv. Det er slik testene spiller de siste månedene. Velger du noe annet i desember, kan slutten bli en annen (for eksempel kan hjelp fra familien redde «Tap»). Sensor-spillerne spiller det nyeste innholdet, så kronebeløpene kan endre seg, men testene sjekker at slutten er den samme. CI-spillerne spiller faste valg på testinnholdet (kallenavn `Mak`), og Playwright sjekker de fire sluttskjermene med dem.

| Slutt | Sensor | CI | Slik er livet spilt |
|---|---|---|---|
| Ekte seier | `slutt-ekte-seier@lifemode.test` (Sofie) | `ci-slutt-ekte-seier@lifemode.test` | Mål «Ingen gjeld og en buffer», forsiktig spiller med deltidsjobb, og tar alle vaktene arbeidsgiveren tilbyr på ledige kvelder |
| Hul seier | `slutt-hul-seier@lifemode.test` (Henrik) | `ci-slutt-hul-seier@lifemode.test` | Mål «Spare til noe stort», forsiktig spiller med deltidsjobb, lite forbruk, alle vaktene, ja til alle tilbud fra arbeidsgiveren og spør om flere timer: pengene er der, trivselen er under målet |
| Målet ikke nådd | `slutt-ikke-naadd@lifemode.test` (Ida) | `ci-slutt-ikke-naadd@lifemode.test` | Mål «Spare til noe stort», forsiktig spiller med deltidsjobb og ikke noe mer |
| Tap | `slutt-tap@lifemode.test` (Lars) | `ci-slutt-tap@lifemode.test` | Mål «Spare til noe stort», det første valget og ingen jobb: brukskontoen er under 0 i november og desember |

Alle har passordet **`testspiller`**. CI-spillernes valg ligger i `backend/app/features/year/seed_actions/`, tatt opp fra regelen, aldri skrevet for hånd. Endrer motoren eller testinnholdet seg så en av dem ikke lenger treffer, tar du dem opp på nytt med `cd backend && uv run python -m tests.test_ending_players`, oppdaterer `CI_TARGETS` i `ending_players.py` og dumper fixturene på nytt (se under).

Kommandoer (lokalt med `docker compose exec backend …`, eller fra `backend/` med `APP_ENV` og `DATABASE_URL` satt som for testene). En kjede med `&&` kjører du i containeren som `docker compose exec backend sh -c "python -m app.cli clear-game-data && python -m app.cli seed"`; ellers gjelder `exec` bare den første kommandoen:

```sh
python -m app.cli seed --if-empty        # lager testspillerne som mangler eller ikke ble ferdige, ellers ingenting (det entrypoint kjører)
python -m app.cli seed                   # det samme, og spiller livet på nytt for en testspiller uten liv
python -m app.cli clear-game-data && python -m app.cli seed   # sletter ALLE liv og hvilke «Forenklet»-merknader som er sett, også dine egne, og spiller testspillernes liv på nytt
```

`dump-view-fixtures` kjører du fra `backend/` på din egen maskin, ikke i containeren: der finnes ikke `frontend/`, så filene havner ingen nyttig plass.

Vitest-fixturene i `frontend/src/shared/test/fixtures/views/` er dumpet fra CI-spillerne, og `backend/tests/test_seed.py` feiler når de er utdaterte. Endrer du motoren eller visningen så en CI-spiller endrer seg, lager du dem på nytt fra `backend/` på din egen maskin, mot den lokale databasen (livene spilles på nytt med den nye motoren): `uv run python -m app.cli clear-game-data && uv run python -m app.cli seed && uv run python -m app.cli dump-view-fixtures`, og committer filene. `clear-game-data` sletter alle liv i den databasen, også ditt eget, og hvilke «Forenklet»-merknader kontoene har sett; kontoene beholdes.

### Tester og sjekker (for utviklere)

**Ikke testet for hånd:** Planen var å gå gjennom hovedflyten for hånd på iPhone, Android, nettbrett og laptop, med bare tastatur og med skjermleser, og å måle farten på en telefon (Story 10.4). Det rakk vi ikke, og gruppa droppet det 15.12.2026 ([#484](https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring/issues/484)). Playwright kjører i stedet hovedflytene i Chromium, WebKit og Firefox på fire skjermbredder, med axe for tilgjengelighet. Det erstatter ikke ekte telefoner eller en skjermleser. Skjemaet med det som ikke er sjekket, er [`manual-checks.md`](frontend/e2e/manual-checks.md).

Kommandoene i denne delen er skrevet for Mac, Linux og Git Bash. På Windows kjører du dem i Git Bash, som følger med [Git for Windows](https://gitforwindows.org/), ikke i PowerShell. Byttet du databaseport over, skriver du `export DB_PORT=5433` først.

Backend-sjekkene trenger Python 3.12 (se `backend/pyproject.toml` og `backend/.python-version`, og uv henter den selv hvis den mangler), [uv](https://docs.astral.sh/uv/) og Postgres fra compose (`docker compose up -d db`). Databaseadressen er `127.0.0.1` og ikke `localhost`: compose åpner databaseporten bare på IPv4, og på Windows prøver `localhost` IPv6 først, så helsesjekken i testene kan bruke opp tidsgrensen sin:

```sh
cd backend
uv sync --locked
uv run ruff check && uv run ruff format --check && uv run lint-imports
APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:${DB_PORT:-5432}/lifemode uv run pytest -n auto --dist load --ignore=tests/test_month_p90.py
APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:${DB_PORT:-5432}/lifemode uv run pytest tests/test_month_p90.py -s
```

`-n auto` kjører testene i like mange prosesser som maskinen har kjerner (pytest-xdist), og `--dist load` fordeler dem test for test. Hver prosess får sin egen testdatabase (`lifemode_test_gw0`, `lifemode_test_gw1` og så videre, og `lifemode_test_seed_gw0` for seed-testene). Hele suiten tar da rundt 1 minutt og 15 sekunder i stedet for 6 minutter på en maskin med 16 kjerner. En test må derfor ikke avhenge av at en annen test i samme fil har kjørt før den. Tidsgrensen for måneden kjører du for seg, siden den måler tid og ikke skal dele maskinen med andre tester. Testene hasher passord med bcrypt-kost 4 i stedet for appens 12 (`TEST_BCRYPT_ROUNDS` i `tests/conftest.py`), så en test som lager en bruker ikke bruker et kvart sekund på det.

Ny databasemigrering (alle tabeller får RLS med `enable_rls`, se malen i `backend/migrations/script.py.mako`):

```sh
cd backend
APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:${DB_PORT:-5432}/lifemode \
  uv run python -c "from alembic import command; from migrations.config import make_alembic_config; command.revision(make_alembic_config(), message='kort beskrivelse', autogenerate=True)"
```

`autogenerate=True` sammenligner modellene med databasen og trenger derfor `APP_ENV` og `DATABASE_URL` (og en database på nyeste migrering, `python -m app.cli schema upgrade`). Uten den lager kommandoen en tom revisjon. Filen havner i `backend/migrations/versions/`.

Innholdet (spilltall og hendelser) ligger som YAML i [`content/`](content/). Innholdssjekken leser alle versjonene og feiler på alle skjemafeil. Så spiller den seedede liv på hvert spillbibliotek (FR-58): referanseløpet, de uforsiktige løpene og variasjonsparene, og skriver rapportene. Sjekken feiler også når et åpent valg vises som mulig, men motoren nekter det. De andre portene gir bare advarsler så lenge versjonen ikke er frosset:

```sh
cd backend
uv run python -m app.cli content check             # med seedede løp, om lag 10 s
uv run python -m app.cli content check --no-runs   # bare innholdet og bibliotekportene
uv run python -m app.cli content fingerprint       # fingeravtrykket til manifestet når en versjon fryses
```

Testene lager og migrerer sin egen database, `lifemode_test` (eller én per prosess med `-n auto`). Endrer du API-et, lager du `openapi.json` på nytt med `APP_ENV=ci DATABASE_URL=… uv run python -m app.cli openapi --output ../openapi.json`. CI kjører de samme sjekkene på hver PR.

Tidsgrensen for måneden (NFR-9) er et eget CI-steg, «Month p90 bound (NFR-9)»: `uv run pytest tests/test_month_p90.py -s` spiller et helt liv med fast seed og feiler når p90 for de 60 `continue`-kallene er over `MONTH_P90_BOUND_MS` (standard 200 ms, under budsjettet på 300 ms), eller når én måned alene er over 300 ms. På en treg maskin hever du grensen i skallet, for eksempel `MONTH_P90_BOUND_MS=299 uv run pytest tests/test_month_p90.py` (pytest leser ikke `.env`). 299 er taket: grensen ligger i `Settings`, så en høyere verdi gjør at backenden ikke starter, og da feiler alle testene. En vanlig `uv run pytest` lokalt kjører også denne testen, siden det bare er CI som hopper over den i det andre steget. Vil du hoppe over den lokalt, legger du til `--ignore=tests/test_month_p90.py`.

#### Frontend

Frontend-sjekkene trenger Node 24 (`cd frontend && npm ci`):

```sh
cd frontend
npm run lint && npm run lint:selftest && npm run format:check && npm run stylelint
npm run typecheck && npm run tokens:check && npm run api:check && npm test
```

- `npm run lint` er ESLint med importsonene mellom `app`, `features` og `shared`, forbudet mot `fetch` utenfor `src/shared/api/` og forbudet mot farger utenfor `tokens.css`. `npm run lint:selftest` planter ett brudd av hver sort i en kopi av `src/` og sjekker at hvert blir fanget.
- `src/shared/styles/tokens.css` lages fra frontmatteren i [DESIGN.md](.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/DESIGN.md). Endrer du DESIGN.md, kjører du `npm run tokens` og committer fila. CI feiler hvis den er utdatert.
- `src/shared/api/schema.d.ts` er typene for API-et, laget fra `openapi.json`. Endrer du API-et, lager du `openapi.json` på nytt (se over), kjører `npm run api:types` og committer begge. CI feiler hvis en av dem er utdatert.
- `npm run e2e` kjører Playwright med axe i Chromium, WebKit og Firefox mot hele appen, så stacken må kjøre først: `docker compose up -d --build --wait`, så `npx playwright install` første gang. Noen av testene kopierer livet til en av testspillerne over (`copySeededLife`), så de må finnes i databasen og stå der de ble laget: en ny stack lager dem selv, i bakgrunnen, så vent til `docker compose logs backend` viser `seed: finished in … s` før du kjører e2e på en ny stack (CI gjør det samme). Har noen spilt videre som `ci-hendelse` eller `ci-resultat`, eller er livene fra før en motorendring, stopper testene og sier fra. Da lager du livene på nytt med `docker compose exec backend sh -c "python -m app.cli clear-game-data && python -m app.cli seed"`. Det sletter ALLE liv i databasen, også ditt eget. `seed` alene hjelper ikke, for den hopper over testspillere som har et liv. En annen adresse settes med `E2E_BASE_URL`. Én hel kjøring lager over 60 brukere, mens grensen er 60 nye brukere i timen fra samme nett. Start derfor stacken med høyere grense før du kjører e2e: `SIGN_UP_LIMIT_PER_HOUR=1000 docker compose up -d --build --wait` (i PowerShell: `$env:SIGN_UP_LIMIT_PER_HOUR=1000` først). CI gjør det samme. Appen selv beholder grensen på 60. Svarer appen allerede `429 rate_limited` på nye brukere, nullstiller du grensen uten omstart med `docker compose exec -T db psql -U lifemode -d lifemode -c "DELETE FROM auth_attempts WHERE kind = 'sign_up'"`. Startet du stacken under et annet prosjektnavn (`docker compose -p <navn> up …`), setter du `COMPOSE_PROJECT_NAME=<navn>` også når du kjører `npm run e2e` (i PowerShell: `$env:COMPOSE_PROJECT_NAME="<navn>"` først): noen tester skriver i databasen med `docker compose exec db` (for eksempel `copySeededLife` i `frontend/e2e/helpers.ts`), og uten navnet finner compose ikke databasen. Det samme gjelder kommandoen som nullstiller grensen over: sett variabelen, eller skriv `docker compose -p <navn> exec …`.

## Hvor finner du hva

Planleggingen ligger i `.docs/` og øktene i `.logs/`. Begge mappene starter med punktum, så de kan være skjult i filutforskeren.

| Hva | Hvor |
|---|---|
| Krav (PRD) | [prd.md](.docs/planning-artifacts/prds/prd-IBE160-G13-2026-10-22/prd.md) og [addendum.md](.docs/planning-artifacts/prds/prd-IBE160-G13-2026-10-22/addendum.md) |
| Regelsett v1 og regneeksemplene | [brief-addendum](.docs/planning-artifacts/briefs/brief-Ibe160-prosjektmappe-2026-09-17/addendum.md) |
| Arkitektur | [ARCHITECTURE-SPINE.md](.docs/planning-artifacts/architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md), [SOLUTION-DESIGN.md](.docs/planning-artifacts/architecture/architecture-IBE160-G13-2026-11-09/SOLUTION-DESIGN.md) og [diagrammer](.docs/planning-artifacts/architecture/architecture-IBE160-G13-2026-11-09/diagrams/) |
| UX: utseende og oppførsel | [DESIGN.md](.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/DESIGN.md) og [EXPERIENCE.md](.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/EXPERIENCE.md) |
| Epics og storyer | [epics.md](.docs/planning-artifacts/epics.md) og [diagrammer](.docs/planning-artifacts/epics-diagrams/) |
| Beslutninger | `.memlog.md` i hver planleggingsmappe, [PR-ene](https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring/pulls?q=is%3Apr) og [issuene](https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring/issues?q=is%3Aissue) |
| KI-øktene | [.logs/](.logs/), én mappe per gruppemedlem, og den første promptloggen i [arkiv/promptlogg](arkiv/promptlogg/) |
| Kvalitetssikring av planene | reviews og valideringsrapporter i hver planleggingsmappe, og [klarhetsgjennomgangen](.docs/planning-artifacts/readiness-review-2026-11-23/report.md) før epics |
| Tidligere runder | research, brainstorming, design thinking, skisser og UX-runde 2 i `.docs/`. De er beholdt som spor av prosessen |

### Koden og oppsettet

| Mappe eller fil | Hva |
|---|---|
| [`backend/`](backend/) | Backenden i Python og FastAPI. Hver del av spillet er en slice i `backend/app/features/` (for eksempel `account`, `life`, `money`, `year`), med migreringene i `migrations/` og testene i `tests/` |
| [`frontend/`](frontend/) | Frontenden i TypeScript og Next.js: sidene i `src/app`, spillets deler i `src/features` og det delte (API-klient, stiler, komponenter) i `src/shared`. Playwright-testene ligger i `e2e/` |
| [`content/`](content/) | Spilltallene (`config/`) og hendelsene og tekstene (`library/`) som YAML, én mappe per versjon: `v1` og testinnholdet `test-v1` |
| [`infra/`](infra/) | Caddy, som tar imot alt på port 8080: `Caddyfile`, `Dockerfile`, `entrypoint.sh` og oppsettet for lokalt og for det hostede miljøet i `modes/` |
| [`.railway/`](.railway/) | Railway-tjenestene for det hostede miljøet, skrevet som kode i TypeScript (Story 1.9) |
| [`.github/`](.github/) | CI og de andre arbeidsflytene i `workflows/`, og [PR-malen](.github/pull_request_template.md) |
| [`compose.yaml`](compose.yaml) | Hele appen lokalt med én kommando: Postgres, backend, frontend og Caddy |
| [`openapi.json`](openapi.json) | Beskrivelsen av API-et, laget fra backenden. Frontendens API-typer lages fra den |
| [`PRODUCT.md`](PRODUCT.md) | Et sammendrag av produktet for designverktøyet. PRD-en gjelder foran den |
| [`CLAUDE.md`](CLAUDE.md) | Reglene Claude Code følger i repoet: hvilke dokumenter som gjelder, storyarbeid og sesjonslogger |
| [`_bmad/`](_bmad/) | BMAD-oppsettet, med gruppas egne regler for byggeskillene i `_bmad/custom/` |
| [`.claude/`](.claude/) | Claude Code-oppsettet: de delte innstillingene og skillene, både BMAD-skillene og `sesjonslogg` |

## Slik jobber vi

- Vi planlegger og bygger med [BMAD](https://docs.bmad-method.org/) og Claude Code.
- Endringer går inn i `main` via pull requests. Fra første story merges ingenting på rød CI eller uten review: enten i GitHub (kommentarer eller godkjenning fra en annen i gruppa) eller live med gruppa, og etter en live-gjennomgang kan forfatteren merge selv (#132). Review-linja i [PR-malen](.github/pull_request_template.md) lenker reviewen eller sier «live med gruppa <dato>», og ingen merger sin egen PR før den er fylt ut (#241).
- Hver story bygges på sin egen gren. Commits og PR-tittel starter med `Story X.Y:`, og PR-en lister kravene storyen bygger (FR, NFR, AD, UX-DR) etter [PR-malen](.github/pull_request_template.md). Slik kan man følge et krav i [epics.md](.docs/planning-artifacts/epics.md) til storyen og videre til koden. Avviker koden fra planen, oppdateres planen i samme PR.
- Legger storyen til tekster i `content/library/`, reserverer du en egen rekke med tekst-ID-er (T-nummer) før byggingen starter, så to storyer ikke bruker de samme. Kommentarene på #294 er lista, også etter at saken er lukket: ta neste ledige rekke, skriv en kommentar der og før rekka inn i storyens spec.
- Ved merge (#243): har du merget `main` inn i grenen din, lager du `openapi.json` og `schema.d.ts` på nytt (se [Tester og sjekker](#tester-og-sjekker-for-utviklere)) i stedet for å løse konflikter i dem for hånd. Har to PR-er hver sin nye databasemigrering på samme `down_revision` (som regel med samme nummer), gir PR-en som merges sist sin migrering neste ledige nummer: den gir fila nytt navn (for eksempel `0006_….py`), retter `revision` og lar `down_revision` peke på migreringen som kom inn først. `test_single_alembic_head` i `backend/tests/test_schema.py` (kjøres med pytest og i CI) feiler hvis det er mer enn ett hode. I `deferred-work.md` beholder du begge sidene av en konflikt, og `uv.lock` lager du på nytt med `uv lock` i `backend/`. Endringen i `sprint-status.yaml` skal helst ligge i story-PR-en. Bygger en løkke flere storyer parallelt, holder det med én samlet status-PR for hele løkka når den er ferdig, så de parallelle PR-ene ikke får konflikter i fila (avgjort av gruppa 2026-12-13, #335, B3 i Epic 2-retroen). Ingen statuscommits rett på `main`. Før hver epic-retro kjører vi en herding-PR som lukker det som er klart av `sesjonslogg`-issuene.
- Hver KI-økt avsluttes med en sesjonslogg i `.logs/<bruker>/`. Det som gjenstår blir GitHub-issues med label `sesjonslogg`.

## Vurdering

- [Sensorveiledning del 1](docs/sensorveiledning/sensorveiledning-ibe160-del1.md) – hva sensor vurderer i del 1 (applikasjon og prosess, 70 %). Originalen ligger som [PDF](docs/sensorveiledning/sensorveiledning-ibe160-del1.pdf).
