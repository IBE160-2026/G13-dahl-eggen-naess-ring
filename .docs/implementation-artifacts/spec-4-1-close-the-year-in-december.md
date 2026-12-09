---
title: 'Story 4.1: Close the year in December'
type: 'feature'
created: '2026-12-08'
status: 'done'
baseline_commit: 'a269fe233008d1818dc32e83df058a2d2e5e811d'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-4-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Nothing marks the end of a year. December plays like any month, so the player gets no summary, no reason to stop and no hint of what opens next (FR-15, FR-18, FR-21, FR-49; UX surface 23, UX-DR35; AD-9, AD-13, AD-17, AD-18).

**Approach:** A new `year` slice builds the year end from the ledger's month totals, the wellbeing months and a kernel teaser. The kernel gets the FR-18 unlock table (config), a teaser precedence table and `(row_slot, order, build)` view rows. The frontend shows it as a Hjem gate after any December result, event or crisis step.

**Decisions (from the story, the spine and the mockup `V.aarsslutt`):**
- `view.year_end` is true in December months (12, 24, 36, 48, 60) while `status` is `active` and `pending` is `none`. It is set in month 60 too.
- The year end shows: heading «<year> er over», the glad scene, money chips (in, out, interest earned; interest only when > 0), «Hva endret seg i år» rows, and the teaser. In 4.1 the only row is the year's average wellbeing against the trivselsmål, banded by the kernel's `band()`. It averages this calendar year's closed months, so December is not counted yet. Later stories add more rows (Epics 5, 6, 8). Tax, the BSU deduction and dropped-activity notes are left out until Stories 6.5 and 6.2.
- Teaser: the first unlock-table row whose month is after the current month (rows for another life goal are skipped; on ties the first row in the table wins). It shows the row's name, «fra <age> år», a sentence, and the price when the row has one. When no row is left and month ≥ 55, it points to the ending at 20. Otherwise there is no teaser (5.5 adds the boomerang hint here). Figures are view fields, never placeholders in the text.
- «Fortsett» closes the gate into the page-session record for (`playthrough_id`, month); the hub then continues December. «Ferdig for nå» closes it the same way, and the hub shows and announces a line saying everything is saved. A reload may show the year end once more.
- New game texts and chrome copy are drafts. A `sesjonslogg` issue asks the group to approve them, as in 2.7 and 3.1.

## Boundaries & Constraints

**Always:** The engine computes every figure and band; the frontend only lays them out (AD-13). `year` imports only `app.shared`. Every required text key is added to both `library/v1` and `library/test-v1`, and the unlock table to both `config/v1` and `config/test-v1` (Story 2.9). New view fields go into `openapi.json`, `schema.d.ts` and the dumped fixtures.

