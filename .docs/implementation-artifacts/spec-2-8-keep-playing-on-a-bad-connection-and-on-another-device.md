---
title: 'Story 2.8: Keep playing on a bad connection and on another device'
type: 'feature'
created: '2026-12-06'
status: 'done'
baseline_commit: '84e0f8ad019713308d634e3073593ea1cfa4b29b'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-2-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The game client sends each action once. A lost response shows «Fikk ikke kontakt …» and unlocks the options, so the player can't tell whether the choice was saved. There is no offline state, a turn refusal shows the server's own text, and an older response can overwrite a newer one. A screen that remounts mid-save forgets which option it is saving (deferred from 2.3). Story 2.8 makes choices safe across dropped connections and devices (FR-6, FR-7, FR-8, NFR-2; AD-10, AD-17, AD-18, AD-19; UX-DR22).

**Approach:** Build AD-18's remaining rules into `frontend/src/shared/api/` only. Add timed retries with the same `request_id`, client sequence numbers and the stale-response check, an `offline` flag, the pending action in the store, the idle and tab-return refetch before an input, and the turn-refusal notice. Add a shared `OfflineBar` that `/hjem` shows above every gate. The backend is unchanged: it already replays a repeated `request_id`, refuses turns with `409` and the current view, and sends `client_times`.

**Decisions:**
- **Timeout:** every game request is aborted after 15 s, which counts as a transport failure. The spine names no length. 15 s is above NFR-10's 10 s wake-up, so a cold start isn't cut off.
- **Error classes:** a transport failure is no response, no JSON `code`, a timeout, `unavailable`, `origin_refused`, or the first `internal_error` of an action. A second `internal_error` for the same action ends it: no more retries, controls unlocked, and the transport chrome line. Every other code is a refusal.
- **Retry schedule:** 2, 5 and 10 s after each failure, then every 30 s. The 30 s retries pause while the tab is hidden and run at once when it is visible again. `online` and «Prøv igjen» retry at once. `reset()` cancels every pending retry.
- **Still trying:** after `client_times.saving_notice_s`, the saving option's «Lagrer …» becomes «Prøver fortsatt …», and a «Prøv igjen» button shows in the gate's chrome line. It is announced once.
- **Offline:** `offline` is true while `navigator.onLine` is false or after a transport failure, and the next successful game response clears it. While offline, every game control is `aria-disabled`, described by the bar, and sends nothing. Nothing is queued. Going offline and coming back online are each announced once. The bar is in `shared/ui/` for later tabs; today only `/hjem` uses it.
- **Saved:** no separate «Lagret» announcement. The gate change that follows a saved choice is already announced by the focus manager, and a second write to the one live region would replace it. The spine's AD-18 announcement list gets this note in the same branch.
- **Another device:** the refusals `wrong_month`, `already_chosen`, `wrong_step` and `plan_changed` (from 6.1), and `game_changed` with another `playthrough_id`, take the refusal's view and show «Spillet ble oppdatert på en annen enhet.» as the gate's chrome line. `game_changed` on the same playthrough keeps «Tallene i spillet er oppdatert …».
- **Refetch before input:** if the tab returned from hidden, or the last game response is older than `client_times.idle_refetch_s`, the next input first runs `GET /api/game`. If (`playthrough_id`, `state_version`) changed from the view acted on, the input is dropped, the new view is shown and the notice above shows. If the `GET` fails, the input is dropped and `offline` is set. `recapDue` comes with Story 4.3.
- **Remount:** the store holds the pending action (`{action, stillTrying}`), and the four screens derive which control reads «Lagrer …»/«Prøver fortsatt …» from it, not from local state.
- **Back online (decided by the human, 2026-12-06):** announced as «Du er på nett igjen.» EXPERIENCE's Offline row gets the text in this branch.
- **Spec size kept** at about 3,000 tokens, one story (decided by the human, 2026-12-06).
- **2.6 runs in parallel:** its «Fortsett» must read `offline` and the pending action like the options do. A `deferred-work.md` entry says so.

## Boundaries & Constraints

**Always:** only `shared/api/` fetches, times or writes the store. A retry reuses the same body and `request_id`. A lost response is retried before any other-device notice, so its replay shows the player's own result. The store takes an envelope only if its request's sequence number is higher than the held one's, and, for the same `playthrough_id`, only if its `state_version` isn't lower. A `state: null` answer never touches the store. One polite live region (`announce()`), and the frontend never formats a figure.

