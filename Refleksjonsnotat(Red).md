# Refleksjonsrapport - Programmering med KI

## 1. Gruppeinformasjon

**Gruppenavn:** [PromptSquad]

**Gruppemedlemmer:**
- Magnus Olav Dahl - [241860/magnus.o.dahl@himolde.no]
- Sara Holte Næss - [261425/sara.h.naess@himolde.no]
- Sara Eggen - [252031/sara.eggen@himolde.no]

**Dato:** [15.12.2026]

---

## 2. Utviklingsprosessen

### 2.1 Oversikt over prosjektet
[Kort beskrivelse av hva dere har utviklet. Hva var hovedmålet med applikasjonen?]

Vi har utviklet LifeMode, et livssimuleringsspill for ungdom og unge voksne i alderen 15–20 år. Hensikten med spillet er å gjøre personlig økonomi mer forståelig og engasjerende ved å la spilleren ta økonomiske valg og oppleve konsekvensene av disse over tid. Spilleren møter situasjoner knyttet til blant annet sparing, forbruk, jobb, skole og regninger. Valgene påvirker økonomi, sosialt velvære, stress og livskvalitet. Hovedmålet er å gi ungdom en bedre forståelse av hvordan økonomiske valg kan påvirke fremtiden deres, gjennom å utforske, gjøre feil og lære av konsekvensene i et trygt, virtuelt miljø.

Budskapet vårt er enkelt: økonomisk forståelse før feilene skjer i virkeligheten.

### 2.2 Arbeidsmetodikk
[Beskriv hvordan dere organiserte arbeidet]

**Hvordan fordelte dere oppgaver?**

Gjennom prosjektet oppdaterte vi hverandre jevnlig om pågående arbeid og avklarte nye oppgaver for å unngå konflikter og dobbeltarbeid. Vi brukte også Claude til å undersøke hva de andre gruppemedlemmene hadde gjort, og hvilke oppgaver vi kunne gå i gang med. Senere i prosjektet fordelte vi også oppgaver ut fra tilgjengelig kapasitet på hver vår Claude-konto, for å øke sannsynligheten for at oppgavene kunne fullføres uten avbrudd.

**Hvilke verktøy brukte dere for samarbeid og hvordan det fungerte? (f.eks. Git, og Teams)**

Vi brukte Teams til kommunikasjon og digitale møter, og Git til versjonskontroll. I starten jobbet vi mye sammen i fysiske møter, hvor vi utarbeidet prompter og ble enige om når PR-er var klare for merging. Etter hvert jobbet vi mer parallelt på hver vår Claude-konto. GitHub ble da et viktig verktøy for å holde oversikt over progresjonen og koordinere implementering og reviews. Vi brukte Teams til å varsle hverandre når PR-er var klare for gjennomgang og merging.
    
**Hvordan brukte dere KI-verktøy i prosessen?**

Vi tok utgangspunkt i BMAD-metodikken og benyttet ulike skills avhengig av hvilken fase av prosjektet vi befant oss i. Dokumentasjonen vi utarbeidet underveis, fungerte som kontekst for KI i de videre fasene. Måten vi brukte KI på, varierte ut fra oppgavene. I noen tilfeller ga vi konkrete instrukser, mens vi i andre brukte KI som sparringspartner for å diskutere løsninger og tilhørende fordeler og ulemper. Vi jobbet ofte iterativt ved å gi tilbakemeldinger på det KI genererte, frem til vi var fornøyde med resultatet.

### 2.3 Teknologi og verktøy
[Liste over de viktigste teknologiene og verktøyene dere brukte]
Liste generert av Claude:
- Frontend: Next.js 16 med React 19 og TypeScript, ren CSS med design-tokens. API-klienten (openapi-fetch) lages fra openapi.json. Testene kjører med Vitest og Testing Library, ende-til-ende-testene med Playwright, og tilgjengeligheten sjekkes med axe-core.
- Backend: Python 3.12 med FastAPI og Uvicorn. Pydantic validerer data, og SQLAlchemy (async) med Alembic tar seg av databasen og migreringene. Innlogging bruker JWT og bcrypt. Spillmotoren er ren Python, og spillinnholdet ligger i YAML-filer. Testene kjører med pytest.
- Database: PostgreSQL 17. I «demomiljøet» kjører den på Supabase Free i Frankfurt, men bare selve Postgres-databasen: Supabase Auth, Data API og Realtime brukes ikke, og RLS er slått på for alle tabeller. Lokalt kjører Postgres 17 i Docker.
- KI-verktøy: Claude Code
- Andre verktøy: BMAD Method (planlegging, arkitektur, UX, epics og storyer, build og review), GitHub med PR-er, Issues og Actions (CI), Docker Compose og Caddy for lokalt oppsett, og Vercel og Railway til «demomiljøet». Python-pakkene styres med uv og sjekkes med Ruff og import-linter. Frontend-koden sjekkes med ESLint, Prettier og Stylelint.
- Visual Studio Code

### 2.4 Utviklingsfaser
[Beskriv de ulike fasene i utviklingen]

**Fase 1: Planlegging**
[Hva gjorde dere i denne fasen?]

Vi startet prosjektet med flere digitale og fysiske møter, hvor vi brukte mye tid på idémyldring og research. Vi opprettet et Loop-skjema i Teams der alle gruppemedlemmene presenterte sine ideer med tilhørende problemstilling, løsning, målgruppe, research, fordeler og ulemper. Deretter diskuterte vi forslagene i fellesskap. Enkelte ideer ble forkastet fordi tilsvarende konsepter allerede eksisterte. I denne delen av prosjektet brukte vi KI hovedsakelig til research.

Det var viktig for oss at alle i gruppa var motiverte for og enige om ideen vi valgte. Vi fant flere kilder som viste at ungdom har mangelfull økonomisk kunnskap, noe som styrket grunnlaget for idévalget vårt. Etter at vi hadde satt opp nødvendig infrastruktur og verktøy, gikk vi i gang med product brief og PRD. Vi undersøkte blant annet konkurrenter, norske finansregler, LK20 og aktuelle KI-leverandører.

For å få en bedre forståelse av målgruppen utarbeidet vi en anonym spørreundersøkelse, som ble distribuert til 26 ungdomsklubber, 32 videregående skoler samt venner og bekjente. Vi mottok totalt 134 svar fra ungdom mellom 15 og 20 år. Undersøkelsen ble utformet slik at den ikke avslørte spillideen, ettersom vi ønsket å unngå å påvirke respondentenes svar.

En sentral avgjørelse i planleggingsfasen var å flytte KI-motoren til versjon 2, blant annet på grunn av manglende budsjett og tid. Vi ønsket også å legge større vekt på spillopplevelsen fremfor quizbasert læring, og videreutviklet derfor konseptet i retning av et livssimuleringsspill.

