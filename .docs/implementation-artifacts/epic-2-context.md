# Epic 2 Context: Start et liv og spill måned for måned

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Build the game's core loop and the kernel every later epic plugs into. A logged-in player picks a life goal and an avatar, gets the pengegave and makes the first real choice, then plays month by month: active months (January, April, July, October) bring an event with options, quiet months bring a summary, and wellbeing changes with the choices. The state is saved server-side after every action, so the player can continue on another device or after a dropped connection without losing anything. The epic lays down the pure engine, the one mutation pipeline, the ledger with cause links, versioned YAML content with its schema gate, the player view and the frontend game client, and it plays on a small starter set of events until the full library arrives in Epic 8.

## Stories

- Story 2.1: Write game figures and events as checked YAML
- Story 2.2: Choose my life goal and start a life
- Story 2.3: Get the pengegave and make my first choice
- Story 2.4: Pick my avatar
- Story 2.5: Make a choice in an event and see what happened
- Story 2.6: Continue to the next month
- Story 2.7: See how I'm doing
- Story 2.8: Keep playing on a bad connection and on another device
- Story 2.9: Log in as a seeded test player
- Story 2.10: See only my own game

## Requirements & Constraints

- Three life goals (save for something big, debt-free with a buffer, a big experience), each with targets and wellbeing weights from config. The goal is checked once, after month 60.
- 60 months from January of the year the player turns 15 to December of the year they turn 19. Months 1, 4, 7 and 10 of each year are active, with never more than two quiet months in a row; months 59-60 are quiet by default. The pengegave (NOK 10,000-30,000 in steps of 1,000) is the event of month 1.
- Each regular event has 2-4 options. Every regular event has one option with no cost, and every option states its wellbeing effect (stress and social life, at most ±20).
- Wellbeing: stress, free time and social life are whole numbers from 0 to 100 (stress starts at 20, social life at 60), weighted by the life goal. The status band uses the threshold (50) and the band offset (10).
- The same state, choices and seed always give the same result (NFR-4). A broken content file must never reach a player: the content check runs on every PR (NFR-9, FR-58).
- Each player sees only their own game. The server decides everything, and the client sends only inputs.

## Technical Decisions

- **Pure engine (AD-1):** all game rules live in `shared.engine` and `features.*.engine`, which import no I/O, clock, randomness, `os` or settings. The engine owns the content model (`shared/engine/content_model.py`), and `shared/content/` only loads YAML into it.
- **Exact money and determinism (AD-6):** amounts are `int` whole kroner. Rates and wages are `Decimal` from quoted YAML strings, and any float fails the load. Every draw comes from SHA-256 over `(seed, month, draw key)`, with keys built only in `shared/engine/draws.py`. Collections are sorted by content id. A drawn result is stored once and read back after that.
- **Content (AD-7):** content lives in the repo-root `content/`. `config/vN/` holds the figures, each with its Rule Set row, source and date. `library/vN/` holds one YAML file per item by kind, plus `lists.yaml`, and `test-vN` is for tests only. Each version has a manifest with `frozen`, the named config version and a fingerprint over the non-text fields. A playthrough pins its versions. All versions load and validate at startup, and startup fails on any error. One `check_item` function in `shared/content/` is called by both the loader and the content check. While a version is unfrozen, only the schema gate and the open-option gate fail CI.
- **Typed facts (AD-16):** content sees typed facts only as derived flags and may require or block them, but never set or clear them.
- **One pipeline (AD-4, AD-5):** `POST /api/game/actions` locks the playthrough, applies `apply(state, action, content, seed, kernel)`, saves the snapshot and appends to the action log in one transaction. The view is built by `view()` from named parts (AD-13).
- **Slices (AD-21):** kernel parts go in `shared/`, game-life parts in `life`. Slices register through `contrib.py` into the extension points (month-step slots, actions, start hooks, effect handlers, selection proposers, facts, view parts, and so on), each with an explicit `order`. `build_kernel()` freezes them.
- **Ledger (AD-9):** one ledger for every balance, with cause links for «Hvorfor?».
- **Frontend (AD-17, AD-18):** the game state decides the gate screens, and one game client (`sendAction`, the game store) owns the protocol.

## UX & Interaction Patterns

- The life-goal screen is a full-screen gate with option radio cards. The event screen shows options as buttons with signed kroner, and the hub has a continue CTA.
- A choice's wellbeing effect is hidden until it is picked.

## Cross-Story Dependencies

- 2.1 comes first: every later story reads figures and events through its loader and content model.
- 2.2 builds the pipeline, the start action and the game store. 2.3 adds the ledger and the draws. 2.5 adds cause links and results. 2.6 adds the month loop and the selection step. 2.7 adds wellbeing.
- Builds on Epic 1's scaffold (1.1) and on the login (1.3-1.4) for the authenticated game routes.
- Epic 8 grows the starter library into the full one, and Story 8.11 builds the seeded content check on top of 2.1's schema gate.