**Never:** a new `request_id` on retry; queuing an input made offline; any other timer (no polling, no fetch on focus); a backend or contract change; retrying account, session or menu calls.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Lost response | POST applied, response lost | retried at 2 s with the same body; the replay (`replayed: true`) opens the result gate | one row in `action_log` |
| Never reached server | POST fails before the server | the retry applies it once; same event until then | N/A |
| Slow save | no answer after 5 s | «Prøver fortsatt …» on the option, «Prøv igjen» in the chrome line, announced once | «Prøv igjen» retries now |
| Comes back online | retry pending, `online` fires | retried at once | N/A |
| Offline | `navigator.onLine` false | the bar shows, the screen stays readable, options are `aria-disabled` and described by the bar, a tap sends nothing | announced once each way |
| Other device chose | `409 already_chosen` + view | that view is shown with the other-device line | N/A |
| Tab return, changed | hidden → visible, B played | input → GET → version differs → input dropped, notice | GET fails → dropped, offline |
| Stale answer | GET (seq 7) lands after POST (seq 8) | the seq 7 envelope is ignored | N/A |
| Second 500 | `internal_error` twice | retrying stops, controls unlock, transport line | N/A |
| Load fails | first GET on `/hjem` fails | the offline bar with «Prøv igjen» replaces «Laster …», retried on the schedule | a 401 still resets |

</frozen-after-approval>

## Code Map

- `frontend/src/shared/api/client.ts` -- `send()` (`:86-107`) gets a sequence number per request and a 15 s timeout signal (combine with `eitherSignal`, `:72`). `TRANSPORT_CODES` (`:45`) loses `internal_error`, which `game.ts` counts per action. `getGame`/`postAction` return the seq with the result. Update the header comment (`:3-4`).
- `frontend/src/shared/api/store.ts` -- `GameStoreState` gets `offline`, `pendingAction: {action, stillTrying} | null` (replacing `pending: boolean`, which all four screens read), `heldSeq` and `lastAnswerAt`. `acceptEnvelope`/`acceptView` (`:241-259`) apply the seq and `state_version` check. Remove the "comes with Story 2.8" note (`:239`).
- `frontend/src/shared/api/game.ts` -- `sendAction` (`:315-375`) gets the retry loop, the second-`internal_error` stop, still-trying, the refetch before input, and the turn-refusal set. Add `retryNow()` for «Prøv igjen», the `online`/`offline`/`visibilitychange` listeners (installed once, in the browser), and the rule that a `GET` waits while an action is unsettled. Update the header (`:1-5`).
- `frontend/src/shared/api/reset.ts` -- `reset()` (`:418`) also cancels retry timers; `clearStore` resets the new fields.
- `frontend/src/shared/api/messages.ts` -- add `STILL_TRYING_MESSAGE` «Prøver fortsatt …», `RETRY_LABEL` «Prøv igjen», `OFFLINE_MESSAGE` (EXPERIENCE :188), and `ONLINE_AGAIN_MESSAGE` «Du er på nett igjen.».
- `frontend/src/shared/ui/OfflineBar/` (new) -- DESIGN `offline-bar`: ink with paper text, an icon, `rounded.lg`, at the top of the content. It has an `id` for `aria-describedby` and an optional «Prøv igjen» button. Never `aria-live`.
- `frontend/src/app/(start)/hjem/HjemStatus.tsx` -- shows `OfflineBar` above the gate (`:95`), replaces the failed-load branch (`:58-67`) with the bar plus retry, and adds «Prøv igjen» to the chrome line while still trying.
- `features/life/{LifeGoalScreen,AvatarScreen,GiftScreen,EventScreen}.tsx` -- derive saving and locked state from `pendingAction`/`offline`, not from `chosen` (`EventScreen.tsx:39`, `GiftScreen.tsx:36`). Pass the bar's id into `aria-describedby`. `EventOption` merges it with `reason`, and `Button`/`OptionRadio` take it.
- Reuse `FocusManager` (its `message` reads the chrome line after a gate change) and `ChromeLine`. Don't touch `MenuActions` or the account forms.
- Tests to extend: `shared/api/game.test.ts` (already mocks `./client` and `announce`), `client.test.ts`, `HjemStatus.test.tsx`, and the screen tests.
- `frontend/e2e/connection.spec.ts` (new) -- use `page.route` (`route.fetch()` then `route.abort()` for a lost response), `context.setOffline`, and two `browser.newContext()` (as in `login.spec.ts:50`) with `prepareEvent` (`helpers.ts:67`).

