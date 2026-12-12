---
title: 'Fiks: two flaky tests, the credit panels in Vitest (#492) and the plan note in Playwright (#507)'
type: 'bugfix'
created: '2026-12-12'
status: 'done'
baseline_revision: 'ad6d3c54b9341fddf467a1ff8947cc068849867a'
review_loop_iteration: 0
followup_review_recommended: true
context: []
warnings: ['multiple-goals']
deferred:
  - summary: >-
      A send that resolves after its test has ended can still request a frame in the next test, which the setup then tracks as that test's frame.
    evidence: |-
      Unverified (medium if true). The setup cancels only the frames pending when afterEach runs. A component whose `await sendAction(...)` continuation runs after the test has ended would request its frame under the next test. Every credit test's sendAction mock is `async () =>` and resolves at once, and each test waits for the outcome (announce, dismissRefusal, the closed sheet) before it ends, so no credit test does this today. To settle it, find a unit test anywhere in src that ends while a mocked send is still pending in a component that schedules a focus frame (candidates: MenuActions.test.tsx:1442,1605 and AvatarScreen.test.tsx:133, whose sendAction mocks are not plain async).
    location: >-
      frontend/src/shared/test/setup.ts
    severity: medium (unverified)
---

<intent-contract>

## Intent

**Problem:** (1) #492: in CI, `LoanPanel.test.tsx` and `PaymentPlanPanel.test.tsx` > «… amount refusal at the field …» fail with `expected vi.fn() to be called at least once`, and `PaymentPlanPanel.test.tsx` > «moves focus to the plan's heading …» fails with `toHaveFocus`, each after the full 3 s `waitFor`. Speed is not the cause. A panel that pays (`RunningLoan.pay`, `PaymentPlanPanel.pay`, `FamilyLoanPanel`, `CardPanel`, `LoanSheet.focusHeading`, `CardOffer`) schedules a `requestAnimationFrame` that moves focus after the render. The test ends as soon as `announce` is called, and the frame is still pending. `cleanup()` unmounts the tree but does not cancel the frame, so it runs in the next test. With the old ref now null, it focuses `document.getElementById(<heading id>)`, which is the next test's heading with the same id. On a busy runner the frame lands between `user.type`'s click on the field and its first key. The keys then go to the `<h2>`, the field stays empty, `parseAmount("")` refuses, and nothing is sent. The wait then times out after its full 3 s. (2) #507: `nedbetalingsplan.spec.ts:203` expects `i måneden i ${months} måneder`, but when the path first gets the plan offered in month 59 the engine correctly writes «i 1 måned». Separately, about 1 path in 13 never gets the plan offered before month 60, and the life ends with `409 game_ended` in `act`.

**Approach:** (1) The shared Vitest setup tracks frame callbacks and cancels any still pending when a test ends, before `cleanup()`. No frame then runs in a later test. A setup test locks this in. (2) The spec names the months the way the engine does («1 måned» or «N måneder»). `playToThePlan` starts a fresh account and life, up to 3 lives, when a life ends without the plan offered, and still asserts that the plan is offered in the end. The app is correct, so no app change.

## Boundaries & Constraints

