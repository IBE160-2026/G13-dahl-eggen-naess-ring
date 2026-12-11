---
title: 'Story 8.5: Get the car licence and borrow the car'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_revision: 'e973951d9725c60fa792aebc34c94d65fcab468a'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-8-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-8-4-get-a-moped-as-a-gift.md'
warnings: ['oversized']
deferred:
  - summary: >-
      A life already past month 37 when this ships has no draw until its next month opens; until then «Billappen» is shown blocked with «Familien har ikke sagt ennå om de gir deg billappen.» and take_option refuses it (resolved in the review of PR #450: the item requires `car_licence_gift_missed`).
    evidence: |-
      The item's condition `car_licence_gift_missed` (a derived flag) is unset until the draw. Only documents from before the story, for one month.
    location: >-
      content/library/v1/options/car_licence.yaml:requires
    severity: low
  - summary: >-
      Car fuel shows as the generic cost label in the bank's transaction rows and Hjem's month summary (money's COST_KINDS), as the moped's costs already do; «Hvorfor?» and «Hva kommer neste måned» name it «Bensin til bilen».
    evidence: |-
      money/engine/view.py COST_KINDS maps only the mobile and the ticket; same deferred item as 8.3's moped labels.
    location: >-
      backend/app/features/money/engine/view.py:COST_KINDS
    severity: low
---

<intent-contract>

## Intent

**Problem:** At 18 nothing happens with the car licence: no gift draw in month 37, no family message, no paid licence item, nothing provides `has_car_licence` or `borrows_car`, so the room's car-licence state, A-022 «Biltur med venner» and its invitation M-054 can only be reached with prepared flags, and there is no car fuel (FR-30, FR-23, FR-18, FR-48, FR-55, FR-34, FR-36, FR-57, NFR-4, NFR-7, NFR-8; AD-6, AD-8, AD-9, AD-13, AD-16, AD-21; UX-DR8, UX-DR11, UX-DR17, UX-DR23, UX-DR31).

**Approach:** `belongings` draws the gift once when the car-licence FR-18 row opens (month 37), stores it, and gives the licence at once on a hit; its proposer sends the family's gift message M-181 (a new triggered offer arrival `family_gift`), and without the gift `phone`'s offer proposer sends M-180, the paid licence's offer (blocked by `has_car_licence`). The paid licence is the open option `car_licence` (`take_option`, `{kind: licence, licence: car}`, the sourced 32 500 kr). With a licence, `borrow_car{borrow}` starts or stops borrowing from next month; a fixed-cost step charges 658 kr fuel each borrowed month, card first, under the new system cause `car_fuel`, and lists it as next month's cost. The bank shows `belongings`' car panel after the moped panel.

## Boundaries & Constraints

**Always:** refusals before any write (NFR-7: `wrong_step` before the setup, else `invalid_option`); draws only through `ctx.draws`, stored (AD-6); money only through `ledger.pay` (row `always`, `card=ledger.card_use(ctx.facts)`); `belongings` imports no slice and writes only its own section; figures with source and date next to the moped's figures in both `figures.yaml`; every text in content (kind `belongings`/`explain`), drafts (NFR-8), IDs only from #294's 8.5 row: T-820–T-839, E-140–E-149, M-180–M-189, A-070–A-074, U-060–U-064, R-010–R-014; orders: fact `has_car_licence` 92, `borrows_car` 93, upcoming cost 31, fixed-cost steps 21 (draw) and 25 (fuel); additive edits in `belongings/contrib.py` so 7.7's crisis-sale line merges; generated files regenerated, never hand-edited; `sprint-status.yaml` only the 8.5 line (to `review`).

**Never:** `kernel.py`, the `credit` slice, the `explain` slice's code, year-4 content (8.9), a `STATE_SCHEMA` bump, a new refusal code, car events (content for 8.9/8.10: this story provides the flag), a driving game (V2), owning a car, changes to shared e2e files.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Gift | month 37 opens, draw index < chance × 10 000 | licence stored (month 37, `car_licence_gift` true), no money moved; M-181 arrives (outside the cap); no M-180; room licence layer `car`; «Billappen» not listed | N/A |
| No gift | month 37 opens, draw misses | `car_licence_gift` false; M-180 arrives with the `car_licence` option card at 32 500 kr | N/A |
| Draw once | any later month | stored result read, no new draw, no second message | N/A |
| Late document | a life past 37 with no stored draw | drawn at the next month that opens; message that month | N/A |
| Pay | no gift, month 37+, 40 000 kr | 32 500 kr paid (current, then savings) under `choice:<seq>`; `has_car_licence` | N/A |
| Paid too early | month 36 | listed `locked` «fra 18 år» | `take_option` refused `invalid_option`, state unchanged |
| Paid after gift / twice | licence held | `taken`, not listed, no offer | refused, unchanged |
| Paid before the draw | licence row open, no stored draw (late document) | — | refused `invalid_option` (the item requires `car_licence_gift_missed`; the bank shows it blocked with its line), unchanged |
| Start borrowing | licence, month M | `borrows_car` false in M; car panel «Du låner bilen fra <M+1>.»; upcoming lists 658 kr | N/A |
| Borrowed month | M+1 opens | 658 kr `out/costs` under `system:car_fuel`, on the card when card use is on and it fits, else accounts; `borrows_car` true; ticket (from 18) and moped costs still charged | N/A |
| Stop | borrowing, stop in M | M already charged; from M+1 no fuel, `borrows_car` false | N/A |
| Undo | start then stop in the same month (or the reverse) | nothing changes next month | N/A |
| No licence | `borrow_car` without licence | — | refused `invalid_option`, unchanged |
| Setup open | any belongings action before the pengegave | — | refused `wrong_step` |
| Month 60 | borrow control | locked with «Siste måned …» | N/A |

</intent-contract>

## Code Map

- `backend/app/features/belongings/engine/section.py` -- add `car_licence_month`, `car_licence_gift: bool | None`, `car: CarBorrowing{borrowing, chosen}` (defaults: no schema bump).
- `backend/app/features/belongings/engine/licences.py` -- `Licence` gets `car`, `LICENCES` the car row; `licence_possible` for `car` also needs the stored draw to be a miss; `provide_has_car_licence`.
- `backend/app/features/belongings/engine/car.py` (new) -- `apply_car_licence_draw` (slot `fixed_costs` 21), `propose_car_licence_message` (proposer `message` 33), `BorrowCarAction`/`apply_borrow_car`, `apply_car_fuel` (slot `fixed_costs` 25), `provide_borrows_car`, `car_state` for the view. Reuse `can_act`, `_goal` style from `moped.py`, `row_for`/`has_opened` from `shared/engine/unlocks.py`.
- `backend/app/features/belongings/engine/upcoming.py` -- `upcoming_car_fuel` (order 31).
- `backend/app/features/belongings/engine/moped_view.py` -- `CarView`, `BelongingsPart.car: CarView | None = None`.
- `backend/app/features/belongings/contrib.py` -- new registrations, appended after the existing lines.
- `backend/app/shared/engine/content_model.py` -- `FamilyGiftArrival{type: family_gift, gift: "car_licence"}` in `Arrival`, `OFFER_ARRIVALS`, `ARRIVAL_PLACEHOLDERS`; figures `cost_car_fuel`, `car_licence_gift_chance` after `gift_moped_chance` with `_moped_ok` range checks; belongings text keys.
- `backend/app/shared/engine/ledger.py:160` -- `car_fuel` in `SYSTEM_CAUSES` (gives `system.car_fuel`/`share.car_fuel` explain keys automatically).
- `backend/app/shared/engine/draws.py` -- `car_licence_gift_key()`.
- `backend/app/shared/content/check.py:985` -- at most one message per family-gift kind.
- `backend/app/features/money/engine/costs.py:68`, `phone/engine/options.py:apply_take_option`, `phone/engine/messages.py:propose_offer_messages`, `phone/engine/view.py:_stored_row` -- read-only: ticket untouched, the paid licence goes through `take_option`, M-180 through the offer proposer, a `family_gift` row is a plain offer row.
- `backend/app/seeded_runs.py:_takeable` -- read-only: probes `car_licence` like any open option.
- Content: `content/library/v1/options/car_licence.yaml`, `messages/M-180.yaml`, `messages/M-181.yaml`; texts T-820–T-832 in v1 and test-v1; both `figures.yaml`; `backend/app/shared/tests/engine_fixtures.py`, `backend/tests/conftest.py` figure lists.
- Frontend: `frontend/src/features/belongings/CarPanel.tsx` (+ css, test); `frontend/src/app/(start)/penger/Bank.tsx` (after `OpenOptions`; `borrow_car` counts as another action saving).
- Tests: `belongings/tests/test_car.py` (unit), `backend/tests/test_car.py` (whole kernel on v1), updates to `test_room.py` stub, kernel/content tests that list arrivals, figures, facts, orders.
- Docs: spine (AD-6, AD-8, Month-step slots, Facts, Selection proposers, Upcoming costs, Actions, View parts), PRD FR-30 as-built note, `epics.md` 8.5 note, EXPERIENCE «Open options»/bank, `deferred-work.md`, `sprint-status.yaml`.

## Tasks & Acceptance

**Execution:**
- [x] `content_model.py`, `ledger.py`, `draws.py`, `check.py` -- arrival, figures, cause, draw key, check -- the shared pieces.
- [x] Both `figures.yaml`, `engine_fixtures.py`, `conftest.py` -- `cost_car_fuel` 658 (Rule Set «Moped and car fuel use», partly sourced), `car_licence_gift_chance` "0.50" (Rule Set «Car licence gift chance», tuning).
- [x] `belongings/engine/{section,licences,car,upcoming,moped_view}.py`, `contrib.py` -- draw, gift, proposer, licence, borrowing, fuel, facts, view.
- [x] v1 `options/car_licence.yaml`, `M-180`, `M-181`; texts T-820+ in v1 and test-v1.
- [x] Tests: unit and whole-kernel tests for every matrix row; update tests listing facts, arrivals, figures, kernel orders, text counts; regenerate `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts`, `ci-*.json`.
- [x] Frontend `CarPanel` with tests, composed into `Bank.tsx` after the moped panel.
- [x] Docs and `sprint-status.yaml` (8.5 → `review`).

**Acceptance Criteria:**
- Given v1, when the content check runs, then it passes with the item, the two messages, the texts and the figures, and the offer gate counts `car_licence`.
- Given a car licence and the car borrowed while a moped is owned, when a month opens, then the month has the moped's insurance (and fuel in a fuel month) and the car's 658 kr, and «Hva kommer neste måned» listed the 658 kr the month before.
- Given `borrows_car`, when the selection step runs at 18-19, then M-054 «Biltur med venner» is eligible, and without it never.

## Spec Change Log

### 2026-12-11 — Coordinator follow-up: #423 and the open test
- **#423 (own commit).** A bought moped sold in its buying month returns its price less a random loss: a share from `moped_same_month_loss_min` 0.10 to `moped_same_month_loss_max` 0.20 (both `figures.yaml`, after `moped_value_floor`; `_moped_ok` checks shares and min <= max). It is drawn at the buy (`moped:same_month_loss`, 10 001 outcomes, the index stored, AD-6) and kept as `OwnedMoped.same_month_loss` (defaulted, no schema bump), so the bank's «Verdi nå» shows what the sale gets and a reload sells for the same amount; a second moped bought in the same month loses the same share of its own price. From the next month `resale_value` is unchanged; the gift moped's 8.4 rule (no sale in its month) is unchanged. Choice: the draw happens at the buy, not at the sale, so the view can show the exact value before the sell sheet is confirmed. PRD FR-29 note and `deferred-work.md` (spec 8.3's same-month entry) updated.
- **Open test patched.** `BankStatus.test.tsx` asserts the bank's direction toggles are described by `car-borrow-button` while `borrow_car` saves.

## Review Triage Log

### 2026-12-11 — Blind Hunter (late) and PR #450 follow-up
- verdicts: the Blind Hunter's late findings, triaged by the coordinator; /code-review high found nothing.
- findings and fixes:
  - `[medium]` `[patch]` test-v1 had the `car_licence` row and `car_licence_gift_chance` 0.50 but no M-180/M-181/item, so half its lives got the licence with no family message (FR-55) — fixed: test-v1's chance is "0" (config, so the seeded CI users are deterministic; the view fixtures are unchanged), and a new content-check rule (`family_gift_errors`, run by the loader): a library whose config has the `car_licence` row and a chance above 0 needs a `family_gift` message for the car licence. The test content tree sets the chance to 0 too (it has no M-181), so the API conftest override from the previous commit is gone.
  - `[medium]` `[patch]` `licence_possible` blocked every `{kind: licence, licence: car}` effect unless the draw missed, so no event could give the car licence — fixed: the guard moved to the paid item, which `requires` the new derived flag `car_licence_gift_missed` (`belongings` fact, order 94; `facts.DERIVED_FLAGS` and both `lists.yaml`). `licence_possible` only needs the licence not held. The car.py docstring, spine, PRD FR-30 and epics note say so. Side effect: a late document's «Billappen» card is now blocked with «Familien har ikke sagt ennå om de gir deg billappen.» (the frontmatter's deferred item is resolved).
  - `[low]` `[patch]` T-831 (`system.car_fuel`) described the payment wrongly — rewritten (draft): card only while card use is on and the amount is within the limit; otherwise the current account, savings cover what they can, and the account can go negative.
  - `[low]` `[patch]` `CarPanel` had no still-trying state — fixed as the moped's sale: «Prøver fortsatt …» on the pill and «Prøv igjen» on a chrome line under it (`stillTrying` prop from Bank); Bank's transfer section shows no retry for a car send.
  - `[low]` `[patch]` Fuel books under `system:car_fuel`, not a transport cause, against the AC/PRD wording — «as built» notes in epics 8.5 and PRD FR-23/FR-30: charged with the transport costs at the fixed-cost step, but under its own cause, since borrowing has no choice cause.
  - `[low]` `[patch]` `BelongingsSection`'s docstring was stale — updated; `state_schema.json` regenerated.
  - `[low]` `[patch]` `cost_car_fuel`'s source lacked the litre price — added NOK 20.64 a litre (petrol 95, SSB table 09654, January-September 2026 average, read 2026-11-05) in both `figures.yaml`; 31.9 l × 20.64 = 658. Status stays `partly_sourced` (the fuel use is from owner logs).
  - `[low]` `[patch]` (verification gap) `BankStatus.test.tsx` now checks the car panel comes after «Kan kjøpes eller selges».
  - `[low]` `[patch]` (verification gap) `backend/tests/test_car.py`: with month 37's capped fill full (the cap cut to one), M-181 (hit) and M-180 (miss) still arrive.
  - `[low]` `[patch]` `propose_car_licence_gift` also proposes M-180 — renamed `propose_car_licence_message`.
  - `[low]` `[defer]` Month 60 is locked in the view only: the backend still accepts `borrow_car` there; and a family gift leaves no trace on the ending (FR-42). Both are open points on PR #450.

### 2026-12-11 — Review pass
- verdicts: 9 findings triaged (Blind Hunter had not reported when the run had to hand back) — high 0, medium 0, low 6, false 1, maybe-false 0, plus 2 descriptive intent notes
- findings:
  - `[low]` `[patch]` (verification gap) No test that the bank's other controls are described by the car pill while `borrow_car` saves — not patched before hand-back; left as an open point.
  - `[low]` `[patch]` (verification gap / edge case) The spine's Actions row had the 8.5 note pasted inside 7.6's `answer_card_warning{…}` code span — fixed: span restored, note appended at the end of the cell.
  - `[low]` `[patch]` (verification gap / edge case) The spine's Upcoming costs row had the 8.5 note in an extra cell — fixed: moved inside the last cell.
  - `[low]` `[defer]` (verification gap) Fuel's bank row and Hjem label stay generic — same as 8.3's deferred moped labels (frontmatter).
  - `[low]` `[defer]` (edge case) A pre-story life past 37 sees «Billappen» takeable for one month while take_option refuses it (frontmatter).
  - `[false]` `[reject]` (edge case) «conftest.py updated» claim — the Code Map listed conftest.py as a figure list; the figures reach the API test content through engine_fixtures, and the tests pass with 0.50; no bad outcome.
  - `[low]` `[reject]` (intent) No car events — the story's flag `borrows_car` is provided and gates M-054/A-022; events are content of 8.9/8.10 (epics note).
  - `[low]` `[reject]` (intent) Draw in a month step, not the proposer — AD-8 forbids proposers to draw; recorded in epics, spine and PRD.
  - `[low]` `[reject]` (intent) Card-first only unit-tested — the card path is ledger.pay's (Story 7.2, tested there); the unit tests cover both fits and declines.

## Design Notes

**The draw lives in a month step, not a proposer.** AD-8 forbids proposers to draw, and the gift is a state change (the licence applies at once), not only a message. `work`'s `employer_offers` step (draws stored, then its own proposer sends the message) is the precedent. The step runs in the first month whose `car_licence` row is open (`has_opened`) with no stored result, so a document from before this story gets its draw at the next month it opens. Draw `car_licence:gift` among 10 000 outcomes, gift below `chance × 10 000`. The slot is `fixed_costs` (order 21, before the fuel at 25) because it must run before the selection step in the open phase and `belongings` already owns that slot's 20; it moves no money.

**The gift message is a triggered offer, `family_gift`.** FR-55: the car-licence result always arrives and nothing pushes it out, so it must be outside the cap, which the selection step gives only offers. PRD's glossary makes an offer «a message that points to … a one-time gift». A new arrival type keeps `OfferArrival` free of required flags (FR-55). The phone row is a plain offer row (no option card, no answer): the gift needs no action. The no-gift message is M-180, the paid licence's FR-18 offer (#369's offer gate), so each player gets exactly one family message in month 37.

**Borrowing is not a choice record, fuel is a system cause.** A choice record of kind `option` needs an item (`year`'s ending and `explain`'s naming read it; `explain` is off-limits). Borrowing works like the spending level: `chosen` is next month's state, applied by the fuel step, re-sending the current state clears it (undo). Fuel books under `system:car_fuel` (ledger's `SYSTEM_CAUSES`), whose «Hvorfor?» texts are content (T-831, T-832). The fuel is not counted in any choice's money on the ending (FR-42). `borrows_car` is the state of the open month: false in the month borrowing is started, true through the month it is stopped in (the month it was paid for). Month 60 is locked in the view only, like the spending level.

**The paid licence's guard.** `take_option` already refuses before the row opens and while `has_car_licence` (held flag, `once`). The item also requires the derived flag `car_licence_gift_missed` (a stored miss), so the paid licence can never come before the draw (only reachable for a late document between deploy and its next month, when the bank shows it blocked with its line). (Changed in the review of PR #450: the guard was in `licence_possible`, which blocked every car licence effect, so no event could give the licence; the effect now only needs the licence not held.)

**Choices made without asking (recorded for the group).** Gift chance 0.50 is the Rule Set's tuning row. The price 32 500 kr is the existing sourced row (Testen.no, 2026-07-24). No car events are written (content stories 8.9/8.10). No e2e: no seeded test player can borrow (test-v1 has no paid licence, and `ci-siste` is month 60, where the control is locked); behaviour is covered by whole-kernel and component tests. The cached `epic-8-context.md` is used as is: the planning changes since it are Epic 7/9 as-built notes, and recompiling a shared file risks a conflict with the parallel package.

**Texts (drafts, NFR-8).** Kind `belongings`: T-820 `car.name` «Bilen til mamma og pappa»; T-821 `car.description` «Du betaler bensinen selv når du låner bilen. Den kommer i tillegg til bussbilletten eller mopeden.»; T-822 `car.fuel` «Bensin i måneden»; T-823 `car.on` «Du låner bilen.»; T-824 `car.off` «Du låner ikke bilen nå.»; T-825 `car.starting` {month} «Du låner bilen fra {month}.»; T-826 `car.stopping` {month} «Du slutter å låne bilen fra {month}.»; T-827 `car.start` «Lån bilen»; T-828 `car.stop` «Slutt å låne»; T-829 `car.last_month` «Siste måned. Endringer her gjelder fra neste måned, så de får ingen virkning.»; T-830 `upcoming.car_fuel` «Bensin til bilen». Kind `explain`: T-831 `system.car_fuel`, T-832 `share.car_fuel` «Bensin til bilen». M-180 (family, offer `car_licence`): «Gratulerer med 18 år, {nickname}! Vi har dessverre ikke råd til å betale billappen din, men du kan ta den selv hvis du vil.» M-181 (family, `family_gift`): «Gratulerer med 18 år, {nickname}! Gaven fra oss er billappen, så du kan kjøre bil allerede nå. Du kan låne bilen vår, men bensinen betaler du selv.» Item «Billappen».

**Working place.** Only `/Users/saranaess/Documents/IBE160/G13-dahl-eggen-naess-ring/.claude/worktrees/story-8.5`; database `lifemode_d1` (`APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode_d1`); only the touched tests, never the full suite or the p90 test. Load `impeccable` for the frontend.

## Verification

**Commands:**
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode_d1 uv run pytest app/features/belongings app/features/phone app/shared/tests tests/test_car.py tests/test_moped.py tests/test_moped_gift.py tests/test_moped_licence.py tests/test_room.py tests/test_kernel.py tests/test_content_check.py tests/test_content_loader.py tests/test_openapi.py tests/test_seed.py tests/test_upcoming.py tests/test_seeded_runs.py -n auto` -- expected: all pass.
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports` -- expected: clean.
- `cd backend && uv run python -m app.cli content check` -- expected: 0 schema errors, 0 failed gates.
- `cd frontend && npm run typecheck && npm run tokens:check && npm run api:check && npm run lint && npm test` -- expected: pass.

## Auto Run Result

**Summary.** Month 37 draws the family's car-licence gift once (`car_licence:gift`, chance 0.50, `fixed_costs` 21) and stores it; a gift gives the licence at once and sends M-181 (new triggered offer arrival `family_gift`), a miss leaves M-180, the paid licence's FR-18 offer (32 500 kr, `take_option`, `{kind: licence, licence: car}`, refused before the draw and after a gift). `borrow_car{borrow}` starts or stops borrowing from next month; `fixed_costs` 25 charges 658 kr fuel each borrowed month under `system:car_fuel`, card first, on top of the ticket or the moped; upcoming cost order 31. Facts `has_car_licence` (92) and `borrows_car` (93). Bank: `CarPanel` after the moped panel.

**Verification.** Spec backend command: 1505 passed; wider set (all slice tests, explain, game API, disclosures, costs, card use, messages, year end, ending, replay, recap, refusals): 1746 passed after adding `borrow_car` to `test_game_api.py`'s valid actions. ruff, format, lint-imports clean; content check 0 errors, 0 failed gates (offer gate 7/8). Frontend typecheck, tokens, api:check, lint, 1013 tests pass. No e2e (see Design Notes).

**Follow-up review recommended:** false (no high or medium patched). The Blind Hunter layer had not reported when the run had to hand back, so its findings are not triaged here.

**Residual risks.** Generated files (`kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts`, `ci-*.json`) must be regenerated on merge with the parallel package. All texts are drafts. #423 is built on this branch in its own commit (Spec Change Log).
