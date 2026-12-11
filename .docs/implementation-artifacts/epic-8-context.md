# Epic 8 Context: Moped, lappene, rommet og hele innholdet

<!-- Generated from planning artifacts (recompiled 2026-12-11, after Story 8.3). Regenerate with compile-epic-context if planning docs change. -->

## Goal

Make the player's belongings real and visible, and fill the game with its full content. A player takes the moped licence, buys, owns and sells a moped (or gets a used one as a gift), gets the car licence as a gift or by paying and borrows the parents' car, and sees all of this as layers in the mirror's room. The epic then writes the full event library for all five in-game years (ages 15-19) with tips, and adds the CI content check that plays seeded runs on every pull request, so a content or config change can't silently break the rules. Belongings show what owning something costs over time; the library and the check make the game playable end to end with zero AI calls.

## Stories

- Story 8.1: See my belongings in the room
- Story 8.2: Take the moped licence
- Story 8.3: Buy, own and sell a moped
- Story 8.4: Get a moped as a gift
- Story 8.5: Get the car licence and borrow the car
- Story 8.6: Play the events of year 1 (age 15)
- Story 8.7: Play the events of year 2 (age 16)
- Story 8.8: Play the events of year 3 (age 17)
- Story 8.9: Play the events of year 4 (age 18)
- Story 8.10: Play the events of year 5 (age 19)
- Story 8.11: Check the content on every pull request

## Requirements & Constraints

