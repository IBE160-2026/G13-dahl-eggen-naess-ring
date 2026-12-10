# Epic 4 Context: Året, slutten og et nytt liv

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Close the game loop. Each December the player gets a year end that sums up the year and teases what comes next. After a break they get a short recap. At 20, after month 60, they reach exactly one of four endings (loss, real win, hollow win, goal not reached), see the three choices that mattered most and what another choice would have given, and can start a new life from 15, either after the ending or before it. This turns month-by-month play into sessions with natural stopping points and a finished life the player can learn from and replay. Later epics add rows to these surfaces (messages, follow-up hints, planned activities, tax) without `year` importing their slices.

## Stories

- Story 4.1: Close the year in December
- Story 4.2: See my year
- Story 4.3: Get a recap when I come back
- Story 4.4: Reach one of four endings at 20
- Story 4.5: See the three choices that mattered most
- Story 4.6: Start a new life

## Requirements & Constraints

- **Year end and recap (built in 4.1-4.3):** nothing locks the player out. The teaser follows one rule: name the next age unlock with its price. If there is none, hint at an open follow-up pair. From month 55, with nothing left to unlock, point to the ending at 20. The recap never shows during setup (it would reveal the pengegave). After the ending, the ending shows instead of a recap.
- **Endings, checked in this order after month 60:**
  1. Loss: a rule 8 trigger that was true at the end of month 59 is still true at the end of month 60.
  2. Real win: the goal is reached and ending wellbeing is at or above the threshold.
  3. Hollow win: the goal is reached but ending wellbeing is below the threshold.
  4. Goal not reached: never framed as failure, with general advice.

  Every end state gives exactly one ending. A value exactly at the threshold, or a goal measure exactly at its target, counts as reached. Only the two month-ends count: the check when month 60 opens decides only whether it is a crisis month. A trigger first true at the end of month 60 is not a loss, but the summary names it. A trigger true at month 60's end that wasn't true at month 59's end gives no loss, even if another trigger was true at month 59's end. A minimum missed in months 58 and 59 and paid in month 60 is not a loss.
- **Rule 8 triggers:**
  - the current account is below 0
  - the card minimum has been missed two months in a row and the overdue amount is unpaid
  - debt is above the larger of 3 × the average wage of the last three months and NOK 5,000

  Card and debt data arrive with Epic 7, so loss tests use prepared states until then.
- **Goals (rule 13), checked once after month 60:**
  - Net savings ≥ NOK 100,000, where net savings = current + savings + BSU − debt.
  - Debt-free with a buffer: available money (current + savings − debt) ≥ NOK 30,000 at the end of each of months 49-60, and zero debt at 20, family loans and payment plans included. BSU doesn't count.
  - The experience bought by the end of month 56, with available money ≥ 0 at 20.

  Targets are config, and belongings don't count. Ending wellbeing is the average of months 19-60, rounded half up (49.5 shows as 50) before it is banded.
- **Ending summary:**
  - Up to three choices, ranked by the absolute size of their kroner effect (the sum of the money effects linked to them). Own-account transfers, taking a loan and paying down debt count as zero, but their interest counts.
  - Ties go to the earliest choice by month, then confirmation order. Choices with no kroner effect aren't ranked. Wages and other system causes are never ranked.
  - Applied activities of the same kind rank as one group, counted from the first one. A single activity is never ranked. Grouping can be cut.
  - Hollow win: the choice that lowered wellbeing most takes third place if it isn't already shown, or the largest system cause if no choice lowered wellbeing.
  - Only the shown choices can be opened.
- **"If you had chosen differently" line, first match:**
  1. Debt cost: the interest linked to a card or loan choice.
  2. Money kept: the difference to the option in the same event whose direct kroner effect differs most from the chosen one (ties go to the option listed first), grown with savings interest from the month after the choice to the 20th birthday. «… kr mer …» or «… kr mindre …» by the sign, always with a positive amount. Example: NOK 15,000 of the pengegave → 17 270 kr.
  3. Otherwise, or when the difference is 0: a pre-written text plus the stored wellbeing difference.

  For an activity group, the line shows the group's cost grown with interest, plus linked card interest, plus its summed wellbeing effect. No line re-runs months, and the game never shows a figure the engine didn't compute.
- **New life and ending early:**
  - A new life starts at 15 with a new goal and a new pengegave. Nothing carries over except the account's seen disclosures.
  - An account has at most one life in progress, and a start while one is active is refused.
  - Ending early (menu «Nytt liv», confirmed) sets `ended`. It can't be resumed, has no ending, and is refused during the setup steps.
  - A `completed` life stays read-only until a new start or account deletion.
- **Tone:** endings state consequences without scolding, and free time is never framed as wasted money.

## Technical Decisions

- **Slices:** `year` owns the year end, recap, ending, ending summary and play-again screen. The kernel (`shared/engine`) owns:
  - `unlocks.py`, the config `unlock_table`; the open/close months are read only there
  - `triggers.py` (rule 8), which Story 4.4 builds for the triggers that exist; it keeps the triggers true at each month-end for the loss check
  - `goals.py`
  - the start, continue, end-early and play-again actions

  `year` never imports `phone`, `work` or any other slice.
