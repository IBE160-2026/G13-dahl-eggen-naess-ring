---
title: 'Story 8.4: Get a moped as a gift'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_revision: '3e2ecfd1743308fefcd6b050359fe0ce861ed841'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-8-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-8-3-buy-own-and-sell-a-moped.md'
warnings: ['oversized']
deferred:
  - summary: >-
      No test covers a refused take_gift_moped: the gift card's success announcement and focus are guarded by `outcome !== "sent"`, but nothing would catch a regression that announces «Du tok imot mopeden.» on a refusal.
    evidence: |-
      GiftMopedOffer.test.tsx and PhoneStatus.test.tsx exercise only the "sent" outcome; the sibling action cards (OptionCard, JobOffer, CardOffer) share the same untested refusal path, so one pass across all of them fits better than an 8.4-only test.
    location: >-
      frontend/src/features/belongings/GiftMopedOffer.tsx:take
    severity: low
---

<intent-contract>

## Intent

**Problem:** A player with the moped licence can only buy a moped. FR-29 and FR-55 also promise a family message that now and then offers a used moped as a gift: a drawn offer with a chance per in-game year from config, at most once per playthrough, takeable only in the month it arrives. Nothing in the engine can draw an offer yet (FR-29, FR-54, FR-55, FR-12, FR-23, FR-34, NFR-4, NFR-7; rule 14; AD-6, AD-8, AD-9, AD-13, AD-16, AD-21; UX-DR31).

