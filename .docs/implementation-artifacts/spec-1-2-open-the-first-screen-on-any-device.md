---
title: 'Story 1.2: Open the first screen on any device'
type: 'feature'
created: '2026-12-01'
status: 'done'
route: 'dispatch'
baseline_commit: 'd4c3ea698176e97b2dc24b44243e27d1aadcb5d3'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/DESIGN.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The frontend is a placeholder page. A new player needs a first screen that opens fast and looks right from 320 px to desktop, and every later screen story needs the shell, the generated tokens, the shared primitives and the frontend CI gates (lint, tests, Playwright with axe against compose) to build on.

**Approach:** Build surface 01 at `/` from the mockup (`mockups/index.html`, `V.landing`), on a Next.js 16.4 App Router shell with `tokens.css` generated from DESIGN.md's frontmatter, local fonts, a static CSP, the shared primitives in `src/shared/ui/`, Norwegian error pages, and a CI that runs ESLint (zones, fetch bans, colour ban, with a self-test), Prettier, stylelint, `tsc`, Vitest and Playwright + axe in three browsers against the compose stack.

Cites: NFR-3; AD-17, AD-18, AD-19, AD-20, AD-21; UX-DR1, UX-DR2, UX-DR3, UX-DR4, UX-DR5, UX-DR11, UX-DR12, UX-DR32, UX-DR42, UX-DR43. No FR. Slice: `shared`.

## Boundaries & Constraints

**Always:**
- Pins: Node 24 (`engines.node: "24.x"`), Next.js 16.4.x (≥ 16.4.5, keep 16.4.6), React 19, TypeScript 5.9.x `strict`, ESLint 9.x with `eslint-config-next`, Playwright 1.65.x; Vitest, Testing Library, jsdom, `@axe-core/playwright`, Prettier, stylelint, `eslint-plugin-import`, `eslint-import-resolver-typescript` and `yaml` at their latest versions, pinned in `package-lock.json`. CSS Modules only, one `.module.css` per component; no component library, no Tailwind, no i18n library, no `NEXT_PUBLIC_*`.
- Surface 01 copy, verbatim from the mockup: wordmark «LifeMode» with the logo icon, h1 «Gjør de dyre feilene her.», lead «Lev fra 15 til 20, én måned om gangen. Alt koster tid eller penger, og du ser alltid hvorfor.», primary link-button «Lag bruker» → `/ny-bruker`, secondary «Logg inn» → `/logg-inn`. The h1 uses `{typography.display}`, clamped down on narrow screens as in the mockup. No tabs or rail on 01. Title «Velkommen · LifeMode» via the root layout's template `%s · LifeMode`.
- `tokens.css` mapping (AD-19, exact): `colors.x` → `--color-x`, except `scene-*` → `--sc-*` only; `rounded.x` → `--radius-x`; `spacing.x` → `--space-x`; each typography token → `--font-<name>-{family,size,weight,line-height,letter-spacing}` (only the keys present), the family as `var(--font-bricolage)` or `var(--font-kalam)`; an unknown family or a non-scalar value fails the script; `components` are not emitted. Output is deterministic and Prettier-clean.
- Colour ban: outside `tokens.css`, stylelint refuses hex, named colours and the colour functions (`rgb`, `rgba`, `hsl`, `hsla`, `hwb`, `lab`, `lch`, `oklab`, `oklch`, `color`); `color-mix()` on token variables is allowed for shadows and the scrim. ESLint fails on colour literals (hex, colour functions, and named colours in `fill`, `stroke`, `color` and `style` values) in `.tsx` and `.svg` under `src/`.
- ESLint zones (AD-21): one `import/no-restricted-paths` zone per folder in `src/features/` (no feature → feature), plus `shared` → `features`, `shared` → `app`, `features` → `app`, resolved with the TypeScript resolver so `@/` imports are caught; `fetch`, `XMLHttpRequest`, `EventSource`, `window.fetch`, `globalThis.fetch` and `self.fetch` banned outside `src/shared/api/`. The lint self-test plants one violation of each kind, an `@/` import included, in a temporary copy of `src/` and fails unless ESLint (or stylelint, for CSS) reports each.
- CSP from `next.config.ts` on every page (not on `/api`): `default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'`, plus `'unsafe-eval'` in `script-src` only under `next dev`. Bricolage Grotesque (400–800) and Kalam (700) are woff2 files in `src/shared/fonts/` with their OFL licence, loaded with `next/font/local` as `--font-bricolage` and `--font-kalam` on `<html>`.
- Primitives follow DESIGN: the focus ring is a 3px ink outline 2px out with a 6px coral halo, never removed (inputs: no halo); the three elevation levels and the shadows as `color-mix()` on tokens, never zero offset; buttons and tabs `{rounded.full}` with a 2px ink border; the sheet is a native `<dialog>` (focus in and back, Esc and scrim click close, one level deep); the locked control uses `aria-disabled="true"` and `aria-describedby`, stays focusable and is never `disabled`; one polite live region mounted by the root layout, written only through `announce()`, and no other element carries `aria-live`, `role="status"` or `role="alert"`. Targets ≥ 24×24 (44×44 for options, round buttons and tabs), no hover-only function, no timers, all motion off under `prefers-reduced-motion`.
- The responsive shell (UX-DR3) is built as a shared component: below 768 px a bottom tab bar, 768–1099 a 220 px rail, ≥ 1100 the rail plus a 400 px right pane, by CSS only; it renders no tab bar or rail when given no tabs, and tab labels come from EXPERIENCE's word table (Hjem, Plan, Mobil, Jobb, Penger).

