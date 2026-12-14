---
title: 'gh-579: the crisis e2e runs both year-end branches on fixed seeded lives'
type: 'bugfix'
created: '2026-12-14'
status: 'ready-for-dev'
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
- [ ] `backend/app/features/life/seeds.py` -- add `CI_KRISE_I_DESEMBER`: `ignoring_crises` over `CI_HENDELSE_VALGT`, the eight events with `CI_EVENT_OPTIONS`, and 7 continues, from month 1 with `CI_CRISIS_MONTHS`. Targets: month 35, age 17, active, none, balance −11 680, savings 0. Add `CI_KRISE_I_JANUAR`: start, look, `gift(0)`, 3 continues, `choose(1)`, the events with options `(1, 1, 0, 2, 1, 0, 2, 0)`, and 8 continues. Targets: month 36, age 17, active, none, balance −358, savings 0. Add a comment on each that says why its month matters -- so both branches are fixed by a seed.
- [ ] `frontend/src/shared/test/fixtures/views/ci-krise-i-{desember,januar}.json` -- rebuild the backend, then `seed` and `dump-view-fixtures` in the container -- needed by `copySeededLife`.
- [ ] `frontend/e2e/krise.spec.ts` -- `Shown.calendar` gains `calendar_month` and `year`. `toHub` asserts `year_end === (active && none && calendar_month === 12)` and the h1 `${year} er over`. Add a test over both seeded lives: signup, `copySeededLife`, then the I/O rows, asserting the year-end branch was taken. Update the header -- to fix both branches.
- [ ] `README.md` -- two CI rows.
- [ ] `.docs/implementation-artifacts/spec-gh-579-krise-e2e-aarsslutt.md` -- Blind Hunter 2: change the verdict to "patched in spec-gh-579-krise-e2e-faste-liv", with the `copySeededLife` evidence.

**Acceptance Criteria:**
- Given the compose stack is seeded, when `krise.spec.ts` runs, then each seeded life takes its year-end branch (asserted, not left to chance), and the random test still passes.
- Given `uv run pytest tests/test_savings_cover.py tests/test_seed.py`, then both new users meet their targets and the fixtures equal a fresh dump.

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Verification

**Commands:**
- `cd backend && uv run pytest tests/test_savings_cover.py tests/test_seed.py -q` -- expected: pass
- `cd frontend && npx playwright test e2e/krise.spec.ts --project=chromium --project=firefox --project=webkit` -- expected: all pass
- `cd frontend && npm run typecheck && npx eslint e2e/krise.spec.ts && npx prettier --check e2e/krise.spec.ts` -- expected: clean
