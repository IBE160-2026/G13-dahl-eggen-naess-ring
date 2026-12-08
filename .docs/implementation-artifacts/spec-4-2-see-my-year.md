---
title: 'Story 4.2: See my year'
type: 'feature'
created: '2026-12-08'
status: 'done'
baseline_commit: 'af08dc3667f45b0d2a7c6c788e9f02b597febaac'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-4-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The player can't see how their money went month by month, or what unlocks at which age. The year end and the timeline have no «Året ›» link to follow (UX surface 19, UX-DR30; FR-18; AD-9, AD-13, AD-17, AD-19; #123; tier Extension, #133).

**Approach:** The `year` part gets the year's money per month from one new ledger reader, the year so far, a life bar and the FR-18 unlock list. A new `/aaret` route draws them as the mockup's `V.aar`: a life bar, a diverging chart with an interest strip, ‹ › arrows, a three-figure detail, a table view and the unlock post-its. The timeline's «Året ›» and its month bar link to `/aaret`.

**Decisions:**
- `year.months` always has twelve entries for the open month's calendar year. Each entry is one of:
  - `null` for a later month.
  - `{open: true}` for the open month, from the running totals.
  - `{unknown: true}` for a past month with no `closed` row. It has no figures.
  - A closed month, from `ledger.closed`.
- A month with figures has in, out, tax, interest earned and interest charged. Each is a raw int plus a signed text from `format_signed_kroner`. The parts are left out until a screen needs them.
- `year.so_far` is `year_totals` (the one sum) with the same five figures. It also has `from_month_name` («mars») when an earlier month of the year is `unknown`, else null.
- After month 60 (`completed`) everything refers to game year 5. Month 60 counts as closed.
- The life bar has five ages (15-19), each with the months played (0-12), counting the open month. The engine computes it.
- The unlock list is `unlock_rows(config, goal)` in table order. Each row has its name (teaser text `name.<option>`), age, «fra N år», the price and its text when it has one, and `open` (row month ≤ open month).
- The chart and the table show in, out and interest earned. A selected month is announced as «<Month>: inn …, ut …, rente …» through `announce()`. There is no `role="status"`. EXPERIENCE's «Year chart» row is updated to say so (AD-19 wins).
- The arrows step only through months with figures. They take the locked look at the first such month and at the open month. The page opens on the open month. On an `unknown` month the bar column reads «Ingen tall» and is inert.
- `/aaret` works like `/penger`: under a full-screen gate it sends the player to `/hjem`. A back link goes to `/hjem`. The h1 is the calendar's `meta` («16 år · 2027»). The page title is «Året».
- The chrome copy is a draft for the group, listed in #291:
  - «Hele livet i spillet», «Pengene dine i år», «Låses opp etter hvert».
  - «Ingen tall», «Åpent nå», «Vis som tabell».
  - «Året så langt» and «, fra <month>».

## Boundaries & Constraints

**Always:**
- The engine computes every figure (AD-13). The frontend uses the raw ints only for bar lengths and the step order.
- `year` imports only `app.shared`. Summing stays in `ledger.py`.
- Money colours are marks, never text colours. Every amount has a sign and a word (DESIGN).
- New view fields go into `openapi.json`, `schema.d.ts` and the dumped fixtures.

