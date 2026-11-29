---
title: LifeMode activity catalogue v1
related: addendum.md
created: 2026-11-29
updated: 2026-11-29
---

# Activity catalogue v1 (OQ-17, #57)

This is the starting catalogue for the month plan (PRD FR-52, FR-53). It replaces the proposal in `research/prices-oq3-oq17-2026-11-12/activities-spending.md`, which stays as history. Claude chose the activities, prices and effects on 2026-11-29 at the team's request, and the team approves them in PR review.

Every row fits the activity schema in the PRD addendum ("Activity schema (FR-53)"). Each activity has version 1 and the mechanism "everyday spending and free time". Prices are in whole NOK for one person on one occasion, VAT included. "Seen" is the date the source was read. The stress and social effects are starting values for tuning (PRD OQ-8). They stay inside the ±10 limit, and rule 12 caps a month's activities together at ±15 on each part.

## Kinds

FR-42 and the money view group activities by kind. These are the kinds for `lists.yaml`, with the group name the player sees.

| Kind | Group name | Activities |
|---|---|---|
| `friends` | «Tid med venner» | Home evenings, café, pizza, burger, bowling, escape room, birthday, gaming |
| `sport` | «Trening og sport» | Outdoor training, swimming, gym, football training, football match |
| `rest` | «Hvile» | Rest at home |
| `culture` | «Kino og kultur» | Cinema |
| `concerts` | «Konserter og arrangementer» | Club concert, arena concert, festivals |
| `trips` | «Turer» | Cabin trip, car trip |
| `shopping` | «Shopping» | Shopping trip |

## Basic activities (always available)

Seven basic activities, three of them free. The free ones need no flags and cover ages 15y0m-19y11m, so a player with NOK 0 can always plan (FR-53).

| id | Name («») | Kind | Ages | Flags | Cost (NOK) | Card | Stress | Social | Source (seen) | Confidence |
|---|---|---|---|---|---|---|---|---|---|---|
| `a-venner-hjemme` | «Kveld med venner hjemme» | friends | 15y0m-19y11m | none | 0 | no | 0 | +4 | Free | — |
| `a-tur-ute` | «Tur eller trening ute» | sport | 15y0m-19y11m | none | 0 | no | −3 | +1 | Free | — |
| `a-slappe-av` | «Slappe av hjemme» | rest | 15y0m-19y11m | none | 0 | no | −5 | 0 | Free | — |
| `a-svommehall` | «Svømmehallen» | sport | 15y0m-17y11m | none | 40 | yes | −3 | +2 | Oslo kommune, «Billettpriser for badene»: barn og ungdom 3-17 år, enkeltbillett NOK 40 (adults 18-66: NOK 175). The page gives no date (seen 2026-11-29) | High |
| `a-kafe` | «Kafé med en venn» | friends | 15y0m-19y11m | none | 129 | yes | −1 | +4 | Espresso House Linderud on foodora: large caffè latte from NOK 76 and a kanelbolle NOK 53, 76 + 53 = 129. Read through a search excerpt, because foodora blocks automated reads (seen 2026-11-29). A 2024 price guide (menypriser.com) gives 69 + 39, so prices have risen | Medium-low |
| `a-treningssenter` | «Treningssenter, én måned» | sport | 15y0m-19y11m | none | 349 | yes | −4 | +1 | Fresh Fitness, «Spørsmål og svar om medlemskap»: Flex from NOK 349 a month, minimum age 15. The joining fee (NOK 299) isn't charged, and the listed price assumes a binding period (seen 2026-11-29) | Medium |
| `a-fotballtrening` | «Fotballtrening i idrettslaget» | sport | 15y0m-19y11m | none | 142 | yes | −3 | +3 | Sunde IL, «Økonomisk modell 2025»: seniors NOK 1,700 a year (membership and training fee), 1,700 / 12 = 142. NIF 2024: most clubs charge a 15-year-old under NOK 3,000 a year (research `prices-oq3-oq17-2026-11-12`, seen 2026-11-12) | Medium |

## Invitation activities (only with an invitation message)

Fifteen invitation activities. Each needs at least one invitation message (message schema), sent by the friend named in the last column (see "Named friends" below). An invitation repeats at most once per in-game year (FR-55).

