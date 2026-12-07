# Epic 2 Context: Start et liv og spill måned for måned

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Build the game's core loop and the kernel every later epic plugs into. A logged-in player picks a life goal, then one of six preset looks, gets a random pengegave and makes the first real choice with it, then plays month by month: active months bring one drawn event, quiet months a short summary on the hub, and wellbeing moves with the choices. Every action is saved on the server, so play survives a dropped connection or a switch of device without losing or repeating a choice. The epic lays down the pure engine, the one mutation pipeline, the ledger with cause links, deterministic draws, effect handlers, the selection step, the month loop, the player view and the frontend game client with its gates, plus the shared mirror scene, timeline and result list later screens reuse. It runs on a small starter set of events until Epic 8.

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

- **Start:** goal → look (`setup_avatar`) → pengegave and first choice (`setup_gift`). Month 1's only real choice is the pengegave; after it `pending` is `none`, never `event`. A player who stops during setup resumes at the first step not done, with no recap.
- **Months:** 60 months from January the year the player turns 15. A month has two parts: opening runs rule 1 up to savings interest, then the selection step; continuing applies the plan, wellbeing, (December) BSU, the rule 8 check and the month close, then opens M+1 in the same transaction. After month 60 the status becomes `completed` and further actions get `game_ended` (the ending itself is Story 4.4).
- **Continuing:** a quiet month waits for the player and is done in one tap; an active month can be continued only after its real choice (later also after a crisis). Empty evenings and unread messages never block. Every request names its month (`wrong_month` otherwise); continue and every plan action carry `plan_version` (`409 plan_changed` when stale).
- **Events (FR-46):** active months are config (default Jan/Apr/Jul/Oct). Each gets one event drawn uniformly from the eligible ones: age in range, required flags set, no blocking flags, not seen this playthrough. With none eligible the month is quiet. The gift event is never drawn. Every regular event has a free option; an option whose effects aren't all possible now is locked with what it lacks and refused as `invalid_option`.
- **Wellbeing** (stress, free time, social life, 0–100, weighted by life goal) is stored per option but never shown before the pick; it is applied by the wellbeing step at continue (Story 2.7).
- **Connection and devices (Story 2.8):** a lost response is retried with the same `request_id` 2, 5, 10 s after each failure, then every 30 s while visible; «Prøver fortsatt …» with «Prøv igjen» after `saving_notice_s`; retry at once on `online`. Offline: screen readable, options and continue locked, nothing queued. Another device's change or a turn refusal shows «Spillet ble oppdatert på en annen enhet.»
- **Seeds (Story 2.9):** seeded users are made only by scripted play through the pipeline, only in `local`/`ci`; CI users play `config/test-v1` and the frozen `library/test-v1/`, examiner users the newest library. View fixtures are dumped from them for Vitest, with a staleness check.
- **Refusals (every action):** game unchanged, current view returned, short plain-Norwegian message, own test with `null` and omitted fields tested separately, logged without email or password. A repeated `request_id` is never applied twice; one reused with a different action is `422 request_id_reused`.
- **Determinism and speed:** same start state, draws and choices give the same result (replay test on every PR). CI times month process+save over a seeded run against a config bound below 300 ms p90.
- Only the player's own game is reachable; the server takes the player from the session only.

## Technical Decisions

