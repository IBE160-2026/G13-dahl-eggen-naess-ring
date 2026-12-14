---
title: 'Fiks #549: a locked «Kjøp» says why, and its own save says «Lagrer …»'
type: 'bugfix'
created: '2026-12-13'
status: 'done'
baseline_commit: 'a4ff0c7ffabcc3a142d80ac763f16cbb8c49bbb9'
route: 'dispatch'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** An available open option's button («Kjøp …», in the bank's «Kan kjøpes eller selges» and in its offer's thread) is locked in the start's setup and on a finished life, but nothing says why (UX-DR5, EXPERIENCE «Open options»: «the reason is read with the button»). The moped's two offer rows have the same gap. And the thread passes no `savingId`, so a tap on a no-sheet option locks the button with nothing saying it saves (#378 point 1, split out as #549).

**Approach:** The engine gives each option view a `locked_reason` while the option is available but the player can't act (setup open, or life not active), as `money` and `credit` already do with their `LOCKED_SETUP` / `LOCKED_ENDED` lines. `OptionCard` shows that reason with a `LockedButton`, as it does for the other locked statuses. A tap that sends without a sheet shows «Lagrer …» on the card's own button, as the thread's other answers do (`GiftMopedOffer`, `JobOffer`), so the thread needs no outside `savingId`.