- **Tiers:** 8.4 and 8.5 can be cut; the parents' insurance share (8.3), events beyond the 40 minimum and tips can be cut. Everything else is Core. Room: 3 layers in the MVP, at most 6.
- **Room:** one layer per belonging, each with a few states; it always shows every belonging's current state and follows the playthrough's flags (never device state), so it is the same after reload and on every device. Each state has a `text` and a `changed` text, shown as written (no placeholder, year or amount).
- **Licences and moped:** payment only (driving game is V2). Real prices with source and date in config (moped licence NOK 12,000 in three parts that must add up; car licence NOK 32,500; moped new 29,000, used 11,645). Moped licence from month 13, once per playthrough; one moped at a time, only with the licence; paid car licence once, never before the month-37 draw or after a gift.
- **Moped costs (rule 14):** a moped got in month m is first charged in m+1. While owned: insurance (flat NOK 3,000/year, charged monthly, less the parents' share if drawn) plus fuel in the config's fuel months, instead of the ticket, never both. Repairs and «Mopedservice» are drawn only while owned. Resale value = start value × (1 − 15 % × months owned / 12), rounded, floor 20 % (used moped after two years: NOK 8,152). The month after a sale has the ticket and no moped cost.
- **Car:** borrowing costs a flat NOK 658/month on top of the ticket or moped costs, card-payable, started/stopped in the money view from next month; opens car events and «Biltur med venner» (`borrows_car`).
- **Draws stored once:** parents' insurance share (first moped), gift-moped offer (chance per year from config, at most once, only that month), month-37 car-licence gift.
- **Refusals:** every action builds its NFR-7 refusals (game unchanged, current progress returned, short Norwegian message, own test, `null` and omitted tested separately).
- **Content (8.6-8.10):** per year at least 8 regular non-follow-up, flag-free events and at least 6 invitations covering the year. Every regular event has a free option; at least half before 18 have two. LK20 codes valid from 1 August 2026. Plain Norwegian a 15-year-old understands, options as actions, nothing scolds, no tobacco or alcohol, no four-digit year or month name outside the month placeholder. Tips are general, ignorable, no game effect, never personal advice. Library total: ≥40 regular events (target 50-60), about 55 % before 18, ≥8 boomerang pairs, 12-20 invitation activities, every mechanism before and after 18 where allowed, plus LK20 coverage report.
- **Content check (8.11) hard gates:** schemas and fixed-list names; library minimums (events total and per year, activities, offer messages, invitations per year); ≥8 boomerang pairs, ≥3 follow-ups per seeded run on average, mechanism coverage around 18; open-option identity across offer message, money view and job view; at most one active month per seeded run with no eligible event; at most 2 months a year with no eligible invitation; replay variety (random-choice pairs share at most two-thirds of regular events; same-seed pairs with different choices differ in a follow-up); no hollow-win run (money chaser at activity limits, WE 26c) at 50 or above; second reference run reaches goals 1 and 2.
- **Reports (never fail):** free-option share from a NOK 0 run, LK20 coverage, drawn events left per year, dropped follow-ups, ending wellbeing at 1-4 slots, invitations per year, boundary runs in WE 17b and careless run 21c.
- **Run policies:** careless runs (WE 21) ignore every crisis and must miss all three goals; careful runs take the first crisis option that clears the trigger; the reference run (WE 20) reaches all three; the second reference run adds free basic activities and the cheapest paid one once a month. Unexpected expenses come from the run's seed; seeded runs report goal results with and without the paid activity.
- **Freeze:** while the manifest is `frozen: false`, only the schema gate and the open-option gate fail; the rest warn. From `frozen: true` every gate fails, the fingerprint can't change, and only text edits are allowed. The manifest's `waived_gates` (added only by the freeze PR, part of the fingerprint) may waive size and variety gates; the check refuses a waiver for the playtest minimum: schema, open options, goal reachability, hollow win, empty active months, every offer message, a crisis event per rule 8 trigger, and the basic activities.

## Technical Decisions

- **Slice:** 8.1-8.5 in `features/belongings` (backend and frontend); 8.6-8.10 are content only; 8.11 is `shared`: the item check stays in `shared/content` (one function, which nothing repeats; imports no slice), and the seeded runs run from `cli.py` with `registry.build_kernel()`, since they need every slice's registrations. The content check, seed-state check, replay check and month timing gate are the only CI steps that load a play library; worked-example tests read only `config/test-vN`. `content/library/test-v1` is never touched by content PRs.
- **Facts:** `owns_moped` (order 91), `has_moped_licence` (90), `has_car_licence`, `borrows_car` are derived flags declared in `shared/engine/facts.py`, provided by `belongings` from `BelongingsSection` (`moped_licence_month`, `moped` as `OwnedMoped{model, start_value, got_month, choice_seq}`, `parents_pay_insurance`); defaulted fields need no `STATE_SCHEMA` bump. Content may require or block a derived flag but never set it; the check rejects that. `event_flags_set(facts)` feeds selection and the room.
- **Licence:** item `moped_licence` with typed effect `{kind: licence, licence: moped}`, taken via `phone`'s `take_option`, paid on the FR-18 row (`ledger.pay(row="choice")`, savings cover, never the card); offered by M-080 in month 13. Months and prices live only in config `unlock_table`.
- **Moped (as built in 8.3):** bought and sold with `belongings`' own actions `buy_moped{model: used|new}` and `sell_moped{}` (`starts_next_month=False`, choice records of kind `option` on item `moped`; `phone` skips it via `OWN_ACTION_OPTIONS`), refusing `wrong_step` then `invalid_option`. Insurance and fuel are charged in `fixed_costs` order 20 (`pay(row="always")`, `out/costs`, under the buy's cause); `money`'s step 10 charges the ticket only while `owns_moped` is false. Parents' share is draw `moped:parents_insurance`. Selling as a crisis option moved to Story 7.7. Deferred: moped costs in upcoming costs and their own bank labels.
- **Room hooks:** typed effects name derived flags they change via `EffectParams.derived_flags_changed() → frozenset[str]`; `changed_flag()` stays for content flags. A sale or `take_option` adds no result; the layer follows facts on the next view. Open for 8.6: the room doesn't compare before/after state, so a no-op still shows `changed`; when events set `phone_cracked`/`phone_used`, 8.6 stores pre-choice room state per result (state-schema bump with upgrade step).
- **Content as data:** room states `R-NNN` in `content/library/v1/room/`, exactly one per flag combination, with a `picture` key; `room_layers` is `[moped, licence, phone]`. Open options in `options/<option>.yaml`; an offer with no item, or an item with no `unlock_table` row, fails the check.
- **Conventions:** every registration has a unique explicit `order`; update `backend/tests/kernel_order.txt` in the PR that adds one. Money is whole-kroner `int`; balances only through `ledger.py`. Draws only through `shared/engine/draws.py` keyed `(seed, month, key)`.

## UX & Interaction Patterns

- The mirror is the room; no separate room screen. Layers show on look, pengegave, hub, event (dimmed) and result.
- Inline SVG groups `-lag-moped`, `-lag-hjelm`, `-lag-lapp`, `-lag-sprekk`, switched only by the view's room-layer state ids; flat shapes, token colours. Only the artwork is `role="img"`; its text alternative comes from the view and names every belonging. A change is announced and listed in the outcome list.
- Options use the option row: name and price, muted description, «Kjøp» pill or locked with «Mangler … kr», «fra 18 år» or the blocked reason; «Selg» with the moped, which shows its current value in the bank. Player words: «Mopedlappen», «Billappen». The car-licence gift arrives as a family message.

## Cross-Story Dependencies

- 8.1 builds on the shared scene (2.3), hub (2.6) and result list (2.5).
- 8.2-8.5 depend on open options and offer messages (5.4), the money view, fixed costs and unexpected expenses (Epic 3), and the card (Epic 7). 8.3 and 8.4 need 8.2; 8.4 reuses 8.3's rules.
- 8.6-8.10 depend on the content schemas and item check (2.1), selection (2.6) and follow-ups (5.5); they come last because events use jobs, cards, loans and the moped.
- 8.11 needs only the engine and starter set, so it can be built before 8.6; it uses the seed scenarios and CLI (2.9), and feeds the content freeze and tuning (10.3).
