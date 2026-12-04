# Epic 2 Context: Start et liv og spill måned for måned

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Build the game's core loop and the kernel every later epic plugs into. A logged-in player picks a life goal, then (if the Extension avatar story is built) one of six preset looks, gets a random pengegave and makes the first real choice with it, then plays month by month: active months bring one event, quiet months a short summary, and wellbeing moves with the choices. Every action is saved on the server, so play survives a dropped connection or a switch of device without losing or repeating a choice. The epic lays down the pure engine, the one mutation pipeline, the ledger with cause links, deterministic draws, the selection step, the player view and the frontend game client with its gates, plus the shared mirror scene and timeline later screens reuse. It runs on a small starter set of events until Epic 8.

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

- **Start order:** goal → avatar → pengegave and first choice. The goal is always chosen before the avatar. The playthrough starts, and the pengegave (NOK 10,000-30,000 in 1,000 steps, config) is drawn and stored, when the goal is confirmed. A new player reaches the first choice within about 2 minutes of sign-up.
- **Avatar (Extension):** the player picks from six preset looks; nothing is typed, and the avatar has no name (the nickname belongs to the account). The avatar is shown with money and wellbeing (the mirror) and on the ending. If the story is cut, the start goes straight from goal to pengegave, and the scene and ending use the default look `look-1`; the same default applies while no look is picked.
- **Resuming the start:** if play stops before the first choice, the next login continues at the first step not done (the look step, or the gift), with the same pengegave, nothing asked twice and no recap first, so the amount is never shown before the gift screen.
- **First choice:** month 1's real choice is what to do with the pengegave; month 1 has no other event. The amount arrives with a system cause; the chosen option is the cause of what follows.
- **Months:** 60 months from January the year the player turns 15. Active months are config (default Jan/Apr/Jul/Oct). An unaffordable option shows the missing amount and is locked; every regular event has a free option. Wellbeing (stress, free time, social life, 0-100, weighted by life goal) is stored per option but never shown before the pick.
- **Every action builds its own refusals:** game unchanged, current view returned, short plain-Norwegian message, own test with `null` and omitted fields tested separately, logged without email or password. A repeated `request_id` is never applied twice; one reused with a different action is `422 request_id_reused`.
- Same start state, draws and choices give the same result (replay test on every PR). Only the player's own game is ever reachable; the server takes the player from the session only.

## Technical Decisions

