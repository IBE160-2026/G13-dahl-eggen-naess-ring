---
title: 'Fiks: a confirm sheet before every paid purchase in «Kan kjøpes eller selges», buttons that say what is bought (#382), and no tabs on a completed view without its ending (#378 point 3)'
type: 'bugfix'
created: '2026-12-13'
status: 'done'
route: 'dispatch'
baseline_revision: '4a9f3dcf4527eeb1ec4a30522a8db184de9c9cf3'
baseline_commit: '4a9f3dcf4527eeb1ec4a30522a8db184de9c9cf3'
review_loop_iteration: 0
context: []
warnings: ['multiple-goals']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** (#382, retro E2 and Epic 8 retro R4) Five paid purchases go through on one tap with no sheet: the 60 000 kr experience, the moped licence (12 000 kr), the used and new moped (11 645 / 29 000 kr) and the car licence (32 500 kr), and their button says only «Kjøp». Selling the moped already asks in a sheet. (#378 point 3) A completed view without `year.ending` falls back to the hub with the tabs, and every tab sends the player back to /hjem.

**Approach:** Rule: every open option or moped row that **costs money** asks once in a confirm sheet before it is sent; one that costs nothing (the gift moped's «Ta imot») still goes at once. No threshold figure: the cheapest paid purchase is 11 645 kr, more than half the start gift, and a tuning figure would be one more number to keep in sync. The engine gives each available paid row a `confirm` part (AD-13): a heading, the lines (what it costs, which account pays, that it can't be undone) and the button, which is the row's own label. The labels name what is bought («Kjøp opplevelsen», «Kjøp mopedlappen», «Kjøp billappen», «Kjøp brukt moped», «Kjøp ny moped»). All new texts are drafts (T-970–T-977, reserved on #294). The completed fallback hub shows no tabs.

Decisions (made without the group, recorded in the PR): the rule above; the generic heading «Vil du kjøpe dette?» (a name mid-sentence would start with a capital, «Kjøpe Billappen?»); the confirm button reuses the row's label, as the BSU withdrawal does.

## Boundaries & Constraints

**Always:** EXPERIENCE «Sheet» and the moped sell sheet's pattern: native `<dialog>` via `Sheet`, `describedBy` the body, «Avbryt» first and the purchase second (safe first), locked while it saves (`lockedBy`) with «Lagrer …»/«Prøver fortsatt …» and «Prøv igjen» in the sheet, offline the confirm is locked (offline bar) and ×/Esc/scrim close it. On success the sheet closes, «<navn> er kjøpt.» is announced and focus goes where it goes today (the bank section's heading; the thread card), only if the player hasn't moved on. Texts come from the library (AD-13); figures from `format_kroner`. New required text keys go in both `v1` and `test-v1`. One «Prøv igjen» on screen at a time.

