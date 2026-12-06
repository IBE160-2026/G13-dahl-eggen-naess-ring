# Resultater fra hosting-spiken (#92)

Vertskapet (AD-3, AD-10, AD-12, AD-14) ble valgt ut fra dokumentasjon, ikke målt. Denne fila er resultatet av spiken. Sjekklisten er kopiert fra #92, og fremgangsmåten står i [`runbook.md`](runbook.md).

**Status:** ikke kjørt. Miljøet er satt opp i kode (Story 1.9), men ikke deployet. Resultatene fylles inn i PR-en `Story 1.9: spike-resultater`, som lukker #92. Epic 1 er ferdig først da.

Skriv ingen hemmelighet, ekte testeradresse eller prosjekt-ID her.

## Sjekkliste

| # | Punkt | Resultat | Dato |
|---|---|---|---|
| 1 | Servertid per måned (behandling + lagring) mellom Amsterdam og Frankfurt, lest fra den loggede servertiden (p90 ≤ 300 ms) | | |
| 2 | Serverless av for Caddy og backend, og ingen kaldstart etter over 15 minutter uten trafikk | | |
| 3 | Forbruk rundt USD 5–8 i måneden, med varsel ved USD 6 og hard grense ved USD 10 | | |
| 4 | Høyeste antall pooler-klienter under en deploy (grense 15) | | |
| 5 | Data API slått av for hånd i dashbordet, `/rest/v1/` svarer ikke lenger, og RLS er på (AD-3) | | |
| 6 | Hvilken header som bærer besøkendes adresse gjennom Vercel og Railways edge: `x-vercel-forwarded-for`, eller lengst til venstre i `X-Forwarded-For` (Railway kan overskrive den). Sett `CLIENT_IP_HEADERS` etter det du finner (AD-10) | | |
| 7 | Forfalskede `X-Forwarded-For`, `X-Real-IP` og `x-vercel-forwarded-for` når ikke fram til nettverksnøkkelen, også en forfalsket adresse lengst til venstre i `X-Forwarded-For` (`X-Forwarded-For: <falsk>, <ekte>`), siden Caddy stoler på alle peers | | |
| 8 | `Set-Cookie` og `Cookie` slipper gjennom Vercels proxy uendret | | |
| 9 | Ingen `/api`-respons blir cachet | | |
| 10 | En forespørsel til Caddys Railway-domene uten origin-secret, for eksempel fra en preview-deploy, får `403 {"code":"origin_refused"}` | | |
| 11 | Hvor mye tid det ekstra hoppet via Vercel legger til | | |
| 12 | `railway config plan` endrer verken region eller Serverless, og sletter ingen variabel eller domene | | |
| 13 | Supabase regner trafikken fra den daglige sjekken som aktivitet | | |
| 14 | `SHOW server_version` er notert | | |

Lagt til i Story 1.9, for det repoet bygger på:

| # | Punkt | Resultat | Dato |
|---|---|---|---|
| 15 | Den daglige sjekken er grønn, og en vanlig dag gir 0 treff på `"level":"error"` i `railway logs --since 1d --json` for `backend` og `caddy` (ingen stderr-linjer som Railway merker som feil). Den blir også rød på en `error`-linje: skriv én med vilje, for eksempel en `500` fra backend | | |
| 16 | `preDeploy` migrerer én gang og avslutter uten å starte Uvicorn (og blir ikke sendt til imagets ENTRYPOINT), og Caddy når `backend.railway.internal:8000` over det private nettet | | |
| 17 | Deploy-hooken i Vercel deployer `playtest`, og en push til `playtest` alene deployer ikke frontenden. Virker ikke hooken, er reserveløsningen i runbooken (`vercel deploy --prod`) prøvd. Må være bestått før den første produksjonsdeployen | | |
| 18 | Railways healthcheck for `caddy` kaller `/caddy-health` på `PORT` (8080), og en Caddy som ikke lytter (for eksempel med en ødelagt Caddyfile) gir en feilet deploy, ikke en grønn | | |
| 19 | En deploy der `preDeploy` ikke kjørte, stoppes av `schema check-head` (`schema not at head` i loggen), og Railway beholder den forrige deployen. Og etter en migrering starter den forrige deployen fortsatt på nytt (`schema ahead of the code` som advarsel) | | |

## Avgjørelser

- **`CLIENT_IP_HEADERS`:** (fra punkt 6, skrives som literal i `.railway/railway.ts`)
- **Trengs reserveløsningen i AD-10 (route handler i Next.js)?** (ja/nei, med begrunnelse)
- **Regionnavnet for EU West i `railway.ts`:** (bekreftet med `railway config plan`)
- **Avvik fra spinen:** (ingen, eller hva og hvorfor, med oppdatert AD i samme PR)

## Hvis noe feiler

- Besøkendes adresse kommer ikke fram: frontend-teamet lager reserveløsningen i AD-10, en route handler i Next.js som videresender `Cookie` og `Set-Cookie` uendret, henter med `cache: 'no-store'` og setter `x-client-origin-ip`.
- For treg: kutt databaserundturer først. Bytt til Railway Postgres bare hvis Supabase pauser eller feiler, og følg byttet i AD-14 (`pg_dump` først, sjekk radtallene).