Cites: FR-48, FR-45, NFR-8; AD-13 (the engine's text), AD-21 (no slice imports another); UX-DR5, UX-DR31; Story 5.4 and #382.

## Boundaries & Constraints

**Always:**
- Texts (drafts, NFR-8, approved by the content lead SE in this fix): finished life «Livet er ferdig, så du kan ikke kjøpe noe.»; setup «Du kan kjøpe når oppstarten er ferdig.» Same wording in `phone` and `belongings`, each slice with its own constants (as `money` and `credit`), so no slice imports another.
- `locked_reason` is set only when `status == "available"` and `can_act` is false; `None` otherwise (the other locked statuses keep `status_text` as their reason). A finished life wins over the setup when both hold.
- `locked` and `confirm` keep their meaning; a row with `locked_reason` opens no sheet.
- Regenerate `openapi.json` and `frontend/src/shared/api/schema.d.ts` with the README's commands; don't edit them by hand.

**Never:** change `can_act`, option statuses, prices, the confirm sheet, `PhoneStatus.tsx` or the other thread answers; touch `content/library/` (no new T keys); change #533's case (a closed sheet while a purchase tries offline) — Myggsaa owns it.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Setup | option available, `gift_done` unset, life active | `locked=True`, `locked_reason` = setup line, `confirm=None`; card shows `LockedButton` with that reason | tap does nothing |
| Finished life | option available, `GameCore.status != "active"` | `locked_reason` = finished line (also if setup unset) | tap does nothing |
| Can act | available, active, setup done | `locked_reason=None`, button as today | — |
| Other status | `missing_money`/`blocked`/`locked`/`taken`/`expired` | `locked_reason=None`; `status_text` as today | — |
| Own save, no sheet | option with no `confirm`, tapped | its button reads «Lagrer …» (then «Prøver fortsatt …» when `stillTrying`) until the answer | refusal: chrome line as today |
| Another action saves | `saving` true, not this card's take | button locked, described by `savingId` when given (bank) | — |

</frozen-after-approval>

## Code Map

- `backend/app/features/phone/engine/options.py` -- `OptionView` (add `locked_reason: str | None = None`), `option_view` (set it from `can_act`'s two parts); `can_act` stays.
- `backend/app/features/belongings/engine/moped_view.py` -- `MopedOfferView` and `_offers`: same field and rule, via belongings' own `can_act`.
- `backend/app/features/money/engine/view.py:169-170`, `credit/engine/view.py:173-176` -- the existing pattern to copy (constants, finished before setup).
- `backend/app/features/phone/tests/test_options.py` -- `test_a_finished_life_shows_the_option_locked` (l. 276) and the dict at l. 262 need the new field; add a setup case.
- `backend/app/features/belongings/tests/test_moped.py` -- add the same two cases for an offer row.
- `frontend/src/features/phone/OptionCard.tsx` -- the `available` branch: `LockedButton` with `option.locked_reason` when set; a `taking` state for the no-sheet tap showing `SAVING_MESSAGE` / `STILL_TRYING_MESSAGE` with `saving`. Update the header comment.
- `frontend/src/features/phone/OptionCard.test.tsx` -- tests for both.
- `frontend/src/features/phone/Thread.tsx` -- comment only, if needed (no `savingId`: the card's own button says it saves).
- `openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated; fixtures under `frontend/src/shared/test/fixtures/views/` only if a test needs the field.
- `.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/EXPERIENCE.md` -- «Open options»: one dated sentence that the setup and finished-life locks carry the engine's reason.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/features/phone/engine/options.py` -- add the field, constants and rule -- the reason is the engine's (AD-13).
- [x] `backend/app/features/belongings/engine/moped_view.py` -- same for `MopedOfferView` -- the moped rows share `OptionCard`.
- [x] `backend/app/features/phone/tests/test_options.py`, `backend/app/features/belongings/tests/test_moped.py` -- setup, finished, can-act and other-status cases.
- [x] `openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate.
- [x] `frontend/src/features/phone/OptionCard.tsx` -- locked reason and own save -- UX-DR5.
- [x] `frontend/src/features/phone/OptionCard.test.tsx` -- reason shown and read with the button; «Lagrer …» on a no-sheet tap.
- [x] `EXPERIENCE.md` -- the dated sentence.

**Acceptance Criteria:**
- Given an available option in the setup or on a finished life, when the bank or the thread shows it, then «Kjøp …» is locked with the engine's reason as its description and opens no sheet.
- Given the backend and frontend suites and the content check, when run, then they pass.

## Implementation Notes

## Spec Change Log

## Review Triage Log

| # | Layer | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|---|
| 1 | edge, blind | `phone._locked_reason` re-derives `can_act` instead of calling it; a third condition would give `locked` with no reason | low | patch | Fixed: it calls `can_act` first, as `belongings` does; phone tests pass. |
| 2 | blind | Code comments cite UX-DR5 (vocabulary) where the lock is UX-DR11 and the save UX-DR21 | low | patch | Fixed in the comments and the EXPERIENCE sentence; the PR lists UX-DR5 (the texts), UX-DR11, UX-DR21, UX-DR31. |
| 3 | blind | EXPERIENCE: «(a finished life first)» is unclear, and the two lines' status (draft or approved) isn't said | low | patch | Fixed: «the finished-life line when both hold», and «approved by the content lead (SE)». |
| 4 | edge, blind, gap | The owned moped's «Selg», the car's «Lån bilen» and the gift's «Ta imot» are also locked in the setup and a finished life with no reason | medium | defer | Real (`moped_view.py` `OwnedMopedView`, `CarView`, `GiftMopedOffer.tsx`), but outside the intent (open options' «Kjøp»; «Never: the other thread answers»). Follow-up issue #550. |
| 5 | edge, blind | No-sheet «Prøver fortsatt …» has no «Prøv igjen» on screen | low | defer | Real, but the same as the thread's other answers (`JobOffer`, `GiftMopedOffer`, no `ChromeLine` in `PhoneStatus`); pre-existing pattern. And no option reaches the no-sheet path today (every paid row has `confirm`). |
| 6 | edge | A card remounted while its own no-sheet take is pending loses `taking` (locked, no «Lagrer …») | low | reject | Needs a pending no-sheet take (none in today's content) plus leaving and reopening the thread mid-save; the fix adds a prop (`pendingAction`). |
| 7 | edge | Thread «Kjøp» locked with no description while another screen's action is pending | low | reject | Pre-existing; the thread has no saving line to point to, and the intent says the thread needs no outside `savingId`. |
| 8 | blind | Frontend has no fallback for `available` + `locked` without `locked_reason` | false | reject | The engine sets the reason whenever it sets that lock (AD-13); after fix 1 the two can't diverge. |
| 9 | blind | Constants copied in two slices instead of `app.shared` | false | reject | Follows `money`/`credit`'s established per-slice constants; no named harm. |
| 10 | blind | The no-sheet path is hardly reachable | low | reject | True today (every paid row has `confirm`); kept as the guard #378 point 1 asked for, at no cost to the other paths. |
| 11 | blind | Integration tests (OpenOptions, Thread, game_api, fixtures) and only the `ok` outcome in the no-sheet test | low | reject | Both callers pass the view object straight through (checked); the field is optional in the schema; the other outcomes share `take()`'s tested code. |
| 12 | blind | Verification section lacks content check, lint and OpenAPI drift commands | — | reject | Fix would edit this build's spec; all were run (content check runs in CI; ruff, prettier, eslint, tsc and the OpenAPI diff passed locally). |
| 13 | blind | Two «Lagrer …» in the bank on a no-sheet take | low | reject | No bank row reaches the no-sheet path (see 10). |

## Verification

**Commands:**
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode uv run pytest app/features/phone app/features/belongings -q` -- expected: pass
- `cd frontend && npx vitest run src/features/phone` and `npx tsc --noEmit` -- expected: pass