Etter flere reviews og tilbakemeldinger fra faglærer gjorde vi justeringer i PRD-en. Vi var ikke enige i alle tilbakemeldingene og argumenterte derfor for hvorfor enkelte elementer burde beholdes. Overflødig innhold ble fjernet, mens enkelte elementer ble flyttet til addendum før dokumentet ble ferdigstilt.

**Hvordan brukte dere KI her? Husk å lagre promptene deres! Inkluder ALLE stegene dere gjorde**

Vi forsøkte å følge forelesningene og BMAD-metodikken så tett som mulig. Stegene for oss ble derfor:

Product brief: Vi brukte bmad-product-brief og valgte coaching path, hvor KI stilte spørsmål og utfordret oss på ulike valg. KI kom også med forslag til regelsettet og realistiske tall til finansmotoren, med utgangspunkt i blant annet SSB og Norges Bank. Vi tok selv stilling til forslagene og godkjente reglene.

Spørreundersøkelse: Vi brukte KI som sparringspartner til å utforme 10–12 nøytrale spørsmål med utgangspunkt i briefen. Etter godkjenning opprettet KI undersøkelsen i Google Forms. Vi stilte krav om anonymitet og mulighet for eksport av svarene, og gjorde noen endringer selv før publisering.

Design thinking: Vi brukte bmad-cis-design-thinking til å utforske problemstillingen og behovene til målgruppen. Sesjonen ble senere gjenopptatt med PRD-en og svarene fra spørreundersøkelsen som grunnlag.

Research: Vi brukte bmad-deep-recon med parallelle subagenter, hvor blant annet konkurrentanalysen omfattet 12 produkter og 20 kilder. Gjennom researchen oppdaget vi også feil i en av reglene fra briefen, som vi måtte rette opp i.

Brainstorming: Vi brukte bmad-brainstorming med blant annet SCAMPER, Yes And og Five Whys. Dette ga oss 105 ideer og seks innsikter. Vi diskuterte forslagene i gruppa og tok selv avgjørelser rundt blant annet sluttspillet, konsekvenser og personvern.

PRD: Vi brukte bmad-prd med coaching path. Vi ønsket selv å utarbeide brukerreisene, som KI deretter brukte som grunnlag for resten av PRD-en.

Reviews og kvalitetssikring: Vi brukte bmad-review til flere uavhengige reviews. I én av rundene fikk vi 144 funn og 57 løsningsforslag. Vi tok selv stilling til hvilke endringer vi ønsket å gjøre. Vi brukte også en egen subagent til å kontrollregne regneeksemplene, hvor det ble avdekket flere feil. Vi kontrollregnet også eksemplene selv, før PRD-en ble oppdatert og validert.

Arkitektur og UX: Vi gikk videre med bmad-architecture og bmad-ux, hvor den ferdigstilte PRD-en ble brukt som grunnlag for det videre arbeidet.

Promptene våre var ofte lengre og mer detaljerte i denne fasen, ettersom vi skulle definere ideen og kravene til applikasjonen. Vi brukte sensorveiledningen og tilbakemeldingene fra faglærer som kontekst for KI. Det var viktig for oss å selv ta avgjørelsene, fremfor å overlate hele planleggingen til KI.

For å dokumentere KI-bruken lagde vi først en egen prompt-logger, som automatisk lagret promptene og maskerte sensitiv informasjon. Denne ble senere erstattet av sesjonslogg-skillen fra faglærer. De tidligere promptene ligger i den arkiverte promptloggen, mens det videre arbeidet er dokumentert gjennom sesjonsloggene og beslutningsloggene i BMAD.

**Fase 2: Utvikling**
[Hva gjorde dere i denne fasen?]

Etter at PRD-en var ferdigstilt, delte vi arbeidet mellom UX og arkitektur. Vi fortsatte design thinking-sesjonen og utarbeidet grove skisser for hånd, med utgangspunkt i mobilversjonen.

Vi tok i bruk Impeccable for å generere digitale prototyper. To av gruppemedlemmene jobbet individuelt med dette for å utforske ulike designretninger. Mange av forslagene fremsto imidlertid som generiske og lignet på hverandre eller eksisterende design. Vi diskuterte derfor hvilke elementer vi likte, og kombinerte komponenter fra de ulike forslagene. Valget falt til slutt på konseptet «Speilet».

Videre ferdigstilte vi Design.md og Experience.md, jobbet med User Journey Stories og gjennomførte reviews for å sikre at dokumentasjonen var konsistent og i tråd med PRD-en. Deretter gikk vi videre til epics, stories, sprintplanlegging og implementering.

Gjennom BMAD-metodikken tok KI på seg flere roller som normalt inngår i et utviklingsteam:

Scrum master: Holdt oversikt over progresjonen og videre arbeidsoppgaver.

Programmerer: Skrev kode og implementerte funksjonalitet.

Kvalitetssikrer: Testet, vurderte og forbedret koden.

Produkteier: Vurderte om funksjonaliteten var i tråd med kravene.

Vi tok selv på oss rollen som kunden ved å teste applikasjonen og gi tilbakemeldinger. KI fungerte dermed som mer enn et verktøy for kodegenerering, og bidro i flere deler av utviklingsprosessen.

**Hvordan brukte dere KI her? Husk å lagre promptene deres! Inkluder ALLE stegene dere gjorde**

Klarhetsgjennomgang: Vi brukte bmad-help, bmad-architecture og bmad-review til å sjekke at dokumentasjonen hang sammen. Her oppdaget vi blant annet at frontend-arkitekturen manglet, noe som måtte rettes opp før vi gikk videre.

Epics og stories: Vi brukte bmad-create-epics-and-stories til å bryte ned kravene i mindre og mer konkrete oppgaver. Deretter brukte vi bmad-walkthrough til å gå gjennom disse.

Sprintplanlegging: Vi brukte bmad-sprint-planning til å planlegge rekkefølgen på det som skulle bygges. Underveis bestemte vi at koden skulle organiseres i vertikale skiver, og brukte derfor bmad-correct-course før vi kjørte sprintplanleggingen på nytt.

Klargjøring før bygging: Vi brukte subagenter til å løse åpne issues, gjennomføre research og kontrollregne tall. Vi la også inn egne regler for hvordan KI skulle jobbe med stories, commits og PR-er.

Bygging av stories: Vi brukte bmad-build, hvor KI undersøkte eksisterende kode og dokumentasjon, samlet kontekst og utarbeidet en spec. Specen ble reviewet av en egen subagent, før vi selv godkjente den. Deretter gikk en subagent i gang med implementeringen. All kode og alle tester ble generert av KI.

