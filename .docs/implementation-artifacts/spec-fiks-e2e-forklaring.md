---
title: 'Fiks #427: e2e and axe for «Forenklet», Om tallene, «Tidligere valg» and «Hva kommer neste måned»'
type: 'chore'
created: '2026-12-12'
status: 'done'
baseline_revision: '63d6637713dae88a2ab95e8b0bc63b3962f368fd'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/spec-9-2-see-when-an-earlier-choice-comes-back.md'
  - '{project-root}/.docs/implementation-artifacts/spec-9-3-read-what-the-game-simplifies.md'
  - '{project-root}/.docs/implementation-artifacts/spec-9-4-see-what-s-coming-next-month.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** Stories 9.2, 9.3 and 9.4 are only covered by unit tests (#427). Nobody has seen the «Forenklet» note (`role="note"`), `/om-tallene`, the «Tidligere valg» note or the bank's «Hva kommer neste måned» in a browser, and axe has never run on them on purpose. No seeded user waits on an arrived boomerang follow-up, so the event-gate and result forms of «Tidligere valg» can't be reached by copying a seeded life.

**Approach:** One new CI seed user, `ci-oppfolger`, played through the pipeline on `test-v1` like the other CI users: October of the first year, with E-007 «Jonas gjør opp» waiting as the follow-up of July's E-006 «Låne Jonas pengene». One new Playwright spec, `frontend/e2e/forklaring.spec.ts`, plays on copies of seeded lives (`copySeededLife`, #339) and checks the four surfaces in all three browsers, with axe, horizontal scroll and the one live region at every width. Cites FR-36, FR-37, FR-40, FR-43, FR-57, NFR-1, NFR-2, NFR-6, AD-9, AD-13, AD-14, AD-20, UX-DR15, UX-DR23, UX-DR28 and UX-DR39.

Decisions (2026-12-12, made by the unattended run):
- **A cost run needs no new seed.** Since Story 10.5 the month-59 users `ci-slutt-*` have monthly costs from earlier choices (four «Tidligere valg» bank rows) and a filled «Hva kommer neste måned» (tax, mobile, ticket, costs and the spending note). The e2e copies `ci-slutt-ikke-naadd`. The issue predates 10.5.
- **The follow-up gets a seed, not a psql write.** `prepareEvent` could store E-007 as the month's event, but the note needs the `follow_ups` item and the opener's choice record, which only real play makes (AD-9, F10). `ci-oppfolger` replays `CI_HENDELSE_VALGT`, three continues, «Låne Jonas pengene» and three continues, so the kernel itself schedules and delivers the follow-up.
- **Texts and amounts are read from the API's view**, never typed into the test, except the client's own chrome (`Skjønner`, `Hva kommer neste måned`, `Om tallene`).
- **`nfr-7-coverage.md` is not changed.** It lists refusals and their tests; no row is about these surfaces, and the new spec adds no refusal test. The «Skjønner» error path (offline) is already a Vitest case.

## Boundaries & Constraints

**Always:**
- The seed plays only through the pipeline (AD-4); its targets are exact (CI user). `kernel_order.txt` and the view fixtures are regenerated, never hand-edited.
- The e2e writes state only by `copySeededLife`. Each test signs up its own user.
- Every surface is checked with `expectNoSeriousAxeFindings`, `expectNoHorizontalScroll` and `expectOneLiveRegion` at 320/390/900/1280.

