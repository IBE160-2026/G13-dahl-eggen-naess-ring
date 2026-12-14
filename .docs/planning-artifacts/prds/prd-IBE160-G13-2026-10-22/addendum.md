---
title: LifeMode PRD addendum
created: 2026-11-03
updated: 2026-12-06
---

# Addendum: LifeMode PRD

This addendum holds the detail downstream work needs and the reasons behind decisions in the PRD. If it disagrees with the PRD, the PRD applies, and a decision reaches downstream work only once it's in the PRD or Rule Set v1. The decision history runs oldest first, and where two sections conflict, the later one applies. Detail sections are kept current, so they carry no date. The full log is `.memlog.md`.

## Detail for downstream work

The first two sections list what the architecture and UX work need to pick up. The rest hold the detail they point to: the UJ-4 test trace, event scheduling, the three content schemas, the V2 seam, engine repeatability, the ending screen, and privacy. Login limits and reset routes are under "Login with email: decisions, limits, and reset routes" in Decision history.

### For the architecture

**Picked up:** the architecture spine (`architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md`, final 2026-11-15) answers every item below. The list is kept as the record of what was handed over.

These items came out of the PRD review and were handed to the `bmad-architecture` run. The team follows the reference setup in `architecture/technology.md` (decided 2026-11-12): login built in the Python backend with bcrypt and its own JWT tokens, Docker Compose locally with Caddy and its own Postgres, Alembic migrations, a local stand-in for every external service whose key is missing (NFR-6), and Railway with Supabase Postgres for the hosted playtest. NFR-5 allows a low cost during the playtest.