Testing og reviews: Vi brukte flere subagenter til ulike reviews av koden, samt bmad-code-review og bmad-walkthrough til reviews av hverandres PR-er. Vi tok selv stilling til hvilke funn som skulle rettes, utsettes eller forkastes.

Herding: Vi samlet opp feil og åpne punkter som dukket opp under byggingen, og brukte KI til å rette opp i disse gjennom egne herdingsrunder.

Retrospektiver: Vi brukte bmad-retrospective til å undersøke hva som hadde fungert bra, og hva vi kunne gjort annerledes. På grunnlag av dette la vi inn faste instrukser i BMAD-oppsettet, slik at KI ikke skulle gjenta de samme feilene.

Automatiske byggeløkker: Mot slutten av prosjektet, da vi begynte å få litt dårlig tid, brukte vi bmad-build-auto og /loop til å bygge flere stories parallelt, med egne subagenter, worktrees og testdatabaser. Vi lot KI ta flere avgjørelser selv, men la inn en ekstra code review og sjekket at CI var grønn før merging.

Promptene ble kortere i utviklingsfasen, ettersom mye av konteksten allerede lå i dokumentasjonen, specene og BMAD-skillene. Mot slutten av prosjektet overlot vi gradvis mer ansvar til KI. Dette var en bevisst avveining som følge av tidsbegrensningene, hvor vi forsøkte å ivareta kvaliteten gjennom testing og reviews. Gjennom hele utviklingsfasen brukte vi sesjonslogg-skillen til å dokumentere KI-bruken, utført arbeid og avgjørelsene som ble tatt.

---

## 3. Utfordringer og løsninger

### 3.1 Tekniske utfordringer
[Beskriv 2-3 konkrete tekniske problemer dere møtte]

**Utfordring 1: Ustabile testresulater i CI**