**Never:** No new config figure or threshold. Don't touch the gift moped, jobs, the card offer or event options. Don't regenerate the view fixtures unless `test_seed.py` says they changed. Don't fix #378's other points.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Paid, current covers | experience, current 70 000 | `confirm.lines` = price, «Pengene tas fra brukskontoen.», final | N/A |
| Paid, both pay | current 45 000, savings 30 000 | «45 000 kr tas fra brukskontoen og 15 000 kr fra sparekontoen.» | N/A |
| Paid, current ≤ 0 | current 0 | «Pengene tas fra sparekontoen.» | N/A |
| Not available | locked/missing/blocked | `confirm` null, button locked as today | N/A |
| No price | job/summer job views | `confirm` null | N/A |
| Tap «Kjøp opplevelsen» | available | sheet opens, nothing sent | N/A |
| Confirm | sheet open | `take_option` sent; on `sent` the sheet closes, announce, focus | refusal: sheet closes, chrome line |
| Moped row confirm | sheet open | `buy_moped{model}` | as above |
| Completed, no ending | `status: completed`, `year.ending` null | hub + completed text, no tab bar or rail | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/shared/engine/open_options.py` -- add `PurchaseConfirmView` and `purchase_confirm(state, library, name, price, label)`; the split reads `LedgerSection.current`.
- `backend/app/shared/engine/content_model.py:2412` -- `MONEY_*_PLACEHOLDERS` pattern; add `MONEY_PURCHASE_PLACEHOLDERS` to `REQUIRED_TEXT_KEYS["money"]`, `TEXT_KIND_PLACEHOLDERS["money"]`; `BELONGINGS_PLACEHOLDERS` gets `moped.used_buy`, `moped.new_buy`.
- `backend/app/features/phone/engine/options.py:139` -- `OptionView.confirm`, filled in `option_view` when `available` and price > 0.
- `backend/app/features/belongings/engine/moped_view.py:63,202` -- `MopedOfferView.confirm`, label from `moped.<model>_buy`.
- `backend/app/shared/tests/engine_fixtures.py` -- fixture texts for the new keys; tests `features/phone/tests/test_options.py:247`, `features/belongings/tests/test_moped.py:464`.
- `content/library/{v1,test-v1}/texts/T-970..T-977.yaml`; `content/library/v1/options/{experience,moped_licence,car_licence}.yaml` (`action`).
- `openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate.
- `frontend/src/features/phone/OptionCard.tsx` -- the sheet (pattern: `features/belongings/OwnedMoped.tsx` `MopedSellSheet`); new props `stillTrying`, `onSheetOpenChange`.
- `frontend/src/app/(start)/penger/OpenOptions.tsx` + `Bank.tsx:204-248` -- pass `stillTrying`, report the sheet open so `transferRetry` hides; `onTaken` only if focus is still in the section.
- `frontend/src/features/phone/Thread.tsx`, `app/(start)/mobil/PhoneStatus.tsx:290` -- pass `stillTrying`.
- `frontend/src/app/(start)/hjem/HjemStatus.tsx:286` -- no tabs for a completed view; test at `HjemStatus.test.tsx:1077`.
- Docs: `EXPERIENCE.md:140` (Open options), `:196` (completed fallback); `DESIGN.md:338` (Option row).

## Tasks & Acceptance

**Execution:**
- [x] backend shared + content_model + phone + belongings -- `confirm` part and the new keys.
- [x] content v1/test-v1 -- T-970–T-977 (drafts), option labels, test-v1 manifest note.
- [x] openapi + schema.d.ts -- regenerate.
- [x] `OptionCard.tsx` (+ css), `OpenOptions.tsx`, `Bank.tsx`, `Thread.tsx`, `PhoneStatus.tsx` -- the sheet.
- [x] `HjemStatus.tsx` -- no tabs when `view.status === "completed"`.
- [x] tests: backend view tests (split cases, null cases), `OptionCard.test.tsx` (opens, cancel sends nothing, confirm sends, locked while saving, offline), `HjemStatus.test.tsx`.
- [x] EXPERIENCE/DESIGN -- the rule and the sheet; the completed fallback without tabs.

**Acceptance Criteria:**
- Given an available paid option, when the player taps its button, then a sheet with the engine's heading and lines opens with focus inside, and nothing is sent until the confirm.
- Given the sheet, when the player cancels (Avbryt, ×, Esc), then nothing is sent and focus returns to the button.
- Given a completed view without the ending, when /hjem renders, then there is no «Hovedmeny» navigation.

## Implementation Notes

