---
title: 'Fiks #498: D20 reads credit''s fact for the payment-plan offer'
type: 'refactor'
created: '2026-12-12'
status: 'done'
baseline_revision: '1d1eecf7ea471023df1e18d78e1aefb29fe85124'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: []
deferred: []
---

<intent-contract>

## Intent

**Problem:** The «Forenklet» D20 trigger (`explain/engine/disclosures.py`, `_Now.plan_offered`) re-derives `credit`'s rule for when the crisis step offers the payment plan (crisis open, card owes, no plan, first instalment by month 60). A change to the credit rule must be followed up by hand in `explain`, and only one whole-kernel test ties them (#498).

**Approach:** `credit` provides a new fact `payment_plan_offered` (AD-16 pattern: declared in `shared/engine/facts.py`, provider registered in `credit/contrib.py` at fact order 122, the crisis facts' range 121-129), computed from the same functions the crisis step uses. D20 reads that fact plus the stored crisis event's text (content's part of the offer, which a state-only fact provider cannot read). IDs: FR-40, FR-32b, AD-16, AD-21, UX-DR28.

## Boundaries & Constraints

**Always:** D20 is active in exactly the same states as before. The fact and `step_options` share one predicate for credit's part (option possible and lands by month 60), so they cannot drift. `kernel_order.txt` is regenerated with `uv run python -m tests.test_kernel`. Explain never imports credit (AD-21; lint-imports).

**Never:** No change to `kernel.py`, `manifest.yaml`, tuning figures or `content/library/v1`. Not a derived flag (content doesn't read it). No change to the view shape, so no `openapi.json`/`schema.d.ts`/fixture change is expected (regenerate only if one appears).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Offered | crisis open, card 4 000, no plan, month 45, event has `payment_plan` text | fact true; D20 on `crisis` | none |
| Card 0 | as above, card 0 | fact false; no D20 | none |
| Plan runs | as above, plan stored | fact false; no D20 | none |
| Month 60 | as above, month 60 | fact false; no D20 | none |
| No crisis | no open run / no stored event | fact false; no D20 | none |
| No text | fact true, event lacks `payment_plan` text | no D20 | none |

</intent-contract>

## Code Map

- `backend/app/features/explain/engine/disclosures.py:135-153,203` -- `_Now.plan_offered`, the mirrored rule; module docstring lines 30-34 describe the mirror.
- `backend/app/features/credit/engine/crisis_month.py:124,209-246` -- `crisis_open`, `_own_options` (calls `plan.crisis_option`), `step_options` (text + possible + `lands_month <= LAST_MONTH`). Home for the new fact (plan.py cannot import crisis_month: cycle).
- `backend/app/features/credit/engine/plan.py:180-184` -- `crisis_option`: possible = card balance > 0 and no plan; lands M+1. Docstring «Fact:» line 47.
- `backend/app/features/credit/contrib.py:168-179,228-232` -- fact orders; docstring lists registrations.
- `backend/app/shared/engine/facts.py:127-130` -- `FACTS` declarations (crisis_open's neighbour).
- `backend/tests/kernel_order.txt` -- golden listing; regenerate.
- `backend/app/features/explain/tests/test_explain.py:676-704,938-986` -- stub kernel and D20 matrix.
- `backend/tests/test_crisis_month.py:279-295` -- whole-kernel D20 test; `_offered` helper at 148.
- `.docs/planning-artifacts/architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md` AD-16 -- dated notes per new fact.

## Tasks & Acceptance

**Execution:**
- `backend/app/features/credit/engine/crisis_month.py` -- add `offerable(option)` (possible and lands by 60) used by `step_options`, and `payment_plan_offered(state)` = `crisis_open` and `offerable(plan_option(state, month))` -- one predicate for both readers.
- `backend/app/shared/engine/facts.py` -- declare `payment_plan_offered: bool = False` with a comment.
- `backend/app/features/credit/contrib.py` -- `PAYMENT_PLAN_OFFERED_FACT_ORDER = 122`, register, docstring line.
- `backend/app/features/credit/engine/plan.py` -- docstring: the fact.
- `backend/tests/kernel_order.txt` -- regenerate.
- `backend/app/features/explain/engine/disclosures.py` -- `plan_offered` reads the fact and the stored event's text only; update docstrings.
- `backend/app/features/explain/tests/test_explain.py` -- stub kernel provides `payment_plan_offered`; D20 matrix: fact true → D20; fact false, no text, no event → none.
- `backend/tests/test_crisis_month.py` -- agreement test: over states (offered, card 0, plan runs, month 60, no crisis, ended crisis), the fact equals `"payment_plan" in _offered(state)` and D20 shows iff it is offered.
- `ARCHITECTURE-SPINE.md` AD-16 -- dated note for the new fact.

**Acceptance Criteria:**
- Given the full kernel and any state in the agreement test, when the view is built, then D20 is on `crisis` exactly when the crisis step offers `payment_plan`.
- Given `explain`'s code, when lint-imports runs, then explain imports nothing from credit.

## Spec Change Log

## Review Triage Log

## Design Notes

The event-text check stays in D20: fact providers get `state` only (`FactProvider.provide(state)`), and whether the event names the option is content, read through the shared `crisis_item` and the pinned library, as before. All seven v1 crisis events carry the text, but `CrisisEngineOptions.payment_plan` is optional, so dropping the check would change behaviour for other content. The fact name follows the brief (`payment_plan_offered`); its comment says the event text is the reader's part.

## Verification

**Commands:**
- `cd backend && uv run python -m tests.test_kernel` -- rewrites kernel_order.txt
- `cd backend && uv run pytest app/features/explain app/features/credit tests/test_kernel.py tests/test_crisis_month.py tests/test_explain.py -q` -- all pass
- `cd backend && uv run ruff check . && uv run ruff format --check . && uv run lint-imports` -- clean

## Auto Run Result

Status: done (review handed to the main session)

**Summary:** `credit` provides the fact `payment_plan_offered` (order 122): a crisis is open and `crisis_option` for the plan passes `offerable` (possible and lands by month 60), the same predicate `step_options` now uses. D20 reads the fact and checks only the stored event's text (content's part, which a state-only fact provider cannot read).

**Files changed:**
- `backend/app/features/credit/engine/crisis_month.py` -- `offerable()` shared by `step_options`, new `payment_plan_offered(state)`.
- `backend/app/features/credit/contrib.py` -- registers the fact at order 122; docstring.
- `backend/app/features/credit/engine/plan.py` -- docstring «Facts».
- `backend/app/shared/engine/facts.py` -- declares `payment_plan_offered: bool = False`.
- `backend/tests/kernel_order.txt` -- regenerated (`uv run python -m tests.test_kernel`).
- `backend/app/features/explain/engine/disclosures.py` -- D20 reads the fact; `LAST_MONTH` import gone.
- `backend/app/features/explain/tests/test_explain.py` -- stub kernel provides the fact; D20 matrix (not offered, no text, no event).
- `backend/tests/test_crisis_month.py` -- agreement test on the full kernel: fact, step offer and D20 agree over offered, card 0, plan runs, month 60, no crisis, ended crisis.
- `ARCHITECTURE-SPINE.md` AD-16 -- dated note for the fact.

**Review:** the build's own review layers were not run in this run; the main session reviews the branch (`REVIEW_HOVEDOEKT`). The matrix rows card 0, plan runs and month 60 moved from the explain stub test to the full-kernel agreement test, where the real fact is computed; no assertion was weakened.

**Follow-up review recommended:** false.

**Verification:** pytest `app/features/explain app/features/credit tests/test_kernel.py tests/test_crisis_month.py` 355 passed; `tests/test_explain.py` 6 passed; ruff check and format clean; lint-imports 5 contracts kept. The view shape is unchanged, so `openapi.json`, `schema.d.ts` and the view fixtures need no regeneration.

**Residual risk:** none named; v1's seven crisis events all carry the `payment_plan` text, so the text check only matters for other content.