- **Rule 13 is already in the kernel (Story 3.6):** `goals.check` → `GoalResult(goal, reached, measure, target, debt, lowest_available_from_49, partial_window, bought)`. The kernel step `goal_check` stores it in the `goals` section, and `goal_result(state)` reads it back. `record_month_end` runs after `close_month` from month 49. `debt` is 0 until Epic 7. `experience_bought` is a fact provided by `phone`.
- **Continue after month 60:** planned activities → wellbeing → rule 8 → `close_month(60)` → `record_month_end` → `goal_check` → the `ending` month-step slot. The `ending` slot is `year`'s handler; it gets month = 60, reads `goal_result` and stores the ending in `year`'s section. The kernel's continue then sets `completed`. The hub's `continue_label` reads «Se hvordan det gikk» in month 60. `hub.completed` is the placeholder text that stands in for the CTA until the ending exists. After-action hooks never run on a completed life, and actions on it refuse with `409 game_ended`.
- **Extension points:**
  - The year end, recap and ending are built from view-part rows `(row_slot, order, build)`. Existing slots are `year_end.changed`, `year_end.money` and `recap.facts`.
  - The teaser is a single-winner field in the kernel's precedence table.
  - New registrations update `backend/tests/kernel_order.txt`.
  - New state fields default or get a state upgrade step.
- **View:** the engine computes every figure, and the frontend writes no game text.
  - Wellbeing averages are `{value, band}`, banded by one engine function.
  - The ending carries age 20 and year `start_year + 5`, and names months as «<month> <year>».
  - Live figures (teaser price, statuses) sit beside the text, never as template placeholders.
  - The view never exposes future draws.
- **Ranking data:** use the ledger's per-choice money and wellbeing totals and its cause links, with choice sequence numbers for tie-breaks. `internal` and `tax` flows never count. Ending and tip texts are versioned YAML content (`texts/`), written per mechanism and sign (about 18), plus system-cause texts. An option may override them with its own text.
- **Life requests:**
  - Ending early sets `status = ended` and keeps the row.
  - Only a start deletes the previous row, in one transaction: on-action hooks run with the old state as `before` (the playtest record's `play_again`/`start_over`), then the old row is deleted and the new one created. A failure rolls back all three.
  - The `request_id` is logged on the playthrough it ends or creates.
  - Slice tables use an FK to `playthroughs` with `ON DELETE CASCADE`. Data that survives a new life is keyed on `users`.
- **Frontend gates:**
  - `gateFor` order: start screens (`none`/`ended`/`playAgain`) → ending (`completed`) → setup step → recap → result → event → crisis step → year end.
  - Ending and recap are full-screen gates; `/meny`, `/om-tallene` and `/personvern` stay reachable. The year end is a Hjem gate.
  - «Spill på nytt» only sets `playAgain`, and only the life-goal screen sends the start.
  - «Nytt liv» sends end-early on an active life and only sets `playAgain` on a `completed` or `ended` one.
  - A `completed` view also carries the start texts and versions for play-again.
  - Announcements go through `announce()`.

## UX & Interaction Patterns

- **Ending (surface 25, mockup `#slutt`, `#slutt-hul`, `#slutt-ikke`, `#slutt-tap`):**
  - The avatar in the mirror with its chosen look (Extension).
  - The outcome heading and one sentence.
  - A facts card: saved against the livsmål; average wellbeing against the trivselsmål, with a past-tense status «Det gikk bra» / «Helt ok» / «Tungt»; debt.
  - Up to three choice rows (chevron, title, signed amount), each opening to one sentence and a meta line.
  - One «Spill på nytt».
  - The menu stays reachable. After the ending, login lands here.
- **Month 60 warning:** «Spillet slutter med gjeld hvis du fortsetter nå», and «Fortsett likevel» leads to the loss ending.
- **«Nytt liv»** in the menu asks for confirmation on an active life and is hidden during setup.
- Every amount has a sign and a word. Money colours are marks, never text colours.

## Cross-Story Dependencies

- **4.1-4.3 are built.** 4.4 adds `triggers.py` and the `ending` handler on top of 3.6's `goal_check`. 4.5 builds on 4.4's stored ending. 4.6's «Spill på nytt» is the ending's button.
- **From Epic 2:** the pipeline, envelope, `gateFor`, game store, month loop and slots, the ledger with cause links and month totals, wellbeing, the scene/mirror and the start screens.
- **From Epic 3:** savings interest, BSU and `GoalResult`.
- **Added by later epics:**
  - the follow-up teaser hint (5.5), the recap message count (5.2) and the recap's planned activities (6.1)
  - tax and the expected BSU deduction on the year end (6.5)
  - activity groups (6.2; prepared states until then)
  - real crises, card and loan interest for the loss rule, and debt lines (Epic 7; prepared states until then)
  - seen disclosures surviving a new life (9.3)
  - seeded users near each ending (10.5)
- Every new endpoint joins the two-player isolation tests.
