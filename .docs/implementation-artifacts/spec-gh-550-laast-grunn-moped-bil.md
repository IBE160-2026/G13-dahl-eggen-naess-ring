---
title: 'Fiks #550: locked «Selg», «Lån bilen» and «Ta imot» say why'
type: 'bugfix'
created: '2026-12-14'
status: 'in-review'
baseline_commit: '36373cdc0300d41f64aed088dcf0d6e7efa7b1ca'
route: 'direct'
review_loop_iteration: 0
context: ['.docs/implementation-artifacts/spec-gh-549-kjop-laast-grunn.md']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** After #549 an open option's «Kjøp» says why it is locked in the start's setup and on a finished life. Three other controls share that lock (`can_act`) with no reason (UX-DR11; EXPERIENCE «Open options»: «the reason is read with the button»): the owned moped's «Selg» (`OwnedMopedView.sell_reason` covers only a gift moped's first month), the car's «Lån bilen» / «Slutt å låne» (`CarView.locked_reason` covers only month 60) and the gift moped's «Ta imot» (`GiftMopedView` has no reason; `GiftMopedOffer.tsx` describes its button only offline). Found in the review of #549, issue #550.

**Approach:** As #549: the engine gives the reason when the player can't act, a finished life before the setup, and before the control's own reasons (the gift's month, month 60). `OwnedMoped.tsx` and `CarPanel.tsx` already show a set reason with `LockedButton`; `GiftMopedView` gets `locked_reason` and `GiftMopedOffer.tsx` shows it the same way.

Cites: FR-29, FR-30, NFR-8; AD-13, AD-21; UX-DR5, UX-DR11; Story 8.4, 8.5, #549.

## Boundaries & Constraints

**Always:**
- Texts (drafts, NFR-8, for the content lead SE), in `belongings`' own constants as `money`, `credit` and #549 do:
  - «Selg»: «Livet er ferdig, så du kan ikke selge mopeden.» / «Du kan selge mopeden når oppstarten er ferdig.»
  - Car: «Livet er ferdig, så du kan ikke endre om du låner bilen.» / «Du kan låne bilen når oppstarten er ferdig.»
  - «Ta imot»: «Livet er ferdig, så du kan ikke ta imot mopeden.» / «Du kan ta imot mopeden når oppstarten er ferdig.»
- Order: a finished life, then the setup, then the control's own reason (the gift's month «Du kan selge gavemopeden fra neste måned.», month 60 «Siste måned …»).
- The gift's `locked_reason` is set only while its status is `available`; the other statuses keep `status_text`.
- `locked` keeps its meaning. Regenerate `openapi.json` and `schema.d.ts`.

**Never:** change `can_act`, statuses, prices, sheets or the sale/borrow rules; touch `content/library/`; touch #533's retry case (Myggsaa).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected |
|---|---|---|
| Setup | `gift_done` unset, life active | each control locked with its setup line |
| Finished life | `GameCore.status != "active"` (also in month 60, also with setup unset) | each control locked with its finished line |
| Own reason | can act; gift moped in its month / month 60 | the existing reason, unchanged |
| Can act | active, setup done | no reason |
| Gift not available | `taken` / `expired` / `blocked` | `locked_reason=None`, `status_text` as today |

</frozen-after-approval>

## Code Map

- `backend/app/features/belongings/engine/moped_view.py` -- constants; `_locked_reason` takes the two lines; `_owned`, `_gift`, `_car`; `GiftMopedView.locked_reason`.
- `backend/app/features/belongings/tests/test_moped.py`, `test_moped_gift.py`, `test_car.py` -- the matrix.
- `frontend/src/features/belongings/GiftMopedOffer.tsx` (+ test) -- `LockedButton` with the reason.
- `openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated.
- EXPERIENCE «Open options» -- one dated sentence.

## Tasks & Acceptance

- [x] Backend reasons and tests.
- [x] Gift card frontend and test.
- [x] Regenerate the API types; EXPERIENCE sentence.

**Acceptance:** Given the setup or a finished life, when the bank or the gift's thread shows «Selg», the car's pill or «Ta imot», then it is locked with the engine's reason as its description. The backend and frontend suites pass.

## Spec Change Log

## Review Triage Log

## Verification

- `cd backend && uv run pytest app/features/belongings tests/test_car.py tests/test_moped_licence.py -q`
- `cd frontend && npx vitest run src/features/belongings "src/app/(start)/penger" && npx tsc --noEmit`
