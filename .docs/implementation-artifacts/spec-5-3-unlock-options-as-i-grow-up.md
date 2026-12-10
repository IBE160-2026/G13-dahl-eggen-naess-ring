---
title: 'Story 5.3: Unlock options as I grow up'
type: 'feature'
created: '2026-12-10'
baseline_commit: 'e4a4ffc507d092dcfeb0fce99f377c885a1cae61'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-5-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-5-2-get-the-right-messages-each-month.md'
warnings: [oversized]
deferred:
  - summary: >-
      After the experience closes (month 56) its /aaret post-it still shows as open in months 57-60 while require_open refuses it; it needs a closed or expired state (Story 5.4).
    evidence: |-
      year/engine/view.py sets open=opens_at(row) <= month. A yellow post-it means «not yet» (UX-DR31), so marking it locked would mislead too; expired offers are 5.4's (FR-48). Decided without a human 2026-12-10; in deferred-work.md.
    location: >-
      backend/app/features/year/engine/view.py:330
    severity: low
  - summary: >-
      Kind offer requires arrival offer (an FR-18 row), so drawn offers (extra shifts, the gift moped) and hours answers can't be kind offer until Stories 6.6 and 8.4 widen the rule.
    evidence: |-
      Message._kind_matches_arrival in content_model.py; PRD FR-54 lists offers that aren't table rows. In deferred-work.md.
    location: >-
      backend/app/shared/engine/content_model.py
    severity: low
  - summary: >-
      The month-37 car licence message carries the gift draw's result (FR-30), which a plain offer message can't express; the car licence story decides its arrival and updates the offer gate.
    evidence: |-
      An offer message has no params and at most one message per option, and the gate counts car_licence. In deferred-work.md.
    location: >-
      content/config/v1/figures.yaml unlock_table
    severity: low
---

<intent-contract>

## Intent

