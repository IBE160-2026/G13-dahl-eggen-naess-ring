# Epic 3 Context: Pengene i hverdagen

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Make everyday money real. The player gets a bank (`/penger`, surface 17) with a current account, savings and a BSU. They move money between the accounts, earn interest, pay fixed and everyday costs, pick a spending level, meet one unexpected expense a year, and see how close they are to their life goal. The epic owns the `money` slice and adds two shared kernel parts: the FR-45 payment order with savings cover in `ledger.pay()` (3.4) and `goals.py` for rule 13 (3.6). A life must be playable with no job (worked example 15). Until wages and tax came with Epic 6, spending and the BSU deduction stayed at 0 kr. Stories 3.1-3.6 are built, and the epic is done (retro 2026-12-13).

## Stories

- Story 3.1: Move money to savings and earn interest (done)
- Story 3.2: Save in a BSU (done)
- Story 3.3: Pay my costs and choose how much I spend (done)
- Story 3.4: Let savings cover what the current account can't (done)
- Story 3.5: Meet unexpected expenses (done)
- Story 3.6: See how close I am to my life goal (done)

## Requirements & Constraints

- **Money actions** (transfer, BSU deposit or withdrawal, spending level, stopping a cost) are allowed any time before continue and use no real choice. Each one carries a system cause. Every refusal follows NFR-7: the game is unchanged, the current view comes back, the message is plain Norwegian, and each refusal has its own test.
- **Interest (rule 2):** each month `balance × annual rate / 12`, rounded to whole kroner (0.5 rounds up). Savings earn 2.87 % and the BSU 5.61 %. A negative current account earns no interest.
- **BSU (rule 9):** deposits are capped at 27 500 kr a year. The BSU never pays for anything and never covers a payment. A full withdrawal closes it for good and claws back the deductions received.
- **Costs and spending (rules 14 and 16):** bills (mobile, plus transport while the player has no moped) start in month 37. Spending is Lite, Vanlig or Mye, which is 60, 75 or 95 % of wage after tax. It is 0 kr with no wage, and it never draws on savings or takes the current account below 0.
- **Payment order (FR-45):** tax, fixed and everyday costs, consumer-loan and payment-plan instalments, and **unexpected expenses** are always charged. The current account pays first, then savings as far as they reach, and the current account can go below 0. Choices use current account + savings and are never split. The BSU never pays. Invariant: the current account is below 0 only when savings are 0.
- **Unexpected expenses (FR-24, Rule Set row «Unexpected expenses»):**
  - The player gets one expense per in-game year by default. The count, the amounts and the conditions are all configuration. Each year the engine draws a month and a kind that fits the player's state at that time. Both are drawn once and stored, so reloading or switching device gives the same result.
  - **Year 1 never draws month 1.** It draws only from months 2-12, so the start's setup and the pengegave always come first. A test checks this over a range of seeds.
  - The expense is a deduction, not an event. It uses no active month and does not appear in FR-46's active-month order. It is charged at its rule 1 step under a system cause, even below 0 kr, with savings cover first. It shows in the month summary. Once crises exist (Epic 7), a current account pushed below 0 can start a rule 8 crisis.
  - A kind tied to something the player owns is drawn only while they own it. The engine checks the kind again when its month comes. If the item is gone (for example a moped sold since the draw), a general kind replaces it.
  - Sourced kinds and amounts:
    - phone screen 2 500 kr (`price_phone_screen` is already in config)
    - «Mopedservice» 2 900 kr (needs a moped)
    - «Nytt dekk på mopeden» 1 700 kr (needs a moped)
    - «Nye bremseklosser» 800 kr (needs a moped)
    - «Ny drivreim» 800 kr (needs a moped)

    The moped amounts are in config (`price_moped_service`, `price_moped_tyre`, `price_moped_brake_pads`, `price_moped_drive_belt`), and every amount traces to a config row with its source.

## Technical Decisions

- **Slice (AD-21):** the code goes in `features/money/` and imports no other slice. Cross-slice behaviour goes through the kernel: slots, facts and view parts. Every slot registration updates `backend/tests/kernel_order.txt`.
- **Month order (rule 1):** the open-phase slots run in this order:
  1. income
  2. tax
  3. fixed costs (`money` 10, `belongings` 20)
  4. everyday costs (10) and spending (20)
  5. **`unexpected_expense` (`money`)**
  6. the debt step (`credit`)
  7. savings interest
  8. crisis recheck

  The handler signature is `handler(state, ctx, month) → state`.