- **Pure engine (AD-1):** rules live only in `shared/engine` and `features/*/engine`; no I/O, clock, randomness, settings, database, web stack, network, threads, files, `open` or logging there (import-linter, ruff and an AST check enforce the full banned list).
- **One pipeline (AD-4, AD-5):** every state change is `POST /api/game/actions` `{request_id, playthrough_id, month, action}`, strictly validated through the one union `build_kernel()` makes. Start, continue, end-early and play-again are kernel members handled by the pipeline. Locks users → sessions → playthrough; `request_id` lookup first, then the `playthrough_id`/`month`/`plan_version` checks; refusals raised before the first write (`ActionRefused(code)` in a handler); `action_log` insert last. No read path opens a month.
- **Continue composition (AD-4, AD-9):** `apply_plan` (planned activities, then wellbeing), December step, rule 8 evaluation, `ledger.close_month(M)`, from month 49 `goals.record_month_end`; then `ledger.open_month(M+1)` and M+1's open-phase slots, ending with the kernel's selection step. Continue's result is the first entry of the new month's results; until the month summary exists, continue has no result and `close_month` stores the totals only (Story 2.6). The view runs `apply_plan`/December/rule 8 on a copy for after-the-plan figures and never closes a month.
- **Month-step slots (AD-21):** open phase: income, tax, fixed costs, everyday costs, unexpected expense, debt, savings interest, crisis recheck, then selection; continue phase: planned activities + wellbeing, December BSU, then kernel rule 8, close and goals. Slots with no handler are no-ops. Every registration has an explicit `order`; `backend/tests/kernel_order.txt` lists every slot, kernel step and registration and must be updated with each one.
- **Selection (AD-8):** propose and check are separate functions; proposers register `(kind, order, propose(state, ctx, month))`. The result lives in the kernel section `selection` `{month, event: {source: library, id, version} | null}` (added in Story 2.5, `STATE_SCHEMA` 2). `pending` is `event` when past the pengegave, `selection.month` is the current month, an event is stored and no choice record exists for it. Draws go through `draws.py` keys and the draw store; eligible lists are sorted by content id before indexing.
- **Continue guards and facts (AD-16, AD-21):** guards run in order and refuse with `409 cannot_continue` carrying the first reason. Facts are declared with name, type and default in `shared/engine/facts.py`; one provider per fact; a fact with no provider takes its default; `build_kernel()` fails on duplicates or undeclared facts.
- **Effects (AD-21, added in 2.5):** option effects are typed (`money`, `monthly_cost`, `flag_set`, `flag_clear`, owned by `life`, listed in `lists.yaml` `effect_kinds`) and registered with `add_effect_handler(kind, ParamModel, possible, apply)`; `apply` writes only its own section and balances only through `ledger.py`. A `monthly_cost` isn't charged at the pick; the fixed-cost step charges it from the next month (Story 3.3).
- **Month 60 (FR-49):** every action member declares whether its effect starts next month; in month 60 the view marks those as having no effect and hides their previews.
- **View and text (AD-13):** one `view()` from registered view parts; never the seed, draw store, future draws or unpicked wellbeing. `pending` (`none`, `setup_avatar`, `setup_gift`, `event`, `crisis_step`) and `cannot_continue` come from one engine function via the kernel's precedence table. The calendar (`year`, `calendar_month`, age) comes from one engine function over config `start_year`. All game text and kroner strings are rendered in the backend (U+00A0, U+2212, «kr»); the nickname is a view-time placeholder, never stored.
- **State shape (AD-21):** a new field in a section needs a default; adding a section or changing its shape needs a state upgrade step.
- **Frontend (AD-17–AD-19):** `gateFor(envelope, session)` order: start, ending, setup step, recap, result, event, crisis, year end; it reads `pending`/`year_end`, never infers from the month. Gate changes move focus to the new `h1`, set «<screen> · LifeMode» and announce once. One game client (`sendAction`, single-flight, «Lagrer …») is the only store writer; `plan_version` goes on continue. Transport failures (`unavailable`, `internal_error` at most once, no JSON `code`, timeout) are retried with the same `request_id`; every other code is a refusal. The store accepts an envelope only if its request was sent later and its `state_version` isn't lower. `GET /api/game` before the next input after `idle_refetch_s` or a tab return; if (`playthrough_id`, `state_version`) changed, the input is dropped. Turn refusals (`wrong_month`, `plan_changed`, `already_chosen`, `wrong_step`, and `game_changed` on a changed `playthrough_id`) show «Spillet ble oppdatert på en annen enhet.». A failed `GET` shows the offline bar instead of «Laster …» (Story 2.8). `reset()` also empties the live region. Colours only from `tokens.css`; the scene is a `shared/ui` primitive with named slots (avatar, room layers, stickers).

## UX & Interaction Patterns

- **Hub (surface 08):** timeline, the mirror with the nickname marker and stickers, «Denne måneden» with its chips, and one CTA; all four kept at 320 px. A quiet month has no event text and is finished in one tap. Continuing opens the next month's event first if it is active, otherwise its hub.
- **Timeline:** «<month> · <age> år · <year>» from the view, 12 segments where past (solid ink), current (coral, ink border, taller) and coming (paper, muted outline) differ by shape, not only colour. Below 768 px it ends with the player's initial as the menu link.
- **Stickers:** real links placed over the scene as siblings, never inside `role="img"`, each with its count or state as text; only for areas that are built (no link to what isn't built).
- **First screen (surface 01):** the mirror-selfie scene built with the shared `Scene` primitive, plus the hub's stickers, as the mockup draws it.
- **Event (surface 12):** dimmed mirror whose marker is the nickname; page title is the event's title; options with signed kroner, an unaffordable one locked with «Mangler …». **Result (13):** chips, outcome list in engine order, one «Fortsett».
- **Start surfaces (05–07):** radio cards for the goal; six looks recolouring the hoodie live; gift step on an inert January timeline.
- Locked controls use `aria-disabled` with `aria-describedby`; saving keeps focus on the chosen control.
- **Saving states (Story 2.8):** the chosen control reads «Lagrer …» and keeps focus, every option is `aria-disabled`; after 5 s «Prøver fortsatt …» replaces it in the same place. Offline bar: «Ingen nett. Du kan se, men ikke velge, før du er på nett igjen.», locked controls described by it, announced once. The hub's «Fortsett» follows the same rules.

## Cross-Story Dependencies

- **Done:** 2.1–2.5, 2.8 and 2.10. Loader, pipeline, start and setup actions, `sendAction`, store, `gateFor`, focus manager, ledger, draws, scene, timeline, look step, effect handlers, cause links, the result gate and the `selection` section exist and are reused. Until 2.6, tests and the e2e helper prepare `selection` by hand; 2.6 makes the selection step write it.
- **2.6** builds the month loop with its slots, the continue action and guard (`life`: real choice not made), the drawn-event proposer, the facts merge, `plan_version`, the month-60 completion, the live timeline, stickers, the hub and the first-screen scene. **2.7** fills the wellbeing step in the continue phase and adds the wellbeing chip. **2.8** was merged before continue, so 2.6's «Fortsett» follows 2.8's offline and saving rules itself (`deferred-work.md`, #254). **2.9** covers every action added before it, continue included; its seeds play through the pipeline from month 1, so they depend on continue.
- **Later:** Epic 3 registers money slots (costs, interest, `monthly_cost` charging); 4.1/4.4 add the year end and ending after month 60; 6.1 adds plan actions that bump `plan_version`; 7.5 adds the crisis guard and `continue_warning`; Epic 8 adds room layers and the full event library.

<!-- Merged 2026-12-07 with main after Story 2.8 (#255, #260): connection and devices, the game client's retry and refetch rules, saving states and seeds. Compiled 2026-12-06 from main after Story 2.5 (#248, #251), Story 1.9 and herding PRs: selection section and pending=event rule, effect handlers and effect kinds, invalid_option for unaffordable options, event-screen marker/title. -->
