---
title: 'Hardening: close five sesjonslogg issues (#205, #216, #195, #182, #171)'
type: 'chore'
created: '2026-12-04'
status: 'done'
route: 'dispatch'
baseline_commit: 'faca8d2ac325dccc6eafc77ca2edf07b8b4e5fd2'
review_loop_iteration: 1
context:
  - '{project-root}/.docs/planning-artifacts/architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Five small deferred items are open as `sesjonslogg` issues: the README's test commands fail on Windows because `localhost` tries IPv6 first (#205); engine packages can still call the builtin `open()` (#216, AD-1); repeated local e2e runs hit the 60-sign-ups-an-hour limit with no documented way to clear it (#195); nobody has checked the privacy text against what Stories 1.7 and 1.8 built (#182, NFR-3); and no browser test covers the sheet's scrim click or its initial focus (#171, AD-20).

**Approach:** One hardening branch (`herding/sesjonslogg-issues-2`, not an epic story), one commit per issue prefixed `Herding:`, one PR that closes all five. This follows the earlier hardening round (PR #217). Each fix is small and keeps every existing behaviour except the defect.

## Boundaries & Constraints

**Always:**
- Only DB connection strings change to `127.0.0.1`. `PUBLIC_BASE_URL` and the e2e base URL stay `localhost`, because the origin checks (AD-12) compare against it.
- The `open()` ban covers the four engine packages only: `shared.engine` and the `account`, `life` and `playtest` engines. Shell code keeps `open()`.
- The default sign-up limit stays 60 in compose, settings and CI.
- The privacy text keeps following PRD NFR-3's nine items in order. If its wording changes, PRD NFR-3 changes in the same commit.
- If AD-1's rule text changes, the spine and its `.memlog.md` are updated in the same commit.

**Never:**
- No migrations, no new endpoints, no new settings, no changes to game rules or content.
- No new CLI command for #195. The existing `SIGN_UP_LIMIT_PER_HOUR` override and one `psql` line are enough.
- No new user per e2e test beyond what the specs already create, because the e2e run shares the sign-up limit.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Bare `open` in an engine | `open("x")` in a planted engine module | self-test reports it | — |
| `builtins.open` in an engine | `import builtins; builtins.open("x")` | ruff TID251 | — |
| `open` in shell code | `app/cli.py` reads a file | no report | — |
| Attribute named open | `x.open()` or a docstring with "open" in an engine | no report | — |
| Sheet by keyboard | Enter on «Kallenavn» row | focus inside the dialog | — |
| Scrim click | click outside the panel | sheet closes, focus on the row | — |
| × click | «Lukk» | sheet closes, focus on the row | — |

**Decisions (2026-12-04, user):**
- #182: in the playtest, `tester_codes` keeps the email address after «Slett bruker», by design (PRD FR-50). Item 6's `more` in `privacy.ts` gets one sentence, «I testperioden står e-posten og testerkoden din på testerlista til analysen er ferdig.», and PRD NFR-3 item 6 says the same in the same commit. The rest of the text was checked and matches what 1.7 and 1.8 built.
- Spec length (~2 000 tokens) accepted: all five issues in one spec and one PR, one commit per issue.

</frozen-after-approval>

## Code Map

- `README.md:47,54` -- the two `DATABASE_URL=…@localhost:…` test commands. `README.md:84` -- the e2e bullet that already names `SIGN_UP_LIMIT_PER_HOUR=1000`.
- `.env.example:11` -- `DATABASE_URL` with `localhost` (the line for a backend run on the host).
- `backend/tests/test_openapi.py:4,22` -- the openapi command with `@localhost` in the docstring and in the `STALE` message. Both are hints only; nothing compares them.
- `backend/app/shared/engine/ruff.toml`, `backend/app/features/{account,life,playtest}/engine/ruff.toml` -- identical banned-api tables. Add `"builtins.open"` to all four.
- `backend/tests/test_boundaries.py` -- `ENGINE_BANNED` (ruff plantings per engine package), `bare_dunder_imports` (the AST walk pattern for a bare builtin), `test_app_has_no_bare_dunder_import`. Ruff 0.17.6 was checked: banned-api catches `builtins.open(…)` but not bare `open(…)`, as with `__import__`.
- `ARCHITECTURE-SPINE.md` AD-1 Rule (~L68) and its `.memlog.md` -- add the `open` ban next to the clock and uuid bans.
- `frontend/src/features/account/privacy.ts` -- the nine items. They were checked against the code: item 1 (the list guard, `playtest/guard.py`), item 3 «en kort stund» (`account.old_attempts` deletes rows after 24 h, `account/jobs.py`), item 5 (12 months, `account.inactive_accounts`) and item 6 (`delete_account`) hold. Item 2's name and email are #181 (Story 1.9). The records in items 3–4 are Story 10.1.
- `.docs/implementation-artifacts/deferred-work.md` -- mark resolved: the spec-1-3 cleanup-job entry (~L22), the 1.3-review privacy bullets (~L32–33), the spec-1-4 `login_failed` cleanup entry, the builtin `open()` entry (~L94) and the `#171` half of the 1.2 bullet (~L27). Leave the focus-halo half open.
- `frontend/e2e/nickname.spec.ts` -- reuse its user, `openMenu`, `row`, `sheet`, `waitForSheet`. WebKit doesn't focus a clicked button, so open the sheet by keyboard (L93-95). Esc returning focus is already covered at L113-115.
- `frontend/src/shared/ui/Sheet/Sheet.tsx` -- a scrim click closes only when both the press and the click land on the `<dialog>` outside `.panel`.

## Tasks & Acceptance

**Execution:**
- [x] `README.md`, `.env.example`, `backend/tests/test_openapi.py` -- `localhost` → `127.0.0.1` in DB URLs, plus a short reason in the README -- #205
- [x] four engine `ruff.toml`, `backend/tests/test_boundaries.py`, spine AD-1 + `.memlog.md` -- ban `builtins.open`, plant it in `ENGINE_BANNED`, add an AST check for bare `open` names in the engine packages (planted case + clean `app/`) -- #216
- [x] `README.md` e2e bullet -- add the `docker compose exec -T db psql … -c "DELETE FROM auth_attempts WHERE kind = 'sign_up'"` line, which clears the limit without a restart -- #195
- [x] `privacy.ts`, `privacy.test.ts`, PRD NFR-3 item 6 -- the sentence from the #182 decision, with a test that expects it; mark the deferred-work entries resolved -- #182
- [x] `frontend/e2e/nickname.spec.ts` -- one test: open by keyboard → focus is inside the dialog; scrim click closes → focus on the row; reopen, × closes → focus on the row; in all three browsers -- #171

**Acceptance Criteria:**
- Given an engine module that calls bare `open()` or `builtins.open()`, when the boundary self-test runs, then it fails on that module, and `app/` stays clean.
- Given the PR, when it is merged, then #205, #216, #195, #182 and #171 are closed by it.

## Implementation Notes

- One commit per issue on `herding/sesjonslogg-issues-2`: `b8ff340` #205, `dc78dd9` #216, `70b813c` #195, `24e7b0e` #182, `5cdfb1b` #171.
- #216: ruff 0.17.6's banned-api catches `builtins.open(…)` but not a bare `open(…)`, so the AST check in `test_boundaries.py` covers the bare name. It counts only names that are read (`ast.Load`), so a field or variable named `open` passes.
- #182: the cleanup job behind «en kort stund» was built by Story 1.7 (`account.old_attempts`, PR #201). This branch only confirmed it and marked the deferred-work entries.
- #171: the test reuses the nickname spec's user, so the e2e run makes no extra sign-up.
- Review pass 1 (2026-12-04): 17 findings. 3 were false and 6 low ones were rejected. The other 7 were fixed in `59f2edd`. The other stdlib file openers are deferred in `deferred-work.md`.
- Verification after the patches: ruff, format and lint-imports (4 contracts) clean; `test_boundaries.py` + `test_openapi.py` 17 passed; frontend lint, format, typecheck and 265 Vitest tests pass. Before the patches, `nickname.spec.ts` passed 12/12 in Chromium, WebKit and Firefox. The patches touched no frontend code, so it was not run again.

## Spec Change Log

## Review Triage Log

| # | Layer | Finding | Verdict | Evidence / route |
|---|---|---|---|---|
| 1 | blind | The deferred-work cleanup-job entries say this branch resolved them | low | real: `account.old_attempts` came with Story 1.7 (32eee21, PR #201); this branch only checked it. The trail is graded. patch |
| 2 | blind | Spec not in the diff, #216 task unticked, notes empty | false | the spec is left out of the review diff on purpose and committed at step 5; the unticked box was a checkbox typo, now ticked |
| 3 | blind, edge | "The engines open no files" overclaims: `codecs`, `gzip`/`bz2`/`lzma`, `zipfile`, `tarfile`, `fileinput`, `mmap`, `sqlite3`, `importlib.resources`, `getattr(builtins, "open")` are unbanned | low | real for the wording, which this change added: patch the spine/memlog wording to what is enforced. The missing module bans are a gap in #168's list, not this change: defer |
| 4 | blind, edge | `_bare_names` flags a legitimate engine field or variable named `open` | low | real: `open: bool` is an `ast.Name` (Store); no engine has one today. Restricting to `ast.Load` is one condition. patch with a negative planting |
| 5 | blind | Docstring negative case tests nothing; the shell case sits outside the `features/*/engine` glob | low | real: a docstring is never an `ast.Name`, and `app.shared` is outside the glob. patch: move the shell case into a slice |
| 6 | blind | No test that shell code may still call `builtins.open` | low | real, but only a later edit to `app/ruff.toml` could break it, and it adds plantings. rejected |
| 7 | blind | Engine `ruff.toml` files don't say the bare name is covered by the AST check | low | real; a one-line comment, as `app/ruff.toml` has for `__import__`. patch |
| 8 | blind | `compose.yaml:15` says "bound to localhost only" | low | real: the bind is `127.0.0.1`, and it now contradicts the README. patch |
| 9 | blind | `.env.example` comment leaves out the Windows IPv6-first reason | low | real; direct correction. patch |
| 10 | blind | CI and dummy test URLs still use `localhost` | low | CI runs on Linux and works; the test URLs never connect. The constraint separates DB URLs from origins, it doesn't require every string. rejected |
| 11 | blind | Scrim click at fixed (5,5) assumes the layout | low | the panel is bottom-anchored or centred at ≤ 560 px, and the nickname sheet is short, so (5,5) is scrim at every Playwright default size. rejected |
| 12 | blind | Press inside panel, release on scrim, untested | false | `Sheet.test.tsx:85` «stays open when a text drag starts inside and ends on the scrim» |
| 13 | blind | Test doesn't pin which element gets focus on open | false | the matrix row asks "focus inside the dialog", which the test checks |
| 14 | blind | Item 6's `short` still promises full deletion | false | the human chose the sentence in `more` (frozen decision, 2026-12-04) |
| 15 | blind | New sentence lacks "no later than the December delivery" | low | item 5's `more` already says «senest ved innleveringen i desember». rejected |
| 16 | blind | `privacy.test.ts` pins the whole sentence | low | a style preference; the pinned sentence is the decided copy. rejected |
| 17 | verification | No gaps | — | — |

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache` -- expected: clean
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode uv run pytest tests/test_boundaries.py tests/test_openapi.py` -- expected: pass
- `cd frontend && npm run lint && npm run format:check && npm run typecheck && npm test` -- expected: pass
- `cd frontend && npx playwright test e2e/nickname.spec.ts` with the compose stack running -- expected: pass in chromium, webkit and firefox