**Approach:** Add a drawn offer to the shared selection step: a new message arrival `drawn_offer` with required and blocking flags and a config chance per in-game year. Each game year gets one stored draw that says whether the offer comes and in which month. `phone` proposes it with its other drawn messages and marks the row. `belongings` adds `take_gift_moped{}`: a choice with no money that stores a used moped at the used price, so every rule from 8.3 applies (costs, resale value, sale, the parents' share, `owns_moped`). The thread shows `belongings`' gift card with «Ta imot».

## Boundaries & Constraints

**Always:** refusals come before any write (NFR-7: `wrong_step` before the setup is done, otherwise `invalid_option`). A gift moves no money and makes no ledger call (spine, ledger rule). Its insurance and fuel are charged under the gift choice's cause through 8.3's `apply_moped_costs`. Draws go through `ctx.draws` and are stored. `belongings` writes only its own section and reads only facts and kernel sections. Texts are T-690–T-699 and the message is M-081 (both reserved on #294). The new figure goes into both `figures.yaml` files, at the end of 8.3's moped block. Regenerate `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts` and `ci-*.json`. Never edit them by hand.

**Never:** `credit`, `ledger.py`, `work/`, new refusal codes or system causes, a `STATE_SCHEMA` bump, the car-licence gift (8.5), the crisis sale (7.7), extra shifts as a drawn offer (6.6), e2e changes to shared files, and edits to `content/library/test-v1` other than the required texts.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Offer arrives | licence, no moped, the year's draw hits with this month as its slot | M-081 is stored as an offer in `messages.arrived`, outside the cap; the phone row has `drawn_offer: gift_moped`; `belongings.gift` is `available` | N/A |
| Draw misses | outcome ≥ chance × 10 000, or the slot is another month | no M-081 this month; the draw is stored at the year's first month | N/A |
| Not eligible | no licence, or `owns_moped` | not proposed or kept; no draw for that month | N/A |
| Once | M-081 arrived before | never again | N/A |
| Take | the gift's month | used moped, `start_value` 11 645, `gift` true, record kind `option` on `moped` with option 2, no ledger entry; share drawn if not yet drawn | N/A |
| Costs and value | gift in month m, kept 26 months | costs from m+1 (insurance 250 or 125, fuel 186 in April-October), no ticket; value 7 860 kr (addendum UJ-4) | N/A |
| Late | a month after it arrived | `gift.status` `expired`, «Tilbudet varte ut <måned>.» | refused (`invalid_option`), state unchanged |
| Twice | taken, or taken and sold in the same month | `taken`, «Du tok imot mopeden.» | refused, state unchanged |
| Sold at once (PR #405 review) | gift taken this month, `sell_moped` | owned row: «Selg» locked, «Du kan selge gavemopeden fra neste måned.» (T-699) | refused `invalid_option`, state unchanged; from the next month it sells |
| Bought first | bought a moped in the gift's month | `blocked`, «Du har allerede en moped.» | refused, state unchanged |
| No offer | the action with no gift message this month | `gift` null | refused, state unchanged |

</intent-contract>

## Code Map

- `backend/app/shared/engine/content_model.py:1229-1335` -- add `DrawnOfferArrival{type: drawn_offer, offer: DrawnOfferKind ("gift_moped"), chance: Name, requires_flags, blocks_flags}` to `Arrival`, `ARRIVAL_PLACEHOLDERS`, and `Message._kind_matches_arrival` (kind offer goes with offer or drawn_offer). Add the figure `gift_moped_chance` after `moped_parents_insurance_share` (`ConfigFigures` :480, `_moped_ok` :664). Add the belongings text keys to `BELONGINGS_PLACEHOLDERS` :1780.
- `backend/app/shared/engine/selection.py` -- `message_eligible` and `eligible_messages` accept the drawn offer (drawn, category offer, flags, never arrived before). `select_messages` keeps a drawn offer only when the year draw hits this month (`_drawn_offer_arrives`).
- `backend/app/shared/engine/draws.py` -- `drawn_offer_key(message_id)`.
- `backend/app/shared/content/check.py:814,870,838` -- flags in `_arrival_flags`, the chance must name a Rate figure from 0 to 1 (`_message_errors` with figures), at most one message per drawn-offer kind (`message_errors`).
- `backend/app/features/phone/engine/messages.py:propose_drawn_messages` -- also proposes drawn offers (`category="offer", drawn=True`). `phone/engine/view.py` -- `MessageRowView.drawn_offer` (Touches: phone. Reason: the inbox and the proposer are phone's, and the thread finds the gift card by it).
- `backend/app/features/belongings/engine/section.py` -- `OwnedMoped.gift: bool = False`.
- `backend/app/features/belongings/engine/moped.py` -- lift the share draw into a helper. Add `GIFT_OPTION = 2`, `gift_offer(state, library)` (the arrived M-081 and its month), `gift_state`, `TakeGiftMopedAction` and `apply_take_gift_moped`.
- `backend/app/features/belongings/engine/moped_view.py` -- `GiftMopedView` and `BelongingsPart.gift`. The owned row's first line is `moped.gift` for a gift.
- `backend/app/features/belongings/contrib.py` -- the action.
- `backend/app/features/year/engine/choices.py:open_direct`, `explain/engine/view.py:option_name` -- read only. The gift record is named «Egen moped», and its choice money is its running costs.
- `content/library/v1/messages/M-081.yaml` (new); texts T-690+ in v1 and test-v1; `content/config/{v1,test-v1}/figures.yaml`; `engine_fixtures.py`; `options/moped_licence.yaml` tip (fuel «hver måned» corrected).
- Frontend: `features/belongings/GiftMopedOffer.tsx` (+ css, test); `app/(start)/mobil/PhoneStatus.tsx` `answerFor`; `shared/api/messages.ts` (an announcement).

## Tasks & Acceptance

**Execution:**
- [x] `content_model.py`, `draws.py`, `selection.py` -- drawn offer arrival and year draw -- FR-55 drawn offers.
- [x] `check.py` -- arrival flags, chance figure, one per kind -- the content check guards it.
- [x] Both `figures.yaml`, `engine_fixtures.py` -- `gift_moped_chance` "0.25" (tuning).
- [x] `phone/engine/{messages,view}.py` -- proposer and `drawn_offer` on the row.
- [x] `belongings/engine/{section,moped,moped_view}.py`, `contrib.py` -- the action, the share helper and the view.
- [x] M-081, texts T-690+ (v1, test-v1), the licence tip fix.
- [x] Tests: selection unit tests (hit, miss, slot, flags, once, stored key), check tests, `belongings/tests/test_moped_gift.py` (refusals, take, view statuses), `backend/tests/test_moped_gift.py` (whole kernel on v1: arrival through a pre-filled draw, take, costs, the 7 860 kr value, the ticket swap, the room, the sale). Update existing tests that list arrivals, fields or kernel orders.
- [x] Frontend: `GiftMopedOffer` with tests and the route's answer; regenerate the API files and `ci-*.json`.
- [x] Docs: spine (AD-6 draw, AD-8 drawn offers, Actions, View parts, Facts note), PRD FR-29/FR-55 as-built note, `epics.md` 8.4 note, EXPERIENCE «Open options» (gift card), `sprint-status.yaml` (8.4 → `review`).

**Acceptance Criteria:**
- Given v1, when the content check runs, then it passes with M-081, the texts and the figure.
- Given a gift moped, when the hub and the bank are shown, then the room's moped layer is `owned`, and the bank shows «Mopeden din» with «Fikk den i gave.» and «Selg» and no buy rows.
- Given a gift moped sold, when the next month opens, then the ticket comes back (from 18) and there is no moped cost.

## Spec Change Log

### 2026-12-11 — PR #405 code review (the coordinator's decisions)
- **Gift sold in its own month (important):** the triage row that rejected it is overruled. `can_sell(moped, month)` in `moped.py` refuses `sell_moped` with `invalid_option` for a gift moped in the month it was taken; `OwnedMopedView.sell_reason` (T-699, `moped.sell_later`, «Du kan selge gavemopeden fra neste måned.») locks «Selg» with that reason, which `OwnedMoped.tsx` shows through `LockedButton` (UX-DR31 meta line, no sheet). Bought mopeds are unchanged. PRD FR-29 note, EXPERIENCE «Open options», and the `deferred-work.md` entry (gift half resolved) are updated.
- **Mid-year chance (nit):** chosen: draw the month only among the remaining months. The year draw is made in the year's first eligible month among `(12 − place) × 10 000` outcomes and stored as the absolute index (`Draws.draw(..., value=...)`), so the stored format and `divmod` reading are unchanged and a player eligible from month 13 or 18 keeps the full 0.25. Why not just document the lower chance: the PRD says «a chance per in-game year», and the fix is three lines with no new draw key. PRD FR-55 note, spine AD-8 note, the `figures.yaml` source, and the selection docstrings are updated. The test `test_eligible_only_after_the_drawn_month_misses_that_year` is replaced by `test_eligible_from_mid_year_the_month_is_drawn_among_the_remaining_ones`.
- **FR-18 row on the gift (nit):** the triage row that rejected it is overruled. `gift_state` now takes the config and checks `row_for(config, MOPED_OPTION, goal)` (none: no gift card, and the take is refused) and `has_opened`/`has_closed` (outside the row's months: `expired`, refused).
- **The expired line's year (nit):** `_gift_status_text` gets the month formatted with `open_month` and `start_year` (Story 9.1), so an offer from an earlier year reads «Tilbudet varte ut mai 2027.».
- **Content check (nit):** `option_errors` requires the item `DRAWN_OFFER_ITEMS[offer]` (`moped` for `gift_moped`) in `options/` for a drawn offer.
- IDs: T-699 (v1 and test-v1). No new content IDs.

## Review Triage Log

### 2026-12-11 — Review pass
- verdicts: 26 findings — high 0, medium 0, low 17, false 9, maybe-false 0
- findings:
  - `[false]` `[reject]` (intent) The mechanism lives in the shared selection step and `phone`, not only in `belongings` as the epic's extension points said. This is a deliberate, documented deviation (Design Notes; dated notes in epics, spine AD-8 and PRD FR-55): AD-8 gives the draw of what arrives to the step, so no outcome breaks.
  - `[false]` `[reject]` (intent) `derived_flags_changed` and a room «changed» line aren't used for the gift. It is taken in the thread, not on a result screen, so no result line exists. The room follows `owns_moped` on the next view (tested), as after 8.3's purchase. The spine's Facts note says so.
  - `[low]` `[patch]` (intent) The part-year consequence of one draw per year was documented but untested. Added `test_eligible_only_after_the_drawn_month_misses_that_year`.
  - `[false]` `[reject]` (intent) `gift_moped_chance` isn't on the line right after `price_moped_drive_belt`. The brief placed new keys in the belongings block where 8.3 put its own, and that block follows drive_belt. The key sits at the end of it.
  - `[false]` `[reject]` (intent) The licence tip says «bensin deler av året» and doesn't name April-October. That matches 8.3's own wording, and the months are config (`moped_fuel_months`), so naming them in text would duplicate config.
  - `[false]` `[reject]` (intent) No e2e. The caller's rules say no e2e locally and at most one new file. Behaviour is covered by whole-kernel tests on v1 and component tests.
  - `[false]` `[reject]` (intent) The spec isn't in the review diff. It was left out of the review diff on purpose (it goes to the edge-case layer as claims) and is committed with the code.
  - `[low]` `[defer]` (verification gap) A refused `take_gift_moped` isn't tested for «no announcement». Deferred as filed: the sibling cards share the gap (frontmatter).
  - `[low]` `[patch]` (blind) The spine's Actions-row 8.4 note was in the «used by» cell. Moved after the 8.3 note in the middle cell.
  - `[low]` `[patch]` (blind) The spine's AD-16 8.4 note came before the 8.3 note that introduces `OwnedMoped`. Reordered.
  - `[false]` `[reject]` (blind) The spec is missing from the patch. Same as the intent row above.
  - `[low]` `[patch]` (blind) `deferred-work.md`'s 6.6/8.4 kind-offer entry and the T-341 «Kjøpt.» entry named 8.4 and weren't resolved. Both are marked «(Resolved 2026-12-11 by Story 8.4: …)».
  - `[false]` `[reject]` (blind) «Rate figure» really means any Decimal figure. Every Decimal figure in `ConfigFigures` is declared `Figure[Rate]` (`summer_job_hours` included), so the check matches the declared type exactly. The 0-1 bound is the guard.
  - `[low]` `[patch]` (blind) The spine said «one message per offer kind», but the code allows zero. Reworded to «at most one»: zero is right, since the gift can be cut and test-v1 has none.
  - `[low]` `[patch]` (blind) Two test docstrings claimed more than they checked. The «once» test now also asserts that nothing is stored with no pre-fill, and the no-money docstring now says «an empty account».
  - `[low]` `[patch]` (blind) The part-year rule was untested. Same fix as the intent row above.
  - `[low]` `[reject → patched in PR #405 review]` (blind) The gift skips the moped row's FR-18 window and goal lock. Unreachable in v1: the `moped` row has no `closes` and no goal restriction, and the licence it requires opens in the same month 13. Mirroring `require_open` would add a branch for a config no one has.
  - `[low]` `[reject]` (blind) M-081 can arrive in month 60. A gift then is harmless: no cost runs after month 60, and rule 13 doesn't count belongings. Blocking it would need an age or last-month field for a case that does no harm.
  - `[low]` `[reject]` (blind) «Du tok imot mopeden.» is announced and then focused. Same pattern as 6.3's `JobOffer` (announce, then focus the «Du har tatt denne jobben.» line), so the thread behaves the same everywhere.
  - `[low]` `[reject]` (blind) «Hvorfor?» naming of the gift is untested. `explain`'s `option_name` names every kind-`option` record by its item generically, and 5.4/8.3 tests already cover that path. The ending test covers the gift's record.
  - `[low]` `[reject]` (blind) Gaps on non-available paths. The licence-blocked line is unreachable, because the arrival requires the licence and it is never lost. A non-available status always has a `status_text`. A refusal shows the chrome line, as on every other card.
  - `[false]` `[reject]` (blind) The licence tip change is out of scope. The caller's intent asked for it explicitly. It is recorded in the spec and the Auto Run Result.
  - `[low]` `[patch]` (blind) The API test copy of M-081 differs from v1 without a reason. Added a comment: the test content's lists have neither `has_moped_licence` nor `family`, and its moped needs no licence.
  - `[low]` `[reject → patched in PR #405 review]` (edge case) A gift taken and sold in the same month brings 11 645 kr in cash. This follows rule 14 (0 months owned) and FR-29 («sell in any month at its current resale value»). It is a design question, added to 8.3's same-month-sale rule question in `deferred-work.md` for the group.
  - `[low]` `[reject]` (edge case) In a completed life the gift card shows `available` with a locked button and no reason. The phone sits behind the ending's full-screen gate then, and 8.3 rejected the same per-button reason for the same reason.
  - `[low]` `[patch]` (edge case) A missing M-081 passes the check silently. Same root as the blind row: zero is valid because the gift can be cut, so the spine now says «at most one».

## Design Notes

**The cached epic context is used as is.** Some planning files are newer than `epic-8-context.md`, but they only add as-built notes from 7.1, 8.2, 8.3 and 9.2. Those were read directly, through the 8.3 spec and the diff of the planning docs. Recompiling would rewrite a shared file that the parallel 8.11 run also uses.

**A generic drawn offer in the selection step, not a draw in `belongings`.** AD-8 says that proposers never draw and that the step decides what arrives, and a drawn offer's arrival is a message arrival. So the step owns the draw, as it owns the message slots. `chance` names a config `Rate` figure, following 3.5's precedent where an expense's `amount` names an int figure. 6.6's extra shifts can reuse the arrival with their own `offer` kind. Consequence: `belongings` has no proposer of its own, because phone's drawn proposer covers it. The epics extension point («selection proposers») gets a note.

**Chance per in-game year: one draw per year.** In the first eligible month of a game year, the step draws `drawn_offer:<id>` at the year's first month (as 3.5 stores its plans) among 12 × 10 000 outcomes, then `slot, outcome = divmod(index, 10 000)`. The offer arrives in the month whose place in the year is `slot` (0-11) when `outcome < chance × 10 000` and the player is eligible that month. A player eligible all year then gets it with exactly the configured chance. A player who becomes eligible after the drawn month misses that year. Chance "0.25" (tuning): with the licence from 16 and no purchase, the chance of at least one offer over years 2-5 is about 68 %. Brief addendum: «tuning value».

**Own action, not an effect handler.** 8.3 already buys the moped with its own action, because rule 14's start value isn't an option price. The gift follows it: `take_gift_moped{}` writes a record of kind `option` on `moped` with option 2 (0 = buy, 1 = sale), so the ending and «Hvorfor?» name it «Egen moped» and count its running costs. No `result_line()` is needed: a gift is taken in the thread, not on a result screen, and the room follows `owns_moped` on the next view, as after a purchase. The epics extension point («effect handlers») and the spine's note («8.4's gift … needs a `result_line()`») get a dated note.

**Guards.** The offer is the arrived M-081, found by its arrival kind `gift_moped` in `messages.arrived`. It can be taken only while its month is the open month, no gift record exists (once), no moped is owned, and the item's `requires` (the licence) are met. A gift moped is `used`, with `start_value` = `price_moped_used`, and the parents' share is drawn if it hasn't been drawn yet.

**Texts (kind `belongings`, drafts).** T-690 `moped.gift` «Fikk den i gave.»; T-691 `gift.name` «Brukt moped i gave»; T-692 `gift.description` «Rundt sju-åtte år gammel. Den er gratis, men forsikring og bensin kommer i tillegg.»; T-693 `gift.value` {amount} «Verdi {amount}»; T-694 `gift.take` «Ta imot»; T-695 `gift.taken` «Du tok imot mopeden.»; T-696 `gift.expired` {month} «Tilbudet varte ut {month}.»; T-697 `gift.owned` «Du har allerede en moped.». M-081 from `family`: «{nickname}, du har flaks! Onkel Per skal kvitte seg med den gamle mopeden sin, og du kan få den gratis hvis du vil. Forsikring og bensin betaler du selv.» This states the luck as a fact (FR-29).

**View `gift`.** Null until M-081 has arrived. After that it has `month`, `name`, `description`, `tip` (the item's tip), `value_text`, `status` (`available|taken|expired|blocked`), `status_text` (None while available), `action_label` and `locked` (not available, or `can_act` false). Taken is checked first, then expired, then blocked.

**Frontend.** Load `impeccable`. The card follows DESIGN «Option row» in its card form: the name with the value at its right, the description, the tip, then «Ta imot» as the primary button. It is locked offline, while an action is saving, and when `locked` is set. Other statuses show their line. On success it announces «Du tok imot mopeden.» and moves focus to the status line. Before changing any shared text, search `frontend/e2e`. Add no e2e.

**Working place and commands.** Work only in `/Users/saranaess/Documents/IBE160/G13-dahl-eggen-naess-ring/.claude/worktrees/story-8.4` (absolute paths, `cd` in every shell call; never the main folder or other worktrees, where a parallel run builds 8.11). Tests use the database `lifemode_b2` (`APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode_b2`), only the affected tests, never e2e locally. Regenerate `backend/tests/kernel_order.txt` and `backend/tests/state_schema.json` with `cd backend && uv run python -m tests.test_kernel`; regenerate `openapi.json`, `frontend/src/shared/api/schema.d.ts` and any `ci-*.json` view fixtures as the README's «Tester og sjekker» says. Run the content check after content changes. In `sprint-status.yaml` change only the 8.4 line. Don't commit; the caller commits.

## Verification

**Commands:**
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode_b2 uv run pytest app/features/belongings app/features/phone app/shared/tests tests/test_moped.py tests/test_moped_gift.py tests/test_moped_licence.py tests/test_kernel.py tests/test_content_check.py tests/test_content_loader.py tests/test_openapi.py tests/test_seed.py -n auto --dist load` -- expected: all pass.
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports` -- expected: clean.
- `cd backend && uv run python -m app.cli content check` -- expected: 0 errors.
- `cd frontend && npm run typecheck && npm run tokens:check && npm run api:check && npm run lint && npm test` -- expected: pass.

## Auto Run Result

**Summary.** A player with the moped licence and no moped can now get M-081 from Mamma: a drawn offer of a used moped as a gift. The shared selection step gained a generic drawn offer (arrival `drawn_offer`). Each game year has one draw at the year's first month among 12 × 10 000 outcomes, which picks a month and an outcome against the config chance `gift_moped_chance` (0.25 per year, tuning). The offer comes at most once, sits outside the message cap, and is proposed by `phone`'s drawn proposer. In the thread, `belongings`' gift card offers «Ta imot» (`take_gift_moped{}`), only in the offer's month. Taking it records a choice of kind `option` on `moped` with option 2, makes no ledger call, and stores a used moped at 11 645 kr with `gift` set. From there every 8.3 rule applies: insurance and fuel from the next month under the gift's cause, no ticket while owned, rule 14's value (7 860 kr after 26 months), the sale, the parents' share (drawn if not yet), the room layer and «Egen moped» on the ending.

**IDs used.** Texts T-690–T-698 (T-698 added at the merge of main, below; T-699 left free), message M-081 (M-082–M-084 left free); all reserved on #294.

**Files changed.**
- Shared engine: `content_model.py` (`DrawnOfferArrival`, `GIFT_MOPED`, figure `gift_moped_chance`, eight `belongings` keys), `draws.py` (`drawn_offer_key`), `selection.py` (eligibility and the year draw), `content/check.py` (flags, the chance figure, at most one per kind).
- `phone`: `messages.py` (drawn offers proposed), `view.py` (`MessageRowView.drawn_offer`).
- `belongings`: `section.py` (`OwnedMoped.gift`), `moped.py` (`_parents_pay`, gift state, `take_gift_moped`), `moped_view.py` (`gift` card, «Fikk den i gave.»), `contrib.py`.
- Content: `messages/M-081.yaml`, texts T-690–T-697 in v1 and test-v1, `gift_moped_chance` in both `figures.yaml` (end of 8.3's moped block), and the tip in `options/moped_licence.yaml` (fuel «hver måned» corrected to «forsikring hver måned og bensin deler av året», as 8.3 asked).
- Frontend: `features/belongings/GiftMopedOffer.tsx` (+ css, tests), `app/(start)/mobil/PhoneStatus.tsx` (+ tests), `shared/api/messages.ts`, fixtures.
- Tests: `belongings/tests/test_moped_gift.py`, `backend/tests/test_moped_gift.py` (new). Selection, check, content model and loader, phone, kernel, API and licence tests updated. Regenerated `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts` and `ci-*.json`.
- Docs: spine (AD-6, AD-8, AD-16, Actions, View parts), PRD FR-29/FR-55, `epics.md` (8.4 note on extension points), EXPERIENCE «Open options», `deferred-work.md`, `sprint-status.yaml` (8.4 → review).

**Deviations from the story (recorded in epics, spine and PRD).** No `belongings` proposer and no effect handler: the selection step owns the drawn offer's draw (AD-8), and the gift is taken with `belongings`' own action, as 8.3 buys the moped. No `result_line()`: the gift is taken in the thread, so the room follows `owns_moped` on the next view. «Chance per in-game year» is one draw per year, so a player who becomes eligible after the drawn month misses that year. The cached `epic-8-context.md` was used although planning files are newer: the newer changes were only as-built notes, read directly (Design Notes).

**Review.** 26 findings (high 0, medium 0, low 17, false 9). Patched: 9 low rows (7 distinct fixes: spine cell, spine order, «at most one», deferred-work resolutions and the gift's same-month sale, test docstrings and the «once» store check, the part-year test, the conftest comment). Deferred: 1 low (refusal-announcement test for every action card; frontmatter). Rejected: 16, each with its reason in the triage log.

**Follow-up review recommended:** false. Only low rows were patched, and they are docs, test docstrings and one new test.

**Verification.** Backend, the spec's command plus `tests/test_game_api.py` on `lifemode_b2`: 1448 passed after the patches. `ruff check`, `ruff format --check`, `lint-imports`: clean. Content check: 0 schema errors, 0 failed gates. Frontend before the patches (none touched the frontend): `typecheck`, `tokens:check`, `api:check`, `lint`, `npm test` (868 passed). No e2e run locally.

**Residual risks.** Pakke A and 8.11 change the same generated files, so `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts` and `ci-*.json` must be regenerated on merge. M-081 now appears at random in v1 runs that hold the licence and no moped. 6.6's extra shifts will add their own `DrawnOfferKind`, and possibly a per-month chance. All texts are drafts. The chance is a tuning value.

**Merge of main (8.3 #400 with its review fixes, 9.3 #399, 7.2 #401).** Main's 8.3 moved the moped's option indexes into `content_model.py` (`MOPED_BUY_OPTION`, `MOPED_SELL_OPTION`), so the gift's index joins them as `MOPED_GIFT_OPTION = 2`, and `belongings` imports all three. The ending's moped line now has no figure («Uten mopeden hadde du sluppet kjøpet, …», T-626), which is wrong for a gift. So the ending gets its own line for a gift, `line.moped_gift` (T-698, v1 and test-v1: «Uten gavemopeden hadde du sluppet forsikringen og bensinen, men tatt bussen …»), which names no purchase. The «Forenklet» disclosure D9 (running costs under a moped's cause) now also counts the gift's cause. Both have tests: the whole-kernel ending test and `test_a_gift_mopeds_running_costs_show_d9_too`. Text kinds keep both `moped.sale` and the gift keys. The spine, PRD and EXPERIENCE conflicts keep main's text, with the 8.4 notes after the 8.3 notes. `kernel_order.txt`, `state_schema.json`, `openapi.json` and `schema.d.ts` were regenerated from main's versions, and `lifemode_b2` was migrated, reseeded and dumped: the `ci-*.json` came out the same. 7.2's card in `ledger.pay` doesn't concern the gift, which makes no ledger call. After the merge: backend (affected sets plus `year`, `explain` and `test_game_api.py`) 1610+ passed; ruff, format, lint-imports and the content check are clean; frontend typecheck, tokens, api:check and lint pass, and `npm test` gives 928 passed.

