---
title: 'Herding 3: shared gate top bar, wrong_step in Story 2.8, AD-1 file modules, stricter settings'
type: 'refactor'
created: '2026-12-04'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '29db3ed7d55c26f92ef049d22613f063918308c8'
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Four open sesjonslogg issues that no story owns and that can be solved now:
- **#222:** the three setup screens each copy the top bar, the chrome line and the saving-button CSS.
- **#224:** Story 2.8's list of refusals that show «Spillet ble oppdatert på en annen enhet.» lacks `wrong_step`.
- **#219:** AD-1's `engine-pure` contract still lets an engine read files through other stdlib modules or `builtins`.
- **#169:** in the playtest, `DATABASE_URL` passes libpq-only parameters through to asyncpg, and `PUBLIC_BASE_URL` takes any non-empty string.

**Approach:** One commit per issue on `herding/sesjonslogg-issues-3`, following PRs #217 and #220. The changes:
- **#222:** move the copies into `shared/ui`.
- **#224:** add `wrong_step` to Story 2.8 and to its spine source.
- **#219:** widen the forbidden list, with plantings.
- **#169:** refuse what asyncpg can't take, and refuse a `PUBLIC_BASE_URL` that isn't an https origin.

Requirements: NFR-3, NFR-7, FR-6. Architecture: AD-1, AD-12, AD-14, AD-17, AD-18, AD-19. UX: UX-DR21, UX-DR37.

Decisions made by the user, 2026-12-04:
- Only issues that can comfortably be solved now. #204 (Windows-only), #215 and #200 (flakes), the group decisions (#218, #181, #24), the Vercel checks (#197, #92) and story-owned items stay open.
- Work inline, without subagents.

## Boundaries & Constraints

**Always:**
- #222 changes no pixels and no behaviour: the same markup roles, the same tokens, the same spacing per screen. Existing Vitest and e2e tests pass unchanged.
- `shared/ui` imports nothing from `features/` (AD-21). Colours come from tokens only (AD-19).
- Every spine change gets a dated reason in AD-1 or AD-14 and an entry in the spine's `.memlog.md`.
- The issues' entries in `deferred-work.md` are marked resolved, as the earlier hardening rounds did.

**Never:**
- No change to the account forms' `.pending`, `.meta` or `.status` styles: they are a different pattern, outside #222.
- Don't build Story 2.8: #224 only changes text.
- No new runtime dependency.
- Don't ban `sys` or `json` in the engines (they don't import `sys`, and `json` has no file access without `open`).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| DB URL with sslmode | `postgresql://u:p@h/db?sslmode=require` | `postgresql+asyncpg://u:p@h/db?ssl=require` (unchanged behaviour) | N/A |
| DB URL with ssl | `...?ssl=require` | kept as is | N/A |
| DB URL, both | `...?sslmode=require&ssl=require` | refused | `ValueError` naming both parameters |
| DB URL, libpq-only param | `...?channel_binding=require`, `connect_timeout=5`, `options=-c...` | refused | `ValueError` naming the parameter and saying only `sslmode`/`ssl` are accepted |
| DB URL, bad ssl value | `...?sslmode=yes` | refused | `ValueError` listing `disable allow prefer require verify-ca verify-full` |
| DB URL, no query | compose/CI URLs | unchanged | N/A |
| Playtest origin | `https://lifemode.example`, `https://h.example:8443` | accepted | N/A |
| Playtest non-origin | `http://h.example`, `https://h.example/`, `https://h.example/app`, `https://h.example?x=1`, `https://u@h.example`, `https://`, `lifemode.example` | refused | `ValueError` mentioning PUBLIC_BASE_URL and `https://host[:port]` |
| Engine imports file module | `import gzip` (and each new module) in an engine | `engine-pure` BROKEN | CI fails |
| Engine reads `__builtins__` | `__builtins__["open"]` in an engine | AST check reports it | test fails |

</frozen-after-approval>

## Code Map

