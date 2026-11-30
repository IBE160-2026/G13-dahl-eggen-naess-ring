# Moped repairs: tyre, brake pads and drive belt

Researched on 2026-11-30 for #43 (PRD OQ-3), and redone the same day with scooter-specific sources. Moped service is already sourced at NOK 2,900 (Rule Set v1, "Moped service"). This note gives amounts for the other moped repairs that FR-24 names. They are unexpected-expense kinds, drawn only while the player owns a moped.

"Seen" means the date the page was read. Prices are in NOK unless marked SEK.

## Summary

Each game amount is a Norwegian part price plus workshop labour, rounded to the nearest NOK 100.

| Repair (kind) | Game amount | Part (Norwegian, MC Butikken) | Labour (Swedish scooter workshop, Örebro MC Service) |
|---|---|---|---|
| «Nytt dekk på mopeden» | **NOK 1,700** | Scooter tyre NOK 899, the price of the two most common sizes, 120/70-12 and 130/70-12 | «Däckbyte Scooter Bak» 850 (rear tyre) |
| «Nye bremseklosser» | **NOK 800** | Scooter brake pads NOK 245, the median of the seven pad sets listed (NOK 199-299) | «Byte bromsbelägg skivbroms» 550 |
| «Ny drivreim» | **NOK 800** | Drive belt (variator belt) NOK 299, «Drivreim Fly/Boulevard», the only one listed | «Byte variatorrem» 550 |

Sums: 899 + 850 = 1,749; 245 + 550 = 795; 299 + 550 = 849.

All three are within the NOK 500-3,000 assumed for repair events on 2026-11-12 (`prices-oq3-oq17-2026-11-12/moped-car.md`), and each is below the NOK 2,900 service.

## Why the labour comes from a Swedish workshop

**We found no Norwegian source that gives labour prices for these jobs on a moped or scooter.** What we found in Norway:

- Moto Sapiens (`motosapiens.no/priser/`) has a full price list, but it is a motorcycle workshop, and the prices are for motorcycles: «gjelder de fleste motorsykkelmerkene/typene». It lists tyres at NOK 825 per wheel and brake pads at NOK 715 per caliper, and no drive belt.
- Fixa's price guide gives the same NOK 825 for tyres, but it is a general guide, not a workshop's price list, and it gives no brake-pad or belt prices.
- On the forum MCsiden, MC Service (Lørenskog) gives tyre-fitting prices, but in 2023 says «andre priser på scootere pga eksos anlegget» (other prices for scooters because of the exhaust) without giving them.
- Skjærviks Scooter og MC publishes no prices. Speedline's scooter workshop page refused automated reading.

The labour therefore comes from Örebro MC Service in Sweden, which publishes a moped price list with fixed prices for exactly these jobs on scooters. The parts are still Norwegian prices.

**From SEK to NOK.** Örebro MC Service charges SEK 1,100 an hour («Arbetskostnad Verkstad 1100 kr/tim»), and the Norwegian Moto Sapiens charges NOK 1,100 an hour. We take the working time from the Swedish job price (for example 550 / 1,100 = half an hour for brake pads) and price it at the Norwegian hourly rate. Because the two hourly rates are the same figure, the labour in NOK is the same figure as the Swedish price, so no exchange rate is used.

**The tyre is the rear tyre.** Örebro MC Service charges SEK 550 for the front and SEK 850 for the rear on a scooter. We use the rear, because on a scooter the exhaust must come off to change it, and the rear wears fastest.

## Sources

| Source | What it gives | Date |
|---|---|---|
| MC Butikken, moped/scooter parts, `mcbutikken.com/tilbehor-deler/deler-moped-scooter/` (categories `dekk`, `bremser`, `drivreim-oljepumpereim`) | Tyres: «12-120/70» 899, «12-130/70» 899, «12-110/70» 799, «11-120/70» 990. Brake pads: «Klosser X-race» 199, «Klosser Fly/Boulevard/Primavera» 219, «Klosser Vespa LX / Zip» 219, «Klosser Peugeot Speedfight 3-4» 245, «Klosser Vitality/Agility» 259, «Klosser DRD Extreme» 289, «Klosser SX 2013-» 299. Drive belt: «Drivreim Fly/Boulevard» (variatorreim) 299. The page does not say whether prices include VAT; it is a shop for consumers | No date; seen 2026-11-30 |
| Örebro MC Service, «Prislista Moped», `orebromcservice.se/pages/prislista-moped` (Sweden) | «Däckbyte Scooter Fram» 550, «Däckbyte Scooter Bak» 850, «Byte bromsbelägg skivbroms» 550, «Byte variatorrem» 550, «Arbetskostnad Verkstad» 1100 kr/tim. «*priser inklusive moms». Parts are not in the job prices; for the belt the list gives material separately: «Variatorrem ca 129-299kr» | «© 2026»; seen 2026-11-30 |
| Moto Sapiens, `motosapiens.no/priser/` (Norway, MC workshop) | Used only for the Norwegian hourly rate: «Vår timespris er 1100kr pr time og inkluderer verkstedmateriell.» «Alle priser er ink mva.» | «© 2026»; seen 2026-11-30 |

Checked but not used for the amounts: Fixa, «Hva påvirker prisen på mopedservice?» (`handverker.fixa.no`, updated 2026-02-27); MCsiden, «Hva betaler folket for dekkskift?» (`mcsiden.no/viewtopic.php?t=13157`); Skjærviks Scooter og MC (`ssmc.no/verksted`); Lagrett, Sweden (`lagrett.se/content/9-daeckbyte`: scooter and moped tyres «Fram: 399 kr», «Bak: 599 kr», no brake or belt prices). All seen 2026-11-30.

## Limits

- The labour prices are Swedish, so a Norwegian workshop may charge more or less. The hourly rates in the two countries we found are the same figure (1,100).
- The parts are one shop's prices. Brake pads and belts vary by model.
- The amounts are for a workshop doing the job. A player who did it themselves would pay only the part, which the game does not model.

## History

The first version of this note (also 2026-11-30) used Moto Sapiens's motorcycle labour prices, which gave a tyre NOK 1,700, brake pads NOK 900 and a belt NOK 1,500, with one hour for the belt as an assumption. The team asked for scooter-specific sources, so the labour now comes from Örebro MC Service, and the belt's hour is no longer an assumption.
