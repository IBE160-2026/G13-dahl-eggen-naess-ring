---
title: 'Fiks: the gift''s line on the ending follows FR-39, and Story 4.5''s deferred list is brought up to date'
type: 'bugfix'
created: '2026-12-12'
status: 'done'
baseline_revision: 'ea9c178441c342a082e55bb3ea3db495b2e9165b'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** Issue #391 (from Story 4.5's review, #388) says the pengegave's FR-39 line on the ending «compares without interest»: in ci-ferdig the gift shows «−9 072 kr» (FR-42's kroner effect, which counts the interest its saved part earned) and the line «… «Sett alt på sparekontoen», ville du hatt 10 938 kr mer …» (the direct difference). It also says the `deferred` list in `spec-4-5-see-the-three-choices-that-mattered-most.md` still names three items that #388 and #389 fixed. The triage proposed comparing with the amount with interest, as the monthly-cost line does.

**Finding (checked against the sources):** The source agrees with the code, so the gift's line is not changed.
- FR-39 (prd.md): the compared option is the one whose *direct* kroner effect differs most, and «money kept» is that difference *grown with savings interest (rule 2) from the month after the choice to the 20th birthday*. Its own example is the pengegave: 15 000 kr spent in month 1 gives «17 270 kr mer». Worked example 28 (brief addendum) says the same method gives 15 000 → 17 270.
- D15 (brief addendum): the line counts «bare på pengene i det ene valget, som om alt annet var likt, og som om pengene sto på sparekonto».
- The code: for the gift, `event_line` → `run_diff` with no monthly cost is exactly `grown(other − chosen, 1, rate)`, the same running amount the monthly-cost line uses. ci-ferdig chose «Spar halvparten» of 19 000 (spent 9 500): `grown(9500, 1, 0.0287)` = 10 938, the line shown. So the line already has interest; it is the monthly-cost line's method with no monthly cost.
- The amount differs on purpose: FR-42's kroner effect is `choice_money` (AD-9), the interest the saved 9 500 actually earned while the player kept it (+428). Putting that in the line would make it depend on what the player did later with the savings, against D15 («som om alt annet var likt») and FR-39 («direct kroner effect»), and the other option has no actual earned interest to compare with. D15 is shown on the first ending (`disclosures.py`), so the player is told the line is simplified.

**Approach:** No change to the line's calculation. Pin the decision with a test (a gift whose `choice_money` includes earned interest keeps FR-39's line) and a sentence in `choices.py`'s docstring, and update Story 4.5's spec: empty its `deferred` list and record where each item was resolved.

## Boundaries & Constraints

**Always:** FR-39 and D15 decide the line. Story 4.5's history (Review Triage Log, Spec Change Log, the intent) stays; the fix appends dated notes.

**Never:** Change the line, the ranking, the view, any text in `content/library/`, `kernel.py`, `manifest.yaml` or tuning figures. No new spillertekst.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Gift with earned interest | gift 19 000, «Spar halvparten» (spent 9 500), `choice_money` −9 072 | amount «−9 072 kr»; line «… «Spar alt»: 10 938 kr mer.» (9 500 grown from month 2 to 60) | N/A |

</intent-contract>

## Code Map

