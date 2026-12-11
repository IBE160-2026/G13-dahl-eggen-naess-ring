# Epic 8 Context: Moped, lappene, rommet og hele innholdet

<!-- Compiled from planning artifacts (recompiled 2026-12-11). Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Make the player's belongings real and visible, and fill the game with its full content. A player takes the moped licence, buys, owns and sells a moped (or gets a used one as a gift), gets the car licence as a gift or by paying and borrows the parents' car, and sees all of this as layers in the mirror's room. The epic then writes the full event library for all five in-game years (ages 15-19) with tips, and adds the CI content check that plays seeded runs on every pull request, so that a content or config change can't silently break the rules. Belongings show players what owning something costs over time; the library and the check make the game playable end to end with zero AI calls.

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
- **Room:** one layer per belonging, each with a few states; it always shows every belonging's current state, so several changes in one month all show. It changes right after the choice that changed it, and follows the playthrough's flags (never device state), so it is the same after reload and on every device. Each state has a `text` (what's in the room) and a `changed` text (what just changed), shown as written with no placeholder, year or amount.
- **Licences and moped:** payment only (the driving game is V2). Real prices with a source and a date in config (moped licence NOK 12,000; car licence NOK 32,500; moped new 29,000, used 11,645). Moped licence opens month 13, once per playthrough, and the recap's teaser names its cost; one moped at a time and only with the licence; paid car licence once per playthrough, never before the month-37 draw or after a gift.
- **Moped costs (rule 14):** a moped got in month m is first charged in m+1 and last in its sale month. While owned, transport is insurance (NOK 250/month, flat 3,000/year) plus fuel (NOK 186 in April-October, 0 otherwise) instead of the ticket, never both; this applies before 18 too, while the parents pay the ticket until then. Repairs and «Mopedservice» are unexpected-expense kinds drawn only while owned. Resale value = start value × (1 − 15 % × months owned / 12), rounded, floor 20 % (worked example 19; example 22 shows a moped on the reference run).
- **Car:** borrowing costs a flat NOK 658/month, charged at the fixed-cost step on top of the ticket or the moped's costs, card-payable, started and stopped in the money view with effect from next month. Borrowing opens car events and «Biltur med venner» (both need `borrows_car`); the licence changes no wages, jobs or slots.
- **Draws are stored once:** the parents' insurance share (first moped, 50 % chance of half), the gift-moped offer (drawn offer, chance per year from config, at most once, takeable only that month) and the month-37 car-licence gift (50 %).
- **Refusals:** every action builds its NFR-7 refusals (game unchanged, current progress returned, short Norwegian message, own test, `null` and omitted fields tested separately), e.g. a second moped, a moped without a licence, selling one not owned.
- **Content (8.6-8.10):** per in-game year at least 8 regular events that aren't follow-ups and need no flags, and at least 6 invitations, with age ranges covering the year. Every regular event has a free option; at least half the events before 18 have two. Each item carries LK20 codes valid from 1 August 2026. Plain Norwegian a 15-year-old understands, options read as actions, nothing scolds, no tobacco or alcohol, no four-digit year or month name outside the month placeholder. Tips are general, pre-written, ignorable, have no game effect and are never personal advice. Library total: at least 40 regular events (target 50-60), about 55 % before 18, at least 8 boomerang pairs, 12-20 invitation activities, every mechanism before and after 18 where its rules allow, plus an LK20 coverage report.
- **Content check (8.11):** hard gates and reports as listed in the story. While the library is unfrozen only the schema gate and the open-option gate fail; the rest warn. From the freeze every gate fails, except size or variety gates listed in the manifest's `waived_gates`; the playtest-minimum gates can never be waived.

## Technical Decisions

- **Slice:** 8.1-8.5 live in `features/belongings` (backend and frontend); 8.6-8.10 are content only; 8.11 is `shared` (item check in `shared/content`, seeded runs from `cli.py` via `registry.build_kernel()`, since they need every slice's registrations). No imports between slices, no writes to another slice's state section; a new section with defaults needs no `STATE_SCHEMA` step.
- **Facts and derived flags:** `owns_moped`, `has_moped_licence`, `has_car_licence` (and `borrows_car`) are typed fields owned by `belongings`, declared in `shared/engine/facts.py` (`DERIVED_FLAGS`, `bool = False`) and exposed through one fact provider; `lists.yaml` marks them derived. Content may require or block a derived flag but never set or clear it; the content check rejects that. A fact with no provider takes its default, so the room works before 8.2-8.5. `event_flags_set(facts)` gives the true flags; the selection step and the room read it. `money`'s `fixed_costs` (order 10) charges the ticket only while `owns_moped` is false, from `own_bills_age`.
- **Open options:** licences and the moped are items in `content/library/v1/options/<option>.yaml` (`id`, `version`, `rule` `once`/`one_at_a_time`/`one_card`, `held_flag` (a derived flag, required for `one_at_a_time`), `requires` `{flag, missing}`, `name`, `description`, `action`, optional `tip`, typed `effects`). Months, offer months and price live only in config `unlock_table`, read by `unlocks.py`; an effect that pays or costs money, or sets a derived flag, is refused. `phone`'s `take_option{option}` refuses (`invalid_option`), pays the row's price with `ledger.pay(row="choice")` (savings cover, never the card), and applies the effects through `belongings`' effect handlers. One `OptionView` feeds both the bank's «Kan kjøpes eller selges» and the offer's thread.
- **Decided in 8.2:** typed belonging effects tell the room which derived flags they change through a separate hook, `EffectParams.derived_flags_changed() → frozenset[str]`. The room reads it beside `changed_flag()`, which stays the content flag's hook (the check still refuses a derived flag there), and the content check wants each name it gives to be a derived flag in `lists.yaml`. A typed effect whose change should show in a result (an event, gift or crisis option) needs a `result_line()`; `take_option` appends no result, so its layer follows the facts on the next view.
- **Open decision for 8.6:** room change detection doesn't compare a layer's state before and after a result, so a no-op change still shows `changed`, and two changes to one layer in a month both show the latest. When events start setting `phone_cracked`/`phone_used`, 8.6 makes the room compare each result's before/after state; that needs each result entry to store the room's flags or layer states from before the choice (a state-schema bump with an upgrade step).
- **Extension points used:** view part `room` (owned by `belongings`: each layer's state id and picture key, the room's text alternative, and per open-month result its room line, including «Rommet er som før.»); effect handlers for licences/moped (validated against their `ParamModel`; `lists.yaml` names the owner); month-step slot `fixed_costs` with `belongings` at order 20; upcoming costs (FR-57: costs listed in month M must equal those charged when M+1 opens); crisis options (sell the moped); selection proposers (gift moped offer, car-licence draw message). The borrow-car control is a `belongings` component composed into `/penger` by a route in `src/app/`.
- **Content as data:** room states are `R-NNN` files in `content/library/v1/room/`, selected by `requires`/`blocks` flags (exactly one state matches per flag combination), with a `picture` key the frontend maps (car licence reuses the moped licence card); `room_layers` is `[moped, licence, phone]`. An offer message names its option; the check fails an item with no `unlock_table` row or an offer with no item. `content/library/test-v1` is never touched by content PRs.
- **Registration order:** every registration has an explicit unique `order`; update `backend/tests/kernel_order.txt` in the PR that adds one.
- **Money and ledger:** whole-kroner `int`, no floats; all balance changes go through `ledger.py` with cause links.

## UX & Interaction Patterns

- The mirror is the room; there is no separate room screen. Layers show on every mirror scene: look, pengegave, hub, event (dimmed to 55 %) and result.
- Inline SVG named groups `-lag-moped`, `-lag-hjelm`, `-lag-lapp`, `-lag-sprekk`, toggled by CSS variables set from the view's room-layer state ids only; flat shapes, one shade, colours from tokens. Moped outside the window with the helmet on the boxes; licence a pink card on the right of the frame (car licence reuses the spot); phone in hand (cracked = white lines, used = grey via `scene-phone-used` tokens).
- Only the artwork is `role="img"`; its text alternative and marker text come from the view and name every belonging. A change is announced and listed in the outcome list. A sale in the bank changes the room on the hub.
- Options use the option row: name and price, a muted description, then a «Kjøp» pill, or the same pill locked with «Mangler … kr», «fra 18 år» or the blocked reason as its meta line; «Selg» comes with the moped, and the bank shows the moped's current value. In an offer's thread the same card sits under the bubble with the tip, then «Kjøpt.» or «Tilbudet varte ut <måned>.».
- Player words: «Mopedlappen», «Billappen». Licences are bought as open options in the bank; the car-licence gift arrives as a family message.

## Cross-Story Dependencies

- 8.1 builds on the shared scene (2.3), hub (2.6) and result list (2.5); its moped and licence layers are tested with prepared flags until 8.2-8.5 set them, and the phone layer until 8.6-8.10.
- 8.2-8.5 depend on open options, `take_option` and offer messages (Epic 5, Story 5.4), the money view, fixed costs and unexpected expenses (Epic 3), and car fuel on the card (Epic 7). 8.3 and 8.4 need 8.2; 8.4 reuses 8.3's rules.
- 8.6-8.10 depend on the content schemas and item check (2.1), the selection step (2.6) and follow-ups (5.5); they come last because events use jobs, cards, loans and the moped. Drafting starts ahead of epic order.
- 8.11 needs only the engine and starter set, so it can be built before 8.6; it uses seed scenarios (2.9) and feeds the content freeze and tuning (Story 10.3).