| id | Name («») | Kind | Ages | Flags | Cost (NOK) | Card | Stress | Social | Source (seen) | Confidence | Sender |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `a-kino` | «Kino» | culture | 15y0m-19y11m | none | 143 | yes | −2 | +4 | Film & Kino, «Årbok 2025»: average cinema ticket NOK 142.7 in 2025 (NOK 135.8 in 2024), VAT included (seen 2026-11-29) | High | Ida |
| `a-klubbkonsert` | «Klubbkonsert» | concerts | 18y0m-19y11m | none | 400 | yes | 0 | +8 | hvaskjerioslo.net, club concerts 29 Nov-5 Dec 2026: most tickets NOK 290-450 plus fee, for example John Dee NOK 355 and Parkteatret NOK 490 with the fee. Rockefeller, John Dee and Sentrum Scene have an 18 age limit unless the programme says otherwise (rockefeller.no, «Aldersgrense») (both seen 2026-11-29) | Medium | Emma |
| `a-arenakonsert` | «Konsert i en stor arena» | concerts | 15y0m-19y11m | none | 750 | yes | 0 | +8 | konserterinorge.no, Unity Arena price guide: standing NOK 500-800 plus NOK 50-150 in fees (updated 2026-10-30, seen 2026-11-12). Marstein in Oslo Spektrum, 20 Nov 2026: seated NOK 745 with the fee, all ages (konserterinorge.no, prices checked there 2026-08-14, seen 2026-11-29) | Medium-high | Emma |
| `a-festival-dag` | «Festival, dagspass» | concerts | 15y0m-19y11m | none | 1,500 | yes | 0 | +9 | Øya 2026 day tickets NOK 1,464-1,599 (norskekalendere.no); Tons of Rock 2026 day tickets from NOK 1,499 (konserterinorge.no) (research `prices-oq3-oq17-2026-11-12`, seen 2026-11-12) | High | Emma |
| `a-festival-pass` | «Festivalpass, alle dagene» | concerts | 15y0m-19y11m | none | 3,584 | yes | −2 | +10 | Øya 2026 under-23 pass NOK 3,584; the ordinary pass is NOK 4,399 (norskekalendere.no, research `prices-oq3-oq17-2026-11-12`, seen 2026-11-12) | High | Emma |
| `a-bowling` | «Bowling» | friends | 15y0m-19y11m | none | 259 | yes | −1 | +5 | Lucky Bowl Veitvet, prices: «Lucky Deals», 2 games and popcorn or slush NOK 259, shoes always included (seen 2026-11-29) | High | Amir |
| `a-pizzakveld` | «Pizzakveld med venner» | friends | 15y0m-19y11m | none | 169 | yes | 0 | +5 | Peppes Pizza Ski on Wolt: «Duo Deal» (large pizza, dressing, 1.5 l soda) NOK 338, shared by two = 169 (seen 2026-11-12, and in a search excerpt 2026-11-29). Cross-check: Pizzabakeren's menu, 40 cm pizzas NOK 189-289 (seen 2026-11-29) | Medium | Amir |
| `a-burger` | «Burger med venner» | friends | 15y0m-19y11m | none | 172 | yes | 0 | +4 | McDonald's Parkveien, Oslo, on Wolt: Big Mac large menu NOK 172; NOK 164-177 in other cities. Read through a search excerpt, and delivery prices can be higher than in the restaurant (seen 2026-11-29) | Medium-low | Amir |
| `a-fotballkamp` | «Fotballkamp i Eliteserien» | sport | 16y0m-19y11m | none | 200 | yes | −1 | +5 | Sandefjord Fotball, ticketco, Sandefjord-Vålerenga 2026: student and youth 16-25 NOK 200, adults NOK 250, children 6-15 NOK 70 (research `prices-oq3-oq17-2026-11-12`, seen 2026-11-12) | Medium-high | Jonas |
| `a-escape-room` | «Escape room» | friends | 15y0m-19y11m | none | 395 | yes | 0 | +6 | Escape Hunt Trondheim, FAQ: NOK 395 a person for 4 players (NOK 495 for 2, 375 for 5). Under 15 needs an adult (seen 2026-11-29) | Medium | Jonas |
| `a-hyttetur` | «Hyttetur med venner» | trips | 15y0m-19y11m | none | 445 | yes | −5 | +8 | DNT Oslo og Omegn, «Priser 2026, betjente hytter»: dormitory NOK 445 a night for members, and members aged 13-25 pay half for lodging, so two nights = 2 × 222.50 = 445. Membership, food and travel aren't included (seen 2026-11-29) | Medium | Ida |
| `a-shopping` | «Shoppingtur med venner» | shopping | 15y0m-19y11m | none | 510 | yes | 0 | +3 | SIFO referansebudsjett 2026 (SIFO-rapport 9-2026): clothes and shoes NOK 1,010-1,030 a month for ages 14-17. Half a month's clothes budget = 510. The "half" is a game-design choice (research `prices-oq3-oq17-2026-11-12`, seen 2026-11-12) | Medium-low | Ida |
| `a-bursdag` | «Bursdag hos en venn» | friends | 15y0m-19y11m | none | 0 | no | 0 | +6 | Free. The text says the player brings a gift they made, so no gift price is needed | — | Ida |
| `a-gamingkveld` | «Gamingkveld hos en venn» | friends | 15y0m-19y11m | none | 0 | no | −2 | +4 | Free. Assumes the friend owns the console, as SIFO puts consoles under household costs | — | Jonas |
| `a-biltur` | «Biltur med venner» | trips | 18y0m-19y11m | requires `borrows_car` | 0 | no | −2 | +6 | Free here. The fuel is the monthly cost of borrowing the parents' car (Rule Set v1 parameters, PRD FR-30) | — | Emma |