**Always:** each credit test still asserts the same thing (the amount sent, `dismissRefusal`, the error text, the heading's focus). The e2e test still checks the engine's note against min(PLAN_TERM, 60 − month), and still requires a crisis step that offers the plan, a card balance above 0, the plan in the bank and every width check.

**Never:** no change to components' focus logic (the fallback to the heading by id is how focus works when the field leaves the page). No longer `asyncUtilTimeout` or test timeouts as the fix. No change to the engine, `content/library/`, `manifest.yaml`, `kernel.py` or tuning figures. No use of the compose project `lifemode`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Frame left by a test | test A schedules a frame and ends before it runs | the frame never runs, so test B's focus and typing are untouched | none |
| Frame inside a test | a test awaits its own frame (`BankStatus.test.tsx`), or waits for focus moved in one | runs as before | none |
| Plan offered in month 59 | note «… i 1 måned. …» | the spec expects «i 1 måned» | none |
| Plan offered in months 39-58 | note «… i N måneder …», N = min(12, 60 − M) | unchanged | none |
| Life ends without a plan offer | status `completed` at month 60 | a new account and life are played, up to 3 lives, then the existing assertions apply | the 3rd life fails as today |

</intent-contract>

## Code Map

Paths from the worktree root `.claude/worktrees/fiks-ustabile` (branch `fiks/ustabile-tester`).

- `frontend/src/shared/test/setup.ts` -- unit setup (`configure({ asyncUtilTimeout: 3000 })` from #478, `afterEach(cleanup)`). The frame tracking goes here. Vitest's jsdom env defines `globalThis.requestAnimationFrame` as a getter/setter that forwards to the window (`populateGlobal`), and jsdom runs frames with `pretendToBeVisual: true`.
- `frontend/src/features/credit/LoanPanel.tsx:87-89,432-436`, `PaymentPlanPanel.tsx:99-108`, `FamilyLoanPanel.tsx:91-98`, `CardPanel.tsx:221-223,255-258`, `CardOffer.tsx:98` -- the frames that leak (read-only).
- `frontend/src/features/credit/*.test.tsx` -- the tests the leak hits: LoanPanel «running loan» refusal (after «sends pay_loan»), PaymentPlanPanel focus and refusal tests, CardPanel «moves focus to the crisis check …», CardPanel «shows a fixed amount's refusal …», LoanPanel «announces an asked price's figures …» (read-only).
- `frontend/src/app/(start)/penger/BankStatus.test.tsx:925,1663` -- awaits its own frame (must keep working).
- `frontend/e2e/nedbetalingsplan.spec.ts:27-33,147-173,199-204` -- `PLAN_TERM`, `LAST_MONTH`, `playToThePlan`, the note's term.
- `backend/app/features/credit/engine/crisis_view.py:186-208` `_plan_note`, `loan.py:197` `months_text` («1 måned» / «N måneder»), `plan.py:129` `months_by_last` -- the engine's side (read-only, correct).
- `frontend/e2e/helpers.ts:102-168` -- psql through `docker compose exec db`, honours `COMPOSE_PROJECT_NAME`.

## Tasks & Acceptance

**Execution:**
- `frontend/src/shared/test/setup.ts` -- wrap `requestAnimationFrame` and `cancelAnimationFrame` so the setup knows the pending frames. In `afterEach`, cancel them before `cleanup()`. Comment why (#492).
- `frontend/src/shared/test/setup.test.ts` -- new. Test A schedules a frame and ends. Test B waits past several frame intervals and asserts that A's callback never ran. A frame inside a test still runs.
- `frontend/e2e/nedbetalingsplan.spec.ts` -- the term text uses «1 måned» for one month. `playToThePlan` plays up to 3 lives, with a fresh account after cleared cookies when a life is no longer active without the plan offered. Fix the header comment's probe facts.

**Acceptance Criteria:**
- Given the credit folder's tests, when they run repeatedly under CPU load (many threads, alongside the full suite), then none fails.
- Given the reproduction probe (slow frames, a pending frame run right after the next test's field gets focus), when it runs with the fix, then the LoanPanel and PaymentPlanPanel tests that it broke before pass.
- Given `nedbetalingsplan.spec.ts`, when it runs several times in WebKit (and once in Chromium and Firefox) against an own compose stack, then it passes.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 24 findings — high 0, medium 2, low 6, false 13, maybe-false 3
- findings:
  - `[medium]` `[patch]` (blind) The retry starts a new life for any end, so a bug that ends a life early would be hidden. Fixed: a new life only when the ended life stopped at month 60 (`LAST_MONTH`), and any other end fails on the assertions.
  - `[low]` `[patch]` (blind) When every life ends without the plan, the failure has no context. Fixed: the first assertion names the lives played, the last month and the status.
  - `[medium]` `[patch]` (blind) `test.slow()` (90 s) was not revisited for up to 3 lives. Fixed: `test.setTimeout(test.info().timeout * LIVES)`, commented as time for the extra lives, not a wait for the app. A life takes 10-30 s.
  - `[low]` `[reject]` (blind) The leftover failure rate is not stated and the 80-run probe can't be redone. The header comment gives the measured rate (about 1 in 13), the spec's Design Notes give the method, and the probe is a copy of the path with a log line. Cosmetic.
  - `[low]` `[reject]` (blind) The rest-becomes-debt line (`plan.rest`) is not checked for late plans. That coverage gap existed before this change, and this change adds no code there. Only low, so not deferred.
  - `[low]` `[reject]` (blind) The ternary repeats `months_text`. It is one ternary, its comment names `months_text`, and a wording change fails loudly on line 203.
  - `[false]` `[reject]` (blind) Frames requested during `cleanup()` survive. No `requestAnimationFrame` in src is called from an effect cleanup or an unmount handler (the verification layer grepped every call site), so nothing is requested during cleanup.
  - `[low]` `[patch]` (blind) The comment «Every frame is tracked» is wrong while fake timers are installed. Fixed: the comment says frames under `vi.useFakeTimers()` belong to the fake clock, are not tracked, and are dropped when real timers come back.
  - `[low]` `[patch]` (blind) The setup test passes vacuously when run alone. Fixed: the first test sets `leftOne`, and the second asserts it. Run alone with `-t`, it now fails.
  - `[false]` `[reject]` (blind) The third setup test only tests jsdom. It does catch a wrapper whose cancel stops calling the real cancel ("cancelled" would be pushed) and a wrapper that drops callbacks (the await never resolves), as the verification layer showed.
  - `[maybe-false]` `[defer]` (edge) A send that resolves after the test ends requests its frame under the next test. No credit test does this (every mock resolves at once and is awaited). Deferred as medium (unverified), with what would settle it.
  - `[false]` `[reject]` (edge) cleanup() flushes effects that request frames after the cancel. Same refutation as the blind finding on frames during cleanup.
  - `[low]` `[patch]` (edge) Fake timers bypass the wrapper. Same root cause as the fake-timer comment finding and fixed by it. A real frame cancelled through a fake `cancelAnimationFrame` would need a test that requests a frame before `useFakeTimers` and cancels it after, and no test does.
  - `[low]` `[patch]` (edge) The second setup test can pass vacuously. Same fix as the blind finding (`leftOne`).
  - `[medium]` `[patch]` (edge) Retry lives hit the 90 s test timeout. Same fix as the blind time-budget finding.
  - `[maybe-false]` `[reject]` (edge) Extra sign-ups per retry count toward `SIGN_UP_LIMIT_PER_HOUR` (default 60). CI sets 1000 (`ci.yml:199`), and local e2e runs are told to set 1000. A retry adds at most 2 sign-ups in about 1 run in 13. Only low if true.
  - `[maybe-false]` `[defer]` (edge, claim) «No frame then runs in a later test» is too strong for late continuations. Same root cause as the deferred late-continuation finding, and recorded there.
  - `[false]` `[reject]` (verification, other) The first assertion's message hides that 3 lives were played. Same as the blind finding on failure context, and fixed by it. The verdict is false only because that patch already covers it.
  - `[false]` `[reject]` (intent) Evidence under load lives only in prose. CPU load can't be encoded in a unit test. The loaded runs and the probe were run and are recorded in Verification and the Auto Run Result. The credit tests themselves run in CI.
  - `[false]` `[reject]` (intent) The fix is global, not scoped to credit. The leak is in the harness (one jsdom window per file), so the fix belongs there. Any test file with frame-scheduling components benefits.
  - `[false]` `[reject]` (intent) The two named assertions are not tied to the fix in the diff. Those assertions are the credit tests, unchanged, and the probe shows them fail without the fix and pass with it.
  - `[false]` `[reject]` (intent) WebKit is not explained. The cause does not depend on the browser: the draws decide the month, and 2 of 80 API-only paths got the plan first in month 59 with «i 1 måned». WebKit was simply the browser running when it happened.
  - `[false]` `[reject]` (intent) The oracle copies the engine's formula. `min(term, 60 − month)` is rule 13 as `plan.py` documents it. This check existed before the change, and the change keeps it.
  - `[false]` `[reject]` (intent) The retry is outside line 203. The task is to make the test stable, and the probe showed the 409 `game_ended` failure in the same test (6 of 80). No assertion is weakened.

## Design Notes

Evidence (2026-12-12, local): a probe that logged frames by test name showed 4 frames from one test running in the next. With 200 ms frames, and with a leftover frame run right after the next test's field got focus, the probe reproduced CI's exact failures: `LoanPanel … refusal` «expected "vi.fn()" to be called at least once» at 3207 ms, and `PaymentPlanPanel … moves focus` `toHaveFocus` at 3163 ms. 80 API-only playthroughs of the e2e path against a local stack got the plan first offered in months 39-59. 2 of them were in month 59 with the note «… i 1 måned …», so match=false. 6 never got it before the life ended (409 `game_ended`).

Why setup.ts and not the components: cancelling on unmount would break the app. When the loan or plan is paid off, the component that scheduled the frame unmounts, and the frame must still move focus to the heading. The leak is the test harness's, because jsdom keeps one window for every test in a file.

Why a retry of the life is no weaker: the assertion «a crisis step offers the plan» checks the path, not the feature. The old comment's claim, from 8 seeds, that every path reaches the plan by month 52 is not true. Every feature check still runs on the life that reached the plan.

## Verification

**Commands:**
- `cd frontend && npx vitest run --project unit src/features/credit src/shared/test` -- expected: all pass, repeated runs.
- `cd frontend && npx vitest run --project unit --pool=threads --maxWorkers=16` (several times, two at once) -- expected: all pass.
- `cd frontend && npm run typecheck && npm run lint` -- expected: clean.
- `COMPOSE_PROJECT_NAME=fiksustabile E2E_BASE_URL=http://localhost:8187 npx playwright test e2e/nedbetalingsplan.spec.ts --project=webkit --repeat-each=5` -- expected: 5 passed.

## Auto Run Result

Status: done

**Summary.** #492: the unit setup now tracks `requestAnimationFrame` and cancels every frame still pending when a test ends, before `cleanup()`. Before this, a panel's focus frame from one test ran in the next. It focused that test's heading by id between `user.type`'s click and its first key, so the field stayed empty and nothing was sent. That is CI's «expected vi.fn() to be called at least once» and `toHaveFocus` after 3 s. The timeout and the components are unchanged. #507: the app is right. In month 59 the engine writes «i 1 måned», and the spec expected «i 1 måneder». The spec now uses the engine's words. It also plays a new account and life (up to 3) when a life reaches month 60 without the plan offered, which happened in 6 of 80 probe paths (409 `game_ended`). The feature assertions are unchanged.

**Files changed.**
- `frontend/src/shared/test/setup.ts` -- tracks and cancels leftover frames at the end of each test (#492).
- `frontend/src/shared/test/setup.test.ts` -- new. Checks that a frame a test leaves pending never runs in the next test, and that awaited and cancelled frames behave as before.
- `frontend/e2e/nedbetalingsplan.spec.ts` -- «1 måned» for one month. `playALife` and `playToThePlan` with up to 3 lives, a retry only after an end at month 60, a failure message with context, and a time budget for the extra lives. The header comment has the new probe facts.

**Review.** 4 layers, 24 findings. Patches: 2 medium (the retry only at month 60, and the time budget) and 3 low (the failure message, the fake-timer comment, and the `leftOne` guard). Their duplicates from other layers share those patches. Deferred: 1, the late send continuation (medium, unverified). Rejected: 13 false, 1 maybe-false that would only be low (the sign-up limit), and 3 low (the rate not stated, `plan.rest` coverage existing before this change, and the copied ternary). Reasons are in the triage log. Follow-up review recommended: true. Two medium entries were patched (2 medium, 3 low). The named risk: the retry path (a second life after clearCookies) ran once, and only because a temporary edit forced it. The month-59 branch was reached only by the API probe, not in a full e2e run.

**Verification** (2026-12-12, local, Windows):
- Vitest, credit and setup tests with `--pool=threads --maxWorkers=16`: 83/83, 3 runs in a row after the review. The implementer also ran them 4 times beside a full suite.
- Full unit suite with `--pool=threads --maxWorkers=16`: 1064/1064, also 2 runs at once alongside the credit runs.
- Probe (frames take 200 ms, and a leftover frame runs right after the next test's field gets focus): without the fix, LoanPanel «running loan» refusal failed with CI's exact message (3193 ms), and so did PaymentPlanPanel «announces a short line …». With the fix: 80/80.
- `setup.test.ts` without the setup change: «never runs the frame a test before it left pending» fails.
- `npm run typecheck`, `npm run lint` and Prettier on the changed files: clean.
- e2e against an own stack (`-p fiksustabile`, port 8187, `SIGN_UP_LIMIT_PER_HOUR=1000`): WebKit `--repeat-each=5` 5/5 (39.8 s). Chromium and Firefox 2/2. WebKit with a forced second life (the first life thrown away by a temporary probe edit): passed, life 2 got the plan in month 47.
- Probe of the e2e path (80 API playthroughs): the plan was first offered in months 39-59. 2 of the 80 were in month 59 («i 1 måned», the old spec's mismatch), and 6 ended at month 60 without it.

**Residual risks.** The month-59 branch was checked by the 80-path probe and by reading the code, not by a full e2e run that landed there. A third life is rare (about 1 run in 169) and has a budget of 3 × 90 s. Frames scheduled under `vi.useFakeTimers()` are not tracked (documented). The deferred late-continuation case.
