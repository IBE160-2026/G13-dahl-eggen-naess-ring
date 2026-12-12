# Epic 9 Context: Forstå tallene

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

The player can find out why a number changed and what is coming next. «Hvorfor?» explains a result or a money change from its stored cause links. «Tidligere valg» marks effects that come from earlier choices. «Forenklet» notes and the «Om tallene» page say where the game simplifies real life. The bank shows next month's known costs, a pinned savings target and this year's activity spend. The epic turns the ledger's cause data into explanations the player can see, and the understanding metrics rest on them. Stories 9.1-9.4 are done. Only 9.5 is left, and it is in progress: the savings target and the activity spend. Both are on the cut list and are the first to go if scope is cut.

## Stories

- Story 9.1: Ask why something changed (done)
- Story 9.2: See when an earlier choice comes back (done)
- Story 9.3: Read what the game simplifies (done)
- Story 9.4: See what's coming next month (done)
- Story 9.5: Pin a savings target and see this year's activity spend (done)

## Requirements & Constraints

- **Cause links:** every effect points to a choice that exists in the playthrough or to a system cause. Every explanation and note names one that exists.
- **Savings target (can be cut):** the player pins one option with a price, even one that hasn't opened yet, and the bank shows when it opens. Only options that can open in this playthrough can be pinned, so a goal-1 or goal-2 player can't pin the experience. An option with two prices (the moped, used or new) is pinned as one of them. Pinning moves no money, is not a choice, and can be changed in any month.
- **Progress:** the money that pays for the option / price, clamped to 0-100 %, without BSU or the card. This is the same money as the missing amount shown when card use is off: current account + savings, and for the experience the money after debt (rule 13). A negative sum shows 0 %, and a test covers it. Before the player continues, progress is shown after the planned activities' payments and is marked as such.
- **Cleared:** the target is cleared with a short note when the pinned option is taken, given as a gift, or closes. The user journey's case is the car licence: it is pinned before it opens, and the family's gift in month 37 clears it.
- **Bank messages:** a message is sent at 25, 50, 75 and 100 %. Thresholds are compared on exact amounts, not a rounded percentage, and on the clamped progress. Progress is measured when the month opens, after savings interest. Each threshold is sent once per target. When several are passed in one month, only the highest is sent, and pinning the same option again doesn't resend. Climbing back from below 0 to 25 % sends the 25 % message once.
- **Activity spend (can be cut):** this in-game year's applied activity cost, by kind (worked example 25). One-off shifts are not activities. A month's activities count in that month's year once applied, so December's belong to the year that just ended. In January of years 2-5 the bank also shows last year's whole total, December included.
- **Engine figures only:** every amount and percentage comes from the engine. The game never scolds, and free time is never framed as wasted money.

## Technical Decisions

- **Slice:** `explain` (backend and `frontend/src/features/explain/`) owns «Hvorfor?», «Tidligere valg», the disclosures, the upcoming costs and the savings target. It imports only itself and `shared`. It reads other slices only through facts, view parts, row slots and the ledger. Every new registration updates `backend/tests/kernel_order.txt`. A new state field gets a default or a state upgrade step. Code that a second slice needs moves to `shared` and is never copied.
- **9.5 as decided so far:**
  - **Section and action:** `explain` has its own section (order 80). It stores the pinned target and the note for the last target that was cleared. The action is `pin_savings_target{target}`. It refuses with `wrong_step` during setup, and with `invalid_option` for a target that is unknown, already taken or closed.
  - **Pinnable targets:** the goal's FR-18 rows that have a price. The moped gives two targets, `moped_used` and `moped_new`.
  - **Open-option status:** a fact can't read the library, so this lives in the shared function `shared/engine/open_options.py` (`option_taken`). Both `phone` and `explain` call it.
  - **Activity spend:** `work` provides the fact `activity_spend_this_year` (order 140).
  - **Clearing:** the after-action hook runs at order 20, after `credit`'s crisis hook at 10. The car-licence gift is drawn in `belongings`' month step, and a closing is not an action either, so no hook sees them. Every reader therefore also works out a cleared target from the stored one. The note stays until the player pins again.
  - **Bank messages:** the proposer runs at message order 21, right after `phone`'s goal-1 bank messages at 20. It uses arrival `savings_target` and messages M-170-M-173.
  - **View fields:** `explain.savings_target` and `explain.activity_spend`.
