---
title: 'Fiks C1: the month-37 bills line fits a moped owner'
type: 'bugfix'
created: '2026-12-14'
status: 'done'
baseline_commit: 'd4dc7db5ea297980037e86eaef4e6f584d0f3423'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** In the month the player turns 18 (month 37), «Hva gikk pengene til?» says «Fra nå betaler du mobilen og månedskortet selv.» (T-201, `summary.bills`). A moped owner is charged no ticket that month (`costs.own_bills_due`), so the line is wrong for them. 3.3's review deferred this to 8.3 (`deferred-work.md`, the `summary.bills` entry), which gave `owns_moped` a provider but left the line (Epic 3 retro R1, action C1, #529).

**Approach:** `build_bills_row` picks a new text, `summary.bills_moped` (T-980, a draft for the content lead), when the open month's ledger holds no `system:transport` charge, and T-201 when it does. The ledger, not the fact, decides, so the line always matches what was charged, also when the moped is bought or sold after the month step. Cites: FR-23, FR-45, rule 14; AD-9, AD-13; UX-DR29; Story 3.3, 8.3.

</frozen-after-approval>

## Implementation Notes

- Text ID T-980 taken from #294's register (next free after T-970–T-979); T-980–T-989 reserved for the pre-freeze fixes C1, F6, H3 and C4. Draft wording, after review: «Fra nå betaler du mobilen selv. Med moped trenger du ikke månedskort.» It states no current ownership, since the ledger, not `owns_moped`, picks the line.
- The new key goes in `MONEY_SPENDING_KEYS` (required in every library), so it is added to both v1 and test-v1 and to `engine_fixtures`' stub texts.
- `deferred-work.md`'s `summary.bills` entry gets a `resolved` line; sprint-status C1 → done.
- The action item C1 said «chosen by `owns_moped`»; the ledger decides instead, so the line always matches the charge (a moped bought or sold after the month step). `EXPERIENCE.md`'s Month summary row got a dated note.
- Files: `money/engine/view.py` (`build_bills_row`), `content_model.py` (`MONEY_SPENDING_KEYS`), `engine_fixtures.py`, `test_costs_engine.py` (two tests), T-980 in both libraries, test-v1 manifest, `deferred-work.md`, `sprint-status.yaml`, `EXPERIENCE.md`.
- Verified: backend suite with the database (4122 passed), ruff, lint-imports, content check (0 errors, 0 failed gates).

## Review Triage Log

Blind Hunter, 2026-12-14 (9 findings):
- medium, patched: T-980 said «Du har moped» although the ledger picks the line (a moped sold after the step). Reworded to a general statement.
- low, rejected: a ticket price of 0 would give the moped line to a non-owner. Config v1's ticket is 238 kr and no config sets 0; a transport-cause entry comes only from `apply_fixed_costs`.
- low, rejected: no test renders the real T-980 or checks the two copies match. The content check loads both; the stub test covers the choice.
- medium, open for the human: T-980–T-989 isn't posted on #294's register yet (offered at the end, an outward action).
- low, patched: `EXPERIENCE.md`'s Month summary row had no note.
- low, patched in the notes: the C1 action said `owns_moped`; recorded why the ledger decides. The `deferred-work.md` line numbers in the retro are historic and kept.
- false: spec status vs sprint-status. The spec is finished in this commit.
- low, patched: T-980 was long (112 characters); now 70.
- low, patched: `build_bills_row`'s docstring rewritten to state the trade-off.
