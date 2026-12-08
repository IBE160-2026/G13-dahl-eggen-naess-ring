---
title: 'Story 8.1: See my belongings in the room'
type: 'feature'
created: '2026-12-06'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '84e0f8ad019713308d634e3073593ea1cfa4b29b'
context:
  - '{project-root}/.docs/implementation-artifacts/epic-8-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The mirror scene always shows the same room, so a player can't see what they own or what a choice changed (FR-34, NFR-2; AD-7, AD-13, AD-16, AD-19, AD-21; UX-DR7, UX-DR8).

**Approach:** A new `belongings` slice owns a `room` view part. Each layer (moped, licence, phone) picks its state from the playthrough's flags using room-state items in content. The view sends the state ids, the room's text alternative and, for each of the month's results, the room line. Every `Scene` turns the named SVG groups on and off from the state ids, and the result screen adds the room line to its outcome list.

**Decisions:**
- **No hub yet.** The hub (surface 08) comes with Story 2.6, which isn't built. The layers show on every scene that exists now: look (06), pengegave (07), event (12, dimmed) and result (13). The hub gets them for free when 2.6 renders `Scene` with the room. Story 8.1 in `epics.md` notes this.
- **Room states are content (addendum «Room state schema»).** `content/library/v1/room/R-NNN.yaml`, one file per state: `id`, `version`, `layer`, `state`, `requires` and `blocks` (flags), `picture` (key), `text` (what's in the room) and `changed` (what just changed when the room enters this state). `lists.yaml` gets `room_layers: [moped, licence, phone]`, with at most 6. The content check fails when, for any combination of a layer's flags, the number of matching states isn't exactly one.
- **States in v1:** moped `none`/`owned` (`owns_moped`); licence `none`/`moped`/`car` (`has_moped_licence`, `has_car_licence`; car wins); phone `whole`/`cracked`/`used` (new content flags `phone_cracked`, `phone_used`; used wins).
- **Flags:** `facts.py` declares `owns_moped`, `has_moped_licence` and `has_car_licence` (bool, default False, with no provider until 8.2–8.5), plus `content_flags` (default empty), which `life` provides from its `flags`. One shared function, `playthrough_flags(facts, library)`, returns the derived flags that are true plus the content flags. Story 2.6's selection step will use it too.
- **Change detection:** a result changed a layer when one of its lines came from an effect whose `changed_flag()` is among that layer's flags. The line then shows the layer's current state's `changed` text. Otherwise the result gets `outcome.room_same` («Rommet er som før.»), which moves out of the kernel's `render_result`. Known limit: if the same layer changes twice in one month, both results show the latest state.
- **Text alternative:** the room's `alt` is every layer's `text` in layer order. On a result whose room changed, the `changed` texts come first. The frontend adds them after the scene's own `alt` («… Mopeden står utenfor vinduet …»).
- **Drawing:** the groups `-lag-moped`, `-lag-hjelm`, `-lag-lapp` and `-lag-sprekk` are copied from the 2026-11-11 mockup into both arts, with fills as `--sc-*` tokens. The car licence reuses the card. A used phone switches `--sc-phone`/`--sc-phone-shade` to `scene-phone-used` and a new `scene-phone-used-shade` (`#3E434E`, from the mockup, added to DESIGN.md). The mockup's `glad` art has no crack, so a small crack scaled to its phone is added there, because DESIGN says every group is in both scenes.
- **Draft texts (Norwegian, reviewed in the PR):** moped none «Det står ingen moped utenfor vinduet.», owned «Mopeden står utenfor vinduet, og hjelmen ligger på esken.» / changed «Mopeden står nå utenfor vinduet.» (sold: «Mopeden er borte fra vinduet.»); licence none «Ingen lapp henger på speilet.», moped «Mopedlappen henger på speilet.», car «Førerkortet henger på speilet.»; phone whole «Mobilen er hel.», cracked «Mobilen er sprukket.», used «Mobilen er en brukt, grå mobil.», each with a short «nå» changed text.

## Boundaries & Constraints

**Always:** the frontend uses only the state ids and texts the view sends; layers follow flags, so a reload or another device shows the same room; colours only through `var(--sc-*)`; `belongings` never imports `life` and only reads facts and kernel sections; `kernel_order.txt`, `openapi.json` and `schema.d.ts` are regenerated.

**Never:** a typed fact or effect for moped or licences (8.2–8.5); events that set the phone flags (8.6–8.10); more than three layers; a state section for `belongings`; a state-schema bump.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Default room | new life, no flags | moped `none`, licence `none`, phone `whole`; alt names all three | N/A |
| Prepared flags | stub facts `owns_moped`, `has_car_licence` true | moped `owned`, licence `car`; groups moped, hjelm and lapp shown | N/A |
| Both phone flags | `phone_cracked` and `phone_used` | phone `used`, no crack | N/A |
| Choice cracks phone | event option `flag_set phone_cracked` | that result has the phone's `changed` line and no «Rommet er som før.»; the scene shows the crack in the same response | N/A |
| Choice with no room flag | money-only option | result line «Rommet er som før.» | N/A |
| Bad room content | two states match one flag combination, or none | content check and loader fail and name the layer | load fails |
| No playthrough | `status: none` | `room` part has the default states | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/shared/engine/facts.py` -- `FACTS` declarations; add 4 facts and `playthrough_flags`.
- `backend/app/shared/engine/content_model.py` -- add the `RoomState` model, `room_layers` in lists, room items in `LibraryVersion`; `EffectParams.changed_flag()` is the generic hook for which flag an effect touches.
- `backend/app/shared/content/loader.py`, `check.py` -- load `room/`; check the layer names, at most 6 layers, exactly one state per flag combination, and that the flags exist.
- `backend/app/shared/engine/view.py:249` -- drop the `room_same` append from `render_result`; keep `SceneView`.
- `backend/app/features/life/engine/facts.py`, `life/contrib.py` -- provide `content_flags` (new order constant).
- `backend/app/features/belongings/` (new) -- `__init__.py`, `contrib.py` (view part `room`), `engine/view.py` (`RoomPart`: `layers: list[RoomLayerView{layer,state,picture}]`, `alt`, `results: list[RoomResultView{result_id, outcomes: list[OutcomeView], alt}]`), `engine/ruff.toml` (copy from life), `tests/`. Mirror `life`'s layout; register the slice in `registry.py` the way `life` is.
- `backend/tests/kernel_order.txt` -- slice, facts and view part lines.
- `content/library/v1/lists.yaml`, `room/R-001…R-008.yaml` -- layers, the two phone flags, 8 states.
- `frontend/src/shared/ui/Scene/{Scene.tsx,art.tsx,Scene.module.css}` -- `room` prop → `--lag-*` and phone colour variables on the scene root; the groups as `display: var(--lag-x, none)`.
- `frontend/src/shared/ui/ResultView/ResultView.tsx` -- takes the room's outcome lines and alt for its result.
- `frontend/src/app/(start)/hjem/HjemStatus.tsx`, `features/life/{Avatar,Gift,Event}Screen.tsx` -- the route passes `view.room` down (AD-21 «route fills the scene's room-layer slots»).
- `.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/DESIGN.md` + `npm run tokens` -- `scene-phone-used-shade`.

## Tasks & Acceptance

**Execution:**
- [x] `content_model.py`, `loader.py`, `check.py` -- room-state schema, loading and the one-state-per-combination check, with tests -- addendum schema.
- [x] `lists.yaml`, `room/*.yaml` -- layers, phone flags, 8 states with the draft texts.
- [x] `facts.py`, `life/engine/facts.py`, `life/contrib.py` -- the 4 facts, `playthrough_flags`, the `content_flags` provider, with tests.
- [x] `features/belongings/**`, `registry.py`, `kernel_order.txt` -- the slice and its `room` part, with tests for the matrix rows through a test kernel with stub fact providers.
- [x] `shared/engine/view.py` + its tests -- remove the kernel's room line.
- [x] `openapi.json`, `schema.d.ts` -- regenerate.
- [x] `DESIGN.md`, `tokens.css`, `Scene/*`, `ResultView/*`, `HjemStatus.tsx`, the three life screens -- layers, alt and the room line, with Vitest for each state id and the result line.
- [x] `ARCHITECTURE-SPINE.md` (facts list, view parts: `room` owned by `belongings`), `addendum.md` (room schema `requires`/`blocks`/`changed`, `room_layers` in lists), `epics.md` 8.1 (hub note) -- source updates.

**Acceptance Criteria:**
- Given a reload or a second device, when the view loads, then the scene shows the same layers.
- Given the slice list, when `build_kernel()` runs, then `belongings` is registered and the golden order file matches.
- Given an event result that changed the phone, when it shows, then the scene's alt names the change first and the outcome list ends with the room line.

### Review Findings

Code review 2026-12-07 (`origin/main...story/8.1-eiendeler-i-rommet` without generated files; Blind Hunter, Edge Case Hunter, Verification Gap, Acceptance Auditor).

- [x] [Review][Decision] The room's hook for Stories 8.2-8.5 is refused by the content check — `view.py`'s docstring and Design Notes say 8.2's typed effects "only need to return their derived flag from `changed_flag()`", but `check.py` `_name_errors` (Story 2.6, AD-16) refuses any effect whose `changed_flag()` is a derived flag («content may require or block it, never set or clear it»), and `EffectParams.changed_flag()` is documented as the *content* flag. A moped purchase that returns `owns_moped` would fail the check. `changed_flag()` also returns one flag, so one effect can change only one room flag. **Resolved (1a):** `view.py`'s docstring and the Design Notes say so, and `epics.md` Story 8.2 has a note: 8.2 decides how its typed effects tell the room.
- [x] [Review][Decision] A result can claim a room change that didn't happen — `changed_layers` never compares the layer's state before and after: `phone_cracked` set while `phone_used` holds shows «Nå har du en brukt, grå mobil.»; setting an already-set flag repeats the «nå» text; and with two changes to one layer in a month the earlier result shows the later state's `changed` text (worse than the recorded limit). Not reachable in v1 (no v1 event sets a room flag); reachable from 8.6. A real fix needs each result's state before the choice, which the Never-list's "no schema bump" rules out now. **Resolved (2a):** a known limit in `view.py`'s docstring and the `epics.md` 8.1 note; Story 8.6 makes the room compare states (`epics.md` 8.6 note).
- [x] [Review][Decision] v1's E-004 «Leve med sprekkene» shows «Sprukket», but the room says «Mobilen er hel.» and «Rommet er som før.» — the option sets no `phone_cracked` (Never: phone-flag events, 8.6-8.10), and `e2e/event.spec.ts` now asserts that pair. **Resolved (3a):** the boundary stays; `epics.md` Story 8.6 notes the gap.
- [x] [Review][Patch] The scene's alt and the room's alt run together: «Speilbildet smiler: Spart Det står ingen moped …» [frontend/src/shared/ui/Scene/Scene.tsx:92]
- [x] [Review][Patch] No test sees the look screen (06) lose the room: assert its image's name ends with the room's alt [frontend/src/app/(start)/hjem/HjemStatus.test.tsx:197]
- [x] [Review][Patch] Scene test only checks that each layer group has some class; assert moped/hjelm → `lagMoped`, lapp → `lagLapp`, sprekk → `lagSprekk`, and in e2e that the default room hides the moped group [frontend/src/shared/ui/Scene/Scene.test.tsx:187]
- [x] [Review][Patch] The `epics.md` 8.1 note says both that 2.6 isn't built and that it's merged [.docs/planning-artifacts/epics.md:2226]
- [x] [Review][Patch] `test_the_content_flags_fact_is_the_set_flags` is left from the removed second provider and repeats 2.6's `test_life_provides_the_content_flags_that_are_set` [backend/app/features/life/tests/test_life_engine.py:66]
- [x] [Review][Patch] T-015's comment still says the room is Epic 8's and the kernel's; the `belongings` slice reads it now [content/library/v1/texts/T-015.yaml:1]

**Rejected:**
- Spec body (Code Map, Tasks, Design Notes) still names `playthrough_flags` and the `life` provider — the fix edits the spec under review; the Spec Change Log records the rename.
- `current_states` raises `ContentIdMissing`, whose advice is `clear-game-data` — low: unreachable, the content check proves exactly one state per flag combination.
- `picture` keys have no contract with the frontend map — low: only a content typo hits it, and the fix is a cross-stack test.
- Room `results` and the kernel's `results` have different preconditions — false: `view()` raises when a pinned config is missing, so content without config never reaches `build_room`.
- An empty `room_layers` still adds «Rommet er som før.» — false as harm: the kernel added that line to every result before this story.
- `render_result` lost its room line, so a result could show an empty list — false: `room` is null only with no library, and results need the library.
- A placeholder in a room text is reported twice — low: bad content only, and both messages are right.
- `ROOM_MAX_LAYER_FLAGS = 10` isn't in the addendum or a test — low: a guard v1's three-flag layers never reach.
- A changed result's alt repeats the change («… sprukket nå. … sprukket.») — follows the frozen «Text alternative» decision; the wording is the group's.
- The `changed` texts' word order is uneven — text polish, the group's.
- E-008 in the shared `REGULAR_EVENTS` moves `test_month` and `test_month_loop` — low: updated on purpose in the merge.
- The crack sits under the phone's shade in the selfie art — low: matches the mockup's order.
- The hub's layer variables aren't tested — low: the hub alt test proves `view.room` reaches its `Scene`, and `Scene.test` covers the variables.
- Room lines use `direction: "same"` — the kernel's room line did too; the spec keeps it.
- Spec says `in-review`, sprint status `in-progress` — this review's status step sets both.

## Implementation Notes

- **Picture keys.** The frontend maps each layer's `picture` (the addendum's «named key the frontend maps to its drawing») rather than the state id, so the car licence reuses the card without a frontend rule: `moped` → `--lag-moped`, `card` → `--lag-lapp`, `phone_cracked` → `--lag-sprekk`, `phone_used` → the used phone's colours, and `none`/`phone` draw nothing extra. An unknown key draws nothing.
- **`line_params`.** The kernel's `_line_params` in `shared/engine/view.py` is now public (`line_params`), so the room reads a line's effect params the same way the result renderer does.
- **Optional `room/`.** `room_layers` defaults to empty and the loader reads `room/` only when it exists; a listed layer with no states still fails (`room layer 'x': with no flags set, none of its states match`).
- **Mockup colours → tokens.** Wheels, seat and visor use `scene-ink`, hubs `scene-sill`, the helmet's highlight `scene-glint`, the card's edge `scene-ink`, its photo `scene-bed-base` and its lines `scene-hair-hi`; DESIGN.md says so. Only `scene-phone-used-shade` is new.
- **Fixtures.** The engine fixtures' library mirrors v1's room and adds E-008 (option 0 sets `phone_cracked`, option 1 costs money); the content-tree fixture has one layer, `moped`. The e2e specs' exact alt names now end with the room's alt.

## Spec Change Log

- 2026-12-07, merge of main (Story 2.6): main already had the `content_flags` fact with its `life` provider, every derived flag declared in `DERIVED_FLAGS`, and `event_flags_set(facts)`, which gives the same flags as `playthrough_flags`. To keep one function (AD-16), the room uses `event_flags_set`, and `playthrough_flags` and the second provider are gone; the frozen «Flags» decision reads with that name. The hub now exists, so `Hub` passes `view.room` to its `Scene`, as the frozen «No hub yet» decision foresaw (#278). Spine (Facts row) and `epics.md` note updated. KEEP: every layer, state and text as decided.
- 2026-12-07, code review: the room's hook for 8.2 (`changed_flag()` is a content flag's hook, refused for derived flags by the content check) and the room's change detection (no before/after compare) are recorded as limits for Stories 8.2 and 8.6, and E-004's crack stays out of the room until 8.6 (decisions 1a, 2a, 3a). The scene's alt gets a full stop before the room's when it has none. KEEP: the frozen decisions.
- 2026-12-07, second merge of main (Story 2.7): the result's chips now end with the wellbeing chips, and the kernel's outcome list still ends before the room's line, which the `room` part adds. Only docstrings and tests were combined. KEEP: every decision.
- 2026-12-07, third merge of main (Story 2.9): the Vitest fixtures are now views dumped from the CI seed users, regenerated here so each carries the `room` part. The CI users play `library/test-v1`, which has no room layers, so their room is empty and the result's «Rommet er som før.» sits in `room.results`, not in the result's outcomes. Tests of the room keep the hand-written `DEFAULT_ROOM` from library v1's texts, and `withRoom(view)` puts it on a dumped view.
- 2026-12-08, review of PR #283 (Sara, point 3): `library/test-v1` now has library v1's room (`room/R-001`–`R-008`, `room_layers`, `phone_cracked`, `phone_used`), the seed and the fixture dump are run again, and every dumped view carries the room. `DEFAULT_ROOM` and `withRoom` are gone; the room tests read `ROOM`, `ROOM_ALT` and `ROOM_SAME` from the dumped views, so the default room can't go stale (AD-20). The other states (owned, a licence, cracked, used) and the `changed` lines are still swapped in by hand in the tests, starting from a dumped room, until a CI user reaches one (8.2-8.6). Follow-up spec: `spec-8-1-room-in-test-v1.md`. KEEP: every decision.

## Review Triage Log

## Design Notes

The room part is pure over `vctx`: `flags = event_flags_set(vctx.facts)` (`playthrough_flags` until the merge of main, see Spec Change Log); per layer, the one state with `requires ⊆ flags` and `blocks ∩ flags = ∅`. For results it reads `section(state, ResultsSection).entries` and each line's effect params through `vctx.effects` (as the kernel's `_line_params` does) and asks `changed_flag()`. It names no effect kind. `changed_flag()` is a content flag's hook and the content check refuses a derived flag there (AD-16), so Story 8.2 decides how its typed effects tell the room (code review 2026-12-07, `epics.md` 8.2 note).

## Verification

**Commands:**
- `cd backend && uv run pytest` -- expected: all pass, including kernel order, content check and the room tests.
- `cd backend && uv run ruff check . && uv run lint-imports` -- expected: clean (`belongings` imports no slice).
- `cd frontend && npm run lint && npm run typecheck && npm test && npm run tokens:check && npm run api:check` -- expected: clean.

**Manual checks (if no CLI):**
- `docker compose up`, start a life and confirm surfaces 06, 07, 12 and 13 show phone `whole` and no moped. Set the flags in a local state and confirm moped, card and crack appear after a reload.
