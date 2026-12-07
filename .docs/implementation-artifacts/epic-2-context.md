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

- **Start:** goal → look (`setup_avatar`) → pengegave and first choice (`setup_gift`). Month 1's only real choice is the pengegave; after it `pending` is `none`, never `event`, and month 1 is never drawn. A player who stops during setup resumes at the first step not done, with no recap.
- **Months:** 60 months from January the year the player turns 15. A month has two parts: opening runs rule 1 up to savings interest, then the selection step; continuing applies the plan, wellbeing, (December) BSU, the rule 8 check and the month close, then opens M+1 in the same transaction. After month 60 the after-month-60 slot runs, the status becomes `completed` and further actions get `game_ended` (the ending itself is Story 4.4).
- **Continuing:** a quiet month waits for the player and is done in one tap; an active month can be continued only after its real choice (later also after a crisis). Empty evenings and unread messages never block. Every request names its month (`wrong_month` otherwise); continue carries `plan_version` (`409 plan_changed` when stale), which resets when a month opens. The plan actions that bump and check it come in Story 6.1.
- **Month 60 (FR-49):** the hub says that continuing ends this life, and actions whose effect starts next month are shown as having no effect, with no previews.
- **Events (FR-46):** active months are config (default Jan/Apr/Jul/Oct). Each gets one event drawn uniformly from the eligible ones: age in range, required flags set, no blocking flags, not seen this playthrough. With none eligible the month is quiet. The gift event is never drawn. Every regular event has a free option; an option whose effects aren't all possible now is locked with what it lacks and refused as `invalid_option`.
- **Wellbeing** (stress, free time, social life, 0–100, weighted by life goal) is stored per option but never shown before the pick; it is applied by the wellbeing step at continue (Story 2.7).
- **Refusals (every action):** game unchanged, current view returned, short plain-Norwegian message, own test with `null` and omitted fields tested separately, logged without email or password. A repeated `request_id` is never applied twice; one reused with a different action is `422 request_id_reused`.
- **Determinism and speed:** same start state, draws and choices give the same result (replay test on every PR). CI times month process+save over a seeded run against a config bound below 300 ms p90.
- Only the player's own game is reachable; the server takes the player from the session only.

## Technical Decisions

- **Pure engine (AD-1):** rules live only in `shared/engine` and `features/*/engine`; no I/O, clock, randomness, settings, database, web stack, network, threads, files, `open` or logging there (import-linter, ruff and an AST check enforce the full banned list).
- **One pipeline (AD-4, AD-5):** every state change is `POST /api/game/actions` `{request_id, playthrough_id, month, action}`, strictly validated through the one union `build_kernel()` makes. Start, continue, end-early and play-again are kernel members handled by the pipeline. Locks users → sessions → playthrough; `request_id` lookup first, then the `playthrough_id`/`month`/`plan_version` checks; refusals raised before the first write (`ActionRefused(code)` in a handler); `action_log` insert last. No read path opens a month.
- **Actions:** registered with `add_action(model, handler, starts_next_month=…)`; the flag is required, and in month 60 the view lists such actions in `no_effect_actions`.
- **Continue composition (AD-4, AD-9):** `apply_plan` (planned activities, then wellbeing), December step, rule 8 evaluation, `ledger.close_month(M)`, from month 49 `goals.record_month_end`; then `ledger.open_month(M+1)` and M+1's open-phase slots, ending with the kernel's selection step. Until the month summary exists, continue has no result (no result gate) and `close_month` stores the totals only. The view runs `apply_plan`/December/rule 8 on a copy for after-the-plan figures and never closes a month.
- **Month-step slots (AD-21):** registered with `add_month_step(slot, order, handler)`. Open: `income`, `tax`, `fixed_costs`, `everyday_costs`, `unexpected_expense`, `debt`, `savings_interest`, `crisis_recheck`, then kernel step `selection`; continue: `planned_activities` (+ wellbeing), `december_bsu` (December only), then kernel rule 8, `close_month` and goals; after month 60: `ending`. Slots with no handler are no-ops; kernel steps not built yet join with the stories that build them. Every registration has an explicit `order`; `backend/tests/kernel_order.txt` lists every slot, kernel step, month step, continue guard, selection proposer and action (` starts_next_month` marked) and must be updated with each one.
- **Selection (AD-8):** proposers register via `add_selection_proposer(kind, order, propose)`, return candidates and never draw; the kernel refuses an unknown kind. The one step checks eligibility, sorts by content id and draws under its own draw key. The result lives in the kernel section `selection` `{month, event: {source: library, id, version} | null}`. `pending` is `event` when past the pengegave, `selection.month` is the current month, an event is stored and no choice record exists for it.
- **Facts (AD-16, AD-21):** declared with name, type and default in `shared/engine/facts.py`; one provider per fact; no provider means the default; `build_kernel()` fails on duplicates or undeclared facts. The selection check reads every flag from facts only: content flags from `content_flags` (provided by `life` from its flags), derived flags from their boolean facts.
- **Continue guards:** `add_continue_guard(order, guard)`; run in order, refuse with `409 cannot_continue`; the reason goes to the log, the player sees the code's message.
- **Effects (AD-21):** typed option effects (`money`, `monthly_cost`, `flag_set`, `flag_clear`, owned by `life`, listed in `lists.yaml` `effect_kinds`) registered with `add_effect_handler(kind, ParamModel, possible, apply)`; `apply` writes only its own section and balances only through `ledger.py`. A `monthly_cost` is charged by the fixed-cost step from the next month (Story 3.3).
- **View and text (AD-13):** one `view()` from registered view parts; never the seed, draw store, future draws or unpicked wellbeing. `pending` and `cannot_continue` come from one engine function. The calendar (`year`, `calendar_month`, age, `next_month_name`, null in month 60) comes from one engine function over config `start_year`. The hub's texts come in `hub`: `heading`, `scene`, `summary`, `continue_label` (null once completed) and `completed`. All game text and kroner strings are rendered in the backend (U+00A0, U+2212, «kr»); the nickname is a view-time placeholder, never stored.
- **State shape (AD-21):** a new field in a section needs a default; adding a section or changing its shape needs a state upgrade step.
- **Frontend (AD-17–AD-19):** `gateFor(envelope, session)` order: start, ending, setup step, recap, result, event, crisis, year end; it reads `pending`/`year_end`, never infers from the month. Gate changes move focus to the new `h1`, set «<screen> · LifeMode» and announce once. One game client (`sendAction`, single-flight, «Lagrer …») is the only store writer; `plan_version` goes on continue. Turn refusals (`wrong_month`, `plan_changed`, `already_chosen`, `wrong_step`) show «Spillet ble oppdatert på en annen enhet.». `reset()` also empties the live region. Colours only from `tokens.css`; the scene is a `shared/ui` primitive with named slots (avatar, room layers, stickers).

