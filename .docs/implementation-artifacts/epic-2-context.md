# Epic 2 Context: Start et liv og spill måned for måned

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

A logged-in player picks a life goal (and an avatar), gets a random pengegave and makes the first real choice with it, then plays month by month: active months bring a drawn event with options, quiet months finish in one tap, wellbeing moves with choices, and the game survives dropped connections and switching devices without losing or doubling a choice. This epic builds the engine core and the shared kernel every later epic plugs into (pipeline, ledger, draws, selection step, month loop, view, game client, gates), so its contracts must hold for Epics 3-10.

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

- **Saving and devices:** a choice counts only once the server confirms it; until then options are locked and no result shows. Retries never apply a choice twice. A stale device can't overwrite a newer choice; it reloads with «Spillet ble oppdatert på en annen enhet.» Offline: screen readable, options locked, nothing queued. Latest state is fetched on open, login, tab return, reconnect and after the idle time (5 min, config).
- **Start:** three life goals (save NOK 100,000 / debt-free with NOK 30,000 buffer / buy the NOK 60,000 experience), fixed for the life. The pengegave (NOK 10,000-30,000, config) is drawn once when the goal is confirmed and kept on resume; resuming continues at the first step not done, with no recap before the gift is shown. Month 1's real choice is always the pengegave; avatar (6 preset looks, nothing typed) is Extension and defaults to `look-1`.
- **Months:** 60 months (January at 15, `start_year` 2026). Active months default to January, April, July, October; an active month's event is drawn uniformly from eligible ones (age in range, required flags set, no blocking flags, not seen this playthrough); no eligible event means a quiet month. Continue is allowed once the real choice is made. Same start state, draws and choices always give the same result (replay test on every PR). After month 60 the life is `completed`.
- **Events:** each option has signed kroner and a stored wellbeing effect that is hidden until picked. An option the player can't afford is shown locked with the missing amount, and sending it is refused. Double taps apply once.
- **Wellbeing (rule 12):** stress, free time, social life, each 0-100; score = goal-weighted parts (weights, start values, threshold 50 and band offset 10 from config). Bands: `bad` below threshold, `warn` threshold to +9, `good` from +10; stress banded as 100 − stress. Average so far shown from month 19.
- **Every effect has a cause:** a choice that exists in the playthrough, or a system rule.
- **Wrong input:** each refusal leaves the game unchanged, returns the current view, shows plain Norwegian, has its own test (`null` and omitted tested separately), and logs no email/password/nickname.
- **Privacy:** the player comes only from the session; another player's `playthrough_id` is refused; nothing from a previous player survives logout on a shared PC.
- **Performance:** month process + save p90 ≤ 300 ms; CI gates on a lower bound from config.

## Technical Decisions

