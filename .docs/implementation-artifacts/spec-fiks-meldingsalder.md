---
title: 'Fiks: a message row says how old the player was when it arrived (#348)'
type: 'bugfix'
created: '2026-12-12'
status: 'done'
baseline_revision: '2a8dcd8eaad87d263b7f9d3025d2e5d3d4fd5f28'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** Issue #348 (from the review of #341, Story 5.1; `deferred-work.md`): an inbox row shows only its month («mar», read «mars»), and the thread says «I mars». Under «Tidligere», March of year 1 and March of year 3 look and sound the same, which matters now that Story 5.2 fills the inbox over five years and Story 5.5's follow-ups point back to earlier months.

**Approach:** The view gives every `MessageRowView` the player's age the month the message arrived, as a number (`age`) and as text (`age_label`, «16 år»), formatted with the game's existing age pattern «{age} år» (the calendar's meta «16 år · 2027», the year view's «{age} år»), moved into one shared helper `format_age`. The frontend shows `age_label` on every row under «Tidligere» (under the month, where a new row has its dot) and on the thread's month line, «I mars · 16 år». Never a four-digit year (#348).

FR-54 (the inbox), AD-13 (the words come from the view), AD-21 (the phone slice imports only shared code), UX-DR40 (unread mark, unchanged), UX-DR17 (inbox surface).

## Boundaries & Constraints

**Always:** The age is the player's age in the arrival month, `age_in_months(month) // 12` (15 in months 1-12, 19 in months 49-60). The words come from the view (AD-13); the frontend only places them. A new row keeps month + dot and no age (it is this month by definition); an earlier row has month + age and no dot. Screen readers hear «mars» and «16 år» on an earlier row.

**Never:** A four-digit year on a row or in the thread. No new text in `content/library/` (the pattern «{age} år» already exists in the engine, so no new T-ID). No change to `kernel.py`, `manifest.yaml`, tuning figures, the unread logic, the document title of /mobil/[id], or the sluttskjerm / «Spill på nytt» files (fiks/statuspille). Generated files are regenerated, never hand-edited.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Year 1 | message arrived month 3 | `age` 15, `age_label` «15 år» | N/A |
| Year 3 | message arrived month 27 (March) | `age` 17, `age_label` «17 år»; `month_label` «mar» as in year 1 | N/A |
| Last month | month 60 | «19 år» | N/A |
| Event copy | chosen event's copy, month 13 | «16 år» (same rule as stored messages) | N/A |
| Earlier row in inbox | row `new: false` | side shows «mar» (aria-hidden), hidden «mars», visible «16 år»; no dot | N/A |
| New row in inbox | row `new: true` | side shows month + dot as before; no age | N/A |
| Thread | any row | line «I mars · 16 år» | N/A |

</intent-contract>

## Code Map

- `backend/app/shared/engine/format.py` -- add `format_age(years) -> "16 år"`; docstring names it.
- `backend/app/shared/engine/view.py:607-625` `calendar_for` -- meta `f"{age} år · {year}"`: use `format_age` (same output).
- `backend/app/features/year/engine/view.py:328` `LIFE_AGE = "{age} år"` -- same pattern; left as is (template used with `render`/format there; out of scope).
- `backend/app/shared/engine/state.py:41` `age_in_months` -- reuse for the age.
- `backend/app/features/phone/engine/view.py` `MessageRowView`, `_row` -- add `age: int`, `age_label: str`; set in `_row` (both stored messages and event copies go through it). Module docstring: one paragraph for #348.
- `backend/app/features/phone/tests/test_phone.py` -- matrix rows (year 1, year 3, month 60, event copy).
- `frontend/src/features/phone/MessageRow.tsx` -- `rowSide`: age under the month when `!row.new`.
- `frontend/src/features/phone/Phone.module.css` `.rowMonth` -- `.rowAge` shares its caption style.
- `frontend/src/features/phone/Thread.tsx:40` `arrivedText` -- «I mars · 16 år».
- `frontend/src/features/phone/Inbox.test.tsx`, `Thread.test.tsx` -- update the accessible-name and month-line assertions, add the age assertions.
- `frontend/src/shared/test/fixtures/envelopes.ts:326` `withGift` -- hand-built month-17 row: give it `age: 16`, `age_label: "16 år"`.
- Generated: `openapi.json` (`app.cli openapi`), `frontend/src/shared/api/schema.d.ts` (`npm run api:types`), `frontend/src/shared/test/fixtures/views/*.json` (`clear-game-data && seed && dump-view-fixtures` against a private Postgres).
- UX source: `DESIGN.md` «Message» (line ~323), `EXPERIENCE.md` «Message» component row (line ~173).

