# Epic 8 Context: Moped, lappene, rommet og hele innholdet

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

The player's belongings become visible and tradeable: the moped licence, buying, owning and selling a moped, the car licence and borrowing the parents' car, and a room in the mirror scene that always shows what the player owns. The epic also fills the full event library for all five in-game years (ages 15-19) with tips, and adds the content check that plays seeded runs on every pull request, so content and config changes can't silently break the rules.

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

- The room is one layer per belonging, at most 6, each with a few states. Version one has three: moped (none / owned), licence (none / moped / car) and phone (whole / cracked / used). More layers can be cut.
- The room always shows the current state of every belonging, so several changes in one month all show. It changes right after the choice that changed it (on the result, or on the hub when something is sold in the bank).
- Layers follow the playthrough's flags, never device state, so the room looks the same after a reload and on every device.
- Each room state has a short text that names what's in the room and what just changed (accessibility).
- Event content is plain Norwegian a 15-year-old understands, options read as actions, nothing scolds, no tobacco or alcohol; tips are general, pre-written, ignorable and never personal advice. Each item carries LK20 codes.
- Library minimums per year (regular events, invitations, free options) are hard gates in the content check once the library is frozen.

## Technical Decisions

- **Vertical slices.** Belongings code lives in `features/belongings` (backend and frontend). Cross-slice behaviour goes only through kernel extension points (view parts, facts, effect handlers, month-step slots, upcoming costs, state upgrades); never a direct import of another slice and never a write to another slice's state section. Import contracts and ESLint zones enforce this.
- **Typed facts, derived flags.** A belonging or licence is a typed field owned by one slice, exposed to everyone else as a fact declared (name, type, default) in `shared/engine/facts.py` with exactly one provider. Content may require or block a derived flag but never set or clear it; an option changes a fact only through its typed effect. A fact with no provider takes its default (`owns_moped` false), so the room works before 8.2-8.5 exist.
- **View is the only source.** The frontend renders room-layer state ids, the scene's text alternative and the marker text from the player view; it never infers state. View parts register as `(name, PartModel, build(vctx))`; shared surfaces (Hjem) get slice content as view rows or through a route in `src/app/` that composes slice components.
- **Scene.** Inline SVG with named groups; room layers are named groups (`-lag-moped`, `-lag-hjelm`, `-lag-lapp`, `-lag-sprekk`) switched by CSS variables, flat shapes with one shade. Styles are CSS Modules with tokens from one source.
- **Registration order.** Every registration carries an explicit unique `order`; `backend/tests/kernel_order.txt` is the golden file a PR updates when it adds a registration. Adding a state section needs a state upgrade step.
- **Content is data.** Event content lives in `content/library/<version>/`, validated by the shared item check; effect kinds are validated against their handler's `ParamModel`, and `lists.yaml` names each kind's owner and which flags are derived.
- **Seeded runs** (8.11) build the full kernel with `registry.build_kernel()` and run from `cli.py`; only the item check lives in `shared/content`.

## UX & Interaction Patterns

- The mirror is the room; there is no separate room screen. Layers appear in both scenes (hub selfie and result).
- Moped sits outside the window with the helmet on the boxes; the licence is a pink card tucked into the right side of the frame (car licence reuses the spot); the phone is in the player's hand (cracked = white lines, used = grey). Up to three more layers fit (bed, poster, free wall).
- Only the artwork layer is `role="img"`; its text alternative matches the scene state, includes the marker text and names every belonging. A change is announced and listed in the outcome list.
- During events, card warnings and crisis steps the scene dims to 55%.

## Cross-Story Dependencies

- 8.1 builds on the mirror `Scene` primitive from Story 2.3 and the hub (Story 2.6 makes the hub live). It tests moped and licence layers with prepared flags until 8.2-8.5 set them, and the phone layer until events in 8.6-8.10 change it.
- 8.2-8.5 own the typed facts and effects the room reads; 8.3's fixed costs use the `belongings` fixed-cost slot (Epic 3's month loop) and the ledger.
- 8.6-8.10 depend on the content schemas and item check from Story 2.1 and on the selection step from Story 2.6.
- 8.11 depends on the month loop (2.6), seeded scenarios (2.9) and the economy epics, and feeds the content freeze in Story 10.3.
