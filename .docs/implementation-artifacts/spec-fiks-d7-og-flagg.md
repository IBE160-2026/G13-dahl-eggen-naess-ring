---
title: 'Fiks: D7 trigger (#419 point 4) and FR-55 flags on the employer extra-shift offer (#416 point 1)'
type: 'bugfix'
created: '2026-12-12'
status: 'done'
baseline_revision: 'f89334a50506c416ad06f28aee3949a7662fb8ec'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: ['multiple-goals']
deferred: []
---

<intent-contract>

## Intent

**Problem:** (1) #419 point 4: disclosure D7 (family loans, FR-40, FR-27) has no trigger in `explain`, so it is only on «Om tallene»; it is the last D-number without one (PRD FR-40 as-built line, #426). (2) #416 point 1: FR-55 says the employer's drawn extra-shift offer has required and blocking flags, but the `employer` arrival has no flag fields and `work` never checks any (`deferred-work.md`, review of Story 6.6).

**Approach:** (1) Add D7 to the trigger table on the bank, active while `credit`'s fact `has_family_loan` is true, the way D8 follows `owns_moped`. Reuse the existing text T-656 (`d7`). (2) Give `EmployerArrival` `requires_flags` and `blocks_flags` (default empty, only for `answer: extra_shifts`), check them with the event flags (content flags plus derived flags) in `work`'s `employer_offers` step before the yearly draw, and let the content check validate the names against `lists.yaml`. v1 and test-v1 content is unchanged: no content needs a flag yet.

## Boundaries & Constraints

**Always:** `explain` reads only facts (AD-13, AD-16, AD-21: no `credit` import). The extra-shift offer still comes only under FR-47's conditions, and the draws are still made only when every condition holds (the stored result is keyed by the year's first month, so skipping a draw changes nothing later). The hours answers (`hours_more`, `hours_fewer`, `hours_at_limit`, `hours_at_floor`) always arrive (FR-55 «Answers about hours»), so they can't carry flags.