- **Draws (AD-6):** every draw comes from `(seed, month, draw key)` through one draw function that uses SHA-256 (never `hash()` or `random`). Draw keys are built only in `shared/engine/draws.py`, with one function per draw kind (`<kind>:<content id or slot>`). The unit that applies a result owns it and stores it the first time. After that every unit reads it back from the draw store. Eligible lists are sorted by content id before indexing. Tests force a draw by pre-filling the draw store and never patch the draw function.
- **Exact money (AD-6):** amounts are `int` kroner. Rates are `Decimal`, written as quoted strings in config. The engine supplies no default for any game figure.
- **Ledger (AD-9)** is the only writer of balances. `pay(..., row=)` takes one of three `PayRow` values:
  - `current`: spending, from the current account only.
  - `choice`: options, covered from savings and then paid.
  - `always`: costs and **unexpected expenses**. Savings cover what they can, then the charge is taken even below 0.

  Cover is one automatic transfer under system cause `savings_cover`, booked right before the payment it covers. `pay()` raises if the invariant breaks. The caller passes the row, the flow class and the part. Unexpected expenses use flow `out` with part `unexpected`, a part the ledger already accepts. `ledger.money_for_choices` and `missing_for_choice` are the one function pair for affordability.
- **Content (AD-7):** expenses go in `content/library/vN/expenses/`, one YAML file per item, in both `v1` and `test-v1`. Each item has these fields:
  - `id`, `version`
  - `kind`, from `lists.yaml` expense kinds
  - `amount`, the name of an `int` figure in the library's config (a cited amount isn't supported)
  - age range, requires and blocks flags
  - `cause`, one of the expense causes (today `unexpected_expense`), a system cause whose `system.<cause>` text is in `texts/`
  - text, the Norwegian name

  The content check fails on a broken schema or an unknown name. At least one expense needs no flags and fits every age. New system causes go in `SYSTEM_CAUSES` and each ships an explain text `system.<name>` (no amounts) in both `v1` and `test-v1`. Editing `test-v1` means regenerating the seeds and the view fixtures.
- **Facts:** the engine reads ownership facts with defaults until their epic provides them. `owns_moped` stays false until 8.3, so in practice only general kinds are drawn until then.
- **Month summary:** the ledger's per-month `entries` feed the bank's transactions and Året (4.2). Hjem's «Hva gikk pengene til?» is the `hub_summary` row slot (`MonthSummaryRow`), with rows `money.spending` 10, `money.costs` 20 and `money.bills` 30, and the savings-cover row from 3.4. Month totals are display-only, and a test asserts that net flows equal the change in balances.
- **View (AD-13):** the backend formats every amount (U+00A0, U+2212, «kr»), and the frontend never works out a figure itself.
- **`goals.py` (3.6):** `available_money`, `net_savings` and `debt` read ledger balances only. `progress` and `check` also read facts. `goals.record_month_end` keeps `lowest_available_from_49`. Progress is clamped to 0-100 %.

## UX & Interaction Patterns

- An FR-24 expense arrives as a deduction with a «Hvorfor?» system cause, never as an event screen. The broken-phone story event is a separate FR-17 event.
- **Month summary (UX-DR29):** «Hva gikk pengene til?» on Hjem, closed by default. Rows open in place, and the summary is hidden when it has no rows. The unexpected expense gets its own row with its name and amount. It also shows as a transaction in the bank, each with a compact «Hvorfor?».
- Money colours are marks, never text colour.

## Cross-Story Dependencies

- 3.5 pays through 3.4's `always` row with savings cover. 3.6 needs the BSU (3.2) and later reads its buffer goal against expenses.
- From earlier epics: the draw store and seeds (2.x), «Hvorfor?» and explain texts (9.1), Året's month totals (4.2), and the seeded test players (2.9). The `ci-*` seed targets and examiner ranges in `life/seeds.py` will shift once expenses are charged and must be regenerated.
- In later epics, Epic 7 adds rule 8 crises on a negative account and adds the card and loan rows. 8.3 provides `owns_moped`, which makes the moped expense kinds eligible. Epic 6 provides wage, tax and planning.

<!-- Compiled 2026-12-08; recompiled 2026-12-10 for 3.3 and 3.4, and again 2026-12-10 at the start of Story 3.5 after spine, UX and epics changes. -->
