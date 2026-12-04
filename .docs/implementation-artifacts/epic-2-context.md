# Epic 2 Context: Start et liv og spill måned for måned

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

A logged-in player picks a life goal and an avatar, gets a random pengegave and makes the first real choice with it, then plays month by month: active months (January, April, July, October) with a drawn event, quiet months finished in one tap, with wellbeing shown and every krone traced to a cause. Play continues safely on a bad connection or another device, with nothing lost and nothing applied twice. The epic builds the game kernel that every later slice plugs into: the pure engine, the one mutation pipeline, the ledger, content loading, the player view, the game client and the gates. Stories 2.1-2.3 are done. 2.4 (avatar) is the next story and an Extension: if it is cut, the start goes straight from the goal to the pengegave.

## Stories

- Story 2.1: Write game figures and events as checked YAML (done)
- Story 2.2: Choose my life goal and start a life (done)
- Story 2.3: Get the pengegave and make my first choice (done)
- Story 2.4: Pick my avatar (Extension, slice `life`)
- Story 2.5: Make a choice in an event and see what happened
- Story 2.6: Continue to the next month
- Story 2.7: See how I'm doing
- Story 2.8: Keep playing on a bad connection and on another device
- Story 2.9: Log in as a seeded test player
- Story 2.10: See only my own game

## Requirements & Constraints

- **Start order:** goal, then avatar, then pengegave. The playthrough starts when the goal is confirmed, and the pengegave is drawn then. If play stops during setup, the next login resumes at the first step not done, with no recap, and never asks a done step again. The pengegave amount is never shown before its own screen.
- **Avatar (FR-10, Story 2.4: FR-10, FR-11, AD-17, UX-DR37):** the player picks one of six preset looks, and nothing is typed. The nickname belongs to the account, not the avatar. The avatar is shown with the money and wellbeing (the mirror) and on the ending. If no look is picked, or the story is cut, the scene and the ending use the default `look-1`.
- **Pengegave (FR-11):** NOK 10,000-30,000, drawn once and stored. Month 1's real choice is the fixed gift event's options, with 2-4 shown and none locked. Month 1 has no other event.
- **Months (FR-12, FR-49, FR-14, FR-46a/b):** a fixed rule 1 order, replayable from the seed and the choices. An active month's event is drawn uniformly from the eligible ones, with no repeats. With none eligible, the month is quiet. Continuing needs the month's real choice to be made first.
- **Events (FR-13, FR-45):** options show signed kroner. The wellbeing effect is hidden until the pick. An option the player can't afford shows the missing amount and is locked. A double tap applies the choice once.
- **Wellbeing (FR-33):** the score and three parts are 0-100, weighted by the life goal. The bands are set from the threshold in config. The average so far shows from month 19.
- **Cause links (FR-36):** every money change goes through the ledger with a choice or system cause.
- **Saving and devices (FR-6, FR-7, FR-8):** a choice counts only when the server confirms it. Retries never apply a choice twice. A stale device is refused and reloads. Offline locks the controls and queues nothing.
- **Robustness (NFR-7):** every refusal leaves the game unchanged, returns the current view with a short Norwegian message, has its own test (`null` and omitted fields tested separately), and is logged without email, password or nickname. The avatar is one of the player inputs the server accepts. A missing or wrongly typed one is refused, like any other input.
- **Isolation (FR-2, NFR-3):** the player comes only from the session, and a foreign `playthrough_id` gets `409 game_changed`.

## Technical Decisions