## Tasks & Acceptance

**Execution:**
- [x] `shared/api/client.ts`, `store.ts`, `reset.ts`, `messages.ts`, `game.ts` -- the protocol rules above -- one owner of the protocol (AD-18).
- [x] `shared/api/game.test.ts`, `client.test.ts` -- fake timers. Cover the same `request_id` on retry, the 2/5/10/30 schedule and pausing while hidden, each error class (including a second `internal_error`), still-trying at `saving_notice_s`, `online` and «Prøv igjen», single flight, a `GET` waiting on an unsettled action, the stale seq and lower `state_version`, `state: null`, each turn refusal, idle and tab-return refetch (changed, unchanged, failed), and `reset()` cancelling retries. Every matrix row is covered.
- [x] `shared/ui/OfflineBar/` + test; `HjemStatus.tsx` + test -- the bar, the failed load, «Prøv igjen».
- [x] The four screens + tests -- a remount mid-save shows «Lagrer …»/«Prøver fortsatt …» on the chosen control. Offline locks every control, describes it by the bar and sends nothing.
- [x] `e2e/connection.spec.ts` -- a lost gift response shows the player's own result and both requests carry one `request_id`. Offline then online. On two devices, B chooses the event, A's tap shows the notice and B's outcome. Run axe and check for one live region with the bar shown.
- [x] Sources: the spine's AD-18 «saved» note, EXPERIENCE's Offline row (the back-online text), and a `deferred-work.md` entry for 2.6's «Fortsett». The deferred entry for 2.8 (`deferred-work.md:69-71`) is closed.

**Acceptance Criteria:**
- Given a lost response, when it is retried, then the choice is applied once and its result shows.
- Given offline, when I tap an option, then nothing is sent and the bar describes why.
- Given `npm run lint`, `typecheck`, `test` and the e2e suite, when they run, then they pass.

### Review Findings

Code review of PR #255 (2026-12-06; blind-hunter, edge-case-hunter, verification-gap, acceptance-auditor). 29 findings: 6 patch entries (8 findings), 0 decision-needed, 0 defer, 21 rejected.

