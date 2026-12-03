---
title: 'Story 2.3: Get the pengegave and make my first choice'
type: 'feature'
created: '2026-12-03'
status: 'done'
baseline_commit: '186af7df7a97fa4d99fdeb4d1ed27352a4b9bb01'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-2-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** After confirming a goal, the player lands on a placeholder («Pengegaven kommer i neste versjon.»). The kernel has no draws, no ledger and no results, so there's no money and no first choice. Those three pieces, plus the mirror scene and the timeline, are what every later Epic 2 story builds on (FR-11, FR-36, FR-46a, FR-1, NFR-7; AD-4, AD-6, AD-9, AD-13, AD-17, AD-21; UX-DR6, UX-DR7, UX-DR20, UX-DR37).

**Approach:**
- **Kernel:** add the draw store and `draws.py`, the ledger (current account and savings, with cause parts, month totals and choice totals), choice records and month results.
- **`life` slice:** the start hook draws the pengegave and receives it into the current account. A new `gift_choice` action applies the chosen option of the fixed pengegave event.
- **Frontend:** surface 07 replaces the placeholder body, and surface 13 becomes the first result gate. The scene and timeline primitives are built in `shared/ui/`.

**Decisions:**
- **When the money arrives:** at the start, the kernel calls `ledger.open_month(1)` before the start hooks. The `life` start hook then draws the amount under `draws.pengegave_key()` (`"pengegave:start"`) for month 1, which stores it in the draw store, and copies it into `LifeSection.gift_amount`, so the view never reads the draw store (AD-13). It calls `ledger.receive` with the system cause `pengegave` and flow `in`/`other`. The choice then moves money out of the current account:
  - a saved share: `transfer` current → savings, flow `internal`, cause the choice
  - a spent share: `pay` from current, flow `out`/`purchases`, cause the choice
  - the remainder stays in the current account
- **Who may write kernel sections:** a slice's handler may change kernel sections only through kernel functions, and never `core`. `check_sections` lets kernel sections other than `core` change, which matches the spine's "other than the owner's and the kernel's".
- **The gift is a fixed event:** it lives in `events/` with `type: gift`, and every library has exactly one. Its `title` is the question («Hva gjør du med pengegaven?») and its `text` is the heading («Du har fått {amount}»). Each option carries a result heading (`result`) and a Kalam word (`marker`).
  - Regular-event checks and counts skip the gift event.
  - Story 2.6's selection step must never draw it (note left for 2.6).
