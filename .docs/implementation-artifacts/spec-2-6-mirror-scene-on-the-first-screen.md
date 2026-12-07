---
title: 'Story 2.6, part 2: the mirror-selfie scene and stickers on the first screen'
type: 'feature'
created: '2026-12-06'
status: 'done'
route: 'dispatch'
baseline_commit: '8deac12c0f3585a1e212f0fdcc69ece5bae34c48'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Surface 01 (UX-DR3) is a text-only hero with an empty second column. Story 2.6's last acceptance criterion (moved from Epic 8 in spec 2.3, #175) asks for the mirror-selfie scene, built with Story 2.3's `Scene` primitive (UX-DR6, UX-DR7), with stickers (UX-DR9) as the 2026-11-11 mockup draws them. This is part 2 of Story 2.6. It is independent of the month loop and stacked on part 1's branch, because part 1 added the stickers slot to `Scene`.

**Approach:** Put `<Scene art="selfie">` in the hero's second column with the mockup's alt text and no marker. Extend `SceneSticker` with an optional icon, and render a sticker without `href` as plain text instead of a link. Give the shared sticker style the DESIGN look: a 28 px round icon, a slight rotation, the stuck shadow, and straightening on hover.

**Decisions (SE, 2026-12-06):**
- The stickers on 01 are the mockup's three teasers «Første jobb», «Konsert lørdag?» and «Kredittkort fra 18», with the job, message and card icons, and they are plain text, not links: a logged-out player has no areas to open. A dated note in Story 2.6 in `epics.md` says «the hub's stickers» means the hub's sticker look.
- Screen readers read the teasers as a short list after the scene image; only the icons are hidden.

## Boundaries & Constraints

**Always:**
- Colours come only from `tokens.css`. Stickers sit outside `role="img"`.
- At 320 px there is no horizontal scroll. Axe finds nothing serious or critical.
- Motion is off under `prefers-reduced-motion`.
- The hub's link stickers keep working unchanged.

**Never:**
- No backend or engine change.
- No room layers (Epic 8).
- No marker on 01.
- No new tokens.
- No change to the hero text or buttons.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Logged out, ≥ 860 px | `/` | Hero text left, scene right, stickers bottom-right of the scene | N/A |
| Logged out, 320 px | `/` | One column: text and buttons first, then the scene; no horizontal scroll | N/A |
| Logged in | `/` | `EntryCheck` sends the player to `/hjem` as before | N/A |
| Sticker without `href` | `{text, icon}` | Rendered as text, not a link, with the icon hidden from screen readers | N/A |
| Sticker with `href` | `{href, text}` | A link, as in part 1 | N/A |

</frozen-after-approval>

## Code Map

