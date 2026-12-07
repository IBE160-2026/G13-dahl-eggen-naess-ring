---
title: 'gh-256: the axe check no longer crashes Firefox'
type: 'bugfix'
created: '2026-12-07'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `frontend/e2e/continue.spec.ts` crashes Firefox's content process («Page crashed», SIGSEGV) during the axe check on February's hub. It crashes every time on macOS (6 of 6 runs) and in 2 of the last 3 CI runs on Linux (issue #256). The cause is not the app. In Playwright's Firefox (build 1572, Playwright 1.65.1), reading an element's `ariaLabelledByElements` both from the page's own JavaScript world and from Playwright's isolated world crashes the tab, in either order. Playwright's role queries read it in the isolated world. Axe reads it in the page's world. On the hub, `<section aria-labelledby="hub-month">` gets both reads: `getByRole` in the test computes its name, and then axe runs. A static page with the same markup crashes the same way, while Chromium and WebKit don't.

**Approach:** In Firefox, `expectNoSeriousAxeFindings` removes the ARIA element reflection properties (`aria…Element`/`aria…Elements`) from `Element.prototype` in the page's world before axe runs. Axe then falls back to reading the `aria-*` id attributes, which gives the same result for our markup, since the app never sets these properties itself. Playwright's isolated world keeps its own copy, so its role queries still work. Product code doesn't change.

</frozen-after-approval>

## Implementation Notes

- **Finding the cause (2026-12-07):** removing parts of the page found the trigger. With `<section>`'s `aria-labelledby` removed, the `h2`'s id changed, or the `h2` replaced by a clone, the crash went away. Wrapping DOM methods in the page showed that the last call before the crash was `section.ariaLabelledByElements`. One read in the page's world after Playwright's role query was enough, with no axe. Reading twice from the page's world, or twice through Playwright, is fine. January's hub passed only because the spec never runs axe on it.
- **`frontend/e2e/helpers.ts`:** new `dropAriaElementReflection`, called first in `expectNoSeriousAxeFindings`. It applies only in Firefox (`browserType().name()`), so Chromium and WebKit run axe as before. Because every spec runs axe through this one helper, all 44 calls get the fix, not just `continue.spec.ts`. Other pages with an `aria-labelledby` (`PrivacyShort`, `SignUpForm`, `Sheet`) never got a role query that computes that element's name and an axe run in the same test, which is why they didn't crash. `retries: 1` in CI didn't hide this one: the retry crashed too.
- **`frontend/e2e/axe-check.spec.ts` (new, no stack needed):** a role query, then the axe check, then a role query on the hub's markup. Without the workaround it crashes in Firefox (checked). A second test shows that axe still finds a broken `aria-labelledby` reference after the properties are gone.
- **Verified:** `continue.spec.ts` passes 6/6 in Firefox on macOS (it crashed 6/6 before). The whole e2e suite passes in Chromium, WebKit and Firefox against the compose stack: 189 passed, 183 earlier tests plus the 6 new ones. `lint` and `typecheck` pass. CI on the PR decides for Linux.
- **Issue #200 has the same cause:** `sign-up.spec.ts:81` («invalid input shows every field error at once») crashed in Firefox at the axe check, about 1 run in 10. Run 20 times in Firefox with 5 workers, it crashed 3 of 20 without the fix and 0 of 20 with it. The comment in `sign-up.spec.ts` on why it avoids `getByLabel` describes the same crash. That workaround is left in place: `field()` works as it is.
- **Local stack:** sign-ups are limited to 60 an hour by default (compose). The debugging ran into that limit, so the backend was restarted with `SIGN_UP_LIMIT_PER_HOUR=1000`, as in CI.

## Review Triage Log

Review 1 (2026-12-07; blind-hunter):

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | "The same answer" holds only when every id reference resolves | low | patch | Correct. axe's `getIdrefsValue` returns the property's resolved elements when it has them, and the raw attribute otherwise. The comment now says the answer is the same when every referenced id exists, and the second test shows that a broken reference is still reported. |
| 2 | The second test doesn't prove the workaround ran in Firefox | false | reject | The first test is the proof: without the workaround it crashes in Firefox (checked). The second checks what axe still catches once the properties are gone. |
| 3 | `browser()` is null in a persistent context, so the fix is skipped without a word | low | reject | No spec in the repo uses a persistent context. It would mean extra plumbing for a state nothing reaches. |
| 4 | Nothing says when to remove the workaround | medium | defer | Filing upstream reaches outside the repo, so the group decides. Logged in `deferred-work.md`, along with the canary idea. The group decided not to report it upstream (2026-12-07). |
| 5 | The prototype stays changed after the axe call | low | patch | Correct: it lasts until the next full page load. The comment now says so, and that the app neither sets nor reads the properties (grep of `src`: none). |
| 6 | Main frame only | low | patch | The app has no iframes. The comment says so. |
| 7 | Implementation Notes don't list the files, tests or what was verified | low | patch | Added. |
| 8 | Can the crash hit other specs? | low | patch | Added: every spec gets the fix through the one helper, and the note explains why the other `aria-labelledby` pages didn't crash. |
| 9 | The test file's header promises more than the test checks | false | reject | The header covers the whole file. The second test checks the id attribute. |
| 10 | The regex could drift from axe's list | low | reject | It matches only the ARIA reflection properties (`ariaActionsElements` is one of them too). Deleting an extra one in the page's world is harmless. |
