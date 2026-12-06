# Runbook: playtestmiljøet

Slik settes playtesten opp, driftes og tas ned (Story 1.9, AD-10, AD-12, AD-14, AD-15). Resultatene fra hosting-spiken (#92) skrives i [`spike-results.md`](spike-results.md).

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

Den daglige sjekken kjører hver dag kl. 06:15 UTC. Den logger inn og ut med testkontoen, sjekker at Caddy svarer `403 origin_refused` uten hemmeligheten, og feiler hvis loggene til `backend` eller `caddy` har en linje med `"level":"error"` det siste døgnet (bare den nyeste deployen). Feiler den, åpner den en issue med label `daily-check`, eller kommenterer på den som er åpen, med lenke til kjøringen. Neste grønne kjøring lukker issuen. Uten `PLAYTEST_URL` hoppes jobben over. Alle i teamet følger repoet (Watch, eller i det minste Issues), så issuen når dem. Innloggingen teller også som aktivitet i Supabase, så databasen ikke pauses etter en uke.

## Hosting-spiken (#92)

Gå gjennom sjekklisten i [`spike-results.md`](spike-results.md) og skriv resultatene der, i PR-en `Story 1.9: spike-resultater`, som lukker #92.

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

Kodefilen inneholder ekte adresser. Den skal aldri inn i repoet, og slettes sammen med resten av playtestdataene (AD-15).

## Reserveløsning for databasen

Bytt til Railway Postgres 17 i EU West bare hvis Supabase pauser eller feiler, og før det opp som et avvik fra kurskravet. Et pauset Supabase-prosjekt gjenopprettes først fra dashbordet. Det finnes ikke noe bytte uten dump:

1. Stopp `backend`.
2. Legg Postgres-tjenesten (med volum, EU West) til i `railway.ts`, i en PR til `main` som sendes videre til `playtest`. Kjør `railway config plan`: den skal lage Postgres-tjenesten og ikke slette noe. Kjør så `railway config apply`. Gjør dette **før** noe gjenopprettes: `config apply` sletter alle tjenester fila ikke har med, også en database laget i dashbordet.
3. Ta en `pg_dump` av Supabase-databasen.
4. Gjenopprett den i Railway Postgres 17 (EU West).
5. Sjekk at radtallene i `users`, `playthroughs`, `action_log` og `playtest_records` er like.
6. Bytt `DATABASE_URL` på `backend`, og start backenden.

Kjør aldri `railway config apply` fra en checkout der `railway.ts` mangler en tjeneste som kjører.

Dumpfilen er playtestdata. Den ligger på maskinen til dataansvarlig og slettes med resten. Med reserveløsningen kjører ops-kommandoene med `railway ssh -- python -m app.cli …`, eller mot databasens offentlige adresse.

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

## Etter analysen

Slett Railway-prosjektet og Vercel-prosjektet, si opp Hobby-planen hos Railway, og slett Supabase-prosjektet når dataene er slettet etter AD-15. Fjern GitHub-variabelen `PLAYTEST_URL`, så hoppes den daglige sjekken over, slett miljøet `playtest` i GitHub, og lukk en eventuell åpen issue med label `daily-check` for hånd: en jobb som hoppes over, lukker den ikke.