- **Pure engine (AD-1):** rules live only in `shared/engine` and `features/*/engine`; no I/O, clock, randomness, settings, database, web stack, network, processes, threads, files or logging there (import-linter and ruff enforce it; the full banned list is in the spine, widened by #168, #216 and #219).
- **One pipeline (AD-4, AD-5):** every state change is `POST /api/game/actions` `{request_id, playthrough_id, month, action}`, strictly validated through one `TypeAdapter` over one action union built by `build_kernel()`. Setup steps before the first choice are game requests for month 1. Locks users → sessions → playthrough; refusals raised before the first write (`ActionRefused(code)` in a handler); the `action_log` insert is the last write. State is one JSONB document from the engine's Pydantic model.
- **Avatar data flow:** look ids `look-1`..`look-6` live in the content's fixed list (`lists.yaml`), in the same order as DESIGN's `scene-look-1-*`..`scene-look-6-*` tokens. The look is player input (AD-2) stored in the `life` section; the view carries the look id and the frontend maps it to `--sc-hoodie` and `--sc-hoodie-shade` through the look tokens, never a colour literal. Note: the spine lists the avatar among start inputs stored by `life`'s start hook, while Story 2.4 saves the look as its own pipeline step after the goal; the story's flow (separate `setup_avatar` step) is the one to build, and the spine/story should be reconciled in the same PR if the build differs.
- **`pending` (AD-13):** one of `none`, `setup_avatar`, `setup_gift`, `event`, `crisis_step`, decided by the engine function that also decides `cannot_continue`, via the kernel's precedence table. It is derived, not stored. Story 2.4 adds `setup_avatar` ahead of `setup_gift`.
- **Draws (AD-6):** one seed per playthrough from `secrets` in the shell; every draw is SHA-256 over `(seed, month, draw key)`, keys built only in `shared/engine/draws.py`; results stored in the draw store and read back. Tests pre-fill the draw store.
- **Money and ledger (AD-6, AD-9):** `int` whole kroner everywhere, `Decimal` from quoted YAML for rates; no float. `shared/engine/ledger.py` is the only balance writer; every call carries a cause, flow class and part. Each applied choice gets a sequence number from the state.
- **View and text (AD-13):** one `view()` from registered view parts; never exposes the seed, draw store, future draws or unpicked wellbeing effects. All game text and kroner strings are rendered in the backend (U+00A0, U+2212, «kr»). The scene's text alternative and marker text come from the view. The nickname is a view-time placeholder, never stored.
- **Content (AD-7):** repo-root `content/`; one `check_item` used by loader and content check; the content check fails on any name not in the fixed lists.
- **Slices (AD-21):** kernel parts in `shared/`, the goal and start screens, avatar, pengegave and events in `features/life/`. Slices meet only through extension points (actions, start hooks, effect handlers, selection proposers, continue guards, facts, view parts) with explicit `order`; `backend/tests/kernel_order.txt` must be updated when a registration is added. A new field in a section needs a default; a section shape change needs a state upgrade step. CLI commands register as `python -m app.cli <name>` subcommands (Story 1.8); seed scenarios run through the pipeline only when `APP_ENV` is `local` or `ci` (Story 2.9).
- **Auth (AD-10):** one dependency in `shared/api/auth.py` checks the JWT and the `sessions` row on every authenticated request; the row is the authority. The game routes take the user only from it, never from the request body.
- **Frontend (AD-17-AD-19):** `gateFor(envelope, session)` picks gates in fixed order (start, ending, setup step from `pending`, recap, result, event, crisis, year end). Setup steps are full-screen gates with no tabs; a returning player in setup skips the recap. A gate change moves focus to the new `h1`, sets «<screen> · LifeMode» and announces once. One game client (`sendAction`, single-flight, «Lagrer …») is the only writer of the store. Colours only from `tokens.css` (generated from DESIGN; `scene-*` → `--sc-*`). The scene is a `shared/ui` primitive with named group slots that routes fill (avatar, room layers, stickers).

## UX & Interaction Patterns

- **Surface 05 (life goal):** option radio cards with targets from config; changing the radio never re-renders the group.
- **Surface 06 (avatar):** six preset looks, nothing typed; the choice recolours the mirror figure's hoodie live (the journey: "picks a hoodie colour; the mirror figure changes colour"). Full-screen setup step, no tabs; confirming saves through the pipeline with the Saving state, then the gift step follows. Look 1 (cobalt) is the default; the six colours are DESIGN's `scene-look-1..6` hoodie/shade pairs. Selection controls follow the option-radio pattern (2px ink border selected, coral dot in an ink ring; coral never alone).
- **Surface 07 (gift):** inert January timeline, the mirror, «Du har fått <beløp>», «Hva gjør du med pengegaven?», option buttons with engine-formatted kroner. **Surface 13 (result):** chips, outcome list, one «Fortsett».
- **Mirror scene:** inline SVG with named groups (`-figur`, `-speilbilde`, later `-lag-*`); only the artwork is `role="img"`; links sit outside it. Kalam marker on the glass, at most 27 % wide, never cut off. Dims to 55 % on events.
- **Timeline:** «<month> · <age> år · <year>» from the view, 12 segments differing by fill and outline. The menu avatar in the timeline is the player's initial, not the look.
- Locked controls use `aria-disabled` with `aria-describedby`; saving keeps focus on the chosen control.

## Cross-Story Dependencies

- 2.1, 2.2, 2.3 and 2.4 are done: loader, pipeline, start action, `sendAction`, store, `gateFor`, focus manager, ledger, draws, scene, timeline and the avatar step (`setup_avatar`) exist and are reused.
- **For 2.4, carried over from 2.3's review (handled in #223):** `HjemStatus.tsx` falls back to the hub when the setup gate has no `view.gift` (`setup_avatar` or a gift-less `setup_gift`); 2.4 must replace that branch and test it. The gift handler refuses with `already_chosen` whenever `pending` isn't `setup_gift`, which is the wrong code for a gift choice sent while `setup_avatar` is pending; 2.4 owns the refusals for the pending rows it adds (a look sent when `pending` isn't `setup_avatar`, a gift sent before the look). `gateFor` names `setup_gift`/`setup_avatar` explicitly rather than matching `setup_*`. Playthroughs started before 2.4 have no look (local data only); the story should decide whether they go to `setup_avatar` or keep `look-1` (2.3 chose `cli clear-game-data` over an upgrade in the same situation).
- 2.5 generalises the result gate and cause-link checks; 2.6 makes the timeline live, adds stickers, the month loop, selection and the first-screen selfie scene; 2.7 adds wellbeing. 2.8-2.10 cover every action added before them, the look action included.
- Later: Story 4.4's ending shows the avatar (default `look-1` if 2.4 is cut); Epic 8 adds room layers to the scene and the full library.

<!-- Merged 2026-12-04 for Story 2.10: main's version after Story 2.4 (#223), plus the AD-1 bans (#168, #216, #219), the session-only player and AD-10, the CLI and seed extension points, and 2.4 done. -->
