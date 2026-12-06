# Epic 2 Context: Start et liv og spill måned for måned

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Build the game's core loop and the kernel every later epic plugs into. A logged-in player picks a life goal, then one of six preset looks (Extension), gets a random pengegave and makes the first real choice with it, then plays month by month: active months bring one event, quiet months a short summary, and wellbeing moves with the choices. Every action is saved on the server, so play survives a dropped connection or a switch of device without losing or repeating a choice. The epic lays down the pure engine, the one mutation pipeline, the ledger with cause links, deterministic draws, effect handlers, the selection step, the player view, the frontend game client with its gates, and the shared mirror scene and timeline later screens reuse. It runs on a small starter set of events until Epic 8.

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

- **Start order:** goal → look → pengegave and first choice; nothing asked twice on resume, no recap during setup, so the amount is never shown before the gift screen. Month 1's only real choice is the pengegave; after it `pending` is `none`.
- **Months:** 60 months from January the year the player turns 15. Active months are config (default Jan/Apr/Jul/Oct); a month with no eligible event is quiet. Continuing before the real choice is `cannot_continue`; after month 60 the life is `completed` and further actions get `game_ended`. Same start state, draws and choices give the same result (replay test on every PR). CI fails when the p90 of month process and save exceeds the config bound (below NFR-9's 300 ms).
- **Events:** an option the current account can't cover shows what it lacks and is locked (sending it is `422 invalid_option`); every regular event has a free option. Wellbeing effects are stored per option and never in the view before the pick.
- **Wellbeing:** stress, free time and social life, 0-100, score weighted by life goal; weights, start values, monthly changes, threshold and band offset from config. Bands: `bad` below threshold, `warn` up to +9, `good` from +10; stress banded as 100 − stress. Average so far from month 19, null before.
- **Connection and devices:** a lost response is retried with the same `request_id` 2, 5, 10 s after each failure, then every 30 s while visible; «Prøver fortsatt …» with «Prøv igjen» after `saving_notice_s`; retry at once on `online`. Offline: screen readable, options and continue locked, nothing queued. Another device's change or a turn refusal shows «Spillet ble oppdatert på en annen enhet.»
- **Seeds:** seeded users are made only by scripted play through the pipeline, only in `local`/`ci`; CI users play `config/test-v1` and the frozen `library/test-v1/`, examiner users the newest library. View fixtures are dumped from them for Vitest, with a staleness check.
- **Every action builds its own refusals:** game unchanged, current view returned, short plain-Norwegian message, own test with `null` and omitted fields tested separately, logged without email or password. A repeated `request_id` is never applied twice; one reused with a different action is `422 request_id_reused`. Only the player's own game is reachable; the player comes from the session only, and every new endpoint joins the two-player tests.

## Technical Decisions

- **Pure engine (AD-1):** rules live only in `shared/engine` and `features/*/engine`; no I/O, clock, randomness, settings, database, web stack, network, processes, threads, files or logging (import-linter, ruff and `test_boundaries.py` enforce it).
- **One pipeline (AD-4, AD-5):** every state change is `POST /api/game/actions` `{request_id, playthrough_id, month, action}`, strictly validated through one `TypeAdapter` over the union `build_kernel()` builds. Locks users → sessions → playthrough; `request_id` lookup right after the locks, then the `playthrough_id`/`month`/`plan_version` checks; refusals raised before the first write; the `action_log` insert is the last write. Continue closes M and opens M+1 in one transaction; `plan_version` is a kernel counter that continue and every plan action send back (`409 plan_changed`). No read path opens a month.
- **Selection (AD-8):** one step per month open; proposing and the eligibility check are separate functions; stored in the kernel section `selection` `{month, event: {source: library, id, version} | null}`. `pending` is `event` while past the pengegave, `selection.month` is the current month, and no choice exists for it. Propose regular events only, never the gift event.
- **Effect handlers (AD-21):** `add_effect_handler(kind, ParamModel, possible, apply)`; an option is possible only if every effect's `possible` holds on the state before it; effects apply in content order under one choice sequence number; `apply` writes only its own section and balances only through `ledger.py`. Kinds today (`money`, `monthly_cost`, `flag_set`, `flag_clear`) are owned by `life`; `stress`/`social` stay option fields stored on the choice record for the wellbeing step.
- **Money, ledger, causes (AD-6, AD-9):** `int` kroner, `Decimal` from quoted YAML, no float. Every ledger call carries a cause; every cause link points to an existing choice or a rule in `ledger.SYSTEM_CAUSES`, checked by one cause-link test that later effects run through.
- **Draws (AD-6):** one seed per playthrough from `secrets`; SHA-256 over `(seed, month, draw key)`, keys only in `shared/engine/draws.py`; results kept in the draw store. Tests pre-fill it.
- **View (AD-13):** one `view()` from registered view parts; never the seed, draw store, future draws or unpicked wellbeing. All text and kroner strings rendered in the backend (U+00A0, U+2212, «kr»); the frontend never formats or computes a figure. `pending` is derived (`none`, `setup_avatar`, `setup_gift`, `event`, `crisis_step`) by the same function as `cannot_continue`. Response: `{result?, state, server_time, recap_threshold, client_times}`.
- **Facts (AD-16):** declared in `shared/engine/facts.py` with a default; a fact with no provider takes its default; `build_kernel()` fails on two providers or an undeclared fact.
- **Slices (AD-21):** kernel parts in `shared/`, the goal, start, avatar, pengegave and events in `features/life/`. Slices meet only through extension points with explicit `order`; `backend/tests/kernel_order.txt` is updated with every registration. A new section field needs a default; a shape change needs a state upgrade step. CLI commands are `python -m app.cli <name>` subcommands.
- **Game client (AD-18):** `shared/api/` alone fetches and writes the store. `sendAction` is single-flight with «Lagrer …». Transport failures (`unavailable`, `internal_error` at most once, no JSON `code`, timeout) are retried with the same `request_id`; every other code is a refusal. The store accepts an envelope only if its request was sent later and its `state_version` isn't lower; `state: null` never touches it. `reset()` aborts in-flight requests and retries, starts a new epoch and empties the live region. `GET /api/game` before the next input after `idle_refetch_s` or a tab return; if (`playthrough_id`, `state_version`) changed, the input is dropped. The turn refusals `wrong_month`, `already_chosen`, `wrong_step`, `plan_changed`, and `game_changed` on a changed `playthrough_id`, show the other-device notice. A failed `GET` shows the offline bar instead of «Laster …».
- **Gates (AD-17, AD-19):** `gateFor` order: start, ending, setup step, recap, result, event, crisis, year end. A gate change moves focus to the `h1`, sets «<screen> · LifeMode» and announces once. Colours only from `tokens.css`; the scene is a `shared/ui` primitive with group slots; the look id maps to `--sc-hoodie`/`--sc-hoodie-shade`.

## UX & Interaction Patterns

- **Hub (08):** timeline «<month> · <age> år · <year>» with 12 segments from the view; mirror with stickers as real links outside the `role="img"` artwork, each with count or state as text; «Denne måneden» with chips; one CTA. At 320 px it keeps all four. A quiet month is finished in one tap.
- **Event (12):** dimmed mirror with the nickname as marker, the player's facts, options as buttons with signed kroner; an unaffordable one reads «Mangler …». **Result (13):** chips, outcome list in engine order, one «Fortsett».
- **Wellbeing tile (18):** score out of 100 with status pill, three parts each with bar, dot and word; the dot is hidden from screen readers.
- **Saving states:** the chosen option reads «Lagrer …» and keeps focus, every option is `aria-disabled`; after 5 s «Prøver fortsatt …» replaces it in the same place. Offline bar: «Ingen nett. Du kan se, men ikke velge, før du er på nett igjen.», locked controls described by it, announced once.
- **First screen (01):** the mirror-selfie scene built with the `Scene` primitive, plus the hub's stickers.

## Cross-Story Dependencies

- Done: 2.1-2.5 and 2.10. Loader, pipeline, start/avatar/gift/event actions, effect handlers, ledger, draws, cause-link test, `sendAction`, store, `gateFor`, focus manager, scene, timeline (inert), result gate and two-player tests exist and are reused.
- **2.6** builds the month loop, continue, selection (filling the `selection` section that tests and the e2e helper prepare by hand today), facts, `kernel_order.txt` checks, the live timeline, stickers, the hub and surface 01's scene. **2.7** adds wellbeing (the result's wellbeing chip and score). **2.8** must also make a screen that remounts during a pending save show «Lagrer …»/«Prøver fortsatt …», not its idle locked state, and covers every action built before it. **2.9** replaces the e2e helper's hand-prepared events with seeded users.
- Later: Story 3.3 charges `monthly_cost`; 3.4 and Epic 7 widen what an option can afford; 4.1 hangs the year end on continue; 4.4's ending shows the avatar (`look-1` default); 6.1 adds the plan actions and `plan_changed`; Epic 8 adds room layers and the full library.