- **Engine (AD-1, AD-6):** pure, with no DB, clock, `random` or `uuid4`. Money is `int` kroner. Rates are `Decimal` from quoted YAML strings. Draws come from `(seed, month, draw key)` through `draws.py`, and tests pre-fill the draw store.
- **One pipeline (AD-4, AD-5):** every game change is `POST /api/game/actions` with `{request_id, playthrough_id, month, action}`. The pipeline locks users, then sessions, then the playthrough. It checks `request_id` replay first, then the playthrough, month and plan version. It writes the snapshot and appends `action_log` last, in one transaction. Setup steps before the first choice are game requests for month 1. The start action is a kernel member. The avatar is a separate `life` action member, registered through `add_action`, and a handler refuses with `ActionRefused(code)` before it changes anything. Story 2.4 changed the spine's start-hook row: `life` stores only the goal at start, and the avatar is its own `life` action (`avatar_choice`), the setup step after the start.
- **Player view (AD-13):** built by one `view()` from the slices' view parts. It carries `pending` (`none`, `setup_avatar`, `setup_gift`, `event`, `crisis_step`), set by the same engine function that decides `cannot_continue`. It never carries the seed, the draw store, future draws or the effects of options not yet picked. All game text and money strings come formatted from the engine (U+00A0, U+2212, «kr»).
- **Content (AD-7):** look ids `look-1` to `look-6` are in `lists.yaml`, and the content check fails on names that aren't in the list. One `check_item` function serves both the loader and CI. Text kinds are `start`, `gift` and `result`.
- **Slices (AD-21):** a story's code goes in `backend/app/features/life/` and `frontend/src/features/life/`, and in `shared/` only for named kernel parts. A slice never imports another slice. Its state section is a model with defaults. Adding a field to a section needs a state-upgrade step, and the composed-schema check fails without one. A new registration updates `backend/tests/kernel_order.txt`.
- **Frontend (AD-17, AD-18, AD-19):** `gateFor` order is start screens, ending, setup step (from `pending`), recap, result, event, crisis, year end. Setup steps are full-screen gates with no tabs, and a setup `pending` clears `recapDue`. `sendAction` is single-flight («Lagrer …»), and only `shared/api/` fetches. Colours exist only in the generated `tokens.css`. The scene is the shared `Scene` primitive in `shared/ui/` (built in 2.3) with slots that routes fill. The avatar sets `--sc-hoodie` and `--sc-hoodie-shade` from the view's look id, through `scene-look-N-hoodie` and `scene-look-N-shade`. No hex values go in code.

## UX & Interaction Patterns

- **Surface 06, the avatar picker:** a full-screen setup step between 05 (the goal) and 07 (the pengegave). It shows six preset looks, and picking one recolours the mirror figure's hoodie in the scene. Look 1 is the default.
- **The mockup's pattern for 06** (the spine wins if they differ): the heading «Hvordan ser du ut?» and a group labelled «Utseende» with six round 48 px swatches. Each swatch is a toggle button with `aria-pressed` and an accessible name («Genser 1»…). The selected swatch has an ink border and a coral ring. The mirror previews the look live, and one primary button confirms. The mockup draws 05 and 06 on one screen. The story makes them separate steps.
- **Accessibility:** targets are at least 44 × 44 px. Selection is never shown by colour alone (use `aria-pressed` and the ring). Changing the selection never re-renders the group, so focus and arrow keys keep working. Saving keeps focus on the control and shows «Lagrer …». A gate change moves focus to the new `h1`, sets «<screen> · LifeMode» and announces it through the one live region. Only the scene artwork is `role="img"`, and its text alternative comes from the view. axe gates every gate in CI.
- **Other surfaces in this epic:** 05 has the goals as option radio cards. 07 shows the gift, the inert timeline, the mirror and the gift options. 12 is the event, with the dimmed mirror and four facts. 13 is the result, with chips, the outcome list and one «Fortsett». 08 is the hub, with the timeline «<month> · <age> år · <year>», stickers as links outside the image, and the CTA, which must still fit at 320 px. 18 is the wellbeing tile, where every band has a word. 28 is the offline bar.

## Cross-Story Dependencies

- 2.4 builds on 2.2 (the start action, `gateFor`, the focus manager) and 2.3 (the `Scene` with `--sc-*` and `setup_gift`). It changes the step after the goal to `setup_avatar`, so confirming a look leads to `setup_gift`. 2.3's tests and seeds that expect `setup_gift` straight after the start must follow.
- The ending (Story 4.4) shows the chosen look, or `look-1`.
- 2.5 reuses 2.3's result gate. 2.7 adds the wellbeing chip. 2.6 makes the timeline live and adds stickers. 2.8 hardens the client from 2.2. 2.9's seeded users play through the pipeline, so a new setup step must be part of their scripts. 2.10's two-player tests cover every endpoint added later.
- Later slices plug in only through the kernel's extension points from 2.2-2.7.
