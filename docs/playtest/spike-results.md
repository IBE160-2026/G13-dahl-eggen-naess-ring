# Resultater fra hosting-spiken (#92)

Vertskapet (AD-3, AD-10, AD-12, AD-14) ble valgt ut fra dokumentasjon, ikke målt. Denne fila er resultatet av spiken. Sjekklisten er kopiert fra #92, og fremgangsmåten står i [`runbook.md`](runbook.md).

**Status (15.12.2026):** miljøet er deployet og kjører som demomiljø, men spiken er bare delvis kjørt. Playtesten ble ikke kjørt (#568), så vi har bare sjekket det som kan ses utenfra med vanlige lesekall, uten å logge inn, og fire innstillinger som en i gruppa leste av i dashbordene til Railway og Supabase. Resten står som «Ikke målt». Det betyr at antakelsen fortsatt bygger på dokumentasjonen, ikke at den er bekreftet.

**Lukket med avvik (15.12.2026):** gruppa valgte å ikke måle resten. Sjekklisten ble laget for playtesten, og uten testere trengs det meste av den ikke. Story 1.9 og #92 er derfor lukket uten at alt er målt. **Før noen utenfor teamet får bruke miljøet, må punkt 6, 7 og 8 være bestått og den daglige sjekken (punkt 15) være slått på.** Til da skal bare teamets adresser stå på testerlista, med ett unntak.

**Unntak (15.12.2026):** faglæreren er lagt på testerlista for å kunne spille i demomiljøet, selv om punkt 6, 7, 8 og 15 ikke er bestått. Dahl godkjente unntaket for gruppa, fordi det gjelder én kjent person og registreringen ellers er stengt. Risikoen er at grensene mot mange innloggingsforsøk kan telle feil adresse eller omgås (punkt 6 og 7), at innloggingen gjennom Vercel ikke er målt (punkt 8), og at ingen får beskjed hvis miljøet stopper (punkt 15). Skal flere slippes inn, gjelder kravet over.

Målingene er gjort av Claude Code fra én maskin i Norge, mot grenen `playtest` på `55dce91b` (#576). At Vercel og Railway kjører akkurat den commiten, er ikke sjekket i dashbordene.

Skriv ingen hemmelighet, ekte testeradresse eller prosjekt-ID her.

## Sjekkliste

| # | Punkt | Resultat | Dato |
|---|---|---|---|
| 1 | Servertid per måned (behandling + lagring) mellom Amsterdam og Frankfurt, lest fra den loggede servertiden (p90 ≤ 300 ms) | Ikke målt. Krever backend-loggen i Railway. CI har en grense for servertiden (p90 ≤ 200 ms), men mot en lokal database | – |
| 2 | Serverless av for Caddy og backend, og ingen kaldstart etter over 15 minutter uten trafikk | OK. Serverless er av for begge tjenestene (lest i dashbordet). Etter drøyt 20 minutter uten kall fra oss tok det første kallet til `/api/health` gjennom Vercel 0,65 s, og de to neste 0,39 s og 0,19 s (median ellers 0,19 s). Det er én måling | 2026-12-15 |
| 3 | Forbruk rundt USD 5–8 i måneden, med varsel ved USD 6 og hard grense ved USD 10 | Delvis: dashbordet viste USD 0,003 brukt av USD 5. Grenen `playtest` ble sist endret 14.12, så tallet er ferskt og sier lite om en hel måned. Miljøet går på Railway Free, ikke Hobby, så grensene på USD 6 og 10 gjelder ikke (AD-14) | 2026-12-15 |
| 4 | Høyeste antall pooler-klienter under en deploy (grense 15) | Ikke målt | – |
| 5 | Data API slått av for hånd i dashbordet, `/rest/v1/` svarer ikke lenger, og RLS er på (AD-3) | Delvis: OK. Data API er slått av (lest i dashbordet). At `/rest/v1/` ikke svarer, er ikke prøvd. At alle tabellene får RLS, sjekkes av testene i CI, ikke i Supabase-prosjektet | 2026-12-15 |
| 6 | Hvilken header som bærer besøkendes adresse gjennom Vercel og Railways edge: `x-vercel-forwarded-for`, eller lengst til venstre i `X-Forwarded-For` (Railway kan overskrive den). Sett `CLIENT_IP_HEADERS` etter det du finner (AD-10) | Ikke målt. `CLIENT_IP_HEADERS` er ikke avgjort | – |
| 7 | Forfalskede `X-Forwarded-For`, `X-Real-IP` og `x-vercel-forwarded-for` når ikke fram til nettverksnøkkelen, også en forfalsket adresse lengst til venstre i `X-Forwarded-For` (`X-Forwarded-For: <falsk>, <ekte>`), siden Caddy stoler på alle peers | Ikke målt | – |
| 8 | `Set-Cookie` og `Cookie` slipper gjennom Vercels proxy uendret | Ikke målt. Krever en innlogging | – |
| 9 | Ingen `/api`-respons blir cachet | Delvis: OK for `/api/health`. 20 av 20 kall gjennom Vercel ga `X-Vercel-Cache: MISS` og `Cache-Control: no-store`. Andre endepunkter er ikke sjekket | 2026-12-15 |
| 10 | En forespørsel til Caddys Railway-domene uten origin-secret, for eksempel fra en preview-deploy, får `403 {"code":"origin_refused"}` | Delvis: OK. `/api/health` rett mot Caddys domene, uten secret, ga `403 {"code":"origin_refused"}`. En preview-deploy er ikke prøvd | 2026-12-15 |
| 11 | Hvor mye tid det ekstra hoppet via Vercel legger til | Ikke målt for seg. Hele veien (Vercel, Caddy, backend og tilbake, målt med curl) tok 0,19 s i median og 0,33 s på det meste for `/api/health`, 20 kall | 2026-12-15 |
| 12 | `railway config plan` endrer verken region eller Serverless, og sletter ingen variabel eller domene | Ikke kjørt | – |
| 13 | Supabase regner trafikken fra den daglige sjekken som aktivitet | Ikke målt. Den daglige sjekken er bygd, men hoppes over så lenge `PLAYTEST_URL` ikke er satt i GitHub | – |
| 14 | `SHOW server_version` er notert | 17.12. Samme hovedversjon som lokalt og i CI (`postgres:17`) | 2026-12-15 |

Lagt til i Story 1.9, for det repoet bygger på:

| # | Punkt | Resultat | Dato |
|---|---|---|---|
| 15 | Den daglige sjekken er grønn, og en vanlig dag gir 0 treff på `"level":"error"` i `railway logs --since 1d --json` for `backend` og `caddy` (ingen stderr-linjer som Railway merker som feil). Den blir også rød på en `error`-linje: skriv én med vilje, for eksempel en `500` fra backend | Ikke kjørt, se punkt 13 | – |
| 16 | `preDeploy` migrerer én gang og avslutter uten å starte Uvicorn (og blir ikke sendt til imagets ENTRYPOINT), og Caddy når `backend.railway.internal:8000` over det private nettet | Delvis: OK for det private nettet. `/api/health` gjennom Vercel svarer `{"status":"ok"}`, så Caddy når `backend`. Vi fant ingen linjer fra `preDeploy` i backend-loggen, så at den kjørte nøyaktig én gang, er ikke bekreftet. Databasen må likevel være migrert: med `APP_ENV=playtest` nekter entrypointen å starte backenden hvis skjemaet ligger bak koden (`schema check-head`), og backenden svarer | 2026-12-15 |
| 17 | Deploy-hooken i Vercel deployer `playtest`, og en push til `playtest` alene deployer ikke frontenden. Virker ikke hooken, er reserveløsningen i runbooken (`vercel deploy --prod`) prøvd. Må være bestått før den første produksjonsdeployen | Ikke sjekket | – |
| 18 | Railways healthcheck for `caddy` kaller `/caddy-health` på `PORT` (8080), og en Caddy som ikke lytter (for eksempel med en ødelagt Caddyfile) gir en feilet deploy, ikke en grønn | Delvis: OK. `/caddy-health` svarer `200`. En deploy med ødelagt Caddyfile er ikke prøvd | 2026-12-15 |
| 19 | En deploy der `preDeploy` ikke kjørte, stoppes av `schema check-head` (`schema not at head` i loggen), og Railway beholder den forrige deployen. Og etter en migrering starter den forrige deployen fortsatt på nytt (`schema ahead of the code` som advarsel) | Ikke prøvd i Railway. Entrypointens sjekk er testet i CI | – |

Lagt til fra #197:

| # | Punkt | Resultat | Dato |
|---|---|---|---|
| 20 | `DELETE /api/account` med passordet i en JSON-body kommer gjennom Vercel-proxyen (AD-12) | OK. En i gruppa slettet en bruker i appen på demoen, og det virket | 2026-12-15 |

## Avgjørelser

- **`CLIENT_IP_HEADERS`:** ikke avgjort, fordi punkt 6 og 7 ikke er målt.
- **Trengs reserveløsningen i AD-10 (route handler i Next.js)?** ikke avgjort, av samme grunn. Før noen utenfor teamet slippes inn, må det avgjøres: treffer vi feil header, kan grensene mot mange innloggingsforsøk telle feil adresse.
- **Regionnavnet for EU West i `railway.ts`:** ikke bekreftet her.
- **Avvik fra spinen:** Railway Free i stedet for Hobby (står i AD-14). Spiken er bare delvis kjørt og lukket slik (#92, #568), og den daglige sjekken er ikke slått på.

## Hvis noe feiler

- Besøkendes adresse kommer ikke fram: frontend-teamet lager reserveløsningen i AD-10, en route handler i Next.js som videresender `Cookie` og `Set-Cookie` uendret, henter med `cache: 'no-store'` og setter `x-client-origin-ip`.
- For treg: kutt databaserundturer først. Bytt til Railway Postgres bare hvis Supabase pauser eller feiler, og følg byttet i AD-14 (`pg_dump` først, sjekk radtallene).
