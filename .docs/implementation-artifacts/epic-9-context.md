# Epic 9 Context: Forstå tallene

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

The player can find out why a number changed and what is coming next. «Hvorfor?» explains a result or a money change from its stored cause links. «Tidligere valg» marks effects that come from earlier choices. «Forenklet» notes and the «Om tallene» page say where the game simplifies real life. The bank shows next month's known costs, a pinned savings target and this year's activity spend. The epic turns the ledger's cause data into explanations the player can see, and the understanding metrics rest on them (SM-1, SM-2, SM-9). 9.1-9.4 are done. Only 9.5 is left: the savings target and the activity spend, which are on the cut list and cut first.

## Stories

- Story 9.1: Ask why something changed (done)
- Story 9.2: See when an earlier choice comes back (done)
- Story 9.3: Read what the game simplifies (done)
- Story 9.4: See what's coming next month (done)
- Story 9.5: Pin a savings target and see this year's activity spend

## Requirements & Constraints

- **Cause links (F10):** every effect points to a choice that exists in the playthrough or to a system cause. Every explanation and note names one that exists. Hours offers, extra shifts, one-off shifts and borrowing the car make no choice record and book under system causes (`wage`, `one_off_shift`, `car_fuel`).
- **Savings target (FR-57, can be cut):** the player pins one option with a price, even one that hasn't opened, and the bank shows when it opens (FR-18). Only options that can open in this playthrough can be pinned, so a goal-1 or goal-2 player can't pin the experience. An option with two prices (the moped: used or new) is pinned as one of them. Pinning moves no money, is not a choice and can change any month.
- **Progress:** (current account + savings) / price, clamped to 0-100 %, without BSU or the card. It uses the same money as the missing amount shown when card use is off (FR-48). A negative sum shows 0 %, with a test. Before continuing, progress is shown after the planned activities' payments and marked as such (FR-49).
- **Cleared:** the target is cleared with a short note when the pinned option is taken, given as a gift or closes. The user journey's case: the car licence is pinned before it opens, and the family's gift in month 37 clears it.
- **Bank messages (FR-55):** sent at 25/50/75/100 %, compared on exact amounts (not a rounded percentage) and on clamped progress, measured when the month opens, after savings interest. Each threshold is sent once per target. When several are passed, only the highest is sent, and re-pinning the same option doesn't resend. Climbing back from below 0 to 25 % sends the 25 % message once.
- **Activity spend (FR-57, can be cut):** this in-game year's applied activity cost, by kind (worked example 25). One-off shifts are not activities.
- **Engine figures only (NFR-4):** every amount and percentage comes from the engine. No scolding, and free time is never framed as wasted money (NFR-8).

## Technical Decisions

- **Slice (AD-21):** `explain` (backend and `frontend/src/features/explain/`) owns «Hvorfor?», «Tidligere valg», the disclosure view, the upcoming costs and the savings target. It imports only itself and `shared`. It reads other slices only through facts, view parts, row slots and the ledger. New registrations update `backend/tests/kernel_order.txt`. A new state field either gets a default or a state upgrade step. Code a second slice needs moves to `shared` and is never copied.
- **After-action hooks (built in 7.7):** `add_after_action(order, hook)`, with `after_action(state, action, ctx) → state`. It runs after every successful slice action and option choice, never after `start`, `continue`, `end_early` or a refusal. Each hook gets a fresh `KernelContext`, is checked against its owner's section, and stops once the life isn't active. `credit`'s crisis hook is at 10.
- **How options are taken:** open options use `take_option` (the car licence is the open option `car_licence`). The moped uses `belongings`' own actions: `buy_moped{model}` (used or new, rule 14's two prices), `sell_moped`, and `take_gift_moped` (a choice record of kind `option` on `moped`, option 2, no money). The car licence gift is not an action. It is `belongings`' month step (`fixed_costs` 21), drawn once when the row opens, so an after-action hook never sees it. The paid car licence is blocked until the draw has missed.
- **Facts the target reads:** open-option status and unlock months come from `phone`. Activity spend by kind comes from `work` (an applied activity is a `ChoiceRecord` of kind `activity`). The bank messages are a selection proposer next to goal 1's thresholds from 5.2.
- **Ledger (AD-9):** `shared/engine/ledger.py` is the only writer of balances and keeps per-cause parts. Build figures from its data and from facts, and never re-derive them.
- **Text (AD-13):** the backend renders all game text with the one formatting function (U+00A0 as the group separator, U+2212 as the minus sign, «kr» after the number). Months appear only through the month placeholder. Figures of open items (savings progress, upcoming costs) are view statuses next to the text, never placeholders in it. Every new `system.<cause>` in `SYSTEM_CAUSES` needs its `explain` texts (`car_fuel` is new from 8.5).
- **Upcoming costs (9.4, as built):** `add_upcoming_costs(order, provide)` registers providers: `work` 10, `money` 20 and 40, `belongings` 30, and `credit` 50-59 (the family-loan and consumer-loan instalments, and the card as its current balance with `balance=True`). 7.8's payment-plan instalment is still to come. `tests/test_upcoming.py` compares the listed charges with M+1's charges.
- **Frontend (AD-18):** shared controls are in `frontend/src/shared/ui/` (`Why/`, `PastChoiceNote/`, `NoteCards/`, `ClosedRow/`). Only `shared/api/` writes the store. Only `announce()`'s region carries `aria-live`, `role="status"` or `role="alert"`.

## UX & Interaction Patterns

- **Bank (surface 17, UX-DR23):** «Hva kommer neste måned» is a `ClosedRow` after the card panel and the family-loan panel, before the life goal. «Aktiviteter i år» is the second closed row, using the same component, with `aria-expanded` and focus kept on the button.
- **Savings target:** a progress bar (`components.progress`: 10px ink fill on a hairline-soft track, the percentage at the right of the heading), the price, when it opens, and what's missing. Before continuing, it shows «Etter planlagte aktiviteter» with the planned amount and the figure before the plan. The hub tile and the life goal are marked the same way. «Bytt sparemål» opens a sheet. The life goal's progress sits below.
- **Wording:** the player sees «sparemålet», next to «livsmålet» and «trivselsmål». A result's outcome list can show «Sparemålet Billappen: 79,8 % → 72,1 %».
- **Built in 9.1-9.3:** «Hvorfor?» expands in place on results and bank rows (UX-DR20). The «Tidligere valg» note shows on results, on the event gate and on bank rows (UX-DR15). Each screen shows its first unseen «Forenklet» note under its heading, and the seen ones sit behind a 24px (i) (UX-DR28). «Om tallene» is at `/om-tallene` (UX-DR39).

## Cross-Story Dependencies

- Done and usable: Epics 2-6, 7.1-7.7, and 8.1-8.8 and 8.11. These cover open options and unlock months (5.3, 5.4), bank messages and goal 1's thresholds (5.2), life-goal clamping (3.6), activities (6.1, 6.2), the moped and its gift (8.3, 8.4), the car licence and its gift draw (8.5), and the after-action hooks (7.7).
- Not built yet: 7.8 (payment plan: its upcoming instalment and disclosures), 8.9 and 8.10 content. D4, D5, D7, D20 and D21 have texts but no trigger. The story that builds a mechanism adds its row to `features/explain/engine/disclosures.py`'s `TRIGGERS`. D5 and D21 (the consumer loan, 7.3) wait on a follow-up issue.
- 9.5 adds the savings target's thresholds to 5.2's bank messages, next to goal 1's.
