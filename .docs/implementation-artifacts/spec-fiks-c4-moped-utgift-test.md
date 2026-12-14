---
title: 'Fiks C4: an engine test for the moped''s unexpected expenses with the real moped'
type: 'chore'
created: '2026-12-14'
status: 'done'
baseline_commit: 'd4dc7db5ea297980037e86eaef4e6f584d0f3423'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** No test runs the moped's unexpected expenses (U-002–U-005) with the real moped. `test_unexpected_engine.py` stubs `owns_moped`, and `test_upcoming.py` leaves `out/unexpected` out on purpose, so a change to Story 8.3's provider or the derived flag would fail no test (Epic 3 retro R3, action C4, #529).

**Approach:** A whole-kernel test on library v1 (`backend/tests/test_moped_expenses.py`): the player takes the moped licence (`take_option`, 8.2) and buys a used moped (`buy_moped`, 8.3). Year 2's slot 0 is stored as a moped expense in month 27 before the year opens (AD-6: a stored draw is read back). Kept, the moped is charged that expense (U-002 to U-005, each at its price); sold before month 27 (`sell_moped`), the re-check charges the general U-001 at `price_phone_screen`. Cites: FR-24, FR-28, FR-29, FR-48; AD-6, AD-16; Stories 3.5, 8.2, 8.3.

</frozen-after-approval>

## Implementation Notes

- Test only; no engine or content change.
- The money for the licence (12 000 kr) and the moped is put on the current account by hand (30 000 kr, replacing the balance); the licence (`take_option`), the purchase, the sale and the play are the real actions. The insurance share is stored «no» (9 999), as in `test_upcoming`.
- The stored kind index is computed from the library (`_kind_index`: expenses with no flag or `owns_moped`, by id), not hard-coded.
- `_until` answers the reached month's event too, since an action is refused while an event is pending.
- Not vacuous: `_bought()` asserts the moped is owned in month 24, just before the plan. With `owns_moped` false at the plan, the stored index is out of range: checked by hand, the year can't be planned (`IndexError`).

## Review Triage Log

Blind Hunter, 2026-12-14 (11 findings):
- medium, patched: only U-002 was tested. Parametrized over U-002 to U-005, asserting `charged` and the price.
- low, patched: the index was hard-coded; computed from the library now.
- low, patched: a lost moped before the plan would show as an `IndexError`. `_bought()` asserts ownership in month 24.
- low, patched: the stored fallback draw and the record's `amount` are asserted.
- low, rejected: no case for a sale before the plan or a purchase after it. Plan time versus charge time is Story 3.5's unit test's (`test_unexpected_engine.py`, stubbed fact); C4 asks for the real moped through the kernel.
- low, patched: the sale is checked through belongings (`moped is None`).
- low, patched: `_unexpected_entries` says it reads the open month only.
- low, patched: FR-29 (the sale) is cited.
- low, patched: the money setup is described as built.
- low, rejected: frontmatter fields. `baseline_commit` is the template's name; `followup_review_recommended` is unset, so no follow-up review is required.
- low, patched: a Verification section is added.

/code-review with fresh eyes, 2026-12-14 (reviewed 70e1fe76, which holds the Blind Hunter fixes above; 4 findings, no engine bug; the reviewer broke the engine four ways and the tests failed each time):
- minor, patched: the reload was only asserted as a stored key. The test now asserts the stored value is U-001's index among the expenses that require no flag, so a wrong fallback draw fails.
- minor, patched: no review of the code after the Blind Hunter fixes was recorded. This one covers 70e1fe76; the PR says so.
- nit, rejected: `_kind_index` is a simpler copy of the engine's eligibility rule (no age, no `blocks_flags`). Any drift fails loudly at the check that slot 0 holds the intended expense.
- nit, rejected: the test plays v1's events with the first free option, so a content edit can break it. Same as `test_upcoming.py` and the other tests on `CONTENT_ROOT`.

## Verification

- `uv run pytest tests/test_moped_expenses.py` from `backend/`: 5 passed. ruff clean.
