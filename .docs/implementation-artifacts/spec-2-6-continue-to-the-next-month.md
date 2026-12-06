---
title: 'Story 2.6: Continue to the next month (part 1: the month loop)'
type: 'feature'
created: '2026-12-06'
status: 'ready-for-dev'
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
- [ ] `backend/app/shared/engine/{kernel,pipeline,refusals,ledger,draws,selection,facts,view}.py` -- slots, guards, proposers, `starts_next_month`, the continue branch, `close_month`, the selection step, facts, the CTA label and month-60 fields -- the month loop.
- [ ] `backend/app/features/life/contrib.py` -- the drawn-event proposer and the continue guard -- `life`'s part.
- [ ] `backend/app/shared/persistence/game.py`, `shared/api/{errors,game}.py` -- `game_ended`, the check order, the three codes -- HTTP.
- [ ] Engine and kernel tests -- every matrix row; facts defaults; each build error; the golden `kernel_order.txt` with slots; a handler test over the worked examples (own section and the kernel's only); a stub fact provider through a test kernel -- AC.
- [ ] `backend/tests/test_replay.py` (new) -- a seeded run to month 60 choosing the first possible option, then a replay from its `action_log` comparing every month -- FR-12.
- [ ] `backend/tests/test_game_api.py` -- each matrix row over HTTP, `VALID_ACTIONS`, regenerated contracts.
- [ ] Frontend hub, `Timeline`, `Scene` stickers, CTA, `gateKey`, fixtures -- Vitest: the CTA sends one continue with `plan_version`, «Lagrer …» locks it, a quiet continue moves focus and announces, an active continue opens the event, `completed` shows the text and no CTA, stickers are links outside `role="img"`.
- [ ] `frontend/e2e/continue.spec.ts` (new) -- through the gift, continue to April, the drawn event, choose, back to the hub; axe, no horizontal scroll and one live region at 320/390/900/1280 px.
- [ ] Sources -- the spine (AD-21 slot table and `kernel_order.txt` format if they change; AD-13 for the CTA label field) and EXPERIENCE if the hub differs; `sprint-status.yaml` stays `in-progress` for 2.6.

**Acceptance Criteria:**
- Given the replay test, when CI runs, then a seeded 60-month run replays identically.
- Given the hub at 320 px, when a quiet month is open, then the timeline, the mirror, «Denne måneden» and the CTA are all visible with no horizontal scroll.
- Given the repo, when backend and frontend checks run, then all pass and the generated files are current.

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Design Notes

The slots carry the spine's rule 1 order now, so later stories only register a handler in a slot (`money` at fixed costs, `work` at income) and never touch the pipeline. Proposers stay free of draws so the uniform draw over the eligible list is one stored kernel draw, and a replay reads it back instead of drawing again.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache` -- expected: clean.
- `cd backend && uv run python -m app.cli content check` -- expected: exit 0.
- `cd backend && uv run pytest` (compose db up, `APP_ENV=ci`, `DATABASE_URL` with `127.0.0.1`) -- expected: all pass.
- `cd frontend && npm run lint && npm run format:check && npx tsc --noEmit && npx vitest run` -- expected: clean.
- `cd frontend && npx playwright test e2e/continue.spec.ts` (stack up) -- expected: pass.