- **Pengegave options (AG-25, decided by the human, 2026-12-03):** the options are candidates checked by one eligibility check, `eligible_gift_options(event, amount)` in `life`. Today the candidates come from content. In V2 the AI game master may propose them, and the same check still decides (the spine's "a generator can propose candidates").
  - **Save options:** always shown. Each has `save_pct` and `spend_pct` (whole numbers, sum 1–100). Amounts are a share of the drawn gift, rounded down, and the rest stays in the current account. Content: «Sett alt på sparekontoen» (100/0) and «Spar halvparten, bruk resten» (50/50).
  - **Purchases:** each has a fixed `price` from a config figure with a source, and a gift range `shown_from`–`shown_to`. A purchase is shown only when the gift is in its range. The mix (tech, clothes, travel) means no player gets only gender-coded choices.
  - **The check:** the content check fails unless every possible gift amount (`min`…`max` by `step`) shows 2–4 options and every shown price ≤ the gift. No option is ever locked on surface 07.
  - **`option`:** the index in the event's option list. Unless `0 ≤ option < len(options)` and that option is eligible for the drawn amount, the answer is `422 invalid_option` (no negative indexing).
  - **v1 purchases and figures:** listed in Design Notes, with sources. The content lead checks them before the playtest.
- **Surface 01's mirror scene goes to Story 2.6** (decided by the human, 2026-12-03). This branch records it in `deferred-work.md` and in Story 2.6 in `epics.md`.
- **Spec size kept** at about 5,000 tokens, one story (decided by the human, 2026-12-03).
- **Marker on surface 07:** it shows the nickname, per the story AC. The mockup's «15 år» isn't used. On surface 13 it shows the option's `marker`.
- **Wellbeing:** each option's `stress`/`social` is stored on its choice record but not applied or shown. Applying it is Story 2.7.
- **Result gate:** a success response with a non-null `result_id` (replayed or not) sets the page-session `shownResult` in the same store update that accepts the envelope, so no render shows the hub in between. `gateFor` shows `result` after `setup` and before `hub`, but only when that id is in `view.results`. «Fortsett» clears it, and the `hub` gate keeps today's body until 2.6. After a reload no result gate shows.
- **Titles:** surface 07 is «Pengegave · LifeMode», and surface 13 is «<result heading> · LifeMode».
- **Refusals on surface 07:** `GiftScreen` renders the store's `chrome` line under the options, as the placeholder did, so a refusal or a transport failure is visible as well as announced.
- **Only one live region:** the chips get no `role="status"`, unlike the mockup. The gate change announces the h1 once through `announce()`, as `FocusManager` does.
- **No state upgrade:** `STATE_SCHEMA` stays 1. Nothing is deployed (Story 1.9 is backlog), so local 2.2 rows are cleared with `python -m app.cli clear-game-data`. The PR says so.

## Boundaries & Constraints

**Always:**
- **Draws (AD-6):**
  - `draw_index(seed, month, key, n)` = SHA-256 over the canonical JSON `[seed, month, key]`, read as a big-endian int, `% n`.
  - The draw store is the kernel section `draws` (`values: dict[str, int]`, key `"<month>:<key>"`). Each value is stored the first time and read back after that.
  - `ctx.draws` is bound to the seed. `ctx.draws.draw(state, month, key, n) -> (state, int)` is pure: it reads the store first and writes a miss back.
  - Engine tests fix the amount by pre-filling the store, never by patching.
  - The amount is `min + step × draw_index(..., (max − min) // step + 1)`, so the 21 amounts are equally likely.
- **Ledger (AD-9), `shared/engine/ledger.py`, the only writer of balances and totals:**
  - Kernel section `ledger`: `current` and `savings` as `Balance{amount: int, parts: dict[str, int]}`, `month: int`, `totals: dict[str, dict[str, int]]` for the open month, and `choice_money: dict[str, int]`.
  - Cause keys are `"system:<name>"` and `"choice:<seq>"`. Cause order, used for ties and wherever parts are walked, is system causes by name, then choices by `seq`. It is a sort key, never dict order, because JSONB reorders keys.
  - `receive` adds to the current account under its cause. `pay` and `transfer` reduce the source's parts in proportion, using largest remainder with ties to the earliest cause. `transfer` adds the amount to the target under its own cause.
  - Every call takes `(flow_class, part)`. The parts used here are `in`/`other`, `out`/`purchases` and `internal`/`transfer`. `in`/`out` update `choice_money` for choice causes; `internal` never does.
  - An amount of 0 makes no ledger call and no totals entry, so `largest_remainder` never divides by zero.
  - `pay` here is the current-account row of AD-9's FR-45 table only. The card and savings-cover rows come with Epics 3 and 7.
  - A pay or transfer above the source balance raises `LedgerError`, which is a bug, not a refusal.
  - Parts always sum to `amount`.
- **Choices and results:**
  - Kernel section `choices`: `next_seq` plus records `{seq, month, event_id, event_version, option, stress, social}`.
  - Kernel section `results`: `{month, entries}`. `open_month` resets it.
  - An entry is `{id: "<month>-<n>", choice: seq, event_id, option, saved, spent, current_before, current_after, savings_before, savings_after}`. It holds integers and ids only, never text.
  - The shell takes `result_id` from the entry this action appended. It stores `{"result_id": ...}` in `action_log.result`, and a replay returns the stored id with `replayed: true` while that entry is still in the open month's results, else `result_id: null` (AD-13). A start's log `result` stays NULL and replays as `{null, true}`.
- **The `gift_choice` action** (`{type: "gift_choice", option: int}`, owned by `life`):
  - Registered with `add_action(model, handler)`; kernel members keep their built-in handling.
  - The shell refuses `409 game_changed` with no row or a mismatched `playthrough_id`, and `409 wrong_month` when `month` ≠ `current_month`. These come before `apply`.
  - The engine raises `ActionRefused(code)` for `already_chosen` (tagged turn, 409) when `pending` isn't `setup_gift`, and for `invalid_option` (tagged input, 422) per the `option` rule above. `refusals.py` holds the code literal and its tag, because the engine can't import `ErrorCode`.
  - The shell maps the code to `ErrorCode` and the tag to its status, and raises `AppError` with the current view. It passes `row.seed` to `apply`. On success it raises `state_version`, updates the row (`state`, the indexed columns, `last_played_at = now`) and inserts the log row last.
- **`pending`:** the life fact `gift_done` (from `LifeSection.gift_done`) is added. The `setup_gift` row needs `gift_done` false; when it is true, `pending` is `none`, never `event`.
- **View (AD-13):**
  - The kernel field `calendar` (null with no row) holds `month`, `calendar_month`, `year` (`start_year` + (month−1)//12), `age` (15 + (month−1)//12), `month_name` «Januar», `meta` «15 år · 2026», `heading` «Januar · 15 år · 2026» and `month_labels` (12 short Norwegian names). The timeline shows `month_name` and `meta` as the mockup's two spans. Month names are engine constants in `format.py`.
  - `ViewContext` gets `pending`, computed once in `view()` before the parts are built.
  - The life part `gift` (non-null only while `vctx.pending` is `setup_gift`) holds `amount` (from `LifeSection.gift_amount`), `heading`, `question`, `scene{alt, marker}` and `options[{option, text, amount, amount_text}]`. `amount` is `−spent` when the option spends anything, else `saved`.
    - Only eligible options are listed, in content order.
    - A spent share or a purchase shows `format_kroner(−spent)`.
    - An all-saved option shows the gift text «{amount} spart».
  - The kernel part `results` lists the open month's entries rendered: `id`, `heading`, `scene{alt, marker}`, `chips[{kind: saved|spent, amount, text}]` and `outcomes[{direction: up|down|same, text}]`, in engine order. The order is: savings line, current-account line, then «Rommet er som før.» as `same`. A chip of 0 kr and a balance line whose before equals its after are left out, as the mockup does.
  - Every kroner string comes from `format_kroner`.
- **Frontend:**
  - The scene, timeline, event option, chips and outcome list live in `shared/ui/` and use `--sc-*`/tokens only. The scene is inline SVG copied from the mockup, with every colour a `var(--sc-*)` with no fallback value, and only the artwork wrapper is `role="img"`.
  - **Marker:** Kalam `marker` size. If the text needs more than two lines or overflows the 27 % box, it drops to `marker-small`. Line breaks use `overflow-wrap: break-word`, never cut off. The alt text includes the whole marker text.
  - On surface 07 the timeline sits inside `inert` with no links.
  - While saving, the chosen option reads «Lagrer …» in place of its amount and keeps focus, and every option is `aria-disabled`.

**Never:**
- No balance or total written outside `ledger.py`, no draw outside `draws.py`, and no `random`, `secrets` or float in the engine.
- The view never holds the seed, the draw store, or unpicked wellbeing effects (the existing exclusion test is extended).
- The frontend never computes or formats an amount, a month name or an age.
- No interest, transfers UI, wellbeing chip, «Hvorfor?», «Tidligere valg» or stickers (Epic 3, Stories 2.7, 2.6, Epic 9).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Start | goal confirmed | draw store holds one amount in 10 000–30 000 (step 1 000); current = amount, part `system:pengegave`; totals `in.other` = amount; `pending` `setup_gift`; `gift` part present | N/A |
| Resume | `GET` after start | same amount, `pending` `setup_gift` | N/A |
| Choose | valid `option`, month 1 | `200`, `result_id` "1-1"; balances moved per option; `pending` `none`; `gift` null; `results` has the entry | N/A |
| Replay | same `request_id` + action | same view, `{result_id: "1-1", replayed: true}`, nothing written | N/A |
| Twice | new `request_id` after done | nothing written | `409 already_chosen`, `state` = view |
| Bad index | `option` 7; `option` −1; a purchase outside the gift's range | nothing written | `422 invalid_option`, `state` = view |
| Bad body | `option: "1"`, `null`, omitted | nothing written | `422 invalid_input`, field `action.option` |
| Wrong month / id | `month` 2; foreign `playthrough_id` | nothing written | `409 wrong_month`; `409 game_changed` |
| No row | `gift_choice` before any start | nothing written | `409 game_changed` |

</frozen-after-approval>

## Code Map

**Engine (pure), `backend/app/shared/engine/`**
- `kernel.py`:
  - Register the kernel sections `draws` (1), `ledger` (2), `choices` (3) and `results` (4), each `CORE_SECTION_ORDER`+n. Every field has a default, and `_state_model` gives every section except `core` a `default_factory` (today only slice sections get one, `kernel.py:309`), so `new_state` still validates `{core}`.
  - `add_action(model, handler=None)`, where a non-kernel action needs a handler. `ActionRegistration` gets `handler`, and `order_lines` lists it.
  - `KernelError` is unchanged.
- `pipeline.py`:
  - `_start` calls `ledger.open_month(state, 1)` before the hooks.
  - Non-start actions dispatch to their registration's handler.
  - `check_sections` skips kernel sections other than `core`.
  - `_context` passes `draws=Draws(seed)`.
  - `apply` keeps its signature.
- New modules:
  - `draws.py`: `draw_index`, `pengegave_key()`, `Draws`, `DrawStore`.
  - `ledger.py`: `LedgerSection`, `Balance`, `open_month`, `receive`, `pay`, `transfer`, `LedgerError`, `largest_remainder`.
  - `choices.py`: `ChoicesSection` and `record_choice(state, ...) -> (state, seq)`.
  - `results.py`: `ResultsSection`, `ResultEntry` and `append_result`.
  - `refusals.py`: `ActionRefused(code)`.
- `context.py`: `KernelContext` gets `draws: Draws`.
- `facts.py`: declare `gift_done` (bool, default False).
- `view.py`:
  - `PENDING_PRECEDENCE`'s `setup_gift` row adds `not facts["gift_done"]`.
  - `ViewBase` gets `calendar: Calendar | None` and `results: list[ResultView]`, rendered here from the pinned content: the event option's `result`/`marker` and the `result` texts.
- `format.py`: `MONTH_NAMES` and `MONTH_LABELS`.
- `content_model.py`:
  - Add `GiftOption` and `GiftEvent` (`type: Literal["gift"]`, no `age`, `boomerang` or flags, 2–8 options in the file, 2–4 shown per amount; `source` lists the price params). `GiftOption{text, save_pct=0, spend_pct=0, price: int | None, shown_from/shown_to: int | None, stress, social, result, marker, tip?}`: either shares (`price` and range null) or a purchase (`price` ≥ 1, `shown_from` ≤ `shown_to`, both set, no shares).
  - `LibraryVersion.events: dict[str, Event | GiftEvent]` plus `gift_event()`, where any count other than one is `ContentIdMissing`.
  - Add `TextKind` `gift` and `result`, with their `REQUIRED_TEXT_KEYS` and `TEXT_KIND_PLACEHOLDERS`. The check makes each key use only its own placeholders:
    - `gift`: `option_saved` {amount}, `scene_alt` {nickname} («Speilet: {nickname} har fått en pengegave.»)
    - `result`: `chip.saved`/`chip.spent` {amount}, `outcome.current`/`outcome.savings` {before} {after}, `outcome.room_same` (none), `scene_alt` {marker} («Speilbildet smiler: {marker}.»)
  - `GiftEvent` fields: `id`, `version`, `type`, `title`, `text` ({amount}), `mechanisms`, `teaching_point`, `lk20`, `source` and `options`. It has no `age`, `sender`, `boomerang` or flags. The number of options shown per amount is checked by the content check, not the model, because it needs the config.
  - `Event.is_free` and the other regular rules are untouched.

**Content and checks**
- `backend/app/shared/content/{loader,check,check_runner}.py`:
  - Parse events with a `TypeAdapter` over the discriminated union on `type`: `check.py:92` `parse_item`, whose `MODELS[kind].model_validate` can't take a union. Then fix every site that assumes `Event`: `loader.py:209` (`isinstance(item, Event)`), `check.py:224` and `check_runner.py:103` (`.boomerang`), the regular minimum and per-year counts, and `game_texts`, which must walk `GiftOption`'s `Text` fields. The fingerprint covers the gift event like any item.
  - Library-level checks run in `_load_library` and in the content check runner, so startup fails, never a runtime `ContentIdMissing`: exactly one gift event; every possible amount shows 2–4 options; every shown `price` ≤ the amount; each purchase's `price` equals a cited figure in the library's config (the existing `_amount_errors` pattern).
  - Regular-only checks and counts filter `type == "regular"`.
- `content/library/v1/events/E-000.yaml` (the gift, ids sort first) and `texts/T-009…`: Norwegian text from the mockup («Du sparte hele pengegaven.» / «Spart», «Du sparte halvparten.» / «Litt av begge») and the purchases in Design Notes. `content/config/{v1,test-v1}/figures.yaml` + `ConfigFigures`: the five price figures with their rows; the Rule Set parameter table gets their rows.
- `content/library/v1/lists.yaml`: the placeholders `before`, `after` and `marker`.
- `backend/tests/content_fixtures.py` and `backend/app/shared/tests/engine_fixtures.py`: add the gift event and the new texts.

**`life` slice**
- `features/life/engine/section.py`: `gift_amount: int | None = None` and `gift_done: bool = False`.
- `start.py`: draw (stored by `ctx.draws`), copy the amount to `gift_amount`, then `ledger.receive`.
- `gift.py` (new):
  - `GiftChoiceAction` (strict, `option: int`) and `apply_gift_choice(state, action, ctx)`.
  - The handler checks `pending`, then records the choice, moves the money, appends the result and sets `gift_done`.
- `facts.py`: `provide_gift_done`.
- `view.py`: `GiftPart` and `build_gift`.
- `contrib.py`: register the action, the fact `gift_done` (order 30) and the view part `gift`.

**Shell**
- `backend/app/shared/persistence/game.py`:
  - Split `run_game_request` into the start path (unchanged) and `_apply_action` for registered actions: refusals, `apply`, row `UPDATE` through `indexed_columns`, then the log insert last with the result.
  - Replay reads `ACTION_LOG.c.result`.
  - Map `ActionRefused` to `_refuse` through the code and its tag.
- `backend/app/shared/api/game.py:83-94`: add `already_chosen` and `invalid_option` to the 409/422 descriptions.
- `backend/app/shared/api/errors.py`: `already_chosen` and `invalid_option` with Norwegian messages.
- `openapi.json` and `frontend/src/shared/api/schema.d.ts`: regenerate them.
- `backend/tests/{kernel_order.txt,state_schema.json}`: regenerate them.

**Frontend**
- `frontend/src/shared/ui/`:
  - `Scene/` (`Scene.tsx`, `art.tsx` copied from mockup lines 503–515, `useMarkerFit.ts`, CSS from mockup 153–166). The art holds about 30 hex colours, and `frontend/eslint/colour-rule.mjs` fails any hex in `.tsx`. Every colour becomes a `var(--sc-*)`: one that matches an existing token reuses it, and the rest get new `scene-*` tokens.
  - `Timeline/` (mockup 92–111 and 609–614; the `inert` prop drops the links).
  - `EventOption/` (mockup 174–176, 434–437).
  - `ResultView/` (chips and outcome list; mockup 142–150, 440–446). It renders the h1, chips, `ul` «Hva endret seg» and the «Fortsett» `Button`.
  - `Icon/Icon.tsx`: add `check`, `down` and `dash`.
- `DESIGN.md` frontmatter: the new `scene-*` colours (with `hoodie-line`, `hair-hi` and `pants-shade` from mockup line 52, and `beam` from line 165, where it is `var(--sc-wall)`, so it can reuse that). Then `npm run tokens` regenerates `frontend/src/shared/styles/tokens.css`, which must never be edited by hand (`tokens.css:1-2`).
- `frontend/src/shared/api/store.ts` and `game.ts`:
  - `PageSession.shownResult`.
  - `monthFor(action, shown)`: `start` gives 1, and `gift_choice` gives `shown.calendar.month`.
  - Set `shownResult` on success.
  - Add `closeResult()`.
- `frontend/src/shared/gates/gateFor.ts`: `Gate` adds `result`.
- `frontend/src/features/life/GiftScreen.tsx` (+ `.module.css`) replaces `SetupPlaceholder.tsx`, which is deleted. `GiftScreen` keeps the placeholder's header, «Meny» link and chrome line (changed in Review 1, see the Spec Change Log).
- `frontend/src/app/(start)/hjem/HjemStatus.tsx`:
  - `TITLES.setup` is «Pengegave», and `TITLES.result` is the entry's heading.
  - Render `GiftScreen` for `setup` and `ResultView` for `result`.
- `frontend/src/shared/test/fixtures/envelopes.ts`: `SETUP_VIEW` gets `gift` and `calendar`, plus a `RESULT_ENVELOPE`.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/shared/engine/{draws,ledger,choices,results,refusals}.py`, `kernel.py`, `pipeline.py`, `context.py`, `facts.py`, `view.py`, `format.py`: the kernel pieces. Unit tests in `backend/app/shared/tests/`:
  - `draw_index` is stable for a fixed (seed, month, key)
  - every one of the 21 amounts is reachable
  - a pre-filled store wins
  - `largest_remainder` (the PRD addendum's 113 → 75/38 example, line 278), ties by cause order, and parts summing to the amount
  - `LedgerError` on an overdraw
  - totals per flow, and `choice_money` ignoring `internal`
  - `check_sections` still refuses a write to `core` or to another slice's section
  - AD-9's invariant: after the start and after each option, `in − out` equals the change in current account + savings
  - a zero amount makes no ledger call
- [x] `content_model.py`, `backend/app/shared/content/*`, `content/library/v1/*`, fixtures: the gift event, the text kinds and the checks. Tests in `backend/tests/test_content_loader.py`: no gift event, two gift events, an out-of-range share, a missing `result` text key, and regular counts ignoring the gift.
- [x] `backend/app/features/life/engine/*`, `contrib.py`: the hook, the action, the fact and the view. Tests in `backend/app/features/life/tests/`:
  - each option's balances, parts and result entry with a pre-filled amount (10 000, 16 000, 20 000 and 30 000)
  - for all 21 amounts, the `gift` part lists exactly the options the Design Notes table gives, and every shown price is ≤ the amount
  - `pending` `none` after the choice
  - the `gift` part's texts and kroner
  - the view leaves out `draws` and `stress`/`social`
- [x] `backend/app/shared/persistence/game.py`, `backend/app/shared/api/errors.py`: the shell. Add every I/O row to `backend/tests/test_game_api.py`, with refusals leaving the row and log unchanged, the log written last, and the replay's `result_id`.
- [x] `backend/tests/test_kernel.py`: the AD-21 handler test also runs action handlers (`gift_choice`), with `draws` in the context and `open_month(1)` first.
- [x] Existing tests this breaks, updated in the same task as the code they follow: `app/shared/tests/test_engine.py:121-131` (the section list), `:197` (pending without `gift_done`) and `:203-213` (the view dump); `tests/test_kernel.py:80` (`KernelContext` without `draws`); `app/features/life/tests/test_life_engine.py:37` («changes only the life section»: the hook now also writes `draws` and `ledger`); `tests/test_game_api.py:150` (`row.state["life"]`) and `:493` (`VALID_ACTIONS`: `gift_choice` needs a started game); `tests/test_content_loader.py:47,58` (event id lists); `HjemStatus.test.tsx:103-161`; `gateFor.test.ts`.
- [x] `backend/tests/kernel_order.txt`, `state_schema.json`, `openapi.json`, `frontend/src/shared/api/schema.d.ts`: regenerate them.
- [x] `frontend/src/shared/ui/{Scene,Timeline,EventOption,ResultView,Icon}/*`, `tokens.css`: the primitives. Vitest:
  - only one element is `role="img"`, and its label holds the marker
  - the timeline shows 12 segments with the current one marked by class and `aria-current`, and no links when inert
  - the option's «Lagrer …» state
  - the outcome list's order
- [x] `frontend/src/shared/api/{store,game}.ts`, `frontend/src/shared/gates/gateFor.ts`, `frontend/src/features/life/GiftScreen.tsx`, `HjemStatus.tsx`, fixtures: the screens and gates. Vitest:
  - `gateFor` gives `result` only for a known `shownResult`
  - a double tap sends one request
  - «Fortsett» goes to `hub`
  - focus, title and announcement on each gate change, with no render of the hub between the choice and the result
  - a refusal on surface 07 shows the chrome line
- [x] `frontend/e2e/gift.spec.ts`, plus `life-goal.spec.ts` updated off the placeholder:
  - sign up, pick a goal, see the gift, reload (same amount), choose, see the result, «Fortsett»
  - run at 320, 390, 900 and 1280 px with axe, no horizontal scroll and one live region
  - at 320 px with the nickname «Abcdefghijklmnop», assert the marker's box is inside the scene, right of the window, at most 27 % wide, and its text isn't clipped (`scrollWidth <= clientWidth`, `scrollHeight <= clientHeight`) and takes at most two lines (height ≤ 2 × its computed line-height)
- [x] Update the sources:
  - PRD `addendum.md`: the gift event schema and the text kinds `gift`/`result`
  - PRD FR-11: save options as shares, purchases by gift range, candidates plus one check (V2 AI may propose)
  - brief addendum «Parameters»: rows for the five purchase prices
  - spine: AD-13's 409/422 rows (`invalid_option`), the `texts/` line, and AD-21's `add_action` handler
  - `DESIGN.md`: the new scene tokens (the same edit as the Code Map's)
  - `deferred-work.md`: mark the surface 01 item as owned by Story 2.6 (and add it to 2.6's ACs in `epics.md`), and add a 2.6 note that selection skips `type: gift`

**Acceptance Criteria:**
- Given a 10 000 kr and a 30 000 kr gift (pre-filled draws), when surface 07 shows, then each shows only the purchases in its range, and every shown option is affordable.
- Given surface 07, when I tab through it, then the options are buttons that show the action and the engine-formatted kroner, the timeline has no focusable element, and the scene is one image whose name holds my nickname.
- Given a chosen option, when the response arrives, then focus is on the result h1, the title is «<heading> · LifeMode», the change is announced once, and «Fortsett» leads to the hub gate.
- Given the repo content, when `content check` runs, then it exits 0, and the backend starts.

## Implementation Notes

Choices made while building, where the spec left room or the code had to differ slightly:
- `Draws.draw(state, month, key, n, *, value=None)`: the optional `value` maps the drawn index to what the store holds, so the pengegave's store entry is the amount (as the I/O matrix says) and a pre-filled store fixes the amount directly.
- The ledger raises `LedgerError` on an amount ≤ 0 as well as on an overdraw; callers skip zero amounts, so it never fires in play.
- The loader counts gift events only when every event file parsed, so a broken gift file reports its schema error, not also "no gift event".
- `TEXT_KEY_PLACEHOLDERS` in `content_model.py` holds the per-key placeholder rule; `allowed_placeholders(kind, key)` is the one lookup.
- Scene colours: the poster dot and the blush use a new `scene-accent` (the mockup's coral) instead of `scene-phone`, so a phone room layer can't recolour them. `--sc-beam` isn't a token: `Scene.module.css` sets it to `var(--sc-wall-lit)`, and to `var(--sc-wall)` when the scene box is wider than the art. The room-layer groups (moped, helmet, crack, note) are left out of `art.tsx` until Epic 8.
- Marker fit: lines are counted from the box height, not `scrollHeight`, because Kalam's ascent and descent (about 1.6em) spill past a line-height of 1. `marker-small` got `lineHeight: 1.6` in DESIGN.md so two small lines hold the glyphs and the e2e's `scrollHeight <= clientHeight` holds.
- Chip text is one engine string, so the amount isn't bold as in the mockup. The current-account line shows for «Sett alt på sparekontoen» too (the mockup leaves it out), because the spec's rule leaves out only unchanged balances.
- `HjemStatus` falls back to the hub if a setup gate comes without its `gift` part (as it already did for a start gate without `start`).
- Local rows from Story 2.2 lack the new sections' data (no pengegave): clear them with `python -m app.cli clear-game-data`.
- Review 2 (2026-12-03) changed four things the text above doesn't say: surface 13 has the top bar with «Meny» (AD-17; the mockup has none), as surface 07 got in Review 1; the hub shows a refusal's line when a refusal lands there (`already_chosen`); `T-016` has no full stop after the marker; and the clothes option reads «Handle nye klær».

## Spec Change Log

- **2026-12-03, Review 1 (E7):** the Code Map said `GiftScreen` drops the placeholder's header, «Meny» link and chrome line, as the mockup's `V.gave` has none. `GiftScreen` keeps them, because AD-17 keeps `/meny` reachable over a full-screen gate. The Code Map line was corrected in Review 2.
- **2026-12-03, Review 1 (E4, B2):** a refusal with a view shows the server's own message. Only `game_changed` shows the figures line, and another playthrough the device line (`game.ts`).
- **2026-12-03, Review 2 (code review of PR #209):** surface 13 has the same top bar with «Meny» (AD-17), decided by the human. The hub shows a refusal's line when a refusal lands there. `T-016` has no full stop after the marker, and the clothes option reads «Handle nye klær», decided by the human. Gift prices are never exempt from the cited-figure check.
- **2026-12-03, price check (#208):** the content lead checked the purchase prices. Clothes at about 4 000 kr stay an `assumption` (a budget: clothes cost what the buyer chooses), and the language trip at 12 800 kr stays `partly_sourced` (such trips cost about 12 000–30 000 kr). The verdict is written into both figures' `source`.
- **2026-12-03, after Review 2 (issues #211, #212):** the marker also drops to `marker-small` when one word is wider than the 27 % box; before, `break-word` hid that and only the two-line rule fired. The beam goes out when the scene box is wider than the art (a container query at 371 px), where it ended in a hard edge on the wall; the mockup turns it off from 768 px.

## Review Triage Log

Review 1 (2026-12-03): blind hunter (B), edge-case hunter (E) and verification gap (V).

| # | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|
| V1, B7 | The real `E-000.yaml` is never checked against the decided option table; only the fixture copy is | medium | `test_gift.py` runs on `engine_fixtures.GIFT_EVENT`; `test_repo_content_passes_the_content_check` checks only the 2–4 rule, so moving a range edge passes | patch |
| V2 | The gift event's name, source, text-rule and purchase-shape checks have no test | medium | No loader test plants an unknown mechanism, a year in a gift text, a partial purchase, `shown_from > shown_to` or a missing `source` in E-000 | patch |
| V3, E1, E2, B1 | Placeholders in the gift event's texts aren't limited per field: `{nickname}` in `title` makes `render` raise (500 on every surface 07 view), and option texts would show `{…}` raw | medium | `build_gift` renders `title` with `{}` and `text` with `{amount}`; `_text_errors` only checks the `lists.yaml` placeholders | patch |
| E4, B2 | Every refusal with a view shows «Tallene i spillet er oppdatert…», so `invalid_option` and `already_chosen` show the wrong line and the new server messages are never used | medium | `game.ts:73-77` picks `OTHER_DEVICE_MESSAGE` or `FIGURES_CHANGED_MESSAGE` regardless of `error.code` | patch |
| E7 | Surface 07 lost the «Meny» link the placeholder and the life-goal screen have; AD-17 keeps `/meny` reachable over full-screen gates | medium | `SetupPlaceholder.tsx` (baseline) lines 23-31 had the header with the link; `GiftScreen.tsx` has none | patch |
| E5, B6 | A refusal code with no `ErrorCode` turns into a 500, and nothing tests that the two lists match | low | `_apply_action` calls `ErrorCode(refused.code)`; `REFUSALS` and `ErrorCode` are kept by hand | patch (one test) |
| B8 | Option `marker` has no length cap, so a long marker could break the fit rule on surface 13 | low | `GiftOption.marker: Text` with no `max_length`; e2e tests only the nickname | patch (`max_length` 16, as the nickname) |
| E3, B4 | Story 2.2 rows have no `gift_amount` and get stuck or answer 500 | low | Real, but only in local databases; the frozen Decisions chose `clear-game-data` with no upgrade, since nothing is deployed | reject (decided) |
| E6 | `monthFor` throws when `calendar` is null | false | `GiftScreen` renders only with `view.gift`, which needs a row, and every row's view has `calendar` | reject |
| B3 | `check_sections` lets a slice write kernel sections directly | false | That's the spine's AD-21 rule ("other than the owner's and the kernel's") and the frozen decision; writes go through kernel functions by convention, as decided | reject |
| B5 | `already_chosen` will be wrong once Story 2.4 adds `setup_avatar` | false | Not reachable in this build: no `setup_avatar` row exists. Story 2.4 owns the pending rows it adds | reject |
| B9 | A purchase range that misses every drawable amount is dead content | low | Unlikely (content is checked by hand and v1 is correct), and the fix adds a new check | reject |
| B10 | Purchase prices are written in E-000 and in `figures.yaml` | low | The check ties each price to a cited figure; a `price_param` field would change the schema the human approved | reject |
| B11 | `START_AGE` and «år» live in `view.py` | low | Only one user today; the rule of two moves it when Story 2.6 needs it | reject |
| B12 | The «Spar halvparten» button shows only the spent half | false | It matches the mockup (`−9 250 kr`) and the spec's `amount` rule | reject |
| B13 | The spec says `in-review` while the sprint status says `in-progress` | false | Step 5 of the build syncs the sprint status | reject |

### Review Findings

Review 2 (2026-12-03), PR #209, backend and content chunk: blind hunter (B), edge-case hunter (E), verification gap (V) and acceptance auditor (A). The frontend chunk is reviewed in a separate run.

- [x] [Review][Patch] «Handle klær til skolestart» is offered in January, since the pengegave always arrives in month 1. Decided by the human on 2026-12-03 (review 2): rename to «Handle nye klær» in `E-000.yaml` and in the option table. Low. (B) [content/library/v1/events/E-000.yaml]
- [x] [Review][Patch] A free-text citation in the gift event's `source` switches off the price-equals-cited-figure check: `_amount_errors` returns `[]` when any source has no param, and `GiftEvent._rules` only needs a non-empty `source`. Gift purchases should require param sources and never be exempt; add a loader test. Medium. (B, E, A) [backend/app/shared/content/check.py:236]
- [x] [Review][Patch] The affordability half of `eligible_gift_options` (`saved + spent <= amount`) has no test: deleting the clause passes every test, and an unaffordable in-range purchase would then reach `ledger.pay` and answer 500. Add one test with an in-range purchase the gift can't cover, asserting the view's options and the `invalid_option` refusal. Medium. (V, A) [backend/app/features/life/engine/gift.py:43]
- [x] [Review][Patch] The eligibility rule is written twice (`eligible_gift_options` and `_gift_errors`), against the decision "one eligibility check". Put the predicate on `GiftOption` and call it from both, so the content check and the game can't drift. Low. (B, A) [backend/app/features/life/engine/gift.py:43, backend/app/shared/content/check.py:268]
- [x] [Review][Patch] `T-016` ends in a full stop after `{marker}`, so the markers «England!» and «Ny mobil!» give the alt text «Speilbildet smiler: England!.». Drop the full stop in `T-016`. Low. (B) [content/library/v1/texts/T-016.yaml:7]
- [x] [Review][Patch] `calendar_for` is only tested for month 1; `month // 12` in place of `divmod(month - 1, 12)` would pass. Add a parametrized test for months 12, 13 and 60. Low. (V) [backend/app/shared/engine/view.py]

**Rejected**

- Story 2.2 rows get stuck and `gift_choice` answers 500 (B, E, V) — low: real, but the frozen Decisions chose no state upgrade and `clear-game-data`, and the PR checklist says so. Same verdict as Review 1 (E3, B4).
- `check_sections` lets a slice write kernel sections (B) — false: that's AD-21 and the frozen decision. Same as Review 1 (B3).
- Purchase prices are charged from the event YAML, not the pinned config (B) — low: the check ties each price to a cited figure; `price_param` would change the approved schema. Same as Review 1 (B10).
- A purchase range no amount can draw is dead content (B) — low: v1 is correct and the fix is a new check. Same as Review 1 (B9).
- `already_chosen` for every state that isn't `setup_gift` (B) — false: in this build the only other states come after the choice. Story 2.4 owns the rows it adds. Same as Review 1 (B5).
- `receive`/`pay`/`transfer` accept a flow class of the wrong direction, and `open_month` accepts any month (B, E) — low: the only caller passes the right classes, and the fix adds guards for calls nothing makes.
- «Spar halvparten, bruk resten» spends half on nothing and the button shows only the spent half (B) — false: that's the decided option (save 50 %, spend 50 %) and the mockup's `amount`. Same as Review 1 (B12).
- `GiftOption.tip` is unused (B) — false: the spec's schema lists `tip?`.
- `T-012` gives «−9 000 kr brukt», a minus plus "brukt" (B) — false: that's the UX form («−6 593 kr brukt», EXPERIENCE.md).
- Two unverified prices ship in config v1 (B) — low: tracked in issue #208 and in the PR checklist.
- Missing API tests: a resume after the choice, a reused request id, two concurrent choices (B) — low: the engine test covers the view after the choice, the reused-id test covers every action, and the second choice is tested in sequence; a concurrency test is a new harness for a path the row lock already serialises.
- The view can't tell whether a result was seen (B) — false: the client keeps that (`shownResult`); it belongs to the frontend chunk.
- `START_AGE` in `view.py`, no bounds in `calendar_for`, `month_labels` in every view (B) — low: one user today. Same as Review 1 (B11).
- Small clean-ups: `MARKER_MAX_LENGTH`, `EVENT_TYPES`, the 18 500 example, unchecked pre-filled draws, draw-key ownership, `_replayed_result` parsing twice, `gift_event()` scanning (B) — low: no named harm.
- `render_result` raises if a library is edited after the choice (E) — low: a playthrough pins its library version; only an unfrozen library on a developer machine can change under it.
- Nothing requires `scene_alt` to contain `{marker}`/`{nickname}` or the heading `{amount}` (A) — low: v1's texts are right and the fix is a new check.
- The seed-exclusion test wasn't extended and the view after the choice isn't checked for `stress`/`social` (A) — false: `test_after_the_choice_nothing_is_pending_and_the_result_is_shown` compares the whole result entry, and the new exclusion test covers the gift view.

Review 2, frontend chunk (2026-12-03): the same four reviewers on `frontend/` (without the generated `schema.d.ts`).

- [x] [Review][Patch] The result gate (surface 13) had no «Meny» link, so `/meny` and logging out couldn't be reached there (AD-17). Decided by the human on 2026-12-03 (review 2): `ResultView` gets the same top bar with «Meny» as surfaces 05 and 07, although the mockup's `V.resultat` has no header. Medium. (B, E) [frontend/src/shared/ui/ResultView/ResultView.tsx]
- [x] [Review][Patch] An `already_chosen` refusal moves the player to the hub, and the hub body shows no chrome line, so «Du har allerede valgt her.» is announced but never visible (the Decisions say a refusal on surface 07 is visible as well as announced). Show the chrome line on the hub, with a test. Medium. (B, E, A) [frontend/src/app/(start)/hjem/HjemStatus.tsx:83]
- [x] [Review][Patch] The two "no hub render in between" tests can't fail: `HjemStatus.test.tsx` looks at the DOM from a store listener, which runs before React renders, and `game.test.ts` records only `shownResult`, so an envelope-then-result update in two steps passes. Watch the DOM with a `MutationObserver`, and record the view's `pending` with `shownResult` at each emit. Medium. (B, E, A) [frontend/src/app/(start)/hjem/HjemStatus.test.tsx:166, frontend/src/shared/api/game.test.ts:147]
- [x] [Review][Patch] No test sends a 401 to a gift choice: deleting the `logged-out` route in `GiftScreen.choose` passes every test and leaves the player on «Laster …». Add the case. Medium. (V) [frontend/src/features/life/GiftScreen.tsx:41]
- [x] [Review][Patch] The marker's re-fit on resize is never exercised: the e2e sets 320 px before the page loads. Load wide, then narrow to 320 px before measuring. Medium. (V) [frontend/e2e/gift.spec.ts:95]
- [x] [Review][Patch] «sends the shown calendar's month» can't tell the calendar's month from a constant 1 or from `calendar_month`: every fixture has month 1. Use a view with `month: 14`, `calendar_month: 2`. Low. (V) [frontend/src/shared/api/game.test.ts:147]
- [x] [Review][Patch] No test checks that only the chosen option reads «Lagrer …»: `saving={pending}` would pass. Assert that another option keeps its amount. Low. (V) [frontend/src/app/(start)/hjem/HjemStatus.test.tsx:160]
- [x] [Review][Patch] `useMarkerFit` skips the font-load re-check when `ResizeObserver` is missing, and the re-check can run after unmount or a text change. Start it before the early return and drop it on cleanup. Low. (B, E) [frontend/src/shared/ui/Scene/useMarkerFit.ts:30]
- [x] [Review][Defer] A setup gate without a gift falls back to the hub, untested and with no way on [frontend/src/app/(start)/hjem/HjemStatus.tsx:68] — deferred: not reachable in this build, since the engine sends `setup_gift` only with a gift; Story 2.4 adds `setup_avatar` and replaces the branch. (B, E, V)

**Rejected (frontend chunk)**

- The width half of the marker-fit rule can't fire, since `overflow-wrap: break-word` keeps `scrollWidth` within the box (A) — maybe-false, low: it needs a browser measurement with an 8–12 character nickname at 320 px, and the fix depends on whether mid-word breaking at 22 px is wanted.
- The beam isn't switched off on wide screens as in the mockup (A) — maybe-false, low: not confirmed visually; the Implementation Notes record the `wall-lit` choice and leave the wide case to Epic 8. Worth a look at 900 and 1280 px.
- The Code Map still says the header and Meny link are deleted, and the Spec Change Log is empty (A) — rejected by rule: the fix edits the spec under review. The change is in the Review 1 triage log (E7, E4/B2).
- `monthFor` throws when `calendar` is null (B, E) — false: every row's view has a calendar. Same as Review 1 (E6).
- A refusal with an empty message shows nothing (B, E) — false: every `ErrorCode` has a message.
- `shownResult` can go stale (B, E) — false: `gateFor` opens a result only when its id is in `view.results`, the server names a `result_id` only for an entry in the open month, and «Fortsett» clears it.
- Duplicate React keys in `ResultView` and `Timeline` (B, E) — false: a result has at most one chip per kind, its outcome lines differ, and the twelve month labels are distinct.
- The saved chip has a neutral key (B, E) — low: only one side needs a colour to tell them apart, and the auditor found the result view conforming to the mockup.
- `gift.spec.ts` expects four buttons on a random gift (B) — false: every amount shows exactly four options (Design Notes).
- The alt texts in the diff end in a full stop (A) — already fixed with the `T-016` patch above.
- `EventOptions` has no group semantics, and `inert` hides the date on surface 07 (B) — low: the spec asks for the inert timeline; grouping is a new pattern for Story 2.5's events.
- `Timeline` doesn't guard `calendar_month` or the label count, and `GiftScreen` doesn't guard an empty option list (E) — low: the engine sends twelve labels, months 1–12 and 2–4 options.
- Clean-ups: duplicated artwork and hidden geometry in `art.tsx`, the copied top bar and raw pixel sizes, `gateFor` and `shownResultOf` doing one lookup twice, outcome icons, `Scene.test.tsx` rendering only `selfie`, thin marker-fit coverage, e2e helpers and text coupling, `data-testid` in production (B) — low: no named harm in this story.

## Design Notes

The kernel owns balances, draws, choices and results because every slice reads them (spine line 38). `life` owns the gift because it owns the start and the events. So `life`'s handler changes kernel sections only through `ledger`/`draws`/`choices`/`results` functions. That's why `check_sections` keeps `core` closed but opens the other kernel sections.

**v1 pengegave options** (`E-000`). Each gift amount shows exactly 4 options: 10 000–15 000 a new phone and clothes, 16 000–19 000 the newest phone and the language trip, 20 000–30 000 the language trip and the PC (decided by the human, 2026-12-03). Prices were seen on 2026-12-03, and the content lead checks them before the playtest:

| Option | Shown for gifts | Effect | Stress/social | Result / marker | Figure, source |
|---|---|---|---|---|---|
| Sett alt på sparekontoen | all | save 100 % | −2 / −2 | Du sparte hele pengegaven. / Spart | n/a |
| Spar halvparten, bruk resten | all | save 50 %, spend 50 % | 0 / +2 | Du sparte halvparten. / Litt av begge | n/a |
| Kjøp ny mobil | 10 000–15 000 | −9 490 | 0 / +3 | Du kjøpte ny mobil. / Ny mobil | `price_phone_new` 9 490: Apple Norway's price for the cheapest new iPhone (17e), from Tek.no «Apple skrur opp iPhone-prisene», 12 Sept 2026, `sourced` |
| Kjøp den nyeste mobilen | 16 000–19 000 | −15 990 | 0 / +5 | Du kjøpte den nyeste mobilen. / Ny mobil! | `price_phone_newest` 15 990: Apple Norway's price for the newest iPhone (18 Pro), same Tek.no article, `sourced` |
| Handle nye klær | 10 000–15 000 | −4 120 | 0 / +4 | Du handlet nye klær. / Nye klær | `price_clothes_wardrobe` 4 120: SIFO's reference budget 2026, clothes and shoes for ages 14–17, 1 030 kr a month × 4 (the research behind `price_shopping_trip`), `assumption` |
| Språkreise til England i to uker | 16 000–30 000 | −12 800 | −2 / +6 | Du skal på språkreise! / England! | `price_language_trip` 12 800: Språkreisebyrået AS on kursagenten.no, two weeks of English for young people in London from 12 800 kr. Read from search results only (the page refused the fetch), and whether the flight is included isn't confirmed, so `partly_sourced` |
| Kjøp gaming-PC | 20 000–30 000 | −18 495 | 0 / +4 | Du kjøpte en gaming-PC. / Ny PC | `price_gaming_pc` 18 495: Prisjakt, the cheapest ready-built desktop with an RTX 5060 at 18 495 kr; six such desktops cost 18 495–26 047 kr, median 23 466 (prisjakt.no/s/gaming-pc-5060/), `sourced` |

The game text names no brands (issue #104). Only `source` does.

The money arrives at the start, not at the choice, so the result's outcome lines read like the mockup («Brukskontoen: 18 500 kr → 3 500 kr»). Every krone then has a cause from the first state on: `system:pengegave`, then `choice:1`.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache`: expected clean.
- `cd backend && uv run python -m app.cli content check`: expected exit 0.
- `cd backend && uv run pytest` (compose db up, `APP_ENV=ci`): expected all pass.
- `cd frontend && npm run tokens:check && npm run lint && npm run typecheck && npm test && npm run api:check`: expected clean.
- `docker compose up -d --build --wait && cd frontend && npx playwright test e2e/gift.spec.ts e2e/life-goal.spec.ts`: expected pass.