**Problem:** The FR-18 unlock table (config, Story 4.1) only feeds the teaser and `/aaret`. It has no offer months or last month, nothing refuses an option before it opens, and no offer message can arrive (FR-18, FR-55, FR-48, FR-15, FR-16, NFR-7; AD-6, AD-8, AD-13, AD-16, AD-21; UX-DR31; #83, #123).

**Approach:** The table gets each row's offer months and last month. The kernel's `unlocks.py` answers whether an option is open in a month and refuses it when not. `phone` proposes the offer messages due this month from the table, and the selection step lets them through outside the cap. No option is built: each row stays a row until its story adds the option and its offer message.

**Decisions (taken without a human, 2026-12-10, from PRD, spine and the caller's brief):**
- **Columns:** `offers: [months]` (FR-18 «Offer message»; empty for none) and `closes: month | None` (the last month it can be taken; only the experience, 56, has one now). Values: part-time 3, moped licence 13, summer job 18/30/42, car licence 37 (the gift-draw message, FR-30), credit card 39, consumer loan 49, experience 44 closing 56, full-time 54. Savings/BSU, moped and part-time after school have none. The summer job's per-July closing (19/31/43) and its pay months belong to the job story (6.4).
- **Open:** an option is open from the earlier of its `month` and its first offer month, to its `closes`, for its row's goal only. The full-time job is offered in 54 and starts in 55 (FR-18), so its offer must be takeable in 54. Only the month counts (FR-18 «only age unlocks»).
- **Refusal:** `require_open` raises the existing `invalid_option` (422), whose spine meaning already covers «an option not open for this player now», and NFR-7 lists «hasn't unlocked yet» with «wasn't offered». No new error code, so no API change for it. The take action that calls it comes in 5.4.
- **Offer messages:** `Message.kind` gains `offer`, with arrival `{type: offer, option, blocks_flags}`. Kind `offer` and arrival `offer` go together. Blocking flags (from facts) stand for «taken» and the one-at-a-time rule, which the option's story sets. There are no required flags: a player who doesn't qualify still gets the offer (FR-55).
- **Step:** category `offer` is triggered, never counted, never carried, and stored before the capped messages. Slot numbers for drawn messages don't change. The kernel keeps an offer candidate only when its arrival is `offer` and no blocking flag is set.
- **Content gate:** an offer message must name a row with offer months, and two offer messages for the same option fail. «Every offer row has its message» is a gate next to the size gates: it warns while the library is unfrozen and fails once it is frozen (spine: playtest minimum). v1 has no offer message yet, so it warns. Each option story adds its message.
- **Post-it and teaser:** `/aaret`'s post-its (4.2) and the teaser and recap (4.1, 4.3) already read this table. They switch from `row.month` to `opens_at(row)`, so all three agree on when an option opens. Only the full-time job changes: in month 54 its post-it is open, and the recap has no unlock teaser (nothing is left, and the ending teaser starts in 55).
- **Texts:** T-240–T-259 are reserved on #294. No new text is needed, so none are used.

## Boundaries & Constraints

**Always:** Only `unlocks.py` reads the table's months. `phone` reads `life_goal` through facts and nothing from another slice. Every registration updates `kernel_order.txt`, and `state_schema.json`, `openapi.json` and `schema.d.ts` are regenerated when they change. `messages.arrived` stays append-only.

**Never:** Building any option, its offer message in v1 or its effects (5.4, 6.3/6.4, 7.1, 7.3, 8.2–8.5). The experience's message (5.4). Expired offers in the view (5.4). Changes to `ledger.py`, `goals.py` or `money`. A frontend change beyond the regenerated types.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Offer month | fixture offer message for `credit_card`, month 39 | it arrives, before the bank and info messages, and the cap still has 3 slots | N/A |
| Not its month | same, month 38 or 40 | no offer message | N/A |
| Repeats | summer job message, months 18, 30, 42 | it arrives each time | N/A |
| Taken | blocking flag set by a fact | no offer message | N/A |
| Other goal | experience offer, goal 1, month 44 | no message; `is_open` false | `require_open` → `invalid_option` |
| Before its month | credit card, month 36 | `is_open` false | `invalid_option` |
| Full-time | month 54 / 53 | open / not open | `invalid_option` in 53 |
| Experience closes | goal 3, month 56 / 57 | open / not open | `invalid_option` in 57 |
| Row only | v1, month 3 | no offer message arrives (no message for the row) | content check warns |
| Bad content | two offer messages for one option, or one for `savings_bsu` | check fails naming the file | CI fails |
| Bad table | an offer month outside 1–60, unsorted, after `closes`, or `closes` before `month` | config refused | CI fails |

</intent-contract>

## Code Map

- `backend/app/shared/engine/content_model.py:207-243` -- `UnlockOption`, `UnlockRow` (add `offers`, `closes` and their checks); `:380` `_unlock_table_ok`; `:883-955` arrivals, `ARRIVAL_PLACEHOLDERS`, `Message` (`kind` Literal, add `OfferArrival`)
- `backend/app/shared/engine/unlocks.py` -- `unlock_rows`, `next_unlock`; add `opens_at`, `is_open`, `require_open`, `offers_due`
- `backend/app/shared/engine/selection.py:82-119,192-305` -- `MessageCategory`, `FILL_ORDER`, `message_eligible`, `eligible_messages`, `select_messages`: the `offer` category outside the cap
- `backend/app/shared/engine/refusals.py` -- `invalid_option` (reuse; no new code)
- `backend/app/features/phone/engine/messages.py`, `contrib.py` -- add `propose_offer_messages` at order 30 (after drawn 10 and bank 20)
- `backend/app/features/phone/engine/view.py:63` -- `RowKind` gains `offer`
- `backend/app/features/year/engine/view.py` -- the `/aaret` unlock list's `open` (`row.month <= month`) becomes `opens_at(row) <= month`; `app/shared/engine/view.py` `teaser_for` uses `next_unlock`, which changes inside `unlocks.py`
- `backend/app/shared/content/check.py:621-684` -- `_message_errors` (offer flags in lists), `message_errors` (offer rule; needs the config's table, so it moves to the runner or takes the table); `check_runner.py:73-122` -- add the offer gate
- `backend/app/shared/content/loader.py:307` -- where `message_errors` runs
- `content/config/{v1,test-v1}/figures.yaml:374` -- the table's new columns
- Tests: `app/shared/tests/{test_unlocks,test_messages,test_content_model}.py`, `engine_fixtures.py:343-380,640` (`UNLOCK_TABLE`, `_message`), `app/features/phone/tests/test_proposers.py`, `backend/tests/{kernel_order.txt,state_schema.json,test_content_check*.py}`
- Goldens: `openapi.json`, `frontend/src/shared/api/schema.d.ts` (the `RowKind` enum)

## Tasks & Acceptance

**Execution:**
- [x] `content_model.py`, `figures.yaml` ×2, `engine_fixtures.py` -- `offers`/`closes`, `OfferArrival`, kind `offer`, with failing-config and failing-message tests
- [x] `unlocks.py`, `selection.py`, `year/engine/view.py` -- `opens_at`, `is_open`, `require_open`, `offers_due`, `next_unlock` on `opens_at`; the offer category in the step; `/aaret`'s `open` on `opens_at`; unit tests for every matrix row
- [x] `features/phone/` -- `propose_offer_messages`, `RowKind`, registration; proposer tests and a pipeline test that a fixture offer arrives in its month
- [x] `check.py`, `check_runner.py`, `loader.py` -- the offer rules and the offer gate, with tests
- [x] `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts` -- goldens
- [x] `ARCHITECTURE-SPINE.md` (the unlock table row's columns), `epics.md` (5.3 «As built»), `deferred-work.md` (summer job closing, offer gate turns blocking with the freeze), `sprint-status.yaml` (`review`)

**Acceptance Criteria:**
- Given a playthrough played months 1–60 on v1, when each month opens, then no offer message arrives and the content check warns about the offer gate without failing.
- Given the teaser and `/aaret` in any month 1–60, when a row (for the player's goal, before its `closes`) is open by `is_open`, then its `/aaret` post-it is open and the teaser doesn't name it.

## Spec Change Log

## Review Triage Log

### 2026-12-10 — Review pass
No earlier triage logs exist for this story. Layers: intent alignment (IA), verification gap (VG), edge case hunter (EC), blind hunter (BH). Rows marked «avgjort uten menneske 2026-12-10» were settled by the loop on the caller's instruction to keep building.
- verdicts: 26 findings — high 0, medium 3, low 16, false 7, maybe-false 0
- findings:
  - `false` `reject` IA: `require_open` is reached by no action or endpoint — the intent's AC2 keeps every option «only a row» until its story, and the take action is 5.4's; the refusal is tested at the kernel helper it lives in.
  - `false` `reject` IA: offers arrive only with fixture content, never in v1 — AC2 says each option's story adds its offer message; the repo content test pins v1 at 0 of 8 offer messages.
  - `false` `reject` IA: no fact provides the blocking flags yet — those facts (`has_card`, …) come with their options (5.4, 6-8); the step's flag check is tested.
  - `medium` `patch` IA: the full-time job's opening in 54 isn't recorded in the PRD — grouped with BH4; dated notes added to PRD FR-18 and FR-15 (ccdc9b3).
  - `low` `reject` IA: the summer job is open from 18 to 60 with no July closing — already deferred to 6.4 in deferred-work.md by this story.
  - `false` `reject` IA: `/aaret` and the recap have no frontend or e2e test — the frontend didn't change; the view parts carry `open` and the teaser, and backend view tests cover both.
  - `medium` `patch` VG: the shipped v1/test-v1 `unlock_table` isn't tied to the fixture `UNLOCK_TABLE` the engine tests use — `test_repo_content_passes_the_content_check` now asserts both equal it (6912f17).
  - `low` `patch` VG: `check.py` and `check_runner.py` read `row.offers` against «only `unlocks.py` reads the months» — new `unlocks.offered_options(rows)` used by both (6912f17).
  - `low` `defer` EC: the experience's `/aaret` post-it is open in 57-60 after `closes` — a closed state is new UI (5.4's expired offers); deferred to 5.4, avgjort uten menneske 2026-12-10.
  - `low` `patch` EC: an offer month 1 passes the config but never arrives (month 1 runs no selection step) — offer months must be 2-60, with a failing-config row (6912f17).
  - `low` `reject` EC: no cap on how early an offer month may come — a config authoring slip; FR-18's only early offer is one month, and the table is pinned to the fixture now.
  - `false` `reject` EC: with no config, the offer-row check is skipped silently — the loader passes `figures=None` only when the library's config failed to load, which is already a reported error that fails the check.
  - `low` `patch` EC: `propose_offer_messages` promises id order but follows dict order — it sorts by id now (6912f17).
  - `low` `defer` BH: kind `offer` ⇔ arrival `offer` blocks drawn offers and hours answers — they belong to 6.6/8.4, which widen the rule; noted in deferred-work.md.
  - `low` `defer` BH: the car licence's month-37 message depends on the gift draw (FR-30) — the car licence story decides; noted in deferred-work.md.
  - `false` `reject` BH: an offer text can't carry the price, hours or missing amount — by design (epic 5 context «Live figures»): offer previews, missing amounts and prices are view statuses beside the text, never placeholders.
  - `medium` `patch` BH: the PRD isn't updated for the full-time job opening in 54 (CLAUDE.md) — grouped with IA; PRD FR-18 and FR-15 notes (ccdc9b3).
  - `false` `reject` BH: a «taken» flag blocks the summer job's later offers for good — flags are derived from facts each month (AD-16), so a fact like «has a summer job this year» stops only that year's offer.
  - `low` `patch` BH: offer month 1 accepted — grouped with EC; fixed (6912f17).
  - `low` `defer` BH: post-it open after `closes` — grouped with EC; deferred to 5.4.
  - `low` `patch` BH: «only `unlocks.py` reads the months» broken — grouped with VG; fixed (6912f17).
  - `low` `patch` BH: docstring promises id order — grouped with EC; fixed (6912f17).
  - `low` `patch` BH: two weak tests — the summer job test now compares every offer month for goal 1 (6912f17); the inbox test's pre-written order is a view test, and storage order is covered by `test_an_offer_arrives_first_and_the_cap_still_has_3_slots`.
  - `low` `reject` BH: the Code Map lists `loader.py` and says `message_errors` moves — the fix would edit this spec; the offer-row rule went into the per-item check through `ctx.figures`, and the `None` path is a load error (see EC).
  - `low` `reject` BH: AC1 runs on fixtures, not real v1 — the repo test pins v1's table to the fixture and v1 at 0 offer messages, so no offer can be proposed on v1.
  - `low` `patch` BH: `figures.yaml` provenance stale — `seen: 2026-12-10` and the source cites PRD FR-18 (6912f17).

## Design Notes

The offer half of the step, in short:

```python
offers = [c for c in eligible if c.category == "offer"]   # never capped or carried
...  # the capped fill as in 5.2, slots counted from 0 as before
arrived = [*offers, *capped]
```

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports && uv run python -m app.cli content check` -- expected: clean (offer gate WARN)
- `cd backend && uv run pytest app/shared app/features/phone app/features/year backend/tests/test_kernel.py backend/tests/test_openapi.py backend/tests/test_content*.py` -- expected: pass
- `cd frontend && npm run api:check && npm run typecheck` -- expected: pass

## Auto Run Result

Status: done (2026-12-10).

**Summary:** The FR-18 table got offer months and a last month; the kernel answers when an option is open (`opens_at`, `is_open`, `require_open` → `invalid_option`, `offers_due`, `offered_options`); `phone` proposes the offer messages due this month, and the selection step lets them through first, outside the cap and never carried; the teaser, recap and `/aaret` use the same opening month; the content check knows offer messages and has an offer gate (warns now, fails once frozen). No option or offer content is built: v1 has 0 of 8 offer messages.

**Files changed:**
- `backend/app/shared/engine/content_model.py` -- `UnlockRow.offers`/`closes` with checks (offer months 2-60), `OfferArrival`, kind `offer`
- `backend/app/shared/engine/unlocks.py` -- `opens_at`, `is_open`, `require_open`, `offers_due`, `offered_options`; `next_unlock` on `opens_at`
- `backend/app/shared/engine/selection.py` -- category `offer` outside the cap
- `backend/app/features/phone/engine/messages.py`, `contrib.py`, `engine/view.py` -- offer proposer (order 30), `RowKind` `offer`
- `backend/app/features/year/engine/view.py` -- `/aaret` post-its open at `opens_at`
- `backend/app/shared/content/check.py`, `check_runner.py` -- offer rules and the offer gate
- `content/config/{v1,test-v1}/figures.yaml` -- the table's new columns
- tests and fixtures in `app/shared/tests`, `app/features/{phone,year}/tests`, `backend/tests`; goldens `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts`
- docs: `ARCHITECTURE-SPINE.md`, `prd.md` (FR-18, FR-15 notes), `epics.md`, `deferred-work.md`, `sprint-status.yaml`

**Review:** 26 findings. Patched: 2 medium entries (the PRD note; the shipped table pinned to the fixture) and 5 low entries (offered_options, offer months 2-60, id order, the summer job test, provenance). Deferred: post-it after `closes` (5.4), offer kind for drawn offers (6.6/8.4), car licence message (8.x). Rejected: 7 false and 6 low, each with its reason in the triage log.

**Follow-up review:** not recommended. Two medium entries were patched (PRD note, config pin), but both are verified (doc text; the pin test ran green), so no unverified risk can be named. Patched counts: medium 2 entries, low 5 entries.

**Verification:** `ruff check`, `ruff format --check`, `lint-imports` (4 kept), `app.cli content check` (passed, 10 warnings incl. the offer gate on v1 and test-v1); pytest `app/shared app/features/phone app/features/year tests/test_kernel.py tests/test_content_check.py tests/test_messages.py tests/test_year_end.py` -- 619 passed; `openapi.json` matches a fresh `app.cli openapi` dump; `npm run api:check` and `npm run typecheck` pass. Left to CI: tests that need Postgres (`test_openapi.py`, `test_recap.py`, one in `test_content_loader.py`), the full suite, Vitest, lint and Playwright.

**Residual risks:** No offer reaches a player until an option story adds its message; `require_open` has no caller until 5.4. Month 54 now has no teaser at all (the full-time job is open, the ending teaser starts in 55).
