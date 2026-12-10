# Epic 4 Context: Året, slutten og et nytt liv

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Close the game loop. Each December the player gets a year end that sums up the year and teases what comes next. After a break they get a short recap. At 20, after month 60, they reach exactly one of four endings (loss, real win, hollow win, goal not reached), see the three choices that mattered most and what another choice would have given, and can start a new life from 15, either after the ending or before it. This turns month-by-month play into sessions with natural stopping points and a finished life the player can learn from and replay. Later epics add rows to these surfaces (follow-up hints, planned activities, tax) without `year` importing their slices.

## Stories

- Story 4.1: Close the year in December
- Story 4.2: See my year
- Story 4.3: Get a recap when I come back
- Story 4.4: Reach one of four endings at 20
- Story 4.5: See the three choices that mattered most
- Story 4.6: Start a new life

## Requirements & Constraints

- **Year end and recap (built in 4.1-4.3):** nothing locks the player out. The teaser follows one rule: name the next age unlock with its price. If there is none, hint at an open follow-up pair. From month 55, with nothing left to unlock, point to the ending at 20. The recap never shows during setup (it would reveal the pengegave). After the ending, the ending shows instead of a recap.
- **Endings (built in 4.4), checked in this order after month 60:**
  1. Loss: a rule 8 trigger that was true at the end of month 59 is still true at the end of month 60.
  2. Real win: the goal is reached and ending wellbeing is at or above the threshold.
  3. Hollow win: the goal is reached but ending wellbeing is below the threshold.
  4. Goal not reached: never framed as failure, with general advice.

  Every end state gives exactly one ending. A value exactly at the threshold, or a goal measure exactly at its target, counts as reached. Only the two month-ends count. A trigger first true at the end of month 60 is not a loss, but the summary names it. Rule 8's triggers are the current account below 0, a card minimum missed two months in a row and unpaid, and debt above the larger of 3 × the average wage of the last three months and NOK 5,000. Card and debt arrive with Epic 7, so loss tests use prepared states until then.
- **Goals (rule 13), checked once after month 60:** net savings (current + savings + BSU − debt) ≥ NOK 100,000; or debt-free with a buffer (available money ≥ NOK 30,000 at the end of each of months 49-60, zero debt at 20, BSU not counted); or the experience bought by the end of month 56 with available money ≥ 0 at 20. Targets are config, and belongings don't count. Ending wellbeing is the average of months 19-60, rounded half up before it is banded.
- **Ending summary (4.5):**
  - Up to three choices, ranked by the absolute size of their kroner effect (the sum of the money effects linked to them). Own-account transfers, taking a loan and paying down debt count as zero, but their interest counts.
  - Ties go to the earliest choice by month, then confirmation order. Choices with no kroner effect aren't ranked, so fewer than three can show. Wages, tax and other system causes are never ranked.
  - Applied activities of the same kind rank as one group by their summed effect, counted from the first one. A single activity is never ranked. Grouping can be cut.
  - Hollow win: the choice that lowered wellbeing most (a group by its summed effect) takes third place if it isn't already shown, or the largest system cause if no choice lowered wellbeing.
  - Only the shown choices can be opened.
- **"If you had chosen differently" line, first match:**
  1. Debt cost: the interest linked to a card or loan choice (prepared states until Epic 7).
  2. Money kept: the difference to the option in the same event whose direct kroner effect differs most from the chosen one (ties go to the option listed first), grown with savings interest from the month after the choice to the 20th birthday. «… kr mer …» or «… kr mindre …» by the sign, always with a positive amount, with a test for each sign. Example: NOK 15,000 of the pengegave spent instead of saved → «… 17 270 kr mer …».
  3. Otherwise, or when the difference is 0: a pre-written text plus the stored wellbeing difference.

  For an activity group, the line shows the group's cost grown with interest, plus linked card interest, plus its summed wellbeing effect, with a pre-written tip. No line re-runs months, and the game never shows a figure the engine didn't compute.
- **New life (built in 4.6):** a new life starts at 15 with a new goal and a new pengegave, and nothing carries over except the account's seen disclosures. One life in progress per account. Ending early sets `ended`, can't be resumed, has no ending, and is refused during setup. A `completed` life stays read-only until a new start or account deletion.
- **Tone:** endings state consequences without scolding, and free time is never framed as wasted money.

## Technical Decisions