**Never:**
- No API calls, no `src/shared/api/` client, no generated API types and no `GET /api/game` entry check: there is no `/api/game` yet; the story that adds it brings the client. No `/ny-bruker`, `/logg-inn` or `/hjem` pages (1.3, 1.4). No backend changes. No Vercel config (1.9).

**Decisions (2026-12-01):**
- Error pages link «Til forsiden» → `/`, not `/hjem` as AD-17 says: `/hjem` does not exist until 1.4, and `/` will forward a logged-in player to `/hjem` once the entry check lands. Spine AD-17 updated in this PR.
- Error copy: `not-found.tsx` «Fant ikke siden · LifeMode», h1 «Denne siden finnes ikke.»; `error.tsx` and `global-error.tsx` h1 «Noe gikk galt.», «Prøv igjen» (calls `reset`) and «Til forsiden».
- Spec kept whole above the token guideline, because epics.md defines 1.2 as one scaffold story (user, 2026-12-01).
- Money figure and bar are not built here (user, 2026-12-01): the first story that shows money builds them, as epics.md maps the money chip (UX-DR10) to 3.1. Spine AD-19 and SOLUTION-DESIGN §9.1 change "built in the first frontend story" for these two to "built by the first story that uses them", in this PR.
- Next.js's own route announcer (`#__next-route-announcer__`, assertive, in a shadow root) is allowed beside our one polite region (user, 2026-12-01): it announces client-side page changes and can't be turned off without hiding them. The e2e test requires exactly one polite region of ours; spine AD-19 names the exception.
- Surface 01 is a text-only hero (user, 2026-12-01): wordmark, h1, lead, buttons. The mirror-selfie scene and its stickers join 01 with the shared scene primitive (Epic 8), because the mockup SVG holds colours that are not DESIGN tokens.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| First screen | `GET /` via Caddy, any width 320/390/900/1280 | 200; surface 01; title «Velkommen · LifeMode»; `lang="nb"`; no horizontal scroll | N/A |
| Off-origin | page load of `/` | zero requests to any other origin; fonts served from self | Playwright fails the test |
| CSP | any page response | `Content-Security-Policy` header as above | N/A |
| Unknown page | `GET /finnes-ikke` | 404, Norwegian not-found page, link to `/` | N/A |
| Render error | a component throws | `error.tsx` with «Prøv igjen» and «Til forsiden»; nothing sent to a third party | N/A |
| Stale tokens | DESIGN.md frontmatter changed, `tokens.css` not regenerated | `npm run tokens:check` fails | N/A |
| Colour outside tokens | hex in a `.module.css`, `.tsx` or `.svg` | stylelint / ESLint fails | N/A |
| Locked control | click or Enter on it | no action fires; focus stays; reason read via `aria-describedby` | N/A |
| Sheet | open, then Esc or scrim click | closes; focus returns to the opener, or to the nearest heading if the opener is gone | N/A |
| Announce | `announce("…")` twice with the same text | the region's text updates both times; still one region | N/A |
| Reduced motion | `prefers-reduced-motion: reduce` | no animations or transitions | N/A |

