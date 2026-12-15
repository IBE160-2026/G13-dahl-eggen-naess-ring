# Runbook: playtestmiljøet

Slik settes playtesten opp, driftes og tas ned (Story 1.9, AD-10, AD-12, AD-14, AD-15). Resultatene fra hosting-spiken (#92) skrives i [`spike-results.md`](spike-results.md).

*(2026-12-14, #568)* Ingen playtest. Miljøet kjører som demomiljø på Railway Free, uten testere. Stegene for Hobby-planen, bruksgrensene og reserveløsningen for databasen oppdateres når resten av spiken er kjørt (#92). Det som er målt til nå, står i `spike-results.md`.

Ingen hemmeligheter, ekte testeradresser eller prosjekt-ID-er skal inn i repoet, i en PR eller i en logg. Hemmelighetene ligger i Railway, Vercel og GitHub, og i passordhvelvet til teamet.

## Oversikt

```text
nettleser -> Vercel (Next.js, /api-proxy med x-origin-secret, fra1)
          -> Railways edge -> caddy (CADDY_MODE=playtest, EU West)
          -> backend (ingen offentlig adresse, backend.railway.internal:8000)
          -> Supabase Postgres 17 (Frankfurt, session pooler)
```

| Hva | Hvor i repoet |
|---|---|
| Caddy, begge modusene og vakten i entrypointen | `infra/Caddyfile`, `infra/modes/`, `infra/entrypoint.sh`, `infra/Dockerfile` |
| Railway-tjenestene som kode | `.railway/railway.ts` (+ `package.json`) |
| Vercels `/api`-rute og region | `frontend/vercel.json` |
| Den daglige sjekken | `.github/workflows/daily-check.yml` |
| Alle innstillingene | `.env.example` |

Playtesten deployer fra grenen `playtest`. Den tar bare imot merger fra `main`.

## Det du trenger

- Tilgang til Railway-prosjektet (Hobby), Vercel-prosjektet (Hobby) og Supabase-prosjektet (Free).
- [Railway CLI](https://docs.railway.com/cli) 5.77.1 eller nyere, innlogget med `railway login`.
- Node 24, for `.railway/` (`cd .railway && npm ci`).
- `uv` og en checkout av repoet, for ops-kommandoene.

## Første deploy

Gjør stegene i denne rekkefølgen. Kryss av i `spike-results.md` underveis.

### 1. Supabase

1. Lag et prosjekt i **Frankfurt (eu-central-1)**. Noter Postgres-versjonen (`SHOW server_version`, skal være 17).
2. Slå av **Data API** (Project Settings → Data API). `https://<prosjekt>.supabase.co/rest/v1/` skal ikke lenger svare med data.
3. Hent **session pooler**-adressen fra Connect-dialogen (port 5432). Legg til `?ssl=require`. Dette blir `DATABASE_URL`.

Backenden bruker ikke Supabase Auth, Edge Functions, Realtime eller Storage, og har ingen Supabase-nøkkel.

### 2. Hemmelighetene

Lag tre ulike verdier, hver på minst 32 tilfeldige byte, og legg dem i passordhvelvet:

```sh
openssl rand -hex 32   # JWT_SECRET
openssl rand -hex 32   # HASH_SECRET
openssl rand -hex 32   # ORIGIN_SECRET, samme verdi i Railway (caddy) og Vercel (Production)
```

Plassholderen fra `.env.example` blir avvist både av backenden og av Caddy.

### 3. Grenen `playtest`

```sh
git push origin main:playtest
```

### 4. Railway

1. Lag prosjektet i dashbordet, på Hobby-planen, og koble checkouten til det med `railway link`.
2. `cd .railway && npm ci`, og så `railway config plan`.
   - Sjekk regionnavnet: `railway.ts` bruker `europe-west4-drams3a` for EU West (Amsterdam). Viser planen et annet navn for EU West, retter du `EU_WEST` i filen.
   - Planen skal lage tjenestene `caddy` og `backend` og ikke slette noe annet.
3. `railway config apply`. De første deployene av `caddy` og `backend` feiler: Caddy-vakten og backendens innstillinger stopper oppstarten til variablene i punkt 4 er satt. Det er ventet.
4. Sett variablene som er `preserve()` i `railway.ts`, i dashbordet (Variables), og deploy så begge tjenestene på nytt (Deployments → Redeploy):
   - `backend`: `DATABASE_URL`, `PUBLIC_BASE_URL` (Vercel-domenet, settes i steg 6), `JWT_SECRET`, `HASH_SECRET`.
   - `caddy`: `ORIGIN_SECRET`, og `CLIENT_IP_HEADERS`. Start med `X-Forwarded-For`, til spiken har avgjort hvilken header som bærer besøkendes adresse (se under).
5. Dashbord-bryterne, som ikke finnes i IaC:
   - **Serverless av** for både `caddy` og `backend` (Settings → Deploy).
   - **Generer et domene for `caddy`** (Settings → Networking → Generate Domain, port 8080). `backend` skal ikke ha noe offentlig domene.
   - **Bruksgrenser** (Workspace → Usage): varsel ved **USD 6** og hard grense ved **USD 10**. Når grensen nås, går playtesten ned.
6. Kjør `railway config plan` igjen. Den skal ikke endre region eller Serverless, og ikke slette noen variabel eller domene.

Backenden migrerer databasen i `preDeploy` (`python -m app.cli schema upgrade`), én gang per deploy. Entrypointen dens migrerer ikke med `APP_ENV=playtest`, fordi den gamle og den nye instansen kjører samtidig under en deploy. I stedet nekter den å starte hvis skjemaet ligger bak kodens Alembic-head (`python -m app.cli schema check-head`), så en `preDeploy` som ikke kjørte gir en feilet deploy, og Railway beholder den gamle. Et skjema som er nyere enn koden, fra en senere deploy, slipper gjennom med en advarsel i loggen, fordi migreringer bare legger til. `PLAYTEST_RECORDS=true` står i `railway.ts`, så bare adresser i `tester_codes` kan melde seg på (FR-50).

### 5. Caddys domene inn i repoet

Bytt `caddy-domain.invalid` i `frontend/vercel.json` med domenet fra steg 4.5 (`<navn>.up.railway.app`), i en PR til `main`. Merge den, og send den videre til `playtest`.

### 6. Vercel

1. Importer repoet. **Root Directory** `frontend`, **Production Branch** `playtest`. Node kommer fra `engines.node` (`24.x`), og regionen fra `vercel.json` (`fra1`). `vercel.json` slår av Git-deployer for `playtest` (`git.deploymentEnabled`), så frontenden deployes bare med deploy-hooken i punkt 5.
2. Sett `ORIGIN_SECRET` **bare i Production**, før den første produksjonsdeployen. Variabler gjelder bare nye deployer: er en produksjonsdeploy laget før variabelen ble satt, deployer du på nytt. Preview-deployer får Caddys `403` på `/api`.
3. Hold av: Web Analytics, Speed Insights og Vercel Toolbar (Settings → General → Vercel Toolbar: av for Preview og Production). Ingenting skal lastes fra tredjeparter (NFR-3).
4. Sett Vercel-domenet (`https://<prosjekt>.vercel.app`) som `PUBLIC_BASE_URL` på `backend` i Railway, og deploy backenden på nytt.
5. Lag en **Deploy Hook** for grenen `playtest` (Settings → Git → Deploy Hooks). Hook-adressen er en hemmelighet: den ligger i passordhvelvet, aldri i repoet, en PR eller en logg. Kjør den for første produksjonsdeploy (se «Deploy i testperioden»).

**Bytte `ORIGIN_SECRET`:** lag en ny verdi (`openssl rand -hex 32`), sett den på `caddy` i Railway og i Vercels Production, og deploy så Caddy og frontenden på nytt (frontenden med deploy-hooken). Mellom de to deployene får `/api` `403`, så gjør det utenom spilletid.

Next.js-konfigurasjonen skal ikke ha `rewrites`, `redirects` eller `headers` for `/api`. Proxyen er bare ruten i `vercel.json`.

### 7. Testkontoen og den daglige sjekken

1. Legg teamets egne adresser, også testkontoens, i kodelisten, og last den inn (se Ops under).
2. Meld på testkontoen gjennom appen, og merk den som testkonto:
   ```sh
   cd backend
   railway run --service backend uv run python -m app.cli playtest mark-test <testkontoens e-post>
   ```
3. I GitHub:
   - Lag miljøet `playtest` (Settings → Environments → New environment). Under **Deployment branches and tags** velger du **Selected branches** og legger til bare `main`. Da kan ingen workflow på en annen gren lese hemmelighetene.
   - Environment secrets i `playtest`: `DAILY_CHECK_EMAIL`, `DAILY_CHECK_PASSWORD`, og `RAILWAY_TOKEN`: et prosjekttoken for playtestmiljøet (Railway: Project Settings → Tokens). Railway har ikke noe token med bare lesetilgang, og et prosjekttoken gjelder ett miljø, men det kan lese alle variablene der. Legg dem aldri som repository secrets.
   - Repository variables (Settings → Secrets and variables → Actions → Variables): `PLAYTEST_URL` (Vercel-domenet) og `CADDY_URL` (Caddys Railway-domene), begge med `https://`. De må være repository variables, ikke environment variables, fordi jobben leser `PLAYTEST_URL` før den velger miljøet.
4. Kjør **Daily check** for hånd (Actions → Daily check → Run workflow). Den skal bli grønn.

Den daglige sjekken kjører hver dag kl. 06:15 UTC. Den logger inn og ut med testkontoen, sjekker at registrering med en ny adresse som ikke står på testerlista (på det reserverte domenet `example.invalid`) får `403 sign_up_closed`, slik at `PLAYTEST_RECORDS` er på (#92), sjekker at Caddy svarer `403 origin_refused` uten hemmeligheten, og feiler hvis loggene til `backend` eller `caddy` har en linje med `"level":"error"` det siste døgnet (bare den nyeste deployen). Kommer registreringen gjennom, sletter sjekken brukeren den nettopp lagde og feiler. Slå da `PLAYTEST_RECORDS` på igjen i Railway, og sier kjøringen at brukeren ikke ble slettet, slett `daily-check-*@example.invalid`-brukeren for hånd. Feiler den, åpner den en issue med label `daily-check`, eller kommenterer på den som er åpen, med lenke til kjøringen. Neste grønne kjøring lukker issuen. Uten `PLAYTEST_URL` hoppes jobben over. Alle i teamet følger repoet (Watch, eller i det minste Issues), så issuen når dem. Innloggingen teller også som aktivitet i Supabase, så databasen ikke pauses etter en uke.

## Hosting-spiken (#92)

Gå gjennom sjekklisten i [`spike-results.md`](spike-results.md) og skriv resultatene der, i PR-en `Story 1.9: spike-resultater`, som lukker #92.

*(15.12.2026)* Spiken er lukket med avvik: bare deler av sjekklisten er målt, fordi playtesten er avlyst (#568). Skal noen utenfor teamet bruke miljøet, må punktene som er nevnt øverst i `spike-results.md`, gjøres først.

Besøkendes adresse: send en forespørsel gjennom Vercel med forfalskede `X-Forwarded-For`, `X-Real-IP` og `x-vercel-forwarded-for`, og se hvilken nettverksnøkkel forsøket får i `auth_attempts`. Sett `CLIENT_IP_HEADERS` til `x-vercel-forwarded-for` hvis den kommer fram til Caddy, ellers `X-Forwarded-For` hvis Railways edge beholder Vercels verdi lengst til venstre, og skriv verdien som en literal i `railway.ts`. Bærer ingen av dem adressen, gjelder reserveløsningen i AD-10 (en route handler i Next.js som setter `x-client-origin-ip`).

**Ingen invitasjoner til testere** før punkt 6 og 7 i `spike-results.md` er bestått: `CLIENT_IP_HEADERS` er avgjort, og forfalskede headere når ikke fram til nettverksnøkkelen. Ellers kan grensene for innlogging og påmelding omgås eller ramme alle testerne samtidig.

## Deploy i testperioden

- `main` → `playtest` med en merge. Railway deployer `caddy` og `backend` av seg selv. Vercel gjør det ikke, fordi Git-deployer er av for `playtest`.
- Backenden deployer før frontenden (AD-14): først når Railways deploy av `backend` og `caddy` fra den samme commiten er grønn, kjører du deploy-hooken. Grønn betyr at healthchecken svarte: `/api/health` for `backend`, og `/caddy-health` for `caddy`, som Caddy svarer på selv uten hemmeligheten:
  ```sh
  curl -X POST "$VERCEL_DEPLOY_HOOK"   # adressen fra passordhvelvet, aldri i repoet
  ```
- Deployer ikke hooken (spike-punkt 17), deploy frontenden for hånd fra roten av en checkout av den samme commiten på `playtest`, koblet med `npx vercel link`: `npx vercel deploy --prod`. Root Directory `frontend` gjelder også fra CLI-en.
- Migreringer, state-oppgraderinger og endringer i `openapi.json` bare legger til.
- Rull tilbake ved å deploye forrige image på nytt i Railway, og bare når deployen ikke endret API-et. Migreringer legger bare til, så et eldre image starter også på et nyere skjema: `schema check-head` logger `schema ahead of the code` som en advarsel og slipper det gjennom.
- Teamet deployer ikke mens testerne spiller.

## Ops med `railway run`

Kjør ops-kommandoene fra en teammaskin, fra en checkout av commiten som er deployet på `playtest`, slik at utskriften blir lokal. `railway run` kjører kommandoen lokalt med variablene til `backend`, og når Supabase gjennom pooleren.

```sh
git switch playtest && git pull
cd backend
railway run --service backend uv run python -m app.cli reset-link <e-post>          # engangslenke, sendes som invitasjonen
railway run --service backend uv run python -m app.cli playtest load-codes koder.csv # erstatter kodelisten
railway run --service backend uv run python -m app.cli playtest mark-test <e-post>   # teamets testkontoer
```

Kodefilen inneholder ekte adresser. Den skal aldri inn i repoet (`.gitignore` har `koder*.csv`), og slettes sammen med resten av playtestdataene (AD-15). Eksporten etter playtesten står i neste avsnitt.

## Eksport etter playtesten

Eksporten skriver hver testers record med testerkoden, aldri med e-postadresse, kallenavn eller konto-ID (FR-50, NFR-3, AD-15). Den trenger `PLAYTEST_RECORDS` på, som `railway run` gir. Kjør den fra en teammaskin, fra en checkout av commiten som er deployet på `playtest` (se «Ops med `railway run`»), og skriv fila utenfor checkouten:

```sh
mkdir -p ~/playtest-data && chmod 700 ~/playtest-data
cd backend
railway run --service backend uv run python -m app.cli playtest export ~/playtest-data/playtest-export-$(date +%F).json
```

Terminalen viser bare tall, for eksempel `Exported 14 tester(s); skipped 2 test account(s) and 0 record(s) with no code (16 read).`, og en JSON-loggline med de samme tallene. Fila er ett UTF-8 JSON-dokument, `{"testers_left": n, "testers": [...]}`, med én oppføring per testerkode, sortert etter kode: `code`, `first_choice_s`, `play_days` og `playthroughs`. Kontoer uten kode og testkontoer hoppes over. En tester som slettet kontoen og kom tilbake, står med den samme koden og den nye recorden, og `testers_left` teller slettingene.

- Kommandoen skriver aldri over en fil som finnes (`The file already exists: nothing exported.`). Velg et nytt navn, for eksempel med klokkeslett: `playtest-export-$(date +%F-%H%M).json`.
- Alle feil gir én fast linje og ingen fil: `The database could not be read`, `A record failed validation`, `The file could not be written`.
- Eksportfila er playtestdata. Den blir på maskinen, aldri i repoet, en PR, en issue, en chat eller en logg (`.gitignore` har `playtest-export*.json` som sikkerhetsnett), og slettes med resten av playtestdataene i Story 10.6.
- På macOS og Linux kan bare eieren lese fila (`0600`). På Windows virker verken `0600` eller `chmod 700` (#340). Der arver fila tilgangen til mappa den ligger i, så skriv den til `~/playtest-data` i din egen brukermappe, aldri til en delt eller synkronisert mappe.

**På reserveløsningen** peker `backend`s `DATABASE_URL` på Railways interne adresse (`postgres.railway.internal`), som ikke nås fra en bærbar. Da overstyrer du `DATABASE_URL` med Postgres' offentlige adresse for den ene kjøringen. `RAILWAY_PG_URL` er `DATABASE_PUBLIC_URL` fra `postgres` (Variables) med `?sslmode=require` lagt til (se steg 2 under):

```sh
read -rs RAILWAY_PG_URL && export RAILWAY_PG_URL   # vises ikke og havner ikke i historikken
cd backend
railway run --service backend sh -c 'DATABASE_URL="$RAILWAY_PG_URL" uv run python -m app.cli playtest export ~/playtest-data/playtest-export-$(date +%F).json'
```

**Ikke sjekket:** at `railway run` sender `RAILWAY_PG_URL` videre fra skallet ditt, så overstyringen virker. Selve eksporten mot en annen database enn `backend`s er sjekket lokalt. Sjekk det første gang med `railway run --service backend sh -c 'echo "${RAILWAY_PG_URL:+satt}"'`: det skal skrive `satt`, uten å vise adressen.

De andre ops-kommandoene (`load-codes`, `mark-test`, `reset-link`) kjøres på samme måte på reserveløsningen.

`playtest export -` skriver dokumentet til stdout (tallene og logglinja går til stderr). Det er laget for `railway ssh`, men den veien er **ikke sjekket**: `railway ssh` kan gi en terminal (pty) som blander stderr inn i stdout og gjør linjeskift om til `\r\n`. Bruk den bare etter at noen har kjørt `railway ssh --service backend -- python -m app.cli playtest export - > ~/playtest-data/sjekk.json`, sett at `python -m json.tool ~/playtest-data/sjekk.json` lykkes, og skrevet det i `spike-results.md`.

## Reserveløsning for databasen

Bytt til Railway Postgres 17 i EU West bare hvis Supabase pauser eller feiler. Et pauset Supabase-prosjekt gjenopprettes først fra dashbordet (Supabase → prosjektet → **Restore project**). Det finnes ikke noe bytte uten dump: får du ikke tatt en dump av Supabase, blir playtesten stående til du gjør det.

Dump, gjenoppretting og radtall (steg 3 til 5) ble øvd lokalt 2026-12-09, fra compose-databasen til en tom `postgres:17` (se «Forventet utskrift»). Sjekken øverst i steg 4 og tømmingen før en ny kjøring kom etter øvelsen (herding 6) og er **ikke øvd**. Det som bare finnes i Railway og Supabase, kunne ikke øves, og står som **Ikke sjekket** med sjekken som bekrefter det. Gjør de sjekkene før playtesten hvis dere kan, og skriv resultatet i `spike-results.md`. Alle libpq-verktøyene (`pg_dump`, `pg_restore`, `psql`) kjøres i `docker run --rm postgres:17`, så ingen trenger Postgres installert. Hver kommando sier hvilken adresse den bruker:

- `SUPABASE_URL`: Supabases **session pooler** (Connect → Session pooler, port 5432) med `?sslmode=require`. Aldri transaction pooleren (port 6543), som deler forbindelser mellom klienter og ikke passer for `pg_dump`, og aldri den direkte adressen `db.<prosjekt>.supabase.co`, som bare har IPv6. Det er den samme adressen som `backend`s `DATABASE_URL`, men libpq vil ha `sslmode=` der backenden har `ssl=`.
- `RAILWAY_PG_URL`: `DATABASE_PUBLIC_URL` fra Railway-tjenesten `postgres` (Variables) med `?sslmode=require`.

### 0. Før du starter

```sh
docker pull postgres:17
mkdir -p ~/playtest-data && chmod 700 ~/playtest-data
# read -rs viser ikke det du limer inn og lagrer det ikke i historikken. Lim inn, trykk Enter.
read -rs SUPABASE_URL && export SUPABASE_URL
```

`RAILWAY_PG_URL` leses inn på samme måte i steg 2, når tjenesten finnes. Skriv ned klokkeslettet og grunnen til byttet: det er et avvik fra kurskravet, og skal stå i leveranserapporten.

### 1. Stopp `backend`

Railway → `backend` → **Deployments** → den aktive deployen → **⋮** → **Remove**. Sjekk at ingen deploy av `backend` står som Active. Fra nå svarer `/api` med `503`, og den daglige sjekken feiler. Det er ventet.

**Ikke sjekket:** at menyvalget heter **Remove** og stopper tjenesten uten å starte en ny deploy. Sjekk: etter valget står ingen deploy som Active, og `curl -s -o /dev/null -w '%{http_code}\n' https://<vercel-domenet>/api/health` gir `503`.

### 2. Legg Postgres til i `railway.ts`

Sjekk først at imaget finnes (AD-14). Det skal stå `imaget finnes`, ikke `no such manifest` (sjekket 2026-12-09):

```sh
docker manifest inspect ghcr.io/railwayapp-templates/postgres-ssl:17 > /dev/null && echo "imaget finnes"
```

Lag en gren fra `main` og legg til tjenesten i `.railway/railway.ts`. `database` legges til i importen fra `"railway/iac"`, og `postgres` i `resources`:

```ts
// Reserveløsningen (docs/playtest/runbook.md): Railway Postgres 17 med volum, EU West.
// `database`, ikke `postgres(...)`, som ville gitt Postgres 18.
const postgres = database("postgres", "postgres", {
  image: "ghcr.io/railwayapp-templates/postgres-ssl:17",
  defaultMountPath: "/var/lib/postgresql/data",
  region: EU_WEST,
  volume: { region: EU_WEST },
});

return project("lifemode-playtest", { resources: [caddy, backend, postgres] });
```

Snutten er sjekket med `tsc` og evaluert med SDK-en (`railway` 3.20.3). **Ikke sjekket:** `railway config plan` og `apply` med `database(...)`, som trenger Railway CLI og prosjektet. Sjekk: planen viser én ny `postgres` med volum i EU West og ingen sletting eller endring av `caddy` og `backend`. Etter `apply` står `postgres` i dashbordet med `DATABASE_URL` under Variables. Fra den grenen:

```sh
cd .railway && npm ci
npx tsc --noEmit
railway config plan    # skal bare lage postgres (med volum) og ikke slette eller endre noe annet
railway config apply
```

Gjør dette **før** noe gjenopprettes: `config apply` sletter alle tjenester fila ikke har med, også en database laget i dashbordet. Åpne PR-en til `main`, men **send ikke `main` videre til `playtest` før steg 6 er ferdig**: en push til `playtest` deployer `backend` på nytt, mot Supabase.

Står det ingen `DATABASE_PUBLIC_URL` under `postgres` → Variables, slår du på Railway → `postgres` → **Settings** → **Networking** → **TCP Proxy** (port 5432). Kjør `railway config plan` igjen: den skal ikke slette noe. **Ikke sjekket:** om en database fra IaC får `DATABASE_PUBLIC_URL` av seg selv, hvor TCP Proxy-valget ligger, og at en senere `config plan` lar proxyen være. Sjekk: `DATABASE_PUBLIC_URL` står under Variables, og den neste planen viser ingen sletting. Les så inn adressen:

```sh
read -rs RAILWAY_PG_URL && export RAILWAY_PG_URL   # DATABASE_PUBLIC_URL + ?sslmode=require
```

Før steg 3: sjekk igjen at ingen deploy av `backend` står som Active (Railway → `backend` → **Deployments**), og at `curl -s -o /dev/null -w '%{http_code}\n' https://<vercel-domenet>/api/health` gir `503`. `config apply` eller en push kan ha startet den igjen, og da skriver den til Supabase mens du tar dumpen.

### 3. Ta en dump av Supabase

Bruker `SUPABASE_URL`. Bare skjemaet `public`, uten eiere og rettigheter, siden Supabases roller ikke finnes i Railway:

```sh
DUMP=~/playtest-data/supabase-$(date +%F-%H%M).dump
DB_URL="$SUPABASE_URL" docker run --rm -e DB_URL postgres:17 \
  sh -c 'pg_dump --dbname="$DB_URL" --format=custom --schema=public --no-owner --no-privileges' \
  > "$DUMP" && chmod 600 "$DUMP" && echo "dump ok"
```

Adressen går inn i containeren som miljøvariabel, så den står verken i historikken eller i prosesslista. Dumpen ligger utenfor checkouten, med `chmod 600`. Står det ikke `dump ok`, stopper du her.

### 4. Gjenopprett i Railway Postgres

Bruker `RAILWAY_PG_URL`, og `SUPABASE_URL` bare til å sammenligne. Sjekk først at målet ikke er Supabase og ikke har noen tabeller i `public`: `--clean` under sletter det som finnes der fra før.

```sh
psql_railway() {
  DB_URL="$RAILWAY_PG_URL" docker run --rm -i -e DB_URL postgres:17 sh -c 'psql "$DB_URL" -X -At -v ON_ERROR_STOP=1'
}
ikke_supabase() {
  case "$RAILWAY_PG_URL" in *supabase*) return 1 ;; esac
  [ -n "$SUPABASE_URL" ] && [ -n "$RAILWAY_PG_URL" ] && [ "$SUPABASE_URL" != "$RAILWAY_PG_URL" ]
}
ikke_supabase \
  && [ "$(echo "SELECT count(*) FROM pg_tables WHERE schemaname = 'public';" | psql_railway)" = 0 ] \
  && echo "målet er tomt"
```

Står det ikke `målet er tomt`, stopper du: `RAILWAY_PG_URL` mangler, er den samme som `SUPABASE_URL`, inneholder `supabase` (Supabase i en annen form, som en annen pooler eller port), kan ikke nås, eller databasen har tabeller fra før. Er det en tidligere kjøring av dette steget som har fylt den, tømmer du den som beskrevet under og sjekker igjen. Så gjenoppretter du. Kommandoen gjør den samme sjekken først, så den heller ikke gjenoppretter over en fylt database eller feil mål:

```sh
ikke_supabase \
  && [ "$(echo "SELECT count(*) FROM pg_tables WHERE schemaname = 'public';" | psql_railway)" = 0 ] \
  && DB_URL="$RAILWAY_PG_URL" docker run --rm -i -e DB_URL postgres:17 \
    sh -c 'pg_restore --dbname="$DB_URL" --no-owner --no-privileges --clean --if-exists --single-transaction --exit-on-error' \
    < "$DUMP" && echo "restore ok"
```

`--clean --if-exists` trengs fordi dumpen lager skjemaet `public`, som finnes i en ny database: uten dem stopper gjenopprettingen med `schema "public" already exists`. `--single-transaction` gjør at en feil ikke etterlater en halv database, så målet er tomt igjen og kommandoen kan kjøres på nytt.

En gjenoppretting som gikk gjennom, har fylt målet, og da stopper sjekken over en ny kjøring. For å kjøre steget på nytt (for eksempel når radtallene i steg 5 ikke er like) tømmer du først `public` i målet, bak den samme sjekken av at målet ikke er Supabase:

```sh
ikke_supabase \
  && echo "DROP SCHEMA public CASCADE; CREATE SCHEMA public;" | psql_railway \
  && echo "målet er tømt"
```

Kjør aldri tømmingen uten `ikke_supabase` foran. `psql_railway` og `ikke_supabase` er skallfunksjoner og finnes ikke i et nytt terminalvindu: der definerer du de to funksjonene fra starten av steg 4 på nytt først.

### 5. Sjekk radtallene

Bruker begge adressene:

```sh
radtall() {
  DB_URL="$1" docker run --rm -i -e DB_URL postgres:17 sh -c 'psql "$DB_URL" -X -At -v ON_ERROR_STOP=1' <<'SQL'
SELECT 'users', count(*) FROM users;
SELECT 'sessions', count(*) FROM sessions;
SELECT 'reset_links', count(*) FROM reset_links;
SELECT 'auth_attempts', count(*) FROM auth_attempts;
SELECT 'playthroughs', count(*) FROM playthroughs;
SELECT 'action_log', count(*) FROM action_log;
SELECT 'playtest_records', count(*) FROM playtest_records;
SELECT 'tester_codes', count(*) FROM tester_codes;
SELECT 'playtest_counters', count(*), max(testers_left) FROM playtest_counters;
SELECT 'alembic_version', count(*), string_agg(version_num, ',') FROM alembic_version;
SQL
}
radtall "$SUPABASE_URL" > ~/playtest-data/radtall-supabase.txt \
  && radtall "$RAILWAY_PG_URL" > ~/playtest-data/radtall-railway.txt \
  && [ -s ~/playtest-data/radtall-supabase.txt ] && [ -s ~/playtest-data/radtall-railway.txt ] \
  && diff ~/playtest-data/radtall-supabase.txt ~/playtest-data/radtall-railway.txt \
  && echo "radtallene er like"
```

Bare når det står `radtallene er like`, går du videre. Kjøringene er lenket med `&&`, og begge filene må ha innhold, så to kjøringer som feiler likt (Docker nede, en variabel som mangler i et nytt skall) aldri gir to tomme filer som «er like». Viser `diff` en forskjell, eller står det ingenting, bytter du ikke: tøm målet (se steg 4) og kjør steg 3 til 5 på nytt.

### 6. Bytt `DATABASE_URL` og start `backend`

Railway → `backend` → **Variables** → `DATABASE_URL` = `${{postgres.DATABASE_URL}}`. Referansen skal gi formen `postgresql://postgres:<passord>@postgres.railway.internal:5432/railway` (se `DATABASE_URL` under `postgres` → Variables): det private nettet, uten parameter, fordi backenden bare godtar `sslmode` eller `ssl`, og det private nettet trenger ikke TLS. Trykk **Deploy** på den ventende endringen. Det starter `backend`, og `preDeploy` finner skjemaet på head.

**Ikke sjekket:** at referansen `${{postgres.DATABASE_URL}}` blir den formen over, og at **Deploy** på den ventende endringen starter `backend` etter **Remove**. Sjekk: deployen blir grønn, loggen har ingen `schema not at head`, og innlogging med testkontoen virker.

Sjekk at deployen blir grønn (`/api/health`), kjør **Daily check** for hånd (den skal bli grønn), og send så `main` videre til `playtest`, så `railway.ts` på `playtest` har med `postgres`.

### Etter byttet

- Før byttet opp som et avvik fra kurskravet i leveranserapporten: når, hvorfor, og at radtallene var like.
- Dumpen og radtallfilene er playtestdata. De ligger i `~/playtest-data/` på maskinen til dataansvarlig, aldri i repoet (`.gitignore` har `*.dump`), og slettes med resten i Story 10.6. Supabase-prosjektet slettes også da, ikke før.
- Ops-kommandoene og eksporten kjøres med `DATABASE_URL` overstyrt til `RAILWAY_PG_URL` (se «Eksport etter playtesten»).

Kjør aldri `railway config apply` fra en checkout der `railway.ts` mangler en tjeneste som kjører.

### Forventet utskrift (øvelsen 2026-12-09)

Øvd med `SUPABASE_URL` = compose-databasen og `RAILWAY_PG_URL` = en tom `postgres:17` (databasen `railway`, brukeren `postgres`), begge gjennom `host.docker.internal` og med `sslmode=disable`, fordi de lokale databasene ikke har TLS:

```text
dump ok
målet er tomt
restore ok
radtallene er like
users|714
sessions|882
reset_links|0
auth_attempts|272
playthroughs|527
action_log|2194
playtest_records|0
tester_codes|0
playtest_counters|1|0
alembic_version|1|0006
```

Linja `målet er tomt` er den sjekken i steg 4 skal skrive, men den kom etter øvelsen og er **ikke øvd**. Radtallene er innholdet i `radtall-supabase.txt` (`cat`), skrevet ut etter `radtallene er like`. Øvelsen sjekket også at en kjøring med tom `RAILWAY_PG_URL` stopper kjeden i stedet for å gi «like». Tallene er compose-databasens. I playtesten blir de andre, men de skal være like på begge sider, og `alembic_version` skal vise den samme revisjonen.

## Feilsøking

| Det du ser | Sannsynlig årsak |
|---|---|
| `caddy` starter ikke, én linje i loggen om en variabel | Vakten i `infra/entrypoint.sh`: variabelen mangler, hemmeligheten er for kort, har mellomrom eller linjeskift, eller er plassholderen. Linjen navngir variabelen, aldri verdien |
| `403 origin_refused` på alt gjennom Vercel | `ORIGIN_SECRET` er ulik i Vercel (Production) og Railway (`caddy`), eller satt i feil Vercel-miljø |
| `503 unavailable` fra `/api` | `backend` er nede, eller Caddy når den ikke på `backend.railway.internal:8000` |
| `503 unavailable` selv om `backend` er frisk | Det private nettet kan være bare IPv6, mens Uvicorn lytter på `0.0.0.0` (bare IPv4). Sjekkes i spiken |
| `500` på innlogging og påmelding | Backenden fikk ingen `X-Client-IP`. Caddy setter den alltid, så noe går forbi Caddy |
| `preDeploy` henger | `schema upgrade` venter, for eksempel på en lås i databasen eller på session-pooleren. Entrypointen kjører kommandoen enten Railway sender den til entrypointen eller kjører den direkte (`exec "$@"`), så det er ikke årsaken. Sjekk deploy-loggen og spikepunkt 16 |
| `backend` starter ikke, `schema not at head` i loggen | Databasen ligger bak kodens Alembic-head: `preDeploy` kjørte ikke eller feilet. Linjen viser begge revisjonene. Kjør `preDeploy` på nytt (deploy igjen). `schema ahead of the code` er bare en advarsel: et eldre image kjører på et nyere skjema, og det er greit fordi migreringer bare legger til |
| `caddy`-deployen feiler på healthchecken | Caddy lytter ikke på `PORT` (8080), eller konfigurasjonen ble ikke lest. `/caddy-health` trenger verken hemmeligheten eller backenden |
| Issue med label `daily-check` | Åpne kjøringen i issuen. Steget som feilet sier hva som er galt |

## Ta ned demomiljøet (Story 10.6)

*(2026-12-14, #568)* Det er ingen playtest og ingen analyse, så demomiljøet tas ned på datoen gruppa setter (#580), eller før hvis kreditten på Free går tom (AD-14) eller Story 1.9 kuttes. Det finnes ingen testerdata å slette etter AD-15. Tas det ned før innleveringen, må PR-en som registrerer det være merget før innleveringscommiten. Gjør det i denne rekkefølgen, så den daglige sjekken ikke kjører mot et miljø som er borte:

1. Slå av `daily-check.yml` i GitHub (Actions → Daily check → Disable workflow), avbryt en kjøring som pågår, og fjern repo-variablene `PLAYTEST_URL` og `CADDY_URL`.
2. Trekk tilbake hemmelighetene til den daglige sjekken og Railway-tokenet, slett miljøet `playtest` i GitHub, og lukk en eventuell åpen issue med label `daily-check` for hånd: en jobb som ikke kjører, lukker den ikke.
3. Slett Railway-prosjektet, Vercel-prosjektet og Supabase-prosjektet. Sjekk at Railway-kontoen står på Free, og si opp Hobby hvis den ble tatt i bruk under spiken. Slett så den lokale kodefila (`koder*.csv`), mappa `~/playtest-data/` og oppføringene for demomiljøet i passordhvelvet til teamet. Er #92 eller #197 fortsatt åpne, lukk dem med en kommentar om hva spiken ikke rakk å sjekke.
4. Skriv datoen her: **Tatt ned:** _(ikke ennå)_
5. Skriv at demomiljøet ble tatt ned den datoen i README, `PRODUCT.md`, PRD-ens §0, FR-50, NFR-5 og NFR-11, arkitekturens AD-14 og AD-15, teknologitabellen i spinen og hostingtabellen i SOLUTION-DESIGN, notatene i Epic 1 og notatet i Story 1.9.