**Never:**
- No new state fields, no state-schema bump, no new endpoint.
- No recap, ending or year-end changes beyond the timeline link.
- No future draws or unknown figures shown. No device-clock logic.
- No second live region.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| December | `ci-aarsslutt` (month 12) | 11 closed months and December `open`; so far = year-end chips | N/A |
| January | month 13 | entry 1 `open`, 2-12 null; life bar 15: 12, 16: 1 | N/A |
| Upgraded mid-year | month 7, `closed` holds only month 5 | months 1-4 and 6 `unknown`, 5 closed, 7 open; so far counts 5 and 7, `from_month_name` «mai» | N/A |
| Completed | month 60, `completed` | months 49-60 closed, none open; life bar full | N/A |
| Goal not experience | goal 1 | unlock list has no experience row | N/A |
| Full-screen gate | life-goal or gift step | `/aaret` goes to `/hjem` | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/shared/engine/ledger.py`:
  - `year_totals` (375) and `_first_of_year` (370) are reused as they are.
  - Add `year_months(state, month)`, which returns 12 × (game month, kind, totals | None).
- `backend/app/features/year/engine/view.py`:
  - `YearPart` and `build_year` gain `months`, `so_far`, `life` and `unlocks`.
  - `end` stays as it is. Mirror `YearChip` for the figure model.
- `backend/app/shared/engine/view.py`:
  - Reuse `MONTH_NAMES` and `MONTH_LABELS` (62), `calendar_for` (385), `TEASER_TEXTS` and `TEASER_AGE` (88-90).
  - `_unlock_teaser` (328) is the row-to-view pattern.
- `backend/app/shared/engine/unlocks.py` -- `unlock_rows`; `ConfigFigures.unlock_price(row)`.
- `backend/app/shared/engine/format.py` -- `format_signed_kroner`.
- `backend/tests/test_year_end.py` is the play-through pattern. Slice tests may not import other slices.
- `backend/app/features/year/tests/test_year_view.py` -- the stub-kernel test.
- `backend/app/features/life/seeds.py` -- `ci-aarsslutt` and `ci-siste`. After the change, rerun `dump-view-fixtures` and regenerate `openapi.json`.
- `frontend/src/app/(start)/penger/{page,BankStatus}.tsx` -- the area-route pattern: load, the gate redirect and `FocusManager`.
- `frontend/src/shared/ui/Timeline/Timeline.tsx` -- `yearHref` exists. Add the hidden bar link (mockup line 613).
- The timeline gets `yearHref="/aaret"` in three places; the inert timelines (event, gift) stay as they are:
  - `Hub.tsx:85`
  - `YearEndScreen.tsx:42`
  - `ResultView.tsx:58`
- `frontend/src/shared/ui/LiveRegion/announce.ts` -- `announce()`.
- `frontend/src/features/year/YearEndScreen.*` -- the slice's frontend folder.
- Mockup `.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/mockups/index.html`:
  - `V.aar` at 797-835 is the layout and the copy.
  - Read its CSS for `.life`, `.chart`, `.col`, `.rate-strip`, `.mstep`, `.detail` and `.notes-grid`.
- `frontend/e2e/year-end.spec.ts` and `penger.spec.ts` -- the e2e patterns (sign up, play, axe, widths).

## Tasks & Acceptance

**Execution:**
- [x] `ledger.py` -- `year_months` with closed, open, unknown and later; the docstring names it beside `year_totals` -- one place reads month totals.
- [x] `features/year/engine/view.py`, `tests/test_year_view.py`, `backend/tests/test_year_months.py` (new) -- the figures, `so_far`, `life` and `unlocks`, with tests for every matrix row -- the engine computes the whole screen.
- [x] `seeds.py` fixtures, `openapi.json`, `schema.d.ts`, `kernel_order.txt` if it changes -- the contracts stay true.
- [x] `frontend/src/app/(start)/aaret/{page.tsx,YearStatus.tsx}`, `features/year/{YearScreen,YearChart}.tsx` with CSS and tests -- the screen. Read the `dataviz` skill before writing the chart.
- [x] `Timeline.tsx` (bar link), `Hub.tsx`, `YearEndScreen.tsx`, `ResultView.tsx` with their tests -- the «Året ›» links.
- [x] `frontend/e2e/aaret.spec.ts` -- from «Året ›» on the hub: the h1 has focus, the arrows step and announce, the table opens. Also axe, no horizontal scroll at the four widths, and one live region.
- [x] `EXPERIENCE.md` (Year chart row), `SOLUTION-DESIGN.md:235` (no parts yet), `epics.md` Story 4.2 note -- the sources match the build.

**Acceptance Criteria:**
- Given the hub, when I press «Året ›», then `/aaret` opens with focus on its h1, and «Tilbake» returns to `/hjem`.
- Given the chart, when I press a month or an arrow, then the detail shows its three figures and `announce()` reads them once.
- Given a later month, when I try to pick it, then nothing happens (it isn't a button, and the arrow is locked).
- Given the table view, when I open it, then it lists the same figures for every month with figures.

## Design Notes

The chart is a CSS flex row of 12 columns, with no chart library. Up bars scale to the year's largest `in` and down bars to the largest `out`. The interest strip has its own max. The heights are computed from the raw ints in the frontend, which is allowed: they are layout, not figures. Each column with figures is a `<button aria-pressed>` whose accessible name holds the month and its three texts. As built the name is visually hidden text in the button, not `aria-label`: axe flags `label-content-name-mismatch` because the visible «jan» (or «j» below 360 px) is no word of «Januar: inn …». Below 420 px the chart takes the card's padding with no gaps, so each column stays 24 px wide at 320 px (axe `target-size`).

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache && uv run python -m app.cli content check` -- clean
- `cd backend && APP_ENV=ci DATABASE_URL=… uv run pytest` -- all pass
- `cd frontend && npm run lint && npm run format:check && npm run stylelint && npm run typecheck && npm run tokens:check && npm run api:check && npm test` -- clean
- `cd frontend && npm run e2e` (compose stack up) -- `aaret.spec.ts` passes in three browsers