</frozen-after-approval>

## Code Map

- `frontend/package.json`, `package-lock.json` -- add scripts `lint`, `format:check`, `stylelint`, `typecheck`, `test`, `tokens`, `tokens:check`, `e2e`; add the dev deps above. Keep the runtime pins.
- `frontend/next.config.ts` -- keep `output: 'standalone'`, `poweredByHeader: false`; add `headers()` with the CSP for `/((?!api(?:/|$)).*)`; no rewrites or redirects.
- `frontend/src/app/layout.tsx` -- replace: fonts, `tokens.css` and global CSS imports, title template, `<LiveRegion />`. `frontend/src/app/page.tsx` -- replace with surface 01.
- `frontend/tsconfig.json` -- keep `@/*` → `./src/*`.
- `frontend/Dockerfile`, `.dockerignore` -- the build copies only `src/`, `public/`, config files; nothing new needed unless a new root config file is read by `next build` (add it to both if so).
- `.github/workflows/ci.yml` -- add a `frontend` job; extend `compose-smoke` (it already starts the stack with `--wait`) with Playwright. Its curl `grep -q 'Appen er under bygging'` must change to the new h1.
- `infra/Caddyfile` -- unchanged: non-`/api` paths already go to the frontend.
- Mockup source for 01, buttons, sheet: `.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/mockups/index.html` (`V.landing` line 633, `.hero` CSS lines 450–456, `dialog.sheet` lines 480–491, `.btn` rules, `i-logo` symbol line 545). Use its structure, never its variable names (`--in`, `--hair`, `--s5`): map to the generated tokens.
- Spine AD-17 (error-page link) and AD-19 Components bullet (line ~314), SOLUTION-DESIGN line ~213 (money figures, bars) -- update per the Decisions.

## Tasks & Acceptance

