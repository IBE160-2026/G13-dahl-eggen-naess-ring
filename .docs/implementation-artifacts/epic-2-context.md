# Epic 2 Context: Start et liv og spill måned for måned

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Build the game's core loop and the kernel every later epic plugs into. A logged-in player picks a life goal and an avatar, gets a random pengegave and makes the first real choice with it, then plays month by month: active months bring one event with options, quiet months bring a short summary, and wellbeing moves with the choices. Every action is saved on the server, so the player can continue after a dropped connection or on another device without losing or repeating a choice. The epic lays down the pure engine, the one mutation pipeline, the ledger with cause links, deterministic draws, the selection step, the player view and the frontend game client with its gates, plus the shared mirror scene and timeline that later screens reuse. It plays on a small starter set of events until the full library arrives in Epic 8.

## Stories

- Story 2.1: Write game figures and events as checked YAML (done)
- Story 2.2: Choose my life goal and start a life (done)
- Story 2.3: Get the pengegave and make my first choice (done)
- Story 2.4: Pick my avatar (Extension; done)
- Story 2.5: Make a choice in an event and see what happened
- Story 2.6: Continue to the next month
- Story 2.7: See how I'm doing
- Story 2.8: Keep playing on a bad connection and on another device
- Story 2.9: Log in as a seeded test player
- Story 2.10: See only my own game

## Requirements & Constraints

- **Life span:** 60 months, January of the year the player turns 15 to December of the year they turn 19. Active months are config (default January, April, July, October); never more than two quiet months in a row; months 59-60 quiet by default.
- **Pengegave:** NOK 10,000-30,000 in steps of 1,000 (21 equally likely amounts, config). Drawn once when the goal is confirmed and stored; starting a new life draws a new one. Month 1's real choice is always what to do with it, and month 1 has no other event (no unexpected expense is ever drawn in month 1). Engine tests can fix the amount.
- **Resuming the start:** if play stops before the first choice, the next login resumes at the first step not done, with the same amount, nothing asked twice, and no recap shown first, so the amount never appears before the gift screen. A new player should reach the first choice within about 2 minutes of signing up.
- **Start order and avatar (FR-10, FR-11):** life goal, then avatar, then pengegave. The avatar step offers six ready-made looks from content (`looks`), shown on the mirror; one look is saved once and cannot be changed later in the life. A life already past the gift never goes back to the avatar step and shows the default look.
- **Money and choices:** income lands in the current account; an option can be picked only if the player can pay for it; one unaffordable shows the missing amount and is locked. Every regular event has a free option. Money actions (transfers, interest) come in Epic 3; an option that saves still moves money to savings now.
- **Every krone has a cause:** each effect stores a choice id or a system cause; every cause link points to an existing choice or a rule. The pengegave itself arrives with a system cause; the chosen option is the cause of what follows.
- **Wellbeing:** stress, free time and social life, 0-100, weighted by the life goal; an option's wellbeing effect is stored but never shown before it is picked.
- **Determinism:** same start state, draws and choices give the same result (replay test on every PR). A broken content file never reaches a player.
- **Refusals:** every action builds its own NFR-7 refusals (game unchanged, current view returned, short plain-Norwegian message, own test with `null` and omitted fields tested separately, logged without email or password). A repeated `request_id` is never applied twice.
- Only the player's own game is ever reachable; the server takes the player from the session only.

## Technical Decisions