- [x] [Review][Patch] A `GET` released by the 15 s wait cap can overtake the action's replay, so the player's own result never shows — medium; breaks AC1 and the Boundaries rule "its replay shows the player's own result" in this case. An action keeps retrying for 15 s or more, and the player opens `/meny` or comes back to `/hjem` (`loadGame`). `getGame` stops waiting after the cap and sends a `GET` with a higher seq than a POST retry already out. If the `GET` answers first, the store holds the state after the choice, the replay's envelope fails `seq <= heldSeq`, and `shownResult` is never set. `attemptAction` ignores the `false` from `acceptEnvelope` and ends as `"sent"`. Fix: when the replay is refused only by its seq and the held view has the same `playthrough_id` and `state_version`, open its result gate anyway. Add a test where the `GET` lands between the POST retry and its answer [frontend/src/shared/api/game.ts:262]
- [x] [Review][Patch] No test checks that a refusal after a transport failure clears `offline` — medium (pre-verified gap). Moving `answered()` into the `ok` branch passes all 157 tests, and a player would then be stuck behind the bar with locked controls after "Never reached server" plus "Other device chose". Extend "a refusal on a retry is a refusal" with `offline: false` and one `ONLINE_AGAIN_MESSAGE` [frontend/src/shared/api/game.test.ts:324]
- [x] [Review][Patch] No test covers a 401 on the check before an input — medium (pre-verified gap). Deleting the branch passes all 157 tests, and the player would then see a false «Ingen nett …» and reach login only at the next scheduled `GET`. Add a tab-return case where `fetchGame` answers `401`: outcome `"logged-out"`, the listener is called, no `postAction`, `offline` is false [frontend/src/shared/api/game.test.ts:413]
- [x] [Review][Patch] No test covers `online` during a failed-load retry — low (pre-verified gap). Limiting `onOnline`'s retry to action operations passes all tests, and the bar would then stay up to 30 s after the network returns. Add a case where `loadGame()` fails, then `offline` and `online` fire: `getGame` is called again with no timer advanced [frontend/src/shared/api/game.test.ts:528]
- [x] [Review][Patch] The lost-response e2e test checks the bar and «Lagrer …» only in the 2 s before the retry answers — low; a slow CI runner can miss the window. Hold the second route a few seconds before `route.continue()` [frontend/e2e/connection.spec.ts:72]
- [x] [Review][Patch] The PR body and the build's session log say «28 funn: 6 rettet, 22 avvist», but the Review Triage Log has 22 rows (6 patch, 16 reject). This is part of the plan-to-code trace (criterion 1). Fix the numbers in the PR body; the log is history, so this review's log records the correction [PR #255 body]

**Rejected:**
- acceptance-auditor: AC3, no green full e2e run after the review patches — false: CI's compose job runs `npm run e2e` in all three browsers (`ci.yml:216-222`), and it passed on the PR head `3b8a2d4`.
- acceptance-auditor: `waitForAction`'s 15 s timer breaks the frozen "Never: any other timer" — rejected: the timer sends no request, it only stops a wait. The cap came from the build's triage #1 and the spine records it. The only fix would edit the spec under review. The human can see this here and in the PR.
- acceptance-auditor: `refusalMessage` shows the other-device line for any refusal whose view names another playthrough — false: the backend checks `playthrough_id` first and refuses with `game_changed` (`persistence/game.py:216-218, 280-281`), so no other code arrives with another playthrough.
- acceptance-auditor + blind-hunter: the spec says `done`, sprint status says `review` — false: that is the convention (the build sets the spec to `done`; sprint status moves to `done` when the review is through, as in 2.4). Row 14 of the Review Triage Log is history.
- acceptance-auditor: the two-device e2e test never shows B's outcome on A's screen — false: A's screen doesn't show another device's result (the result gate opens only for one's own answer), so B's outcome can only be checked in the state, which the test does.
- acceptance-auditor: the e2e tests don't check the announcements — false as a defect: `game.test.ts` checks both announcements once each way, and the e2e test checks one live region.
- acceptance-auditor + blind-hunter: `lastAnswerAt` moves only when an envelope is taken, and `tabReturned` is cleared only by the check — low: at worst one extra `GET` before an input, which is harmless.
- edge-case-hunter: a background `GET` swapping the gate while an action is out puts «Lagrer …» on the wrong option — low: needs the 15 s cap case above and lasts only until the replay lands. The fix adds guards to four screens.
- edge-case-hunter + blind-hunter: «Prøv igjen» during the refetch after a refusal with no view resends the refused POST — low: needs a view-less refusal (a bad body) plus a refetch slower than `saving_notice_s`. The resent POST is refused again and the refetch runs again, with the same end state. The fix adds a flag.
- edge-case-hunter: `online` while an attempt is out doesn't retry at once — low: going offline makes the browser fail the request in flight at once, so the controller is null when `online` fires. A hung request is bounded by the 15 s timeout. The fix changes abort behaviour.
- edge-case-hunter: the `game.test.ts` mocks ignore the signal and the 15 s cap — low: stale attempts are ignored by controller identity, which the «Prøv igjen» tests cover. The missing ordering test is part of the first patch.
- blind-hunter: focus falls to `<body>` when a «Prøv igjen» button unmounts with no gate change — low: needs a keyboard user, the bar's «Prøv igjen» with a game shown (or a second `internal_error`), and a retry that changes no gate. The fix adds focus logic outside `FocusManager`. Worth its own issue if the group wants it.
- blind-hunter: the bar says «… ikke velge …» while a save is out, with no «Prøv igjen» before `saving_notice_s` — false: the spec's Still trying and Offline decisions say exactly this.
- blind-hunter: listeners stack under Fast Refresh, and a page opened in a background tab checks before its first input — low: development only, and at worst one extra `GET`.
- blind-hunter: `waitForAction` leaves resolvers in `settledWaiters` — low: they are freed when the action settles, and their number is bounded by the `GET`s made during one action.
- blind-hunter: the regenerated `epic-2-context.md` is already out of date — false: it is compiled before the build and describes the state at that time; the next build regenerates it.
- blind-hunter: the spine leaves out `origin_refused`, what follows a second `internal_error`, and the input refused while a `GET` retry waits — false: `origin_refused` was a transport code before this story (AD-12/AD-13); "`internal_error` at most once" is the stop; an input during a `GET` retry is refused because `offline` is set, which the spine says.
- blind-hunter: the offline e2e test's `expect(sent).toEqual([])` can't fail — false: the second check (`connection.spec.ts:125`) runs after four widths with axe and going online, long after any `request` event.
- blind-hunter: no browser test for «Prøver fortsatt …», the failed first load or a remount mid-save — low: these are covered in jsdom (`game.test.ts`, `HjemStatus.test.tsx`, the screen tests). The spec's e2e task doesn't ask for them.
- blind-hunter: `deviceB`'s context isn't closed when the test fails — low: Playwright closes it with the worker.
- blind-hunter: the `pendingAction` fixture uses `playthrough_id: null` and `month: 1` — low: the screens read only `action` and `stillTrying` from it, never the body.