## Tasks & Acceptance

**Execution:**
- `backend/app/shared/engine/format.py` -- add `format_age` -- one place for «{age} år».
- `backend/app/shared/engine/view.py` -- `calendar_for` uses `format_age` -- reuse.
- `backend/app/features/phone/engine/view.py` -- fields + `_row` + docstring -- the fix.
- `backend/app/features/phone/tests/test_phone.py` -- tests for the matrix's view rows.
- `frontend/src/features/phone/MessageRow.tsx`, `Phone.module.css`, `Thread.tsx` -- show it.
- `frontend/src/features/phone/Inbox.test.tsx`, `Thread.test.tsx`, `frontend/src/shared/test/fixtures/envelopes.ts` -- tests and the hand-built row.
- Regenerate `openapi.json`, `schema.d.ts`, the view fixtures.
- `DESIGN.md`, `EXPERIENCE.md`, `deferred-work.md` -- record the behaviour; mark the deferred item resolved.

**Acceptance Criteria:**
- Given two messages from March of year 1 and March of year 3, when the inbox shows them under «Tidligere», then they read «mar / 15 år» and «mar / 17 år», and a screen reader hears «mars» and the age for each.
- Given any message, when its thread opens, then the month line reads «I <måned> · <alder> år».
- Given a new row this month, when the inbox shows it, then it has its dot and no age.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 15 findings — high 0, medium 1, low 9, false 5, maybe-false 0 (+1 verification-gap layer: no gaps)
- findings:
  - `[low]` `[patch]` (edge) `format_age` is called «the one «{age} år»» but `LIFE_AGE` in the year view still builds it — the year view now calls `format_age`; `LIFE_AGE` removed.
  - `[false]` `[reject]` (blind) The reviewed patch leaves out `openapi.json`, `schema.d.ts`, the view fixtures and the spec — left out of the review diff on purpose (generated; regenerated in the worktree and committed with the change); `test_seed.py` and `api:check` pass.
  - `[medium]` `[patch]` (blind) ARCHITECTURE-SPINE.md:232 lists the message's arrival month and `new` but not the new fields — the spine line now names `age`/`age_label` (#348).
  - `[low]` `[patch]` (blind) same root cause as the edge finding (`LIFE_AGE`) — fixed with it.
  - `[low]` `[patch]` (blind) the age is computed two ways (`age_in_months // 12`, `START_AGE + year_index`) with no test that they agree — added a test over months 1-60.
  - `[low]` `[reject]` (blind) `age` has no `ge/le` bounds and `format_age` accepts any int — months are 1-60 by the kernel's invariant (`LAST_MONTH`), so the age is 15-19; bounds add surface for a state that can't occur.
  - `[low]` `[reject]` (blind) the frontend reads only `age_label`, so `age` is unused — kept on purpose, as `Calendar` carries both `age` and `meta`: a raw value beside its text (AD-13), used by the tests.
  - `[low]` `[patch]` (blind) docs say a new row «keeps its dot», but the dot goes once opened — DESIGN, EXPERIENCE, deferred-work and the MessageRow comment now say a row new this month never shows the age, and its dot shows until opened.
  - `[low]` `[patch]` (blind) MessageRow comment «since it is the header's» is unclear — now names the calendar heading.
  - `[low]` `[patch]` (blind) no month 1 or 12→13 birthday test — the month-60 test is parametrized over months 1, 12, 13, 60. The thread line for a new row needs no own test: `arrivedText` has no branch.
  - `[false]` `[reject]` (blind) `/mars\d+ år$/` only works in jsdom — vitest runs only in jsdom; tightened to `\s*` anyway as part of the comment patch, no behaviour change.
  - `[false]` `[reject]` (intent) R2, every row shows the age — the intent and `deferred-work.md` name «Tidligere» and the thread; a new row is this month, whose age the calendar heading shows.
  - `[low]` `[reject]` (intent) R3, the thread's document title «Ida, mars» and the invitation's over-line still say only the month — the issue names the row and «I mars»; the thread's visible line, read first, now has the age. Not worth a second wording change in browser-tab text.
  - `[false]` `[reject]` (intent) EXPERIENCE says the age's text comes from the view while «I … · …» is joined in the frontend — the sentence says the age and its text; «I » was already frontend chrome, and the joiner adds no words.
  - `[false]` `[reject]` (intent) no NFR-8 draft — «{age} år» is the engine's existing pattern (calendar meta, year view); no new sentence or content text was added (Design Notes).