- `frontend/src/features/life/{LifeGoalScreen,GiftScreen,AvatarScreen}.{tsx,module.css}` -- each has `<header className={styles.top}>` with the wordmark (`Icon logo lg` + «LifeMode») and a `next/link` «Meny» to `/meny`, plus `.chrome` (meta font, weight 700) and `.saving[aria-disabled="true"]` (cursor progress, no transform). GiftScreen's `.chrome` adds `margin-top: var(--space-3)`; the others sit in a `.actions` grid with a gap.
- `frontend/src/shared/ui/Button/Button.{tsx,module.css}` -- the place for a `saving` state. LockedButton reuses `buttonClassName`.
- `frontend/src/shared/ui/AppShell/AppShell.tsx` -- precedent for `next/link` + `Icon` in `shared/ui`.
- Tests that pin the top bar: `LifeGoalScreen.test.tsx:51`, `AvatarScreen.test.tsx:84,153`, `HjemStatus.test.tsx`, `e2e/{avatar,gift}.spec.ts` (link «Meny» → `/meny`, focus stays there).
- `.docs/planning-artifacts/epics.md:1151` and `ARCHITECTURE-SPINE.md:301` -- the turn-refusal list for the other-device notice. `wrong_step` is already defined at spine line 228.
- `backend/pyproject.toml:101-139` -- `engine-pure` `forbidden_modules`. `backend/tests/test_boundaries.py` -- `EXTERNAL_TARGETS` must mirror that list; `_bare_names` / `bare_opens` is the AST check to extend. The engines import only `collections dataclasses datetime decimal hashlib json pydantic re types typing uuid`. `APP_BANNED` plantings import `importlib`, `builtins` and `pkgutil` in engine packages, so after #219 they also break `engine-pure`. That is harmless: the test checks that the expected reports appear, not that they are the only ones.
- `ARCHITECTURE-SPINE.md:68` (AD-1 rule) and `:243` (AD-14 database URL).
- `backend/app/settings.py` -- `normalize_database_url`, `_check_environment`. `backend/tests/test_settings.py` -- `playtest_env`, `test_database_url_is_normalized`. `reset_links.py` uses `public_base_url.rstrip('/')`, which still works.

## Tasks & Acceptance

**Execution:**
- [x] `frontend/src/shared/ui/GateTop/GateTop.{tsx,module.css,test.tsx}` -- new: `<header>` with the wordmark and the «Meny» link, CSS moved verbatim from `.top/.menu/.wordmark` -- #222
- [x] `frontend/src/shared/ui/ChromeLine/ChromeLine.{tsx,module.css,test.tsx}` -- new: `<p>` with the chrome meta style, and an optional `className` for placement -- #222
- [x] `frontend/src/shared/ui/Button/Button.{tsx,module.css,test.tsx}` -- `saving?: boolean` on the native button: sets `aria-disabled="true"` and the moved `.saving` rule -- #222
- [x] the three life screens and their CSS -- use the new pieces and delete the copies. GiftScreen passes its `margin-top` through a local class -- #222
- [x] `.docs/planning-artifacts/epics.md`, `ARCHITECTURE-SPINE.md:301` -- add `wrong_step` (from Story 2.4) to the notice list, plus a spine `.memlog.md` line -- #224
- [x] `backend/pyproject.toml`, `test_boundaries.py`, AD-1, `.memlog.md` -- forbid `builtins codecs gzip bz2 lzma zipfile tarfile fileinput mmap sqlite3 dbm shelve tokenize linecache glob importlib pkgutil`, and extend the AST check to the bare `__builtins__` in the engines, with plantings -- #219
- [x] `backend/app/settings.py`, `test_settings.py`, AD-14 line 243, `.memlog.md` -- the matrix rows above -- #169
- [x] `deferred-work.md` -- mark the four entries resolved

**Acceptance Criteria:**
- Given the three setup screens, when rendered, then they look and behave exactly as before, and no `features/life/*.module.css` defines `.top`, `.menu`, `.wordmark`, `.chrome` or `.saving`.
- Given `pyproject.toml`, when the boundary self-test runs, then every new module is planted in `shared.engine` and `features.account.engine` and reported.

## Implementation Notes