**Execution:**
- [x] `frontend/scripts/tokens.mjs` -- read DESIGN.md frontmatter with `yaml`, write `src/shared/styles/tokens.css` with the mapping; `--check` regenerates in memory and exits non-zero with a hint if the file differs. `frontend/scripts/tokens.test.mjs` (Vitest) -- mapping on a small fixture: `scene-*` gets only `--sc-*`, missing typography keys skipped, unknown family fails.
- [x] `frontend/src/shared/styles/tokens.css` -- generated, committed. `frontend/src/shared/styles/global.css` -- reset, body on `--color-canvas`, focus ring, elevation custom properties via `color-mix()`, reduced-motion rule, the 11 px label rule under 360 px.
- [x] `frontend/src/shared/fonts/` -- Bricolage Grotesque variable (wght 400–800) and Kalam 700 woff2 (latin + latin-ext), copied once from the Fontsource npm packages, plus `OFL.txt`; `fonts.ts` exports the `next/font/local` objects.
- [x] `frontend/src/shared/ui/` -- `Button/` (primary, secondary, cta, ghost; renders `<a>` via `next/link` or `<button>`), `LockedButton/`, `Sheet/` (`<dialog>`), `LiveRegion/` + `announce.ts`, `AppShell/` (tab bar / rail / pane by CSS, `tabs` prop), `Icon/` (logo, arrow from the mockup's symbols, `currentColor`); each with its `.module.css` and a Vitest test for its logic.
- [x] `frontend/src/app/{layout,page,not-found,error,global-error}.tsx` + `page.module.css` -- surface 01 and the error pages per the Decisions; hero one column, two columns from 860 px as in the mockup; a Vitest test renders `error.tsx` and `not-found.tsx` and checks the text and the link.
- [x] `frontend/eslint.config.mjs`, `frontend/eslint/colour-rule.mjs` -- flat config: `eslint-config-next`, the zones built from `fs.readdirSync('src/features')` (missing folder = no slices), `no-restricted-globals`/`no-restricted-properties` for the fetch bans with an override for `src/shared/api/**`, a local rule and `.svg` processor for colour literals.
- [x] `frontend/.stylelintrc.json`, `.prettierrc.json`, `.prettierignore` -- stylelint standard config + the colour ban, `tokens.css` exempt; Prettier ignores `.next`, generated files, lockfile.
- [x] `frontend/vitest.config.mts`, `frontend/src/shared/test/setup.ts` -- jsdom, Testing Library, `@/` alias.
- [x] `frontend/lint-selftest/selftest.test.mjs` -- copy `src/` to a temp dir, add slices `a` and `b`, plant each violation (feature → feature, relative and `@/`; shared → features; shared → app; features → app; each of the six fetch forms outside `shared/api`; hex in `.tsx`, `.svg` and `.module.css`), assert a clean baseline and that each planted file gets its expected rule id.
- [x] `frontend/playwright.config.ts`, `frontend/e2e/first-screen.spec.ts`, `frontend/e2e/manual-checks.md` -- projects chromium, webkit, firefox; `baseURL` from `E2E_BASE_URL` (default `http://localhost:8080`); per width: content, title, links, no horizontal scroll; axe with `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa`, failing on `serious` or `critical`; a request listener that fails on any other origin; CSP header present; `/finnes-ikke` 404 page.
- [x] `.github/workflows/ci.yml` -- `frontend` job (Node 24, `npm ci`, then one named step each: ESLint, lint self-test, Prettier, stylelint, `tsc --noEmit`, `tokens:check`, Vitest); in `compose-smoke`, after the curls: `npm ci`, `npx playwright install --with-deps`, `npm run e2e`, upload the report on failure.
- [x] `README.md`, spine AD-17 and AD-19, `SOLUTION-DESIGN.md` -- a short «Frontend» paragraph (scripts, `tokens` after DESIGN.md changes, e2e needs the stack running); the error-page link and the money figure/bar decisions, each with its reason.

**Acceptance Criteria:**
- Given the compose stack is running, when Playwright runs `npm run e2e`, then every row of the matrix that touches a page passes in Chromium, WebKit and Firefox, and axe finds no `serious` or `critical` issue on `/`.
- Given a PR, when CI runs, then ESLint, the lint self-test, Prettier, stylelint, `tsc --noEmit`, `tokens:check`, Vitest and Playwright each run as a named step and the run fails if any fails.
- Given `docker compose up --build` on a clean checkout with no `.env`, when `/` is opened, then surface 01 renders with both fonts from the same origin.

### Review Findings

Code review of PR #173 (2026-12-01, Myggsaa): four layers (blind, edge case, verification gap, acceptance audit).

- [x] [Review][Patch] Windows checkout (`core.autocrlf=true`) gets CRLF, so `tokens:check`, `tokens.test.mjs` and `format:check` fail locally although nothing is stale — add `frontend/** text=auto eol=lf` to `.gitattributes` [.gitattributes:1]
- [x] [Review][Patch] `deferred-work.md` gains "set Story 1.1 to `done`", but this PR already sets it (`abe0154`, closes #172) — remove the entry [.docs/implementation-artifacts/deferred-work.md:6]
- [x] [Review][Patch] the `tokens:check` CLI test passes even if `main()` never runs (the E19 bug) — assert «is up to date.» on stdout and add a CLI run against a stale file that exits 1 [frontend/scripts/tokens.test.mjs:1]
- [x] [Review][Patch] `global-error.tsx`'s `<LiveRegion />` (V7) and `error.tsx`'s `<title>` (B6) can be deleted with every test green — assert one polite region and `document.title` in `error-pages.test.tsx` [frontend/src/app/error-pages.test.tsx:1]
- [x] [Review][Patch] AppShell shows the ≥ 1100 px pane only when given content, but DESIGN.md L242 still says rail + centre + pane; CLAUDE.md wants the UX source updated in the same PR — add the rule to DESIGN.md [.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/DESIGN.md:242]
- [x] [Review][Patch] `tokens.css` is in `.prettierignore`, so "Prettier-clean" (Always) is never checked; the file is clean today — remove it from the ignore list [frontend/.prettierignore:10]
- [x] [Review][Patch] `tokens:check` always says "DESIGN.md changed", also for a hand edit or line endings — say the file differs from what DESIGN.md generates [frontend/scripts/tokens.mjs:135]
- [x] [Review][Patch] Kalam is preloaded on every page although surface 01 doesn't use it (NFR-10) — `preload: false` on `kalam` [frontend/src/shared/fonts/fonts.ts:19]
- [x] [Review][Patch] the lint self-test makes a `"dir"` symlink, which needs Developer Mode or admin on Windows (EPERM) — use `"junction"` on `win32` [frontend/lint-selftest/selftest.test.mjs:179]
- [x] [Review][Patch] the colour rule strips `url(#id)` but not `url('#id')` or `url("#id")`, so a quoted fragment with a hex-like id (`#fade`) fails lint — allow optional quotes in the regex [frontend/eslint/colour-rule.mjs:58]
- [x] [Review][Patch] `css in FAMILIES` accepts inherited keys (`constructor`), writing function source into `tokens.css` — use `Object.hasOwn` [frontend/scripts/tokens.mjs:82]
- [x] [Review][Defer] the focus halo over `LockedButton` and `cta` box-shadows (B2) has no browser test, because no page renders either yet [frontend/src/shared/styles/global.css] — deferred: add the Playwright focus-ring check in the first story that puts one on a page, beside the sheet focus check (#171)
- [x] [Review][Defer] no story owns adding the mirror-selfie scene to surface 01; epics.md maps the scene (UX-DR7) to 2.3 and 8.1, neither names 01 [frontend/src/app/(start)/page.tsx] — deferred: add it to the story that builds the shared scene primitive (2.3) in epics.md

Rejected:
- low — AC1 «Render error» runs only in jsdom: already rejected as B8; a browser check needs a throwing test route (new surface).
- false — Playwright `retries: 1` in CI: a test that fails both attempts fails the run, and a flaky pass is reported as flaky; AC2 does not forbid retries.
- false — Kalam fetch not asserted: `document.fonts.load` must resolve a face, and the off-origin listener fails any font from elsewhere.
- low — `GAME_TABS` lists unbuilt routes: no page uses it; the story that adds tabs passes only built areas.
- false — spec `done` vs sprint `review`: the build marks the spec done and the sprint entry stays `review` until merge, by design.
- false — cited IDs vs NFRs named in code comments: comments naming an NFR are not the story's citations; B10 already settled this.
- low — Verification section and README (`lint:selftest`, `--with-deps`, `--build`): the spec part edits this spec; `--with-deps` is only needed on bare Linux, and the README command already has `--build`.
- low — no mobile device projects in Playwright: widths are covered, touch rows are in `manual-checks.md`; new projects add CI time.
- low — responsive shell breakpoints have no browser test: no page renders tabs yet; the first story with tabs tests them.
- low — latin-ext files preloaded: one `localFont` object can't preload per file; the fix is a restructure.
- low — no favicon: a blank tab icon and a 404 per load; adding an icon is new work, not a correction.
- low — Dockerfile copies colocated tests and the Code Map names a missing `.dockerignore`: `next build` passes in CI with them; the note is spec text.
- low — Implementation Note overstates the lock icon: spec text only.
- false — Sheet `open` prop desync after a native close: `onClose` fires on every close and the controlled parent sets `open` false (B16).
- low — sheet B refused when A closes in the same update: no page opens sheets; one level deep is enforced loudly.
- low — focus return to a disabled opener: no page has one; fix adds a branch.
- low — `next.config.test.ts` uses default `pathToRegexp` options: maybe-false; would only be low.

## Implementation Notes

- Surface 01 lives at `src/app/(start)/page.tsx`, not `src/app/page.tsx`: Next applies the root layout's `title.template` only to child segments, so a page beside `layout.tsx` got the bare «Velkommen». The route group keeps the URL `/` and gives «Velkommen · LifeMode».
- Fonts: each family is two woff2 files (latin, latin-ext). `next/font/local` emits no `unicode-range`, so latin is listed last; the browser tries the last face first and falls back to latin-ext per glyph (checked in Chromium, WebKit and Firefox: WebKit and Firefox fetch latin-ext only when a latin-ext glyph appears). All four files are preloaded from the same origin.
- `AppShell` renders the right pane (≥ 1100 px) only when given `pane` content, so a game screen without a pane gets rail + centre instead of an empty 400 px column. It takes `current` for the marked tab (no `usePathname`, so it stays a server component).
- `Icon` holds logo and arrow plus the five tab icons, × and lock from the mockup's symbols, which the shell, sheet and locked control need.
- The error pages share `src/app/ErrorView.tsx` (+ its `.module.css`). `global-error.tsx` imports the fonts and global CSS itself, since it replaces the root layout.
- jsdom has no `HTMLDialogElement.showModal`, so `src/shared/test/setup.ts` stubs `showModal`, `close` and Esc for the Sheet's unit tests. No page opens a sheet yet, so AD-20's Playwright check of focus around sheets comes with the first screen that has one.
- `announce()` alternates a trailing no-break space so the same text twice still changes the region (no timer). A message sent before the region mounts is written when it mounts.
- `typecheck` runs `next typegen` first, so `tsc --noEmit` has `next-env.d.ts` and the CSS-module types in a clean CI checkout.
- The lint self-test runs as its own Vitest project (`npm run lint:selftest`), separate from `npm test`. It also plants a named colour and a colour function (TSX and CSS), and checks that `fetch` inside `src/shared/api/` is allowed.
- CI pins `actions/setup-node@v7` and `actions/upload-artifact@v7` (latest majors). The compose-smoke curl also checks the CSP header.
- Matrix audit (orchestrator, 2026-12-01): the «Stale tokens» row had no test; `scripts/tokens.mjs` now exports `isStale()` and `tokens.test.mjs` checks it plus a real `--check` run. Every other row has a passing test: page rows in Playwright (45 passed, three browsers), «Locked control», «Sheet», «Announce» and «Render error» in Vitest, «Colour outside tokens» in the lint self-test. The Sheet runs on a stubbed `<dialog>` in jsdom until a page opens one.

- Review patches (2026-12-01): all 17 patch rows in the Review Triage Log applied. Fixing the self-test exposed a real bug: the `.svg` processor emitted `export default [...]`, which `import/no-anonymous-default-export` flagged, so any `.svg` under `src/` would have failed lint; it now emits `export const svg = [...]`. WebKit on macOS skips links on plain Tab, so the keyboard e2e test falls back to Alt+Tab. Verified after patching: 41 unit, 23 self-test, ESLint, Prettier, stylelint, tsc, tokens:check, and Playwright 45/45 in three browsers against the rebuilt compose stack.

## Spec Change Log

## Review Triage Log

| # | Finding (review, 2026-12-01) | Verdict | Action |
|---|---|---|---|
| V1 | (verification-gap) `global-error.tsx` has no test; its retry and link can drift from `error.tsx` | medium | pre-verified; search finds no test. patch: test with mocked fonts |
| V2 | (verification-gap) nothing checks the root layout mounts exactly one polite live region | medium | pre-verified; removing `<LiveRegion />` keeps CI green. patch: e2e count assertion |
| V3 | (verification-gap) self-test plants no named colour in `.svg` or TSX `style`, and `hex.svg` doesn't prove `isSvg` | medium | pre-verified; a hex is caught by the TSX branch too. patch: plant named.svg, svg colour function, NamedStyle.tsx |
| V4 | (verification-gap) «links work by keyboard» uses `focus()`, never Tab or the ring | medium | pre-verified. patch: Tab to the link, assert computed outline and halo |
| V5 | (verification-gap) unknown typography key failure untested | low | pre-verified; one-line test. patch |
| V6 | (verification-gap) the e2e «/api has no CSP» assertion can't see the `next.config` regex (Caddy routes `/api` to the backend) | low | true: `/api` never reaches Next. patch: unit test on `headers()` source |
| V7 | (verification-gap) `global-error.tsx` mounts no live region | low | it replaces the root layout, so `announce()` queues forever there. patch: mount `<LiveRegion />` |
| B1 | (blind) recompiled `epic-1-context.md` drops the Pure engine, Process, Layout and Logging/health bullets | medium | verified against `d4c3ea6`; later stories load it as primary context. patch (orchestrator): restored the old file with only AD-13 errors updated |
| B2 | (blind) the focus halo is removed on a focused LockedButton (`.locked[aria-disabled]` box-shadow none, 0,2,0) and CTA (`.cta` box-shadow loads after global) | medium | specificity verified; spec: "never removed". patch: focus rule wins over component box-shadows |
| B3 | (blind) colour ban skips `.ts`, style objects outside JSX; hex regex flags strings like «Rom #123» | low | intent limits the ban to `.tsx` and `.svg`; outside-JSX objects and «#hex» text are rare and the fixes add logic. rejected |
| B4 | (blind) the colour rule's false-positive guards (`url(#id)`, `href="#id"`, `aria-*`) have no clean fixtures | medium | grouped with V3/E11. patch: clean fixtures that must stay clean |
| B5 | (blind) no skip link while the rail precedes `<main>` | false | WCAG 2.4.1 is met by the `nav` and `main` landmarks (ARIA11); 01 has no nav at all |
| B6 | (blind) `error.tsx` sets no title, keeps the previous page's | low | a client error boundary can't export metadata; one `<title>` line fixes it. patch |
| B7 | (blind) `global-error.tsx` has no LiveRegion and no test | medium | same as V1 and V7. patch there |
| B8 | (blind) «Render error» row runs only in Vitest, not in a browser | low | a browser check needs a throwing test route (new surface). rejected |
| B9 | (blind) keyboard test doesn't use the keyboard; reduced-motion test checks one link | medium | keyboard part = V4; reduced motion is one global rule, so one element proves it. patch via V4 only |
| B10 | (blind) spec Cites omits NFR-1, NFR-2, NFR-6, NFR-10 | false | the fix edits this build's spec intent; the PR lists the IDs the story cites. rejected |
| B11 | (blind) sprint-status shows 1.1 `review` although PR #170 is merged | low | pre-existing, not caused by 1.2. defer |
| B12 | (blind) the deferred entry check has no owner story | false | epics.md Story 1.4 (line 693) owns the `/` → `/hjem` entry check |
| B13 | (blind) hero is two columns from 860 px with one child | low | the spec task asks for the mockup's two columns, kept for the scene; cosmetic. rejected |
| B14 | (blind) hard-coded sizes (22px wordmark, 18px lead, ...) bypass typography tokens | low | taken from the mockup; DESIGN has no token for them. rejected |
| B15 | (blind) `tokens.mjs` emits unitless YAML numbers | low | every DESIGN value carries a unit today; a guard adds logic. rejected |
| B16 | (blind) Sheet: refused second sheet keeps parent `open`; `onClose` on parent close; scrollbar click closes | medium | scrollbar part verified (dialog is the overflow box, target is the dialog). patch: panel scrolls, close only when pointerdown and click both hit the dialog. The refusal is a loud dev error (correct); double `onClose` is a no-op set. rest rejected |
| B17 | (blind) fetch ban misses WebSocket, sendBeacon | false | spine AD-21 and the spec name exactly six forms. rejected |
| E1 | (edge) refused sheet never retries | low | same as B16 refusal: loud programming error. rejected |
| E2 | (edge) Sheet unmounted while open skips `onClose`, focus to body | low | happens on navigation, where the parent unmounts too; fix adds branches. rejected |
| E3 | (edge) text drag ending on the scrim closes the sheet | medium | grouped with B16. patch |
| E4 | (edge) StrictMode effect re-run nulls `openSheet` while open | low | dev-only, but the guard exists for dev; one-line fix. patch |
| E5 | (edge) pending text written in the mount tick may not be spoken | low | only before hydration; fix adds timing. rejected |
| E6 | (edge) several pre-mount `announce()` calls keep only the last | low | rare, by design. rejected |
| E7 | (edge) two LiveRegions unmounting clears the region | false | the rule and V2's test allow one region only |
| E8 | (edge) LockedButton click still reaches a clickable parent | low | real; `stopPropagation` is a direct addition. patch |
| E9 | (edge) tab bar is `repeat(5, …)`; fewer built tabs leave empty columns | medium | the shell shows only built areas, so 1.4 has one tab. patch: auto columns |
| E10 | (edge) `width <= 359px` misses fractional widths | low | direct correction. patch: `width < 360px` |
| E11 | (edge) `fill="var(--color-coral)"` is reported as named colour «coral» | medium | `namedColourIn` splits on non-letters, so token use fails lint. patch: strip `var(...)` first, plus clean fixture |
| E12 | (edge) any «#abc» text in TSX is a hex error | low | same as B3. rejected |
| E13 | (edge) named colour in a style object outside JSX passes | low | same as B3. rejected |
| E14 | (edge) SVG `<style>` blocks and multi-line attributes escape the named check | low | no SVG files exist; fix adds parsing. rejected |
| E15 | (edge) WebSocket, sendBeacon, destructured fetch bypass the ban | false | same as B17. rejected |
| E16 | (edge) null or scalar frontmatter gives TypeError or empty tokens.css | low | DESIGN.md is fixed and reviewed; guard adds logic. rejected |
| E17 | (edge) a missing token group writes tokens.css without it | low | would break every page visibly; guard adds logic. rejected |
| E18 | (edge) BOM or final `---` without newline is refused | low | refuses loudly. rejected |
| E19 | (edge) through a symlinked path `main()` never runs and `--check` exits 0 | low | a silent green gate; realpath compare is a direct correction. patch |
| E20 | (edge) the e2e font check passes with two Bricolage files; Kalam is never checked | medium | AC says both fonts; page 01 uses no Kalam. patch: `document.fonts.load` for Kalam from the same origin |

## Design Notes

- The lint self-test copies `src/` instead of keeping violating files in the repo, so the real lint run stays clean and the zones see real slice folders (none exist in `src/features/` yet; 1.3 adds `account`).
- Playwright joins `compose-smoke` instead of a new job, so the stack is built once per run.
- `'unsafe-inline'` for scripts: Next's static rendering injects inline bootstrap scripts, and a nonce would need dynamic rendering on every page; AD-12's "static CSP" rules out the nonce.

## Verification

**Commands:**
- `cd frontend && npm ci && npm run lint && npm run format:check && npm run stylelint && npm run typecheck && npm run tokens:check && npm test` -- expected: all pass.
- `docker compose up -d --build --wait && cd frontend && npx playwright install && npm run e2e` -- expected: all pass in three browsers.
- `curl -sI localhost:8080/ | grep -i content-security-policy` -- expected: the policy above.
