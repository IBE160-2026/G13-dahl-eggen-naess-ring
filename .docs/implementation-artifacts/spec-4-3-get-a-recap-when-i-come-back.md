---
title: 'Story 4.3: Get a recap when I come back'
type: 'feature'
created: '2026-12-08'
status: 'done'
baseline_commit: '2983ce12c7816bbe2ea6876535786fee870c2b49'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-4-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A player who comes back after a break lands mid-game with no reminder of where they are (FR-16, UJ-2; UX surface 24, UX-DR35; AD-13, AD-17, AD-18, AD-21; tier Extension).

**Approach:** The view carries `last_action_at`, and the `year` part gets a `recap` built from a new `recap.facts` row slot plus the FR-15 teaser. The store's page-session record gets `recapDue`. `gateFor` puts a full-screen recap gate after setup, and the client raises the recap on login, on a completed reset and on a returning envelope. One button clears it.

**Decisions:**
- **When `recapDue` is raised.** Only for an `active` life whose `pending` isn't a setup step. Before Story 4.4 a completed life gets no recap; after 4.4 the ending shows instead (FR-43). It is raised by any of:
  - A login or a completed reset: always (`reset({ recap: true })`).
  - The first envelope into an empty store (a page load, or after a reset), or a fetch after a bfcache `pageshow`: when `server_time − last_action_at ≥ recap_threshold`.
  - The check before an input after a tab return: by the same gap rule. Idle, `online` and other fetches never raise it.
  - Never twice for one break: `closeRecap()` stores the `last_action_at` it closed for (`recapClosedFor`), and the gap rule raises only when the envelope's `last_action_at` differs. Otherwise a short tab switch after closing would bring the recap back (AD-17 Prevents).
  - `gapReached` is false when `last_action_at` is null.
- **When it clears.** On the recap's button (`closeRecap()`), on an envelope that can't show a recap (its `pending` is a setup step, or its life is no longer `active`), and on a change of `playthrough_id` (the record is cleared).
- **How a raise reaches the store.**
  - `getGame(signal, { raise })` and `loadGame({ raise })` pass the flag to `acceptEnvelope`.
  - A fetch retried after a failed raising check stays raising, and so does a failed tab-return check: `tabReturned` is set again on any result that isn't `ok`.
  - The `pageshow` fetch clears `tabReturned`. While `op` is busy, it only sets `tabReturned`, so the next input checks.
- **`recapOnEntry`** is a store field. `reset({ recap: true })` sets it. The first accepted envelope and a plain `reset()` set it back to false.
- **"Press anything"** means any game action, the only input that checks the server first (AD-18). When that check raises the recap, the action is dropped silently: no chrome line, since the gate change announces the heading. Navigation and closing a local gate send nothing.
- **Recap content.** All of it is engine-computed, in `year.recap`, which is non-null under the same rule as raising:
  - `heading`: «Hei igjen, {nickname}» (the h1 and the page title).
  - `lead`: «Alt er som da du gikk.»
  - `scene`: the selfie mirror, its alt «Speilet slik du forlot det.», the nickname as marker.
  - `facts`: rows of slot `recap.facts`. `year` adds «Du er her» (`calendar.heading`) at order 10 and «Brukskonto» (`format_kroner(current)`) at order 20. Stories 5.2 and 6.1 add theirs at orders 30 and 40.
  - `teaser`: `teaser_for`. `have`: current + savings as `{amount, text}` when the teaser has a price, else null.
  - `continue_label`: «Fortsett i {month}», with the month lowercased.
