---
title: 'gh-579: the crisis e2e runs both year-end branches on fixed seeded lives'
type: 'bugfix'
created: '2026-12-14'
status: 'done'
baseline_commit: '86ca96918475ba2a8e6d81dfadd45696100da96c'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/spec-gh-579-krise-e2e-aarsslutt.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** PR #582 (#579) adds `toHub()` to `frontend/e2e/krise.spec.ts`: it closes the year end when the crisis lands in December. A review of #582 found three gaps. First, the year-end branch only runs when a random seed happens to give December, and it has never run anywhere. Second, `toHub` trusts the API's `year_end` without checking it against the month, and it accepts any year in «YYYY er over». Third, the first spec rejected Blind Hunter 2 ("needs a new API"), but `copySeededLife` already gives e2e a fixed seed with no new API.

**Approach:** Add two CI seed users on `test-v1` and run the crisis path on each in a new e2e test, so both of `toHub`'s year-end branches run on every CI run:
- «ci-krise-i-januar»: band in December (year end before the CTA), crisis in January.
- «ci-krise-i-desember»: band in November, crisis in December (year end after the crisis end).

Tighten `toHub` so `year_end` must equal "active, nothing pending, calendar month 12", and the h1 must be `${calendar.year} er over`. Keep the random-seed test on the newest library as it is. Update Blind Hunter 2 in the first spec's triage log. #582 keeps «Closes #579»: with fixed lives, the fix is shown before merge, and that answers the review's tracking concern.

## Boundaries & Constraints

**Always:** CI users play stored actions on `test-v1` with `CI_SEED` (exact targets). Fixtures come from `dump-view-fixtures`, never by hand. Each life gets a README row.

**Never:** No app code changes. No new API or start override. No `clear-game-data` on the local database (a plain `seed` adds the new users).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Year end before the CTA | copy of «ci-krise-i-januar»: month 36, band `now`, `year_end` true | /hjem: «2028 er over» focused → «Fortsett» → «Hjem, desember» → sheet → January crisis step → ignore → end → «Fortsett» → hub with no year end | Wrong gate or year: focus assertion fails |
| Year end after the crisis end | copy of «ci-krise-i-desember»: month 35, band `now` | /hjem: hub → sheet → December crisis step → ignore → end → «Fortsett» → «2028 er over» → «Fortsett» → hub | same |
| Random life (existing test) | newest library, random seed | unchanged; `toHub` handles either month | `year_end` disagreeing with the month fails |

</frozen-after-approval>

## Code Map