- **Pure engine:** `apply(state, action, content, seed, kernel)` with no DB, clock, randomness, network or file access (enforced by import-linter and ruff bans). All game rules and figures live in engine packages.
- **One pipeline:** every game mutation is `POST /api/game/actions` with `{request_id, playthrough_id, month, action}` (`plan_version` on continue). Lock order users → sessions → playthrough. `request_id` lookup first (replay returns the stored result; reuse with a different action is `422 request_id_reused`), then turn checks. Refusals raise before any write; the `action_log` insert is the last write. One `AsyncSession` per request; handlers never commit or roll back.
- **Storage:** one `playthroughs` row per user with indexed columns plus the whole state as JSONB (the document is the authority); append-only `action_log`. Decimals stored as strings. State shape changes need an upgrade step.
- **Determinism and money:** one seed per playthrough from `secrets`, except the seed CLI's `StartOverride`, which pins a fixed seed, library and id (Story 2.9, AD-4); every draw from `(seed, month, draw key)` via SHA-256 in `draws.py`, stored in the draw store and read back; tests pre-fill the draw store. Money is `int` kroner; rates are `Decimal` from quoted YAML strings; a float fails the load.
- **Content:** versioned YAML in `content/config/vN/`, `content/library/vN/` (and `test-vN` folders: `config/test-v1` and `library/test-v1` are unfrozen, content PRs never touch them, and only engine stories edit them, AD-7/AD-14), validated into the engine's Pydantic model at startup; one item-check function used by both loader and CI content check; game text may not write a four-digit year or month name. Missing content ids fail through one lookup function as `500 internal_error`.
- **Ledger:** every balance change goes through `ledger.py` with a cause and a flow class; month totals opened/closed by the month loop.
- **Selection step:** propose and check are separate; stored item carries `source: library`, id and version; flags read only from facts.
- **Vertical slices:** `life` slice plus kernel in `shared/`. Cross-slice behaviour only through extension points (month-step slots, actions with `starts_next_month`, start hooks, effect handlers, selection proposers, continue guards, facts with defaults, view parts). Explicit `order` on registrations; `backend/tests/kernel_order.txt` golden file must be updated when registrations change.
- **API contract and view:** committed OpenAPI is the contract; generated TS types. One `view()` builds the player view; it never exposes the seed, draw store, future events or unpicked wellbeing effects. All text and formatted amounts (U+00A0, U+2212, «kr») come from the engine; the frontend never formats or computes a figure. Envelope: `{result?, state, server_time, recap_threshold, client_times}`; `result` is only `{result_id, replayed}`. Errors use one `AppError` and stable codes (409 turn, 422 input).
- **Frontend:** `gateFor(envelope, session)` decides gate screens in fixed order from `status`/`pending`; URL decides the area. One game store and `sendAction` in `shared/api/` (only place that fetches): single-flight, same `request_id` on retry at 2/5/10 s then every 30 s while visible, sequence numbers reject stale responses, `reset()` on logout. One focus manager moves focus to the new `h1` and sets «<screen> · LifeMode» on gate changes.
- **Seeds and fixtures:** seeded users are made by scripted play through the pipeline (never by writing state), only in `local`/`ci`; CI users play `test-v1` content; view fixtures for Vitest are dumped from seeds and checked for staleness.
- **Tests:** engine tests without DB; DB tests on Postgres 17; cross-slice, replay, seed and two-player tests in `backend/tests/`; Playwright with axe gate.

## UX & Interaction Patterns

- Start surfaces (05 goal, 06 look, 07 gift) are full-screen gates with no tabs; options as radio cards. Surface 07 shows the inert timeline, the mirror and the gift options.
- Mirror scene: inline SVG, only the artwork is `role="img"` with a text alternative including the marker; the Kalam marker shows the full nickname (max two lines, never cut).
- Timeline: «<month> · <age> år · <year>», 12 segments differing by shape not only colour.
- Hub (08): timeline, mirror with stickers as real links with count text, «Denne måneden», one CTA; a quiet month finishes in one tap; works at 320 px.
- Event (12): dimmed mirror, facts from the engine, options as buttons with signed kroner; locked options read «Mangler …». Result (13): chips, outcome list in engine order, one «Fortsett».
- Wellbeing tile (18): score/100 with status word, three parts with bar, dot and word («lavt/middels/høyt», «bra/ok/lite»); never colour alone.
- Saving: chosen option reads «Lagrer …», others `aria-disabled`; after 5 s «Prøver fortsatt …» with «Prøv igjen». Offline bar: «Ingen nett. Du kan se, men ikke velge, før du er på nett igjen.»
- Locked controls stay focusable with `aria-disabled` and a described reason. Use the fixed word list (e.g. «trivselsmålet», «livsmålet»).

## Cross-Story Dependencies

- Builds on Epic 1 (accounts, sessions, `/hjem`, the app shell, tokens and shared UI primitives).
- 2.1 (content loading) comes first; 2.2 builds pipeline, store and gates used by all later stories; 2.3 builds ledger, draws, scene and timeline; 2.5 adds effect handlers and results; 2.6 adds the month loop, selection and facts; 2.7 adds wellbeing and its chip on results; 2.9 seeds depend on the full loop.
- Later epics extend these through extension points: savings and costs (Epic 3), year end and endings (Epic 4), messages (Epic 5), plan actions with `plan_version` and wages (Epic 6), crises (Epic 7), full event library (Epic 8). Every endpoint added later joins the two-player isolation tests (2.10).