Implemented inline (no subagents, per the user). Commits on `herding/sesjonslogg-issues-3`:
- `8a658da` **#222:** new `shared/ui/GateTop` and `shared/ui/ChromeLine`, plus `Button`'s `saving` (sets `aria-disabled="true"` and the moved `.saving` rule). GiftScreen keeps only its spacing, as `.chromeGap`, so no life CSS defines `.chrome`. Unused `Link`/`Icon` imports are gone.
- `9ce998d` **#224:** `epics.md` Story 2.8 and spine line 301 name `wrong_step`. Spine `.memlog.md` entry added.
- `ebc217b` **#219:** 17 modules added to `engine-pure` and `EXTERNAL_TARGETS`. `bare_builtins` is an AST check, with plantings in every engine and a shell non-case. A mutation check (dropping `gzip` from the contract) fails the test as expected.
- `692882e` **#169:** `normalize_database_url` accepts only one `sslmode`/`ssl` with a libpq value; `is_https_origin` checks the playtest `PUBLIC_BASE_URL`. `.env.example` comments, AD-14 and `.memlog.md` are updated. The old test row `ssl=require&x=1` (passed through) now expects a refusal, per the matrix.
- `4b44bb3` `deferred-work.md`: the entries for #219, #222 and #224 are marked resolved. #169 had no entry (spec-1-1 C15/C23).

Surprise, fixed within #169: a refused `DATABASE_URL` echoed its password in pydantic's error (`input_value`). The settings now set `hide_input_in_errors=True`, and the refusal test asserts that the password is absent. This is recorded in AD-14 and `.memlog.md`.

Verified:
- Backend: ruff, format, lint-imports (4 kept), full pytest 884 passed.
- Frontend: lint, typecheck, format, stylelint, lint:selftest, Vitest 289 passed.
- Playwright: `life-goal`, `avatar` and `gift` specs passed 15/15 in Chromium, WebKit and Firefox against a rebuilt compose frontend.

## Spec Change Log

## Review Triage Log

Inline review by the implementing session, not by independent subagents: the user chose inline work. The adversarial, edge-case and verification-gap lenses were applied in turn.

| # | Finding | Verdict | Evidence / route |
|---|---------|---------|------------------|
| R1 | `shared/ui/ResultView` (surface 13) holds a fourth copy of `.top/.menu/.wordmark` and the header markup (missing adoption) | medium | Verified: `ResultView.tsx:33-41` and `ResultView.module.css:8-32` were identical to the removed copies. Patch `2d2b7d4`: ResultView renders `GateTop`. Vitest 289 and setup/result e2e 15/15 pass. |
| R2 | A refused `DATABASE_URL` echoed its password in the pydantic error | high | Verified by running settings with a bad query. Fixed inside #169 (`hide_input_in_errors=True`, test asserts the password is absent). Logged in Implementation Notes. |
| R3 | `LOCAL_ORIGIN` uses `$` with `.match`, so `http://localhost:8080\n` passes in `local` | low | Real but pre-existing and local-only; the new playtest check uses `fullmatch`. Rejected (unlikely in everyday use). |
| R4 | `HTTPS_ORIGIN` refuses a trailing-dot host and allows labels over 63 characters | low | Real, but browsers and hosts never hand out either for this app. Rejected. |
| R5 | `Button` with `saving` still calls `onClick` | false | By design, as before the change: `aria-disabled` keeps focus, and every caller (`LifeGoalScreen.confirm`, `AvatarScreen.confirm`) returns early while `pending`. Covered by the screens' saving tests. |
| R6 | `GateTop` exports `MENU_HREF`, but the screen tests hard-code `/meny` | low | Cosmetic; the tests pin the user-visible href on purpose. Rejected. |
| R7 | Forbidding `importlib`/`builtins`/`pkgutil` makes the `APP_BANNED` plantings in engine packages also break `engine-pure` | false | The self-test only checks that the expected reports appear, and the baseline still lints clean (13 passed). Each planting still raises its TID251. |

## Design Notes

#169 refuses unknown parameters rather than dropping them: dropping `channel_binding=require` would weaken the connection without telling anyone. Supabase's Connect URL has no query, and the spine's form is `?ssl=require`. A trailing `/` is refused because a browser `Origin` never has one, and the AD-12 checks will compare against it.

## Verification

**Commands:**
- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run lint-imports` -- clean
- `cd backend && uv run pytest tests/test_boundaries.py tests/test_settings.py` -- pass (database at 127.0.0.1 for the settings tests that build the app)
- `cd frontend && npm run lint && npm run typecheck && npm run format:check && npm run stylelint && npm test && npm run lint:selftest` -- green
- `cd frontend && npx playwright test e2e/life-goal.spec.ts e2e/avatar.spec.ts e2e/gift.spec.ts` against compose -- pass