**Never:**
- No change to `kernel.py`, `manifest.yaml`, tuning figures or any `content/library/v1` text or figure. No new player text.
- No edits to the files of the parallel branches (`work/explain/year` view code for #415, the experience purchase for #382) or to `helpers.ts`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Forenklet on the hub | copy of `ci-stille`, /hjem | `role="note"` named «Forenklet» with the first unseen hub disclosure's text; axe clean | N/A |
| Skjønner | click it | the next hub disclosure is the note; focus on the (i) named «Forenklet: <title>»; a reload keeps it seen | N/A |
| The (i) sheet | open it | dialog «Forenklet» with the seen text and the pointer to Om tallene; axe clean | N/A |
| Om tallene | Meny → «Om tallene» | h1 «Om tallene», the API's groups as h2 and every item as a `<details>`; one opened shows its text; axe clean | N/A |
| Follow-up arrives | copy of `ci-oppfolger`, /hjem | event gate «Jonas gjør opp» with the note «Tidligere valg: <view's sentence>» | N/A |
| Follow-up answered | «Ta imot pengene» | the result shows the same note; the bank's «Penger inn» row shows it compact | N/A |
| Nothing next month | the bank in October | «Hva kommer neste måned» opens to the engine's empty line | N/A |
| Cost run | copy of `ci-slutt-ikke-naadd`, /penger | one compact note per noted row, as the view says; the closed row opens in place with every row, the total and the note | N/A |

</intent-contract>

## Code Map

- `backend/app/features/life/seeds.py` -- CI scenarios; add `CI_OPPFOLGER` and the `ci-oppfolger` scenario (seed 28, `test-v1`).
- `backend/tests/kernel_order.txt` -- generated (`uv run python -m tests.test_kernel`).
- `frontend/src/shared/test/fixtures/views/ci-oppfolger.json` -- generated by `app.cli dump-view-fixtures` against a scratch DB; `backend/tests/test_seed.py::test_the_committed_view_fixtures_equal_a_fresh_dump` checks it.
- `frontend/e2e/helpers.ts` -- `copySeededLife`, `WIDTHS`, axe, scroll and live-region checks (read-only).
- `frontend/e2e/endings.spec.ts`, `event.spec.ts`, `penger.spec.ts` -- patterns: sign-up through the API, `checkEveryWidth`, `watchRequests`.
- `frontend/src/shared/ui/Disclosure/Disclosure.tsx` -- `DisclosureNote` (`role="note"`, `aria-labelledby` the label, `data-disclosure`), `DisclosureInfo` (aria-label `label: titles`), sheet.
- `frontend/src/features/explain/AboutNumbers.tsx` -- `/om-tallene`: h1, groups as `<section aria-labelledby>` + h2, `<details data-disclosure>`.
- `frontend/src/shared/ui/PastChoiceNote/PastChoiceNote.tsx` -- `<p data-note="past-choice">` with the label, a hidden «: » and the sentence; `compact` on bank rows.
- `frontend/src/features/explain/UpcomingCosts.tsx`, `shared/ui/ClosedRow/ClosedRow.tsx` -- the bank's closed row; button «Hva kommer neste måned» with `aria-expanded`/`aria-controls`.
- `README.md` «Testspillere» -- the CI user table.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/features/life/seeds.py` -- add `ci-oppfolger` -- the follow-up state for the e2e.
- [x] `backend/tests/kernel_order.txt`, `frontend/src/shared/test/fixtures/views/ci-oppfolger.json` -- regenerate.
- [x] `frontend/e2e/forklaring.spec.ts` -- three tests: «Forenklet» and Om tallene (`ci-stille`); «Tidligere valg» on a follow-up and the empty upcoming row (`ci-oppfolger`); a cost run's notes and upcoming costs (`ci-slutt-ikke-naadd`).
- [x] `README.md` -- the new CI user's row.
- [x] `frontend/e2e/manual-checks.md` -- if it lists these surfaces as unchecked in a browser, point to the spec. (It doesn't: no change.)

**Acceptance Criteria:**
- Given the compose stack seeded, when `npx playwright test e2e/forklaring.spec.ts` runs in Chromium, WebKit and Firefox, then every test passes.
- Given a fresh seed, when `test_seed.py` and `test_savings_cover.py` run, then `ci-oppfolger` meets its targets and its fixture equals a fresh dump.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
Layers: intent-alignment (IA, 6 divergences counted as findings), verification-gap (VG, 0 gaps, 3 other findings), edge-case-hunter (EC, 3), blind-hunter (BH, 9). Implementation was done in this session, not by a separate implementation subagent (the run's rules say to do the whole job in one session).
- verdicts: 21 findings — high 0, medium 0, low 17, false 4, maybe-false 0
- findings:
  - `low` `reject` IA: the labels «Forenklet» and «Tidligere valg» are read from the API, never asserted as literals — Intended: the e2e checks that the browser shows what the view sends; the texts themselves are pinned by the backend and Vitest tests of 9.2 and 9.3 and by the committed view fixtures.
  - `low` `patch` IA: «Forenklet» is only asserted on the hub — Test 3 now asserts the bank's own note (first unseen bank disclosure, not live). Plan, job, recap, crisis and ending are left out: the component is the same and their Vitest tests cover each placement.
  - `false` `reject` IA: axe runs on the whole page, not on `role="note"` — the note is on the page while axe runs at every width, so axe checks it; serious/critical is the project's rule for every e2e.
  - `false` `reject` IA: `PastChoiceNote` has no `role="note"` — by design (spec 9.2): a `<p>` read as «Tidligere valg: <sentence>»; the issue's `role="note"` is the «Forenklet» card.
  - `low` `patch` IA: test 2 types E-007's option, result heading and amount — now read from the view (`event.heading`, `event.options[0].text`, `results[-1].heading`, the noted bank entry's text and `amount_text`).
  - `low` `reject` IA: nothing asserts the visual design — out of the e2e's reach; DESIGN is checked by the Vitest/CSS reviews of 9.2-9.4.
  - `low` `patch` VG: the header claims every text comes from the view — same group as the row above; the header now names the chrome that is written in the test.
  - `low` `reject` VG: test 3 checks the notes' order, not which row holds each — `BankStatus.test.tsx` checks placement per row; the order check already fails on a note on the wrong row in most cases.
  - `low` `reject` VG: no seeded upcoming balance row, so `...balances` is always empty — no seed has a card balance next month; `UpcomingCosts.test.tsx` covers it.
  - `low` `patch` EC: the (i)'s regex is built from the label unescaped — replaced by the exact name `label: title` with `toHaveCount(0)`.
  - `low` `patch` EC: the empty upcoming check fails confusingly if a note appears — now asserts `upcoming.note` is null first.
  - `low` `patch` EC: hard-coded content contradicts the claim — same group as IA's row.
  - `false` `reject` BH: `ci-oppfolger.json` is missing — it is generated and committed; it was left out of the review diff on purpose. `test_seed.py` passes (33).
  - `low` `patch` BH: hard-coded content — same group.
  - `low` `patch` BH: the empty check depends on no note — same as EC's row.
  - `low` `patch` BH: focus after the sheet's «Skjønner» isn't asserted — now `expect(info).toBeFocused()`.
  - `low` `reject` BH: nothing pins that `ci-oppfolger` waits on a follow-up — the committed fixture holds E-007 and `explain.event.earlier`, `test_seed.py` compares it with a fresh dump, and the e2e asserts the note in CI; a reviewer of a regenerated fixture sees the change.
  - `low` `patch` BH: «Forenklet» only on the hub — same as IA's row.
  - `low` `patch` BH: the regex — same as EC's row.
  - `false` `reject` BH: `filter({ has: pastChoiceNotes(page) })` should use `month` — tried: `has` is matched inside each list item, and a locator scoped to the section matches nothing there (the test failed in all browsers). Kept `page` with a comment.
  - `low` `patch` BH: the README row doesn't say the bank row comes only after answering — added «Raden i banken kommer når du har svart».

## Auto Run Result

- **Summary:** a new CI seed user `ci-oppfolger` (October, E-007 waiting as the follow-up of July's E-006) and a new Playwright spec `frontend/e2e/forklaring.spec.ts` with three tests: «Forenklet» on the hub with «Skjønner», the (i) sheet and «Om tallene»; «Tidligere valg» on the event gate, the result and the bank row, and the empty upcoming row; a cost run's noted bank rows, the bank's «Forenklet» note and a filled «Hva kommer neste måned». No product defect was found, so no product code changed.
- **Files:** `backend/app/features/life/seeds.py` (the seed), `backend/tests/kernel_order.txt` (generated), `frontend/src/shared/test/fixtures/views/ci-oppfolger.json` (generated by `dump-view-fixtures`), `frontend/e2e/forklaring.spec.ts` (new), `README.md` (the CI user's row).
- **Review:** 11 patches (all low), 0 deferred, 6 low rejected and 4 false rejected, with reasons above.
- **Follow-up review recommended:** false (no high or medium patched).
- **Verification:** `pytest tests/test_kernel.py app/features/life/tests/test_seeds.py tests/test_savings_cover.py` 64 passed; `pytest tests/test_seed.py` 33 passed (on the e2e stack's own Postgres); ruff, ruff format, lint-imports, eslint, prettier and `tsc --noEmit` clean; Playwright `forklaring.spec.ts --repeat-each=2` against a compose stack `-p e2eforklaring` on port 18427: 18 of 18 passed in Chromium, WebKit and Firefox. The stack was taken down with `down -v`.
- **Residual risk:** the cost-run test relies on `ci-slutt-ikke-naadd` keeping ≥ 2 noted rows and ≥ 2 upcoming charges; if 10.5's recording changes, the test fails loudly rather than covering less.

## Verification

**Commands:**
- `cd backend && uv run pytest tests/test_kernel.py app/features/life/tests/test_seeds.py tests/test_savings_cover.py` -- expected: pass.
- `cd backend && APP_ENV=ci DATABASE_URL=… uv run pytest tests/test_seed.py` (scratch Postgres) -- expected: pass.
- `cd frontend && npx eslint e2e/forklaring.spec.ts && npx tsc --noEmit` -- expected: clean.
- `cd frontend && E2E_BASE_URL=http://localhost:18427 COMPOSE_PROJECT_NAME=e2eforklaring npx playwright test e2e/forklaring.spec.ts` -- expected: pass in all three browsers.
