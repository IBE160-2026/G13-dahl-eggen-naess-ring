---
title: LifeMode EXPERIENCE
status: final
created: 2026-11-11
updated: 2026-12-03
name: LifeMode
sources:
  - .docs/planning-artifacts/prds/prd-IBE160-G13-2026-10-22/prd.md
  - PRODUCT.md
  - .docs/planning-artifacts/ux-designs/decisions.md
design: DESIGN.md
mockups:
  - mockups/index.html
  - mockups/oversikt.html
---

# LifeMode — Experience Spine

> **Final, 2026-11-23.** This describes how round 3 works (`mockups/index.html`, Ringer's layout in Speilet's style), built from the team's revisions in `../decisions.md`. It started from saegg1205's shared spine and keeps its 28 surfaces, states and journeys, with round 3's decisions on top. This spine is self-contained: the `ux-IBE160-G13-2026-11-17/` folder is history only and binds nothing. The group chose round 3 as the direction on 2026-11-22 (#95), took its job and shift rules into the PRD (#105), and decided that stress costs nothing extra during play (#106). On 2026-11-23 the group approved the last open UX decisions: the wellbeing bands (#111), unread marks (#112), one-off shift pay with next month's wage (#114) and FR-35 left out (#115). The spine is final. The PRD wins on product rules. This spine wins over the mockup.
>
> Every choice here is a team decision or a PRD rule. What waits on the PRD, architecture or rule set is listed under Open Questions.

## Foundation

- **Form factor:** a web app, mobile-first at 390 × 844, working from 320 CSS px up to tablet and desktop with no horizontal scroll (NFR-1). It is not a PWA and has no offline mode.
- **UI system:** no component library. The frontend is Next.js with CSS Modules; routes, screens, data and styling follow architecture AD-17 to AD-19. `DESIGN.md` is the visual identity.
- **The server decides everything (FR-6–FR-8):**
  - The frontend never calculates or formats an amount.
  - Every figure and game sentence comes finished from the engine in Norwegian bokmål.
  - The frontend owns only UI text (labels, buttons, empty states).
- **Time:** shown as a month name, age and year ("November · 16 år · 2027"), never "måned X av 60" or "År N av 5".
- **The player's name:** the player picks a nickname at sign-up (PRD FR-1, PR #100). Game text uses it ("Hei Mak!"). Only the player sees it.
- **Words the player sees.** One word per concept, in every surface and in the engine's texts:

  | PRD term | Player sees |
  |---|---|
  | Activity slot | «fri kveld» (unit), «Kveld 1», state «planlagt» / «Tom» |
  | Activity / one-off shift | «aktivitet» / «vakt» |
  | Extra shifts | «ekstravakter» |
  | Echo badge | «Tidligere valg» |
  | Spending level low/normal/high | «Hvor mye bruker du i måneden?» Lite / Vanlig / Mye |
  | Threshold | «trivselsmålet» (never bare «målet») |
  | Life goal / savings target | «livsmålet» / «sparemålet» |
  | Car licence / moped licence | «Billappen» / «Mopedlappen» |
  | Money view | «Penger» (tab), «Banken» (screen title) |
  | Minimum payment | «det minste» with an (i) |
  | Payment plan | «Del opp hele kortgjelden» |
  | Disclosure | «Forenklet», then an (i) |
  | Rule 8 trigger status | «Ingen krise på vei» / «Krise i <måned> hvis du fortsetter nå» |
  | Card use on/off | «Bruk kortet» |
  | Device | «mobil eller PC», «overalt» |
  | (2026-12-08, Story 5.1) Chrome the frontend writes, because it depends on the page session | Sticker and inbox count «1 ny» / «2 nye», named «1 ny melding» / «2 nye meldinger»; the Mobil tab or rail «Mobil, 1 ny» / «Mobil, 2 nye»; the arrival «Ny melding fra Emma.» / «Ny melding fra Emma, og 2 til.» and the toast's «og 2 til»; the sticker with nothing new «Mobil»; the toast's hidden «Ny melding fra» before the name and its × «Lukk varselet»; «Ny», a screen reader's word for an unread row; the inbox's round back link «Tilbake til Hjem» and the thread's «Tilbake til meldingene»; the empty inbox «Ingen meldinger ennå.»; an unknown message «Fant ikke meldingen» with «Denne meldingen finnes ikke i mobilen din.» and «Til meldingene». The inbox's headings «Nye i <måned>» and «Tidligere» are engine texts |

## Information Architecture

**Navigation.**
- Mobile: a tab bar with **Hjem · Plan · Mobil · Jobb · Penger**.
- Tablet and desktop: the same five items in a rail on the left.
- (2026-12-07, Story 3.1) Until an area is built, its item is left out: the tab bar and rail show only built areas (Hjem and Penger from Story 3.1), never a link to a page that isn't there. They show only when no full-screen gate is up, so they are hidden on the start screens and the setup steps (the look and the gift).
- Desktop: a phone pane on the right that always shows Meldinger unless the player opened Melding, Penger or Jobb there. (2026-12-08, Story 5.1) Until area routes open in the pane, the pane shows Meldinger on Hjem and Penger; a row opens Melding (`/mobil/[id]`) in the centre column, and `/mobil` works the same at every width, with no pane beside it. Opening areas in the pane is deferred (`deferred-work.md`), as Story 3.1 did for the bank.
- Hjem is home. Året, Hendelse, Resultat, the card warning, crisis and year end are reached from Hjem and count as Hjem in the navigation. Log in, sign-up, the gift, the recap and the ending have no tabs or rail.
- Sheets (interest, add an activity below 1100 px, and the menu's nickname and password sheets) stack one level deep and never on top of each other. The menu is its own route, `/meny`, so its sheets stay one level deep.

The second column is the round 3 mockup's anchor, for finding a surface in `mockups/index.html`. The app's routes are set by architecture AD-17 (`/hjem`, `/plan`, `/mobil`, `/jobb`, `/penger`, `/aaret`, `/meny`, `/om-tallene`, and outside the game `/`, `/logg-inn`, `/ny-bruker`, `/glemt-passord`, `/nytt-passord`, `/personvern`). Events, results, the card warning, crisis, year end, the recap, the start screens and the ending have no route: the game state decides when they show.

| # | Surface | Mockup anchor (round 3) | Reached from | Purpose (PRD) | Mocked |
|---|---|---|---|---|---|
| 01 | First screen | `#landing` | App open, logged out | Lag bruker / Logg inn (UJ-1) | yes |
| 02 | Create user | `#opprett` | 01 | Email once (shown back for checking), password, **nickname** with a live preview, stay logged in (FR-1, NFR-3) | yes |
| 03 | Log in | `#logginn` | 01 | Email, password, stay logged in (unticked), forgot password (FR-2, FR-5) | yes |
| 04 | Forgot password | `#glemt` | 03 | The same answer whether or not the email exists; in the playtest, where no email is sent, it points to the team (FR-3, NFR-11) | yes |
| 05 | Life goal | `#start` | 02 | One of three goals (FR-9) | yes |
| 06 | Avatar | `#start` | 05 | Six preset looks; the choice recolours the mirror figure (FR-10). Its own step after 05 on the setup gate (`/hjem`), not one screen with 05 as in the mockup (changed in Story 2.4) | yes |
| 07 | Pengegave and first choice | `#gave` | 06 | Random gift, first real choice (FR-11) | yes |
| 08 | Month hub and room | `#hjem` | Every month, after its event if it has one | Timeline, mirror with room layers and entries, this month's money, accounts, wellbeing, next month (FR-14, FR-34, FR-49) | yes |
| 09 | Message notification | toast at the top of 08 | 08, below 1100 px | A new message, like an SMS | yes |
| 10 | Phone: messages | `#telefon` | Tab, sticker "2 nye", pane | Read-only inbox (FR-54) | yes |
| 11 | Phone: conversation | `#melding` | 10 | One thread; an invitation can go in the plan (FR-55). (2026-12-10, Story 6.2) Built: an invitation's thread shows its activity under the bubble (the engine's «Invitasjon fra Ida», cost and effect, description) with «Legg i planen», which places it on the first free evening, and «Nei takk», a link back to the inbox that sends nothing. «Legg i planen» is locked with the plan's reason. Once placed the card gives way to «Lagt i planen.», which takes focus, and the place is announced («Kino er lagt på Kveld 1.»); after its month the thread reads «Invitasjonen gjaldt bare i <måned>.». In its own month, if its activity can't be placed (a flag changed since it arrived), the thread gives the plan's reason, or else «Du kan ikke legge denne i planen nå.» (review of #389, 2026-12-11). | yes |
| 12 | Event | `#hendelse` | Opens an active month, before its hub | Dimmed mirror, what the player has (current account, savings, debt, fixed costs), options as actions with kroner (FR-13). The marker on the dimmed mirror is the nickname, not the event as in the mockup (an event title doesn't fit the 16-character marker), and the page title is the event's title (changed in Story 2.5). An option the current account and savings together can't cover is locked and reads «Mangler …» with what is missing (FR-45; savings counted from Story 3.4, 2026-12-10: before, only the current account counted). An option savings can cover is pickable, and picking it moves the rest from savings first | yes |
| 13 | Result | `#resultat` | 12 | Chips, "Tidligere valg", "Hvorfor?", what changed | yes |
| 14 | "Hvorfor?" | inline on 13 | 13, money | Cause behind a change (FR-36, FR-38) | yes (inline) |
| 15 | Month plan | `#plan` | Tab, sticker «Planlegg n kvelder» | Free evenings by tapping: activities and one-off shifts (FR-47, FR-52, FR-53). (2026-12-10, Story 6.1) Built: the route `/plan` and the Plan tab between Hjem and Mobil, with the bare coral dot («Plan, noe nytt») while free evenings are left. «Kveldene i <måned>», «4 frie kvelder · 1 planlagt», one slot row per free evening («Kveld 1», the activity, «−129 kr · Sosialt +4 · Stress −1» or «Gratis · Stress −5», a round ×; empty rows «Tom»), the quiet locked line («Skole tar resten av uka», «Skole og jobb …», «Jobb …»), «Samme kvelder som i <måned>» with what didn't fit and why, and «Aktivitetene koster». The add list has Fritid | Jobb (Jobb: «Du har ingen jobb ennå.» or «Ingen vakter denne måneden.» until Story 6.7), each activity with its cost and effect, a check when placed, and the engine's lock («Alle de frie kveldene er fylt opp. Fjern en aktivitet først.», «Mangler 249 kr»). Below 1100 px «+ Legg til» opens it in a sheet titled «Kveld n»; from 1100 px it stands beside the evenings and + places on the first free one. Focus goes to the filled evening after a place, to the evening's «Legg til» after a remove (the list's heading from 1100 px), and to the first evening after «Samme kvelder»; each change is announced. The recap gets «Planlagt» («1 av 4 frie kvelder»). Not yet: the hub sticker «Planlegg n kvelder», D26's first-plan disclosure and one-off shifts (6.7). (2026-12-10, Story 6.2) Built: the plan is lived at continue. An evening that continue would drop as things stand carries the engine's warning under its cost on the warn tint («Blir ikke noe av: mangler 78 kr.» or «Blir ikke noe av: kan ikke gjøres nå.»), and «Aktivitetene koster» sums only what continue would pay. An invitation activity is in the list only in the month its invitation arrived, with «Invitasjon fra Emma» above its cost. The sheet closes when a newer view fills its evening, and after «Samme kvelder» the announcement says «Planen er fylt ut.» only when no free evening is left («Aktivitetene fra forrige måned er lagt inn.» otherwise). | yes |
| 16 | Job | `#jobb` | Tab, sticker «Jobb 14 t i uka», pane | Job, wage, hours, the weekly limit, offers, ask for more or fewer hours, one-off shifts, end extra shifts, quit (FR-47, FR-56). (2026-12-10, Story 6.3) Built: the route `/jobb` and the Jobb tab (between Mobil and Penger; Plan joined between Hjem and Mobil with Story 6.1), the hub's sticker «Jobb 10 t i uka» while a job runs, the job card (workplace, role and rate, «Faste timer», the hours this month, «Mest du kan jobbe», «Lønn i <month>») and «Si opp jobben» with what is left without the job. Hours requests, extra shifts and one-off shifts come with Stories 6.6 and 6.7; the pane still shows Meldinger. (2026-12-10, Story 6.4) Built: the summer job taken shows as its own card under the job card (or «Du har ingen jobb.»), from the take through its July: «Sommerjobb», workplace · role, the terms with the hours it gets («120 t i juli · 139,40 kr i timen · 16 728 kr»), and its status: «Starter i juli» (before July the cut, or that the cap is full, when July's job hours as they stand cut it), then «Betalt i juli.», or the cut or cancel note. After a take focus goes to it. | yes |
| 17 | Money (bank) | `#penger` | Tab, accounts tile, pane | Accounts, interest, BSU, card, savings target and life goal, what comes next, buy and sell, spending, transactions, the crisis check before continuing; from 18 the card, its payment and the consumer loan (`#penger~18`) (FR-9c, FR-22, FR-23, FR-25, FR-26, FR-29, FR-45, FR-48, FR-49, FR-57) | yes |
| 18 | Wellbeing | tile on 08 | 08 | Score with a status, three parts with a status, their consequences (FR-33) | yes (tile) |
| 19 | Year | `#aar` | The timeline, "Året ›" | Life bar, money per month, what unlocks | yes |
| 20 | Card warning | `#kort` | Age 18+, first month with card interest | Card debt in kroner, no scolding (FR-31) | yes |
| 21 | Crisis month | `#krise` | A trigger at month end | Up to three choices, always a way out (FR-32) | yes |
| 22 | Driving minigame | — | Licence purchase | V2 (#51): not in the MVP, where the licence is a payment only. Turn-based, no timing (FR-51) | V2 |
| 23 | December and year end | `#aarsslutt` | December opens (after its event or crisis, if it has one) | The year's money, the year's tax, what changed, notes for anything dropped, teaser (FR-15, FR-21, FR-49) | yes |
| 24 | Welcome back | `#velkommen` | Login, a completed password reset, or an hour away | Quick recap (FR-16, UJ-2). (2026-12-09, Story 4.3) «Du er her» shows the calendar's heading, «November · 16 år · 2027», as «Året ›» does, not the mockup's «November 2027, 16 år»; the mirror carries the nickname as its marker, since every scene has one | yes |
| 25 | Ending | `#slutt`, `#slutt-hul`, `#slutt-ikke`, `#slutt-tap` | 20th birthday | Four endings, three choices that mattered (FR-41, FR-42, FR-43). (2026-12-10, Story 4.4) The mirror comes first, as in the mockup, with «20 år» as its marker; the goal fact is named as on the bank's life-goal card (goal 1 «Spart», goal 2 «Lavest fra januar <year>», goal 3 «Tilgjengelig» with «Opplevelsen ble kjøpt» or «… ble ikke kjøpt» under it). A trigger first true at the end of month 60 is named in one line under the facts. (2026-12-10, Story 4.5) «Valgene som betydde mest» follows the facts and the note: a section with its h2 and up to three native `<details>` rows (chevron, title, signed amount; a hollow win's wellbeing-only entry reads «Trivsel −4», and an entry the hollow win adds with a kroner amount ends its line with the wellbeing it lowered), each opening to the «if you had chosen differently» line and the tip as a meta line (a rule's row has no tip). With no choice to show, the section is left out | yes |
| 26 | Menu | `#meny` | Avatar in the timeline (below 768 px), rail avatar | Nickname, password, information, new life, log out, delete user (FR-4, FR-5, FR-43, FR-44) | yes |
| 27 | About the numbers | `#tallene` | 26 | All 26 disclosed simplifications, grouped by theme (FR-40) | yes |
| 28 | Offline | `#offline` (state) | Any | Readable, options locked (FR-8) | yes |
| 29 | New password | — (`/nytt-passord`) | The reset link, by email or from the team | Set a new password from a one-time link; used, expired, replaced and incomplete links (FR-3, #125) | no |

→ Composition reference: `mockups/index.html` (open `#hjem`, `#plan`, `#aar`, `#penger`, `#jobb`). `mockups/oversikt.html` shows every surface and its states on one page. The spine wins on conflict.

**Room.** The PRD's room (FR-34) is the mirror scene. There is no separate room screen.

## Voice and Tone

UI microcopy. The brand voice is in `DESIGN.md` → Brand & Style. The team's rule is **no unnecessary text**: one sentence beats a paragraph, and a label beats a sentence.

| Do | Don't |
|---|---|
| «Denne måneden» | «Stille måned» |
| «Kveld 1», «3 frie kvelder · 1 planlagt», «Planlegg 2 kvelder» | «Plass 1», «slots», «tar en kveld», «2 ledige» (fri and ledig mean the same) |
| «I desember får du 4 frie kvelder i stedet for 3, og 604 kr mindre. Ekstravaktene slutter uansett etter desember.» | «4 plasser fra desember», or a monthly loss for something that lasts one month |
| «Tidligere valg: Du sa ja til ekstravakter i september.» (as built 2026-12-11, Story 9.2: the sentence is one generic text for now, «Du valgte «{option}» i {month}.» (T-641), since a hand-written sentence per option would need a new content field) | «Ekko fra september» |
| «+56 kr rente (i)» → a sheet explains | A paragraph about interest on the screen |
| «Hvor mye bruker du i måneden?» Lite / Vanlig / Mye with kroner and examples | «Forbruksnivå: lav / normal / høy» |
| «68/100 · Det går bra», «25 lavt», «55 ok» | A colour with no word, or «Dårlig trivsel!» |
| «Snittet ditt er 61. Trivselsmålet er 50.» | «Du trenger 50», «Kravet var minst 50», «For å vinne …» |
| «Velg i lista →» beside an always-visible list | A «Legg til» button that does nothing new |
| «Mobilen er hel igjen.» «Sparemålet Billappen: 79,8 % → 72,1 %» | «Åpnet» / «Stengt» |
| «Betaler du bare det minste (i)», «Del opp hele kortgjelden» | «Minstebeløp», «betalingsavtale» |
| «Ingen nett. Du kan se, men ikke velge, før du er på nett igjen.» | «Valgene venter» (sounds as if choices are queued) |
| «−2 500 kr betalt» (sign and word) | A red number alone |
| «Legg til aktivitet» | «Trykk for å legge i en ledig plass» |
| «Du svarer med det du gjør, ikke med tekst.» | Explaining why messages can't be answered |

Senders sound like themselves (Emma, Mamma, Line at Butikken, Banken). There is no advice that reads as personal financial advice, and no alcohol or tobacco (NFR-8).

## Component Patterns

Behavioral. Visual specs are in `DESIGN.md` → Components.

| Component | Behavioral rules |
|---|---|
| Timeline | Shown at the top of every in-game screen. «Året ›» and the month bar link to Året; the bar is a duplicate target, hidden from screen readers. «Året ›» is named «Året, » plus the engine's timeline heading, «Året, November · 16 år · 2027» (AD-13: the frontend writes no game text; Story 4.2). Below 768 px it ends with the player's avatar, a link to the menu («Meny, Mak»), so the menu is reachable from every screen. Past, current and coming months differ by fill and outline, not only colour. |
| Scene | Only the artwork layer is `role="img"`, with a text alternative that matches the scene state and includes the marker text. Stickers are real links placed over it as siblings, never inside the image, each with count or state as text («2 nye», «Planlegg 2 kvelder», «Jobb 14 t i uka»; the first is named «2 nye meldinger»). The marker shows the nickname on the hub and the outcome on the result. (2026-12-06, Story 2.6 part 2, SE) On the first screen (01) the stickers are the mockup's three teasers «Første jobb», «Konsert lørdag?» and «Kredittkort fra 18» as plain text, not links, since a logged-out player has no area to open; they keep the sticker look and straighten on hover as the mockup draws them, and 01's scene has no marker. |
| Room layers | One layer per belonging, set from flags, so the mirror looks the same after a reload and on every device. Three in version one: moped (none / owned), licence (none / moped / car) and phone (whole / cracked / used); the team may add up to three (FR-34, configuration). A layer changes in the same view as the choice that changed it: the result, or the hub when something is sold in the bank. The scene's text alternative names every belonging («Mopeden står utenfor vinduet, og hjelmen ligger på esken.»), and the change is announced and listed in the outcome list. A licence bought in the bank or a thread (Story 8.2) changes the licence layer on the hub's mirror in the next view, announced by the purchase's own «… er kjøpt.», with no outcome line since a purchase has no result. |
| CTA button | One primary action per screen. A quiet month can be finished in one tap from 08 (principle 5). Continuing opens the next month: its event first if it is an active month, otherwise its hub (FR-49). |
| Event facts | Four small facts above the options: current account, savings, debt and fixed costs per month, engine figures (FR-13). |
| Outcome list | On results and crisis ends: one line per change, better (check), worse (arrow down) or unchanged (dash), in the order the engine sends them. Announced with the result. |
| Savings target | One option with a price, pinned in the bank (FR-57): progress from current account plus savings, the price, when it opens, and what's missing. Before continuing, progress counts the planned activities' payments and says so: «Etter planlagte aktiviteter», with the planned amount and the figure before the plan (FR-49, FR-57). The hub tile and the life goal are marked the same way. «Bytt sparemål» opens a sheet; pinning moves no money. The life goal's progress is shown below it (FR-9c). Cleared with a note when the option is taken or given. |
| What comes next | Two closed rows in the bank: next month's known costs, and activity spend this year by kind (FR-57). In month 60 the first is empty. |
| Open options | In the bank, «Kan kjøpes eller selges» (FR-48): each open option with its price, «Mangler … kr» when short, the reason when blocked, or a lock with the age. Selling shows today's value and asks once in a sheet with what it changes (FR-29). (Story 5.4, 2026-12-10) Built: each row also has the option's one-line description and «Kjøp» under it; when it can't be taken, «Kjøp» is locked with «Mangler … kr», the age or the reason as its description, so the reason is read with the button. A tap buys at once, with no sheet (the price is on the row, and it is paid from the current account and savings, never on credit); «<navn> er kjøpt.» is announced and focus goes to the section's heading. Taken and expired options leave the list. The section is hidden with no option. (Story 6.3, 2026-12-10) The jobs are not in this list: they are taken on /jobb and in their offer's thread with «Ta jobben». |
| Credit card | From 18, in the bank (FR-26, `#penger~18`): a card row in the account list, then a card section with what is used against the limit, the yearly rate and this month's interest in kroner. An overdue amount adds «Ikke betalt» and a «Betal … nå» button. «Bruk kortet» is a switch (`role="switch"`) that says where purchases go. «Slik betaler du kortregningen» is three radio cards: the whole bill (no interest), «det minste» (with how long and how much interest if only that is paid) and a fixed amount, which opens a stepper in 100 kr steps from the minimum up to the balance. A change applies from the next bill. The bills taken over at 18 (mobile, then the moped or the bus) show under What comes next (FR-23). |
| Consumer loan | In the bank from 18 (FR-25): what the player can borrow, and «Se hva et lån koster» opens a sheet. The term is three toggle buttons (12, 24, 36 months); the sheet shows the amount, the rate, the monthly payment, the last payment, the total and what the loan costs, all engine figures, before the loan is taken. In months 59–60 the row is locked with the reason (rule 6). |
| Amount entry | One pattern for every money action that takes an amount (UX-DR44): a transfer between the current account and savings (from 1 kr up to what the source holds), a BSU deposit, an extra card payment, an early payoff and the loan amount (FR-22, FR-25, FR-26, FR-45). The limits come from the view: each amount action carries `min`, `max` and `step` as integers with formatted strings (AD-13). One field labelled with what it does («Beløp å flytte»), `inputmode="numeric"`, «kr» after it, tabular figures, and the range under it as a hint linked to the field: «Fra 1 kr til 12 300 kr». A BSU deposit says what's left of the year's cap in the hint. When `step` is above 1 (the card's fixed amount in 100 kr steps, the loan in 1 000 kr steps from 5 000 kr), DESIGN's stepper sits around the field, and a button at `min` or `max` takes the locked look. The player can still type. The field looks like the account forms' fields. Confirming is a money action with the Saving state (FR-45); while it saves, the field and the direction toggles are read-only, the toggles described by the saving button, so what was sent is what shows. On success the field clears (unless it no longer holds what was sent), and the newest transaction is announced when it is this move, else «Pengene er flyttet.» (2026-12-08, Story 3.1 review). The client checks only that something is typed and that it is a whole number; every limit is checked by the server (AD-13), and each refusal gets its state in State Patterns. A BSU deposit above what's left of the cap isn't refused; it is cut to fit, and the result says how much went in (FR-22). (2026-12-08, Story 3.2) The BSU deposit is a third toggle, «Til BSU», in the same transfer; below the width where three fit on one row it takes a row of its own. A cut deposit shows the engine's note under the field («Bare 7 500 kr fikk plass under årets BSU-tak. 2 500 kr ble igjen på brukskontoen.»), and that note is announced instead of the newest row. |
| Crisis check | At the top of the bank before continuing (FR-49, rule 8): a status row with a dot and words, «Ingen krise på vei» or what would start a crisis month. When a trigger is true, the hub repeats the row above the CTA, and the CTA opens a confirm sheet with «Til banken» first and «Fortsett likevel» second. Month 59: a crisis in December is the last chance before the ending. Month 60: continuing with the trigger still true ends the game with debt (FR-41). Paying what is overdue turns the row to «Kortet er betalt». |
| BSU withdrawal | (2026-12-08, Story 3.2) «Ta ut hele BSU-en», a secondary block button under the accounts while the BSU is open, locked like the transfer (offline, while saving, a finished life, the setup). It opens a confirm sheet: what goes to the current account, the tax deduction paid back, and «BSU-en avsluttes for resten av spillet.», then «Avbryt» first and «Ta ut hele BSU-en» second, safe first as in Crisis check. While it saves, the sheet stays open with «Lagrer …» and can't be closed: «Avbryt», ×, Esc and the scrim are locked, so «Prøv igjen» never gets lost. Offline, ×, Esc and the scrim close it again: the withdrawal keeps trying behind it and the offline bar has «Prøv igjen»; «Avbryt» stays locked, since it would not cancel the withdrawal (review of #349, D1). On success the sheet closes, focus goes to the accounts' heading «Kontoene dine», and «BSU-en er tatt ut: X kr» is announced. A refusal closes the sheet and its message is the chrome line, and so does a save the server gave up or a game another device changed. The BSU row then reads «Avsluttet», and «Til BSU» is locked with «BSU-en er avsluttet.». There are no partial withdrawals. |
| Everyday costs | (2026-12-10, Story 3.3) In the bank after the spending cards, «Utgifter hver måned» lists the running costs that event options started: the event's title, the engine's kroner «i måneden» and «Stopp» (named «Stopp <title>»). A cost with binding left has «Stopp» locked with «Bindingstiden varer ut <måned>.», and every «Stopp» is locked like the transfer, and in month 60 with the same «Siste måned. …» reason as the spending cards (FR-49). A cost shows from the month it is first charged, the month after the choice. A stop applies from next month (this month's charge stays); on success the cost leaves the list, «<title> er stoppet.» is announced and focus goes to the section's heading, or to the month's transactions when the list is gone. With no running cost the section is not shown. Mobile and the ticket are not in the list: they can't be stopped (FR-23). |
| Life goal | (2026-12-10, Story 3.6) In the bank right after the accounts card (FR-9c, UX-DR23): «Livsmål: <goal>» with the engine's percentage at the right of the heading and DESIGN's «Progress» bar under it (`role="progressbar"`, labelled by the heading). Rows: goal 1 «Spart» and «Målet»; goal 2 «Tilgjengelig», or «Lavest fra januar» once a month from month 49 has closed, then «Målet» and «Gjeld» (0 kr too), with the buffer rule under it; goal 3 «Tilgjengelig» and «Målet» (the price) until the experience is bought, then «Tilgjengelig» alone with a sentence that it is bought and the goal is reached if the player isn't in the minus at 20. The percent is floored, so 100 % shows only when the target is reached. When planned payments change the figure (Story 6.1), it is marked «Etter planlagte aktiviteter» with «Før planen: N %.» beside it. Hidden with no goal. |
| Month summary | On 08 under the chips, «Hva gikk pengene til?», closed by default: everyday spending with example purchases that have no amounts of their own (FR-23, NFR-4), fixed costs, each automatic transfer from savings (FR-45), last month's evenings with their cost (FR-53), and when the player takes over the bills at 18 (FR-23, D23). (2026-12-10, Story 3.3) Built so far: «Hverdagsforbruk» with this month's spending and the level's example purchases as a meta line (young or adult examples by age), one «Faste utgifter» row with their sum and the names in a meta line («Mobilabonnement, Månedskort», then the event options' costs by event title), and in the month the player turns 18 one line, no amount, about taking over the bills. The rows open in place under the button (`aria-expanded`, `aria-controls`), as the bank's «Hvorfor?» does. With no row the summary is not shown at all. (2026-12-10, Story 3.4) Built: the month's automatic transfers from savings as one row after «Faste utgifter», «Flyttet fra sparekontoen» with their sum (unsigned, a move) and the meta line «Brukskontoen hadde ikke nok.», its mark muted like the bank's moves, not red like money out. One row with the month's total, not one per transfer, as the costs row sums its costs; the bank lists each transfer right before the payment it covers. (2026-12-10, Story 3.5) Built: the month's unexpected expense (FR-24) as its own row between «Faste utgifter» and the automatic transfers, titled by the expense's name («Mobilskjermen knuste»), with its amount as money out and a meta line saying such things happen and a buffer takes the blow; in the bank the transaction carries the same name, and its «Hvorfor?» names the rule. (2026-12-10, Story 6.5) Built: in a month that charged tax, «Skatt» is the first row, before «Hverdagsforbruk», with the month's tax as money out and a meta line saying it is this month's rise in the year's tax on the wages; the bank lists the same «Skatt» transaction, and its «Hvorfor?» names rule 3. The spending row's amount is the level's share of the wage after tax. (2026-12-10, Story 6.4) Built: in a July whose summer job was cut to fit the monthly cap, or cancelled by it, a line (no amount) after «Skatt» says so: «Sommerjobben får bare 43 t, …» or «Sommerjobben ble avlyst: …». (2026-12-10, Story 6.2) Built: «Kveldene i <måned>» after the bills line, with what last month's applied activities cost («−919 kr», or «Gratis») and each one in the meta line («Kino −143 kr · Slappe av hjemme gratis»); none when last month applied nothing. Under «Denne måneden» on Hjem, a note card «Ble ikke noe av» for each planned activity last month's end dropped («Kino ble ikke noe av. Du manglet 78 kr da mars var over.»); the ending lists month 60's the same way. |
| Disclosure (first time) | The first time a mechanism appears, a note card labelled «Forenklet» with the D-text and «Skjønner» sits under the screen's heading (FR-40), for example D26 on the first plan. After «Skjønner» it is gone on every device and playthrough (the server stores it once per account), and focus moves to the (i) beside the heading, where the same text stays. «Om tallene» lists all 26, grouped by theme. |
| Card warning | An event (FR-31): the facts first (debt, the yearly rate, interest this month, time and cost if only «det minste» is paid, with an (i), and whether the player couldn't pay or chose to pay less), then the options that are possible. Shown before the next interest charge. |
| Crisis | Up to three linked choices (FR-32). Each step shows «Valg n av maks 3», what is owed, and only options that are possible, each saying when it lands. Asking family and doing nothing are always offered on every step (FR-32b). Asking family again in the same crisis shows the stored answer («Hun har allerede lånt deg 500 kr»), moves no money and uses no step (FR-27). It ends when no trigger is true, after the third step, or when the player ignores it; the end screen lists what changed. |
| Recap | After login or an hour away (FR-16): where they are, the current account, new messages this month, how much is planned, and a teaser with a price against what they have. One button continues. (2026-12-09, Story 5.2) «Nye meldinger» counts the stored messages that arrived this month, not the event copy, so it can be one lower than the sticker. (2026-12-10, Story 5.5) With nothing left to unlock and a follow-up to an earlier choice waiting, the teaser is a generic hint instead («Noe du valgte tidligere kan komme tilbake til deg.»): one sentence, no post-it, no price and no «Du har». |
| Year end | December's summary: the year's money, the year's tax (or «0 kr» with why), the expected BSU deduction when there is a BSU, what changed, the average wellbeing against the trivselsmål, notes for planned activities that were dropped, and a teaser for the next unlock with its price (FR-15, FR-21, FR-49). Two buttons: continue, or «Ferdig for nå». Nothing locks the player out. Story 4.1 builds it without the tax, the BSU deduction and the dropped-activity notes (Stories 6.5 and 6.2). (2026-12-08, Story 3.2) The expected BSU deduction is a plain sentence under the money chips, for an open BSU only, with the reason: no tax to reduce (and the BSU still pays a higher rate), nothing deposited this year, or that it comes in when the player continues. The tax line (6.5) joins it there. (2026-12-10, Story 6.5) Built: the tax line comes first, before the BSU line, every December: «Skatt i år: 2 588 kr av 110 000 kr i lønn.» when the year's wages are above trygdeavgift's lower limit; with wages at or under it, no tax with the wages and the limit («Ingen skatt i år: du tjente 16 728 kr, og lønn opp til 99 650 kr i året er skattefri.»); with no wages, «Ingen skatt i år: du har ikke hatt lønn.». The BSU line gets two more reasons (#306): a deduction cut to the year's tax names the tax («Fradraget kan ikke bli større enn skatten din i år, 1 000 kr.»), and 1-4 kr deposited, which rounds to 0 kr, says it was too little. The continue button reads «Fortsett», not «Fortsett til januar»: it returns to December's hub, whose CTA continues. The teaser's price sits beside its sentence as «Pris: …», since a figure is never written into a text. (2026-12-10, review after merge of 6.5) The «kr ut» chip counts the year's tax with the money out, since «kr inn» is the gross wage. |
| Ending | The outcome as a heading, one sentence, three facts (saved against the livsmål, average wellbeing against the trivselsmål with a status, debt), and up to three choices ranked by size in kroner (FR-42). Each opens to the «hvis du hadde valgt annerledes» line and a tip (FR-39). A hollow win includes the choice that hurt wellbeing most. Wages have a system cause and are never ranked (FR-36). One button: «Spill på nytt». After the ending, login lands here (FR-43). |
| Toast | Below 1100 px, a card at the top of Hjem, first in reading order, when the month opens with a new message. It opens the conversation and closes with × or Esc; focus then goes to «Denne måneden». It never closes by itself and never takes focus. Its arrival is announced once («Ny melding fra Emma.»). The message stays in the inbox. On desktop the pane shows the inbox instead. (2026-12-09, Story 5.2, decided by the human) Within a month the stored messages come first, in fill order (bank, invitations, info), then the event copy, so the toast shows a real message when there is one and the copy only when it is the month's only new row. |
| Menu | Nickname and password in sheets. Log out on all devices, start a new life and delete user ask for confirmation; delete asks for the password (FR-44). |
| Info box (player information) | On sign-up before the user is created, and in the menu (NFR-3). Its contents are PRD NFR-3's player information list, the one source (#125): who the game is for, who to contact, what is stored, why, how long, how to delete it, which services handle it, what isn't done, and the browser note. The short version and the full page `/personvern` come from the same source. |
| New password (29) | `/nytt-passord` reads the token from the link's fragment and removes it from the address bar before anything else (AD-12). One field, «Nytt passord» (`autocomplete="new-password"`, paste allowed), under the heading «Lag nytt passord», and one button, «Lagre passordet», single-flight. The link is checked when the button is pressed, never on load. On success the player lands on `/hjem`, logged in, and «Passordet er endret.» is announced; every other device is logged out (FR-3). The page never fetches the game before that. States are in State Patterns. |
| Money chip | Read-only, except an interest chip, which is a button that opens the interest sheet. |
| Info button | A 24 px (i) next to a word or amount that needs a sentence: interest, the trivselsmål, «det minste», BSU. It opens a sheet. The interest sheet shows what interest is, then balance × yearly rate ÷ 12 = this month («23 500 kr × 2,87 % ÷ 12 ≈ 56 kr»), a pointer to earning more (more hours, a summer job) and the BSU rate. The texts come from the engine. (2026-12-08, Story 3.1 review) The last line reads «=» only when balance × rate ÷ 12 is whole kroner; when rule 2 rounded it, it reads «≈», such as «≈ 24 kr denne måneden», so the lines never claim an exact sum they don't have. |
| Same as last month | «Samme kvelder som i oktober» in the plan places last month's activities on free evenings, each checked as a normal placement (FR-52). Hidden when there is nothing to place. |
| Wellbeing tile | The PRD's threshold is called «trivselsmål» to the player, next to «sparemål» and «livsmål»; the number comes from the engine, and exactly the number counts as reached. Shows the score, three parts, and at least one consequence the player can act on (evenings from free time; the average so far against the threshold once month 19 is calculated, FR-33). An (i) explains the trivselsmål. The score and each part also show how it is going, in a word with a status colour (good, warn, bad). The word is always there. This row is the canonical band rule: under the trivselsmål (50 by default, configuration) is bad, from it to 9 above is ok, 10 above and up is good; stress is mirrored (100 − stress). The band comes with the figure from the engine (#111, decided 2026-11-23). Stress and Sosialt show the month's value including the plan, with «Vanligvis n» under the bar when the two differ (FR-33). (2026-12-07, Story 2.7) Until Epic 3's bank tile sits beside it, the tile is full width under «Denne måneden»; until Story 6.1 brings the evenings, its footer is «Trivselsmålet er 50.», with «Snittet ditt er n.» in front once month 19 is closed (so from month 20's hub). (2026-12-10, Story 6.2) Built: the tile reads the month with the planned activities applied (the view's after-the-plan copy), and the engine's «Vanligvis n» sits under the stress and social bars when the month's value differs from the usual one. |
| Slot row | Empty rows read «Tom». Below 1100 px → "+ Legg til" opens the add list for that evening. Empty, from 1100 px → no button; the row says «Velg i lista →» as plain text, since the list is already beside it. Filled → a × removes it, free, while the month is open (FR-53). School and work are one locked line. An empty evening has no effect (FR-52). |
| Add list | Fritid / Jobb as two toggle buttons (`aria-pressed`) that filter one list. Fritid lists activities with cost and effect. Jobb lists this month's one-off shifts with name, hours and pay («558 kr lønn i desember»), and needs a job (FR-47). The pay comes with next month's wage, at its income step (#114, rule 1). A shift takes one evening, has no wellbeing effect of its own, and has no day or date (FR-52). A placed item shows a check. When there are no free evenings, the add buttons are locked and say why: «Alle de frie kveldene er fylt opp. Fjern en aktivitet først.» From 1100 px: the right column, always visible, and a + places the item on the first free evening. Below 1100 px: a sheet titled with the evening, and a + places the item on that evening. The plan's total («Aktivitetene koster») covers activity costs only, never wages (FR-52). |
| Past-choice note | Shown only when the engine has a cause link from an effect now to an earlier choice (FR-36, FR-37 echo badges), for example the extra shifts behind fewer evenings. One sentence naming the month and the choice. A payment topped up from savings is not a cause link; «Hvorfor?» explains it from the payment order instead (FR-45). (2026-12-11, Story 9.2) Shown on the result (between the chips and «Hvorfor?»), on the event gate when the month's event is a boomerang follow-up (naming the opener's choice), and in compact form on a bank row whose own cause is an earlier choice; never on the hub, whose chips add up many entries, and never for a rule (wage, spending, transfers, interest). An answered follow-up's result and its rows also name the opener. The sentence is generic for now, «Du valgte «Låne Jonas pengene» i mai.», with the year when it was an earlier calendar year. A screen reader reads «Tidligere valg: <sentence>»; it is no live region. |
| Event option | An action plus signed kroner. The wellbeing effect is hidden until after the pick (5.12). The player picks by a tap or Enter. |
| Result | Chips (money, wellbeing), an optional past-choice note, "Hvorfor?" (expands in place, `aria-expanded`), an outcome list, and one Fortsett. A wellbeing chip shows one part's change with its sign, «Stress −2», «Sosialt +4», one chip per part that isn't 0; a part of 0 gets no chip, and a choice with both at 0 gets none (decided 2026-12-07, Story 2.7; the mockup's «Stress uendret» is dropped). |
| Offer card | From the employer in the phone and the job view: extra shifts, or the answer to an hours request. A question, one sentence of consequence, Ja takk / Nei takk. The sentence says what it leaves after spending each month and how many free evenings the new hours give next month (FR-47). It also warns when it would take free time below 50. It can be answered only in the month it arrives, then it shows as expired (FR-54, FR-55). Extra shifts are never offered while extra shifts run (FR-47). |
| Ask for hours | In the job view, for more or fewer hours, one request at a time (FR-47). The employer answers by message the next month: an offer of 2 h a week more or fewer, or a no with the reason at the limit or the floor. The player can't set hours directly. The job view also lists this month's one-off shifts; «Til planen» opens Plan with the Jobb tab chosen, and they are placed there (FR-56). |
| Option radio card | Spending and life goal. Spending: three cards with kroner and examples. The current level is marked «Dette bruker du nå»; a change shows «Gjelder fra desember» and is announced (FR-23). Changing the radio never re-renders the group, so arrow keys keep working. (2026-12-10, Story 3.3) Built in the bank after the transfer, under the heading «Hvor mye bruker du i måneden?»: each card has the engine's kroner for this month's wage, and with no wage yet every card shows 0 kr and the engine's note «Du har ingen lønn ennå, så du bruker ingenting.». The pick is announced as «<nivå>. Gjelder fra <måned>.», and picking the current level again clears the change. Locked like the transfer (offline, while saving, a finished life, the setup), and in month 60 with «Siste måned. Endringer her gjelder fra neste måned, så de får ingen virkning.» and no «Gjelder fra …» (FR-49). |
| Year chart | Each month is a button. Under the chart, ‹ month › arrow buttons (44 px) step through the months; on narrow phones the month bars are under 24 px wide, and the arrows are the equivalent control (WCAG 2.5.8). The selection updates a three-figure detail, and the month and its three figures («Mars: inn …, ut …, rente …») are read once through the one live region (`announce()`); the detail has no `role="status"` of its own (AD-19, 2026-12-08, Story 4.2). The table view lists the same data. Coming months are inert, and a month with no figures reads «Ingen tall». (2026-12-10, review after merge of 6.5) «ut» counts the month's tax with the money out, since «inn» is the gross wage. |
| Locked post-it | Shows what it is and when it opens; never tappable as an option before it unlocks (FR-18). |
| Message | Read-only. An offer can carry a short tip (FR-19), as one sentence under the offer. (Story 5.4, 2026-12-10) Built: an offer for an open option is not read-only; under the bubble its option card shows the same name, price, status and «Kjøp» as the bank's row (one view, so they can't disagree), with the tip in it. After «Kjøp» the card shows «Kjøpt.» and takes focus; after the option's last month it shows «Tilbudet varte ut <måned>.» with no button. (Story 6.3, 2026-12-10) A job's offer shows the job view's offer card instead (terms, start, preview and «Ta jobben», which starts the job next month), or a line: «Du har tatt denne jobben.», «Du har allerede en jobb.» or «Tilbudet er ikke åpent nå.». A held one-at-a-time option reads its item's own held line where it has one («Du har en jobb.») instead of «Kjøpt.». An invitation has one action, "Legg i planen", plus "Nei takk". Grouped as «Nye i <måned>» and «Tidligere», so this month's messages stay marked as new all month (FR-54). The dot (with an ink ring) and the badge clear when a message is opened, in the open page only: nothing about reading is stored, and a reload shows them again (#112, decided 2026-11-23). An invitation's «Nei takk» only closes it; nothing is sent. |
| Sheet | Native `<dialog>`: focus moves in and returns, Esc closes, a scrim click closes. One level deep. The sheet's body text is its description (`aria-describedby`), so a screen reader reads it with the title when the sheet opens: all the text of an information sheet, the warning of a confirm sheet (also when it holds a form, as «Slette brukeren?» does), and nothing for a sheet that is only a labelled form (added 2026-12-09, #323). While a save in the sheet must be followed to its answer, the sheet can be locked: ×, Esc and the scrim then do nothing (BSU withdrawal, Story 3.2). |

## State Patterns

| State | Surface | Treatment |
|---|---|---|
| Saving | Any choice | The chosen option reads «Lagrer …» and keeps focus; every option is locked (`aria-disabled`), and it is announced. No result until the server confirms (FR-6). |
| Still trying | Any choice > 5 s | «Prøver fortsatt …», retries on reconnect, never applies a choice twice. It replaces «Lagrer …» in the same place. |
| Updated on another device | Any | The screen reloads with «Spillet ble oppdatert på en annen enhet.» (FR-8) |
| Server waking | First load | A loading message within 1 s, usable within 10 s (NFR-10). |
| Login failed | 03 | «Feil e-post eller passord.» for either, focus on the email. After repeated failures: «Prøv igjen om en stund, eller lag nytt passord.» (FR-2) |
| Reset requested | 04 | After «Send lenke», the same text for every address, picked by the response's `reset_by` (AD-11). `email`, as mocked: the heading «Sjekk e-posten din» and «Har du bruker med denne e-posten, har vi sendt deg en lenke. Den virker én gang, i 60 minutter.» `team` (the playtest, no email is sent): the heading «Ta kontakt med teamet» and «I testperioden sender vi ikke e-post. Ta kontakt med teamet, så får du en ny lenke på samme måte som du fikk invitasjonen.» Both end with «Til innlogging» (FR-3, NFR-11, #125). |
| Reset link used or expired | 29 | On `410 reset_link_invalid`, by `reset_by`. `email`: «Lenken virker ikke lenger. Den er brukt, for gammel eller byttet ut med en nyere lenke.» with the link «Få en ny lenke» to 04. `team`: «Lenken virker ikke lenger. Ta kontakt med teamet for ny lenke.», with no link to 04. Focus on the message (FR-3, #125). |
| Reset link incomplete | 29 | Opened without a token: «Lenken er ikke hel. Åpne lenken på nytt fra meldingen du fikk.» The field and button aren't shown. |
| New password too short | 29 | «Passordet må ha minst 8 tegn.» on the field, focus there, `aria-invalid`, as on 02 (FR-1). |
| Sign-up closed | 02 | Playtest only, on `403 sign_up_closed`, for an address not on the tester list: «Påmeldingen er bare for inviterte testere. Bruk e-postadressen invitasjonen ble sendt til, eller ta kontakt med teamet.» on the email field, focus there. It never says whether the address has a user (FR-50, #125). |
| Confirm before continuing | 08, 17 | If a crisis trigger is true, the crisis check shows on the hub and in the bank, and the CTA asks first (FR-49). Month 59: «Krise i desember hvis du fortsetter nå … Desember er siste sjanse før slutten.» Month 60: «Spillet slutter med gjeld hvis du fortsetter nå», and «Fortsett likevel» leads to the loss ending. |
| Months 59–60 | 17 | The consumer loan is locked with the reason (rule 6). In month 60 next month's previews are empty (FR-49). |
| After the ending | 25 | The ending is read-only until a new life starts (FR-43). |
| Offline | Any | The screen stays readable, options and next month are locked (`aria-disabled`, described by the bar), and a bar says «Ingen nett. Du kan se, men ikke velge, før du er på nett igjen.» (FR-8). Announced once through the page's live region. Coming back online is announced once too: «Du er på nett igjen.» (decided 2026-12-06, Story 2.8). |
| Logged out elsewhere | Any | After «Logg ut overalt», a password change or a reset elsewhere, the next action shows Log in with «Du ble logget ut. Logg inn igjen for å spille videre.» The game is unchanged (FR-5). |
| Quiet month | 08 | The heading is "Denne måneden", the chips show wage, spending and interest, and «Hva gikk pengene til?» opens the month summary. No event text. Until wage and spending exist (Epics 3 and 6), «Denne måneden» shows one sentence from texts instead of chips, such as «En rolig måned. Ingenting nytt skjedde.», since chips of 0 kr would read as a real wage and spending; after a month's event is chosen, the sentence says something happened instead, such as «Det skjedde noe denne måneden, og du tok et valg.» (Story 2.6). In month 1, which never draws an event, the sentence names the pengegave instead, «Du fikk pengegaven og tok ditt første valg.» (2026-12-07, #257). In month 60 the sentence says continuing ends this life, «Siste måned. Når du fortsetter, er livet ferdig.» (FR-49). (2026-12-07, Story 3.1) The interest chip comes first: it shows under the sentence, which stays until wage and spending exist (Epic 6). It shows when the month opened with savings above 0, also as «+0 kr rente» when the interest rounds to 0 kr, and not at all with savings at 0. The CTA reads «Fortsett til <next month>», and «Se hvordan det gikk» in month 60. (2026-12-10, Story 6.3, #276) Built with the wage and spending chips: the chips come in the order wage («+5 911 kr lønn»), spending («−4 433 kr brukt»), interest, each only in a month that had it, and a month with a wage or spending chip shows no sentence. The two stop-gap sentences (the quiet one and the event one) are gone; a month with only an interest chip, or none, says «Ingen lønn denne måneden.» (review of Story 6.3: a month with only interest would otherwise say nothing about the missing wage). Month 1 and month 60 keep their sentences, above the chips. |
| Life completed, before the ending exists | 08 | Superseded by Story 4.4 (2026-12-10): month 60's «Se hvordan det gikk» leads to the ending (25), a full-screen gate, and a login after it lands there. The hub's completed text («Livet ditt er ferdig. Slutten kommer snart.») shows only if a completed view has no ending. |
| «Spill på nytt» before play-again exists | 25 | Superseded by Story 4.6 (2026-12-10): «Spill på nytt» is a live primary button. It shows the life-goal screen (05) with focus on its h1 and sends nothing; confirming a goal starts the new life, which replaces the completed one. (Story 4.4 had it locked with «Du kan starte et nytt liv snart.» until the server could replace a finished life.) |
| New life from the menu | 26 | (2026-12-10, Story 4.6) The row reads «Start et nytt liv» with the `past` icon, after «Dette lagrer vi» (mockup wording). It shows on an active life past setup and on a completed or ended one, and is hidden with no life and during the setup steps (FR-43). On an active life it opens the confirm sheet «Starte et nytt liv?» with «Livet du har nå, slettes og kan ikke hentes tilbake.», the danger button «Start på nytt», then «Avbryt»; while it saves the sheet can't close and the button reads «Lagrer …», and once it is saved the player lands on the start screens on /hjem. A refusal keeps the sheet open with the client's line. On a completed or ended life the row goes straight to the start screens, with no sheet. Locked offline on an active life (described by «Ingen nett. …» under the rows; on a completed or ended life it sends nothing, so it works offline) and while a game action or a menu request is out («Venter på svar …»). (2026-12-10, review after merge) A lost or dropped request (the game moved on, e.g. on another device) also keeps the sheet open with the client's line; when the life stops being active past setup the sheet closes and doesn't open by itself again, and a failed request's line shows under the rows instead. |
| Automatic transfer | 08 | The month summary has a line «Flyttet fra sparekontoen» with the amount and «Brukskontoen hadde ikke nok» (FR-45). (2026-12-10, Story 3.4) Built as one row with the month's sum of automatic transfers (see Month summary); in the bank each one is its own move, «Flyttet fra sparekontoen», listed right before the payment it covers, and its «Hvorfor?» names the rule. |
| Unread | 08, tabs, 10 | A coral dot with an ink ring on the sticker, a count badge on the Mobil tab/rail, bold rows in the inbox. "1 ny" / "2 nye". |
| Something new in an area | Tabs/rail | A bare coral dot with an ink ring on Plan (free evenings left) and Jobb (an unanswered offer). Screen-reader text: ", noe nytt". |
| Wellbeing status | 08, 25 | The words, with the band rule in Component Patterns → Wellbeing tile. Score: «Det går bra» / «Helt ok» / «Tungt nå» (on the ending in past tense: «Det gikk bra» / «Helt ok» / «Tungt»). Fritid and Sosialt: «bra» / «ok» / «lite». Stress: «lavt» / «middels» / «høyt». Example at the default trivselsmål of 50: 60 and up is good, 50–59 ok, under 50 bad; stress up to 40 good. |
| Offer open | 16 | The two ask buttons stay focusable but locked (`aria-disabled`), described by «Svar på tilbudet først.» |
| Hours request sent | 16 | The two buttons give way to «Du har spurt om flere timer. Line svarer i desember.» |
| Email check | 02 | After a valid form: «Sjekk at e-posten er riktig», the address, «Lag bruker» / «Endre e-post». Going back keeps what was typed. |
| Password too short | 02 | «Passordet må ha minst 8 tegn.», shown with the other errors at once; focus on the first. |
| Email in use | 02 | After «Lag bruker», the form comes back with the email field marked: «Det finnes allerede en bruker med denne e-posten. Logg inn eller lag nytt passord.» with both as links; focus on the field (FR-1). |
| Email invalid | 02 | A red border, «Skriv en hel e-postadresse, som navn@eksempel.no.», focus on the field, `aria-invalid`. |
| No free evening | 15, 11 | Add buttons and «Legg i planen» are locked and described by «Alle de frie kveldene er fylt opp.» Remove an activity first. |
| Activity dropped | 23 or the next month's hub | A planned activity the engine drops when the month closes (no money, no longer eligible) gets a note card on the next month's opening: «Konserten med Emma ble ikke noe av. Du hadde ikke nok penger da november var over.» It is part of the summary, not an alert (FR-53, NFR-7). |
| Can't afford | 12, 15 | Activities are paid from the current account, then savings (FR-45), so "Mangler … kr" appears only when both are short. It shows the missing amount and stays unselectable (FR-53). |
| Offer answered | 16 | The card keeps the question and shows «Du sa ja.» / «Du sa nei takk.» An offer left unanswered lapses at the end of the month and shows as expired (FR-47, FR-54). |
| Extra shifts ended | 16 | The button is locked, reading «Avsluttet», and keeps focus. The job row says «Slutter etter november». |
| No job | 16, 15 | The job view shows the open job offers or when the next one opens (FR-56). The plan's Jobb filter says «Du har ingen jobb ennå.» (2026-12-10, Story 6.3) Built: /jobb says «Du har ingen jobb.», then the open offers under «Ledige jobber», each with its terms, start, what it replaces, the preview (kroner left after spending each month, next month's free evenings, and the warning under 50 free time) and «Ta jobben»; with none open, the engine's «Deltidsjobb kan du ta fra mars.». A job offer's thread in /mobil shows the same offer under the message, or «Tilbudet er ikke åpent nå.», or «Du har tatt denne jobben.». (2026-12-10, Story 6.4) In June of 16, 17 and 18 the summer job joins «Ledige jobber» with its July terms, a July preview (the summer pay left after spending, July's evenings with both jobs' hours) and, when July's job hours cut it, the cut on the warn tint; when they fill the 173 h cap, «Ta jobben» is locked with why (UX-DR31). M-022's thread shows the same offer, locked or open as it stands (quitting in June opens it; the message keeps its text), or «Du har tatt sommerjobben.» followed by the summer card's status (so July's cut or cancel note shows there too), or, for an earlier year's message or after the offer month, «Tilbudet er ikke åpent nå.». When the next job opens is said beside the summer offer too. |
| Locked by age | 17, 19 | Post-it or lock row with the age. The year end teaser names the next unlock. |
| Nickname invalid | 02, 26 | Under 2 characters → «Kallenavnet må ha minst 2 tegn.» Other characters than letters, digits, spaces and hyphens → «Bruk bare bokstaver, tall, mellomrom og bindestrek.» A red border, focus to the field, `aria-invalid`, the message linked. The same in the menu's sheet. |
| Amount missing or not whole kroner | 17 and amount sheets | Checked before sending: «Skriv et beløp.» when empty, «Skriv beløpet i hele kroner, uten øre.» for anything that isn't a whole number, and «Beløpet er for stort.» for a number too large to send exactly (above `Number.MAX_SAFE_INTEGER`; 2026-12-08, Story 3.1 review). A red border, focus on the field, `aria-invalid`, the message linked. Nothing is sent (NFR-7). |
| Amount refused | 17 and amount sheets | On the server's NFR-7 amount refusal, the field keeps what was typed and gets the same marking. Zero or below: «Skriv et beløp over 0 kr.» Outside the range: «Velg et beløp fra 1 kr til 12 300 kr.», with `min` and `max` from the view. Not in steps (the loan, and the card's fixed amount in 100 kr steps under FR-26): «Velg et beløp i steg på 1 000 kr.», with `step` from the view. The game is unchanged, and the view that comes with the refusal updates the hint (NFR-7). (2026-12-08, Story 3.1 review) When that view's `max` for the direction differs from the one shown, another device moved the money: the field shows the new range and its error, and the chrome line beside it says «Spillet ble oppdatert på en annen enhet.». A refusal that lands after the player left the screen with the field is a chrome notice instead, «Pengene ble ikke flyttet.» followed by the server's message, and the next visit opens an unmarked field. |
| No amount possible | 17 and amount sheets | When the view gives the action a locked reason (from Story 3.2; before that, when `max` is below `min`), no field opens. The action stays visible but locked, as Locked controls says, with the reason as its description: «Du har ingen penger å flytte herfra.» (the source is empty), «Du har ingen penger å sette inn.» (a BSU deposit from an empty current account), «Årets BSU-tak er brukt opp.» (FR-22, NFR-7), «BSU-en er avsluttet.» (after the withdrawal), «Du skylder ingenting på kortet.» (no card balance for an extra payment). The next view unlocks it when an amount becomes possible. (2026-12-08, Story 3.1 review) Until the start's setup is done, every transfer direction is locked with «Du kan flytte penger når oppstarten er ferdig.», as the engine refuses it then. |
| Password wrong | 26 | Change password and delete user: «Feil passord.» on the current-password field, focus there (FR-4, FR-44). |
| User deleted | 26 → 01 | After a confirmed deletion the app goes to the first screen and the live region says «Brukeren er slettet.» (polite), so a screen-reader user hears that it worked (FR-44; added in the Story 1.7 review). |
| Password changed | 26 | The sheet closes, the player stays on `/meny`, and the live region says «Passordet er endret.» (polite). Every other device is logged out (Logged out elsewhere). If the answer is lost, the sheet keeps the fields and shows only the transport message. A change that went through has replaced this device's session, so a retry shows Log in with «Du ble logget ut. …», and the new password works there (FR-4; added in the Story 1.10 review). |
| Menu waiting | 26 | While a logout, the deletion, a password or nickname change is out, the locked rows and the open sheet's locked submit are described by a meta line «Venter på svar …», one under the menu's rows and one under the sheet's buttons, shown only while the request is out. Before the page's game check has answered, the «Kallenavn» row reads «Henter kallenavnet …» the same way; if that check fails (no connection, aborted, or a refusal other than 401), the row stays locked and the line reads «Fikk ikke hentet kallenavnet. Last inn siden på nytt.» «Venter på svar …» wins while a request is out. Not announced: focus reads it (Locked controls; added 2026-12-03, #210, because the menu's rows were locked with no stated reason). |
| Crisis | 21 | Up to three steps, each with a way out, never a dead end. |
| Ending | 25 | Real win, hollow win, goal not reached (never framed as failure), loss. |

## Interaction Primitives

- Tap or select to act. Everything works with a keyboard (NFR-2).
- No dragging anywhere. The plan is tap-to-place (WCAG 2.2, 2.5.7).
- No timers, countdowns or real-time waiting, and nothing on screen disappears by itself. When minigames come in V2, they have no timing or gestures (FR-51).
- No chance-based rewards. Random draws are stated as a fact.
- Targets are at least 24 × 24 CSS px, and 44 × 44 for options, round buttons and tabs.
- Motion: one authored moment (chips pop in on the result, the sheet slides up) and stickers straighten on hover. All motion is off under reduced motion.
- No core function depends on hover.

## Accessibility Floor

Behavioral. Contrast is measured in `DESIGN.md` → Colors.

- WCAG 2.2 AA on every surface (NFR-2).
- Every picture also exists as text: the mirror scene (state and mood), stickers, post-its, the year chart (labels per month plus the table) and wellbeing parts, including their status word (the coloured dot is hidden from screen readers).
- Nothing by colour alone: amounts have a sign and a word, wellbeing status has a word (green and red are close for some colour-blind players), timeline states differ by shape, outcome icons differ by glyph, locked has a lock icon and text.
- **Scene structure:** only the artwork is an image; every link sits outside it (see Component Patterns → Scene).
- **Focus moves:**

  | After | Focus goes to |
  |---|---|
  | A route change | The screen's `h1`. On desktop pane routes, the pane's `h1`. Hjem has a visually hidden `h1` («Hjem, november»). |
  | Removing an activity | That evening's «Legg til», or the list's heading from 1100 px |
  | Placing an activity | The filled evening row |
  | Answering an offer | The answer («Du sa ja.») |
  | Asking for hours | The confirmation line |
  | Saving a choice | Stays on the chosen option |
  | Selling in the bank | The section heading |
  | Closing a sheet whose opener is gone | The nearest stable heading |
  | «Prøv igjen» going away while focused, with no screen change (the offline bar gone, or the chrome line's button replaced by its message) | The screen's `h1` (added 2026-12-06, #259: focus fell to the page body) |
  | Closing the toast | «Denne måneden» |
  | «Skjønner» on a disclosure | The (i) beside the heading |
  | Paying what is overdue on the card | The crisis check row |
  | The card switch, the payment radios, the stepper, Året's arrows | Stay on the control |

  Nothing re-renders the control that has focus without restoring it.
- **Focus not obscured (2.4.11):** below 768 px the page scrolls focused content clear of the fixed CTA and tab bar (scroll padding of at least 150 px at the bottom); in the desktop pane, clear of the sticky app bar. Check by tabbing through every surface at 320 × 640.
- **Locked controls:** `aria-disabled="true"`, still focusable, with `aria-describedby` pointing at the reason. Never a bare `disabled` on something the player might try.
- **Live region:** one polite region exists from page load; status text is sent there, never injected together with a new region.
- **Document title:** «<screen> · LifeMode» on every route.
- **Account fields:** `autocomplete` email/username, current-password/new-password and nickname.
- Status changes (an activity placed or removed, an offer answered, the spending changed) are announced through the live region.
- Badges include screen-reader text ("Mobil, 2 nye").
- Login works with password managers and paste. Email is typed once and shown back for checking before the user is created (FR-1, WCAG 3.3.7, #50).
- At 320 px the hub keeps the timeline, the scene stickers, this month and the CTA. Timeline labels drop to 11 px, and the scene shrinks; the stickers don't.
- Coral dots that carry meaning have an ink ring (coral alone is 2.5:1).

## Responsive & Platform

| Width | Behaviour |
|---|---|
| 320–767 | One column, a tab bar, a fixed CTA above the tab bar. The scene fills the width at 362:470. Phone, bank and job are full screens in the shared design with a round back button. "Legg til" opens a sheet. |
| 768–1099 | A rail plus one column. The scene is capped at 480 px tall, with the mirror centred on a wide wall. The CTA is sticky at the end. The plan is one column, and "Legg til" opens a sheet. |
| ≥ 1100 | Rail, centre and the phone pane in a device frame (real-app look: an app bar, a cobalt back link, flat rows). The mirror stands centred on a wide wall with the stickers to the right. The plan shows two columns with the add list always visible, and empty evenings have no button. Area routes open in the pane while the centre shows Hjem. (2026-12-08, Story 5.1) Until then the pane holds the inbox on Hjem and Penger with no toast, a row opens the thread in the centre column, and `/mobil` and `/mobil/[id]` take the centre with no pane. |

Version one has light mode only. Dark mode would need a night scene.

## Inspiration & Anti-patterns

- **Lifted from Rommet (round 1, c6):** the room as the hub, held change on objects, and an event as a scene.
- **Lifted from Månedsfeed (round 1, c1):** a realistic phone inbox, message threads and bank view.
- **Lifted from Ringer (round 2):** the tab bar, rail and pane layout; stickers with counts; the result flow.
- **Lifted from Speilet (saegg1205):** the mirror selfie, stickers on the frame, handwriting on glass, yellow = locked.
- **Lifted from Riso-zine / Pixel-RPG (round 1):** a month bar across the top, with a detailed year view behind it.
- **Rejected:** a photo garland as the year (hard to read); "måned X av 60" (meaningless to the player); "Ekko", "plass", "forbruksnivå", "Åpnet/Stengt" (jargon); a phone frame on a phone (mobile).

## Key Flows

The protagonist is Markus, from the PRD. In the prototype his nickname is "Mak".

### Flow 1 — First session (Markus, 15, on the bus, slightly irritated) · UJ-1

1. 01: he taps «Lag bruker».
2. 02: email once (shown back for checking), password, and «Hva skal vi kalle deg?» → «Mak». Emma's preview bubble updates as he types.
3. 05–06: picks «Spare til noe stort» and a hoodie colour; the mirror figure changes colour.
4. 07: gets 18 500 kr, spends most of it, and puts 5 000 kr on the savings account (UJ-3). It reads «Lagrer …» until the server confirms.
5. **Climax:** 13 shows the money with a sign and a word, wellbeing revealed, and the mirror reflecting his mood, because of his own choice.
6. 08: months pass. Line at Butikken messages him (09–11), and he takes the job she offers (16).
7. 23: December opens with the year's money and a teaser for what opens next. He taps «Ferdig for nå».

Edge: the bus arrives mid-choice → the confirmed choice is kept (FR-6). The email is already in use → the form says so and links to Log in.

### Flow 2 — Back on a school PC (Markus, 15, four days later, bored in class) · UJ-2

1. 03: he logs in with email and password and leaves «Forbli innlogget» unticked.
2. 24: «Hei igjen, Mak. Alt er som da du gikk.» The recap shows the month, the current account, new messages and the plan.
3. **Climax:** the teaser names the licence and its price next to what he has. He sees how far it is.
4. 08: he continues in the same month.

Edge: he forgot the password → 04, same answer whether or not the email exists. He logs in on his phone later → the progress is there (FR-8). He forgets to log out → «Logg ut på alle enheter» (26).

### Flow 3 — November with extra shifts (Markus, 17, evening) · UJ-6

1. 08: November opens. The timeline marks November, «Denne måneden» shows +8 457 kr lønn, −6 593 kr brukt, +56 kr rente. The sticker says «2 nye».
2. 10–11: Emma invites him to a concert. He taps «Legg i planen», and it lands on Kveld 2.
3. 15: «3 frie kvelder · 2 planlagt». The note says: «Du sa ja til ekstravakter i september. Derfor har du 3 frie kvelder i stedet for 4.» He adds «Hvilekveld» to Kveld 3.
4. 16: «I desember får du 4 frie kvelder i stedet for 3, og 604 kr mindre. Ekstravaktene slutter uansett etter desember.» He keeps them.
5. **Climax:** he sees time and money traded in one sentence, and chooses.
6. 08: «Fortsett til desember» → 23 December opens.

Edge: he can't afford the concert → it shows the missing amount and can't be placed. He spends the money before continuing → the concert is dropped, and December opens with a note. He switches to the PC → it reloads before he can continue (FR-49). He does nothing → the invitation runs out at the end of the month.

### Flow 4 — Interest grew (Markus, 15, June of the first year) · UJ-3

1. 10: Banken: «Sparepengene dine har tjent over 50 kr i rente.» It comes in June, the first month the interest so far passes 50 kr (FR-55).
2. 17: he taps «Hvorfor?» on the interest line.
3. **Climax:** it links the interest to his own choice: «I januar valgte du «Sett alt på sparekontoen».», with that choice's share of the interest beside it as the engine's amount, «+12 kr», never inside the text (AD-13). A choice from an earlier year also names its year («januar 2026»), and gift money no choice moved (what was left after a purchase) shows as «Pengegaven». The interest sheet shows 5 048 kr × 2,87 % ÷ 12 ≈ 12 kr this month (12,07 kr, rounded). (The figures follow rule 2 from Flow 1's deposit; the engine computes the real ones, and the month text comes from its formatter, AD-13. Line updated in Story 9.1, 2026-12-09.)
4. The sheet points on: «Vil du ha mer? Spar mer, eller tjen mer med flere timer eller sommerjobb.»
5. 19: on Året, the blue interest strip shows it month by month.

Edge: he has nothing in savings → the hub shows no interest chip, and no bank message comes.

### Flow 5 — The phone breaks (Markus, 16, October event) · FR-13, FR-34, FR-38

1. October opens with an event, before the hub. 12: the mirror dims, the phone in his hand is cracked, «Mobilen gikk i bakken» is written on the glass, and the facts show what he has.
2. He picks «Reparer skjermen −2 500 kr». It reads «Lagrer …».
3. 13: the phone in the mirror is whole again.
4. **Climax:** «Hvorfor?» splits the 2 500 kr: 2 364 kr from the current account, and the rest from the savings he built up. The outcome list shows «Mobilen er hel igjen.» and «Sparemålet Billappen: 79,8 % → 72,1 %».
5. «Fortsett» → October's hub.

Edge: he can't afford any paid option → the free one («Lev med sprekkene 0 kr») is always there (FR-45). He goes offline mid-choice → «Prøver fortsatt …», and the choice is applied once.

### Flow 6 — Asking for more hours (Markus, 18, paying down a card) · UJ-4

1. 20: card warning in kroner, no scolding: 10 000 kr, 22,6 % a year, and 51 months if he pays only «det minste».
2. He picks «Skru av kortet».
3. 17: he moves from «Mye» down to «Vanlig» under «Hvor mye bruker du i måneden?». It shows that the change applies from next month.
4. 16: he taps «Spør om flere timer». Nothing changes yet.
5. 17: under «Kan kjøpes eller selges» he sees what the moped is worth now. It wouldn't cover the debt, so he keeps it.
6. 10–11, the next month: Line answers with 2 hours more a week. The offer says what it leaves after spending and how many free evenings he gets. He says Ja takk, and it applies from the month after.
7. 08: the wellbeing tile moves as his free time drops.
8. **Climax:** he realises he must work more and spend less for the next six months, and sees it cost him evenings with friends.
9. Six months later the card is paid.

Edge: missing the minimum twice starts a crisis month (21). «Spør mamma om hjelp» covers 500 of 700 kr, and the next choice is «Del opp hele kortgjelden» or selling the moped, which then leaves the mirror.

### Flow 7 — Turning 20 (Markus) · UJ-5

1. 25: «Du klarte målet.» The mirror shows his room as it ended up, with the three facts and the three choices that mattered. He opens «Konserter og arrangementer»: «Hadde du droppet dem, ville du hatt 10 210 kr mer da du fylte 20. De ga deg også mer sosialt liv.» (FR-39)
2. **Climax:** he understands which choices shaped the ending.
3. «Spill på nytt» → 05: a new goal and a new pengegave (FR-43).

Edge: hollow win (goal reached, average under 50), goal not reached (never framed as failure) and loss (a trigger still true after month 60) each have their own heading and sentence.

## Coverage

- **Not UX surfaces:** FR-12, FR-17, FR-20, FR-21, FR-24, FR-46, FR-50 and FR-58 are engine, content or test rules. They reach the player through the surfaces above.
- **V2:** 22 Driving minigame (#51). The MVP has no minigame, and the licences are a payment only. When it comes, it follows the event layout: one traffic situation, two to four answers, no timing, and the result on 13.
- **FR-28 and FR-30 (licences):** bought as open options in the bank; the gift arrives as a message. Both change the licence layer.
- **FR-35 (what a choice opened or closed):** left out of the MVP by the team on 2026-11-23 (#115), under its «If left out» clause. Flags still drive follow-ups, unlocks and the room; the outcome list shows what changed.
- **FR-27 (family help):** appears as an option in events and crises, never as advice on its own.
- **FR-24 vs the phone event:** the broken phone in Flow 5 is a story event (FR-17). An FR-24 unexpected expense arrives as a deduction with a «Hvorfor?» system cause, not as an event. (2026-12-10, Story 3.5) Built so: the expense «Mobilskjermen knuste» (U-001) is a deduction in the month summary and the bank, and the broken-phone event stays a separate event.

## Open Questions

- **Decided 2026-11-23:** the wellbeing bands as built (#111), unread marks as built (#112), one-off shift pay with next month's wage (#114), and FR-35 left out (#115).
- **Done in the PRD and architecture on 2026-11-23:** the PRD texts for #111, #114 and #115 (FR-33, FR-47, FR-35), and the start year, monthly totals and wellbeing band in the player view (#116, AD-13). The driving minigame is V2 (#51), so surface 22 isn't built in the MVP.
- **For the rule set (doesn't change the screens):** D12, D25 and D26 still say the player sets hours, «forbruksnivå» and «plasser» (#117). The prototype shows the proposed wording on «Om tallene» and in the first-plan disclosure.
- **Player information:** the contents are PRD NFR-3's list (#125), with the processors from the architecture (AD-14). The group writes the final text, and the 12-month deletion is named only if that job is built (NFR-3).
- **Decided 2026-11-29 (#125):** surface 29 «Nytt passord» and the playtest copy on 02, 04 and 29. Surface 29 isn't mocked; it follows the account surfaces' layout.
- **Added 2026-11-30 (#151):** the amount entry for money actions (UX-DR44) under Component Patterns, with its states under State Patterns. It isn't mocked; it uses the account forms' field and DESIGN's stepper. A check the same day added the card's 100 kr steps to Amount refused and the state No amount possible, for when `max` is below `min`.
- **Unverified:** whether the stickers on the mirror read well at 320 px; test with players.
