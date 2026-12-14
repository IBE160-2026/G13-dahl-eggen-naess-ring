---
title: 'Fiks H3: the ending''s tip fits an Epic 8 option''s one-off amount'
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

**Problem:** None of Epic 8's events has `ending_text`, so when one of its options ranks among the three choices that mattered most, the ending's tip is its first mechanism's general one (`year/engine/choices.py`, `_Texts.tip`). For a one-off pay under `wages_and_hours` (E-247, E-367) that is T-431 «Lønn som kommer hver måned, gjør det lettere å spare.», which contradicts the event itself (Epic 8 retro R3, action H3, #529).

**Approach:** Write a draft `ending_text` (NFR-8, for the content lead) on every Epic 8 option whose general tip doesn't fit its amount: one-off pay (E-206, E-247 ×2, E-288, E-367, E-381, E-394), sales of things (E-205, E-245, E-331, which got «Litt mindre forbruk hver måned …») and one-off costs whose general tip misses the event (E-207, E-240, E-242, E-243 ×2, E-281 ×2, E-284, E-323, E-326 ×2, E-365). A test pins the one-off pay rule. Cites: FR-42 (the tip for each of the choices that mattered most), NFR-8; AD-13; Story 4.5, 8.6–8.10.

</frozen-after-approval>

## Implementation Notes

- How the 22 options were found: a script listed the tip each Epic 8 option (E-2xx, E-3xx) would get from `_Texts.tip` (money effect sign → `tip.<mechanism>_cost/_gain`, 0 → `tip.wellbeing`), and each option with money was read against its tip. Options with no money get «Penger er ikke alt …», which fits; small purchases under `everyday_spending` keep «Små kjøp hver uke …», which fits; saving, card, loan, moped and unexpected-cost tips fit their options. The fresh-eyes review found three this sweep missed (E-282, E-334 and E-368, option 0 each), so 25 options in 21 events have drafts now; the frozen Approach lists the first 22.
- Library v1 only (content PRs never touch test-v1). No version bump: v1 is unfrozen and `ending_text` is a text; no option, effect or id changed, so stored lives still fit.
- Each touched event's header comment names its draft options; where the header says the event was approved, it adds that the approval doesn't cover the draft.
- The ending tip reads only `ending_text` (an option's `tip` shows elsewhere), so E-281 option 0's ending text repeats its `tip`, and E-365's follows its teaching point.
- `tests/test_content_for_freeze.py::test_an_events_one_off_pay_has_its_own_ending_tip`: an option paying money under `wages_and_hours` (first mechanism) has its own `ending_text`. It caught E-394, which the first list missed. Without the texts it fails on 7 options (E-206, E-247 ×2, E-288, E-367, E-381, E-394); it also fails if it finds no paying option at all. A money effect must be typed (`MoneyParams`), so none is counted as 0 unseen.
- Verified after the review fixes: content check (0 errors, 0 failed gates, no WARN for v1), backend suite with the database (4121 passed), ruff.

## Review Triage Log

Blind Hunter, 2026-12-14 (13 findings):
- medium, patched: the sweep missed E-240 option 0 (fraud), E-207 option 2 (dugnad), E-281 options 0 and 1 (where the ticket is bought) and E-323 option 1 (the reminder fee). Each has its own draft now; the spec no longer says those tips fit.
- medium, patched: E-247's texts said a worker without a contract gets no holiday pay or insurance. An employee has both by law; the point is proof. Reworded: «Kontrakt og lønnsslipp viser hva du har krav på …» / «Uten kontrakt og lønnsslipp er det vanskelig å få … du har krav på.»
- low, patched: E-242 and E-243 option 0 stated facts that are false when paid by card (they are `card_payable`). Reworded to hold for both routes.
- low, patched: E-381 and E-394 retold what happened. Now tips (FR-42).
- low, patched: the spec cited FR-41; the tip is FR-42.
- low, deferred: the test guards only one-off pay; sales and big purchases have no guard. `deferred-work.md` entry.
- low, patched: the test skipped an untyped money effect as 0; the docstrings were too absolute and the module docstring didn't name the new test.
- low, open for the human: the drafts aren't on an approval issue. Named in the PR and the session log for the content lead, with H2's batch.
- low, patched: E-365's and E-367's headers said approved; the note now says the approval doesn't cover the draft.
- false: status bookkeeping. The spec is finished in this commit.
- low, patched: the header note was identical boilerplate; it now names each file's options and their kind.
- low, patched: E-365 option 0 has a `tip` and an `ending_text` that differed with no reason given. The ending reads only `ending_text`; recorded above, and the text now follows the teaching point.

/code-review with fresh eyes, 2026-12-14 (reviewed 9879197d, 7 findings, no engine issue; the guard and the content check were run on the PR head):
- minor, patched: three one-off costs still got a tip that misses the option, though this spec said those tips fit: E-334 option 0 (a driving lesson got the vehicle running-costs tip), E-282 option 0 (paying extra on a gift card) and E-368 option 0 (a new jacket, where the teaching point is used or inherited). Each has a draft now; E-368's header says its approval doesn't cover it.
- minor, patched: the spec said the guard fails on 9 options without the texts; it is 7.
- nit, patched: E-323's tip stated the reminder fee as certain. Now «kan det komme et purregebyr».
- nit, patched: E-242 «ta et stort kjøp fra bufferen» → «betale et stort kjøp med bufferen».
- nit, patched: E-288 called the agreed pay a bonus, against the event's teaching point. Now «Avtal prisen før jobben starter, så vet begge hva du får betalt.»
- nit, patched: E-240 «så unngår du svindel» promised too much. Now «så er det mye vanskeligere å bli svindlet».
- nit, patched: the guard asserts it found at least one paying option, so it can't pass on nothing.

Short review of f29428bb (H6), 2026-12-14:
- nit, patched: E-282's «mer enn det er verdt» was ambiguous. Now «mer enn det som står på kortet».
- nit, rejected: E-242 «med bufferen eller på kort». «På kort» means on credit, which is the point; «med kort» would lose it.