- **Pure engine (AD-1):** all rules in `shared.engine` and `features.*.engine`; no I/O, clock, `random`, `secrets`, `os` or settings there (import-linter and ruff enforce it). The engine owns the content model.
- **One pipeline (AD-4, AD-5):** every state change is `POST /api/game/actions` `{request_id, playthrough_id, month, action}`, strictly validated via one `TypeAdapter`. Lock order users → sessions → playthrough. `request_id` hit returns the stored result marked `replayed`; refusals are raised before the first write; the `action_log` insert is the last write. Setup steps before the first choice are game requests for month 1. The avatar step is the `life` action `avatar_choice` `{look}`: a look not in `looks` is refused `422 invalid_option`, and a choice when `pending` is no longer `setup_avatar` is refused `409 already_chosen`. State is one JSONB document (engine Pydantic model), saved with `model_dump(mode="json")`.
- **Draws (AD-6):** one seed per playthrough from `secrets` (shell). Every draw is SHA-256 over `(seed, month, draw key)`; keys built only in `shared/engine/draws.py`, one function per draw kind (`<kind>:<id or slot>`). Each drawn result has one owner, is stored in the draw store the first time and read back after; other units read it, never redraw. Tests pre-fill the draw store, never patch the draw function.
- **Money (AD-6):** `int` whole kroner everywhere; rates/wages `Decimal` from quoted YAML strings; no float in game arithmetic.
- **Ledger (AD-9):** `shared/engine/ledger.py` is the only writer of any balance: `pay()` (FR-45 payment order), `transfer()` (own accounts), `receive()` (into the current account, covering a negative balance first). Every call carries a cause (choice id or system cause), a flow class and part from one engine table: the pengegave is `in`/`other`; purchases are `out`/`purchases`; moving money to savings is `internal`. Each applied choice gets a sequence number from the state (never `request_id` or log order), and the state keeps per-choice money and wellbeing totals. A start calls `ledger.open_month(1)` before any setup step; only the ledger writes month totals.
- **Results and view (AD-13):** a result is engine state appended to the open month's results as ids, integers, cause links and text parameters, never rendered text; the envelope's `result` is only `{result_id, replayed}`. One `view()` builds the player view from registered view parts; it never reads the draw store, the seed, future draws or unpicked wellbeing effects (a test checks). All game text and every kroner string are rendered in the backend (U+00A0 grouping, U+2212 minus, «kr»), beside the raw integer. `pending` (`none`, `setup_avatar`, `setup_gift`, `event`, `crisis_step`) comes from the engine; `setup_avatar` applies only while the life is active with a goal, no look saved and the gift not yet chosen, and comes before `setup_gift`. `life.look` is always set in the view (`look-1` when none is saved). The calendar (`year`, `calendar_month`, age) comes from config `start_year`; content never writes a year or month name. The nickname is a placeholder filled at view time, never stored in state or log. The scene's text alternative and marker text come from the view.
- **Content (AD-7):** repo-root `content/` (`config/vN`, `library/vN`, `test-vN` for tests only); one `check_item` used by loader and content check; a missing id fails through one content-lookup error. The pengegave is a fixed event in the library, the only event every playthrough shares. `lists.yaml` holds `looks` (`LookId` `look-1`…`look-6`); setup texts use the text kinds `start`, `avatar`, `gift` and `result`.
- **Slices (AD-21):** kernel parts in `shared/`, game-life parts in `features/life/`; slices meet only through extension points (start hooks, effect handlers, selection proposers, continue guards, facts, view parts, month-step slots) with explicit `order`; never import another slice or write its state section. A changed state section needs an upgrade step; while nothing is deployed, a new field with a default only regenerates `state_schema.json`.
- **Frontend (AD-17, AD-18, AD-19):** `gateFor(envelope, session)` decides gates in fixed order (start, ending, setup step from `pending`, recap, result, event, crisis, year end); setup steps are full-screen gates with no tabs. The result gate shows only the entry named by a success response's `result_id` and closes with «Fortsett». One game client (`sendAction`, single-flight, «Lagrer …», same `request_id` on retry) is the only writer of the store. Tokens only from `tokens.css` (`scene-*` → `--sc-*`); no colour literals in CSS, TSX or SVG. The scene, timeline, and result/outcome list are built in `shared/ui/` the first time (scene with named group slots that routes fill: avatar, room layers, stickers). `Scene` requires `look` and colours the hoodie from `--sc-look-N-*`; every screen that shows the mirror passes `view.life.look`.

## UX & Interaction Patterns

- **Surface 06 (avatar, UX-DR37):** one full-screen setup step, no tabs: the mirror as preview, six colour swatches in a group «Utseende» (`aria-pressed`, not colour alone), and «Videre», which reads «Lagrer …» while saving. A refusal stays on 06 with the server's line, unless the returned view has moved on.
- **Surface 07 (gift, `#gave` in the 2026-11-11 mockup):** one full-screen setup step, no tabs: inert timeline for January, the mirror, «Du har fått <beløp>», «Hva gjør du med pengegaven?», then the pengegave event's options as event-option buttons with engine-formatted signed kroner (the mockup shows save all / save half / buy something). Controls read «Lagrer …» until confirmed.
- **Surface 13 (result):** chips, outcome list in engine order, one «Fortsett»; the wellbeing chip arrives in 2.7, «Hvorfor?» in Epic 9.
- **Mirror scene (UX-DR7):** inline SVG (`#sc-selfie` hub/event, `#sc-glad` result) with named groups (`-figur`, `-speilbilde`, later `-lag-*`) and `--sc-*` colours; aspect 362:470, `rounded.xl`. Only the artwork is `role="img"`; stickers/links sit outside it as siblings. Kalam marker on the glass (nickname on hub, outcome on result), right of the window, above the head, at most 27 % of the scene's width, never covering the window; Kalam writes words, never amounts. Dims to 55 % with a white marker on events.
- **Marker fitting:** a nickname of up to 16 characters shows whole on at most two lines: `marker` (22 px) if it fits, else `marker-small` (15 px), breaking at space/hyphen or inside the word; never cut off; Playwright checks 320 px with 16 chars and no spaces.
- **Timeline (UX-DR6):** heading «<month> · <age> år · <year>» from the view's calendar fields, 12 segments (past solid ink, current coral with ink border and taller, future paper with muted outline; fill and outline differ, not only colour). No events, photos or "måned X av 60". Inert on 07; Story 2.6 makes it live with «Året ›» and stickers.
- Life goal: option radio cards (surface 05). Event (surface 12): dimmed mirror, four facts, option buttons. Gate changes move focus to the new `h1`, set «<screen> · LifeMode» and announce once.

## Cross-Story Dependencies

- 2.1 and 2.2 are done: loader, content model, pipeline, envelope, start action, `sendAction`, game store, `gateFor` and focus manager exist and are reused.
- 2.3 adds the ledger, draws and draw store, the scene and the timeline to the kernel; 2.4 inserts `setup_avatar` before `setup_gift` and recolours the scene on 07 and 13; 2.6 (hub) and 4.4 must pass `life.look` to the scene; 2.5 generalises 2.3's result gate and adds cause-link checks for every effect; 2.6 makes the timeline live, adds stickers, the month loop and selection; 2.7 adds wellbeing and the result's wellbeing chip.
- 2.8 (retries, other device), 2.9 (seeded users via scripted play through the pipeline; the scripts send `avatar_choice` before the gift) and 2.10 (isolation tests) cover every action added before them.
- Epic 3 adds transfers, interest and savings cover on top of the ledger; Epic 8 adds room layers to the scene and the full library. Open item: the selfie scene on surface 01 has no owner yet; the story that builds the shared scene (2.3) should name who adds it.