- `frontend/src/app/(start)/page.tsx` -- surface 01. Add the `Scene` as the hero's second child. Update the header comment, which still says «Epic 8».
- `frontend/src/app/(start)/page.module.css` -- `.hero` already has two columns from 860 px. Drop the «waits for the scene» comment.
- `frontend/src/shared/ui/Scene/Scene.tsx` -- `SceneSticker = {href, text}` (part 1). It renders `<ul data-testid="scene-stickers">` with `Link`s. Make `href` optional and add `icon?: {name: IconName; tone: "job" | "msg" | "card"}` or similar. A sticker without `href` renders as a `<span>`. `marker=""` already hides the marker.
- `frontend/src/shared/ui/Scene/Scene.module.css:81-106` -- `.stickers` and `.sticker`. Add the icon circle (28 px, white glyph), `rotate` (−3°, 2°, −2° by position, as in the mockup's `--r`), `box-shadow: var(--elevation-stuck)`, and hover straightening. The transition goes under `prefers-reduced-motion: no-preference` only.
- `frontend/src/shared/ui/Icon/Icon.tsx` -- `PATHS` has `job` but not `msg` or `card`. Add both from the mockup symbols `i-msg` and `i-card` (mockup `index.html:539,543`).
- Mockup `.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/mockups/index.html`:
  - `633-647`: `V.landing`;
  - `122-126`: `.stk`;
  - icon backgrounds: job is `--in` (#1E8A6E = `--color-money-in`), msg is `--color-cobalt`, card is `--color-ink`.
- `frontend/src/shared/ui/Scene/Scene.test.tsx` -- the sticker tests from part 1. Extend them.
- `frontend/e2e/first-screen.spec.ts` -- the 01 checks at every width in `WIDTHS`, with axe, scroll and the CSP. Extend them.
- Reuse; do not change: `art.tsx` (`SelfieArt`), `useMarkerFit`, `lookStyle` (01 uses the default `look-1`), and `Hub.tsx`.

## Tasks & Acceptance

**Execution:**
- [x] `frontend/src/shared/ui/Icon/Icon.tsx` (+ test) -- add `msg` and `card` -- the 01 stickers need them.
- [x] `frontend/src/shared/ui/Scene/Scene.tsx`, `Scene.module.css` -- optional `href` and `icon` on stickers, and the DESIGN sticker look -- one sticker component for the hub and for 01 (UX-DR9).
- [x] `frontend/src/shared/ui/Scene/Scene.test.tsx` -- test a text sticker (no link, the icon `aria-hidden`), a link sticker with an icon, and that the stickers stay outside `role="img"`.
- [x] `frontend/src/app/(start)/page.tsx`, `page.module.css` -- the scene and stickers in the hero.
- [x] `frontend/e2e/first-screen.spec.ts` -- the scene image is named by its alt and the stickers are visible, at every width, while the existing scroll, axe and CSP checks stay.
- [x] `.docs/planning-artifacts/epics.md`, `.docs/implementation-artifacts/deferred-work.md` -- the dated note on the 01 stickers, and mark the part 2 entry resolved.

**Acceptance Criteria:**
- Given a logged-out visitor on `/`, when the page shows, then the mirror-selfie scene is in the hero with the mockup's stickers and no marker.
- Given 320 px, 768 px and 1280 px, when 01 renders, then there is no horizontal scroll and axe finds nothing serious or critical.
- Given the hub with link stickers, when it renders, then they are still links named by their text.

## Implementation Notes

- The icon's circle colour is named by its token, not its area: `icon: {name, tone}` with `tone: "money-in" | "cobalt" | "ink"` (the Code Map's «or similar»), since the hub mockup gives `cal` the ink circle and an area-named tone would not fit it.
- The rotation is set per list position (`li:nth-child(3n+1|3n+2|3n)` → −3°, 2°, −2°) through `--sticker-tilt`, with the `rotate` and `translate` properties, so the hub's link stickers get the same look.
- `WIDTHS` is 320, 390, 900 and 1280, so `first-screen.spec.ts` adds one 768 px test (scene, scroll, axe) for the acceptance criterion's middle width. The reduced-motion test also checks that a sticker has no transition.

## Spec Change Log

## Review Triage Log

Pass 1 (2026-12-06): Blind Hunter (BH), Edge Case Hunter (EC), Verification Gap (VG). VG found no gaps.

| # | Layer | Finding | Verdict | Evidence | Route |
|---|-------|---------|---------|----------|-------|
| 1 | VG, EC, BH | Under reduced motion a sticker still straightens and lifts on hover; the e2e comment says it doesn't, and its transition check can't fail (`global.css` already forces `transition: none !important`) | medium | EXPERIENCE says «stickers straighten on hover. All motion is off under reduced motion»; `EventOption.module.css` resets `:hover` under reduce, `Scene.module.css` doesn't | patch |
| 2 | EC | The `<ul>` has `list-style: none` and no `role="list"`, so VoiceOver in Safari reads the teasers as loose text | medium | Known WebKit heuristic; the human's decision is «read as a short list»; no list in `src` sets the role | patch |
| 3 | BH | DESIGN «Scene» and EXPERIENCE's Scene row still say stickers are links; only `epics.md` got the note | medium | DESIGN.md:301, EXPERIENCE.md:131; the build rules say to update the source in the same branch | patch |
| 4 | BH | `epic-2-context.md` still lists part 2 as remaining, and its sticker and 01 bullets miss the decision | low | Lines 54, 55, 63 of the recompiled file | patch |
| 5 | EC, BH | `key={sticker.href ?? sticker.text}` collides when two text stickers share a label | low | Direct fix: index in the key | patch |
| 6 | EC | `href: ""` renders a link to the current page | low | `sticker.href === undefined` check; direct fix: truthiness | patch |
| 7 | BH | The e2e box check misses the list's top edge | low | `expectSceneWithTeasers` checks left, right, bottom only | patch |
| 8 | BH | `.withIcon { padding-left: 8px }` where `--space-2` (8px) exists | low | tokens.css:184 | patch |
| 9 | BH | Rotated pills could be clipped by `overflow: hidden` | false | A 3° tilt moves a ~170×40 pill's corners about 1px sideways and 4.5px up or down, inside the 10px right and 12px bottom margins; the 320 px and 1280 px screenshots show no clipping | rejected |
| 10 | BH | Plain-text teasers straighten on hover like a control | low | Matches the mockup (`.stk:hover` on the landing's spans) and DESIGN «Sticker», but DESIGN «Full pills» calls pills controls you press; the human kept the hover as the mockup draws it (SE, 2026-12-06), and the DESIGN/EXPERIENCE sentence from row 3 says so | rejected |
| 11 | EC, BH | A keyboard-focused link sticker doesn't straighten; on touch the hover state sticks | low | Keyboard users get the global coral focus ring; the hub passes no stickers yet and 01's are not focusable; DESIGN specifies hover only | rejected |
| 12 | BH | No test asserts the rotation, the shadow or the icon colours | low | Cosmetic; the fix adds tests for visual details nobody meets as a defect | rejected |
| 13 | BH | The teaser list has no screen-reader label | low | The fix adds new player-facing copy beyond the human's decision («read as a short list after the scene image»); EXPERIENCE's «every picture also exists as text» is met by the list itself | rejected |
| 14 | BH | Tone deviation logged in Implementation Notes, not the change log | low | The fix edits this spec | rejected |
| 15 | BH | The Code Map cites line numbers | low | The fix edits this spec | rejected |
| 16 | BH | The epics note sits inside the AC's Then clause | false | Same convention as the hub criterion two paragraphs up (line 1085) | rejected |

Pass 2 (2026-12-07, `bmad-review` on PR #262 alone, by the human's request: Adversarial (AD), Edge-Case Hunter (EC), Verification Gap (VG)). The human (SN) chose to fix every finding, which reopens rows 11 and 12. Row 10's decision stands: the teasers still straighten under a mouse, as the mockup draws them. Session log: `.logs/sarahnaess/961-2026-12-07-10-43-46-review-story-2-6.md`; the findings are also in #264.

| # | Layer | Finding | Verdict | Evidence | Route |
|---|-------|---------|---------|----------|-------|
| 17 | AD | #262 conflicted with main after #258 was merged | high | `epic-2-context.md` only; the branch's post-part-1 version is kept and 2.8 is added as done | patch (merge `e3c90a8`) |
| 18 | AD, EC | On touch the hover sticks after a tap on a teaser, with no action (reopens row 11) | low | `:hover` applies on tap in Chrome on Android; the hover now sits in `@media (hover: hover)`, so mouse users keep row 10's straightening | patch |
| 19 | AD, EC | A link sticker doesn't straighten on keyboard focus (reopens row 11) | low | The hub has no stickers yet, but the look is shared; `.sticker:focus-visible` under no-preference; DESIGN «Sticker» updated | patch |
| 20 | VG | No test asserts straightening with motion on or the 2° and −2° tilts (reopens row 12) | low | `first-screen.spec.ts` only checked hover under reduce; the new test fails when the hover rule is overridden | patch |
| 21 | AD, EC | A long sticker label runs flush to the scene's left edge, 1px past it once tilted | low | Measured at 320px with no limit: sticker x 15.0 against scene x 16. It wraps rather than being cut off. Now `max-width: calc(100cqi - 20px)`, `overflow-wrap: anywhere` and 4px block padding; e2e swaps in a long label and needs 8px clear | patch |
| 22 | EC | A link sticker with blank text has no accessible name, since the icon is `aria-hidden` | low | Blank stickers are now left out; two Vitest cases fail without the filter | patch |
| 23 | AD | The PR said the hub gets the look; `Hub.tsx` passes no stickers | low | True of the shared CSS only; the PR text now says the hub gets it with its first sticker | patch (PR text) |
| 24 | AD | DESIGN «Scene» listed `#sc-selfie` for hub and event only | low | Now names the first screen | patch |
| 25 | AD | `Scene.tsx`'s header described 01's teasers in the shared primitive | low | AD-19; the reason now lives in `page.tsx` only, and Scene describes the link and text variants | patch |
| 26 | AD | The PR's review box is empty, and its base line is stale | low | Base line updated; the review box is for a group member to fill in | patch (PR text) |

## Verification

**Commands:**
- `cd frontend; npm run lint; npm run typecheck; npm run format:check; npm test` -- expected: all clean and green.
- `cd frontend; npx playwright test e2e/first-screen.spec.ts` -- expected: green in Chromium and WebKit; Firefox as CI decides (#256).

**Manual checks:**
- Look at `/` at 320 px and 1280 px against the mockup's `#landing`.