- Implemented directly in the session (not by a fresh subagent): the session already held the investigation, and other agents share the machine.
- Placeholders: the price line uses the existing `{option}` for the row's name (a name placeholder would be new); `current` and `savings` are new in both `lists.yaml` files.
- The moped item's `action` («Kjøp») is no longer read by the bank: the rows take `moped.used_buy` / `moped.new_buy`. Its comment says so.
- `OptionCard` reports the sheet open through an effect (`useEffectEvent`), so a row that leaves while its sheet is open (bought, or taken on another device) reports it closed; the Bank's transfer «Prøv igjen» hides only while a sell or purchase sheet is open with its own.
- The fixtures in `envelopes.ts` now carry v1's shape (the new labels and `confirm`), so the Bank, phone and Thread tests go through the sheet.
- E2E: not feasible on test-v1 — it has no `options/` and no moped item, so no purchase row shows for a seeded CI player; adding them would change the seeded views (seed and fixture dump), against this run's load limits. Left as an open point; the jsdom tests cover the sheet.
- Text IDs T-970–T-979 reserved on #294 (T-978, T-979 unused).

## Spec Change Log

## Review Triage Log

One pass, three layers (Blind Hunter, Edge Case Hunter, Verification Gap).

| # | Layer | Finding | Verdict | Route / evidence |
|---|---|---|---|---|
| 1 | Blind | PRD's Story 8.3 note still says the moped rows are bought with one tap | medium | patch: #382 note added to `prd.md` after the 8.3 note |
| 2 | Blind, VerifGap | Thread moves focus after a purchase even if the player closed the sheet offline and moved on | medium | patch: the guard moved into `OptionCard` (flag set when the player closes the sheet while it saves offline; focus moves only if it is still in the card or on the body), so the bank and the thread share it; bank test added and mutation-checked |
| 3 | Blind | `nameSaid` substring check is fragile; experience reads «Kjøp opplevelsen Den store opplevelsen» | low | rejected: right for all five v1 labels; the extra name is harmless and keeps each button's name unique |
| 4 | Blind | Moped buy sheet leaves out running costs; «kan ikke angres» odd for a sellable moped | low | defer: text decision for the group (deferred-work) |
| 5 | Blind, Edge | Negative current account: savings also fill the deficit | false | the verification layer checked `_covered`: savings pay the price from an empty current account, as the line says; the deficit fill is a separate automatic transfer |
| 6 | Blind | `confirm` sent for available but locked rows (setup, finished life) | low | patch: gated on `can_act` in phone and belongings, tests extended |
| 7 | Blind, Edge | `moped.yaml` `action` unread | low | rejected: required by the item schema; its comment now says the rows take their labels from `belongings` |
| 8 | Blind | Backend tests miss blocked/locked confirm, licences' confirm | low | patch (blocked and locked asserted); the licences go through the same `option_view` as the experience |
| 9 | Blind, VerifGap | Frontend tests missing: offline sheet, moved-on focus, take_option single retry, thread still-trying | medium | patch: all four added (`OptionCard.test.tsx`, `BankStatus.test.tsx` parametrized, `PhoneStatus.test.tsx`) |
| 10 | Blind | Spec trace unfinished | low | patch: notes, tasks, this log |
| 11 | Blind | T-970 comment omits the thread; `dropped` comment wrong | low | patch: both comments corrected |
| 12 | Edge | `confirming` stays true when the option stops asking, so the sheet could reopen by itself | medium | patch: reset during render when `confirm` is null |
| 13 | Edge | Sheet removed while open without `finishClose` | low | patch for the card that stays mounted (the thread): the last `confirm` is kept so the sheet closes itself; a bank row that leaves is handled by `onTaken` |
| 14 | Edge | /mobil: no «Prøv igjen» after closing the sheet offline | low | defer: pre-existing offline-bar rule (also the gift moped); retries on reconnect |

## Verification

**Commands:**
- `cd backend && uv run pytest app/features/phone/tests/test_options.py app/features/belongings/tests/test_moped.py tests/test_moped.py tests/test_moped_licence.py tests/test_content_loader.py -q` -- pass.
- `cd backend && uv run python -m app.cli content check` -- passes on v1 and test-v1.
- `cd frontend && npx vitest run src/features/phone src/app/(start)/penger src/app/(start)/hjem/HjemStatus.test.tsx src/app/(start)/mobil` -- pass; `npm run lint`, `npx tsc --noEmit` -- clean.