## Checks against the PRD

- **FR-53, at least 5 basic activities with two free:** 7 basic, 3 free, with no flags and ages 15y0m-19y11m.
- **12-20 invitation activities:** 15.
- **Invitation supply (FR-58 report: at most 2 months a year with no eligible invitation):** 12 invitation activities are eligible at 15, 13 at 16-17, 14 at 18-19, and 15 with the car. About 12 invitations are drawn a year (0-2 a month), and each activity can come once a year, so supply meets demand at every age. It's tightest at 15, so the content check's invitation report is the real test.
- **Prices:** every price above NOK 0 has a citation and a date. The highest is NOK 3,584, the lowest paid NOK 40.
- **Effects:** all inside ±10. Two of the strongest invitations together, such as a concert and the cabin trip, reach the ±15 cap on social life. The basic activities don't: an evening with friends and a rest night give −5 stress and +4 social, so the third and fourth slots still add something (OQ-8 "What a slot is worth"). No pair reaches the cap on stress.
- **Cheapest paid basic activity, used by the second reference run (FR-9b):** «Svømmehallen» (NOK 40) at 15-17 and «Kafé med en venn» (NOK 129) at 18-19. The margins this gives are in the PRD addendum under "Content and figure decisions".
- **NFR-8:** no alcohol or tobacco. The club concerts have an 18 age limit because the clubs serve alcohol, and their texts mustn't mention it.
- **Card:** every paid activity can go on the card (FR-26, FR-45). The free ones have nothing to pay.

## What changed from the 2026-11-12 proposal, and why