- **How options are taken:** open options use `take_option` (the car licence is `car_licence`). The moped uses `belongings`' own actions `buy_moped{model}`, `sell_moped` and `take_gift_moped`.
- **Ledger:** `shared/engine/ledger.py` is the only writer of balances and keeps per-cause parts. Build figures from its data and from facts, and never derive them again.
- **Text:** the backend renders all game text with the one formatting function (U+00A0 as the group separator, U+2212 as the minus sign, «kr» after the number). A month appears only through the month placeholder. Figures of open items, such as savings progress and upcoming costs, are view statuses next to the text, never placeholders in it. Every `system.<cause>` in `SYSTEM_CAUSES` needs its `explain` texts.
- **Upcoming costs (9.4):** these slices register providers with `add_upcoming_costs`:
  - `work` 10: tax
  - `money` 20 and 40: bills and everyday costs
  - `belongings` 30 and 31: the moped, and fuel for the car
  - `credit` 50, 51 and 59: the family-loan and consumer-loan instalments, and the card as its current balance with `balance=True`

  The payment-plan instalment comes with 7.8.
- **Frontend:** shared controls are in `frontend/src/shared/ui/`: `Why/`, `PastChoiceNote/`, `NoteCards/`, `ClosedRow/`, and `Progress/`, which the life goal also uses. Only `shared/api/` writes the store. Only `announce()`'s region carries `aria-live`, `role="status"` or `role="alert"`.

## UX & Interaction Patterns

- **Bank:** «Hva kommer neste måned» is a closed row after the card panel and the family-loan panel. Next comes the savings target card, then «Aktiviteter i år» as a closed row under it (`aria-expanded`, focus stays on the button), then the life goal.
- **Savings target card:** a progress bar (a 10px ink fill on a hairline-soft track, with the percentage at the right of the heading), the price, when the option opens, and what's missing. Before continuing, it shows «Etter planlagte aktiviteter» with the planned amount and the figure before the plan, and the hub tile and the life goal are marked the same way. «Bytt sparemål» opens a sheet. A target that is taken and a target that closes each get their own note.
- **Wording:** the player sees «sparemålet», next to «livsmålet» and «trivselsmål». A result's outcome list can show «Sparemålet Billappen: 79,8 % → 72,1 %».
- **Built in 9.1-9.3:**
  - «Hvorfor?» expands in place on results and bank rows.
  - «Tidligere valg» shows on results, on the event gate and on bank rows.
  - Each screen shows its first unseen «Forenklet» note under its heading, and the seen ones sit behind a 24px (i).
  - «Om tallene» is at `/om-tallene`.

## Cross-Story Dependencies

- **Done and usable:** Epics 2-6 and 8 (all of it), and 7.1-7.7. These cover:
  - open options and unlock months, from Epic 5
  - goal 1's bank messages, from Epic 5
  - life-goal clamping, from Epic 3
  - activities, from Epic 6
  - the moped, its gift, and the car licence with its gift draw, from Epic 8
  - the after-action hooks, from 7.7
- **Not merged:** 7.8 (payment plan) is not merged. It brings its upcoming instalment and its disclosure triggers.
- **Disclosures without a trigger:** D4, D5, D7, D20 and D21 have texts but no trigger yet. The story that builds each mechanism adds its row to `TRIGGERS` in `features/explain/engine/disclosures.py`.
- **9.5 and Epic 5:** 9.5 adds the savings target's thresholds to Epic 5's bank messages, next to goal 1's.
