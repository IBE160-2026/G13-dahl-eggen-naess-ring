---
title: 'Story 2.6: Continue to the next month (part 1: the month loop)'
type: 'feature'
created: '2026-12-06'
status: 'done'
baseline_commit: '938ca9ee4c3c79fe2f28d9addc46d47487058d2c'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-2-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A life stops after its first month: there is no `continue` action, no month-step slots, no selection step that stores the next event, and the hub (surface 08) is still Epic 1's placeholder. Story 2.6 lets the player finish a month and move on, month by month, to month 60 (FR-49, FR-12, FR-14, FR-46a, FR-46b, NFR-9; AD-4, AD-5, AD-6, AD-8, AD-13, AD-16, AD-17, AD-18, AD-21; UX-DR6, UX-DR9, UX-DR38).

**Approach:** A kernel `continue` action, handled by the pipeline like `start`, closes month M and opens M+1 in one transaction. It runs the month-step slots in their spine order (all no-ops until later stories register handlers), checks the registered continue guards and `plan_version` first, and runs the AD-8 selection step when M+1 is an active month. The hub becomes the real surface 08 with the timeline, the mirror and one CTA.

**Decisions:**
- **Scope split (decided by the human, 2026-12-06):** this spec is part 1. The first screen's scene (surface 01) and the CI p90 timing gate are parts 2 and 3, each its own `Story 2.6:` PR (`deferred-work.md`). The story stays `in-progress` until all three are merged.
- **Month 1 is never drawn:** it is always the pengegave (FR-46a), so the selection step runs only when it opens months 2-60.
- **Selection:** proposers return candidates and never draw; the kernel's step checks eligibility (age in months `180 + month − 1` within the event's range, all `requires_flags` set, no `blocks_flags` set, not chosen earlier in this playthrough), sorts by id and draws one index under its own draw key (AD-6). Only regular events are proposed. A content flag is read from `life.flags`; a derived flag from the boolean fact of the same name, and every `derived: true` flag in `lists.yaml` gets a declared fact defaulting to false. No eligible event, or a non-active month: the month is quiet and `selection` stores `{month, event: null}`.
- **"Not seen"** is read from the choice records' event ids, so the state shape and `STATE_SCHEMA` stay as they are.
- **The guard:** `life` registers one continue guard that refuses while `pending` is not `none` (setup steps included), so `pending` and `cannot_continue` come from the same rule (AD-13).
- **Check order on a request:** `request_id` replay, `game_changed`, then `game_ended` (status not `active`), `wrong_month`, then for continue `plan_changed`, then the guards. `plan_version` is reset to 0 when a month opens (AD-4).
- **After month 60:** the after-month-60 slot runs (empty until Story 4.4 calculates the ending there), then the pipeline sets `completed`; the view keeps month 60.
- **Starts next month:** `add_action` takes a required `starts_next_month` flag. No member built so far sets it; in month 60 the view lists such actions as having no effect, tested with a stub.
- **After continue:** an active month opens on its event screen (gate order, AD-17), a quiet month on the hub. Continue returns no `result_id`, so no result gate. The CTA label comes from the view: «Fortsett til <next month>», and «Se hvordan det gikk» in month 60 (mockup `V.hjem`).
- **Stickers:** `Scene` gets a stickers slot outside `role="img"`, each a real link with its text. No game area is built yet, so the hub passes none.
- **Spec size kept** at about 3,500 tokens, one spec for part 1 (decided by the human, 2026-12-06).
- **«Denne måneden» before money exists (decided by the human, 2026-12-06):** the heading «Denne måneden» and one sentence from texts, e.g. «En rolig måned. Ingenting nytt skjedde.», with no chips. Zero chips would read as a wage and spending of 0 kr, which is wrong. The chips (wage, spending, interest) come with the stories that build them (Epic 3 and 6).
- **A completed life before Story 4.4 (decided by the human, 2026-12-06):** the hub replaces the CTA with a short text from texts, e.g. «Livet ditt er ferdig. Slutten kommer snart.», so the player understands what happened; «Meny» still works. Story 4.4 replaces it with the ending. Both texts are drafts the group may polish in `texts/`.
- **Refusal notices** stay as today (the server's message). Aligning them with AD-18's «Spillet ble oppdatert på en annen enhet.» is Story 2.8 (#203).

## Boundaries & Constraints

**Always:** the engine stays pure (AD-1); only `ledger.py` writes balances; `core` is written only by the pipeline; refusals come before the first write, return the view and leave the row and `action_log` unchanged; every draw is stored before the player sees it; the frontend never formats a month or a figure; colours only from tokens; one polite live region; `sendAction` single flight, never retried.

**Never:** wage, tax, costs, interest, wellbeing, BSU, rule 8, goals or the ending (later stories; their slots stay empty); plan actions (Story 6.1); messages and `continue_warning` (Epics 5 and 7); the surface 01 scene and the CI p90 gate (parts 2 and 3); a seed CLI (Story 2.9).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Continue to a quiet month | month 1, gift done; `continue{plan_version: 0}`, month 1 | month 2 open, `plan_version` 0, `selection` `{2, null}`, `pending` `none` | N/A |
| Continue to an active month | month 3 done; continue | month 4 open; one eligible regular event stored with `source: library`, id, version; `pending` `event` | N/A |
| None eligible | active month, every event seen or out of age | quiet month, `event: null` | N/A |
| Real choice not made | `pending` `event` or a setup step | nothing changes | `409 cannot_continue` + view |
| Wrong month / stale plan | `month` ≠ current; `plan_version` ≠ state | nothing changes | `409 wrong_month` / `409 plan_changed` + view |
| Month 60 | continue in month 60, choice made | after-60 slot runs; status `completed`; month stays 60 | later actions: `409 game_ended` + view |
| Same request twice | same `request_id` | replayed answer; no second month | N/A |
| Replay | a seeded 60-month run's `action_log` | replaying it from the start state gives identical states every month | test fails on any difference |
| Bad kernel | two providers for a fact, provider for an undeclared fact, duplicate `order` or key, unknown slot | `build_kernel()` raises a named error | named error |

</frozen-after-approval>

## Code Map

**Kernel and pipeline** (`backend/app/shared/engine/`)
- `kernel.py`: builder points `:328-419`, `build()` `:436-475` with `_unique_orders` `:299`, `order_lines()` `:238-270`, `check_owned_sections` `:277`. Add month-step slots (the spine's AD-21 table, names and kernel steps), `add_month_step(slot, order, run)`, `add_continue_guard(order, guard)`, `add_selection_proposer(kind, order, propose)`, `starts_next_month` on `add_action` (`:348`), and build errors for an unknown slot and a duplicate key across slices. List all of them in `order_lines()`.
- `pipeline.py:62-86`: `_start` is the model; add a `continue` branch (kernel member, no handler). `refusals.py:15`: add `cannot_continue`, `plan_changed`, `game_ended` (409, `turn`).
- `ledger.py` `open_month` (~`:183`): add `close_month(M)`. `draws.py:33-64`: add the selection key function next to `pengegave_key` `:50`.
- `selection.py:22-42`: `StoredItem`, `SelectionSection`, `open_event`; add the selection step (propose → eligible → sort → draw). `state.py:34-47`: `GameCore` already has `status` and `plan_version`; no schema step. `facts.py:27-52`: declare `owns_moped`, `experience_bought`, `steady_monthly_wage` and the derived flags. `view.py`: `calendar_for` `:167` (add the next month's name for the CTA), `PENDING_PRECEDENCE` `:125-156`, the month-60 no-effect list.

**`life` slice** (`backend/app/features/life/`)
- `contrib.py`: register the drawn-event proposer and the guard. `event.py:43-54` (`month_event`) and `gift.py:45` are unchanged. Event fields: `content_model.py:532` (`age.from_months/to_months` `:351`, `requires_flags`, `blocks_flags`); `LibraryVersion.regular_events` `:874` excludes the gift.

**Shell and generated files**
- `backend/app/shared/persistence/game.py:265-303` `_apply_action`: add `game_ended` and keep the order in the Decisions. `backend/app/shared/api/errors.py:27-65`: the three codes and messages; `shared/api/game.py:97` 409 description.
- Config `content/config/v1/figures.yaml:10,17` (`start_year`, `active_months`); add the month count (60) as a figure only if no constant fits.
- Regenerate `backend/tests/{kernel_order.txt,state_schema.json}` (`uv run python -m tests.test_kernel`), `openapi.json` (`uv run python -m app.cli openapi --output ../openapi.json`) and `frontend/src/shared/api/schema.d.ts` (`npm run api:types`).

**Tests**
- `backend/tests/test_kernel.py`: the `listed` set `:52`, and `HANDLER_ACTIONS` `:117-134`, the base for the "own section only" handler test over the worked examples. `backend/tests/test_game_api.py`: `VALID_ACTIONS` `:1207`. `backend/tests/test_refusals.py`. Engine tests in `app/shared/tests/test_engine.py`, `app/features/life/tests/`. `tests/helpers.py:133` `prepare_event` stays for event tests.

**Frontend** (`frontend/src/`)
- `app/(start)/hjem/HjemStatus.tsx:39-123`: replace the placeholder hub (`:111-120`) with visually hidden h1 «Hjem, <month>» (EXPERIENCE `:249`), `Timeline`, `Scene` (`selfie`, nickname marker), «Denne måneden» with its sentence, and the CTA or the completed text. `gateKey` `hub:<month>` so focus and the announcement move after a quiet continue. Read `status` for `completed`.
- `shared/ui/Timeline/Timeline.tsx:13-50`: use `calendar.heading` («Januar · 15 år · 2026»); the 12 segments exist. `shared/ui/Scene/Scene.tsx:183-240`: a `stickers` prop rendered as links beside `.inner`. `shared/ui/Button/Button.tsx` `variant="cta"`, `saving`; mockup `.cta` `index.html:137-139` (fixed above the tabs under 768 px, 150 px scroll padding).
- `shared/api/game.ts:36-103` `sendAction` (fills `month`; the caller passes `{type: "continue", plan_version}`); `gates/gateFor.ts:10-20`.
- Tests: `HjemStatus.test.tsx` (`expectHub()` `:82-88` changes), `game.test.ts`, `gateFor.test.ts`, `Timeline.test.tsx`; fixtures `shared/test/fixtures/envelopes.ts` (add a later quiet month and a `completed` view). E2E: `frontend/e2e/event.spec.ts` (`throughTheGift` `:35-52`, `checkEveryWidth`) and `gift.spec.ts:92-98` (asserts h1 «Hjem»).

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/shared/engine/{kernel,pipeline,refusals,ledger,draws,selection,facts,view}.py` -- slots, guards, proposers, `starts_next_month`, the continue branch, `close_month`, the selection step, facts, the CTA label and month-60 fields -- the month loop.
- [x] `backend/app/features/life/contrib.py` -- the drawn-event proposer and the continue guard -- `life`'s part.
- [x] `backend/app/shared/persistence/game.py`, `shared/api/{errors,game}.py` -- `game_ended`, the check order, the three codes -- HTTP.
- [x] Engine and kernel tests -- every matrix row; facts defaults; each build error; the golden `kernel_order.txt` with slots; a handler test over the worked examples (own section and the kernel's only); a stub fact provider through a test kernel -- AC.
- [x] `backend/tests/test_replay.py` (new) -- a seeded run to month 60 choosing the first possible option, then a replay from its `action_log` comparing every month -- FR-12.
- [x] `backend/tests/test_game_api.py` -- each matrix row over HTTP, `VALID_ACTIONS`, regenerated contracts.
- [x] Frontend hub, `Timeline`, `Scene` stickers, CTA, `gateKey`, fixtures -- Vitest: the CTA sends one continue with `plan_version`, «Lagrer …» locks it, a quiet continue moves focus and announces, an active continue opens the event, `completed` shows the text and no CTA, stickers are links outside `role="img"`.
- [x] `frontend/e2e/continue.spec.ts` (new) -- through the gift, continue to April, the drawn event, choose, back to the hub; axe, no horizontal scroll and one live region at 320/390/900/1280 px.
- [x] Sources -- the spine (AD-21 slot table and `kernel_order.txt` format if they change; AD-13 for the CTA label field) and EXPERIENCE if the hub differs; `sprint-status.yaml` stays `in-progress` for 2.6.

**Acceptance Criteria:**
- Given the replay test, when CI runs, then a seeded 60-month run replays identically.
- Given the hub at 320 px, when a quiet month is open, then the timeline, the mirror, «Denne måneden» and the CTA are all visible with no horizontal scroll.
- Given the repo, when backend and frontend checks run, then all pass and the generated files are current.

## Implementation Notes

## Spec Change Log

- **2026-12-06, content flags read through a fact (approved by the human):** the frozen Decisions say "A content flag is read from `life.flags`". The kernel's selection step can't read `life`'s section: AD-21 lets the kernel read slice data only through its extension points. So `life` provides a new fact, `content_flags` (the content flags set in `life.flags`, order 40), and the step reads it beside the derived flags' boolean facts (`facts.event_flags_set`). The behaviour is the one the spec asks for; only the path differs. AD-8 and AD-16 in the spine say so. Tests: `test_month.py` (an event requiring a content flag is eligible once it is set, one blocked by it is not).
- **2026-12-06, the hub's scene text (a decision the spec left open, approved by the human):** the spec names `Scene` with the nickname marker but no text alternative. The view's `hub.scene` carries it, from a new hub text `scene_alt` (T-031, «Speilet: {nickname} tar en speilselfie på rommet sitt.», the mockup's wording), a draft the group may polish.
- **2026-12-06, «Denne måneden» in a month that held an event (approved by the human):** the quiet sentence (T-029) read wrong after a month's event was chosen. A second hub text, `summary_event` (T-032, «Det skjedde noe denne måneden, og du tok et valg.», a draft), is shown when this month's selection stored an event; the quiet sentence otherwise. Month 1 (the pengegave, never drawn) shows the quiet sentence.
- **2026-12-06, continue's result and the closed months (review):** the spine (AD-9 «Month totals») and `epic-2-context.md` said continue's result is the new month's first entry and that `close_month` stores the month summary's lines. As this spec decides, continue returns no result, and `close_month` stores the month's totals only, since the month summary doesn't exist yet. Both sources now say so, until the month summary is built.
- **2026-12-06, the month-60 CTA before the ending (review):** «Se hvordan det gikk» is kept in month 60, the human's choice. Until Story 4.4 builds the ending, it leads to the completed hub with its text (T-030) in place of the CTA. EXPERIENCE's «Life completed, before the ending exists» row says so.
- **2026-12-06, `ledger.closed` is a new field (review):** the spec says the state shape stays, but the ledger section gains `closed` (the closed months' totals). It is a new field with a default (an empty list), which needs no `STATE_SCHEMA` step under the rule in `backend/tests/test_kernel.py` (a new field with a default reads every stored document as before; only a renamed, removed or retyped field, or a new one with no default, needs a step). The golden `state_schema.json` (and `kernel_order.txt`) were rewritten.
- **2026-12-06, FR-49's month-60 sentence (walkthrough against the PRD, approved by the human):** FR-49 says month 60's summary says that continuing ends this life, but month 60 showed the quiet sentence. A hub text `summary_last` (T-033, «Siste måned. Når du fortsetter, er livet ferdig.», a draft) is shown while the life is active and month 60 is open, in place of both the quiet and the event sentence; a completed life keeps the quiet sentence beside the completed text.
- **2026-12-07, Story 2.8's rules on the hub's CTA (#254):** Story 2.8 merged to `main` while this branch was open, so `main` was merged in, and the hub's «Fortsett» now follows 2.8's rules like the other screens. It reads `pendingAction` and `offline` from the game store. While saving it shows «Lagrer …», and once the client is still trying it shows «Prøver fortsatt …» with «Prøv igjen» in the chrome line, also after a remount. Offline it is locked and described by the offline bar. The spec's «Lagrer …» locks it» still holds; this adds 2.8's later states. Tests: `Hub.test.tsx`.
- **2026-12-07, month 1's own sentence (#257, chosen by the human):** month 1 never draws an event, so after the pengegave its hub showed the quiet sentence (T-029), which read wrong right after the gift. A hub text `summary_first` (T-078; T-034 until #270 took that id, then T-054 until Story 3.1 (#284) took T-054–T-077 for the bank, «Du fikk pengegaven og tok ditt første valg.», a draft) is shown while month 1 is open. EXPERIENCE's «Quiet month» row says so.

## Review Triage Log

Review 1 (2026-12-06): Blind Hunter (BH), Edge Case Hunter (EC), Verification Gap (VG). The routes wait for the human's approval.

| # | Layer | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|---|
| 1 | BH | AD-9 (spine) and `epic-2-context.md` say continue's result is the new month's first entry and `close_month` stores the summary lines; the build returns no result and `closed` holds totals only | medium | Spine `:172` and context `:37` say so; the spec's Decisions ("Continue returns no `result_id`") and the code differ, and the spine wasn't updated (CLAUDE.md asks for it in the same PR) | patch: AD-9 and the context say that until the month summary exists, continue has no result and `closed` holds totals; change log entry |
| 2 | BH | `test_a_derived_flag_comes_from_its_fact` passes even with the derived-flag path broken | medium | It stubs `owns_moped` and checks E-001, which has no `requires_flags` | patch: an event that requires or blocks a derived flag, eligible or not with and without the stub |
| 3 | BH, EC | A stored draw index is never range-checked in `select_month` | false | `Draws.draw` stores the index it draws over the same eligible list, which is a pure function of the state, so a replay reads back an index in range; only a test's pre-filled store can put another value there | patch (the human's choice): a stored index outside `0..len(eligible)-1` raises a named engine error |
| 4 | BH | Calendar maths copied in `selection.age_in_months`, `is_active_month` and the December check, against AD-13's one function | low | Real duplication, but the three agree with `calendar_for` today; a shared function means moving code out of `view.py` (which imports `selection`) | reject: low, the fix is a refactor |
| 5 | BH, VG | `test_every_month_step_guard_and_proposer_keeps_to_its_own_section` checks no month-step handler, swallows `ActionRefused`, and sits after `if __name__ == "__main__":` | low | No slice registers a month step yet, so that loop is empty by design; the bare `pass` hides any refusal; the placement is cosmetic | patch: move it above the main block and answer the event only when one is open, with no `try` |
| 6 | BH | The guard test doesn't test order or "changes nothing" | low | Guard 20 refuses and 10 lets go: any order gives the same reason | patch: two refusing guards registered out of order, and compare the state before and after |
| 7 | BH | The hub heading and CTA labels are Python constants, not hub texts | low | The spec only asks that the label come from the view, which it does | reject: low, the fix adds content keys |
| 8 | BH | «Se hvordan det gikk» promises an ending that isn't built | false | The spec's Decisions set that label for month 60, and EXPERIENCE now has the completed row until Story 4.4 | patch (the human's choice: keep the label, document it): the change log and EXPERIENCE say that until Story 4.4 the month-60 CTA leads to the completed text |
| 9 | BH | The new `deferred-work.md` entries say `source_spec: none` | low | Both come from this spec's scope split | patch: name this spec |
| 10 | BH, EC | The replay test uses an in-memory log, skips the pre-filled draw path and AD-9's balance identity | low | It replays the JSON action log state by state as the matrix asks; `test_a_pre_filled_draw_fixes_the_event` covers the read-back; no money moves yet | reject: low |
| 11 | BH | The e2e checks only the CTA with `toBeInViewport` at 320 px | false | The AC asks for visible with no horizontal scroll; the test checks `toBeVisible` for all four and the scroll width | patch (the human's choice): at 320 px all four parts are asserted in the viewport, not only the CTA |
| 12 | BH | Out of age is not run through the whole step | low | `event_eligible`'s age bound is tested, and the step calls that same function | reject: low |
| 13 | BH, EC | `event_flags_set` drops content flags silently when the value isn't a `frozenset` | low | The one provider returns a `frozenset` today; a `set` from a later change would drop every flag with no error | patch: `frozenset(...)` of whatever the fact holds |
| 14 | BH | Comments wrapped badly in `HjemStatus.tsx` and `event.spec.ts` | low | "A 401 / resets the client" breaks mid-sentence; two lines in `event.spec.ts` run past the width | patch |
| 15 | BH | `.hidden` copied into `Hub.module.css` and `Timeline.module.css` | low | The same rules already sit in `AvatarScreen`, `LiveRegion` and `OptionRadio`; there is no shared class to reuse | reject: low, an existing pattern |
| 16 | EC, VG | `DERIVED_FLAGS` is a hand-written copy of `lists.yaml`'s derived flags, and nothing compares them | medium | A new `derived: true` flag passes the content check and every test, and an event that requires it is never drawn | patch: a test that loads the real library and asserts `set(DERIVED_FLAGS) == lists.derived_flags` |
| 17 | EC | A derived-flag provider returning a truthy non-`True` value counts as unset | false | Each derived fact is declared `bool`, and `is True` matches the declaration | patch (the human's choice): read each derived fact with `bool(...)` |
| 18 | EC | An `after_last` slot could book money after `close_month(60)` | maybe-false | No slice registers in `ending` yet; whether the ending moves money is Story 4.4's question | reject: no handler exists |
| 19 | EC | `Scene` sticker keys collide on a repeated `href` | low | No caller passes stickers yet, and two stickers to one area is a caller bug | reject: low |
| 20 | EC | `ledger.closed` changes the state shape although the spec says `STATE_SCHEMA` stays | false | The spec says that of "not seen"; `test_kernel.py` says a new field with a default needs no step, and the golden file was rewritten | patch (the human's choice): the change log records `ledger.closed` as a new field with a default, which needs no `STATE_SCHEMA` step |
| 21 | VG | No test resends the month-60 continue once the life is completed | medium | The replay lookup runs before `game_ended` today, but no test pins that order on a completed row | patch: send the month-60 continue body again and expect the replayed 200 with no row change |
| 22 | VG | No test checks that the hub's mirror shows the player's look | low | Dropping `look` from `Hub`'s `Scene` passes every test | patch: assert `--sc-hoodie` in the first hub test |
| 23 | VG | No test checks that an ended life gets no hub | medium (unverified) | No action can set `ended` in this build | patch (the human's choice): a view test with status `ended` asserts `hub` is null |
| 24 | VG | `test_the_step_draws_among_the_sorted_eligible_candidates` doesn't assert the sort it describes | low | The sort is covered by `test_a_pre_filled_draw_fixes_the_event` (index 2 → E-006) | reject: covered |

Review 2 (2026-12-07, `bmad-review` on all of Story 2.6, by the human's request; this table holds the #258 findings, and the #263 findings wait in #264): Adversarial (AD), Edge-Case Hunter (EC), Verification Gap (VG). Session log: `.logs/sarahnaess/961-2026-12-07-10-43-46-review-story-2-6.md`.

| # | Layer | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|---|
| 25 | AD, EC | The hub shows the CTA whatever `pending` is, so a hub reached with a step open (the fallback when `pending` is `event` but the view has no event, or `crisis_step` later) offers a button that is always refused with `cannot_continue` | low | The server always sends the event part today, and nothing sets `crisis_step` yet, but the trap is real once it does | patch: `Hub` shows the CTA only while `pending` is `none`; Vitest test |
| 26 | AD | `hub_for` picks `summary_event` («…og du tok et valg») as soon as an event is stored, before it is answered | false | The hub only shows with an open event in the fallback above, which the server never causes; with #25 that hub has no CTA | reject |
| 27 | VG | No test for a 401 on the hub's CTA | medium | Every other screen has one; without the redirect an expired session stays on «Laster …» | patch: Vitest test |
| 28 | VG | The only CTA test uses `plan_version` 0, so a hardcoded 0 passes | medium | Every fixture has 0; Story 6.1 raises it | patch: the test uses 3 |
| 29 | AD | After the month-60 continue, only the h1 is announced, not the completed text that replaces the CTA | medium | `FocusManager` reads the h1 and the chrome line only | patch: `HjemStatus` passes `hub.completed` as the message when the hub turns completed (a refusal line still comes first); test updated |
| 30 | VG | No test has a month step change a fact that a later step reads, so a context built once per phase passes every test (AD-21) | low | The stubs only read and write state | patch: a stub fact read by a later slot in the same continue |
| 31 | AD | A month step that raises `ActionRefused` becomes a 409 the player sees, holding them in the month | low | No slice registers a month step yet | patch: `_phase` turns it into a `KernelError`; test |
| 32 | AD | `event_flags_set` splits a string into one-character flags | low | Row 13 widened what it accepts | patch: a `TypeError` unless the value is a set, frozenset, list or tuple; tests |
| 33 | AD | The AD-9 exception sits mid-rule in the spine, so «It» lost its subject | low | Spine `:172` | patch: «The month loop then calls…», the exception moved to the end |
| 34 | EC | `continue.spec.ts`'s header says every hub is checked with axe; January's isn't | low | `checkEveryWidth` runs on February, the event and April | patch: the comment says which |
| 35 | AD | The draw store keeps an index into the eligible list, not the event | false | Row 3: the list is a pure function of the state, and `selection.event` keeps the chosen event | reject: covered by row 3 |
| 36 | EC | An `after_last` handler could move money after `close_month(60)` | maybe-false | Row 18 | reject: no handler exists |
| 37 | AD | A completed life shows the quiet sentence beside the completed text | false | The human's choice (change log, FR-49 entry) | reject |
| 38 | AD | The tab title stays «Hjem · LifeMode», and focus lands on a visually hidden h1 | false | EXPERIENCE: «<screen> · LifeMode» and the hidden h1 «Hjem, <month>» (`:249`, `:259`) | reject: as the UX source says |
| 39 | AD | A continue whose answer is lost shows `wrong_month` on the next tap | false | Story 2.8 (on `main`, not yet in this branch) repeats the request with the same `request_id` | reject: comes with 2.8 when this branch takes `main` |
| 40 | AD | `_context` rebuilds the facts for every slot step | low | The p90 gate (part 3) measures continue | reject: measured, not guessed |
| 41 | EC | A stored game with `ledger.month` ≠ `current_month` gives a 500 on every continue | low | Only rows started before Story 2.3 | defer: `deferred-work.md` |

## Design Notes

The slots carry the spine's rule 1 order now, so later stories only register a handler in a slot (`money` at fixed costs, `work` at income) and never touch the pipeline. Proposers stay free of draws so the uniform draw over the eligible list is one stored kernel draw, and a replay reads it back instead of drawing again.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache` -- expected: clean.
- `cd backend && uv run python -m app.cli content check` -- expected: exit 0.
- `cd backend && uv run pytest` (compose db up, `APP_ENV=ci`, `DATABASE_URL` with `127.0.0.1`) -- expected: all pass.
- `cd frontend && npm run lint && npm run format:check && npx tsc --noEmit && npx vitest run` -- expected: clean.
- `cd frontend && npx playwright test e2e/continue.spec.ts` (stack up) -- expected: pass.