## Implementation Notes

- **`internal_error` in `client.ts`** comes back as `{kind: "transport", internalError: true}`, not as a refusal. The account forms keep treating it as a transport failure, and `game.ts` counts it per action.
- **Coming back online** with nothing to retry runs one `GET /api/game` (AD-18 lists `online` as a fetch trigger). With a retry waiting, that retry goes out at once instead.
- **Any server answer clears `offline`**, not only a 200. A second `internal_error` clears it quietly, so the controls unlock. (Since herding 6 the first `internal_error` clears it too and never sets it; see the Spec Change Log.)
- **A failed refetch after a `state: null` refusal** shows the offline bar and is retried on the schedule, instead of the transport chrome line.
- **Fixtures:** in `HjemStatus.test.tsx`, `already_chosen` and `wrong_step` now expect the other-device line. The `wrong_step` view's `state_version` is raised to 4, because the store now rejects a lower one.
- **Local e2e:** the stack ran with `SIGN_UP_LIMIT_PER_HOUR=1000`, and the `sign_up` rows in `auth_attempts` were cleared, as the README says to do for a full run.

## Spec Change Log

- 2026-12-09 (herding 6, #337, retro B5 accepted in PR #333): the Error classes decision no longer holds for `internal_error`. It is a server answer, so it never sets `offline`, and it clears an offline state a transport failure set. It is retried once on the same schedule with the same `request_id`, and a second one ends the action, the check before an input, or a `GET` with the transport chrome line. The check before an input keeps «Lagrer …» through its one retry. A load that ends this way shows the `h1` and the transport line with «Prøv igjen» in place of «Laster …», and a later `ok` fetch clears the line. An input while a `GET` waits to retry after an `internal_error` cancels that retry and goes out. This changes the Error classes decision (l.23) and the note on `offline` (l.125). The frozen block stays as it was approved; the spine's AD-18 says the same (spec-gh-337-herding-sesjonslogg-issues-6.md).

## Review Triage Log

Review 1 (2026-12-06; blind, edge-case and verification-gap layers):

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | `getGame()` waits on `actionSettled()` with no bound, so `/meny`'s first check and the lost-logout fallback (`MenuActions.tsx:81,168`), the nickname and deletion checks, and an aborted entry check hang while an action keeps retrying offline | medium | patch | Confirmed: `client.ts` `getGame` awaits `actionSettled()` before it looks at the caller's signal, and `MenuActions.tsx:168` awaits it, so the menu stays pending instead of «Prøv igjen» (AD-18's lost logout). Fix: stop waiting when the caller's signal aborts (answer `aborted`) or after `GAME_TIMEOUT_MS`, then send. The stale-response check still orders the answers. The spine's "a GET waits" gets the same bound. |
| 2 | «Prøv igjen» during the check before an input skips the check | medium | patch | Confirmed: `retryNow()` aborts the check's controller and calls `run()` → `attemptAction`, so the comparison of (`playthrough_id`, `state_version`) never happens. That is reachable when the check takes longer than `saving_notice_s` (the timeout is 15 s). Fix: while the operation is in its check, «Prøv igjen» restarts the check. |
| 3 | `game.test.ts`'s `getGame` mock doesn't wait on `actionSettled()` like the real one | low | patch | Confirmed (`game.test.ts:41-48` vs `client.ts`). A direct fix to the mock. |
| 4 | No test for the life-goal confirm (`LockedButton`) described by the bar while offline | low | patch | Pre-verified gap. |
| 5 | `client_times` unverified: the fixture values equal `FALLBACK_TIMES` | low | patch | Pre-verified gap. |
| 6 | Spec decisions not carried into the spine (the 15 s timeout, the hidden pause) | low | patch | AD-18 says "Every request has a timeout" with no length. A direct edit to the source. |
| 7 | A background 401 on `/meny` doesn't route to login | low | reject | Needs an action left retrying while the player is in the menu and the session ending meanwhile. The next menu request gets the 401 and routes. The fix is a listener in `MenuActions`, which the spec keeps untouched. |
| 8 | A retried load that ends in a non-401 refusal leaves «Laster …» | low | reject | `GET /api/game` has no non-401 refusal in the backend today (`game.py:125`). Fixing it would add a branch for an answer that never comes. |
| 9 | «Ingen nett» shows for server faults, not only a lost network | false | reject | By design: AD-18 says offline is "`navigator.onLine` false or a transport failure", and the spec's Offline decision says the same. |
| 10 | «Du er på nett igjen.» is overwritten by the gate change from the same answer | low | reject | One live region, and the later message wins. The gate's heading is the more useful one to keep, which is the same reasoning as the «saved» decision. |
| 11 | Retries keep firing while `navigator.onLine` is false | low | reject | Each fails at once with no request leaving the device, and `online` retries at once. The spine's schedule has no offline pause. |
| 12 | `attemptAction`'s early return can leave a permanent lock | false | reject | Unreachable: `pendingAction` is cleared only by `end()` (which clears `op` first) or by `reset()` (whose hook clears `op`). |
| 13 | A remounted goal or look screen loses the pick when the save ends without a result | low | reject | Needs a remount mid-save plus a second `internal_error`. The player picks again. Fixing it means keeping the pick past the action. |
| 14 | Spec says `in-review`, sprint status says `in-progress` | false | reject | Sprint status is synced at the end of the build (step 5). |
| 15 | The `epic-2-context.md` rewrite drops guidance | false | reject | A compiled file, regenerated by the workflow because planning docs were newer. The dropped lines describe done stories, and the rules are in the spine and EXPERIENCE. |
| 16 | The e2e tests check less than the spec says (B's outcome via the API, `results` length, no back-online announcement) | low | reject | Backend replay tests already prove one `action_log` row (`test_game_api.py:199`). The unit tests cover the announcement and the replay flag. |
| 17 | The no-envelope offline branch renders a bare `h1` outside `FocusManager` | low | reject | Same as the failed-load branch before this story (pre-existing pattern). The bar is the content. |
| 18 | `attemptFetch(null)` can succeed while a fetch retry is still scheduled | low | reject | Needs two overlapping fetch paths. The stale op ends at its next retry (2 s), and the fix is a new guard. |
| 19 | The check before an input treats a non-401 refusal as transport | low | reject | No such refusal exists for `GET /api/game` (see 8). |
| 20 | The refetch after a view-less refusal treats a non-401 refusal as transport | low | reject | As 19. |
| 21 | An account flow's 200 from `getGame` doesn't clear `offline` | low | reject | The running retry clears it within its schedule. Fixing it would couple the account path to the game client's offline state. |
| 22 | On `/hjem`, a 401 calls `router.replace` twice (screen and listener) | low | reject | Idempotent. |

## Design Notes

The pending action lives in the store, not in the `sendAction` closure. That way a remounted screen, «Prøv igjen», `online` and `reset()` all act on the same request, and the body to resend is the stored one, never rebuilt from a newer view.

## Verification

**Commands:**
- `cd frontend && npm run lint && npm run typecheck && npm run stylelint && npm run format:check && npm test` -- expected: all pass
- `docker compose up -d --build --wait && cd frontend && npx playwright test` -- expected: all pass in the three browsers. On this machine, use `DB_PORT=55432` (spec 2.5).