## UX & Interaction Patterns

- **Hub (surface 08):** timeline, the mirror with the nickname marker and stickers, «Denne måneden», and one CTA; all four kept at 320 px. A quiet month has no event text and is finished in one tap. Continuing opens the next month's event first if it is active, otherwise its hub.
- **«Denne måneden»:** until wage and spending exist (Epics 3 and 6) it shows one sentence from texts instead of chips: a quiet one, another after the month's event is chosen, and in month 60 «Siste måned. Når du fortsetter, er livet ferdig.». CTA: «Fortsett til <next month>», «Se hvordan det gikk» in month 60. Once the life is completed, a short text («Livet ditt er ferdig. Slutten kommer snart.») stands in for the CTA until Story 4.4; «Meny» still works.
- **Timeline:** «<month> · <age> år · <year>» from the view, 12 segments where past (solid ink), current (coral, ink border, taller) and coming (paper, muted outline) differ by shape, not only colour. Below 768 px it ends with the player's initial as the menu link.
- **Stickers:** placed over the scene as siblings, never inside `role="img"`, in one shared sticker look (28px round icon, slight tilt, stuck shadow, straightening on hover). On the hub they are real links, each with its count or state as text, only for areas that are built (none yet); on 01 they are plain-text teasers.
- **First screen (surface 01):** the mirror-selfie scene built with the shared `Scene` primitive, with no marker and the mockup's three teasers «Første jobb», «Konsert lørdag?» and «Kredittkort fra 18» as plain text in the shared sticker look, not links: a logged-out player has no area to open (SE, 2026-12-06).
- **Event (surface 12):** dimmed mirror whose marker is the nickname; page title is the event's title; options with signed kroner, an unaffordable one locked with «Mangler …». **Result (13):** chips, outcome list in engine order, one «Fortsett».
- **Start surfaces (05–07):** radio cards for the goal; six looks recolouring the hoodie live; gift step on an inert January timeline.
- Locked controls use `aria-disabled` with `aria-describedby`; saving keeps focus on the chosen control.

## Cross-Story Dependencies

- **Done:** 2.1–2.5, 2.10 and 2.6 part 1 (month loop and slots, continue with its guard and `plan_version`, the selection step with the drawn-event proposer, the `content_flags` fact, month-60 completion, the live timeline, the `Scene` stickers slot and the hub). The e2e helper still prepares `selection` to put a given event in month 1, which is never drawn.
- **2.6 part 2 done:** 01 has the selfie scene with no marker and the three plain-text teasers in the shared sticker look.
- **2.6 part 3 done:** CI's own step «Month p90 bound (NFR-9)» (`tests/test_month_p90.py`) plays a seeded life on the play library and fails when the p90 of its 60 `continue`s' logged server time is above `MONTH_P90_BOUND_MS` (default 200 ms). AD-7 names it as the fourth CI step that may load a play library. All three parts of 2.6 are built.
- **2.7** fills the wellbeing step in the continue phase and adds the wellbeing chip. **2.8–2.9** cover every action added before them (continue included); 2.9's seeds play through the pipeline from month 1, so they depend on continue.
- **Later:** Epic 3 registers money slots (costs, interest, `monthly_cost` charging) and, with Epic 6, the hub's chips; 4.1/4.4 add the year end and the ending after month 60; 6.1 adds plan actions that bump and check `plan_version`; 7.5 adds the crisis guard and `continue_warning`; Epic 8 adds room layers and the full event library.

<!-- Compiled 2026-12-06 after Story 2.6 part 1 (96f823a) and the month-60 follow-up (2442c66): slot names and registration functions, flags read from facts, starts_next_month/no_effect_actions, hub view texts, the quiet-month sentence and completed hub, plan_version for plan actions moved to 6.1, remaining 2.6 parts. -->