- `backend/app/features/life/seeds.py` -- `CI_SCENARIOS`, `ignoring_crises`, `CI_CRISIS_MONTHS`, `CI_EVENT_OPTIONS`, `start/look/gift/choose/continues`. The new users go here, next to `ci-aarsslutt`.
- `backend/tests/test_savings_cover.py` -- replays every scenario with no DB and asserts targets. No change; it picks up new scenarios.
- `backend/tests/test_seed.py` -- fails when committed fixtures differ from a fresh dump. No change.
- `frontend/src/shared/test/fixtures/views/` -- `dump-view-fixtures` output. `copySeededLife` → `expectFreshSeededLife` needs `<name>.json` here.
- `frontend/e2e/helpers.ts` -- `copySeededLife(email, seeded)`. Reuse it as is (see `kortvarsel.spec.ts:97-103` for signup + copy).
- `frontend/e2e/krise.spec.ts` -- `toHub`, `checkEveryWidth`, `current`, the existing test.
- `README.md` -- «Testspillere» CI table (lines ~55-68).
- `.docs/implementation-artifacts/spec-gh-579-krise-e2e-aarsslutt.md` -- Review Triage Log, Blind Hunter 2.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/features/life/seeds.py` -- add `CI_KRISE_I_DESEMBER`: `ignoring_crises` over `CI_HENDELSE_VALGT`, the eight events with `CI_EVENT_OPTIONS`, and 7 continues, from month 1 with `CI_CRISIS_MONTHS`. Targets: month 35, age 17, active, none, balance −11 680, savings 0. Add `CI_KRISE_I_JANUAR`: start, look, `gift(0)`, 3 continues, `choose(1)`, the events with options `(1, 1, 0, 2, 1, 0, 2, 0)`, and 8 continues. Targets: month 36, age 17, active, none, balance −358, savings 0. Add a comment on each that says why its month matters -- so both branches are fixed by a seed.
- [x] `frontend/src/shared/test/fixtures/views/ci-krise-i-{desember,januar}.json` -- rebuild the backend, then `seed` and `dump-view-fixtures` in the container -- needed by `copySeededLife`.
- [x] `frontend/e2e/krise.spec.ts` -- `Shown.calendar` gains `calendar_month` and `year`. `toHub` asserts `year_end === (active && none && calendar_month === 12)` and the h1 `${year} er over`. Add a test over both seeded lives: signup, `copySeededLife`, then the I/O rows, asserting the year-end branch was taken. Update the header -- to fix both branches.
- [x] `README.md` -- two CI rows.
- [x] `.docs/implementation-artifacts/spec-gh-579-krise-e2e-aarsslutt.md` -- Blind Hunter 2: change the verdict to "patched in spec-gh-579-krise-e2e-faste-liv", with the `copySeededLife` evidence.

**Acceptance Criteria:**
- Given the compose stack is seeded, when `krise.spec.ts` runs, then each seeded life takes its year-end branch (asserted, not left to chance), and the random test still passes.
- Given `uv run pytest tests/test_savings_cover.py tests/test_seed.py`, then both new users meet their targets and the fixtures equal a fresh dump.

## Implementation Notes

- `backend/tests/kernel_order.txt` lists every seed scenario (`test_kernel.py`'s golden file), so it gains the two users; regenerated with `uv run python -m tests.test_kernel`.
- The fixtures: the compose stack was rebuilt (`docker compose up -d --build --wait`), and its start-up seed added the two users. `dump-view-fixtures` ran from `backend/` on the host, not in the container: README says the container has no `frontend/`. The local database's older CI lives (from before later engine changes) dumped other fixtures that differ; those were restored with `git checkout`, and only the two new files are kept. `test_seed.py` confirms all fixtures equal a fresh dump.
- `krise.spec.ts`: the path from the band to the hub after the crisis end is one function, `throughTheCrisis(page, month, widths)`, which returns whether the year end showed before the CTA and after the crisis end. The random test calls it with the width checks; the seeded test (one per life) without them, since the random test covers the widths, and asserts both flags with `toEqual`.
- Checked in a replay: «ci-krise-i-desember» at month 35 is November 2028 with the band `now` («Krise i desember …») and `year_end` false; «ci-krise-i-januar» at month 36 is December 2028 with the band `now` («Krise i januar 2029 …») and `year_end` true. Its life opens no crisis before month 37 (no `crisis_choice` is needed).

## Spec Change Log

## Review Triage Log

Three layers. Blind Hunter had 11 findings, Edge Case Hunter 1, and Verification Gap 0.

- Edge Case 1, the year-end h1 locator `${year} er over` has no `exact: true`, so Playwright matches a substring and an h1 like «12028 er over» passes. The earlier review had anchored this (first spec, Blind Hunter 7): **low, patched** with `exact: true`.
- Blind Hunter 1, the seeded tests never check the band's month: **false**. `throughTheCrisis` asserts `opened.calendar.month === month + 1` with `pending === "crisis_step"`, so a crisis that moved to another month fails at the CTA.
- Blind Hunter 2, the year end is checked only against the API's own year, but the matrix fixes «2028 er over»: **low, patched**. The seeded test now asserts `before.calendar.year === 2028`.
- Blind Hunter 3, the random test drops the `YearEnds` it gets back, which would help a later flake triage: **low, rejected**. This is extra diagnostics, not a defect. The seeded tests now pin both branches.
- Blind Hunter 4, `throughTheCrisis` doesn't assert the preconditions its docstring names: **false**. Both callers assert them (`playIntoDebt`, and the seeded test's three `expect`s).
- Blind Hunter 5, the header says "the second test" when the loop makes two tests: **low, patched** (reworded).
- Blind Hunter 6, `CI_KRISE_I_DESEMBER` copies `CI_SISTE`'s actions instead of deriving from them: **low, rejected**. Each life's targets are checked on its own in `test_savings_cover`, so a drift fails loudly. Deriving one from the other would mean a refactor of `ignoring_crises` offsets.
- Blind Hunter 7, `CI_KRISE_I_JANUAR` spells out `start(), look()` instead of using `*CI_GAVE`, and doesn't explain its option tuple or why it has no `ignoring_crises`: **low, patched** (`*CI_GAVE` and a comment).
- Blind Hunter 8, this spec doesn't record that the e2e ran: **rejected**. The fix would edit this build's spec; the verification is recorded when the build is presented.
- Blind Hunter 9, the fixtures task is ticked although the dump ran on the host: **rejected**. The fix would edit this build's spec, and Implementation Notes already records the deviation and why.
- Blind Hunter 10, the first spec's Implementation Notes still describe the old `toHub` and say a run may miss the December branch: **low, patched** with a note that points here.
- Blind Hunter 11, the CI seed time the two lives add isn't recorded: **maybe-false, rejected**. Two replays of 35–36 months against a 600 s limit would be low even if it were true. The CI log line «seed: finished in <n> s» settles it.
- Blind Hunter 12, months 35 and 36 are hard-coded in four places: **low, rejected**. A changed seed fails loudly in `test_savings_cover` and `test_seed`. Reading the months from the fixture would add indirection.

## Verification

**Commands:**
- `cd backend && uv run pytest tests/test_savings_cover.py tests/test_seed.py -q` -- expected: pass
- `cd frontend && npx playwright test e2e/krise.spec.ts --project=chromium --project=firefox --project=webkit` -- expected: all pass
- `cd frontend && npm run typecheck && npx eslint e2e/krise.spec.ts && npx prettier --check e2e/krise.spec.ts` -- expected: clean