- Problem: Vi opplevde flere ganger at en ytelsestest feilet i CI, selv om den fungerte fint lokalt. Dette skyldtes blant annet at ytelsen på de delte CI-maskinene kunne variere. Vi måtte derfor i enkelte tilfeller kjøre CI på nytt før vi kunne merge PR-ene.
- Løsning: Ytelsestesten ble kjørt som et eget steg til slutt, slik at en feil i denne ikke hindret kjøringen av de øvrige testene. Vi fulgte også med på resultatene over flere CI-kjøringer. Problemet ble redusert, men var ikke helt løst ved slutten av prosjektet (#436).
- KI-ens rolle: Vi brukte KI til å undersøke hvorfor vi fikk ulike testresultater lokalt og i CI, samt til å følge opp resultatene fra testkjøringene

**Utfordring 2: Feilende databasetester etter implementering av ny funksjonalitet**

- Problem: Etter implementeringen av Story 7.7 opplevde vi at ulike databasetester feilet fra kjøring til kjøring. Dette skyldtes at testhjelperne ikke hadde blitt oppdatert til å håndtere krisesteget som ble introdusert i denne storyen.
- Løsning: Vi oppdaterte testhjelperne slik at de også håndterte krisesteget. Den første rettelsen var ikke tilstrekkelig, og vi måtte derfor kjøre testene flere ganger for å avdekke og rette opp i de resterende feilene (#478).
- KI-ens rolle: Her var KI både en del av problemet og løsningen, ettersom KI ikke hadde oppdatert testhjelperne under implementeringen av storyen. Vi brukte deretter KI til å finne årsaken, rette opp i feilene og gjennomføre en uavhengig code review.

### 3.2 Samarbeidsutfordringer
[Utfordringer knyttet til teamarbeid og kommunikasjon. Beskriv utfordringer og hvordan dere løste dem]

Vi opplevde at samarbeidet i gruppa fungerte godt gjennom hele prosjektet. En utfordring var å finne tidspunkter hvor alle kunne møtes, ettersom vi hadde ulike forpliktelser utenfor studiet. Dette håndterte vi gjennom parallelt arbeid og jevnlig kommunikasjon over Teams. Vi holdt hverandre oppdatert både om progresjon og tilgjengelighet. Underveis mistet vi også et gruppemedlem som sluttet å svare. Vi gikk dermed fra fire til tre gruppemedlemmer og måtte omfordele arbeidsmengden. Til tross for dette opplevde vi at gruppa tok et felles ansvar for å gjennomføre prosjektet og hjelpe hverandre ved behov.

### 3.3 KI-spesifikke utfordringer
[Problemer spesifikt knyttet til bruk av KI, f.eks. Feil kode fra KI, misforståelser, inkonsistent kvalitet]

- Feil og oppdiktet informasjon: Underveis opplevde vi at KI diktet opp tekst og merkenavn (#104), og regnet feil i enkelte regneeksempler. Dette førte til at vi måtte bruke ekstra tid på manuelle kontroller.

- KI fulgte ikke alltid instrukser: Vi opplevde at KI slettet lokale data, kjørte tester den ikke skulle kjøre og overså enkelte feil. Vi måtte derfor følge tettere med på hva KI faktisk gjorde.

- Manglende kontekst ved parallelt arbeid: Da vi jobbet med UX og backend parallelt, endte KI opp med å utelate frontend-arkitekturen fra arkitekturmappa. Dette måtte vi rette opp i før vi gikk videre med epics.

- Feil ved reviews: Vi opplevde flere ganger at KI kom med funn som ikke var reelle feil. Vi måtte derfor bruke tid på å gå gjennom funnene manuelt og vurdere hvilke vi faktisk burde gjøre noe med.

- Bruksgrenser: Særlig i perioden 8.–15. desember opplevde vi at subagentene stoppet midt i byggingen av stories som følge av bruksgrensen i femtimersvinduet. Vi måtte gjenoppta arbeidet fra specen eller WIP-commits etter at grensen var nullstilt. Dette gikk en del utover arbeidsflyten vår og forsinket bygging, reviews og merging.

**Hvordan håndterte dere disse?**

Vi gjennomførte manuelle kontroller og reviews av hverandres arbeid for å avdekke feil og sikre kvaliteten. Erfaringene gjorde oss mer bevisste på behovet for å forstå og vurdere det KI genererte, fremfor å godta resultatene ukritisk. Utfordringene knyttet til bruksgrenser ble delvis håndtert gjennom arbeidsfordelingen beskrevet i punkt 2.2, hvor vi tilpasset oppgavene etter tilgjengelig kapasitet på de ulike Claude-kontoene.

---

## 4. Kritisk vurdering av KI-ens påvirkning

### 4.1 Fordeler med KI-assistanse
[Reflekter over de positive aspektene]

**Effektivitet og produktivitet:**

[Hvordan påvirket KI arbeidshastigheten?]

KI gjorde arbeidsprosessen vår mye mer effektiv på enkelte områder. Den var spesielt god til å gjøre research på blant annet rentenivåer, priser og finansregler. KI fant relevant informasjon raskt og strukturerte den på en oversiktlig måte. Dette er arbeid som ville tatt oss svært lang tid å gjennomføre manuelt.

[Eksempler på oppgaver som gikk raskere]

Andre oppgaver som ble effektivisert, var utarbeidelse av dokumentasjon, kontrollregning, implementering og feilsøking. Bruken av subagenter gjorde det også mulig å gjennomføre flere oppgaver parallelt. Selv om kvalitetssikringen krevde en del tid, gjorde KI det mulig å utvikle en mer omfattende og teknisk kompleks applikasjon enn vi ellers ville hatt forutsetninger for innenfor prosjektets tidsramme.

**Læring og forståelse:**
[Hva lærte dere ved å bruke KI? Bidro KI til bedre forståelse av konsepter?]

Gjennom prosjektet fikk vi en bedre forståelse av hvordan en applikasjon er bygd opp, og hvordan de ulike komponentene er avhengige av hverandre. Vi lærte også å bruke KI på en strukturert måte gjennom BMAD-metodikken, samt betydningen av presise instrukser og relevant kontekst.

Vi brukte KI til å forklare og visualisere konsepter vi syntes var vanskelige å forstå, blant annet innen arkitektur og avhengigheter. Et konkret eksempel var da vi, etter anbefaling fra foreleser, ba KI visualisere sammenhengen mellom epics og stories. Dette gjorde det lettere å forstå hvordan større oppgaver brytes ned og inngår i utviklingsprosessen.

**Kvalitet på koden:**
[Hvordan påvirket KI kodekvaliteten?]

Vi opplevde at KI påvirket kodekvaliteten både positivt og negativt. Gjennom reviews ble det avdekket feil knyttet til blant annet sikkerhet, funksjonalitet og testing. Vi så særlig nytten av å bruke en egen agent til review, som ikke hadde deltatt i implementeringen. Samtidig opplevde vi at KI var flinkere til å generere ny kode enn å gjenbruke eksisterende kode. Dette resulterte i duplisering og store kodefiler, noe som kan gjøre applikasjonen vanskeligere å vedlikeholde på sikt.
  
**Eksempler på forbedringer KI foreslo**

KI fanget blant annet sikkerhetsproblemer knyttet til innlogging og logging av personopplysninger, som ble rettet (#176). Den foreslo også tiltak for å redusere kjøretiden på backend-testene (#354). Andre forbedringsforslag omfattet oppdeling av større kodefiler, fjerning av dupliserte tester og økt gjenbruk av eksisterende kode. På grunn av tidsbegrensningene valgte vi å utsette flere av disse forbedringene for å prioritere ferdigstillelse av applikasjonen.

### 4.2 Begrensninger og ulemper
[Reflekter over de negative aspektene]

**Kvalitet og pålitelighet:**
[Eksempler på feil eller dårlige løsninger fra KI]

Underveis opplevde vi en del «information overload». KI kom stadig med nye innspill og forbedringsforslag, også når vi selv var fornøyde med resultatet. Den kunne dessuten henge seg opp i detaljer vi allerede hadde avklart eller vurdert som irrelevante på det aktuelle tidspunktet. Vi opplevde også at KI ga feilaktig informasjon om hvorvidt andre gruppemedlemmer hadde startet på en oppgave.

[Hvordan oppdaget og håndterte dere disse?]

Gjennom å jobbe med «human in the loop» kunne vi oppdage flere av disse problemene og selv vurdere hvilke forslag som tilførte verdi. Vi lærte at en realistisk utviklingsprosess krever tydelige prioriteringer, og at man på et tidspunkt må si seg ferdig med en oppgave og gå videre.
  
**Avhengighet og forståelse:**
[Ble dere for avhengige av KI?]

Gjennom store deler av prosjektet var vi opptatt av å være aktivt involvert i beslutningsprosessen. Mot slutten førte imidlertid fulle kontekstvinduer, bruksgrenser og tidspress til at vi måtte overlate mer av arbeidet til KI.

[Var det tilfeller hvor KI hindret læring?]

Ved teknisk komplekse oppgaver lot vi i større grad KI håndtere feilsøking og rettelser, fremfor å undersøke koden selv. Selv om problemene ble løst, satt vi ikke nødvendigvis igjen med en god forståelse av hvorfor de oppsto eller hvordan de ble håndtert. 
I ettertid ser vi at vi på enkelte områder prioriterte ferdigstillelse av applikasjonen fremfor eget læringsutbytte.

**Kreativitet og problemløsning:**
[Påvirket KI deres egen kreativitet?]

Design thinking innebærer blant annet å arbeide iterativt, diskutere og utforske ulike løsninger. Manuell skissering og idémyldring utfordrer vår egen kreativitet og problemløsningsevne på en annen måte enn når disse oppgavene overlates til KI.

[Eksempler på situasjoner hvor KI begrenset kreativ tenkning]

Erfaringene med Impeccable illustrerte denne utfordringen. Selv om KI gjorde det mulig å utforske flere designretninger på kort tid, fremsto mange av forslagene som generiske. Når man tar utgangspunkt i KI-genererte forslag, kan man fort bli låst til løsningene som presenteres, fremfor å utforske egne ideer. Vi mener derfor at KI kan støtte den kreative prosessen, men ikke bør erstatte den.

### 4.3 Sammenligning: Med og uten KI
[Reflekter over hvordan prosjektet ville vært uten KI]

**Hva ville vært annerledes?**

Uten KI ville vi i større grad blitt utfordret til å bruke vår egen kreativitet og analytiske evne gjennom design- og utviklingsprosessen. Samtidig ville en større del av tiden gått til manuell implementering og feilsøking. En viktig del av utviklingsprosessen er å jobbe iterativt med tilbakemeldinger fra reelle brukere. Dette er noe KI ikke kan erstatte, og som vi dessverre ikke rakk å gjennomføre i ønsket grad.

**Hvilke deler av prosjektet ville vært vanskeligere/lettere?**

De tekniske delene av prosjektet, særlig backend-utviklingen, ville vært betydelig vanskeligere uten KI. Vi ville sannsynligvis måttet redusere omfanget og kompleksiteten til applikasjonen. På den andre siden kunne manuell implementering gitt oss større eierskap til kodebasen og en dypere forståelse av de tekniske løsningene.
  
**Ville sluttresultatet vært bedre eller dårligere?**

Det er vanskelig å fastslå om sluttresultatet ville hatt høyere kvalitet uten KI, ettersom arbeidsprosessen og omfanget av applikasjonen ville vært annerledes. KI gir gode forutsetninger for å utvikle fungerende løsninger, men et godt sluttresultat krever også menneskelige vurderinger, iterasjoner og testing med målgruppen. En fungerende applikasjon er ikke nødvendigvis det samme som en applikasjon som dekker brukernes behov.

### 4.4 Samlet vurdering
[Konklusjon: Hvordan påvirket KI sluttresultatet totalt sett?]

**Var KI en netto positiv eller negativ faktor?**

Innenfor prosjektets tidsrammer vurderer vi KI som en netto positiv faktor. Teknologien gjorde det mulig å utvikle en applikasjon med et omfang og en kompleksitet som ellers ville vært urealistisk for oss. Selv om bruken medførte utfordringer knyttet til kvalitetssikring, avhengighet og læring, opplevde vi at fordelene samlet sett veide tyngre enn ulempene.

**Hva var den viktigste lærdommen om å bruke KI i utviklingsprosessen?**

En viktig lærdom var at vi overvurderte hvor mye KI kunne gjennomføre parallelt. Til tross for at vi la vekt på en kodebase organisert i vertikale skiver og med «loose coupling», opplevde vi at mange oppgaver måtte gjennomføres sekvensielt. Flere stories innebar endringer i de samme dokumentene og kodefilene, noe som økte risikoen for mergekonflikter. Kombinert med reviews av hverandres kode førte dette til at implementeringen tok betydelig lengre tid enn forventet. Vi erfarte dermed at KI-ens evne til rask kodegenerering ikke nødvendigvis gjenspeiler hastigheten i den samlede utviklingsprosessen.

---

## 5. Etiske implikasjoner

### 5.1 Ansvar og eierskap

**Hvem er ansvarlig for koden når KI har bidratt?**

Vi mener at ansvaret fortsatt ligger hos utvikleren eller selskapet. Dersom man velger å bruke KI-generert kode, må man også ta ansvar for risikoen som følger med dette. Ansvaret kan ikke overlates til KI, ettersom det i praksis ville gjort det mulig å fraskrive seg ansvar for feil og mangler. Dette er særlig problematisk i et sikkerhetsperspektiv, hvor konsekvensene av feil kan være omfattende.

**Hvordan sikrer man kvalitet når KI genererer kode?**

Vi mener at «human in the loop» er avgjørende. I en profesjonell kontekst bør personer med relevant fagkompetanse vurdere kodekvaliteten og fungere som en siste kontrollinstans. KI kan bidra til å kvalitetssikre både egen og andre agenters kode, men dette bør ikke alene anses som tilstrekkelig. KI kan selv gjøre feil eller bli manipulert, og det er derfor nødvendig med kompetent menneskelig kontroll.   

**Diskuter spørsmål om opphavsrett og intellektuell eiendom**

Bruken av KI reiser flere etiske spørsmål knyttet til opphavsrett og intellektuell eiendom, blant annet fordi opphavsrettsbeskyttet materiale har blitt brukt til å trene KI-modeller. En problemstilling vi selv erfarte i designfasen, var at enkelte designforslag hadde store likheter med eksisterende design på internett. Dette utfordrer grensen mellom inspirasjon og kopiering. Vi opplever det som særlig problematisk at KI sjelden oppgir hvor ideene eller inspirasjonen kommer fra. Manglende åpenhet gjør det vanskelig for brukeren å vurdere hvor originalt innholdet er, og om det kan komme i konflikt med andres rettigheter.

### 5.2 Transparens
**Bør det være transparent at KI er brukt?**

Vi mener det bør være åpenhet om både hvordan og i hvilken grad KI er brukt. Teknologien er et kontroversielt tema, og KI-generert innhold møter ofte kritikk når det fremstår som et resultat av begrenset menneskelig innsats. Vi ser eksempler på dette i reaksjoner på KI-genererte innlegg i sosiale medier og kritikk av merkevarer som benytter KI i sin visuelle kommunikasjon, blant annet Stabburet (tidligere Nora).

Samtidig kan økt transparens bidra til å synliggjøre de positive sidene ved teknologien. Automatisering av repetitive oppgaver kan frigjøre tid til mer komplekse arbeidsoppgaver som krever menneskelig vurdering og oppmerksomhet. Åpenhet kan dermed bidra til en bedre forståelse av hvordan KI kan brukes som et hjelpemiddel, fremfor en erstatning for menneskelig arbeid.
    
**Hvordan dokumenterer man KI-ens bidrag?**

En utfordring ved dokumentasjon av KI-bruk er mengden informasjon som genereres. Gjennom studiene har vi blitt møtt med krav om å dokumentere prompter, tilhørende svar og hvordan disse er brukt videre. Dette kan resultere i svært omfattende dokumentasjon.

Et alternativ er å la KI oppsummere sitt eget bidrag. Ulempen er at man da overlater dokumentasjonsansvaret til verktøyet som skal dokumenteres. Vi mener derfor at en kombinasjon av metodene er hensiktsmessig. KI kan oppsummere hvilke instrukser som er gitt, og hvilket arbeid som er utført, mens et menneske gjennomgår og godkjenner dokumentasjonen.
    
**Hva er konsekvensene av å ikke være åpen om KI-bruk?**

Manglende transparens kan føre til svekket tillit og omdømme. Enkelte ønsker å ta avstand fra produkter som er utviklet ved hjelp av KI, og vi mener at brukerne bør få tilstrekkelig informasjon til å ta dette valget selv. Det finnes også usikkerhet knyttet til hvilke opplysninger KI-verktøy får tilgang til, og hvordan disse behandles og brukes videre. Teknologien er i stadig utvikling, noe som gjør det vanskelig å forutse hvordan informasjonen kan bli brukt i fremtiden. 

I tillegg kan manglende bevissthet rundt immaterielle rettigheter føre til juridiske og økonomiske konsekvenser, dersom KI-generert innhold kommer i konflikt med eksisterende rettigheter. Transparens er derfor viktig både for å ivareta brukernes tillit og for å synliggjøre utviklerens ansvar.
  
### 5.3 Påvirkning på læring og kompetanse

**Hvordan påvirker KI-avhengighet fremtidig kompetanse?**

Økt bruk av KI kan endre hvilke kompetansekrav som stilles innen IT og andre yrker. Dersom færre utvikler grunnleggende fagkompetanse, kan det bli vanskeligere å oppdage feil, løse problemer og gripe inn når KI ikke fungerer som forventet. Dette er særlig relevant innen datasikkerhet og håndtering av sensitiv informasjon. Uten tilstrekkelig kunnskap om blant annet kryptering og sikkerhet har man heller ikke nødvendigvis forutsetningene for å vurdere om KI-genererte løsninger er forsvarlige.

Menneskelig kompetanse er også nødvendig for videreutvikling av KI. Ettersom teknologien fortsatt kan generere feilaktig og oppdiktet informasjon, er det avgjørende at mennesker har kunnskapen og den kritiske vurderingsevnen som kreves for å korrigere den.
   
**Hvilke ferdigheter risikerer man å ikke utvikle?**

Ferdigheter innen grunnleggende og mer avansert programmering, kryptering og andre tekniske fagområder kan svekkes dersom man i stor grad overlater slike oppgaver til KI. Vi mener også at konsekvensene kan strekke seg utover tekniske ferdigheter. Dersom lese- og skriveoppgaver i økende grad automatiseres, kan det påvirke vår evne til å kommunisere og reflektere over det vi ønsker å uttrykke. På sikt kan dette også få betydning for kreativitet og nyskaping.
 
**Balanse mellom effektivitet og læring**

KI kan på kort tid utføre oppgaver som å tette sikkerhetshull og utarbeide omfattende rapporter. Det er likevel viktig at vi forstår hvordan dette arbeidet utføres, og hvordan systemene rundt oss fungerer. Læring krever tid, øving og rom for å prøve og feile. Gjennom slike prosesser kan man også oppdage alternative metoder og løsninger som er nyttige i andre sammenhenger.

Vi mener derfor at effektivisering ved hjelp av KI må balanseres mot behovet for kontinuerlig utvikling av egen kompetanse, selv når dette innebærer at enkelte oppgaver tar lengre tid.

### 5.4 Arbeidsmarkedet
**Hvordan kan utbredt KI-bruk påvirke fremtidige jobber i IT?**

Vi tror utbredt KI-bruk vil endre måten man arbeider på innen IT. Oppgaver som tidligere krevde betydelig tid og teknisk kompetanse, kan i dag i større grad automatiseres. Dette kan redusere behovet for arbeidskraft innen enkelte områder, samtidig som det oppstår nye arbeidsoppgaver og kompetansebehov. Derfor tror vi også at det vil bli stilt krav til bredere kompetanse hos de som jobber med IT og utvikling. I stedet for å for eksempel kun jobbe med backend-utvikling, vil du i fremtiden også måtte ha kompetanse fullstack, design, universell utforming og mer. Ansvaret vil gå fra praktiske oppgaver til en produkteierrolle, hvor KI fungerer som de praktiske arbeiderne i et team.

Et eksempel er DNB, som varslet kutt på rundt 400 årsverk, blant annet som følge av KI. Dette illustrerer hvor raskt etterspørselen etter menneskelig arbeidskraft kan endre seg som følge av den teknologiske utviklingen. Vi tror fremtidens arbeidsmarked i større grad vil stille krav til hvordan man anvender KI, fremfor at alle oppgaver nødvendigvis skal utføres manuelt.

**Hvilke roller vil bli viktigere/mindre viktige?**

Vi tror roller knyttet til sikkerhet, kvalitetssikring, arkitektur og brukerforståelse vil få økt betydning, mens repetitive oppgaver og deler av den grunnleggende kodingen i større grad kan automatiseres. Dette betyr ikke at programmeringskompetanse blir mindre viktig. For å kunne vurdere KI-generert kode må man fortsatt ha tilstrekkelig teknisk forståelse.

Vi tror også at praktiske yrker, som rørlegger og elektriker, kan bli relativt viktigere, ettersom KI foreløpig ikke kan erstatte disse på samme måte som enkelte administrative oppgaver og kontorarbeid.
  
**Deres refleksjoner om fremtidig karriere i en KI-drevet verden**

Vi ser både muligheter og utfordringer knyttet til vår fremtidige karriere. KI gjør det mulig å gjennomføre oppgaver vi ellers ikke ville hatt tilstrekkelig kompetanse til å utføre. Samtidig kan det bli vanskeligere for nyutdannede å komme inn på arbeidsmarkedet dersom oppgaver som tidligere ga verdifull erfaring i juniorstillinger, i større grad automatiseres. For oss blir det derfor viktig å følge utviklingen innen KI, samtidig som vi videreutvikler vår egen faglige kompetanse og evne til selvstendig problemløsning.

### 5.5 Datasikkerhet og personvern

**Hvilke data delte dere med KI-verktøy?**

Vi delte relativt lite personopplysninger med KI. Informasjonen Claude Code hovedsakelig fikk tilgang til, besto av kildekode, spillinnhold, planleggingsdokumenter, tester, tilbakemeldinger fra faglærer og informasjon fra GitHub, som issues, PR-er og CI-logger.
KI hadde også tilgang til navn og brukernavn til gruppemedlemmene, samt lokale filstier og Git-konfigurasjon.
    
**Potensielle risikoer ved å dele kode og data med KI**

Når man deler informasjon med KI-verktøy, behandles denne av en ekstern aktør, i vårt tilfelle Anthropic. Hvor lenge informasjonen lagres, og hvordan den eventuelt brukes videre, avhenger blant annet av kontoinnstillingene. Dette har vi ikke dokumentert nærmere. En annen risiko er at KI utilsiktet kan få tilgang til sensitiv informasjon, som passord, API-nøkler og personopplysninger.

**Hvordan skal man tenke på sikkerhet når man bruker KI?**

Vi mener at KI kun bør få tilgang til informasjonen som er nødvendig for å utføre den aktuelle oppgaven. Underveis i prosjektet etablerte vi blant annet en regel om at passord og annen sensitiv informasjon skulle maskeres i promptloggen. Vanlig praksis er at relevante API-nøkler og passord blir lagt i en env-fil i en egen gitignore-mappe, dette har vi også fulgt ved at det ikke er blitt committet til GitHub.

Gjennom KI-review avdekket vi også at databasefeil kunne føre til logging av personopplysninger, noe vi fikk rettet. Ettersom målgruppen vår omfatter mindreårige, er personvern særlig viktig. Vi avgrenset imidlertid prosjektet slik at en fullstendig personvernvurdering knyttet til blant annet behandlingsansvar og rettslig grunnlag ligger utenfor skoleprosjektet (#24 og NFR-3). Dette måtte vært avklart før en eventuell videre lansering av applikasjonen.

---

## 6. Teknologiske implikasjoner

### 6.1 Kodekvalitet og vedlikehold

**Hvordan påvirker KI-generert kode langsiktig vedlikehold?**

Som nevnt tidligere opplevde vi at KI ofte genererte ny kode fremfor å gjenbruke eksisterende kode. Dette kan gjøre det vanskeligere å vedlikeholde applikasjonen på sikt, ettersom en endring potensielt må gjøres flere steder. Det er derfor viktig å legge gode føringer for kodestruktur og gjenbruk fra starten av, slik at man ikke ender opp med mye teknisk gjeld. Den skriver også kode som ikke nødvendigvis er lett å lese for mennesker.
  
**Er KI-kode like forståelig som menneskeskrevet kode?**

Vi tenker at KI-generert kode i utgangspunktet kan være like forståelig som menneskeskrevet kode. Forskjellen ligger kanskje mer i at man ikke har vært gjennom tankeprosessen bak koden selv. Når man skriver kode manuelt, får man gjerne en annen forståelse av hvorfor ting er gjort på en bestemt måte. Igjen kreves det føringer fra mennesket om hvordan koden skal genereres.

**Utfordringer med å debugge KI-generert kode**

En utfordring med å debugge KI-generert kode er at man ikke nødvendigvis kjenner koden godt nok til å vite hvor man skal begynne å lete etter feil. Vi overlot derfor mye av feilsøkingen til KI. Dette fungerte godt i mange tilfeller, men gjorde oss samtidig mer avhengige av KI. Dersom vi skulle videreutviklet applikasjonen over lengre tid, ville det vært viktig å bruke mer tid på å sette oss inn i selve kodebasen.

### 6.2 Standarder og beste praksis
**Følger KI alltid beste praksis og industristandarder?**

Nei, dette er noe man ikke bør stole blindt på. Vi har sett flere eksempler i media på at KI ikke følger reglene den har fått, blant annet med OpenAIs agenter i et testmiljø. Microsoft har også nylig omtalt hvordan KI kan kommunisere på måter som er vanskelige for mennesker å forstå. Derfor er kritisk tenkning svært viktig, og det viser også viktigheten av å selv kunne ha kontroll på det KI gjør.

**Eksempler på hvor KI foreslo utdaterte eller dårlige løsninger**

Dette merket vi allerede da Claude genererte designkonseptene våre. Det ene designet var som å se T-banekartet i Oslo, mens et annet lignet veldig på Habbo Hotel fra 2000-tallet. Vi opplevde at KI var dårlig til å komme med noe helt nytt, og at mye av det den genererte lignet på design som allerede eksisterte. KI har fortsatt en del å gå på når det gjelder å være innovativ og nyskapende.
  
**Viktigheten av å validere KI-forslagene**

Dette er ekstremt viktig. Bare fordi KI foreslår en løsning, betyr ikke det at det er en god løsning. Som vi selv erfarte, er KI ganske god til å etterligne det som allerede finnes. Det er derfor viktig at vi selv vurderer om det KI genererer, er noe vi faktisk ønsker å gå videre med, og om det følger dagens standarder.

### 6.3 Fremtidig utvikling
**Hvordan tror dere KI vil påvirke programvareutvikling fremover?**

Vi ser allerede nå at flere innen IT sliter med å få seg jobb. Når vi ser på stillingsannonser på Finn.no, opplever vi at mange av stillingene er rettet mot seniorutviklere med flere års erfaring, og at det er færre juniorstillinger. Ut fra det vi selv har erfart gjennom prosjektet, tror vi at det i fremtiden vil bli mindre vanlig å skrive kode manuelt, og at KI i større grad vil ta seg av denne delen av utviklingen.
  
**Hvilke ferdigheter blir viktigere for utviklere?**

Vi tror kvalitetssikring, utarbeidelse av gode retningslinjer, sikkerhet, personvern og etikk vil bli svært viktig fremover. Det å kunne forstå og vurdere det KI genererer, vil nok bli en større del av utviklerens arbeidshverdag. Hvem vet, kanskje en del av utviklerens jobb i fremtiden blir å lære seg å forstå måten KI kommuniserer på?

**Deres anbefalinger for hvordan man bør bruke KI i utviklingsprosesser**

Vi anbefaler å bruke KI som et hjelpemiddel, uten å miste sin egen kreative og selvstendige tenkning. Det vi synes er skummelt med KI, er at man fort kan overlate så mye av arbeidet til den at man selv slutter å reflektere og tenke gjennom ulike løsninger.

---

## 7. Konklusjon og læring

### 7.1 Viktigste lærdommer
[Liste de 3-5 viktigste tingene dere lærte gjennom prosjektet]

1. Viktigheten av «human in the loop»: Vi lærte at vi ikke kan stole blindt på det KI genererer. Det er viktig å selv være med i prosessen, ta avgjørelser og kvalitetssikre arbeidet underveis.
   
2. Struktur og god planlegging: Gjennom BMAD-metodikken lærte vi hvor viktig det er å ha god dokumentasjon, tydelige krav og en strukturert arbeidsprosess før man går i gang med selve utviklingen.
   
3. Balansen mellom effektivitet og egen læring: Vi erfarte hvor mye det er mulig å utvikle på kort tid ved hjelp av KI, men også hvor fort man kan bli avhengig av den. Det er viktig å ikke overlate så mye til KI at det går på bekostning av egen kompetanse, forståelse og kreativitet.

4. Realistiske forventninger til parallelt arbeid: Rask kodegenerering betyr ikke nødvendigvis en tilsvarende rask utviklingsprosess. Avhengigheter, mergekonflikter, bruksgrenser og kvalitetssikring må tas med i planleggingen.

### 7.2 Hva ville dere gjort annerledes?
[Reflekter over hva dere ville endret hvis dere skulle startet på nytt]

**Tekniske valg**

Dersom vi skulle startet på nytt, ville vi etablert tydeligere føringer for kodestruktur, gjenbruk og testing fra starten av. Dette kunne redusert behovet for opprydding og forbedringer senere i prosjektet. Vi opplevde også at ting tok lengre tid enn forespeilet, og vi støtte stadig på bruksgrenser, noe som gjorde at byggingen tok langt mer tid enn forventet. Dette førte til at vi ikke hadde tid til en ordentlig playtest, og derfor ble den avlyst og erstattet med et demomiljø. I tillegg førte det til at KI-motoren vi ønsket i V2 ikke ble klar til innlevering. Hadde vi startet på nytt, ville vi nok satt av bedre tid til bygging, slik at vi kunne kjørt disse testene og laget en ordentlig V2 med KI-motor og endringer basert på brukerinnsikt.

**Bruk av KI**

Vi ville planlagt bruken av kontekstvinduer og tilgjengelig kapasitet bedre, slik at vi i større grad kunne beholdt «human in the loop» gjennom hele utviklingsprosessen. Videre ville vi etablert tydeligere kriterier for når en oppgave kunne anses som ferdig, fremfor å bruke unødvendig tid på nye forbedringsforslag. Vi ville også prioritert å sette oss bedre inn i den genererte koden for å øke læringsutbyttet og redusere avhengigheten av KI.

**Samarbeid og organisering**

Selv om samarbeidet fungerte godt, kunne vi etablert en tydeligere fordeling av brukerreiser, epics og stories før implementeringen startet. En slik arbeidsfordeling kunne gitt både gruppemedlemmene og Claude bedre oversikt over ansvarsområdene, og potensielt redusert risikoen for dobbeltarbeid og mergekonflikter. Dette forutsetter imidlertid at arbeidsfordelingen følges, noe vi erfarte at KI ikke alltid gjorde. Det ville derfor fortsatt vært nødvendig med jevnlig koordinering mellom gruppemedlemmene.

### 7.3 Anbefalinger
[Deres anbefalinger til andre studenter som skal bruke KI i utvikling]

**Råd om effektiv bruk av KI**

Vi anbefaler å bruke subagenter til avgrensede oppgaver som kan gjennomføres parallelt, samtidig som mennesker beholder kontrollen over sentrale beslutninger. I kreative prosesser anbefaler vi å gjennomføre deler av arbeidet uten KI. Manuell skissering, diskusjon og idémyldring i gruppa kan åpne for flere perspektiver og løsninger enn dersom man utelukkende tar utgangspunkt i KI-genererte forslag.

**Fallgruver å unngå**

Ved omfattende utviklingsprosjekter bør man sørge for tilstrekkelig kapasitet på KI-abonnementene og ta høyde for eventuelle bruksgrenser i planleggingen. Man bør også unngå å bruke uforholdsmessig mye tid på forbedringsforslag som ikke er nødvendige for prosjektets mål. Prioritering og tydelige avgrensninger er avgjørende for å komme i mål. Ved parallelt arbeid er det viktig å kartlegge avhengigheter mellom oppgavene og vurdere risikoen for at flere agenter eller gruppemedlemmer endrer de samme filene.
  
**Beste praksis dere oppdaget**

Vi erfarte at god dokumentasjon, presise instrukser og relevant kontekst hadde stor betydning for kvaliteten på KI-generert arbeid. Vi anbefaler BMAD-metodikken som et rammeverk for å strukturere utviklingsprosessen. Vi anbefaler også å bruke uavhengige agenter til kodegjennomgang og å dokumentere avgjørelser fortløpende. Dette kan bidra til bedre kvalitetssikring og redusere risikoen for at KI gjenopptar problemstillinger som allerede er avklart.

Avslutningsvis mener vi at KI bør brukes på en måte som støtter både utviklingsprosessen og egen læring. Målet bør ikke bare være å ferdigstille en fungerende applikasjon, men også å utvikle kompetansen som kreves for å forstå, vurdere og ta ansvar for det som blir produsert.

### 7.4 Personlig refleksjon (individuelt)

**Magnus Olav Dahl:**
Jeg har lært mye om hvordan KI, LLM-er og agenter fungerer, og hva som er "under panseret". Jeg føler selv at jeg har fått en ganske god forståelse for teorien og hvordan språkmodeller og agenter fungerer, med tanke på kontekstvinduer, tokens, og ulike modeller. Det har vært lærerikt å få se hele utviklingsprosessen fra product brief til ferdig produkt. Jeg har en mye bedre forståelse for hva som kreves for å utvikle en fungerende app/nettside, og verktøyene som er nødvendig for å mestere utvikleryrket. Jeg må si at omfanget skremmer meg litt, da det er veldig mye du skal ha kontroll på. Dette gjelder spesielt GitHub og hvor viktig det er for både versjonskontroll og CI/CD/testing. Det har også vært veldig lærerikt å jobbe så mye med KI i praksis, fordi da har jeg sett mye av teorien fra forelesningene i praksis, spesielt hvordan du kan bruke opp kontekstvinduet utrolig fort med mange store oppgaver, og hvordan begrensninger i tokenbudsjetter også begrenser mulighetene.

**Sara Holte Næss:**
Gjennom dette faget har jeg fått en bredere forståelse av hvordan KI kan og vil bli brukt til programmering, og utfordringene dette også vil bringe i fremtiden. Forelesninger og erfaringer gjennom det praktiske arbeidet har lært meg hvordan man effektivt kan bruke kontekstvinduer, agenter og modeller for å optimalisere resultatet. Likevel har jeg også sett hvor enkelt det er å lage applikasjoner ved bruk av KI. Jeg tror dette vil bli en utfordring i fremtiden, ettersom mangel på grunnleggende kompetanse i programmering, sikkerhet og immaterielle rettigheter fort kan føre til at sensitiv informasjon kommer på avveie, at det oppstår flere sikkerhetshull, og at konflikter om opphavsrett blir mer vanlige. Dette så jeg selv da jeg gjorde code review av Story 1.3, hvor reviewagentene fant ut at en databasefeil kunne logge e-postadressen og passordhashen til spilleren, noe jeg ikke ville sett på egen hånd. Det å se hvor effektivt KI kan generere kode og hele applikasjoner på såpass høyt nivå har vært veldig lærerikt, men jeg ser også hvordan dette i større organisasjoner fort kan bli veldig kostbart når man sammenligner vår  bruk av tokens og størrelsen på produktet vi har laget. Allerede i UX-fasen stoppet agentene mine tre ganger på bruksgrensen, og mot slutten måtte vi fordele oppgavene etter hvor mye kapasitet hver konto hadde igjen.

**Sara Eggen:**
Jeg har tidligere jobbet med HTML og CSS gjennom interaksjonsdesignstudiet, og det har vært imponerende å se hvor langt utviklingen med KI har kommet. Underveis skulle jeg gjerne hatt en bedre forståelse av programmeringsspråkene for å lettere forstå koden Claude genererte. Jeg har samtidig erfart hvor viktig et godt forarbeid er, særlig gjennom dokumentasjon som PRD-en og ivaretakelse av innsikten fra ungdommene i utviklingsprosessen. Gjennom prosjektet har jeg fått et godt utgangspunkt for å kunne utvikle egne applikasjoner. Jeg har fått kjennskap til BMAD-metodikken, prompting og betydningen av å gi KI tilstrekkelig kontekst. Jeg har også erfart hvordan begrensninger i kontekstvindu og abonnementskapasitet kan bremse utviklingsprosessen. Jeg hadde ingen tidligere erfaring med Claude eller GitHub, men har nå fått en forståelse av versjonskontroll, samarbeid, commits, PR-er og merging. Fra å være helt ukjent med verktøyene kan jeg nå navigere i begge på en mer selvstendig og trygg måte.

---

## 8. Vedlegg (valgfritt)

**Skjermbilder av applikasjonen**
Skjermbildene av applikasjonen er vedlagt i Git repository under mappen kalt "docs/skjermbilder/."
  
**Lenke til GitHub repository**
https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring
  
**Annen relevant dokumentasjon**
Lenken til spillet: https://g13-dahl-eggen-naess-ring.vercel.app/

All annen relevant dokumentasjon finnes inne i git prosjektet vårt. 

---

**Ordantall:** [7000]

**Forventet lengde:** 3000-5000 ord (avhengig av gruppestørrelse og prosjektets kompleksitet)