## Review Triage Log

| # | Layer | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|---|
| 1 | verification-gap | No test reads the chart's bar heights; a sign or scale slip would empty the chart | medium | `YearChart.test.tsx`, `YearScreen.test.tsx` and `aaret.spec.ts` assert text, names and ARIA only; no `style.height` read | patch |
| 2 | blind | `from_month_name` names the first known month even when the gap is mid-year | false | `close_month` appends every month since Story 2.6; only months before that are missing, so `unknown` months are always a prefix of the year | reject |
| 3 | blind | Module docstring says every text is from the library, but `LIFE_AGE`/`LIFE_MONTHS` are hardcoded | false | That sentence sits in the year-end paragraph and is about the year end; `/aaret`'s paragraph makes no such claim, and `TEASER_AGE` is the existing engine-constant precedent | reject |
| 4 | blind | 12 and 5 hardcoded instead of `MONTHS_PER_YEAR`; no `minItems` in openapi | low | No named caller diverges; `_first_of_year` uses 12 too | reject |
| 5 | blind | Tax and interest charged are sent but never shown | false | The frozen Decisions send five figures and show three (in, out, interest earned) | reject |
| 6 | blind | The table drops `unknown` months and has no caption | false | The AC lists "every month with figures"; the unnamed table passes axe at all widths | reject |
| 7 | blind | The pressed month is invisible in forced colors | low | `.col[aria-pressed]` uses only `box-shadow` and a background, both overridden in forced colors; a one-rule fix | patch |
| 8 | blind | The 24px month target is unchecked at 320px | false | The e2e runs axe (with `target-size`) at all four widths, 320 included | reject |
| 9 | blind | The bar link hides the month list and `aria-current` from screen readers | false | The spec's Code Map asks for the hidden bar link (mockup 613); the heading and «Året ›» name the current month | reject |
| 10 | blind | The failure state has no way out | low | The same as `/penger`'s `BankStatus`; a non-401 refusal on GET is rare and the fix adds UI | reject |
| 11 | blind | Året isn't rendered under the result or event gate in tests | low | `gateFor.test.ts` covers `FULL_SCREEN_GATES`; only start and setup redirect | reject |
| 12 | blind | `/hjem` is duplicated between `YearScreen` and `HJEM_HREF` | false | No named drift; `/hjem` is the app's fixed root | reject |
| 13 | blind | `midYear()` puts February's entry in May's slot | low | `YearChart.test.tsx` `midYear()` uses `YEAR.months[1]` unchanged at index 4; a direct fixture correction | patch |
| 14 | blind | The h1 doesn't say «Året»; magic index 9 in a backend test | false | The frozen Decisions make the h1 the calendar's `meta`; the index is the FR-18 table order | reject |
| 15 | edge-case | Every month unknown and none with figures gives a null `from_month_name` | false | The open month always has running totals (`ledger.month` is opened at start and kept; the setup-step test shows it `open`) | reject |
| 16 | edge-case | Out, tax and interest charged at 0 read «+0 kr» | low | `format_signed_kroner(0)` is «+0 kr» by its docstring, and the frozen Decisions name it; changing it edits the spec, so it goes to the group as a copy question | reject |
| 17 | edge-case | A stale `picked` index survives an envelope refresh | false | The index is the calendar position, and `steps.includes(picked)` drops it when the new year has no such month | reject |
| 18 | edge-case | No month with figures leaves the chart empty | false | Unreachable for the same reason as #15 | reject |
| 19 | edge-case | `null` `from_month_name` when months are unknown but none has figures | false | Unreachable for the same reason as #15 | reject |
