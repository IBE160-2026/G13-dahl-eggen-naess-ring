---
title: 'gh-259: focus stays on the page when «Prøv igjen» goes away'
type: 'bugfix'
created: '2026-12-06'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Story 2.8 added «Prøv igjen» in two places: the offline bar (`OfflineBar`) and a gate's chrome line (`ChromeLine`). When the button the player has focused is removed and the gate doesn't change, focus falls to `<body>`. Two cases do this: the bar's retry succeeds on the same gate, or a second `internal_error` swaps the chrome line's button for the transport line. `FocusManager` moves focus only when the gate changes. A keyboard or screen-reader user then loses their place. EXPERIENCE (Accessibility → Focus moves) says "Nothing re-renders the control that has focus without restoring it", and that when a control's opener is gone, focus goes to "the nearest stable heading" (UX-DR41, UX-DR22; issue #259, from the code review of PR #255).

**Approach:** When a «Prøv igjen» button is removed while it has focus, and focus has fallen to `<body>`, move focus to the page's `h1`. Both buttons share one helper in `shared/gates/`, next to `FocusManager`. When the gate does change, `FocusManager` still moves focus to the new `h1` as before.

</frozen-after-approval>

## Implementation Notes

- **`frontend/src/shared/gates/focusFallback.ts` (new):** a ref callback that returns a cleanup (React 19). React runs a removed host node's ref cleanup before it takes the node out of the document, so the cleanup can still see `document.activeElement === node`. The move to the `h1` waits for a microtask, until the node is gone, and runs only if focus fell to `<body>`. When the gate changes in the same commit, `FocusManager` has usually focused the new `h1` already. Store updates come through `useSyncExternalStore`, which is synchronous, so the passive effects flush at the end of the commit, and the microtask then leaves focus where it is. Either way focus ends on the new `h1` (`focusFallback.test.tsx`). The `h1` gets `tabindex="-1"` if it lacks one, as `FocusManager` does.
- **`ChromeLine.tsx` and `OfflineBar.tsx`:** «Prøv igjen» takes `ref={focusFallback}`. Nothing else changes, and no new props.
- **The page's first `h1`:** every route has one `h1` (the gate's, or «Hjem» in the offline branch), so there's no need to scope it to a container. The bar sits outside `FocusManager`'s container.
- **Tests:**
  - `OfflineBar.test.tsx`: a focused button that goes away hands focus to the `h1`; one without focus leaves focus where it was.
  - `ChromeLine.test.tsx`: the button swapped for the transport line hands focus to the `h1`.
  - `e2e/connection.spec.ts`: in the offline test, «Prøv igjen» has focus when the network returns, and the gate's `h1` is focused afterwards.
  - Both unit tests fail without the ref.
- **Lint:** «#259» in a test title trips `lifemode/no-colour-literals` (read as a hex colour), so the titles say «issue 259».
- **Verified:** `lint`, `typecheck` and `format:check` pass, Vitest gives 381 passed, and `connection.spec.ts` passes 9/9 in Chromium, Firefox and WebKit against a freshly built compose stack.
- **After review:**
  - EXPERIENCE's Focus moves table has a row for this case. The intent paraphrased the sheet row ("whose opener is gone"); the frozen block is left as written.
  - The header comments of `focusFallback.ts`, `ChromeLine.tsx` and `OfflineBar.tsx` now name the behaviour, and the React version it was checked on.
  - New `focusFallback.test.tsx` covers a gate change in the same commit, together with `FocusManager`, and an `h1` that keeps its own `tabindex`.
  - Vitest now gives 383 passed.

## Review Triage Log

Review 1 (2026-12-06; blind-hunter):

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | Focus to the `h1` can cut off «Du er på nett igjen.» or the transport notice | low | reject | The region is polite, so screen readers queue it after the heading, and the text stays in the region. Without the fix focus is lost entirely. Merging the two the way `FocusManager` does would couple a UI primitive to the game client's announcements. |
| 2 | The chrome line or the chosen option is "nearer" than the `h1` | false | reject | The intent names the `h1`. The chosen option's "stays on the option" row covers saving, not a retry button that goes away. |
| 3 | The spec stretches the sheet row of EXPERIENCE | low | patch | Correct: the table had no row for this. Added one to EXPERIENCE (the source), in the same branch. |
| 4 | The spine says one focus manager | false | reject | Spine AD-17 (line 293) says the focus manager moves focus on a gate change. Forms move focus themselves too (`LogInForm`, `SignUpForm`). EXPERIENCE's Focus moves table is the source for other moves, and it now has the row. |
| 5 | `querySelector("h1")` searches the whole document | low | reject | Every route has one `h1` today. The desktop pane routes, which EXPERIENCE gives an `h1` of their own, aren't built yet; the story that builds them owns the change. |
| 6 | Relies on React's ref-cleanup order | low | patch | The order has been checked in jsdom and in the three browsers (the e2e offline test). The header now names React 19.3. No Suspense or `<Activity>` wraps these buttons. |
| 7 | The note on timing is wrong for synchronous updates | low | patch | Correct: store updates are synchronous, so `FocusManager` runs first. Note fixed, and covered by `focusFallback.test.tsx`. |
| 8 | The helper belongs in `shared/ui/` | false | reject | The spine puts focus management in `shared/gates/` (line 43: "the gate function and focus manager"). |
| 9 | Branches not tested | low | patch | Added a test for a gate change in the same commit and for an `h1` with its own `tabindex`. "Removed without focus" is in `OfflineBar.test.tsx`. |
| 10 | The e2e test doesn't press «Prøv igjen» | low | reject | The helper doesn't care why the button goes; unit tests cover both buttons. Pressing it in e2e needs a GET failing in transport while the browser is online. |
| 11 | Files untracked, status `in-progress` | false | reject | These are workflow state: committed and set to `done` at the end of the build. |
| 12 | Component headers don't mention it | low | patch | Added to `ChromeLine.tsx` and `OfflineBar.tsx`. |
