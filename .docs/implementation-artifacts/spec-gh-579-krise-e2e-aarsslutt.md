---
title: 'gh-579: the crisis e2e closes the year end when its month is December'
type: 'bugfix'
created: '2026-12-14'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context:
  - '{project-root}/frontend/e2e/year-end.spec.ts'
  - '{project-root}/frontend/src/shared/gates/gateFor.ts'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `frontend/e2e/krise.spec.ts` fails on `main` now and then (#579): in two runs on 2026-12-14 it failed in Chromium and WebKit and passed on the next run. The spec plays a fresh life through the API until the band says a crisis starts next month. Each new life gets its own random seed, so that month varies. When the open month is December with nothing pending, `/hjem` shows the year end (Story 4.1, `gateFor` → `yearEnd`) instead of the hub. That happens before the CTA (the hub's «Fortsett til …» never appears, timeout 90 s), or after the crisis end's «Fortsett» (the hub's h1 «Hjem, …» isn't found). The app is right. The spec doesn't allow for the year end.

**Approach:** In the spec only: wherever the hub is expected, accept the hub or the year end, and close a year end with its «Fortsett» (no request, page session only), as `year-end.spec.ts` already does (`hub.or(yearEnd)`). Everything else the spec asserts stays the same.

</frozen-after-approval>

## Implementation Notes

- `frontend/e2e/krise.spec.ts`: a helper `toHub(page)` reads the view's `year_end` from `GET /api/game`. When it's true, it expects the year end's h1 (`/^\d{4} er over$/`) to have focus and clicks «Fortsett» (exact). Then it expects the hub's h1 («Hjem, …») to have focus. It's used after `page.goto("/hjem")`, before the CTA, and after the crisis end's «Fortsett», where it replaces the bare assertion on the hub's h1. Reading `year_end` from the API, and not from the DOM, makes the spec fail if the app skips the year end or shows it in the wrong month (review finding 1).
- `page.goto("/hjem")` starts a new page session, so a year end closed earlier isn't remembered. The helper covers that too.
- No app code changes. The year-end gate and its order (`crisisEnd` before `yearEnd`) are as Story 4.1 and Story 7.7 built them.
- Evidence (the Playwright report from run 49347019449): all three failing traces show December. Chromium and WebKit stopped at the CTA on «2027 er over» / «2028 er over». WebKit's retry passed the crisis and stopped after the crisis end's «Fortsett» on «2027 er over». Run 49332080887 failed the same way in WebKit and Firefox, so all three browsers have hit it.
- Not verified locally: Docker wasn't running on this machine. Typecheck, ESLint and Prettier pass. CI runs the spec, Chromium only on a PR and all three browsers on `main`. Which month the crisis lands in is up to the seed, so a single run may not take the December branch.
- Superseded in part by spec-gh-579-krise-e2e-faste-liv: `toHub` now checks `year_end` against the month (December with nothing pending) and the h1's exact year, and two seeded lives run both year-end branches on every run.

## Review Triage Log

- Blind Hunter 1, `toHub` lets a wrong gate pass by reading the DOM: **medium, patched**. `toHub` now takes `year_end` from the API view and asserts that exact screen.
- Blind Hunter 2, the December branch is exercised only by luck: **low, patched in spec-gh-579-krise-e2e-faste-liv**. First rejected here as needing a new API (a fixed seed per life, which the start action doesn't take). The review of #582 showed that wrong: `copySeededLife` (`frontend/e2e/helpers.ts`) already copies a seeded life on `test-v1` with `CI_SEED` into a new user, so its months are fixed with no new API. Two CI seed users, «ci-krise-i-januar» (year end before the CTA) and «ci-krise-i-desember» (year end after the crisis end), now run both branches on every CI run.
- Blind Hunter 3, the diagnosis doesn't explain the frequency or why it started 2026-12-14: **maybe-false, rejected**. All three traces land in December, so crisis months may cluster around the year's end (yearly costs with no job). Whatever moved them, the app shows the year end correctly, and the spec has to allow for it in any month. Settling it would take the crisis month distribution of seeded runs before and after the 2026-12-14 merges. That doesn't change this fix.
- Blind Hunter 4, the spec says Chromium and WebKit, the issue says all three: **low, recorded**. Firefox failed in run 49332080887 (see the evidence above). The frozen intent stays as written.
- Blind Hunter 5, the file header covers only half the fix and leaves a dangling «The»: **low, patched**. The header is rewrapped and names both places.
- Blind Hunter 6, the inline comment implies a year end always comes first: **low, patched**.
- Blind Hunter 7, `/ er over$/` is too loose: **low, patched** to `/^\d{4} er over$/`.
- Blind Hunter 8, the spec's bookkeeping is unfinished: **low, patched**. The status is `done`, and `context` names `year-end.spec.ts` and `gateFor.ts`.