## Design Notes

Why an age and not the year: #348 and `deferred-work.md` ask for an age marker, never a four-digit year; the player thinks of the five years as ages 15-19 (the calendar heading's «16 år» comes first). Why not on new rows: the side column holds two items; a new row is this month, so its age is the header's, and the dot keeps its place. Why «·» in the thread: the calendar's meta already joins month-related facts with « · » («16 år · 2027»); it is not a new sentence, so no NFR-8 draft is needed.

## Verification

**Commands:**
- `cd backend && uv run pytest app/features/phone app/shared -q` -- green
- `uv run ruff check && uv run ruff format --check && uv run lint-imports` -- clean
- `cd frontend && npx vitest run src/features/phone src/app/(start)/mobil` -- green; `npm run typecheck`, `npm run lint`, `npm run api:check` -- clean
- `tests/test_seed.py` against a private Postgres -- fixtures current

**Database (fixtures, `test_seed.py`, openapi):** use only a private Postgres, never the `lifemode` compose project or its database (port 55432, the user's stack on 8080). Start one with `docker run -d --name meldingsalder-db -p 55491:5432 -e POSTGRES_USER=lifemode -e POSTGRES_PASSWORD=lifemode -e POSTGRES_DB=lifemode postgres:17`, run from `backend/` with `APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:55491/lifemode` (`python -m app.cli schema upgrade`, then `clear-game-data && seed && dump-view-fixtures`, and `openapi --output ../openapi.json`), and remove it afterwards with `docker rm -f meldingsalder-db`. Don't commit or push; the caller does.

## Auto Run Result

Status: done

**Summary:** every inbox row carries the player's age the month it arrived (`age`, `age_label` «16 år» from the shared `format_age`). An earlier row shows it under its month, a row new this month never does (its age is the calendar heading's; its dot shows until opened), and the thread's line reads «I mars · 16 år». Never a four-digit year. No new text ID: «{age} år» is the engine's existing pattern, now one helper used by the calendar, the year view's life bar and ending marker, and the phone.

**Files:**
- `backend/app/shared/engine/format.py` -- `format_age`.
- `backend/app/shared/engine/view.py` -- `calendar_for`'s meta uses it.
- `backend/app/features/year/engine/view.py` -- `LIFE_AGE` removed, `format_age` used (review patch; the Code Map had left it out of scope).
- `backend/app/features/phone/engine/view.py` -- `MessageRowView.age`, `age_label`, set in `_row`.
- `backend/app/features/phone/tests/test_phone.py`, `backend/app/shared/tests/test_engine.py` -- year 1 vs year 3, the January birthday (months 1, 12, 13, 60), an event copy, `format_age`, the calendar and row agreeing over months 1-60.
- `frontend/src/features/phone/MessageRow.tsx`, `Phone.module.css`, `Thread.tsx` -- show it; tests in `Inbox.test.tsx`, `Thread.test.tsx`; `envelopes.ts`' hand-built row.
- Generated: `openapi.json`, `schema.d.ts`, 10 view fixtures (only `age`, `age_label` added).
- Docs: DESIGN.md and EXPERIENCE.md «Message», ARCHITECTURE-SPINE.md (view data), `deferred-work.md` (#348 resolved).

**Review:** 15 findings from three layers plus a clean verification-gap layer: 7 patched (1 medium: the spine; 6 low: `LIFE_AGE`, the age agreement test, the birthday boundary tests, the docs' wording on an opened new row, the MessageRow comment, the regex), 8 rejected (see the triage log), none deferred.

**Follow-up review:** false. One medium patched, a one-line doc change; no unverified risk.

**Verification:** `uv run pytest app/features/year app/features/phone app/shared app/features/life` 1255 passed; ruff check/format and lint-imports (5 kept) clean. vitest phone, year and mobil 87 passed (the full suite, 1114, passed before the review patches); typecheck, lint, prettier and `api:check` clean. `tests/test_seed.py` 33 passed against a private Postgres (`meldingsalder-db`, port 55491, removed afterwards); the review patches change no view output.

**Residual risk:** the row layout («mar» over «16 år») was checked in jsdom only, not in a browser; Playwright's `phone.spec.ts` has no age assertion.
