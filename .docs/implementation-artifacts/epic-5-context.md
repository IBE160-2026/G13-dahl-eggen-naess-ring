# Epic 5 Context: Mobilen og valgene som står åpne

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Make the world talk to the player through the phone. The player has an inbox (`/mobil`, surfaces 09-11) of pre-written messages from friends, family, the employer and the bank. Options open by in-game age from the FR-18 unlock table and stay open until the player takes them, and the big experience for goal-3 players is the first real one. Earlier event choices come back as boomerang follow-ups. The epic owns the `phone` slice and registers message, offer and follow-up proposers in the kernel's one selection step (AD-8). Each option's own rules (jobs, card, loan, licences, moped) come with Epics 6-8. This epic builds the open-option machinery and tests it with the experience and prepared options. Story 5.1 is done, so the inbox, thread, toast and event copies exist. 5.2-5.5 make real messages, offers and follow-ups arrive.

## Stories

- Story 5.1: Read my messages on the phone (done)
- Story 5.2: Get the right messages each month
- Story 5.3: Unlock options as I grow up
- Story 5.4: Take options that stay open, including the big experience
- Story 5.5: Meet follow-ups to my earlier choices

## Requirements & Constraints

- **Messages:** there are three kinds. Info needs no action. An invitation makes an activity available that month. An offer points to an open option, extra shifts, an answer about hours or a one-time gift, and can carry a tip. All messages are pre-written Norwegian from fictional senders, and the player can't reply. Every amount is the engine's figure, and the server fills in the nickname. Texts never put the nickname in the genitive (the content check fails the placeholder followed by «s», «'» or «’»). This month's messages are marked new, and older ones stay readable for the whole playthrough. Reading is never stored, and nothing marks messages unread across months. The event copy (when the event has a sender) is not a message and doesn't count toward the cap.
- **Which messages arrive:** invitations, info and drawn offers are drawn from the seed. Bank messages and the other offers are triggered by state. Both are decided when the month opens and stored, so a reload or another device shows the same messages. A message is eligible when the age is in its range, its required flags are set and no blocking flag is set. Payment is never checked. A one-off message never repeats. At most 3 new messages arrive a month (config). Offers, answers about hours and the event copy always arrive and don't count. The rest fill in this order: bank, invitations, info. A bank message that doesn't fit comes next month. Invitations are 0-2 a month, each at most once per in-game year. A drawn offer can only be taken in the month it arrives.
- **Bank thresholds:** there are messages at 25/50/75/100 % of goal 1 now, and of the savings target from 9.5. Compare exact amounts (`amount × 100 ≥ threshold × price`), never a rounded percentage. 75 000 of 100 000 sends the 75 % message, and 74 999 doesn't. Test at each boundary. Each threshold is sent once per target. If several pass in one month, they all count as passed, and only the highest is sent. A bank message carried to next month is dropped if a higher one replaces it. Progress is measured at month open, after the steps up to savings interest. A savings-interest message is sent once, the first month the interest earned so far passes 50 kr (config).
- **Unlocks:** months by option:
  - Savings/BSU: 1.
  - Part-time job: 3, up to 40 h from 19.
  - Moped licence: 13.
  - Summer jobs: offered 18/30/42, paid 19/31/43.
  - Car licence (draw and paid): 37.
  - Credit card: 37, offered 39.
  - Consumer loan: 37, offered 49.
  - Experience: 44-56, goal 3 only.
  - Full-time job: offered 54, starts 55.

  Only age unlocks an option. Taking one before its month is refused (NFR-7), but its age and price may show as a locked post-it. An offer message always arrives in its month unless the option is taken, closed or blocked by its one-at-a-time rule. Nothing pushes an offer out.
- **Open options:** an option is the same everywhere (offer message, bank, job view). Taking it is one action with a cause link, and it is not the month's real choice. If the player can't pay yet, it shows the missing amount and stays open. If it is blocked for another reason, it shows what's missing and taking it is refused. A dated offer shows as expired after its last day and is refused. The one-at-a-time rules:
  - Licences and the experience: once per playthrough.
  - Moped: one at a time.
  - Credit card: one per playthrough.
  - Consumer loan, job, family loan and payment plan: one at a time.
- **Experience:** costs 60 000 kr (config), is offered in month 44 and stays open to the end of month 56. It is paid from the current account plus savings, never on credit. It is refused when `goals.available_money(state)` is below the price. Goal 1 and goal 2 never get the offer, and taking it anyway is refused.
- **Follow-ups:** the delay is drawn from the pair's range (2 ≤ min ≤ max ≤ 12) and stored. The follow-up takes the first active month at or after it. An opener is drawable only if its longest delay lands by the last active month. If the follow-up's flag is cleared, it is dropped. If its age range or flags no longer fit, it is dropped and reported, and never shown out of range. Collision order: crisis, card warning, follow-ups in due order, then the drawn event. A follow-up that is pushed out takes the next active month or makes month 59/60 active. If neither works, it is dropped and reported.

## Technical Decisions

- **Slice:** code lives in `features/phone/`. The unlock table is kernel code (`shared/engine/unlocks.py`). It is config `unlock_table` (with `price_moped_licence`, `price_car_licence` and `experience_price`), added by 4.1. Other slices are reached only through extension points:
  - selection proposers
  - effect handlers
  - message actions
  - facts
  - view parts and rows
  - the teaser precedence table

  Every registration updates `backend/tests/kernel_order.txt`.
- **Selection step:** register with `add_selection_proposer(kind, order, propose)`. Proposers never draw. All draws go through the draw store with `draws.py` keys. The kernel knows the `event` and `message` kinds (`message` since 5.2), so other new kinds must be added to it. One eligibility check, then the cap and fill order, decides what arrives. Stored items carry `source: library` with id and version. Flags come only from facts, never from another slice's section.
- **Open options as content:** each option is one item in `content/library/vN/options/`, and its offer message refers to it by id. Prices are parameter keys only. The item also holds `expires`, the one-at-a-time rule and its effects. Effects apply through the handler of the slice that owns the kind. Payment goes through `ledger.pay()` from the current account plus savings, never split with the card. Debt and available money come from `goals.py`, not from a fact. `phone` provides the `experience_bought` fact. It reads `life_goal`, `owns_moped`, the licences, `has_job`, `has_card`, `has_consumer_loan`, `has_family_loan` and `has_payment_plan`.
- **Text and view:**
  - **Placeholders:** every figure in a message is captured as a named parameter when the message arrives. Only `{nickname}` and `{month}` are resolved when the view is built. An event copy may use only those two.
  - **Live figures:** offer previews, missing amounts and teaser prices are view statuses shown beside the text, never placeholders.
  - **What the view carries:** each message's arrival month, its `new` flag and whether its offer is open. It never carries messages or follow-ups that haven't arrived yet.
  - **Years:** no game text writes a year or a month name outside the month placeholder.
- **Message actions:** a kind's buttons (the action member, label and locked state) are part of its view part. `/mobil/[id]` renders them with one `shared/ui` action button. Refusals use `ActionRefused(code)` (for example 409 `offer_not_open`), and each refusal gets its own test.
- **Frontend:** `/mobil` and `/mobil/[id]` open in the centre column at every width. The pane shows the inbox beside Hjem and Penger, and opening area routes in the pane is deferred. Opened ids and the toast-closed state live only in the game store's page-session record. When a month opens with new messages, «Ny melding fra X.» or «Ny melding fra X, og N til.» is read once with the hub.
- **Content check:** the open-option gate and «every FR-18 offer row has exactly one offer message» fail CI. The boomerang pairs, invitations per year and follow-up counts only report.

## UX & Interaction Patterns

- **Inbox (10):** the sections are «Nye i <måned>» and «Tidligere». Rows show sender initials in sender colours (`sender-emma`, `sender-job`, `sender-family`, `sender-friend`, cobalt for the bank). An unopened message has a coral dot with an ink ring and a bold row. Opening it clears the mark for this page only.
- **Unread count:** the sticker reads «2 nye» (named «2 nye meldinger»). The Mobil tab or rail reads «Mobil, 2 nye».
- **Thread (11):** read-only. An offer has a one-sentence tip. An invitation gets «Legg i planen» and «Nei takk» in 6.2. An expired offer shows as expired.
- **Toast (09):** shown below 1100 px, first in reading order on Hjem. It shows the first new message in fill order plus «og N til». × or Esc closes it, with focus to «Denne måneden». It never closes by itself and never takes focus.
- **Locked post-it (UX-DR31):** yellow, rotated, with a lock and «fra 18 år». It is not tappable before the unlock. Once open, it turns white with an open lock in `money-in`. Yellow always means *locked*.

## Cross-Story Dependencies

- **Inside the epic:**
  - 5.2 replaces 5.1's test-only messages with real selection and fill order.
  - 5.3 adds offer proposers on the unlock table.
  - 5.4 needs 5.3's unlocks.
  - 5.5 adds follow-up proposers in the kernel's merge order.
- **Done upstream:**
  - 2.6: the selection step for events.
  - 3.1: the ledger and savings interest.
  - 4.1: `unlock_table` and the teaser. 5.5 adds the boomerang hint to the teaser.
  - 4.3: the recap's `recap.facts` row slot. 5.2 takes order 30 for the message count. Epic 5 may also add rows to `year_end.changed`.
- **Still backlog:** 3.4 (`ledger.pay()` with savings cover) and 3.6 (`goals.py`: goal 1 progress and `available_money`, which doesn't exist yet). 5.2's goal 1 thresholds and 5.4's experience need them. 3.6 and 4.4 read `experience_bought` and use a stub until 5.4.
- **Later epics:**
  - 6.2: invitations.
  - 6.3/6.4: jobs and the job view's option rows.
  - 6.6: extra shifts and answers about hours.
  - 7.1: card. 7.3: loan.
  - 7.6/7.7: the card warning and crisis in the collision order.
  - 8.2-8.5: licences and moped (8.4's gift moped is a drawn offer).
  - 9.5: savings-target thresholds, compared on progress clamped to 0-100 %.
- **Carried over from 5.1:**
  - Settled by 5.2: a stored message's params cover every placeholder in its text (the content check limits them to what its arrival stores), and a library version mismatch raises `ContentIdMissing`.
  - Settled by 5.2: arrivals live in the kernel section `messages`, whose `arrived` is append-only, so the row keys `m<month>-<index>` stay stable.
  - Settled by 5.2: within a month the stored messages come first in fill order, then the event copy, so the toast leads with a real message when there is one.
  - Under «Tidligere», rows show only the month, so the same month in different years looks the same.
  - Settled by 5.2: it adds nothing to the playtest record; invitations and `invitation_applied` belong to 6.2.

<!-- Compiled 2026-12-09 from epics.md, the PRD and addendum, the architecture spine, the UX 2026-11-11, sprint status and deferred-work.md, after Story 5.1 was done and before 5.2 started. -->