- **Slices:** `year` owns the year end, recap, ending, ending summary and play-again screen, and never imports `phone`, `work` or any other slice. The kernel (`shared/engine`) owns `unlocks.py`, `triggers.py` (rule 8), `goals.py` and the start, continue and end-early actions.
- **Month 60 (built):** … → `triggers` step (between `december_bsu` and `close_month`, keeps the last two month-end trigger records in the kernel section `triggers`; `below_zero` is the only live trigger until Epic 7) → `close_month(60)` → `record_month_end` → `goal_check` → the `ending` slot. `year`'s handler `store_ending` (order 10) stores an `EndingRecord` (kind, ending wellbeing, threshold, reached, loss triggers, triggers new at 60) in `year`'s section `year`, and provides the fact `ending`. Then continue sets `completed`. A life completed before 4.4 (or 3.6) gets its ending worked out on read with the same functions, storing nothing. Actions on a completed life refuse with `409 game_ended`.
- **`GoalResult`** (from 3.6): `goal, reached, measure, target, debt, lowest_available_from_49, partial_window, bought`, read with `goal_result(state)`. `debt` is 0 until Epic 7.
- **Ranking data:** each applied choice has a sequence number in confirmation order, used for cause links and tie-breaks (never `request_id` or log order). The state keeps per-choice money and wellbeing totals; money is `in − out + earned − charged` of the ledger calls caused by the choice, and `internal` and `tax` calls never count. Interest counts by the choice's share of the account's cause parts, and money moved with `carry_parts` keeps its choice parts (a saved gift's interest stays with the gift's choice). `ChoiceRecord.kind` is `event` or `option`. Taking a job or the summer job is a choice of kind `option` with no money of its own; its wage is booked under `system:wage`, so it has no kroner effect to rank. Ending and tip texts are versioned YAML content (`texts/`), written per mechanism and sign (about 18), plus system-cause texts; an option may override them with its own text.
- **Extension points:** the year end, recap and ending are built from view-part rows `(row_slot, order, build)` (slots `year_end.changed`, `year_end.money`, `recap.facts`). The teaser is a single-winner field in the kernel's precedence table. New registrations update `backend/tests/kernel_order.txt`; new state fields default or get a state upgrade step.
- **View:** the engine computes every figure, and the frontend writes no game text. Wellbeing averages are `{value, band}`, banded by one engine function. The ending shows the age only as the mirror's «20 år» and no year; any month it names is «<month> <year>». Live figures sit beside the text, never as template placeholders. The view never exposes future draws.
- **Life requests (built):** play again has no action of its own: it is the `start` sent from the life-goal screen with the shown row's `playthrough_id`, accepted only on a `completed` or `ended` row it names (else `409 game_changed`). In one transaction the on-action hooks run with the old state as `before` (playtest start kind `play_again` or `start_over`), the old row is deleted and the new one inserted; a failure rolls back all three. End early is the kernel member `end_early` (no fields): `wrong_step` during setup, `game_ended` on a life that isn't active, else `status = ended`, keeping the month. Slice tables use an FK to `playthroughs` with `ON DELETE CASCADE`; data that survives a new life is keyed on `users`.
- **Frontend gates:** `gateFor` order: start screens (`none`/`ended`/`playAgain`) → ending (`completed`) → setup step → recap → result → event → crisis step → year end. Ending and recap are full-screen gates; `/meny`, `/om-tallene` and `/personvern` stay reachable, and `/penger`, `/aaret` and `/mobil` send a completed life to `/hjem`. «Spill på nytt» only sets the page session's `playAgain`. Announcements go through `announce()`.

## UX & Interaction Patterns

- **Ending (surface 25, mockup `#slutt`, `#slutt-hul`, `#slutt-ikke`, `#slutt-tap`):**
  - The avatar in the mirror first, with its chosen look and «20 år».
  - The outcome heading and one sentence.
  - A facts card: the goal's measure named as on the bank's life-goal card («Spart», «Lavest fra januar <year>», or «Tilgjengelig» with «Opplevelsen ble kjøpt» / «… ble ikke kjøpt»); average wellbeing against the trivselsmål with a past-tense status «Det gikk bra» / «Helt ok» / «Tungt»; debt. A trigger first true at 60 is named in one line under the facts.
  - Then up to three choice rows (chevron, title, signed amount), each opening to one sentence and a meta line (4.5).
  - One live «Spill på nytt», which shows the life-goal screen with focus on its h1 and sends nothing.
  - The menu stays reachable. After the ending, login lands here.
- **Month 60 warning:** «Spillet slutter med gjeld hvis du fortsetter nå», and «Fortsett likevel» leads to the loss ending.
- **«Start et nytt liv»** in the menu, after «Dette lagrer vi»: on an active life it opens the sheet «Starte et nytt liv?» with the danger button «Start på nytt»; on a completed or ended life it goes straight to the start screens. Hidden with no life and during setup; locked offline and while a request is out.
- Every amount has a sign and a word. Money colours are marks, never text colours.

## Cross-Story Dependencies

- **4.1-4.4 and 4.6 are built; 4.5 is left.** 4.5 adds the ranked choices and their lines to 4.4's stored ending and its `year.ending` view.
- **From Epic 2:** the pipeline, envelope, `gateFor`, game store, month loop and slots, the ledger with cause links and month totals, wellbeing, the scene/mirror and the start screens.
- **From Epic 3:** savings interest, BSU and `GoalResult`.
- **From Epics 5 and 6 (built):** open options and `ChoiceRecord.kind` (5.4), the recap's message count (5.2), jobs and wages (6.3), the summer job (6.4), and tax with the year end's tax line (6.5).
- **Added by later epics:**
  - the follow-up teaser hint (5.5) and the recap's planned activities (6.1)
  - activity groups (6.2; prepared states until then)
  - real crises, card and loan interest for the loss rule and FR-39's debt line, and debt (Epic 7; prepared states until then)
  - seen disclosures surviving a new life (9.3)
  - seeded users near each ending (10.5)
- Every new endpoint joins the two-player isolation tests.
