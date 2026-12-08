# Epic 8 Context: Moped, lappene, rommet og hele innholdet

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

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
- **Licences and moped:** payment only (the driving game is V2). Real prices with a source and a date in config. Moped licence opens month 13, once per playthrough; one moped at a time and only with the licence; paid car licence once per playthrough, never before the month-37 draw or after a gift. Moped costs (insurance, fuel, repairs) only in months it is owned and replace the transport ticket; car fuel is a flat monthly amount on top of other transport, card-payable, starting and stopping from the next month. Resale value follows rule 14 (worked example 19).
- **Draws are stored once:** the parents' insurance share (first moped), the gift-moped offer (drawn offer, chance per year from config, at most once, takeable only that month) and the month-37 car-licence gift.
- **Refusals:** every action builds its NFR-7 refusals (game unchanged, current progress returned, short Norwegian message, own test, `null` and omitted fields tested separately), e.g. a second moped, a moped without a licence, selling one not owned.
- **Content (8.6-8.10):** per in-game year at least 8 regular events that aren't follow-ups and need no flags, and at least 6 invitations, with age ranges covering the year. Every regular event has a free option; at least half the events before 18 have two. Each item carries LK20 codes valid from 1 August 2026. Plain Norwegian a 15-year-old understands, options read as actions, nothing scolds, no tobacco or alcohol. Tips are general, pre-written, ignorable, have no game effect and are never personal advice. Each year story writes its share of boomerang pairs, crisis events and offer messages for that year's ages. Library total: at least 40 regular events (target 50-60), about 55 % before 18, at least 8 boomerang pairs, 12-20 invitation activities, every mechanism before and after 18 where its rules allow, plus an LK20 coverage report.
- **Content check (8.11):** hard gates and reports as listed in the story. While the library is unfrozen only the schema gate and the open-option gate fail; the rest warn. From the freeze every gate fails, except size or variety gates listed in the manifest's `waived_gates`; the playtest-minimum gates can never be waived.

## Technical Decisions

- **Slice:** 8.1-8.5 live in `features/belongings` (backend and frontend); 8.6-8.10 are content only; 8.11 is `shared` (item check in `shared/content`, seeded runs from `cli.py` via `registry.build_kernel()`, since they need every slice's registrations). No imports between slices, no writes to another slice's state section; adding the slice's section needs a state upgrade step.
- **Facts and derived flags:** `owns_moped`, `has_moped_licence`, `has_car_licence` (and `borrows_car`) are typed fields owned by `belongings`, declared in `shared/engine/facts.py` and exposed through one fact provider. Content may require or block a derived flag but never set or clear it; the content check rejects that. A fact with no provider takes its default (false), so the room works before 8.2-8.5. `event_flags_set(facts)` is the one function giving the true flags; the selection step and the room read it. `money`'s transport cost reads `owns_moped`.
- **Extension points used:** view part `room` (owned by `belongings`: each layer's state id and picture key, the room's text alternative, and per open-month result its room line, including «Rommet er som før.»); effect handlers for licences/moped (validated against their `ParamModel`; `lists.yaml` names the owner); month-step slot `fixed_costs` with `belongings` at order 20, after `money`'s 10; crisis options (sell the moped); selection proposers (gift moped offer, car-licence draw message). The borrow-car control is a `belongings` component composed into `/penger` by a route in `src/app/`.
- **Open decision for 8.2:** the room detects a change through an effect's `changed_flag()`, but the content check refuses an effect whose changed flag is derived. 8.2 decides how typed belonging effects tell the room which derived flags they change (a separate hook the room reads, or a check that allows it).
- **Open decision for 8.6:** room change detection doesn't compare a layer's state before and after a result, so a no-op change still shows `changed`, and two changes to one layer in a month both show the latest. When events start setting `phone_cracked`/`phone_used`, 8.6 makes the room compare each result's before/after state.
- **Content as data:** room states are `R-NNN` files in `content/library/v1/room/`, selected by `requires`/`blocks` flags (exactly one state matches per flag combination), with a `picture` key the frontend maps (car licence reuses the moped licence card). Licences and moped are open options in `options/`, defined once and referenced from offer messages and the money view (identity is a hard gate). Prices are parameter keys only. `content/library/test-v1` is never touched by content PRs.
- **Registration order:** every registration has an explicit unique `order`; update `backend/tests/kernel_order.txt` in the PR that adds one.
- **Money and ledger:** whole-kroner `int`, no floats; all balance changes go through `ledger.py` with cause links.

## UX & Interaction Patterns

- The mirror is the room; there is no separate room screen. Layers show on every mirror scene: look, pengegave, hub, event (dimmed to 55 %) and result.
- Inline SVG named groups `-lag-moped`, `-lag-hjelm`, `-lag-lapp`, `-lag-sprekk`, toggled by CSS variables set from the view's room-layer state ids only; flat shapes, one shade, colours from tokens. Moped outside the window with the helmet on the boxes; licence a pink card on the right of the frame (car licence reuses the spot); phone in hand (cracked = white lines, used = grey via `scene-phone-used` tokens).
- Only the artwork is `role="img"`; its text alternative and marker text come from the view and name every belonging. A change is announced and listed in the outcome list. A sale in the bank changes the room on the hub.
- Player words: «Mopedlappen», «Billappen». Licences are bought as open options in the bank; the car-licence gift arrives as a family message.

## Cross-Story Dependencies

- 8.1 builds on the shared scene (2.3), hub (2.6) and result list (2.5); its moped and licence layers are tested with prepared flags until 8.2-8.5 set them, and the phone layer until 8.6-8.10.
- 8.2-8.5 depend on open options and offer messages (Epic 5), the money view and fixed costs (Epic 3), and car fuel on the card (Epic 7). 8.3 and 8.4 need 8.2; 8.4 reuses 8.3's rules.
- 8.6-8.10 depend on the content schemas and item check (2.1) and the selection step (2.6); they come last because events use jobs, cards, loans and the moped. Drafting starts ahead of epic order.
- 8.11 needs only the engine and starter set, so it can be built before 8.6; it uses seed scenarios (2.9) and feeds the content freeze and tuning (Story 10.3).