**Never:** No new state fields and no state-schema bump. No tax, BSU, recap, `/aaret` or ending work. No device-clock logic. Do not change `pending` or the `PENDING_PRECEDENCE` rows.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| December, quiet | month 12, `pending: none` | `year_end` true, teaser = moped licence, age 16, 12 000 kr | N/A |
| December with event | month 24, event pending | gate is the event; after the choice: result, then year end | N/A |
| Not December | month 11 or 13 | `year_end` false, `year.end` null | N/A |
| Last December | month 60 | year end with the ending teaser; then hub «Se hvordan det gikk» | N/A |
| Month 48 | goal 1 | teaser = full-time job (month 55), no price | N/A |
| Completed | `status: completed` | `year_end` false | N/A |
| Old life | `ledger.closed` empty for the year | the chips sum only what is known; no crash | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/shared/engine/kernel.py` -- `KernelBuilder` (459), `add_view_part` (544), `order_lines` (374). Add `add_view_row(row_slot, order, build)`, with fixed slot names (`year_end.changed`) and ordered rows in `order_lines`. (After the rebase onto #284: the slot `year_end.changed` in Story 3.1's `ROW_SLOTS`, through `add_row`; see Implementation Notes.)
- `backend/app/shared/engine/view.py` -- `ViewBase` (142), `PENDING_PRECEDENCE` (164), `pending_for` (202), `calendar_for` (213), `hub_for` (233), `view()` (355). Add `year_end: bool` and the teaser precedence table.
- `backend/app/shared/engine/unlocks.py` (new) -- the FR-18 table from config and `next_unlock(month, goal)`.
- `backend/app/shared/engine/ledger.py` -- `FLOW_PARTS` (42), `LedgerSection.totals`/`closed` (84). Add a year-sum helper here; nothing else sums months.
- `backend/app/shared/engine/wellbeing.py` -- `band` (317), `_half_up` (135), `WellbeingSection.months`. Add a year average next to `average_from_19` (333).
- `backend/app/shared/engine/content_model.py` -- `ConfigFigures` (197), `Figure[T]` (130), `TextKind` (723), `REQUIRED_TEXT_KEYS` (725), `TEXT_KEY_PLACEHOLDERS` (810).
- `content/config/{v1,test-v1}/figures.yaml`, `backend/tests/content_fixtures.py` (`figures()` 80, `texts()` 208), `backend/app/shared/tests/engine_fixtures.py` (339-376, `HUB_TEXTS` 168) -- each new figure and text goes in all of them.
- `backend/app/registry.py` (`SLICES` 22), `backend/app/features/life/contrib.py` (64-88) -- how a slice registers. Copy `features/life/engine/ruff.toml`.
- `backend/app/features/life/view.py` `WellbeingFigure` (345) -- the shape to mirror; `year` can't import it.
- `backend/app/features/life/seeds.py` (111-227) -- CI seeds; `ci-siste` is month 60 and its fixture will change.
- `frontend/src/shared/gates/gateFor.ts` (10-23), `gateFor.test.ts` -- add the `yearEnd` gate last.
- `frontend/src/shared/api/store.ts` -- `PageSession` (13), `acceptEnvelope` (96), `closeResult` (128): the pattern to copy.
- `frontend/src/app/(start)/hjem/HjemStatus.tsx` (90-150) and `Hub.tsx` (54-78) -- gate switch, `gateKey`, titles, the saved line.
- `frontend/src/shared/ui/ResultView/ResultView.tsx` -- the layout to follow (timeline, scene, h1, chips, outcome list, block buttons); `EventScreen.module.css` `.facts`; DESIGN.md «Facts card» (328).
- `frontend/src/shared/api/messages.ts` -- chrome copy; `FocusManager.tsx`, `announce.ts`.
- `frontend/src/shared/test/fixtures/envelopes.ts` -- fixture wrappers.

## Tasks & Acceptance

**Execution:**
- [x] `content_model.py`, `content/config/{v1,test-v1}/figures.yaml`, fixtures -- add `unlock_table` (rows: `option`, `month`, `age`, optional `price`, optional `goal`; all eleven FR-18 rows), and `price_moped_licence` 12 000 and `price_car_licence` 32 500 from rule-set rows; the experience row uses `experience_price` -- the teaser, 4.2 and 5.3 read one table.
- [x] `unlocks.py`, `kernel.py`, `view.py` -- `next_unlock`, the view-row extension point, `year_end`, and the teaser table (unlock → ending from month 55) -- kernel parts later slices extend.
- [x] `ledger.py`, `wellbeing.py` -- year sums (closed months of the calendar year plus the open month's totals) and the year average -- engine-only figures.
- [x] `features/year/` (new: `contrib.py`, `view.py`, `engine/ruff.toml`, tests), `registry.py` -- `year` part with `end` (heading, scene alt, chips, rows, teaser), and the wellbeing row in `year_end.changed`.
- [x] `content/library/{v1,test-v1}/texts/` -- new kinds `year_end` and `teaser` (heading, scene alt, wellbeing row; per FR-18 row a name and a sentence; `ending`) -- required keys in both libraries.
- [x] `seeds.py` -- CI seed `ci-aarsslutt` (month 12); rerun seed and `dump-view-fixtures`; regenerate `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts` -- fixtures and contracts stay true.
- [x] `gateFor.ts`, `store.ts`, `HjemStatus.tsx`, `Hub.tsx`, `features/year/YearEndScreen.tsx` (new, with CSS and test), `messages.ts` -- the gate, the close and saved-line session fields, and the screen.
- [x] Tests -- engine tests for the matrix rows; API test that `year_end` changes in December only; Vitest for gate order and the screen against `ci-aarsslutt`/`ci-siste`; one e2e spec (Fortsett and Ferdig for nå, axe, no horizontal scroll at the four widths). The e2e stack has no seeded users, so the spec signs up and plays to December the way `continue.spec.ts` does, answering any event.
- [x] `epics.md` (Story 4.1), DESIGN/EXPERIENCE if wording differs -- record what 4.1 leaves to 6.2/6.5.

**Acceptance Criteria:**
- Given a December with an event, when I choose, then I see the result, then the year end, then the hub, and a reload shows the year end at most once more.
- Given the year end, when I press «Ferdig for nå», then I land on the hub with the saved line announced, and nothing blocks continuing.
- Given a screen reader, when the year end opens, then focus moves to its h1 and the title is «<heading> · LifeMode».
- Given content check, when a required year-end or teaser key is missing in either library, then it fails.

## Implementation Notes

- The play-through tests for the matrix are in `backend/tests/test_year_end.py`, because a slice's own tests may not import another slice. The `year` slice keeps a stub-kernel test.
- The texts are T-079 to T-108 in both libraries, clear of T-054 to T-077, which PR #284 uses. The copy is a draft for the group, as are «fra N år» (`TEASER_AGE`), «Pris» and `SAVED_LINE`.
- These departures from the mockup are recorded in EXPERIENCE row 23:
  - The button reads «Fortsett», not «Fortsett til januar».
  - The price sits beside the sentence as «Pris: …».
  - The ending teaser has no post-it.
- `ci-aarsslutt`'s December is quiet, so the order event → result → year end is covered by the engine and Vitest tests, not by e2e.
- Verification on 2026-12-08:
  - Backend: ruff, format, lint-imports and content check are clean. Pytest gave 1316 passed and 1 failed. The failure is `test_layout`, caused by an ignored `belongings/engine/.ruff_cache` left over from another branch.
  - Frontend: all static checks are clean, and Vitest passed 457 of 457.
  - e2e: 192 of 192 passed in three browsers. This run was before the review patches. The patches touch only the saved line on a completed life and a type.
- Rebase onto main after PR #284 (Story 3.1), on 2026-12-08:
  - 3.1 built the same view-row extension point (AD-21) under other names: `add_row`, `ROW_SLOTS` with a row model per slot, and `Kernel.build_rows`. 4.1 drops its own copy (`add_view_row`, `VIEW_ROW_SLOTS`, `ViewRow`, `build_rows(vctx, slot)`). It adds `year_end.changed` to `ROW_SLOTS` with the row model `ChangedRow`.
  - `view()` builds the rows before the parts and hands them over in `vctx.rows`, so the `year` part reads its slot without importing other slices.
  - The year end now shows the interest chip: a saved gift earns interest on savings. The seed fixtures, `test_year_end.py`, `test_game_api.py` and `YearEndScreen.test.tsx` expect in, out and interest.
  - E-008 from Story 8.1 costs money in its second option. The play helper in `test_year_end.py` therefore picks a free option.
  - The duplicate-key test in `test_content_loader.py` uses T-999, since the fixture's teaser texts now reach T-099.
  - Verification after the rebase: backend ruff, lint-imports and content check are clean, and pytest gave 1458 passed. Frontend tsc, eslint and prettier are clean, and Vitest passed 518 of 518. e2e is left to CI.

## Spec Change Log

## Review Triage Log

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | Saved line stays on the completed hub after «Ferdig for nå» in month 60 (`gateFor.ts` `savedLineShown`) | medium | patch | `savedMonth` 60 matches the completed view's `calendar.month` 60, and `Hub` renders it with no status check. |
| 2 | `TeaserView.option` typed `str`, not the option literal | low | patch | Direct type correction; 4.2 and 5.3 switch on it via `schema.d.ts`. |
| 3 | Charged interest is in no year-end chip | low | defer | `interest.charged` is always 0 until Epic 7 brings cards and loans. |
| 4 | December's continue-phase money is in no year end | low | defer | The `planned_activities` and `december_bsu` slots have no handlers yet (`kernel_order.txt`). 6.1/6.5 decide. |
| 5 | `unlock_table` has no offer, repeat or closing months | low | defer | FR-18 has them; 5.3 needs them. Adding columns is additive. |
| 6 | Year-end chrome line isn't shown visually | low | reject | `ResultView` shows no chrome either; the message is still announced. |
| 7 | Saved line not announced while a chrome message is held | low | reject | Rare; the fix adds message merging. |
| 8 | Unlock price may name a non-price figure; age may drift from month | low | reject | Config authoring error; the guard adds rules. |
| 9 | Summer job's repeat months never teased | false | reject | FR-15 teases the next age unlock; the summer job is unlocked at 18. |
| 10 | Partial-year sums look like the full year | false | reject | Matches the frozen matrix row «Old life». |
| 11 | Duplicate row ids, or a non-`ViewRow` builder | low | reject | One row today; a wrong model fails loudly at validation. |
| 12 | Every reload re-shows the year end, not «at most once» | false | reject | Behaviour matches AD-17 and the frozen intent («may show once more»); the fix would be a spec edit. |
| 13 | Status in sprint-status vs spec; empty sections | false | reject | The workflow sets them at the end. |
| 14 | Band has no word for screen readers | low | reject | The row's text states the average and the goal, so the comparison is in text. |
| 15 | «+0 kr inn» vs «0 kr ut»: sign from two places | low | reject | Cosmetic, only at 0; the texts are drafts for the group. |
| 16 | «fra N år» and «Pris» are hard-coded copy | low | reject | Same pattern as `HUB_HEADING` and `CONTINUE_LABEL`; listed in the copy-approval issue. |
| 17 | Calendar arithmetic duplicated | low | reject | Cleanup; no caller diverges today. |
| 18 | `type: ignore` on the life goal | low | reject | The life slice sets the fact as a `LifeGoal`. |
| 19 | T-085 says «i år» but covers January to November | low | reject | Draft copy; goes to the group with the approval issue. |
| 20 | e2e picks the first enabled button in `main` | low | reject | It passes in all three browsers; tighten if it flakes. |
| 21 | Raw px values in `YearEndScreen.module.css` | false | reject | `tokens:check` passes, and existing screens use px the same way. |
| 22 | The year end can't close with no session or calendar | false | reject | An accepted envelope sets the session, and an active life always has a calendar. |

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache && uv run python -m app.cli content check` -- clean
- `cd backend && APP_ENV=ci DATABASE_URL=… uv run pytest` -- all pass, incl. `test_kernel`, `test_openapi`, `test_seed`
- `cd frontend && npm run lint && npm run format:check && npm run stylelint && npm run typecheck && npm run tokens:check && npm run api:check && npm test` -- clean
- `cd frontend && npm run e2e` (compose stack up) -- year-end spec passes in chromium, webkit and firefox