| Change | Why |
|---|---|
| Dropped laser tag, local LAN and The Gathering | No first-hand price was found (Megazone books only on its own site; The Gathering's price came from a resale ad) |
| Dropped Tusenfryd and the ski day pass | The activity and message schemas have no month field, so a seasonal activity could be invited in the wrong season. Every activity here works all year; festival tickets are sold months ahead |
| Restaurant evening replaced by «Burger med venner» | The restaurant price was an estimate. A burger menu has a published chain price |
| Birthday party made free | No source gives a gift price for teenagers. A homemade gift keeps it honest and adds a free invitation |
| Concert split into a club concert (18+) and an arena concert (all ages) | The Oslo clubs have an 18 age limit, so a 17-year-old can't go to one |
| Café raised from NOK 100 to NOK 129 | A large latte and a bun now cost 76 + 53 |
| Swimming and football training added as basic activities | Both have published prices, and the swimming pool's youth price keeps a cheap paid activity open at 15-17 |
| Sports club priced per month at the senior rate (NOK 142) | One price for every age; 15-16-year-olds would pay a little less |

## Decision: no «skolearbeid» activity

**Left out of the MVP.** School stays a fixed block in the month plan (FR-52), and no activity is about schoolwork.

Why:
- The MVP has no school results and no exam months, so studying couldn't lead to anything. An activity that only lowers stress would tell the player that studying is a way to relax, which the game can't back up.
- It would be a free, flag-free stress relief, which «Slappe av hjemme» already gives.
- Free time already counts school as 30 hours a week (rule 12), so the cost of school is in the game.

Revisit with the education step after the MVP (PRD §4.3), when school can have results.

## Decision: named friends recur (OQ-18)

**Yes, as decoration only.** A small fixed cast sends every friend message, and the same name is always the same friend, in every playthrough. There's no relationship state: nothing records who invited the player, whether they said yes, or how close they are.

| Friend | Sends invitations for | Sender colour |
|---|---|---|
| Emma | Concerts, festivals and the car trip | `sender-emma` |
| Jonas | Football, escape room and gaming | `sender-friend` |
| Amir | Bowling, pizza and burgers | `sender-friend` |
| Ida | Cinema, the cabin trip, shopping and birthdays | `sender-friend` |

Why:
- UX already treats Emma as a recurring friend, with her own sender colour (`DESIGN.md`) and in the journeys (`EXPERIENCE.md`), and PRD UJ-6 names her. A fixed cast keeps that consistent.
- Recurring names make the phone feel like the player's own life (PRD §1) at no build cost: the names are fixed text in `lists.yaml`, like the other senders.
- A relationship state would need storage, replay rules and tuning, which is V2 at the earliest.

**Rule for writers:** a message mustn't refer to an earlier message or choice («som sist», «du sa nei forrige gang»), because nothing records it. The four names are fictional and don't belong to anyone on the team.

## Worked examples that these prices change

Worked examples 25, 27 and 28 in `addendum.md` used placeholder prices (a NOK 450 concert and a NOK 200 evening with friends). They were recalculated there on 2026-11-29 with the catalogue's prices:

| Example | Placeholder | Catalogue | What changes |
|---|---|---|---|
| 25 (month 35, age 17) | Concert NOK 450, evening with friends NOK 200 | Arena concert NOK 750 (a club concert needs age 18), pizza evening NOK 169 | The month's activities cost NOK 919 instead of 650, so the current account ends at NOK 1,445 instead of 1,714. Savings-target progress after the activities is NOK 25,001 (76.9%) instead of 25,270 (77.8%), still past 75%. In variant b, the evening leaves NOK 195 instead of 164 |
| 27 (month 41, age 18) | Concert NOK 450 | Club concert NOK 400 | Case a's bill is NOK 400. Case b still doesn't fit (9,800 + 400 > 10,000). In case c the concert's interest share is 188 × 400 / 10,000 = 7.52, still NOK 8 |
| 28 (five concerts, months 35-51) | Five concerts at NOK 450: «2 335 kr» | An arena concert (NOK 750) at 17 in month 35, club concerts (NOK 400) from 18 in months 39-51 | The grown amounts become 800, 421, 417, 413 and 409, so the line is «2 460 kr» and the group's kroner effect −2,350. With five arena concerts it would be «3 920 kr» |

Example 26 is unchanged: its effects (concert 0/+8, friends 0/+5, rest −5/0, gaming with friends −2/+4) are the catalogue's effects for the arena concert, the pizza evening, «Slappe av hjemme» and «Gamingkveld hos en venn».

## Sources

All read on the date in the table rows. URLs:

- Oslo kommune, billettpriser for badene: https://www.oslo.kommune.no/natur-kultur-og-fritid/svommehaller-i-oslo/billettpriser-for-badene/
- Espresso House Linderud on foodora: https://www.foodora.no/restaurant/t7dj/espresso-house-linderud ; menypriser.com (2024): https://menypriser.com/espresso-house-meny-priser-norge/
- Fresh Fitness, membership FAQ: https://freshfitness.no/kundeservice/sporsmal-og-svar-om-medlemskap
- Sunde IL, Økonomisk modell 2025: https://spond.com/storage/upload/4A36CE84084D60BBCA1B21B5E657AECE/1749829096_DA3F4092/%C3%98konomisk_modell_2025.pdf
- NIF, Kostnader og kostnadsdrivere for barne- og ungdomsidretten 2024: https://idrettsforbundet.no/contentassets/1847de6c5fd4476999a1cbb1cac0321a/rapport-kostnader-og-kostnadsdrivere-for-barne--og-ungdomsidretten-2024.pdf
- Film & Kino, Årbok 2025: https://kino.no/wp-content/uploads/2023/01/Arbok-2025-II-Film-Kino.pdf
- Hva skjer i Oslo, konserter: https://www.hvaskjerioslo.net/konserter-festivaler
- Rockefeller, aldersgrense: https://www.rockefeller.no/en/aldersgrense
- Konserterinorge, Unity Arena prices: https://www.konserterinorge.no/byer/oslo/unity-arena/priser/ ; Marstein in Oslo Spektrum: https://www.konserterinorge.no/konserter/2026/marstein-oslo/
- Norske kalendere, Øyafestivalen 2026: https://www.norskekalendere.no/hva-skjer/oslo/oyafestivalen/ ; Konserterinorge, Tons of Rock tickets: https://www.konserterinorge.no/festivaler/tons-of-rock/billetter/
- Lucky Bowl Veitvet prices: https://www.luckybowl.no/veitvet/priser/
- Peppes Pizza Ski on Wolt: https://wolt.com/nb/nor/follo/restaurant/peppes-pizza-ski ; Pizzabakeren menu: https://www.pizzabakeren.no/_files/files/public/Meny.pdf
- McDonald's Parkveien on Wolt: https://wolt.com/en/nor/oslo/restaurant/mcdonalds-parkveien
- Sandefjord Fotball, SF-Vålerenga 2026: https://sandefjord.ticketco.events/no/nb/m/e/2026_sfvaalerenga_eliteserien
- Escape Hunt Trondheim, FAQ: https://escapehunt.com/no/trondheim/en/faqs/
- DNT Oslo og Omegn, priser 2026 betjente hytter: https://www.dnt.no/globalassets/foreninger/dnt-oslo-og-omegn/priser/2026_priser_betjente-hytter_gjester_no.pdf
- SIFO-rapport 9-2026, SIFOs referansebudsjett for forbruksutgifter 2026: https://hdl.handle.net/11250/5517284