- **Copy.** The new texts are a `recap` text kind in both libraries (T-140–T-149, reserved on #294; T-109 onward belongs to Story 3.2), drafts listed in #291. The frontend adds only the chrome label «Du har» beside the existing «Pris».
- **Deliberate differences from mockup `V.velkommen`.** «Du er her» shows `calendar.heading` («November · 16 år · 2027», as «Året ›» does) instead of «November 2027, 16 år». The mirror carries the nickname as its marker, since `Scene` requires one. Both are recorded in EXPERIENCE's surface 24 row and in #291.
- **Screen.** `RecapScreen` uses `GateTop`, which gives the wordmark and the menu link of a full-screen gate. If `year.recap` is null while `recapDue` is set, `HjemStatus` falls through to `gateFor(env, { ...session, recapDue: false })`, never to the hub, so the result, event and year-end gates still show.
- **The dropped input.** It ends silently: the gate change announces the recap heading, which replaces «Lagrer …» in the one live region.
- **`last_action_at`** goes on `ViewBase` and `ViewContext` (spine AD-21 puts it in `vctx`). `dump-view-fixtures` leaves it null, so the fixtures stay deterministic.

## Boundaries & Constraints

**Always:**
- The gap uses the envelope's own `server_time` and `last_action_at`, never `Date.now()`.
- `year` imports only `app.shared`. New view fields go into `openapi.json`, `schema.d.ts` and the fixtures. The new slot and rows go into `kernel_order.txt`.
- The recap is full-screen: no tabs, and `/penger` and `/aaret` redirect to `/hjem`. `/meny`, `/om-tallene` and `/personvern` stay reachable.

**Never:**
- No new state field, no schema bump, no migration: `last_played_at` already exists.
- No message count or plan row (Stories 5.2 and 6.1), no ending gate (Story 4.4).
- No server-side recap flag. Nothing is persisted on the client.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Login, active hub | form login, month 3 | recap; button → hub | N/A |
| Login during setup | `pending: setup_gift` | gift step, no recap | N/A |
| Login, no life | `status: none` | start screen | N/A |
| Page load, short gap | gap 59 min | no recap | N/A |
| Page load, long gap | gap ≥ 1 h | recap | N/A |
| Tab return + action | gap ≥ 1 h, presses event option | recap; no POST sent | N/A |
| Tab return, short gap | gap < 1 h | action sent as before | N/A |
| Idle/online fetch | gap ≥ 1 h | no recap | N/A |
| Recap then gate | event pending | button → event gate | N/A |
| `/penger` load, long gap | gap ≥ 1 h | redirect `/hjem`, recap shows | N/A |
| Closed, then tab switch | recap closed, same `last_action_at` | no recap again; action sent | N/A |
| bfcache restore | `pageshow` persisted, gap ≥ 1 h | recap once; the next input doesn't raise again | N/A |
| Tab-return check fails | transport error | input dropped, offline bar; the retry still raises | retried on schedule |

</frozen-after-approval>

## Code Map

- `backend/app/shared/engine/view.py:240` -- `ViewBase`: add `last_action_at: datetime | None`. `view()` (528) takes `last_action_at=None` as a keyword. Add the `RECAP_FACTS` slot name and the `FactRow(id, label, text)` model beside `ChangedRow` (189). Reuse `teaser_for` (373) and `calendar_for` (385).
- `backend/app/shared/engine/kernel.py:113` -- `ROW_SLOTS` gains `RECAP_FACTS: FactRow`. Update the comment.
- `backend/app/shared/persistence/game.py` -- pass `row.last_played_at` in `_view` (132), and `now` at 348 and 422.
- `backend/app/features/year/engine/view.py` -- add `RecapView` and `RecapHave`, `YearPart.recap`, a `_recap` builder and two row builders. Balances come from `section(state, LedgerSection)`, as in `life/engine/view.py:313`.
- `backend/app/features/year/contrib.py` -- `add_row(RECAP_FACTS, 10|20, …)`.
- `backend/app/shared/engine/content_model.py:835-1064`:
  - Add `"recap"` to `TextKind`, with its keys in `REQUIRED_TEXT_KEYS`: `heading`, `lead`, `scene_alt`, `fact.where`, `fact.current`, `continue`.
  - Add the placeholders: `heading` takes `{nickname}`, `continue` takes `{month}`, the rest take none. They go in both `TEXT_KIND_PLACEHOLDERS` (979) and `TEXT_KEY_PLACEHOLDERS` (995).
- `backend/app/shared/engine/context.py:51` -- `ViewContext.last_action_at`.
- `content/library/{v1,test-v1}/texts/T-140..T-145.yaml` -- the texts, in the `T-079.yaml` format. Check whether `lists.yaml` needs a new placeholder (`nickname` and `month` exist).
- `backend/app/features/year/tests/test_year_view.py`, `backend/tests/test_year_end.py` -- the test patterns. `backend/app/shared/tests/engine_fixtures.py:166` holds the fixture library texts.
- `frontend/src/shared/api/store.ts` -- `PageSession.recapDue` and `recapClosedFor`, the `acceptEnvelope` rule (a `raise` option), `closeRecap()`, `clearStore(recapOnEntry)`, the `recapOnEntry` field.
- `frontend/src/shared/api/reset.ts` -- `reset(options?: {recap?: boolean})`.
- `frontend/src/shared/api/game.ts`:
  - `checkBeforeInput` (~405): note `tabReturned` before clearing it, raise, and drop the input.
  - Add a `pageshow` listener (persisted) that runs a raising fetch.
- `frontend/src/shared/api/client.ts:227` -- `getGame(signal, { raise })` accepts into the store; the rule lives in `acceptEnvelope`.
- `frontend/src/shared/ui/GateTop/GateTop.tsx` -- the full-screen gate's top, with the menu link; reused as it is.
- `frontend/src/features/account/{LogInForm,NewPasswordForm}.tsx` -- `done()` calls `reset({ recap: true })`.
- `frontend/src/shared/gates/gateFor.ts` -- add `"recap"` after setup, and to `FULL_SCREEN_GATES`.
- `frontend/src/app/(start)/hjem/HjemStatus.tsx` -- the recap branch: title is `recap.heading`, key `recap`, no tabs.
- `frontend/src/features/year/` -- new `RecapScreen.tsx`. Extract the teaser block from `YearEndScreen.tsx` (67-87) into `Teaser.tsx` with an optional `have`. Facts card per DESIGN «Facts card» and mockup `V.velkommen` (`mockups/index.html:904`).
- `frontend/e2e/year-end.spec.ts` -- the play-through pattern. `login.spec.ts` -- the form login.

## Tasks & Acceptance

**Execution:**
- [x] `content_model.py`, `texts/T-140..145` (both libraries), `engine_fixtures.py` -- the `recap` kind and its texts -- AD-13: every game text is content.
- [x] `view.py`, `kernel.py`, `persistence/game.py` -- `last_action_at`, the `recap.facts` slot, `FactRow` -- the client needs the gap, and later slices need the slot.
- [x] `year/engine/view.py`, `year/contrib.py`, `year/tests/test_year_view.py`, `backend/tests/test_recap.py` (new) -- the recap part and rows, tested for active, setup, none, completed, the teaser with and without a price, and `last_action_at` from the API -- the engine computes the screen.
- [x] `kernel_order.txt`, `openapi.json`, `schema.d.ts`, dumped fixtures -- the contracts stay true.
- [x] `store.ts`, `reset.ts`, `client.ts`, `game.ts`, `gateFor.ts` and their tests -- raising, clearing, the gate order and the dropped input. Every client row of the matrix gets a unit test, plus one that the live region holds the recap heading after a drop. Tests set `last_action_at` per case on top of `envelope()`.
- [x] `LogInForm.tsx`, `NewPasswordForm.tsx` with tests -- the login and reset raise.
- [x] `Teaser.tsx`, `RecapScreen.tsx` with CSS and tests; `YearEndScreen.tsx` uses `Teaser`; `HjemStatus.tsx` with tests -- the screen.
- [x] `frontend/e2e/recap.spec.ts` (new):
  - Play to January's hub, log out, log in by form: the recap's h1 has focus, the facts show, the button leads to the hub.
  - Login during setup gives the setup step.
  - Axe, no horizontal scroll at the four widths, one live region.
- [x] `epics.md` Story 4.3 note, `EXPERIENCE.md` surface 24 row if the copy differs, and a #291 comment -- the sources match the build.

**Acceptance Criteria:**
- Given the recap, when I press its button, then `recapDue` clears and the next gate (result, event, year end or hub) takes focus.
- Given the recap, when I open «Meny», then the menu shows. When I return, the recap is still due.
- Given a break of any length, when the recap shows, then the view is the stored state unchanged: same `state_version`, nothing ran.

### Review Findings

Second review (SE, 2026-12-09, PR #315; layers: blind, edge-case, verification-gap, acceptance). Each layer had the Review Triage Log below.

- [x] [Review][Decision] The "no longer active" clear and `recapClosedFor` aren't in the frozen block or the sources — The code clears `recapDue` whenever the view isn't `recapEligible` (first review #1), and `recapClosedFor` blocks a raise for a break already closed. The frozen «When it clears» and the Design Notes snippet (`isSetup(env) ? false : …`) list only the button, a setup step and a new `playthrough_id`. Spine AD-17 «Raise and close» (ARCHITECTURE-SPINE.md:293), `epic-4-context.md:40` and the `PageSession` comment in `store.ts:17-19` say the same. The `epics.md` as-built note names `recapClosedFor` but not the clear. CLAUDE.md asks for the source to change in the same PR when the code differs; Story 4.4 (the ending for a completed life) builds from these lines. Resolved: SE chose to update the sources to the code (Spec Change Log).
- [x] [Review][Patch] On /penger, a transfer dropped by a raising check leaves «Lagrer …» in the live region [frontend/src/shared/api/game.ts:446] — fixed: the raising drop empties the live region; asserted in `game.test.ts`
- [x] [Review][Patch] No test for the empty-store guard in the bfcache `pageshow` handler [frontend/src/shared/api/game.test.ts]
- [x] [Review][Patch] AC 3 ("a break of any length") is tested with two back-to-back GETs [backend/tests/test_recap.py:160]
- [x] [Review][Patch] The setup-step case of the year view test doesn't assert that `pending` is a setup step [backend/app/features/year/tests/test_year_view.py:217]
- [x] [Review][Patch] Surface 24's trigger column leaves out the completed password reset [.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/EXPERIENCE.md:90]
- [x] [Review][Patch] Two edited comments aren't reflowed, and `reset.ts` says "a completed reset" beside `reset()` [frontend/src/shared/api/reset.ts:5]

**Rejected:**
- false — A raising check aborted by `reset()` leaks `tabReturned` into the next player: `reset()` sets `op = null` first, so `checkBeforeInput` returns at `op !== current` before `if (raising) tabReturned = true`.
- false — `recapDue` with a null `year.recap` sends /penger and /aaret to /hjem with nothing to close: `acceptEnvelope` clears `recapDue` whenever the view isn't `recapEligible`, which is the same predicate as the engine's `recap_due_rule`, so `recapDue` implies a recap. The HjemStatus fallback is a guard only.
- false — `Date.parse` on microsecond timestamps is implementation-defined and may be NaN: checked in Chromium, Firefox and WebKit (Playwright), all parse `…00.123456Z` and `…+00:00` to the same millisecond.
- false — `|| gate === "recap"` in the `TITLES` lookup is dead code: `TITLES` excludes `"recap"` from its keys, and TypeScript doesn't narrow `gate` after the fall-through, so the check is needed to type-check.
- false — The e2e evidence is from before the `store.ts` fix: CI's compose job runs Playwright with axe in Chromium, WebKit and Firefox against the PR head, and it passed.
- low — `test_month_p90` failed once locally under load and has no issue: CI's own «Month p90 bound» step passed on the PR.
- low — The live-region test checks a mocked `announce`: `FocusManager` and `announce.ts` have their own tests of the region; the /penger gap is the patch above.
- low — The `/penger` matrix row is tested only to the redirect: `HjemStatus` tests cover the recap shown from a session's `recapDue`, and the session survives the route change.
- low — The bfcache test fires `visibilitychange` before `pageshow` only: first review #10 already rejected the other order, and nothing new changes it.

## Design Notes

`acceptEnvelope(envelope, seq, shownResult?, raise?)` keeps one rule:

```ts
const first = state.envelope === null;
const due = recapEligible(env) && (
  (first && (state.recapOnEntry || gapReached(env))) || (raise && gapReached(env)));
recapDue = recapEligible(env) && ((kept?.recapDue ?? false) || due);
// gapReached(env) is also false when env.last_action_at === session.recapClosedFor
```

`gapReached` is `Date.parse(server_time) − Date.parse(last_action_at) ≥ recap_threshold × 1000`. A raising call that isn't accepted (it is stale) raises nothing.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache && uv run python -m app.cli content check` -- clean
- `cd backend && APP_ENV=ci DATABASE_URL=… uv run pytest` -- all pass
- `cd frontend && npm run lint && npm run format:check && npm run stylelint && npm run typecheck && npm run tokens:check && npm run api:check && npm test` -- clean
- `cd frontend && npm run e2e` (compose stack up) -- `recap.spec.ts` passes in three browsers

## Implementation Notes

- `year.recap`'s eligibility is `recap_due_rule(core, pending)` in `year/engine/view.py`; the client's `recapEligible` in `store.ts` is the same rule.
- `acceptEnvelope` clears `recapDue` whenever the view isn't `recapEligible` (a setup step, or a life no longer active), not only on a setup step: otherwise a recap kept from before another device completed the life would leave the recap gate up with no `year.recap` to close, and /penger and /aaret would keep redirecting to /hjem.
- `acceptEnvelope` only replaces the session object when `recapDue` changes, so a held session keeps its identity (the existing store tests rely on it).
- The raising flag lives on the client's `Operation` (`raise`), so «Prøv igjen» on a slow raising check and the retry after a failed one stay raising; a failed raising check also sets `tabReturned` again.
- A raising check whose game also changed (another device) drops the input with no chrome line: the recap heading is the announcement.
- `pageshow` does nothing while the store is empty (a non-game page restored from the bfcache), as `online` does.
- The teaser block moved from `YearEndScreen` to `Teaser.tsx` with its CSS; `YearEndScreen` renders it as before.
- `test_content_loader.py` counts the fixture texts, and `test_engine.py` lists the kernel's view fields: both gained the new entries.

## Spec Change Log

- 2026-12-09, second review of PR #315 (SE approved): «When it clears» and the Design Notes rule now also clear `recapDue` on a view whose life is no longer `active`, as the code has done since the first review (triage #1). The frozen block said only a setup step, which would leave the recap gate up with no `year.recap` after another device completed the life. Spine AD-17, `epic-4-context.md` and the `epics.md` note say the same now.

## Review Triage Log

| # | Layer | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|---|
| 1 | edge-case, blind, verification-gap (other) | `recapDue` stays set once the life stops being eligible (another device completes it), so `/penger` and `/aaret` keep redirecting to `/hjem` with no recap to close | medium | `acceptEnvelope` clears only on `isSetup`; `gateFor` returns `recap` for a `completed` view with `recapDue`; `BankStatus`/`YearStatus` redirect on every full-screen gate. The intent says a recap is only for an active life | patch |
| 2 | verification-gap | `loadGame()` during a waiting raising retry keeping `raise` has no test | medium | Pre-verified: no test calls `loadGame` while a raising fetch retry waits; reverting the `current?.raise` keep passes every test | patch |
| 3 | verification-gap | A failed bfcache `pageshow` fetch retrying with `raise` has no test | medium | Pre-verified: no pageshow test answers with a transport error; reverting `retryFetchLater(raise)` at the `op === null` branch passes every test | patch |
| 4 | edge-case | A raising check answered `ok` but not taken (stale) uses up the tab return | low | Needs a newer-seq envelope taken while the check is out; the check runs inside the action's op, so no other action or check can be out. Fix adds a branch | reject |
| 5 | edge-case | A reload after closing brings the recap back for the same break | false | The intent makes a page load a raise by the gap rule and persists nothing on the client; `recapClosedFor` dedupes within the page session only, as specified | reject |
| 6 | blind | The setup-step list exists in four places | low | Developer-only; no setup step is planned. Fix is a cross-slice refactor | reject |
| 7 | blind | No recap after a second long break with no action in between | false | The intent keys the close on `last_action_at` on purpose (AD-17 Prevents); a reload still raises by the page-load rule | reject |
| 8 | blind | `recapClosedFor` compared as a raw string may miss a differently formatted equal instant | false | The recap is raised and its close compared only on GET answers, which serialise the same `last_played_at` the same way; after an action `last_action_at` changes anyway | reject |
| 9 | blind | `loadGame({ raise })` has no caller | false | The intent names it as a raise path; its kept-`raise` logic runs on every no-argument call (covered by #2) | reject |
| 10 | blind | `visibilitychange` after `pageshow` gives the next input an extra check | low | The extra check is one GET; `recapClosedFor` keeps it from raising again, so the matrix row holds | reject |
| 11 | blind | e2e covers only the login path | low | Every client matrix row has a unit test that ran; the spec's e2e task lists login and setup only | reject |
| 12 | blind | `build_where_row` clamps the month and `_recap` doesn't; rows built when no recap | low | Eligibility rules out month 61; building two small rows is negligible | reject |
| 13 | blind | No test for an `ended` life | low | `recap_due_rule` tests `status == "active"` directly; covered by the completed case | reject |
| 14 | blind | Story status differs across spec, sprint status and the planning log | false | The workflow moves them in step; the planning log records the state at planning time | reject |
| 15 | blind | `epic-4-context.md` lacks 4.3's as-built rules | false | `epics.md` carries the as-built note and is now newer, so the next story recompiles the context from it | reject |
| 16 | blind | Teaser checks `price_text` twice; `RecapHave.amount` unused; raw px font sizes | low | The intent specifies `{amount, text}`; raw 15/17 px is the codebase's precedent (`Bank.module.css`, `GiftScreen.module.css`); cosmetic | reject |