**Never:** no new player text (T-656 exists). No change to texts or figures in `content/library/v1`, to `kernel.py`, `manifest.yaml` or tuning (`extra_shift_chance`, #416 point 2 is the group's, #48). No edits to `phone/engine/options.py`, `shared/engine/selection.py`, `JobOffer` or `HjemStatus` (another branch). #419 points 1-3 are out of scope.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Family loan running | `has_family_loan` true | `D7` on screen `bank`, after D5, text `d7`, `seen` from the account | none |
| No family loan / paid off | `has_family_loan` false | no D7 | none |
| Extra shifts, flags hold | M-064 `requires_flags: [x]`, `x` set; no blocking flag set | offer drawn and made as before | none |
| Extra shifts, required flag missing | `x` not set | no draw, no `WorkOffer`, no message | none |
| Extra shifts, blocking flag set | `blocks_flags: [y]`, `y` set | no draw, no offer | none |
| Hours answer with flags in content | `answer: hours_more`, `requires_flags: [x]` | content rejected at load | pydantic error: only extra shifts can read flags |
| Unknown flag name | `requires_flags: [nope]` | content check error | `arrival.requires_flags: 'nope' isn't a flag in lists.yaml` |

</intent-contract>

## Code Map

Paths from the worktree root `.claude/worktrees/fiks-d7-og-flagg` (branch `fiks/d7-og-flagg`).

- `backend/app/features/explain/engine/disclosures.py` -- `TRIGGERS` table, `_Now.fact`; docstring lines 26-37 say D7 has no trigger. D8 row (`now.fact("owns_moped")`) is the pattern.
- `backend/app/features/credit/engine/family.py:409` `has_family_loan` -- the fact (order 104), declared in `backend/app/shared/engine/facts.py:120` (read-only).
- `content/library/v1/texts/T-656.yaml`, `lists.yaml:234` -- D7's text and title exist (read-only).
- `backend/app/features/explain/tests/test_explain.py:676-703` `_disclosure_kernel` (stub facts), `:894` D8 test pattern, `:993-1008` trigger-table test with `later = {"D7"}`.
- `backend/app/shared/engine/content_model.py:1683` `EmployerArrival`; `DrawnOfferArrival` (1652) is the flags pattern (`_unique`, not both).
- `backend/app/features/work/engine/offers.py` -- `apply_employer_offers` (drawn extra shifts), `employer_message` (lowest-id message for an answer); docstring says flags aren't modelled.
- `backend/app/shared/engine/facts.py:175` `event_flags_set(facts)` -- the flags `selection` reads for drawn messages; reuse.
- `backend/app/shared/content/check.py:884` `_arrival_flags` -- add `EmployerArrival`.
- `backend/app/features/work/tests/` -- offers tests to extend.
- Docs: PRD `prd.md` FR-40 as-built line and FR-55 «Drawn offers»; `EXPERIENCE.md` disclosure row (line 149); spine line 161 (employer offers); `deferred-work.md` FR-55 flags entry.

## Tasks & Acceptance

**Execution:**
- `backend/app/features/explain/engine/disclosures.py` -- add `("D7", "bank", lambda now: now.fact("has_family_loan"))` after D5; update the module docstring.
- `backend/app/features/explain/tests/test_explain.py` -- stub fact `has_family_loan`; test D7 on/off on the bank, after D5; the trigger-table test has no `later` left (26 rows).
- `backend/app/shared/engine/content_model.py` -- `EmployerArrival.requires_flags`/`blocks_flags` with validation (unique, not both, only for `extra_shifts`) and a `flags_hold(flags)` method.
- `backend/app/features/work/engine/offers.py` -- in `apply_employer_offers`, offer extra shifts only when the extra-shift message's flags hold under `event_flags_set(ctx.facts)`; check before the draw. Docstring.
- `backend/app/shared/content/check.py` -- `_arrival_flags` returns an employer arrival's flags.
- Tests in `backend/app/features/work/tests/` and the content-check / content-model tests for the matrix rows.
- Docs listed in the Code Map; mark the deferred entry resolved.

**Acceptance Criteria:**
- Given a life with a family loan running, when `GET /api/game`'s view is built, then `explain.disclosures` holds D7 on `bank` with T-656's text.
- Given v1 and test-v1 content, when `content check` runs, then there is no new FAIL compared with before.

## Spec Change Log

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 22 findings — high 0, medium 0, low 17, false 5, maybe-false 0
- findings:
  - `[low]` `[patch]` (edge) A second `answer: extra_shifts` message's flags load but are never read (`employer_message` takes the lowest id). Fixed: the content check refuses more than one extra-shift message (`employer extra_shifts: needs at most one message`), with a loader test.
  - `[low]` `[patch]` (edge) Flags that start to hold mid-year can lose that year's offer, since the month is drawn among all 12. Same root cause as the known loss from FR-47's conditions (#416 point 2, tuning, the group's, #48). Fixed in the docs only: `offers.py` docstring and the deferred-work entry name the flags as one more such condition.
  - `[low]` `[patch]` (edge) The `extra_shifts` effect of an event option doesn't read the message's flags. By design: the effect belongs to an event, which has its own FR-55 flags (the verification layer agreed). Fixed: the docstring says the flags gate the drawn offer only.
  - `[low]` `[reject]` (edge) D7 can be missed when a short loan ends before the player opens the bank and earlier bank notes queue ahead. Same rule as every state-tied note (D8, D18, D19): active while the mechanism is on screen, and always on «Om tallene». Keeping D7 after the loan would need a new `credit` fact. The PRD line now says so. The group may move it.
  - `[low]` `[reject]` (intent) D7 is on the bank while a loan runs (reading R-B), not on the screen where mum's answer lends (R-A). The user's rules say to choose the most defensible reading and record it: family's answers show on three screens (event result, crisis step, card warning), and a trigger row has one screen; the bank shows the 0 % and the fixed instalment D7 explains. Recorded in the brief addendum, PRD, UX and the PR for the group.
  - `[low]` `[reject]` (intent) #416 names «timesvar», but only the extra shifts get flags, and the model refuses them on hours answers. FR-55 decides: an hours answer always arrives. Recorded in the PRD, spine and PR.
  - `[false]` `[reject]` (intent) The diff doesn't show the content check, pytest, ruff or lint-imports runs. They were run (see Verification below and the Auto Run Result).
  - `[false]` `[reject]` (intent) Reading (i) of «Legg bare til flagget hvis det er et felt i yaml-en»: the diff adds the field and sets no flag in the yaml, which satisfies both readings' constraint (no text changed, nothing set without a field). Noted in the PR.
  - `[low]` `[patch]` (blind) PRD FR-40's #426 bullet still says D7 waits for #419. Fixed: the #419 bullet says it supersedes the line before for D7.
  - `[low]` `[patch]` (blind) The brief addendum's D7 «shown first when» wasn't updated. Fixed: a dated note under the D table records how it is built.
  - `[low]` `[reject]` (blind) A player can easily never see D7. Same as the edge finding above; rejected on the same grounds.
  - `[low]` `[patch]` (blind) EXPERIENCE.md says the note sits «beside the family loan's row», but bank notes sit under the heading. Fixed wording.
  - `[low]` `[patch]` (blind) Mid-year flags lose the year's offer. Same as the edge finding; same doc fix.
  - `[low]` `[patch]` (blind) The `extra_shifts` effect ignores the flags, undocumented. Same as the edge finding; same doc fix.
  - `[low]` `[patch]` (blind) Flags on a second extra-shift message are ignored. Same as the edge finding; same content-check fix.
  - `[low]` `[patch]` (blind) No test shows an hours answer still arrives while the extra shifts are blocked. Added `test_an_hours_answer_arrives_while_the_extra_shifts_flags_block`.
  - `[low]` `[patch]` (blind) The flag table misses a required derived flag and both flags at once. Added four rows. (A duplicate `requires_flags` is the same `_unique` call as the tested `blocks_flags` duplicate, so not added.)
  - `[false]` `[reject]` (blind) The spec is missing from the diff. It was left out on purpose (it is the edge layer's claims file) and is committed with the code.
  - `[low]` `[patch]` (blind) Other docs still say D7 has no trigger. Fixed in the spine (AD-16 note: D7 reads `has_family_loan`). `epic-9-context.md` and `spec-9-3` are records of their own time and stay as they are.
  - `[low]` `[patch]` (blind) The deferred-work note cites the branch, which goes away. Fixed: it cites #416 only.
  - `[false]` `[reject]` (blind) `isinstance(message.arrival, EmployerArrival)` in `_extra_flags_hold` is dead code. It narrows `Message.arrival` (a union) for the type checker before `.flags_hold`; `employer_message`'s return type doesn't carry the narrowing.
  - `[false]` `[reject]` (verification) No verification gaps found.

## Design Notes

**Why the bank and `has_family_loan` for D7.** The brief's «shown first when» is «Family first offers a loan». Family never offers on its own: a loan exists only when the player asks and family's drawn answer lends (FR-27). The bank's `FamilyLoanPanel` is where the loan's 0 % and fixed instalment show, which is what D7 simplifies, and it shows exactly while `has_family_loan` is true, as D8 follows `owns_moped`. The first time a loan runs is the first time the note can show; seen once, it stays behind the (i) and on «Om tallene». Showing it on the event's answer instead would tie it to a passing state on a screen without a disclosure slot for it. The group may move it later; this is recorded in the PR.

**Why only extra shifts get flags.** FR-55: the drawn offers (extra shifts, gift moped) have required and blocking flags; an answer about hours arrives the next month as a triggered offer. Letting content block an answer the player asked for would break that, so the model refuses flags on hours answers. #416 names «timesvar» too; FR-55 decides.

**Why the check is in `work`, not `selection`.** The offer is a `WorkOffer` in state before the message is proposed; filtering only the message would leave an answerable offer with no message. Checking before the draw follows the existing rule that the draws are made only when the rest holds.

## Verification

**Commands:**
- `cd backend && uv run pytest app/features/explain app/features/work app/shared/content -q` -- all pass.
- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run lint-imports` -- clean.
- `cd backend && uv run python -m app.cli content check` (before and after) -- no new FAIL.

## Auto Run Result

**Summary.** D7 has its trigger: on the bank while `credit`'s fact `has_family_loan` is true, after D5, with the existing text T-656. The employer's `extra_shifts` arrival takes FR-55's `requires_flags`/`blocks_flags`; `work`'s `employer_offers` makes no draw and no offer while they don't hold; the content check reads them against `lists.yaml` and allows one extra-shift message. No content, text or view shape changed.

**Files.**
- `backend/app/features/explain/engine/disclosures.py` -- the D7 row and docstring.
- `backend/app/shared/engine/content_model.py` -- `EmployerArrival` flags, validation, `flags_hold`.
- `backend/app/features/work/engine/offers.py` -- `_extra_flags_hold` before the draws; docstring.
- `backend/app/shared/content/check.py` -- the arrival's flags are listed; at most one extra-shift message.
- `backend/app/shared/engine/facts.py` -- comment: D7 reads `has_family_loan`.
- Tests: `explain/tests/test_explain.py`, `work/tests/test_offers.py`, `shared/tests/test_content_model.py`, `tests/test_content_loader.py`.
- Docs: PRD FR-40 and FR-55, EXPERIENCE.md, spine (employer offers, AD-16), brief addendum D7 note, `deferred-work.md`.

**Review.** 22 findings: 13 patch rows (9 distinct fixes), 0 deferred, 9 rejected (reasons in the log). Patched by verdict: high 0, medium 0, low 13. `followup_review_recommended: false`.

**Verification.** `content check` before and after: passed, 0 schema errors, 0 failed gates, 12 warnings, report identical. pytest explain, work, content model, content loader, content check, content for freeze: 849 passed; the one error (`test_missing_id_in_a_request_is_internal_error_with_one_log_line`) needs `APP_ENV`/`DATABASE_URL` and fails the same way without this change. After the review patches: explain + work + content model 517 passed, the loader's offer/flag tests 31 passed. ruff, ruff format and lint-imports clean. `openapi.json`, `schema.d.ts` and the view fixtures are not affected (no view model changed; no CI seed has a family loan; v1 sets no flag), so nothing was regenerated; CI's `test_seed`/`test_openapi` confirm it.

**Residual risk.** D7's placement is a reading of the brief, for the group to confirm.