- `backend/app/features/year/engine/choices.py` -- module docstring «The line» / «A direct kroner effect»: add that the gift's amount counts its earned interest while the line grows the direct difference (FR-39, D15, #391). `event_line`, `run_diff`, `_directs` unchanged.
- `backend/app/features/year/tests/test_choices.py:483-503` -- the gift line tests; `_state(records, money, gift=…)` sets `choice_money` and the stored gift; `kr()` formats with NBSP. Add the test beside them.
- `.docs/implementation-artifacts/spec-4-5-see-the-three-choices-that-mattered-most.md` -- frontmatter `deferred` (three items) and «Auto Run Result».
- Evidence: monthly-cost line and hollow-win reason fixed in b0405b5e (#388, merged 4030975d); 6.2's `activity_kind` set in `backend/app/features/work/engine/live.py:91` (`activity_kind=activity.kind`, Story 6.2, #389, merged 71ba5c5c).

## Tasks & Acceptance

**Execution:**
- `backend/app/features/year/tests/test_choices.py` -- add `test_the_pengegaves_line_grows_the_direct_difference_not_the_earned_interest` (matrix row) -- pins FR-39 against a «fix» to the ledger amount.
- `backend/app/features/year/engine/choices.py` -- docstring sentence -- so the difference isn't raised again.
- `.docs/implementation-artifacts/spec-4-5-see-the-three-choices-that-mattered-most.md` -- `deferred: []`; append a dated note under «Auto Run Result» naming where each of the three was resolved (#388, #389, #391) -- the issue's second part.

**Acceptance Criteria:**
- Given a completed life whose gift choice has earned interest in `choice_money`, when the ending lists it, then its amount is the ledger total and its line is the direct difference grown from month 2 to 60.
- Given Story 4.5's spec, when read, then `deferred` is empty and a dated note says how each former item was resolved.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 16 findings — high 0, medium 0, low 7, false 9, maybe-false 0
- findings:
  - `[low]` `[patch]` (edge) Story 4.5's «Residual risks» still names «the three deferred items» after `deferred` is emptied. — The 2026-12-12 note in spec 4.5 now says the earlier mentions (triage context, review breakdown, residual risks) describe the state before it; the historical lines stay unedited.
  - `[false]` `[reject]` (edge) The docstring's «never what the player did later» is contradicted by line (1), the debt cost, if a gift choice later draws charged interest. — The gift's purchase is paid with `ledger.pay(row="choice")` and no `card` (`life/engine/gift.py`), and the saved part sits in savings, which carries no debt parts (`ledger.py`: «no cause holds a part of a debt»), so no `interest/charged` share reaches a gift choice.
  - `[low]` `[patch]` (blind) Same as the first row (residual risks). — Same patch.
  - `[low]` `[patch]` (blind) Spec 4.5's 2026-12-11 triage context says «The deferred list keeps its items as history», and the removed entries' evidence is gone from the frontmatter. — The note now says the removed text is in git history (baseline ea9c1784) and the findings stay in the Review Triage Log rows; the issue asks for the list to be corrected, so the entries are not kept.
  - `[low]` `[patch]` (blind) The decision that the gift's line needs no change has no tagged Spec Change Log entry in spec 4.5. — Appended a 2026-12-12 #391 entry, «avgjort uten menneske 2026-12-12».
  - `[false]` `[reject]` (blind) The player still sees two numbers and nothing explains or tracks it. — D15 is built and shown on the first ending (`explain/engine/disclosures.py`, `("D15", "ending", … status == "completed")`) and says the line counts only that choice's money as if on a savings account; the note in spec 4.5 now names it.
  - `[low]` `[reject]` (blind) The new test's amount assertion only echoes the fixture's `choice_money`. — It is what the test pins: the amount stays the ledger total while the line uses the direct difference. The ledger's interest attribution is tested in the ledger tests; adding a ledger-level test here adds setup for no new behaviour.
  - `[false]` `[reject]` (blind) `assert grown(9500, 1, RATE) == 10938` is circular. — It ties the asserted line figure to the 9 500 direct difference (not the ledger's 9 072, which grows to about 10 444); `grown` itself is pinned independently by `test_growth_matches_worked_example_28_and_the_pengegave` (15 000 → 17 270).
  - `[false]` `[reject]` (blind) The test doesn't explain why «Spar alt» is compared at 19 000, so a fixture change would silently change it. — The line assertion names «Spar alt», so any change to which option is compared fails the test loudly; nothing passes silently.
  - `[low]` `[reject]` (blind) The test name breaks the `test_money_kept_*` pattern. — Cosmetic; the name is found with the other gift tests by `-k pengegave`, and a rename would also edit both specs that cite it.
  - `[low]` `[reject]` (blind) The new note in spec 4.5 cites commits but not current ci-ferdig figures for the monthly-cost line. — The figures (31 649 kr, 13 866 kr) are in spec 4.5's Spec Change Log just above; the note is a pointer.
  - `[false]` `[reject]` (blind) The spec doesn't say whether #391 is closed. — Closing is the PR's job (`Closes #391` in the PR text); the spec records the decision.
  - `[false]` `[reject]` (intent) The diff implements the source-first reading, leaving the player-facing ending unchanged and a test that passes on the baseline. — That is the intent's own rule («Følg kilden»): FR-39, worked example 28 and D15 define the line as the code computes it; the test guards against a later «fix» to the ledger amount.
  - `[low]` `[patch]` (intent) PRD FR-42's as-built note says the line's basis «matches the ranking's», which reads as covering the gift. — Appended a dated #391 sentence to that bullet: the gift has no monthly cost, so its line is FR-39's direct difference grown, and the amount also counts earned interest; the two differ by design (D15).
  - `[false]` `[reject]` (intent) Spec 4.5's body still says «Deferred 3 (medium)». — History of the 2026-12-11 pass, now covered by the note (row 1's patch).
  - `[false]` `[reject]` (intent) No verification results are shown. — Run and recorded under Auto Run Result below.

## Verification

**Commands:**
- `cd backend && uv run pytest -q app/features/year tests/test_ending.py` -- expected: pass.
- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run lint-imports` -- expected: pass.
- `grep -rn "10 938\|9 072" frontend/e2e` -- expected: no hits (no view text changes, so no fixtures, `openapi.json` or `schema.d.ts` to regenerate).

## Auto Run Result

Status: done (2026-12-12).

**Summary:** #391 checked against the sources. FR-39 (direct kroner effect, difference grown with savings interest from the month after the choice; its own pengegave example 15 000 → 17 270), worked example 28 and D15 («som om alt annet var likt, og som om pengene sto på sparekonto») define the gift's line exactly as the code computes it, the same method the monthly-cost line uses. The amount (FR-42, AD-9) also counts the interest the saved part actually earned, so the two differ by design. The triage's proposal to compare with the amount with interest is rejected; no code, view, text, fixture or generated file changes. The decision is pinned by a test and documented; Story 4.5's outdated `deferred` list is emptied with a note on where each item was resolved.

**Files changed:**
- `backend/app/features/year/tests/test_choices.py` -- `test_the_pengegaves_line_grows_the_direct_difference_not_the_earned_interest` (gift 19 000, half spent, ledger −9 072 → line «… 10 938 kr mer»).
- `backend/app/features/year/engine/choices.py` -- docstring sentence: the gift's amount and line differ on purpose (FR-39, D15, #391).
- `.docs/implementation-artifacts/spec-4-5-see-the-three-choices-that-mattered-most.md` -- `deferred: []`, a 2026-12-12 Spec Change Log entry and a dated note under Auto Run Result.
- `.docs/planning-artifacts/prds/prd-IBE160-G13-2026-10-22/prd.md` -- FR-42's as-built bullet gets a dated #391 sentence (clarification, no requirement change).

**Review findings:** 16 (high 0, medium 0, low 7, false 9). Patched 4 low (the note on earlier mentions, the Change Log entry, the PRD sentence; two rows share one patch). Deferred 0. Rejected 12, each with its reason in the Review Triage Log.

**Follow-up review recommended:** false (patched: high 0, medium 0, low 4).

**Verification:** `uv run pytest -q app/features/year tests/test_ending.py` -- 107 passed (the new test among the 4 `-k pengegave`); `ruff check` pass; `ruff format --check` 348 files formatted; `lint-imports` 5 contracts kept. `frontend/e2e` has no «10 938» or «9 072»; its «Sett alt på sparekontoen» hits are option buttons, unchanged. The view is unchanged, so no fixtures, `openapi.json` or `schema.d.ts` were regenerated.

**Residual risks:** none in code. The group may still want a player-facing text that explains the gap beside the gift itself; today D15 on the first ending explains it.