- **Authentication:** the backend enforces every limit itself: email normalization, the sign-up and login limits per network and per address, the failed-login pause, and the reset-email caps (the limits table under "Login with email: decisions, limits, and reset routes"). Name the token lifetimes, how a password change or **Log out on all devices** revokes other sessions (FR-4, FR-5), and the chosen email relay and its quota.
- **Connectivity:** a state version per playthrough, a request ID for retries, browser visibility and online events, and the error format and codes.
- **Engine state:** storage for draws and the seed, content versions, the per-cause parts of each balance, and the card and account settings. The month plan (FR-52, FR-53), the month's messages (FR-55), the savings-target pin, and the bank thresholds already sent for it (FR-55, FR-57) also belong in the playthrough's state. Nothing about reading messages is stored (FR-54).
- **Hosting:** the playtest runs on Railway with Supabase Postgres (OQ-14). Confirm an EU/EEA region, a usable screen within 10 seconds after sleep (NFR-10), and the expected cost (NFR-5), and name the fallback if one of these fails. Nothing may keep costing money after the playtest.
- **Responsiveness:** a server budget of at most 300 ms to process and save one month, for 9 out of 10 requests, with the backend and database in the same or a neighbouring EU region. The playtest uses Amsterdam and Frankfurt (architecture AD-14). A browser test with network throttling plays a scripted first session, and a Lighthouse mobile run checks the first screen before each playtest.
- **Mobile-first:** add NFR-1's supported browsers and test devices as the test matrix.
- **Game flow:** the two-part month and the state check on every request that changes the game (FR-49), and the open-option model (FR-48). Placing and removing activities are requests that name their month. The request to continue carries the version of the month plan the device showed, and is refused if the plan has changed since (FR-49). The planned activities are applied in the same request as continuing, before wellbeing is calculated.
- **Content and selection:** events, activities, and messages make up the content library (FR-17). Each type has its own schema and versions (NFR-4). One selection step uses the state and the seed to decide what arrives each month: the event and the messages. Name it as one unit (see "Ready for V2").
- **Minigames:** moved to V2 (#51, 2026-11-23). The MVP has none, and the licences are a payment only (FR-28). When the driving game comes, it runs on the server like the rest of the game, one saved answer at a time (FR-51).
- **V2:** generated content and its replay under FR-12 aren't designed, but leave room to store generated content with the playthrough, so that V2 needs less rework. See "Ready for V2: AI as game master".
- **Playtest:** the records in FR-50, the setting that keeps them off outside the playtest environment, test-user marking, and how they're exported.
- **Examiner:** seeding test users at the states NFR-6 names, and `.env.example`.
- **Other:** a scheduled deletion job, self-hosted fonts, and the accessibility check in CI.

### For UX

From the concept sketches:
- **Shift pay:** the concept's "+500 kr per extra activity slot" becomes the engine's figure from FR-47.
- **Estimated net:** the month plan's estimate covers activity costs only, not shifts (FR-52).
- **Transfers:** «Overføring til sparing» is shown as a transfer, not a cost. FR-42 counts it as zero.
- **Labels:** the PRD says "month plan", because rule 11 and D17 already use "calendar". What the screen is called, such as «Kalender», is UX's choice.
- **Event options:** an option shows no wellbeing effect before the pick; the result after the pick shows it, with "Hvorfor?" (FR-13). The 8 design concepts from 2026-11-12 drew wellbeing figures on the options, so this changes the event screen in whichever concept is chosen.

### UJ-4 month by month

This trace shows that the engine can reproduce UJ-4 under rules 1, 2, and 5. It's a set test state, not a scheduled playthrough: the city trip in month 40 is a drawn event, so a test sets it directly. The weekly hours are set directly too: the trace goes to 12 h in W+1 and to 20 h in W+5, faster than FR-47's hours offers allow (2 h at a time, answered the next month and applied the month after). A test sets the hours on the state (#117). Markus plans no activities in this trace. It reflects M13 (Markus keeps the moped), the spending level with costs on top, and the 3.5% card minimum, all decided on 2026-11-05. With a NOK 10,000 limit, a sale for about NOK 7,900 and six months of extra shifts can't both be true: the sale would cover most of the debt.

Entry state at month W, month 41 (May): age 18. His earlier bills were paid in full, including lunches and fuel. He stopped borrowing the parents' car in month W−1, so its fuel (NOK 658 a month, FR-30) isn't charged from W. In month W−1, after that month's bill was paid, he put a NOK 10,000 city trip for everyone on the card at the event step. Card bill at the debt step: NOK 10,000. That's his limit, so the card takes no more purchases and his spending comes from the current account. Payment setting: the whole balance. NOK 1,000 in the current account and no savings. Wage 10 h a week, NOK 8,452. Mobile NOK 299, moped insurance NOK 250, and moped fuel NOK 186 in April-October (rule 14), so NOK 735 in months W to W+5 (May-October) and NOK 549 from W+6. Spending level: high. Tax is NOK 0 while his wages so far this year stay under NOK 99,650, which they pass in W+6. He also worked 10 h a week in months 37-40.

| Month | Wage | Costs | Spending | Free for the card | Bill | Interest | Paid | Card after | What happens |
|---|---|---|---|---|---|---|---|---|---|
| W | 8,452 | 735 | 8,029 (high) | 688 | 10,000 | 188 | 688 | 9,500 | Card warning shows, and Markus acts (see below) |
| W+1 | 10,142 | 735 | 7,607 (normal) | 1,800 | 9,500 | 179 | 1,800 | 7,879 | 12 h a week, well within rule 10 |
| W+2 | 10,142 | 735 | 7,607 | 1,800 | 7,879 | 148 | 1,800 | 6,227 | |
| W+3 | 10,142 | 735 | 7,607 | 1,800 | 6,227 | 117 | 1,800 | 4,544 | |
| W+4 | 10,142 | 735 | 7,607 | 1,800 | 4,544 | 86 | 1,800 | 2,830 | |
| W+5 | 10,142 | 735 | 7,607 | 1,800 | 2,830 | 53 | 1,800 | 1,083 | He sets 20 h a week and low spending from next month |
| W+6 | 16,903 | 549 | 8,608 (low) | 5,190 | 1,083 | 0 | 1,083 | 0 | Tax NOK 2,556 this month. Paid in full, no interest: back on track, with NOK 4,107 left |

In month W:
- Interest starts, so the card warning shows: NOK 188 this month, and 51 months and NOK 5,508 in total interest if he pays only the minimum.
- He talks to his mother, and the family draw gives no money.
- He turns the card off, asks for one extra 2-hour shift a week, and moves spending down to normal.
- He checks what the moped would sell for: about NOK 7,900 (NOK 7,860 under rule 14, for a gift moped owned about 26 months). That's less than he owes, and without it he'd pay for the bus. He keeps it.

He pays NOK 771 in interest in total, against NOK 5,508 at the minimum. Without moped fuel he would have been back on track in W+5, with NOK 682 in interest. W+1 is June, so the summer job is on offer, and he says no because he already has the extra hours. Taking it would pay NOK 33,547 in July and leave NOK 375 on the card, paid in full in August, with NOK 515 in interest in total. The trace shows the slower path, and a player can choose either. No crisis trigger fires. Worked example 17a in the brief addendum covers his wellbeing, and example 23 covers what he has to do after this to reach his goal.

### Event scheduling and library size

**Active months (P4):** months 1, 4, 7, and 10 of each in-game year (January, April, July, October). There are never more than two quiet months in a row. All four go to story events: the pengegave in month 1, then follow-ups and drawn events. Months 59-60 are quiet by default. A crisis, a card warning, or a pushed-out follow-up can still take them. Offers don't need an active month.

**Offer messages by year.** These arrive in their month (FR-55) and never take an active month.

| Year | Months | Offers |
|---|---|---|
| 1 | 1-12 | Month 3 part-time job |
| 2 | 13-24 | Month 13 moped licence, a gift moped as a drawn offer once the player has a licence, month 18 summer job |
| 3 | 25-36 | Month 30 summer job |
| 4 | 37-48 | Month 37 car licence result (one family message: the gift, or the option to pay for the licence), month 39 credit card, month 42 summer job, month 44 experience for goal 3 |
| 5 | 49-60 | Month 49 consumer loan, month 54 full-time job |

**Drawn offers.** The employer's extra shifts and the gift moped aren't tied to a month. Each has required and blocking flags and a chance per in-game year, set in configuration (see "Parameters" in the brief addendum). Each can be taken only in the month it arrives (FR-54, FR-55).

**Eligibility at draw time** covers `owns_moped`, `has_moped_licence`, `has_job`, and `has_car_licence`. The offers that must be guaranteed are in FR-55.

**Who gets a month:** the order in FR-46. An unexpected expense isn't in it, because it's a deduction with a system cause.

**Library size.** FR-17 sets the minimum at 40, twice the 20 active months, and targets 50-60. Only the pengegave event is fixed in every playthrough. The other 19 active months go to follow-ups and drawn events, so the expected number of events two playthroughs share is 1 + 19² / (N − 1):

| Library N | Shared on average | Share of 20 |
|---|---|---|
| 30 | 13.4 | 67% |
| 40 | 10.3 | 51% |
| 50 | 8.4 | 42% |
| 60 | 7.1 | 36% |

Goal 3's experience is an offer, so it doesn't add to the overlap. For the overlap before offers became messages, see P4.

Flag gating raises overlap and different choices lower it, so the seeded content check, not this table, is the real test. The check runs 1,000 seeded playthroughs with random choices.

### Event schema

| Field | Content | Checked |
|---|---|---|
| id, version | Unique text ID, and a whole-number version (NFR-4) | ID unique; version rises on any change to a non-text field. A text-only correction keeps it (NFR-4) |
| type, trigger | Regular, gift, crisis, or card warning. A crisis event also names its rule 8 trigger. The gift event, crisis events and the card warning have extra fields (see their schemas below) | Every trigger is covered at each age where it can occur |
| mechanism | One or more from the fixed list | Names exist |
| age range | From and to, in years and months, within 15y0m-19y11m | From ≤ to |
| requires flags, blocks flags | Lists of flag names | Names exist in the flag list |
| sender | Optional: who the event comes from (friend, family, employer, bank), and the text of its copy in the phone. The copy isn't a separate message (FR-54) | Sender is from the fixed list. *Added 2026-12-08 in Story 5.1: the copy's text may use only `{nickname}` and `{month}` (the event's month). The phone renders the copy with only those two, and any other placeholder would make the whole player view fail.* |
| boomerang | None, or a pair ID and a role (opener or follow-up). The opener also has a delay range in months | Both halves exist; 2 ≤ min ≤ max ≤ 12; the follow-up requires a flag that an opener option sets |
| teaching point | One sentence | Not empty |
| LK20 code | One or more codes from the fixed list, or "none", because no core aim names tax or BSU | Codes exist |
| source | The parameter keys the event's figures use, or a citation for any other figure | Every amount traces to a parameter or a citation |
| options | Regular events: 2-4 options. See "Option fields" below. Crisis events and the card warning use steps and engine options instead (schemas below) | See "Option fields" below |

**Option fields.** Each option has:
- its text
- its effects (`effects`), applied in the order written under the choice's one sequence number (AD-9). Each effect is `{kind, …params}`, with a kind from the fixed list `effect_kinds`, and its params are checked against that kind's schema in the engine (AD-21). Changed in Story 2.5: the flat money fields became effects. The kinds today, all owned by the `life` slice:
  - `money`: a one-off amount in signed whole kroner (never 0), and `card_payable` for a cost. A cost is possible only if the current account covers it (Story 2.5; savings cover and the card widen this in Story 3.4 and Epic 7)
  - `monthly_cost`: an amount a month (> 0), `card_payable` and a binding period (`binding_months`). It isn't paid at the pick; the fixed-cost step charges it from the next month (Story 3.3)
  - `flag_set` and `flag_clear`: a content flag, and a short text that shows the player something opened or closed (FR-35)
- effects on stress and social life (`stress`, `social`). These stay option fields, not effects: they are stored on the choice record and applied by the wellbeing step (Story 2.7)
- a result heading (`result`) and the Kalam word on the mirror (`marker`, at most 16 characters, never an amount), as for the gift's options (added in Story 2.5)
- optionally a tip and an ending text

An option has at most one effect of each money kind and one change per flag, so the effects' checks hold together. An option with no effect that costs money is free.

An option can also have a type with its own values:
- a job
- extra shifts (hours and months)
- a consumer loan (the amount bounds come from FR-25 and the terms from configuration, never from the option; #121)
- a family loan (amount of at least NOK 500, over 2-12 months)
- an amount the player enters (allowed range)

**What the content check enforces on options:** every option states its wellbeing effect; every regular event has an option with no cost; every crisis event includes an option to ask family and an option to ignore the crisis; values stay inside the limits above; no option carries its own loan terms. A regular option's `result`, `marker` and flag texts use no placeholder, because the result screen shows them as written (added after the review of Story 2.5).

Unexpected expenses are a separate list, each with a kind, an amount, the flags it needs, and a source.

**The gift event (`type: gift`, FR-11; added in Story 2.3).** Every library has exactly one: the pengegave, the only event every playthrough shares. It lives in `events/` and its id sorts first. It has id, version, mechanism, teaching point, LK20 code and source as above, plus:
- `title`: the question («Hva gjør du med pengegaven?»), and `text`: the heading, where the engine fills in the drawn amount (`{amount}`)
- 2-8 candidate options, each with its text, its stress and social effects, a result heading (`result`) and the Kalam word on the mirror (`marker`, never an amount), and optionally a tip. An option is one of two kinds:
  - a save option: `save_pct` to savings and `spend_pct` spent, whole numbers with a sum of 1-100, as shares of the drawn gift rounded down; the rest stays in the current account. Always shown
  - a purchase: a fixed `price` that equals a cited parameter, shown only for gifts from `shown_from` to `shown_to`

It has no age range, flags, sender or boomerang, and the selection step never draws it (Story 2.6). Regular-event checks and counts skip it. **The content check enforces:** exactly one gift event; each option is one kind or the other; every gift amount the configuration can draw shows 2-4 options; every shown price is at most the gift (no option is ever locked on the gift screen); every price equals a cited parameter. One eligibility check in the engine decides which candidates a player sees, so a generator in V2 can propose candidates and the same check still decides.

The offers in FR-18 are offer messages (below), so events have no `milestone` field (P4).

### Activity schema (FR-53)

| Field | Content | Checked |
|---|---|---|
| id, version | Unique text ID, and a whole-number version (NFR-4) | ID unique; version rises on any change to a non-text field. A text-only correction keeps it (NFR-4) |
| availability | Basic (always available) or invitation (only with an invitation message) | Every invitation activity has at least one invitation message |
| kind | From a fixed list, such as concerts, time with friends, rest, hobby, trips. FR-42 groups by it | Kind exists |
| mechanism | One from the fixed list, usually "everyday spending and free time", for the disclosure and the cause | Name exists |
| age range, requires flags, blocks flags | As for events | As for events |
| cost | NOK 0 or more, with a card-payable flag | Whole kroner; at least two basic activities cost NOK 0, need no flags, and cover ages 15-20 |
| effects | Stress and social life, each within ±10 | Inside the limits |
| source | A citation for the price | Every price above NOK 0 traces to a citation (OQ-17) |
| texts | Name and a short description, in Norwegian | Not empty; no alcohol or tobacco (NFR-8) |

### One-off shift schema (FR-47, FR-52)

*Superseded 2026-12-13 (#417), decided by the group:* the shifts stay in the configuration, and the as-built paragraph under the table is their schema. The table is kept as the original design.

| Field | Content | Checked |
|---|---|---|
| id, version | Unique text ID, and a whole-number version | ID unique; version rises on any change to a non-text field (NFR-4) |
| hours | Hours for the shift, as a quoted decimal | Above 0; a shift alone fits under rule 10's monthly limit for every age it's offered at |
| age range, flags | The ages it's offered at, and required and blocking flags | A job is always required; never offered in month 60 |
| per month | How many of the employer's shifts are offered each month, or the chance of one | Configuration-backed; drawn through the selection step |
| source | Where the shift length comes from | Present |
| texts | Name (flavour) and a short description, in Norwegian | Not empty; no alcohol or tobacco (NFR-8) |

A one-off shift pays money, so it is never an activity (FR-53).

(Story 6.7, 2026-12-11) As built, the shifts are rows in the configuration (`one_off_shifts`: `id`, `hours`, `from_age`, `to_age`; `one_off_shifts_per_month`), with each name a `work` text `shift.<id>`, the way the jobs' terms are. The check is the configuration's: unique ids, hours above 0 with at most two decimals, ages 15-19, and hours under the school-month cap (52 t) for a shift offered at 15 or 16, or under the cap after school otherwise. Version, flags, source per shift and the short description are not modelled yet (`deferred-work.md`); the rule set row and date cover the lengths, which are tuning values. *Decided by the group 2026-12-13 (#417):* this is the schema. The shifts stay config rows, with no `library/shifts/` folder, version, flags, source per shift or description; a change to a shift's hours is a config change, covered by the config's own fingerprint once it is frozen (AD-7).

### Message schema (FR-54, FR-55)

| Field | Content | Checked |
|---|---|---|
| id, version | Unique text ID, and a whole-number version | ID unique; version rises on any change to a non-text field. A text-only correction keeps it (NFR-4) |
| kind | Info, invitation, or offer. The phone's copy of the highlight event comes from the event's sender field (event schema), not from a message | Kind exists |
| sender | Friend, family, employer, or bank, with a fictional name | Sender is from the fixed list |
| links to | Info: nothing. Invitation: an activity. Offer: an open option (FR-48), extra shifts (FR-47), the employer's answer to an hours request (FR-47), or a one-time gift (FR-29, FR-30) | The target exists. An invitation's activity covers the message's age range, and the message requires at least the activity's flags |
| when | Depends on the kind. See "When messages arrive" below | Every FR-18 row with an offer month has exactly one offer message |
| tip, teaching point, LK20 code | Optional. The credit card and consumer loan offers must have a tip and a teaching point (FR-19) | Present where required; LK20 codes exist |
| text | Norwegian. Any amount is a placeholder the engine fills in (NFR-4) | No typed-in amounts; no alcohol or tobacco (NFR-8) |

**When messages arrive:**
- **Offers:** the month in FR-18's offer-message column. The summer job message repeats in months 18, 30, and 42.
- **Drawn offers** (extra shifts, gift moped): see "Drawn offers" under "Event scheduling and library size".
- **Invitations:** an age range and flags, repeatable, at most once each per in-game year.
- **Info:** an age range and flags, one-off or repeatable.
- **Bank messages:** when progress towards the savings target or goal 1 passes 25, 50, 75, or 100%, once per threshold and target.

### Crisis event schema (FR-32b)

A crisis event is an event with type crisis. It has the event fields above, except options, plus these:

| Field | Content | Checked |
|---|---|---|
| trigger | One rule 8 trigger: below zero, missed minimum, or debt | The library of about 10 covers every trigger at each age where it can occur; before 18 only below zero |
| steps | 1-3 step texts. Each says what the situation is now, with any figures as placeholders the engine fills in | At least one step, at most three |
| engine options | The crisis actions this event offers, from the fixed list: sell, extra shifts, take a job, lower the spending level, withdraw BSU, payment plan, turn card use off, ask family, ignore. The item gives only the Norwegian text for each. The engine shows an action only when it's possible, says when its effect lands, and calculates the effect (FR-32b) | Ask family and ignore are always included; names come from the fixed list; no amounts in the text |
| extra options | Optional authored options with the normal option fields, which fit the trigger. They follow the same "only when possible" rule | Effects inside the option limits |
| endings | A text for each way the month ends: solved, ignored, and steps used up with a trigger still true (FR-32c) | All three present |

**As built (Story 7.7, 2026-12-11):** `trigger` also takes `general`, the fallback when no event fits a true trigger and the player's age; an adult trigger (missed minimum, debt) needs an age range from 18y0m. The step texts take one placeholder, `{owed}` (what clears the triggers now, formatted by the engine); `steps` past their length repeat the last. `engine_options` gives a text per option; ask family and ignore are required, and the rest are optional (an option without its text is never shown). No extra authored options are built yet. The step's other words (the counter, the labels, when an option lands, the end screen's lines) are `crisis` library texts T-740–T-752. The starter events are E-130 (below zero), E-131 (missed minimum), E-132 (debt) and E-133 (general); the content check reports per trigger and age year whether an event fits, the fallback covers it, or there is a gap, and the gate on it is left to a later change of the gate list (#406).

### Card warning schema (FR-31)

The card warning is an event with type card warning. It's the event of the month in which interest starts, so it uses the event fields above, except options and trigger, plus these:

| Field | Content | Checked |
|---|---|---|
| reason texts | One text for "couldn't pay the whole bill" and one for "chose to pay less". The interest, the balance, and the payoff time and total at the minimum are placeholders the engine fills in | Both present; no amounts in the text |
| engine options | Text for each action the warning can offer: pay the whole balance (only when the reason is "chose to pay less"), turn card use off, extra shifts, sell, ask family, and do nothing. As in a crisis, an action is shown only when it's possible | Do nothing is always included |
| teaching point, LK20 code | As for events | Present |

The library needs at least one card warning for ages 18-20. A crisis month that also has a warning shows the warning's figures first (FR-31), using the same item.

**As built (Story 7.6, 2026-12-11):** the card warning has no event item yet. A new event type needs the content loader and check, which other stories were changing at the same time, so the warning's words are `credit` library texts (the two reasons, a teaching line, the facts card's labels, the (i) on «det minste» and the options' names) and every figure is a view field. The minimum-only time and total are counted on the bill's balance, as worked example 7 does (the NOK 6,000 bill: 26 months, NOK 1,599 in interest). The engine options built so far are pay the whole balance (only for «chose to pay less», and not in month 60), turn card use off (while it is on) and do nothing; asking family (Story 7.4), extra shifts (Story 6.6) and selling (Story 8.3) join when their stories build them. Moving the words into an item of this schema is an open point. *Story 7.4 (2026-12-11):* «Spør mamma om hjelp» is offered while the card owes something, except in month 60, before do nothing. It asks for what the card still owes of the bill over six months; the warning stays open and the drawn answer shows under the option. *Text review (2026-12-14):* the word is now «minstebeløpet», with the same (i) (EXPERIENCE.md).

### Open option schema (FR-48, FR-18)

One item per open option in `options/`, referenced by id from its offer message and listed in the money view or the job view.

(2026-12-10, Story 6.3, as built with Story 5.4 merged in) The part-time and full-time jobs have items in `options/` (`part_time_job`, `full_time_job`: texts for the offer's thread, `one_at_a_time`, held by `has_job` and `has_full_time_job`, an optional `held` status line). Their terms are not on the item: the hours and hourly rates are config figures (`job_weekly_hours`, `hourly_wage_rates`), the workplace and role are `work` texts, and their FR-18 row and offer message (M-020, M-021) open them. They are taken with `take_job`, not `take_option`, since a job starts next month and the full-time job replaces a part-time one. The after-school part-time job has no item (FR-48's rule table has no row for it). (2026-12-10, Story 6.4) The summer job follows the jobs: its item `summer_job` (`one_at_a_time`, held by `has_summer_job` until its July is paid, `held` «Du har tatt sommerjobben.») gives M-022's thread its texts, its hours are config (`summer_job_hours`, 120), and it is taken with `take_job{option: "summer_job"}` in an offer month (18, 30, 42) for the July after; `take_option` refuses it.

| Field | Content | Checked |
|---|---|---|
| id, version | Unique text ID, and a whole-number version | As for events |
| kind | Moped licence, paid car licence, moped, credit card, consumer loan, part-time job, full-time job, summer job, or the experience | Kind exists; every option in FR-48 has exactly one item |
| opens | The FR-18 month, plus conditions from the fixed list, such as a moped licence, a steady wage, or no job | Matches FR-18 |
| one at a time | The FR-48 rule: once per playthrough, one at a time (with the flag that marks one as held), or one card per playthrough | Matches the FR-48 table |
| prices and terms | Parameter keys only: one or more prices (a moped has a new and a used price), the wage and weekly hours for a job, and for the consumer loan the FR-25 bounds and the configured terms | Every amount traces to a parameter row; no typed-in amounts or loan terms |
| expires | Optional last month: the summer job's July income step, the experience's month 56 | Matches FR-48 |
| effects | Flags set, monthly costs started (such as insurance and fuel), the room layer it changes, and any wellbeing effect | Flags and layers exist |
| offer message | The id of its offer message, or none, as in FR-18's column | Matches FR-18 |
| disclosure, mechanism, teaching point | The D-number shown with the first offer, if any; the mechanism; one sentence | Exist |
| texts | Name and a short description in Norwegian. "Can't pay yet" and blocked reasons are system texts | Not empty; no alcohol or tobacco (NFR-8) |

**As built (Story 5.4, 2026-12-10).** An item in `options/` is `<option>.yaml`, named by its FR-18 option (`experience.yaml`), with `id` (the option), `version`, `rule` (`once`, `one_at_a_time` or `one_card`, checked against FR-48's table), `held_flag` (the derived flag that marks one as held; required for `one_at_a_time`), `requires` (a list of `{flag, missing}`: a derived flag that must be set and the Norwegian line shown while it isn't), `name`, `description`, `action` (the button label), an optional `tip`, and `effects` (typed by their handlers, as an event option's). It differs from the table above in three ways, each so that one fact has one source:
- **No `opens`, `expires`, price or offer keys.** The FR-18 table in the config (`unlock_table`) already holds each row's month, offer months, last month (`closes`) and price figure, and `unlocks.py` is the one reader of the months; the offer message names its option, not the other way round. The check fails an item whose option has no row in the config's table, and an offer message whose option has no item.
- **Blocked reasons are inline content, not system texts.** Each condition carries its own `missing` line, so no text key depends on which flags content uses. "Can't pay yet", "taken" and "expired" are system texts of kind `phone` (`option.missing` with `{amount}`, `option.taken`, `option.expired` with `{month}`; T-340 to T-342).
- **Conditions and held flags are derived flags only** (AD-16): a content flag is refused, as is an effect that sets a derived flag. An effect can't pay or cost money either: the price is the row's alone. Nor can an effect be one that its own action answers (Story 7.4's `family_help`, answered by `ask_family` on a regular event's option): `take_option` can't answer it, so the content check refuses it (2026-12-12, #419). The item's texts are shown as written, with no placeholders.

Disclosure, mechanism and teaching point come with the stories that need them (Epics 7 and 8); v1 has the experience's item only, and the other options' items come with their stories.

### Room state schema (FR-34)

| Field | Content | Checked |
|---|---|---|
| id, version | `R-NNN`, one file per state in `room/`, and a whole-number version (Story 8.1) | As for events |
| layer | One belonging from the fixed list of layers (`room_layers`) | At most 6 layers |
| state | An id per state within its layer | A (layer, state) pair is used once |
| requires, blocks | The flags that select the state: every required flag is set and no blocking flag is (Story 8.1). Derived flags (a belonging or a licence) and content flags (the phone's `phone_cracked` and `phone_used`) alike | Flags exist; for every combination of the flags a layer's states name, exactly one state matches, and the check names the layer that fails |
| picture | A named key the frontend maps to its drawing; two states may share one (the car licence reuses the moped licence's card). The keys are the fixed list the scene draws, `ROOM_PICTURES` in `backend/app/shared/engine/content_model.py` (as of #288, 2026-12-13: `none`, `moped`, `card`, `phone`, `phone_cracked`, `phone_used`); a new key needs a drawing first | Present, and one of `ROOM_PICTURES` |
| text, changed | `text`: what's in the room in this state; `changed`: what just changed when the room enters it (NFR-2). Both are shown as written | Both present; no placeholder, year or amount |

### Text schema (`texts/`)

| Field | Content | Checked |
|---|---|---|
| id, version | As for events | As for events |
| kind | Ending text (FR-42), explain («Hvorfor?», FR-36, FR-38; its `system.<cause>` keys are the system causes' texts; added in Story 9.1, which named the kind for the whole explanation rather than only its system causes), example purchase (month summary), disclosure D1-D26 (FR-40), teaser (FR-18), start (the start screens' texts, FR-9; added in Story 2.2), gift and result (the pengegave screen and the result screen; added in Story 2.3), or avatar (the look step, FR-10; added in Story 2.4) | Kind exists |
| key | What the text is for: a mechanism and a sign for ending texts, a D-number, the option a teaser names, for kind start `heading`, `question`, and `goal_name.<goal>` and `goal_meaning.<goal>` for each life goal, for kind avatar `heading` and `scene_alt`, for kind gift `option_saved` and `scene_alt`, for kind result `chip.saved`, `chip.spent`, `outcome.current`, `outcome.savings`, `outcome.room_same` and `scene_alt`, and for kind explain `choice`, `rest`, `account.current`, `account.savings`, `wellbeing`, `earlier.label` and `earlier` (the «Tidligere valg» note's label and sentence, FR-37; added in Story 9.2), and `system.<cause>` (the rule's sentence) and `share.<cause>` (its short label on an interest share it holds) for each system cause, and for kind disclosure `label` («Forenklet») and `d1`-`d26` (the D-number in lower case; added in Story 9.3, 2026-12-11; a disclosure text is exempt from the year and month rules and takes no placeholder, and its short title for «Om tallene» and the (i) is in `lists.yaml`'s `disclosure_groups`, `[{name, items: [{id, title}]}]`, where every D-number is in exactly one group) | Every key the engine can ask for has exactly one text: every mechanism with both signs, D1-D26, every FR-18 row, every start, avatar, gift and result key, every explain key: `choice`, `rest`, `account.current`, `account.savings`, `wellbeing`, `earlier.label`, `earlier` and `system.<cause>` for each system cause, and every disclosure key, `label` and `d1`-`d26`. A (kind, key) pair is used once |
| placeholders | The placeholders the text uses, from the fixed list | Only listed placeholders, and exactly the ones the text uses. Kind start may use only the nickname: the engine writes each goal's target beside its name, so a meaning holds no amount. Each avatar, gift and result key uses only its own: avatar `heading` none and avatar `scene_alt` the nickname; `option_saved`, `chip.saved` and `chip.spent` the amount; gift `scene_alt` the nickname; `outcome.current` and `outcome.savings` before and after; `outcome.room_same` none; result `scene_alt` the marker. Kind explain uses no amount: explain `choice` and `earlier` the month and the option (the text of the option picked), `system.savings_interest` config's yearly savings rate, and every other explain key none; the amounts and shares stand beside the text (AD-13). After the freeze, a text-only correction can't add a placeholder (AD-7) |
| text | Norwegian | No typed-in amounts; no alcohol or tobacco (NFR-8) |

### Unexpected expense schema (FR-24)

| Field | Content | Checked |
|---|---|---|
| id, version | As for events | As for events |
| kind | From the fixed list, such as phone screen, moped service («Mopedservice») or moped repair | Kind exists |
| amount | A parameter key or a cited amount, in whole kroner | Traces to a parameter row or a citation |
| age range, requires flags, blocks flags | As for events. Moped service and moped repairs require owning a moped | Names exist |
| system cause | The key of its text in `texts/`, so "Hvorfor?" can explain it (FR-24) | The text exists |
| text | The name in Norwegian | Not empty |

At least one expense needs no flags and fits every age, so the yearly draw always finds one.

(2026-12-10, Story 3.5) Built with `amount` as the name of a whole-kroner figure in the library's config only: a cited amount isn't supported, so every expense amount is a config row with its source (AD-7). The system cause is a name in the engine's list of system causes, whose «Hvorfor?» text is `system.<cause>`. `content/library/vN/expenses/` may be left out: a library with none loads, and the engine charges no expense (library `test-v1`, which the CI users play).

### Fixed lists (`lists.yaml`)

The names every schema refers to: flags, mechanisms, activity kinds (each an id and the name the ending gives a group of them, FR-42, added in Story 4.5), senders, LK20 codes, the six avatar looks (FR-10; each an id `look-1`..`look-6` in the order of DESIGN's `scene-look-N-*` tokens and a spoken name such as «Blå genser», exactly six, added in Story 2.4), the option effect kinds (`effect_kinds`: each kind and the slice whose handler applies it, added in Story 2.5), expense kinds, room layers (`room_layers`: at most six, in the order the room's text alternative names them; added in Story 8.1 as `[moped, licence, phone]`), crisis actions, open option kinds, open option conditions, and text placeholders. The content check fails on any name that isn't in its list, and on an effect kind the engine has no handler for or whose handler belongs to another slice than the list names.

### Ready for V2: AI as game master

The team wants AI to act as the game engine where possible in V2, and not in the MVP. The MVP keeps that cheap to add later, without building anything for it:

1. **One schema per content type, whoever writes it.** Events, activities, and messages have one schema each, checked by the content check. In V2, AI-written content goes through the same schema and the same check before a player sees it (brief addendum, AI safety principle 1).
2. **One selection step.** "What happens to this player this month" (FR-46, FR-55) is one step that takes the state and the seed and returns what arrives. In V2 the AI can propose what arrives, and the engine still checks eligibility (age, flags, rule 10, affordability) and stores the result.
3. **The engine decides every amount.** Prices and effects come from configuration, or are checked against the schema's limits. AI never sets an amount (NFR-4, rule 8 "the engine, not the AI"). The brief's research on LLM game masters supports this split.
4. **Stored, not regenerated.** Whatever arrives is stored with the playthrough (FR-12), so a reload or replay never asks the AI again. Generated content needs its own storage in V2, because library versions (NFR-4) don't cover it.
5. **A fallback to the library.** If generation or moderation fails, the selection step falls back to pre-written content (F5, in V2).
6. **No free text from the player.** Not in the MVP, apart from the nickname (FR-1). In V2, only after a separate decision (brief addendum, AI safety principle 2). If AI writes text in V2, the text should hold a placeholder that the server fills with the nickname, so the nickname never goes to an AI provider.

### How the engine keeps results repeatable and traceable

**Random draws.** One seed per playthrough. Each draw is derived from the seed, the month, and what is drawn (for example "family help, event E-41"), so it doesn't depend on the order of requests. Engine tests can set the seed or force a result. The player can still reroll the pengegave by starting over, and a NOK 30,000 pengegave, if kept, is enough for goal 1 with only summer jobs and low spending (worked example 21f). That's accepted: keeping it is a good choice, every goal is reachable from NOK 10,000, and the game has no score to compete on. Rerolling the car licence gift means replaying three in-game years.

**Content versions.** Each playthrough keeps the versions it started with (NFR-4). Old versions are kept while any playthrough uses them. Engine code fixes apply to all playthroughs, and the worked examples guard them.

**Cause link shares.** Interest on a balance is shared in proportion to each choice's part at the start of the month. Payments and withdrawals reduce every part in proportion. Rounding uses largest remainder, with ties to the earliest cause. Example: a card balance of NOK 6,000 is a city trip (NOK 4,000) and a jacket (NOK 2,000). The month's interest is NOK 113. The shares are 75.33 and 37.67, which round down to 75 and 37 (NOK 112), and the remaining krone goes to the largest remainder: trip NOK 75, jacket NOK 38.

### The ending screen

**Texts.** To keep authoring small, ending texts are written per mechanism and sign (positive or negative effect), about 18 texts, plus pre-written texts for system causes. An option can override with its own ending text. Wages stay a system cause, so job and hours choices have no linked kroner and can't appear among the three choices the ending shows. That's an accepted trade-off: wages are the game's largest money flow, and linking them would crowd out the choices the summary is meant to show.

**"If you had chosen differently."** The line types, in order, are debt cost, money kept, and a pre-written fallback (FR-39). The comparison needs no authoring field. Re-running the playthrough with one choice swapped was rejected, because later events diverge and the result is hard to explain or test. The "everything else equal" assumption has its own disclosure (D15).

### Privacy measures in the MVP

**Privacy review (was OQ-6, #24):** closed for the school project on 2026-11-13. Who the controller is, the legal basis, and the full privacy text are settled only if the game is developed further (PRD §4.3).

**Player information covers:** the list in PRD NFR-3, which is the one source for its contents (#125): who the game is for, who to contact, what is stored, what for, how long, how to delete it, which services handle the data (Vercel, Railway and Supabase, and any email relay), what isn't done, and the browser note on staying logged in.

**Deleting inactive accounts:** 12 months covers a whole school year and a summer, far longer than a five-session playthrough needs. No warning email is sent, so the address is used only for login and recovery.

**Keeping only one life (X9, FR-43).** Deleting ended lives is the simplest privacy answer and keeps minors' data small.

**No age statement.** "I am 15 or older" stores and proves nothing. The brief addendum advises against consent as the legal basis, so the consent age doesn't apply, and the statement would turn away 14-year-olds in 10th grade or teach them to tick it falsely. Revisit if the privacy review (#24) is reopened and chooses consent (PRD §4.3).

**Playtest data.** Game metrics are counted per account in the playtest environment. NFR-3 sets the export and the code key (the list that links each tester's email address to their tester code). No email addresses leave the system, and the playtest data holder named in NFR-3 keeps the key (#82). Until the key is deleted the results are pseudonymous, and after that anonymous.

## Changes from the proposal

The examiner's guide requires anything left out or changed from the approved proposal to be described and justified. The approved proposal is the product brief as the lecturer read it on 2026-10-06, at commit `bb1ba16`, together with the technical design from the same commit. It is frozen in [proposal-approved-2026-10-06.md](../../briefs/brief-Ibe160-prosjektmappe-2026-09-17/proposal-approved-2026-10-06.md). The lecturer approved it with adjustments ([tilbakemelding-product-brief.md](../../briefs/brief-Ibe160-prosjektmappe-2026-09-17/tilbakemelding-product-brief.md)), and "the lecturer" below means that feedback. This closes OQ-15 (#45).

**Left out or moved later**

| Change | Why |
|---|---|
| AI-generated events and the AI check of their output moved to V2, so the MVP has no AI. F5 and the proposal's criterion "zero unsafe AI output" move with them, and the differentiator is narrowed to being built for Norway | The lecturer advised building the engine and a pre-written event library first, so the game works with no AI, and rated in-app AI among the hardest parts. Team decision logged on 2026-11-03. Whether this meets the course requirements was OQ-11, settled by the team 2026-11-22: AI comes in a later version (#39). The narrowed differentiator is in the brief (2026-10-31, #12) |
| Education and moving out with rent moved to later life areas, and student loans with them (PRD §4.3) | The lecturer advised a shorter life with 4-5 money mechanisms, and moving, education and the licence in later steps. On 2026-10-14 the team narrowed v1 to five mechanisms: wages, saving, fixed costs, credit from 18 and unexpected expenses. Rent is the first later area |
| No car of one's own: the proposal's "cheap first car turns into an expensive repair" becomes the moped, and the car is the parents' car, borrowed once the player has the licence (FR-29, FR-30) | Team decision, confirmed 2026-11-30: owning a car is unusual for someone under 20, and the team didn't want to make the first version too complicated. A moped owned from 16 carries the same lesson with fuel, service, repairs, insurance and a falling resale value (rule 14, #43). Owning a car may come later (PRD §4.3) |
| The avatar is an Extension (FR-10, PRD §4.4): built only if work on it starts before the freeze, with preset looks | Core is what a playthrough from 15 to 20 and the playtest metrics need (PRD §4.4), and the avatar is neither |
| Testers are 18-20 years old only (the proposal: 10-20 people in the target group) | The lecturer asked whether the team could test with minors or had to use fellow students. The privacy scope of the school project (NFR-3): players aged 15-17 need a full privacy review first (#24) |

**Added**

| Change | Why |
|---|---|
| The endgame: three life goals, a wellbeing meter and four endings (FR-9, FR-33, FR-41). The proposal left it out because its shape wasn't decided | Team decision 2026-11-03 (#19): it sets LifeMode apart from similar games such as Koll på cashen, and shows that good money management is not just about earning as much as possible (brief addendum, "Win Condition & Endgame — Decision") |
| Rule Set v1 with worked examples as the test key, and the functional criteria F1-F10 next to the playtest criteria | The lecturer: "always calculates correctly" needs a small, concrete rule set with worked examples, and the success criteria need to become test cases. Added to the brief on 2026-10-14 |
| The monthly game loop, with quiet months summarised and crisis months when the economy goes wrong (FR-32, FR-49) | The lecturer asked for the game loop in 3-5 steps. Added to the brief on 2026-10-14 |
| A pre-written library carries the whole game: at least 40 regular events (target 50-60) and about 10 crisis events (FR-17) | It replaces the AI as the source of events (first row above). The lecturer: make the fallback a full mode that tests and the examiner also use. The minimum is 40, giving 8 per in-game year (PRD §4.4) |
| Login with an email address and a password, and a nickname. The proposal had no login | The lecturer suggested dropping login and saving locally. The team kept it: a life from 15 to 20 is longer than one sitting, so the player must be able to come back, also on another device, and the project is expected to use a database (brief, "Constraints"). An email address, not a username, because password recovery needs one and a username would be a second identifier to protect (NFR-3) |
| Four game areas: the month plan with activities, the phone with messages, the job view, and the money view | Team decision of 2026-11-10: more game, less quiz ("Four game areas: more game, less quiz (2026-11-10)") |

**Platform, against the technical design read with the proposal**

| Change | Why |
|---|---|
| Own login in the backend instead of Supabase Auth | Architecture decision (AD-10, AD-3): login follows the team's reference setup, with sessions in the backend that can be revoked (FR-4, FR-5) and login limits it enforces itself. The course's Supabase requirement is met by Supabase Postgres alone |
| Supabase as Postgres only, and plain PostgreSQL in Docker for local runs | The lecturer: the examiner must be able to run the app locally without the team's accounts and keys. The backend needs only a Postgres database (AD-3, AD-14, NFR-6), and the playtest uses Supabase Postgres as the hosted database |
| Hosting on Vercel (frontend) and Railway (backend), at about USD 5-8 a month while the playtest environment exists, instead of zero ongoing cost | The technical design made zero ongoing cost a hard constraint. Free tiers that sleep would give a cold start (NFR-10), so NFR-5 lets the playtest environment cost a little for about two months, which the team covers. The examiner's local run costs nothing, and nothing keeps costing money after the analysis (AD-14, OQ-14) |

**The lecturer's advice the team didn't follow**

| Advice (2026-10-06) | What the team did, and why |
|---|---|
| A shorter life, for example 16-19 | The life runs from 15 to 20 (60 months). Team decision, confirmed 2026-11-30: 16-19 would be very short, and the player should feel how money choices have consequences over time. The lecturer also asked the team to choose between 14-20 and 15-20, and the brief fixed 15-20 on 2026-10-14. The team cut mechanisms instead (five, as advised), and the tiers and cut order in PRD §4.4 handle the scope risk. A life that runs further into adulthood may come later (PRD §4.3) |
| Drop login in v1 | Kept, see "Added" |
| The driving licence in a later step | Moved out on 2026-10-14 and back in on 2026-11-03/04 from the user journeys, as payments only: the moped licence from UJ-1, owning a moped and the car licence from UJ-4, so Markus has a reason to borrow the parents' car in the card story (FR-28 to FR-30) |
| One stack instead of a TypeScript frontend and a Python backend | Kept: the course requires TypeScript and Python (brief, "Constraints") |

**Checked, and not a change from the proposal**

- **The licence minigames.** Not in the proposal. Added on 2026-11-05 (FR-51) and moved to V2 on 2026-11-23 (#51), so the MVP matches the proposal here.
- **No tobacco or alcohol choices.** The proposal promised none. It's a content rule (NFR-8, PRD §4.3).
- **The proposal's Out list.** Negotiation with NPCs, a parent view, real bank data and advanced finance, and payments and partner features are still out (PRD §4.3). The endgame is the one item that moved in (see "Added").
- **A mobile-first responsive website.** Kept, and it also works on tablet and desktop (NFR-1).

## Decision history

Most topics run through several dated sections, and the latest one applies. This table lists each topic's sections, oldest first, and where the topic stands now.

| Topic | Sections, oldest first | Where it stands now |
|---|---|---|
| Ending wellbeing and activity effects | "Decisions from the PRD review" (G5) → "Decisions from the final PRD check" → "Decisions from the independent review" → "Four game areas: more game, less quiz (2026-11-10)" (OQ-19) → "Finalize (2026-11-11)" | The ending uses months 19-60 (rule 12, FR-33). An activity's effect counts in its own month only (rule 12, FR-33, D26) |
| Spending level | "Decisions from the final PRD check" → "Decisions from the independent review" → "Example purchases in the month summary" → "Finalize (2026-11-11)" | A share of the wage after tax, with costs on top, that can't take the account below zero or draw on savings. Low is 60% (rule 16, FR-23) |
| Goal 2 buffer | "Decisions from the PRD review" (G4) → "Decisions from the final PRD check" → "Decisions from the independent review" | NOK 30,000 of available money at the end of each of months 49-60, and no debt at 20 (rule 13, FR-9) |
| Goal 3 and the experience months | "Decisions from the PRD review" (G4) → "Decisions from the final PRD check" → "Decisions from the independent review" → "Four game areas: more game, less quiz (2026-11-10)" (P4) | One offer message in month 44, then open in the money view. The purchase must be made by the end of month 56 (rule 13, FR-9, FR-18) |
| Moped: owning, gift, and resale | "UJ-1 and UJ-2: progression, sessions, and the moped licence" → "UJ-4: card warning, family help, moped, and car licence" → "Team decisions on Dahl's proposals" → "Decisions from the PRD review" (M13) | Owning one is a choice (FR-29), and the gift moped is a drawn offer once the player has a licence ("Event scheduling and library size"). Resale value drops with the time owned (rule 14). In UJ-4, Markus keeps his moped (M13) |
| Car licence | "UJ-4: card warning, family help, moped, and car licence" → "Team decisions on Dahl's proposals" → "Decisions from the independent review" → "Review fixes (2026-11-11)" (R1, R3) | The gift is random, and a player without it can pay (FR-30). The result arrives as one family message in month 37. Car fuel is a cost the player starts or stops (FR-23): a flat NOK 658 a month, from the next month, and the licence opens car events and «Biltur med venner» (FR-30, #48). In UJ-4, Markus paid for the licence himself (R1) |
| Minigames and the driving game | "UJ-1 and UJ-2: progression, sessions, and the moped licence" → "Minigames" → "Decisions from the independent review" | Turn-based and judged by the server (FR-51). It's on the cut list, with "payment only" as the fallback. A real-time game can come in V2 |
| Login and reset | "Login with email: decisions, limits, and reset routes" → "Team decisions on Dahl's proposals" → "Decisions from the PRD review" (K3) | Email and password (FR-1 to FR-5), and account deletion with the current password (FR-44). The default limits and reset routes stay in "Login with email: decisions, limits, and reset routes". The email relay is still open (OQ-4) |
| Nickname | "Nickname (2026-11-16)" | The player picks a nickname when creating a user, and the game addresses them by it (FR-1, FR-54). It counts as personal data (NFR-3) |
| AI and V2 (OQ-11) | "Changes from the proposal" → "Decisions from the final PRD check" → "Decisions from the independent review" → "Four game areas: more game, less quiz (2026-11-10)" (P8) | No AI in the MVP, and OQ-11 blocks nothing (PRD §8). The V2 seam is in "Ready for V2: AI as game master" |
| Privacy (OQ-6, #24) | "Login with email: decisions, limits, and reset routes" → "Team decisions on Dahl's proposals" → "Decisions from the PRD review" (K9) → "Decisions from the final PRD check" | Closed for the school project on 2026-11-13 (PRD §4.3). The MVP's measures are in "Privacy measures in the MVP" |
| Activities and content figures | "Four game areas: more game, less quiz (2026-11-10)" (P5, P7) → "Finalize (2026-11-11)" → "Content and figure decisions (#57, #43, #48, 2026-11-29)" | Activity catalogue v1 in the brief folder (OQ-17). Friends recur by name as decoration (OQ-18). Moped and car distances, moped service and moped repairs have sourced figures (OQ-3, closed 2026-11-30) |
| Offers and active months | "Decisions from the PRD review" (X3) → "Decisions from the final PRD check" → "Four game areas: more game, less quiz (2026-11-10)" (P4) → "Review fixes (2026-11-11)" (R3, R4) → "Finalize (2026-11-11)" | Offers arrive as messages and never take an active month. Active months are 1, 4, 7, and 10 of each in-game year, and the event minimum is 40 ("Event scheduling and library size") |

### Competitor playtests

As reported on 2026-11-03, everyone on the team has tried both products. This replaces the note in `research/playtest-competitors-2026-10-31/notes.md` that only one member had played Koll på cashen and that PersonalFinanceLab had not been tried. The team's verdict:

| Product | Team verdict | What LifeMode does instead |
|---|---|---|
| Koll på cashen | Not very rewarding, heavy and slow | More entertaining and smoother to play |
| PersonalFinanceLab | Professional, but not made for the Norwegian market, geared towards a teacher-led experience, and it costs money | Made for Norway first and foremost |

### UJ-1 and UJ-2: progression, sessions, and the moped licence

Decided on 2026-11-03 from UJ-1. These features come from the team's journey and weren't in the brief. They are the team's first concrete answer to "more entertaining". Scoped small because delivery is about five weeks away.

| Feature | Decision | Why |
|---|---|---|
| End-of-session teaser | In | Cheap, and supports the target of 50% coming back |
| Room and belongings that change with choices | In, small: one room with a handful of states | Makes consequences visible without much art |
| Developing the avatar and home | Later | Beyond the room states, it needs a lot of art and content |
| Visible future opportunities | In, simple: show what a choice opened or closed | Can use the flags already in the event schema |
| Unlocks | In, by in-game age only | Progress-based unlocks can come later |
| New areas to unlock | Later | A whole new layer of content |

**Sessions:** one session is one in-game year, and nothing locks the player out in real time. 20-30 choices over five years gives about 4-6 choices a year, which fits a 10-15 minute session. Waiting in real time would work against the target of 70% finishing the game.

**Moped licence:** when the player chooses to take it, they pay for driving lessons, mandatory lessons and the licence itself, at real prices from sources such as Statens vegvesen, driving schools, and SSB. The recap's teaser names the cost, so no new screen is needed. It's a payment only, with no exam or driving mechanics. Owning a moped and the car licence were added from UJ-4; see "UJ-4: card warning, family help, moped, and car licence". *Superseded 2026-11-05 (Minigames): a minigame replaced "payment only" (FR-51).* *Back to payment only on 2026-11-23: the driving game moved to V2 (#51).*

### Login with email: decisions, limits, and reset routes

Decided on 2026-11-03. This replaces the earlier decision on username, no email and no reset. Updated to match on 2026-11-03: brief (Scope In #9, Constraints), brief addendum (Privacy, Login secret), architecture (Database and Data Model, Authentication and authorization), and issue #24. The sign-up decision, default limits, and reset routes came from review proposals K1-K4 on 2026-11-05.

What this changes for the build:
- **Internal address plan:** the plan to build a fake address from the username (`@lifemode.invalid`) is no longer needed.
- **Playtests:** playtesters aged 18-20 will now give a real email address, while the brief says no contact details are stored with results, so email addresses and results have to be kept apart. See "Playtest data" under "Privacy measures in the MVP".

**Sign-up shows whether an address has a user.** Accepted: hiding it needs an email confirmation step before play, which the team ruled out on 2026-11-03. The sign-up limit stops bulk checks, and the owner can take back an address someone else registered by resetting the password and deleting the account. FR-2 and FR-3 still don't reveal it. Revisit if the privacy review (#24) is reopened (PRD §4.3).

**Same typo in both email fields.** It isn't caught: the player can play, but can't reset the password.

**Default limits (all configuration).** FR-1, FR-2, FR-3, and FR-5 state the defaults players see. If this table differs from them, the PRD applies.

| Limit | Default | Why |
|---|---|---|
| Sign-up attempts per network | 60 an hour | A class of 30 with one retry each fits |
| Password length | At least 8 characters; the maximum allowed is at least 64 | A 12-15-character minimum would slow sign-up for a 15-year-old |
| Failed logins per address and network | 10 in 15 minutes, then a 15-minute pause for that address from that network | Stops guessing, and the message stays neutral. Counting per address and network means a classmate can't lock a player out (AG-26, 2026-11-13) |
| Login attempts per network | 300 an hour | A class of 30 at three attempts each isn't blocked |
| Reset emails | 1 per address a minute and 5 a day; total per day at most 80% of the relay's daily quota | One script can't use up the quota and block recovery. Applies once a relay is switched on (go-live, OQ-4); with Resend Free (100 a day) the total is 80 a day |
| Reset link | 60 minutes, and a new link cancels older ones | |
| Login without "stay logged in" | Until the browser ends its session, or 30 minutes with no activity (some browsers keep the session through a restart) | Shared school PCs |
| Login with "stay logged in" | Until logout, or 30 days without play | The box is unticked by default, which suits shared school PCs. The cost is that a phone player logs in again more often, which could lower the return rate. Check this in the playtest |

**Reset email routes (OQ-4, #30).** Password reset has to send email at NFR-5's low cost, and it has to work in the examiner's Docker run without the team's cloud account or keys (NFR-6).
- **Examiner's local run:** with no email key, the backend's local stand-in puts reset emails in a local inbox or in the log, and the README says where (NFR-6). If no local inbox is available, the README points to the automated reset test.
- **Hosted playtest (decided 2026-11-13):** no email is sent. A tester who asks the team gets a one-time reset link that the team creates with a command on the backend and sends the same way as the invitation. The command prints the link and writes no email address to the log (NFR-3). This works for the 10-20 testers the team knows, but not for go-live.
- **Go-live:** the email module already has a Resend variant, switched on by setting its key. Resend sends only to the account owner until a domain is verified, so go-live needs a domain (OQ-4).

### Interest after a long break: left out of the MVP

The team suggested positive or negative interest after an extremely long break. Decided on 2026-11-03 to leave it out, and the game stays exactly as the player left it. There are three reasons. Credit only starts at 18, so a younger player would mostly get free money for staying away. An older player in debt would be punished for coming back. And the game's clock runs in game months with fixed rates.

### Saving and interest in UJ-3

Decided on 2026-11-03.

**Funds stay out of the MVP.** The team's narrative said funds or savings, but the team ruled out investing on 2026-10-31, and funds need returns that go up and down, which the engine doesn't have. Many survey respondents asked about funds, so they're a candidate for later.

**The game shows the real interest, even when it's small.** First-year interest under rules 1-2:

| Saved | Savings account (2.87%) | BSU (5.61%) |
|---|---|---|
| NOK 2,000 | NOK 60 | NOK 116 |
| NOK 3,000 | NOK 84 | NOK 172 |
| NOK 5,000 | NOK 144 | NOK 287 |

Interest alone won't pay for a moped, so the UJ-3 moment rests on two things: the surprise that money earned money without the player doing anything, and a pointer to other income. A summer job at 16 pays NOK 16,728 (worked example 1).

**BSU comparison:** "Hvorfor?" can also show what the same money would earn in BSU. This counts as an "if you had chosen differently" line, which is on the cut list (PRD §4.4, the in-play lines), and the moment works without it.

### Tips from the game

Decided on 2026-11-03. Some events carry a short, general, pre-written tip that the player is free to ignore. A tip is about the situation in the game and isn't personal advice, which the brief rules out. It should sound like a tip rather than a lecture.

### UJ-4: card warning, family help, moped, and car licence

Decided on 2026-11-04.

**A warning comes before a crisis.** A first card for ages 18-20 usually has a limit of NOK 5,000-10,000, and 10 hours a week at NOK 195.04 pays NOK 8,452 a month, so a new card rarely pushes debt above 3× income on its own. Instead, the game warns the player once a card bill isn't paid in full and interest starts, and the player decides whether to act. With a NOK 10,000 limit, the 3× income trigger is out of reach on a 10-hour wage (3 × NOK 8,452 = NOK 25,356), so in UJ-4 only the missed minimum can start a crisis. *Superseded 2026-11-05 (M4): the trigger now uses net debt and wages, with a NOK 5,000 floor. The UJ-4 result holds (see "UJ-4 month by month").*

**What the card costs.** The small cost in worked example 4 comes from the small amount, not the rate: 22.6% a year is a normal card rate (SSB; the market's effective rates run from 20% to 30%). At a small balance, the NOK 300 minimum pays the debt off quickly. Interest is charged every month, so the game shows both this month's interest and the total cost of paying only the minimum. Under rule 5:

| Card debt | Interest in month 1 | Months to pay off at the minimum | Total interest |
|---|---|---|---|
| NOK 3,200 (worked example 4) | NOK 60 | 13 | NOK 406 |
| NOK 8,400 (about one month's wage) | NOK 158 | 41 | NOK 3,645 |
| NOK 10,000 (top of a typical first limit) | NOK 188 | 51 | NOK 5,508 |

UJ-4 shows the cost for the player's own balance. The figures use the 3.5% minimum in rule 5 (decided on 2026-11-05), with monthly interest rounded under rule 2. Compared with 3%, it changes the figures only for balances above about NOK 8,600, where 3.5% is more than NOK 300. At 3%, NOK 10,000 took 53 months.

**Family help.** Family can give or lend money, but mostly as a loan that has to be paid back, so the player learns from it. It's not always on offer: in the survey, 36% had an unexpected expense that was hard to pay, and about half of them got family help (17% of all respondents). So roughly half the time, the player has to find another way. Sometimes family can cover only part of the amount.

**Moped.** As first decided, the player has a moped from age 16, either bought or received as a gift. It costs fuel, repairs, and insurance, and the parents may pay part of the insurance. Its resale value drops with the time owned (rule 14), and tracking actual use comes later. Prices should follow the real market. In the MVP, the parents' share of the insurance is random. Once the AI game master is added, the gift offers and the parents' share can be based on real data. *Superseded 2026-11-05 (Team decisions on Dahl's proposals): owning a moped is a choice, with occasional gift offers (FR-29).*

**Car licence.** By 18 some players get a car licence as a gift from their parents. The gift is random, and a player without it can pay for the licence at a real price. With a licence, the player pays for fuel when borrowing the parents' car. This changes brief Scope Out #5, which listed the driving licence as a later step; the brief was updated on 2026-11-04. If the moped licence is in, the car licence is in too, so there's more to play.

**How to build it.** Accepted on 2026-11-04. Each addition reuses something the engine already has, so the only really new thing is an owned moped.

| Addition | Built as |
|---|---|
| Warning before a crisis | One extra check and one event. It's the core of UJ-4 and fits the LK20 aim on reflecting about credit cards |
| Fuel and insurance for the moped, fuel for the car | Transport costs, which the engine already has as fixed costs |
| Moped repairs | Unexpected expenses |
| Family loan | The existing loan rules at 0% interest |
| Moped resale value | Drops by a fixed share per year owned; tracking actual use comes later |
| Car licence as a gift | One event |
| The moped in the room | One of the room layers, so it's gone once it's sold |

If time runs short, cut in the order in PRD §4.4. The warning, the moped, and selling it stay, because UJ-4 depends on them.

### UJ-5: no student loan, Markus's goal, and the ending

Decided on 2026-11-04.

**No student loan in the MVP.** Markus takes a job after upper secondary school and saves towards a flat. A student loan would add complexity that doesn't pay off within a game that ends at 20:
- At NOK 15,488 a month (Lånekassen basislån 2026-27), his debt passes 3× a part-time wage within two months, which starts a crisis month. *Superseded 2026-11-05 (M4): written against the trigger as it stood on 2026-11-04; the debt trigger now uses net debt and wages, with a NOK 5,000 floor (FR-32).*
- It blocks the debt-free goal.
- A player could borrow the full amount and save it to reach a savings goal.
- Interest and repayment only start after studying, so the game would teach little from it.

**For the education step later:** the game has to make clear that a student loan while studying isn't bad, and isn't the same as credit card debt. It has no interest while studying, and repayment starts only after the degree.

**Markus's life goal.** He chose saving for something big in UJ-1, with a flat as the big thing. A 15-year-old picks what he wants rather than "debt-free", and choosing the flat means the card debt at 18 puts his goal at risk. In the second round he goes for saving for something big or for being debt-free with a buffer, and chases money at the cost of his wellbeing, which gives the hollow win.

**"If you had chosen differently" on the ending screen.** These lines stay for the three choices that mattered most, and only those three can be opened. The lines in "Hvorfor?" during play, including the BSU comparison, are on the cut list (PRD §4.4). See "The ending screen" for the line types.

**Comparing playthroughs: later.** For now the ending shows a summary of the playthrough and the tips. Comparing one playthrough with the next is a candidate for a later step.

### Team decisions on Dahl's proposals

Decided on 2026-11-05.

| Decision | Why | Now in |
|---|---|---|
| No tobacco or alcohol choices for now | Research found them probably allowed, with conditions, but their effect on young players is unknown and can't be tested in playtests with 18-20-year-olds | NFR-8 |
| Card minimum of 3.5%, min NOK 300 | Matches Bank Norwegian, and DNB also uses 3.5%. Cards with limits up to NOK 30,000 fall outside utlånsforskriften, so this is about realism | Rule 5 |
| The card minimum is calculated on the balance before the month's interest | Keeps the figures for NOK 10,000: a NOK 350 first payment, 51 months, and NOK 5,508 in interest. Calculating it after interest gives NOK 5,437 at 3.5% (#38) | Rule 5 |
| Account deletion in the game, with the current password and no undo | The game stores email addresses of players as young as 15, and the privacy review (#24) recommends it. Requiring the password stops someone else deleting the account on a shared PC | FR-44 |
| The player chooses to buy a moped, with occasional gift offers | A random draw between buying and a gift could make saving up pointless, which works against UJ-3 | FR-29 |
| The car licence gift is random, and a player without it can pay | Gives a large, real money choice at 18 | FR-30 |
| All family gifts stay | They are no longer on the cut list | PRD §4.4 |
| Family loans don't count towards the 3× income crisis trigger (now the debt trigger in FR-32) | A teenager with no income would otherwise go into crisis from any loan | FR-27 |
| A hollow win shows at least one choice that hurt wellbeing | A kroner ranking alone may not show why wellbeing ended up low | FR-42 |

### Minigames

Decided by the team, as Dahl reported on 2026-11-05 (`.memlog.md`). The game gets small minigames along the way, to make it more fun. Not all of them are defined yet. The example so far is the licence: to take it, the player plays a game where they drive a route and have to follow some rules.

This replaces "the licence is a payment only, with no exam or driving" from 2026-11-03. See FR-28, FR-30, and D10. A minigame is the first thing in the game the player does with skill rather than by choosing, and it runs on the device, so FR-51 sets how its result reaches the engine. Dahl added on 2026-11-05 that the team sees minigames along the lines of the driving test for the licence, so the MVP's minigames are for the licences. *Superseded 2026-11-05 (independent review): the driving game is turn-based and judged by the server (FR-51).*

**Moved to V2 (2026-11-23, #51).** The team decided that minigames are V2: they try to build the driving game once the MVP is ready. Until then the licences are a payment only (FR-28, FR-30), D10 drops its sentence about the game, and OQ-16 waits for V2. The reason is the schedule: no code existed on 2026-11-23, and the driving game needed its own epic and content model.

### Decisions from the PRD review

Proposed by Dahl on 2026-11-05 and accepted by the team, as Dahl reported the same day (`.memlog.md`). The review is `review-2026-11-05.md`, and the full reasoning and alternatives are in `review-2026-11-05-solutions.md`. Dahl chose M4, M5, M6, M8, M12, M13, and G1 one at a time, and accepted the recommendations for the rest.

This table lists the 16 proposals that needed a team decision. Wording in quotes comes from `.memlog.md`.

| Proposal | Decision | Changes an earlier decision? | Now in |
|---|---|---|---|
| M4 | Debt trigger uses net debt and wages, with a NOK 5,000 floor | Yes: "crisis triggers unchanged" (2026-11-04) | FR-32 |
| M5 | Parents pay mobile and public transport until 18 | No | FR-23 |
| M6 | One crisis month at a time, then a 2-month cooldown | Yes: F4 and "2-3 linked choices" reworded | FR-32 |
| M8 | Loss only if a trigger from month 59 is still true in month 60 | Narrows "active at 20" | FR-41 |
| M12 | Choices start and stop monthly everyday costs | No, scope addition | FR-17, FR-23 |
| M13 | In UJ-4, Markus keeps the moped | Yes: "sells the moped, not enough" (2026-11-04) | UJ-4 step 5 |
| G1 | Everyone is born in January | No | FR-12 |
| G3 | Part-time job from 15, up to 12 h a week | Fixes a contradiction in UJ-1 | FR-18, FR-47 |
| G4 | Life goals measured on net position at 20. The final PRD check table later raises the debt-free buffer and moves the experience months | No | FR-9 |
| G5 | Wellbeing is one score. The ending first used the average of months 49-60, and the final PRD check table changes that to months 37-60 | Adds overwork to stress and social life | FR-33 |
| X3 | At least 50 regular events | Yes: "minimum 30" (#19) | FR-17 |
| X7 | Ending ranks by size of kroner effect, with texts by sign | Rewords UJ-5 step 4 | FR-42 |
| X9 | One life at a time, and starting over is allowed after confirming | No | FR-43 |
| K3 | "Stay logged in on this device" box, unticked by default | Brings part of #31 into the MVP | FR-5 |
| K5 | A choice counts only when the server confirms it | Rewords FR-7 (2026-11-03) | FR-6 |
| K9 | Player information, deletion after 12 months, and no tracking | Makes three brief-addendum recommendations MVP requirements | NFR-3 |

The other 41 proposals fix gaps without changing a decision.

### Decisions from the final PRD check

Proposed by Dahl on 2026-11-05 and accepted by the team, as Dahl reported the same day (`.memlog.md`). The checks are `review-rubric.md`, `reconcile-inputs.md`, and `verify-applied.md`.

| Decision | Why | Changes an earlier decision? | Now in |
|---|---|---|---|
| A spending level (low 50%, normal 75%, high 95% of what's left of the wage). Low lowers social life by 2 a month, and high raises it by 2. *Superseded 2026-11-05 (independent review): low is now 60% (FR-23).* | Nothing else absorbed wages: a player who saved nothing until month 54 still reached NOK 166,249 on six months of full-time pay, and UJ-4 relied on a cost level no rule created. It also gives the player a monthly lever for trading money against wellbeing | Adds to M12, which stays. Dahl first chose event-started costs over a spending level, but those alone can't absorb a wage with about five choices a year | FR-23 |
| Debt-free buffer raised from NOK 50,000 to NOK 100,000, and a careless run must miss goals 1 and 2. *Superseded 2026-11-05 (independent review): goal 2 is now NOK 30,000 at each month-end 49-60 (FR-9).* | The buffer was reachable in two months of full-time pay. The earlier check tested only that goals weren't too hard | Changes the G4 default | FR-9 |
| Unlocked options stay open in the money view (FR-48), and a quiet month waits for a tap (FR-49) | Milestones came once and events never repeated, so a player who couldn't afford the licence in month 13 had no second chance, which contradicted UJ-3 | No | FR-48, FR-49 |
| Ending wellbeing uses months 37-60. *Superseded 2026-11-05 (independent review): the window is now months 19-60 (rule 12).* | With months 49-60, a player who worked 40 h a week for years could ease off in the last year and end at 55, a real win. With months 37-60, the same run ends at 41, a hollow win. Markus in UJ-4 stays at 60 or above | Changes G5 | FR-33 |
| Crisis events are written per trigger and age and can repeat, and a third step ends the crisis month (FR-32) | About 10 crisis events can't cover about 8 crisis months with no repeats, and nothing ended a crisis month if no choice cleared the trigger | No | FR-32 |
| The experience offer moves to months 44 and 56, and a pushed-out summer job stays open until its July pay month | Two required events landed in June for goal-3 players, and a summer job offer pushed out of June could arrive after the July it pays in | Moves the months in G4 | FR-9, FR-46, FR-48 |
| Playtest records that survive deletion, only in the playtest environment (FR-50) | FR-43 deletes the playthroughs the metrics count | Exception in NFR-3 | FR-50 |
| Four more cut steps, and dates set by the team (OQ-13) | The old cut list removed no feature with real build cost, and the lecturer asked for "en minimal versjon som sikkert kan bli ferdig" | Adds to the cut list | PRD §4.4, OQ-13 |
| OQ-6 blocks the first playtest, and OQ-11 is widened and blocks epics. *Superseded 2026-11-13 (PRD §8): OQ-6 is closed for the school project, and OQ-11 blocks nothing.* | Real email addresses first arrive with the playtest, and the project has no go-live. If the course requires AI in the app, architecture and epics change | Narrows "privacy questions don't block" (2026-11-03), which still holds for the MVP and the PRD | PRD §8 |

### Decisions from the independent review

Dahl asked Claude on 2026-11-05 to decide on the findings from the independent review (`review-2026-11-05-independent.md`), and the team reviews them in PR #52. Every finding's outcome is in `review-2026-11-05-independent-solutions.md`. The figures come from a month-by-month simulation. Where a row disagrees with an earlier table, this one applies.

| Decision | Why | Changes an earlier decision? | Now in |
|---|---|---|---|
| Spending is a share of the wage after tax, with costs on top. It can't take the account below zero or draw on savings | With the old base, spending absorbed most costs: NOK 12,000 of costs lowered net savings by only NOK 620 on high, so event-started costs and the moped barely mattered. Now the same costs lower net savings by NOK 12,340 on normal, and cause links and FR-39 tell the truth. A 3-month hold was tested and dropped, because it isn't needed at 60% | Changes the spending base from the final check | Rule 16, FR-23, FR-45 |
| Low spending is 60%, not 50%, and the reference run works 10 h a week, not 8 | At 50%, the careless run (21a) built 86% of its final NOK 96,365 in its last six months on low (NOK 83,311 in months 55-60), and small changes took it past the target. With 60%, every careless variant ends at or below NOK 88,995, while the reference run with expenses ends at NOK 106,928. A household contribution from month 55 was tested and dropped: it adds a mechanic with no source, and it hits the reference run as hard | Changes the shares from the final check | Rule 16, examples 20-21 |
| Ending wellbeing uses months 19-60. A social life below 20 raises stress, and high spending gives no social bonus while interest is charged | With months 37-60, working 40 h a week until month 36 and then easing off was still a real win. Now it ends at 39. Permanent debt on high scored the same as a debt-free player on normal. Saving at 25 h on low all the way now ends at 50, close to the boundary, and on 10 h a saver ends at 57, which stays a real win | Changes the window from the final check | Rule 12, FR-33 |
| The limit of 25 h a week stays, shown in the hours control | Scaling the penalty adds a formula for little teaching value, and a visible limit explains the drop. It remains a cliff: 25 h gives 68 and 26 h gives 41 | No | FR-47 |
| Goal 2 needs NOK 30,000 of available money at the end of each of months 49-60, and no debt at 20 | With a NOK 100,000 buffer, everyone reaching goal 2 also reached goal 1. This one is different in kind, and six good months can't reach it | Changes the buffer from the final check | Rule 13, FR-9 |
| Goal 3 needs the purchase by the end of month 56. One offer in month 44, then open in the money view | Buying and not buying passed or failed the goal test the same way, so the offers and events changed nothing. Two offers broke "no repeats" and FR-43's limit at 50 events | Changes goal 3 and the months from the final check | Rule 13, FR-9, FR-18 |
| No consumer loan in months 59-60 | A loan could clear the below-zero trigger and turn the loss into a win | No | Rule 6, FR-25 |
| The driving game is turn-based and judged by the server. It stays on the cut list, with "payment only" as the fallback, and the gift licence needs no game | A real-time game would let the device report its own pass, break NFR-7 and FR-7, and clash with WCAG AA. This keeps the route and the rules from the team's idea, and it's much cheaper to build. A real-time game can come in V2 | Narrows FR-51. Dahl described a game where the player drives a route and follows rules, so the team should check it still matches | FR-51, §4.1 |
| Car fuel is a cost the player starts or stops, and a licence opens car events | Half of players got a recurring cost they never chose, and the licence gave nothing | Settles part of OQ-8 | FR-23, FR-30 |
| Early payoff for family loans and payment plans, and a crisis month rechecks its triggers when it opens | A player with cash could lose goal 2 for lack of a button, and a player could get a crisis for a problem their wage had already fixed | No | FR-45, rule 8, FR-32 |
| Half of the events before 18 have two options with no cost | A player with no money got a first session of locked options. Pocket money stays in V2 | No | FR-17 |
| The AI driver (the AI game master in "Ready for V2") stays in V2, and the team doesn't wait for the lecturer's answer | Decided by the team, as Dahl reported on 2026-11-05. The PRD is updated if that changes. So no fallback is written, and OQ-11 no longer blocks epics | Changes OQ-11's blocker from the final check | §8 |

### Example purchases in the month summary

Decided by Dahl on 2026-11-05 (`.memlog.md`). The spending level is a percentage, but the most common regret in the survey is small purchases that add up, such as snacks and takeaway. So the month summary names a few example purchases next to the total. This adds some writing and no new rules, and it isn't in the worked examples, because it changes no figures (FR-23).

### Pocket money and V2

Decided by the team, as Dahl reported on 2026-11-05 (`.memlog.md`). Pocket money, and earning it, goes in V2, for example through minigames.

In the survey, 68% get money from parents or pocket money, so the MVP differs from many players' lives here: a player with no job has no income before 18. D23 tells the player. M5 had already left pocket money out, because it had no sourced figure.

### Four game areas: more game, less quiz (2026-11-10)

Decided by the team, as Dahl reported on 2026-11-10 (`.memlog.md`). The change came from the team's prompt and the UX concept sketches for a calendar, a job, a phone, and money. The full proposal, with the options weighed, is `revision-proposal-2026-11-10-game-loop.md`.

| # | Decision | Why | Alternative rejected |
|---|---|---|---|
| P1 | Activity slots come from free time (rule 12), ÷ 20, at most 4. Hours stay the only source of pay and free time | Pay, tax, free time, and rule 10 stay unchanged. More work means fewer slots by itself | Slots replacing hours. It would rewrite rules 3, 10, and 12, FR-47, and examples 1, 5, 17, and 20-23, and need a second wage path |
| P2 | The player plans the current month. Activities are applied when the player continues, at the end of the choice step | The rule 1 order is unchanged, there's no undo logic, and payment is checked again at the end | Planning the next month. It splits money, payment, and cause links over two months. V2 |
| P3 | Extra shifts are never placed in a slot, and start next month as in FR-47 (one-off shifts, added by #105, are the exception: they take a slot) | This month's income and tax are already calculated when the month opens | The concept's "+500 kr per extra activity slot", now replaced by the engine's own figure |
| P4 | FR-18 offers arrive as messages and open options. 4 active months a year go to story events. Event minimum 40 | Offers stop looking like A/B/C questions, FR-46 loses milestones and push-outs, and the overlap drops from 64% to 51% at N = 40. The 64% was N = 50 with 11 milestone events in 25 active months, and 66% for goal 3 | Keeping milestones as events with 5 active months (1, 3, 6, 8, and 10, chosen so that the June offers fell in active months) |
| P5 | Activities change stress and social life only, capped, and never free time | No double counting with hours | — |
| P6 | "Month plan" in the PRD | "Calendar" is already rule 11 and D17 | — |
| P7 | The ending summary groups activities by kind | Single activities never rank, but together they show small purchases adding up, the survey's most common regret | — |
| P8 | One schema per content type and one selection step (V2 AI seam) | Costs nothing now, and V2 AI can propose content without touching the engine | — |

**Refined while applying (OQ-19):** P5 didn't say how long an activity's effect lasts. A script applying rule 12 showed that lasting effects pile up, because nothing pulls social life back towards a baseline. One free activity in every slot (stress −2, social +4) lifted the 17b money chaser from 34 to 65 and a careful player to 95. That would remove the hollow win. Effects therefore count in their own month only (rule 12, example 26). The chaser then ends at 41, 44, and 37 at worst with the weights of goals 1, 2, and 3 (corrected to 42, 46, and 37 on 2026-11-11, see "Review fixes" below).

**Also decided:** the whole revision goes in, with FR-57 and the activity grouping (P7) at the top of the cut list. *Changed 2026-11-26: the upcoming costs in FR-57 are Core, and only the savings target and activity spend stay on the cut list (PRD §4.4).* Tuning values are starting values under OQ-8. Worked examples 1-23 and the reference runs plan no activities.

**UX concept alignment:** recorded under "For UX" in "Detail for downstream work".

### Sources for the 2026-11-10 revision

Added on 2026-11-11 from saegg1205's branch `docs/prd-sara-endringer`. The revision had two sources: the team's written prompt («Videreutvikle LifeMode PRD – mer spill, mindre quiz») and the UX concept sketches for the four areas. Neither is stored in the repo, so this section records what the PRD took from the prompt. The sketches are recorded through "UX concept alignment" above and "For UX" under "Detail for downstream work".

**The team's prompt, by area:**
- **Whole game:** calendar, job, phone, and money are four parts of one life, not four minigames. What the player does in one place affects the others. The player shouldn't have to answer questions all the time. Instead, the player plans, reaches goals, discovers chances, and lives with the results. In the PRD: §5.5-5.8, FR-52 to FR-57.
- **Calendar:** time is as limited as money. No 30-day calendar to fill in over 60 months. Instead, a limited number of activity slots each month. School and daily duties are automatic, and the player plans only the free time left. More shifts mean more money and less time, and more friends and free time mean better wellbeing and less income. In the PRD: the month plan and slots (§5.5, FR-52, FR-53, P1).
- **Job:** a simple job system where the player applies, gets shifts, and gradually gets better chances. Turning up for shifts can lead to more shift offers later, and frequent overwork raises stress. In the MVP a job can be just a wage, a shift limit, and a few job events, with rules that fit ages 15-20. In the PRD: the job view (§5.7, FR-56), FR-47, and FR-48. Job development over time is V2 (§4.3).
- **Phone:** a simple inbox, not a quiz dressed as a chat, with pre-written messages and no free AI chat. Messages link to other areas: Emma's invitation adds a concert to the calendar, an extra-shift offer updates work, and a due bill is paid through the money system. Some messages are information, some open chances, and some need action. In the PRD: §5.6, FR-54, FR-55, and the message schema. Emma is the friend named here, not in the UX concept.
- **Money:** the engine, not the story or the messages, decides every amount, and the amounts add up exactly. Earning NOK 1,000, spending NOK 550, and moving NOK 400 to savings must match to the krone. The player can set money aside for goals, see upcoming costs, and understand why the balance changed, without a full online bank in the MVP. In the PRD: the money view (§5.8, FR-57), FR-45, and NFR-4.
- **Balance:** calendar and money are the core systems, while the phone and the job make life more dynamic. The phone doesn't always have new messages, and the job doesn't always need a decision. Some months are about saving and planning, others about new chances, unexpected costs, or big life changes. In the PRD: 4 active months a year and quiet months (FR-46, P4).

**The month example, as the team wrote it:**

> 1. Mobilen får en melding. En venn inviterer deg på konsert. Du får en ny aktivitet tilgjengelig.
> 2. Kalenderen oppdateres. Konserten krever én aktivitetsplass. Du har allerede lagt inn flere jobbvakter.
> 3. Spilleren planlegger. Du flytter på aktiviteter for å få plass. Du trenger kanskje å redusere antall jobbvakter.
> 4. Økonomimotoren beregner resultatet. Du får mindre lønn denne måneden, og konserten koster penger. Men du får også en sosial opplevelse.
> 5. Neste måned begynner. Sparepengene, trivselen og kalenderbeslutningene videreføres. Tidligere valg kan påvirke fremtidige muligheter.

**How UJ-6 differs from the example:**
- **Persona and figures:** Markus, his hours, the car licence target, month 35, and all amounts are the PRD's own, taken from worked examples 24-26 (R1, R2).
- **Shifts:** in the example the player places shifts in the calendar and cuts them to get less pay this month. In the PRD, extra shifts are never placed in a slot, and hours change from the next month (P3, rule 10); only one-off shifts take a slot (#105). Markus therefore sees in the job view what ending the extra shifts would give from December, and keeps them.
- **What carries over:** savings and the month's wellbeing score carry over. An activity's effect on stress and social life counts in its own month only (rule 12, decided 2026-11-11). The player plans one month at a time, and planning the next month is V2 (P2, §4.3).

**Not taken from that branch:** it solved the same contradiction as R1 and R2 (Markus saving for the moped licence at 17 although he has had a moped since 16) by moving the concert journey to month 15, with examples 24-26 recalculated for that month, and by renumbering the journeys by age. This PRD keeps the car licence in month 35, which feeds UJ-4 (R1), and keeps the journey IDs stable while ordering them by age (§2.3), so that reviews, issues, and logs keep matching. Its other changes were already here: OQ-19 decided, ending extra shifts, and the wording of UJ-6 step 3.

### Review fixes (2026-11-11)

Decided by sarahnaess, who asked on 2026-11-11 to apply the recommended fixes from `review-2026-11-11-solutions.md` (`.memlog.md`). The team reviews them in PR #59. The review is `review-2026-11-11.md`. These decisions settle what the 2026-11-10 revision left open or contradictory. They are numbered R1-R12 (renamed from D1-D12 on 2026-11-13, so they don't clash with the disclosures D1-D26).

| # | Decision | Why | Alternative rejected |
|---|---|---|---|
| R1 | In UJ-4, Markus paid for the car licence himself at 18, with what he saved from 17 (UJ-6) | It explains why he has no buffer when the card hits its limit, and matches a mother who can't help | Keeping the parents' gift: his savings would then pay the card bill under rule 5, and UJ-4 wouldn't happen |
| R2 | UJ-6 is in November (month 35), a quiet month | October is active, and UJ-6 is the only journey showing an ordinary month | October with a highlight event added |
| R3 | The credit card's offer message comes in month 39, and the card opens in month 37 | It matches the UJ-4 trace and keeps month 37 for the car licence | Month 37 |
| R4 | An offer arrives even when the player doesn't qualify yet, and shows what's missing | Offers stay guaranteed, and the condition is part of the lesson | Waiting until the player qualifies |
| R5 | Savings-target progress is the current account plus savings | The missing amount uses the same total, so the two never disagree | The savings account only |
| R6 | No read state for messages, and no unread badges | Nothing new to store or replay | A stored read flag |
| R7 | Invitations repeat, at most once each per in-game year | Supply meets the 0-2 invitations drawn a month without a much larger library | One-off invitations with a minimum of 12 a year |
| R8 | Stress and social life are shown as the usual value and this month's value | Rule 12 is unchanged, and "Hvorfor?" matches the number it explains | Counting this month's activities in the social-life row, which would let activities change carried stress |
| R9 | A "careful player with some free time" run is pass/fail, and targets are tuned once prices exist | Goal 1 was only shown reachable without activities | Lowering goal 1 now |
| R10 | A plan that would set off a trigger asks the player to confirm, and isn't blocked | The player decides, as in UJ-4 | Blocking continuing |
| R11 | The four game areas come right after §5.4, and the money view has its own section | The vision calls them the game itself | Pointers only |
| R12 | A "same as last month" action for the month plan | It keeps 12 plans a session from becoming a chore | Leaving it to UX |

**Checked while applying:**
- **UJ-6 and example 25:** Markus owns a moped, so its insurance (NOK 250) is his own at 17 (FR-23), and example 25 now includes it. For the bank's "three quarters" message to fire in November, progress must pass 75% that month. Example 25 therefore has NOK 500 + NOK 23,500 before the month (73.8%) and NOK 25,920 after it opens (79.8%). The proposal's NOK 24,400 had already passed 75% in October.
- **UJ-4 timing:** a script ran months 35-40 from that state. With NOK 650 of activities a month he has about NOK 31,100 by month 40, and about NOK 34,300 if he plans no paid activities from December. At the catalogue's prices (NOK 919, example 25, 2026-11-29) it's about NOK 29,500 and NOK 34,100, so the conclusion stands. UJ-4 therefore says he paid for the licence "at 18, cutting back on paid activities", with no month. The proposal's "month 39" didn't hold.
- **Example 26c:** a script that reproduces 17b (34, 37, 29) and the old 26c (41, 44, 37) gives 42, 46, and 37 at the real limits (stress −10). The careful player rises from 75 to 85 with goal 1's weights. The old "82-85" wasn't reproduced.
- **Boundary (26d):** with activities at the limits, the 17b run at 26 h on normal spending rises from 41 to 52, and the 25 h run from 68 to 79. The threshold and the activity effects are tuned together (OQ-8).
- **P4 correction:** FR-46 lost milestones, but follow-ups can still be pushed out. One that can't get a month by month 60 is now dropped and reported.

### Finalize (2026-11-11)

Decided by sarahnaess on 2026-11-11 during Finalize, from the rubric review (`review-rubric.md`) and the input reconciliation (`reconcile-revision-proposal-2026-11-10.md`, `reconcile-review-2026-11-11.md`). sarahnaess checked the new figures in examples 25-28 and 26c/d and found them OK.
- **Month-only activity effects are decided** (was OQ-19). They're in FR-33, FR-53, rule 12, and D26. Lasting effects would pile up and remove the hollow win. Effects fading back towards a baseline were also rejected, because they need a new rule, new tuning, and new worked examples before the delivery.
- **What a slot is worth goes to tuning (OQ-8).** With ±10 per activity and a ±15 cap, two activities reach the cap, so slots 3 and 4 add little. The content check reports ending wellbeing at 1-4 slots, and ±5 with a ±20 cap are values to try. The figures in examples 26a-d are unchanged.
- **Low spending and social life:** FR-33 and D26 now say that activities lift only the month, and that the social life that carries over follows events, spending, and hours. Letting a social activity skip the low-spending −2 row is a tuning candidate under OQ-8.
- **Cut timing:** cuts are applied in groups at checkpoints set by the team (§4.4).
- **Ending extra shifts:** running extra shifts can be ended from the job view, from the next month (FR-47, FR-56). The team's month example lets the player cut shifts to make room for an activity, and the change still applies only from the next month (P3).
- **Disclosure D11 fires when the card opens (month 37),** not on the card's month-39 message, because the card can be taken from the money view from month 37. This differs from fix O1 in `review-2026-11-11-solutions.md`.
- **Offers carry teaching:** the credit card and consumer loan offers have a tip and a teaching point (FR-19), as P4 planned.
- **Smaller fixes:** FR-49's month 59-60 warning, the FR-9 reference runs, UJ-3's interest message (FR-55), "eligible" instead of "can be placed" for invitations, NFR-7's list of inputs, NFR-8's "actions, not quizzes", the glossary terms, the §7 targets, and the UJ-4 wording on extra hours.

### Nickname (2026-11-16)

Decided by sarahnaess on 2026-11-16, from the team's decisions in UX round 2 (`ux-designs/decisions.md`).

- **What changed:** the player picks a nickname when creating a user, and messages and game text address them by it (FR-1, FR-54). It is the one exception to "no free text beyond the email address" (§4.2, NFR-3). The avatar still has no name (FR-10).
- **Why:** a message such as «Hei Mak! Konsert lørdag?» makes the game feel like the player's own life, which the design aim in §1 asks for. A name the player picks needs no real name and adds nothing to the login.
- **Rules:** 2-16 characters (configuration), letters including æ, ø, and å, digits, spaces, and hyphens. It needn't be unique and can be changed in the settings. There's no word filter, because no one but the player sees it.
- **Privacy:** the nickname may be a real name, so it's treated as personal data. It's shown only to the player, kept out of the game's own logs and the playtest export (FR-50), deleted with the account (FR-44), and named in the player information.
- **For the architecture:** the nickname is stored on the account, and the server fills it into game text the way it fills in figures, so the frontend never builds game text. This adds a field and a placeholder to the spine. Neither was in the handover list above.
- **For content:** a message that uses the nickname must read correctly with any nickname the rules allow, from 2 to 16 characters.

## Confirmed assumptions (2026-11-05, A-29 and A-30 added 2026-11-11)

| # | Assumption | Where |
|---|---|---|
| A-1 | The goal's target is an amount the game sets, reachable by 20, such as a start on a flat deposit | UJ-1, FR-9 |
| A-2 | UJ-3 takes place some in-game months after the first choice | UJ-3 |
| A-3 | A full-time job is available from month 55, at age 19 | UJ-5, FR-20 |
| A-4 | In the ending, the advice consists of general, pre-written tips | UJ-5, FR-42 |
| A-5 | A replay means choosing a goal again and drawing a new pengegave | UJ-5, FR-43 |
| A-6 | The email address is used only for login and recovery, and is never shown or used for marketing | §5.1 |
| A-7 | A reset link works once and expires | FR-3 |
| A-8 | Changing the password requires the current one | FR-4 |
| A-9 | The player can log out | FR-5 |
| A-10 | Every choice is saved as soon as it's made | FR-6 |
| A-11 | A device showing older progress can't overwrite a newer choice | FR-8 |
| A-12 | With no connection, the game accepts no new choices | FR-8 |
| A-13 | The goal can't be changed during a playthrough | FR-9 |
| A-14 | The avatar is picked from preset looks, with no free text. The nickname belongs to the account (FR-1) | FR-10 |
| A-15 | The player can carry straight on into the next year | FR-15 |
| A-16 | An automated check enforces the event schema | FR-17 |
| A-17 | Tax uses the character's age in the game and fixed 2026 rates | FR-21 |
| A-18 | A card needs a steady wage, and the first limit is NOK 5,000-10,000 | FR-26 |
| A-19 | A family loan is repaid in monthly instalments | FR-27 |
| A-20 | Owning a moped requires the moped licence | FR-29 |
| A-21 | The card warning comes back each time interest starts again | FR-31 |
| A-22 | F10 accepts a system cause | FR-36, §7.3 |
| A-23 | The disclosed simplifications are a requirement | FR-40 |
| A-24 | GitHub Actions runs the tests on every pull request | NFR-9 |
| A-25 | Completion and the quiz are measured across sittings | §7.1 |
| A-26 | F5 moves to V2, with the AI. Settled by the team 2026-11-22 (#39) | §7.3 |
| A-27 | The new rules get worked examples and unit tests | NFR-4 |
| A-28 | Deleting an account requires the current password and can't be undone | FR-44 |
| A-29 | The first reference run and worked examples 1-23 plan no activities | FR-9 |
| A-30 | In UJ-6, Markus pays his own moped insurance at 17. Moped fuel is charged only in April-October (rule 14, from 2026-11-13), so UJ-6's November has none | UJ-6, brief example 25 |

### Edge-case decisions (#123, 2026-11-29)

The readiness review on 2026-11-23 found 44 edge cases in Rule Set v1 and the PRD that two developers would solve differently (#123). Each one is decided here, with the simplest rule that fits the PRD, the spine and the worked examples, keeps money in whole kroner and can be explained to a 15-year-old. The rule itself lives where the last column says, and this table is the record of why. Items 3, 4, 6, 7, 25, 28 and 29 were already settled in the stories, so the table points to the text that settles them. The group approves or changes the decisions in review.

| Item | Decision | Why | Written into |
|---|---|---|---|
| 1. One-off shift hours and rule 12's free time | A one-off shift's hours don't count in free time or the slot count. The evening it takes is its only cost | FR-47 already says the shift has no wellbeing effect of its own. Counting its hours as well would make the player pay twice, and placing a shift could change the slots it sits in | Rule 12; FR-47; WE 29d; Story 6.7 |
| 2. Worked example 29 | Added: pay rounding, the rate in the month worked, a December shift taxed in January, the grunnskole and 173 h caps, months 59 and 60 | The answer key for Story 6.7's engine tests. It builds on example 20, so the year-4 tax can be checked against a figure the team already has | Rule Set WE 29; Story 6.7 |
| 3. One-off shift pay rounding | Settled: rounded once when the shift is placed, stored, and paid as stored | Already settled in the stories | Story 6.7 («rounded once when placed»); FR-47; AD-6; WE 29a, c |
| 4. The rate for a one-off shift | Settled: the rate for the player's age in the month the shift is worked | Already settled in the stories | Story 6.7 («my age's rate in the month worked»); FR-47; WE 29a |
| 5. The tax year of a December shift | The year it's paid: a December shift paid in January counts in the next year's income and tax | FR-47 already taxes a shift in the month it's paid, and Norway taxes wages in the year they're paid out. One rule then covers every wage | Rule 3; FR-47; WE 29b; Story 6.7 |
| 6. One-off shifts and the 173 h check | Settled: a shift fits only within rule 10's weekly limit × 52 / 12 and the 173 h cap | Already settled in the stories | Story 6.7 («only within rule 10 … and the 173 h cap»); WE 29c |
| 7. No one-off shifts in month 60 | Settled: none are offered in month 60 | Already settled in the stories | Story 6.7 («none are offered in month 60»); WE 29e |
| 8. BSU deduction for a BSU closed in the same year | No deduction that December | This is the Norwegian rule (BSU money used for something other than a home loses the deduction), and rule 9 already takes back earlier deductions at the withdrawal | Rule 9; FR-22; Story 3.2 |
| 9. Rule 9's rounding point | 10% of the capped deposits, rounded once under rule 2, then limited to the year's tax. NOK 1,235 gives NOK 124 | AD-6 allows only the rounding points Rule Set v1 names, and one rounding matches rule 3 | Rule 9; Story 3.2 |
| 10. A fixed card payment below a later minimum | The engine pays the larger of the fixed amount and the minimum plus any overdue amount. A fixed amount at or above the balance pays it in full, with no interest | A setting the player chose once should never cause a missed minimum, and so a crisis, on its own. Paying more than the balance isn't possible | Rule 5; FR-26; Story 7.1 |
| 11. An extra card payment above the balance | Refused. The range is NOK 1 to the lower of the balance and what the accounts hold | A negative card balance has no meaning in rules 5 and 8. Early payoff of a loan already works this way | Rule 5; FR-26; FR-45; NFR-7; Story 7.1 |
| 12. A negative current account with money in savings | Savings cover every payment that would take the current account below NOK 0, so it's negative only when savings are empty (tested). A choice can use the current account plus savings, never counted below NOK 0, plus the card where FR-45 allows it | One formula for the view and the engine, so «Mangler … kr» always matches the refusal | FR-45; Story 3.4 |
| 13. Progress below 0 | Progress is clamped to 0-100% for the savings target and goal 1 | A negative percentage means nothing to the player. Story 3.6 already clamps the life-goal bar | FR-57; Story 9.5 |
| 14. A bank message exactly at a threshold | Reaching a threshold counts as passing it, compared on the exact amounts | Progress stops at 100%, so with "above" the 100% message could never be sent | FR-55; Story 5.2 |
| 15. The loss rule when month 60's crisis is skipped | Only the ends of months 59 and 60 count, for the same trigger. The check when month 60 opens decides only whether it's a crisis month | The plain reading of rule 8 and FR-41, and the month-60 warning already says this | Rule 8; FR-41; Stories 4.4, 7.5 |
| 16. A cooldown and «Krise i <måned>» | During a cooldown the crisis check names the first month a crisis can start, and continuing asks to confirm only when the next month can be a crisis month | The game shouldn't warn about a crisis that can't come | Rule 8; FR-32a; Story 7.5 |
| 17. Quitting with placed shifts or a pending hours request | Quitting takes effect from the next month. Placed shifts stay and are paid. A pending request is cancelled, and an open offer lapses | Work done is paid, as in real life, and an answer about hours in a job the player has left would mean nothing | FR-47; Stories 6.3, 6.7 |
| 18. ±2 h steps across the limit or the floor | An offer stops at the limit or the floor (37.5 h → 39.5 h → 40 h; 5 h → 4 h). The answer is no only at the limit or the floor | Full-time can reach 40 h, as FR-47 promises, and never goes above rule 10 | FR-47; parameter row «Hours offers»; Story 6.6 |
| 19. The summer job after a change in June | Until July's income step, the cap is checked again with July's hours as they stand whenever the player tries to take it | The cap is the only reason the job was blocked. Once the player has made room, it shouldn't be | Rule 10; FR-47; Story 6.4 |
| 20. The exact form of × 52 / 12 | Multiply first and divide by 12 last, once, and compare hours in twelfths, never rounded hours | Every build then gets the same figure, with no 51.999… h | Rule 10; Story 6.3 |
| 21. The first instalment of a loan taken mid-month | At month M+1's debt step, for consumer loans, family loans and payment plans | Month M's debt step has already run, and worked example 18g already computes it this way | Rule 4; FR-25; FR-27; Stories 7.3, 7.4 |
| 22. A family-loan instalment the accounts can only partly cover | None of it is paid that month: the whole instalment moves to the end, and stress rises once | Rule 4 and worked example 8 already move "that instalment". Never splitting one keeps the schedule easy to follow | Rule 4; FR-27; Story 7.4 |
| 23. Quotes when no loan is possible | The view has no quotes and says what's missing. A quote request gets the same refusal as taking the loan | One eligibility function and no new codes, so the sheet and the action never disagree | FR-25; Story 7.3 |
| 24. The steady-wage window | Wages paid at the income steps of this month and the two before, with a shift's pay in the month it's paid | Rule 8 already says this. The glossary now says it too, so the card, the loan and the trigger read the same months | Rule 8; PRD §3; FR-25; Story 6.3 |
| 25. AD-9's wording on money arriving in a crisis month | Settled: money arriving goes first to a negative current account, then to overdue card minimums | Already settled in the stories | Story 7.7 («money arriving goes first to a negative current account and then to overdue minimums»); rule 8 |
| 26. Parameter rows that were missing | Eight rows added: the pengegave (steps of NOK 1,000), active months, job hours, hours offers, one-off shifts (up to 2 a month), the 3× multiplier, unexpected expenses, and the parents' share of the moped insurance (a 50% chance that they pay half) | The engine never supplies a default for a game figure (AD-7). The new figures are marked Tuning, for the playtest to adjust | Rule Set parameter table |
| 27. The month-1 order | The year-1 unexpected expense is never drawn in month 1 | The pengegave then always comes first, with no extra ordering logic | FR-24; parameter row «Unexpected expenses»; Story 3.5 |
| 28. A start while a life is active | Settled: refused with the matching code, nothing saved | Already settled in the stories | Story 2.2 («or an active playthrough already exists … it is refused») |
| 29. A regular option whose effect conflicts with the state | Settled: an option is possible only if every effect is possible on the state before it | Already settled in the stories | Story 2.5 («possible only if every effect's `possible(state, effect, ctx)` is true») |
| 30. `plan_version` on place and remove | Every plan action carries it, and a stale one gets `409 plan_changed` | It reuses continue's check, so a device with an old plan can't change the wrong evening | FR-49; NFR-7; spine AD-4, AD-18; Solution design; Stories 2.6, 6.1 |
| 31. «Same as last month» with fewer evenings | Placed in last month's order until the evenings run out. The rest are listed as not placed | Predictable, and the player sees what didn't fit | FR-52; Story 6.1 |
| 32. A frozen template that gains a placeholder | A template's placeholder names count in the fingerprint, so CI fails | It reuses the fingerprint gate, with no new check | Story 10.3 |
| 33. An item id removed from an unfrozen version | Allowed with `cli clear-game-data` where playthroughs use that version. A state that still names the id fails with one named error | Only development and pre-freeze states are hit, so a loud error is enough, with no upgrade code | Story 2.1 |
| 34. Month totals after a mid-year schema upgrade | Months closed before the upgrade show as unknown, and the year so far counts from the first month with totals | The same approach as Story 3.6's partial window for goal 2 | Story 4.2 |
| 35. `too_long` field codes | A nickname over 16 characters or a password over 128 gets `too_long`, with the maximum in the message | The spine already limits passwords to 128 characters but gave the refusal no code or text | FR-1; spine AD-13; Stories 1.3, 1.10 |
| 36. Wrong current passwords | They count as failed logins for that address and network. At the limit logins pause; while paused, a password change or deletion gets `429` and the session stays (changed 2026-12-13, #246; it was: at the limit the session is logged out) | It uses the existing counter and codes. Logging the session out let someone else's failed logins on a shared network (a school NAT) end the player's session, so the group chose `429` with the session kept. The trade-off: a session left logged in on a shared PC can keep guessing at the login form's rate (10 per 15 minutes), where it used to end after the limit; FR-4's "Log out on all devices" and the 30-minute idle logout still apply | FR-4; FR-44; spine AD-10; Stories 1.7, 1.10 |
| 37. Reset links after a password change or «Logg ut på alle enheter» | Both delete every unused reset link | A player securing the account should close every way in | FR-4; FR-5; spine AD-10; Stories 1.4, 1.5, 1.10 |
| 38. «Logg ut på alle enheter» on this device | All sessions are deleted, this one too, and this device shows the login screen | "All devices" should mean all, which is what a player expects | FR-5; Story 1.4 |
| 39. A returning tester and `testers_left` | The count isn't lowered: it counts deletions | FR-50 allows no link from the count to an address. The export still shows a returning tester as the same code | FR-50; Story 10.1 |
| 40. A long nickname in the marker | At most two lines, at the marker size or else the small one, and never cut off | It fits the 27% box at 320 px without hiding the name | Story 2.3 |
| 41. The nickname in the genitive | Not allowed in game text, and the content check fails it | Writing «s» or «'» correctly for every name needs grammar rules. Avoiding it needs none | FR-1; Story 5.1 |
| 42. The sign of the FR-39 line | «mer» or «mindre» by the sign. A difference of 0 gives the pre-written text | The line must never say «mer» when the other choice would have left less | FR-39; Story 4.5 |
| 43. A card-payable activity when the accounts are short | The check pays the planned activities in slot order the way continuing would, and shows «Mangler» only when neither the card nor the accounts work | One function answers for the plan and the engine | FR-53; Story 7.2 |
| 44. A double-submitted account form | The delete form is single-flight and never retried. After a lost response it says «Prøv igjen», and a `401` on the retry means the account is deleted. *Changed 2026-12-06 in herding 4 (#244): only when the one `GET /api/game` after the lost response couldn't decide. If it got `200`, the account was still there, and a later `401` is an ordinary logout. A false «deleted» would break FR-44's promise, while a false «logged out» is only confusing.* | Account requests aren't retried automatically (AD-2). Story 1.10's sheet was already single-flight | Story 1.7 |

**As built (Story 7.5, 2026-12-11), items 15 and 16.** The crisis check reads the triggers on the state after the month's planned payments. In a cooldown it names the first month a crisis can start («Krise i <måned> hvis det fortsatt gjelder da») and continuing asks nothing; it asks («Til banken» first, «Fortsett likevel» second) when the next month can be a crisis month, which month 59's next month always can. Month 60's text («Spillet slutter med gjeld hvis du fortsetter nå») comes only when a trigger true now was true at the end of month 59 too; a trigger new in month 60 shows the band as «Ingen krise på vei», since no crisis comes after it and it gives no loss. A due crisis month whose triggers are all false when it opens keeps a note in «Denne måneden» (a view field, not a result entry), with no stress and no cooldown. The crisis's own event, steps, stress and the recheck after money actions come with Story 7.7. The texts are a `crisis` kind of their own (T-720-T-736), drafts the group may polish.

### Playtest decisions (#82, #125, #126, 2026-11-29)

Proposed on 2026-11-29 for the open points the validation (2026-11-13) and the readiness review (2026-11-23) left to the team. Each is the simplest choice the PRD and the spine allow that keeps the playtest small, safe and measurable. The team approves or changes them in the pull request's review.

| Issue | Decision | Why | Written into |
|---|---|---|---|
| #82 | SM-2's target is a mean gain of at least 1 point of 5, over the testers who took both quizzes | "Higher after" could not fail. One more right answer per tester is the smallest gain that reads as learning in a group of 10-20 | PRD §7.1 |
| #82 | SM-6: the invitation asks only for the first sitting, on the first day of the test period. Play on a later day within the test period, with no reminder, counts as coming back. A tester who starts on the last day is reported separately | Separates the asked-for play from the voluntary return, and fits the window inside a 3-day test (F14) without lengthening it | PRD §7.1, NFR-11 unchanged |
| #82 | The 2-minute target runs from creating the user to the first confirmed real choice, in server time, in both SM-10 and FR-11 | The server can measure it with no tracking in the browser (NFR-3), and FR-50 already measures from there | PRD FR-11, §7.1 |
| #82 | The after-quiz, written explanations and survey go to every tester when the test period ends. SM-3 counts testers with an ending, SM-8 testers with a second playthrough | "After the last sitting" is then one moment, and a tester who never reached an ending isn't scored wrong on it | PRD §7.1, rubric |
| #82 | The team holds the playtest data. One team member, the playtest data holder, is the contact point and keeps the code list, the exports and the form answers | One named person to ask and one to delete, as the validation asked (F9) | PRD NFR-3, addendum "Playtest data" |
| #82 | "Needs no approval" rests on the playtest being a course user test with adult testers, minimal and pseudonymous data, and deletion by the delivery. The course lecturer confirms it before the playtest, and the team records the confirmation | The team can't grant itself an exemption, and the lecturer is the one who can say the course's rules are met | PRD NFR-3 |
| #82 | Story 10.1's record fields are the ones §7.1 needs, each mapped to a metric | The records are built once, before a one-shot playtest | `epics.md` Story 10.1 |
| #299 | FR-50's month-plan time counts only the gaps of at most 10 minutes between the actions from the first change to the plan to the continue; the record keeps per playthrough the lived months with applied activities, those whose activities differ from the month before, the months planned and their seconds, and the invitations received and applied, all counts (2026-12-12) | A break while the plan is open isn't planning, and session length already leaves such gaps out; counts are enough for CM-4's thirds and keep no game content (NFR-3) | PRD FR-50; `epics.md` Stories 6.1, 6.2 |
| #125 | While `PLAYTEST_RECORDS` is on, only addresses on the tester list can sign up; others get `403 sign_up_closed` with a neutral message, before the email-in-use check | The privacy scope rests on only invited 18-20-year-olds taking part, and the playtest site is a public address | PRD FR-50, NFR-3; spine AD-13, AD-15; EXPERIENCE 02; Story 1.8 |
| #125 | The forgotten-password response and `410 reset_link_invalid` carry `reset_by` (`email` or `team`), set from the active email sender. In the playtest the screens say «Ta kontakt med teamet» instead of promising an email | The backend already knows its sender, so no frontend setting can drift from it, and the value is the same for every address | PRD FR-3; spine AD-11, AD-13; EXPERIENCE 04, 29; Story 1.5 |
| #125 | «Nytt passord» is surface 29 in EXPERIENCE, with its used, expired, incomplete and too-short states; UX-DR45 is now a table row | The reset links the team hands out need a specified page to land on | EXPERIENCE; `epics.md` UX-DR45 |
| #125 | NFR-3's player information list is the one source for `/personvern` and the sign-up box: audience, contact, what is stored, what for, how long, deletion, services, what isn't done, the browser note | Three documents listed different contents, and none named a contact point or the audience | PRD NFR-3; addendum "Privacy measures"; spine AD-12; EXPERIENCE Info box |
| #125 | A switch to the Railway Postgres fallback starts with a stopped backend, `pg_dump` and restore, and matching row counts; no switch without a dump | Changing `DATABASE_URL` alone would start the testers on an empty database and lose the records | Spine AD-14; Solution design; Stories 10.2, 10.6 |
| #126 | The playtest always runs frozen. The content freeze is the pull request that opens the playtest, merged by the core checkpoint | An unfrozen library can change under running playthroughs (NFR-4). The core checkpoint is already the last day before the playtest, so no new date is needed | PRD §4.4, FR-58; spine AD-7; Story 10.3 |
| #126 | Playtest-minimum gate: if the library is short, the freeze lists the missed size and variety gates as `waived_gates` in the manifest, and the report names them. The gates that keep the game correct and playable can't be waived | The freeze PR can always go green, so the playtest starts as §4.4 promises, but never on a broken game. Correctness gates are the ones a tester would notice; size gates only lower variety | PRD §4.4, FR-58; spine AD-7; Stories 8.11, 10.3 |
| #126 | Tuning values are due 3 days before the content freeze | Tuning on the freeze day left no time to fix the gates it breaks, such as goal reachability, which passed by only NOK 488 before the catalogue and by about NOK 2,200 with it (#48) | PRD §4.4; Rule Set v1 status note; Story 10.3 |
| #126 | Event authoring starts now, owned by a content lead named in the sprint status, at about 25 events a week (regular and crisis together), and tuning runs on the drafts. OQ-3 holds back only moped and car events | Authoring and tuning waited on each other. About 50 events in two weeks spreads to roughly 6 per team member a week | PRD §4.4, §8 OQ-3; spine Deferred; Epic 8 notes |

### Content and figure decisions (#57, #43, #48, 2026-11-29)

The team asked Claude to choose and justify a solution for each open point in #57, #43 and #48, and approves them in PR review. Prices were read on the dates given in the sources. A decision reaches downstream work through the files in the last column.

| Issue | Decision | Source / why | Written into |
|---|---|---|---|
| #57 | Activity catalogue v1: 7 basic activities (3 free, no flags, ages 15-20) and 15 invitation activities, each with a kind, a price, a dated source, and starting effects within ±10 (OQ-17) | Every price above NOK 0 has a citation: Oslo kommune, Film & Kino, Lucky Bowl, DNT, SIFO, Fresh Fitness, Escape Hunt, Øya, concert listings and chain prices. Seasonal activities and those with no first-hand price (laser tag, LAN, Tusenfryd, skiing) were dropped, because the schemas have no month field. Example 26's effects are kept, so it stays valid | `activity-catalogue.md` (brief folder); Rule Set v1 "Activity prices"; PRD OQ-17 |
| #57 | Concerts split: a club concert (NOK 400, 18+) and an arena concert (NOK 750, all ages) | The Oslo clubs have an 18 age limit (rockefeller.no), so UJ-6's concert at 17 is an arena concert | `activity-catalogue.md` |
| #57 | Examples 25, 27 and 28 recalculated with the catalogue's prices instead of a NOK 450 concert and a NOK 200 evening: 25 ends at NOK 1,445 instead of 1,714 and stays past 75% of the target (76.9%); 27's interest share stays NOK 8; 28, with an arena concert at 17 and club concerts from 18, has the line «2 460 kr» instead of «2 335 kr» and ranks by −NOK 2,350 | Recomputed on 2026-11-29 from the rule text with exact decimals and rule 2's rounding, after first reproducing the old figures. They and example 29 were signed off by the group on 2026-11-30 after an independent recomputation by an AI agent, with 0 mismatches (#158, NFR-4) | Brief addendum, examples 25, 27, 28; `activity-catalogue.md` |
| #57 | No «skolearbeid» activity in the MVP | The MVP has no school results or exam months, so the activity would teach that studying is a way to relax, with nothing to show for it. «Slappe av hjemme» already gives free stress relief. Revisit with the education step (§4.3) | `activity-catalogue.md`; PRD OQ-17 |
| #57 | Named friends recur (OQ-18): Emma, Jonas, Amir and Ida send every friend message, as decoration only, with no relationship state. No message may refer to an earlier one | UX already gives Emma her own sender colour and UJ-6 names her. Fixed names cost nothing to build, while a relationship state would need storage and tuning | `activity-catalogue.md`; PRD OQ-18 |
| #43 | Moped distance kept at 300 km a month in April-October (NOK 186 of fuel) | The sources bound it: FINN odometers give about 1,050 km a year, and TØI 2138/2026 gives 5,836 km a year for a light MC, which is faster and used for longer trips. 2,100 km a year sits between, so rule 14 and examples 17a, 22, 23 and the UJ-4 trace stand | Rule Set v1 "Moped and car fuel use"; PRD OQ-3 |
| #43 | Car fuel when borrowing the parents' car: NOK 658 a month (531 km × 6.0 l/100 km × NOK 20.64), down from NOK 991 | TØI 2138/2026 (re-read 2026-11-29): 838 million km a year for drivers aged 18-19, over 131,429 people (SSB 07459) = 6,376 km each. The old 800 km was for someone who owns the car. No worked example uses car fuel, so none changes, and the UJ-4 trace has none from month W, because Markus stopped borrowing the car before it | Rule Set v1 "Moped and car fuel use"; PRD OQ-3 |
| #43 | Moped service is a kind of unexpected expense («Mopedservice», NOK 2,900), drawn only while the player owns a moped, not a yearly fixed cost (OQ-3) | MC Service AS, 2026/27 season (re-read 2026-11-29). As an expense kind it reuses FR-24 and leaves rule 14, examples 19, 22 and 23 and the UJ-4 trace unchanged. The amounts of other moped repairs were sourced on 2026-11-30 (next row) | Rule Set v1 "Moped service"; PRD OQ-3 |
| #43 | Moped repairs, added 2026-11-30: three more unexpected-expense kinds, drawn only while the player owns a moped. «Nytt dekk på mopeden» NOK 1,700, «Nye bremseklosser» NOK 800 and «Ny drivreim» NOK 800. OQ-3 is closed | Each is the part plus workshop labour, rounded to NOK 100. Parts are Norwegian prices from MC Butikken (tyre NOK 899, pads NOK 245, belt NOK 299). We found no Norwegian source with labour prices for these jobs on a scooter, so the labour comes from the Swedish workshop Örebro MC Service (rear tyre 850, pads 550, belt 550, at SEK 1,100 an hour), with the working time priced at the Norwegian NOK 1,100 an hour (Moto Sapiens). Changed the same day from Moto Sapiens's motorcycle labour (tyre 1,700, pads 900, belt 1,500), at the team's request for scooter-specific sources. All three are within the NOK 500-3,000 assumed on 2026-11-12 and below the service, and no worked example uses them, so no example changes | Rule Set v1 "Moped repairs"; research `prices-moped-repairs-2026-11-30` |
| #43 | Big experience stays NOK 60,000 (goal 3, G4) | Interrail youth 2-month pass €620 (CP, from 2026-06-01), NOK 6,581, close to the DSB price used before. The trip still adds up to about NOK 57,000, inside the NOK 51,000-63,000 of the four options. Example 20's goal-3 result stands | Rule Set v1 "Big experience price" |
| #43 | Everyday costs that events start (M12): canteen lunch NOK 637 a month (NOK 49 three days a week), music streaming NOK 139, video streaming NOK 119 | Bjertnes vgs canteen prices (January 2026), Spotify Norway and Netflix Norway (all seen 2026-11-29). UJ-4's school lunches are before month W, so the trace is unchanged | Rule Set v1, new row "Everyday costs started by events" |
| #43 | The spending levels (60/75/95%) are kept | SIFO 2026: low at 17 on 10 h (NOK 3,625) is close to SIFO's items besides food (NOK 3,210), and high at 18 on 10 h (NOK 8,029) is about SIFO's whole individual budget (NOK 8,303). Normal sits between | Rule Set v1 "Youth everyday spending" |
| #43 | Class B minimum age needs nothing more: 18, with practice driving from 16 | Already sourced from Statens vegvesen on 2026-11-12 | Rule Set v1 "Class B licence age" (unchanged) |
| #43 | No pocket money figure | #43 doesn't ask for one, and pocket money is V2 (§4.3, "Pocket money and V2") | — |
| #48 | How car fuel is charged: a flat amount (NOK 658) in every month the player borrows the car, all year, at the fixed-cost step. It's card-payable, starts or stops from the next month in the money view, and comes on top of the ticket or the moped's costs | One flat monthly cost reuses the everyday-cost mechanics (FR-23), so the engine needs no distance tracking, which the MVP doesn't have for the moped either. "From the next month" matches the spending level. Keeping the ticket is simpler than a rule that swaps it out, and fits a car the parents also use | PRD FR-30; Rule Set v1 "Moped and car fuel use" |
| #48 | What the car licence gives: the borrowing option, car events (drawn only while the player borrows the car, `borrows_car`), the free invitation «Biltur med venner», and the licence in the room. Nothing else | The independent review found that the licence gave nothing (A15). Each part reuses something that exists: an everyday cost, a flag, an activity and a room layer. A wage or job effect would need new rules | PRD FR-30; `activity-catalogue.md` |
| #48 | Hand check, careful player with some free time (FR-9b): with the catalogue, about NOK 115,600 at 20 and about NOK 102,200 with a NOK 2,500 expense each June, so goal 1 passes by about NOK 2,200 (before: NOK 488). The lowest available money in months 49-60 is about NOK 58,300 with the expenses, far above goal 2's NOK 30,000 | Example 20 minus each month's activity cost grown with savings interest to month 60 (factor sum 64.44 over 60 months). The same method reproduces the published figures for the old café run within NOK 3 (NOK 67,014 exactly). Without «Svømmehallen» at 15-17, the café every month gives about NOK 98,600 with the expenses, which misses goal 1, so cutting the cheap basic activity tips the check | PRD OQ-8 |
| #48 | Hand check, player with no job (example 15) who plans the cheapest paid basic activity each month: about NOK 9,400 left at 18, so never below NOK 0 before 18, and below NOK 0 around month 51 once mobile and transport start, against month 57 without activities | Same method, from the NOK 10,000 pengegave in savings | PRD OQ-8 (note), example 15 unchanged |
| #48 | Hand check, wellbeing boundaries: the catalogue's best free basic pair is worth about a third of the effect limits (about 3.5 against 10.5 wellbeing points a month). Scaling example 26d, the 26 h run ends at about 45, still a hollow win, and the 25 h run at about 72. The money chaser stays below its 26c figures (42, 46, 37) | 26c and 26d use activities at the ±10 limits, which bound any catalogue inside them. The content check's report gives the exact figures | PRD OQ-8 |

**Remaining for #48.** The seeded-run check with real event costs can't be done until events are written, so it stays with the content epic: Story 8.11 runs the careless, careful and reference runs on every pull request, and Story 10.3 sets the tuning values before the freeze. Still open there: the goal targets and the wellbeing threshold with real event costs; what a slot is worth (±5 with a ±20 cap is the candidate); whether a social activity skips the low-spending −2; and the moped repair amounts (`[needs source]`). The hand checks above are estimates, and the content check's figures replace them.
