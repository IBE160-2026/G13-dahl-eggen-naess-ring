---
title: 'Story 5.2: Get the right messages each month'
type: 'feature'
created: '2026-12-09'
status: 'done'
baseline_commit: '7d7592cac7a32fe20f89814220d5b2b93f571177'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-5-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Nothing makes a message arrive. The phone from 5.1 only shows event copies and messages that tests wrote. The selection step picks the month's event and nothing else (FR-55, FR-16, FR-54; AD-6, AD-8, AD-13, AD-21; UX-DR9; #123).

**Approach:**
- The kernel's selection step also decides the month's messages, under the cap and fill order.
- `phone` proposes two kinds of message:
  - drawn info messages, by age, flags and one-off rule
  - triggered bank messages: goal 1's 25/50/75/100 % thresholds, on exact amounts, and the one-time savings-interest message
- A recap row says how many messages arrived this month.

**Decisions:**
- **Storage moves to the kernel:** AD-8 says the selection step alone writes what arrives, and `shared` can't write `phone`'s section. So arrivals live in a new kernel section `messages`, which holds `arrived` (append-only, every month) and `carried` (bank messages that didn't fit). `PhoneSection` is removed. Only tests wrote it, and `GameState` ignores the old key. The spine's AD-8 row is updated with the reason.
- **Kernel candidates:** a message proposer returns `MessageCandidate`s. Each is a stored item plus `category` (`bank`/`invitation`/`info`), `drawn`, `params`, and an optional `group` and `rank`.
- **The step's rules:**
  - Drawn candidates are kept when the age, flags and one-off rule fit.
  - The step draws without replacement, with one draw key per slot (`selection:message:<slot>`).
  - Bank goes first, then invitations, then info, up to `messages_per_month` (3).
  - Leftover bank messages are carried to next month. A carried message is dropped when a candidate in the same `group` has a higher `rank`.
- **Goal 1 progress:** a minimal `shared/engine/goals.py` with `net_savings(state)`, the current account plus savings. BSU (3.2) and debt (Epic 7) join it when they merge, and Story 3.6 builds the rest. Bank thresholds apply only to `life_goal == save_big`. A threshold counts as passed when `net × 100 ≥ t × goal_target_save_big`. Every threshold up to the highest one passed counts as passed, so none is sent twice. The phone reads what was sent from `messages.arrived` and `carried`.
- **Interest message:** the interest earned so far is the ledger's `interest.earned` summed over all months. The message is sent once, the first month that sum is above `interest_message_threshold` (50). UX says «over 50 kr», so exactly 50 doesn't send it.
- **Message content:** `Message` gets `arrival`, which is `drawn{age, requires_flags, blocks_flags, once}`, `goal_threshold{threshold}` or `savings_interest`. The content check limits each message's placeholders to `{nickname}`, `{month}` and what its arrival provides (`{amount}` for the two bank arrivals). It also requires exactly one message per threshold and one interest message. A stored version that differs from the library's raises `ContentIdMissing`, as a missing id does (5.1).
- **Texts:** T-180 to T-189 are reserved for 5.2, after 9.1's T-160–T-179, and noted on #294. The new message texts are drafts the group may polish.
- **Playtest record:** 5.2 adds nothing. Invitations and `invitation_applied` belong to 6.2.
- **Info per month** (decided by the human, 2026-12-09):
  - At most `info_messages_per_month` (config, default 1) info messages are drawn, and only into slots the bank and invitations left free.
  - This keeps one-off messages spread over the years.
  - PRD FR-55 «How many» and the brief's «Messages a month» row get a dated note.
- **Toast order** (decided by the human, 2026-12-09, settles the 5.1 deferral):
  - Within a month, the stored messages come first in fill order, then the event copy.
  - So the toast shows a real message when there is one.
  - EXPERIENCE «Toast» gets a note.
- **Size:** about 2,400 tokens, kept as one spec (decided by the human, 2026-12-09). Drawn and triggered messages share the cap and fill order.

## Boundaries & Constraints

**Always:**
- Every figure in a text is captured in `params` when the message arrives (AD-13).
- Every draw goes through `draws.py` keys and the draw store, and tests pre-fill the store.
- `phone` reads only facts and kernel sections, and every registration updates `kernel_order.txt` and `state_schema.json`.
- `messages.arrived` stays append-only, with a test, so the row keys from 5.1 stay stable.

**Never:**
- Offers or unlocks (5.3/5.4), invitations (6.2), or the savings target (9.5).
- `goals.progress`, `available_money` or the progress bar (3.6).
- A `STATE_SCHEMA` bump.
- Frontend redesign: the views keep 5.1's shape.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 75 % boundary | goal 1, net 75 000 / 74 999 of 100 000 | 75 % message / 50 % message (or none if already sent) | N/A |
| Several passed | 0 → 80 000 in one month | only the 75 % message, and 25 and 50 count as passed | N/A |
| Not goal 1 | goal 2, net 100 000 | no threshold message | N/A |
| Interest | earned so far 49, 50, then 51 | the message comes the month it reaches 51, once, with `{amount}` 51 kr | N/A |
| Cap | 2 bank and 3 eligible info, cap 3, info 1 | 2 bank and 1 info | N/A |
| Toast order | a bank message and the event copy this month | the bank row comes before the copy | N/A |
| Carried | bank overflow at cap 1 | it arrives next month, or is dropped if a higher threshold arrives first | N/A |
| One-off | an info message that has arrived before | never drawn again | N/A |
| Reload | the same month is viewed again | the same stored messages (no new draw) | N/A |
| Recap | 2 messages this month | «2 nye meldinger» row at `recap.facts` order 30 | N/A |
| Bad text | a drawn message uses `{amount}` | content check fails, naming the file | CI fails |

</frozen-after-approval>

## Code Map

- `backend/app/shared/engine/selection.py` -- `select_month`, `PROPOSER_KINDS`, `eligible_events`/`event_eligible`, `age_in_months`; add the message kind, `MessageCandidate`, `MessagesSection`, eligibility, cap, fill and carry
- `backend/app/shared/engine/pipeline.py:103` -- pass the message proposers; `kernel.py:753,797` proposer checks, kernel sections (order 7)
- `backend/app/shared/engine/draws.py:55` -- add `message_slot_key(slot)`
- `backend/app/shared/engine/ledger.py:138-157,391` -- balances, `closed[*].totals`; add `interest_earned_so_far`
- `backend/app/shared/engine/content_model.py:245,464,841,1031,1111` -- `ConfigFigures`, `AgeRange`, `Message`, `REQUIRED_TEXT_KEYS["phone"]`, placeholders; `check.py:286,613`
- `backend/app/features/life/engine/view.py:50` -- `GOAL_TARGETS`; facts: `life_goal`, `event_flags_set` (`facts.py:84`)
- `backend/app/features/phone/{contrib,engine/section,engine/view}.py` -- remove the section, add the proposer and the recap row; the view reads `MessagesSection`
- `backend/app/features/year/engine/view.py:439` -- `FactRow` builder pattern
- Fixtures: `content_fixtures.py:93,235`, `engine_fixtures.py:312,592`, `test_content_model.py:184`; `content/config/{v1,test-v1}/figures.yaml`
- `frontend/e2e/helpers.ts:125` `prepareMessages` -- write `messages.arrived`; view fixtures through `app.cli dump-view-fixtures`

## Tasks & Acceptance

**Execution:**
- [x] `content_model.py`, `check.py`, `figures.yaml` ×2, fixtures -- `arrival`, the placeholder and coverage checks, `messages_per_month`, `info_messages_per_month` and `interest_message_threshold`, with failing-fixture tests
- [x] `content/library/{v1,test-v1}/messages/`, `texts/T-180..` -- give M-001..003 `arrival`, and add 4 threshold messages, the interest message, a few info drafts and the recap texts
- [x] `shared/engine/{selection,draws,ledger,goals}.py`, `pipeline.py`, `kernel.py` -- the step's message half and the helpers, with unit tests for every matrix row
- [x] `features/phone/` -- the proposer, the recap row, and the view on the kernel section; append-only and key-stability tests
- [x] `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts`, view fixtures, `e2e/helpers.ts` -- goldens and test helpers
- [x] `ARCHITECTURE-SPINE.md` (AD-8 row), `prd.md` (FR-55 note), brief `addendum.md` («Messages a month» note), `EXPERIENCE.md` («Toast» note), `deferred-work.md` (close the 5.1 items this settles), `sprint-status.yaml`

**Acceptance Criteria:**
- Given a seeded playthrough, when months 1-60 are played by the engine, then no month gets more than the cap, no one-off message repeats, and the result is the same for the same seed.
- Given an old document with a `phone` key, when it loads, then it loads without error and has an empty `messages` section.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports && uv run python -m app.cli content check` -- expected: clean
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode uv run pytest` -- expected: all pass
- `cd frontend && npm run lint && npm run typecheck && npm run api:check && npm test` -- expected: all pass
- `SIGN_UP_LIMIT_PER_HOUR=1000 docker compose up -d --build --wait && cd frontend && npm run e2e` -- expected: all pass

## Implementation Notes

- **Recap count:** «Nye meldinger» counts the stored messages that arrived in the open month (`messages.arrived`). The event copy isn't a message (epic 5 context), so it isn't counted, even though the sticker and «Nye i <måned>» show it. The label is T-180 (`recap` `fact.messages`); the value is the bare number, as the mockup's facts card draws it («Nye meldinger 2»).
- **`{amount}` in a threshold message** is goal 1's target (`goal_target_save_big`, «100 000 kr»), not the savings at that point, so a bank message carried to next month never shows a stale figure. The interest message's `{amount}` is the interest earned so far when it is proposed.
- **Fill details:** within a category, triggered candidates come first in proposal order, then drawn ones by draw. Carried bank messages come before this month's bank candidates, and they are re-checked against the pinned library (same id and version) before they arrive. Info messages that don't fit are dropped, never carried. Drawn messages are proposed by `phone` as category `info` (their `kind`); invitations (6.2) will use the same path.
- **Proposers:** two `message` proposers in `phone`, drawn (order 10) and bank (order 20). The kernel refuses a `MessageCandidate` whose `drawn` doesn't match its message's arrival.
- **Content:** v1 and test-v1 get M-001-M-003 with arrivals, M-004-M-007 (goal 1's thresholds), M-008 (savings interest), M-009-M-011 (info drafts from Amir, Ida and family), and T-180. Every library must now have the bank messages, so a library with no `messages/` fails the check (the 5.1 test that allowed it is replaced).
- **e2e:** `prepareMessages` writes `messages.arrived` and empties `carried`. `phone.spec.ts` no longer asserts an empty February before preparing, since February now gets real messages.
- **After merging main with Story 3.2 (2026-12-10):** `goals.net_savings` adds the BSU, as rule 13 and this spec's Goal 1 decision say. The ledger books BSU interest as `interest.earned` too, and a closed month keeps only its totals, so the interest sum counts savings and BSU interest together, as the frozen decision («`interest.earned` summed over all months») reads. M-008's text now says «Sparingen din har gitt deg …», not «Sparekontoen …», so it stays true for a BSU holder. It is a text-only change, so the version stays 1.
- **Frontend unit tests:** the re-dumped fixtures carry real messages, so `HjemStatus.test.tsx` leaves the pane's inbox rows out of its «only these links» check, and its quiet-continue test uses a February with no new row. `RecapScreen.test.tsx` expects the third fact.

## Spec Change Log

## Review Triage Log

Review iteration 1 (blind hunter, edge case hunter, verification gap), 2026-12-09. No earlier triage logs for this story.

| # | Finding | Verdict | Evidence | Route |
|---|---------|---------|----------|-------|
| 1 | M-002 (`once: false`) floods the inbox once the one-offs are used (BH) | medium | It is the only repeatable drawn message, and `info_messages_per_month` is 1, so it fills the info slot almost every month to 18y5m: `ci-ferdig.json` holds the pizza text 36 times, against the story's «without flooding me». The fix is content: `once: true`. | patch |
| 2 | The three new `ConfigFigures` refusals have no tests (VG, BH) | medium | `test_figure_refusals` has no row for them, and `_figures()` gives every unlisted figure 1, which passes; deleting any `raise` leaves the suite green. The Execution task asked for failing-fixture tests. | patch |
| 3 | `Message.is_bank` is dead code (VG, BH) | low | A repo search finds only its definition; the step and proposers use `isinstance(..., DrawnArrival)`. Deletion. | patch |
| 4 | `GOAL_THRESHOLDS` and `GoalThreshold` repeat the same values (BH) | low | Two hand-kept lists in `content_model.py`; the check iterates the tuple and the schema validates the Literal, so a fifth threshold added to one only would be accepted but never checked. Direct correction (`get_args`). | patch |
| 5 | The loader's comment still calls `messages/` optional (EC) | low | `loader.py` «Optional too: a library with no messages needs no `messages/`» contradicts `message_errors`, which now fails such a library. Comment edit. | patch |
| 6 | `interest_message_threshold` cites no rule-set row and says `settled` (BH) | low | The brief addendum has a «Savings interest message» row with status Tuning; both `figures.yaml` files say `rule_set_row: "None: …"`, `status: settled`. | patch |
| 7 | M-010 hints at a summer job months before one can be taken (BH) | low | Its age starts at 16y0m; FR-18's first summer-job offer is month 18 (16y5m). One-value content fix. | patch |
| 8 | The re-check of carried messages has no test (BH) | low | `still_there = eligible_messages(..., stored.carried)` is the Implementation Notes' «re-checked against the pinned library», but no test has a carried message whose id or version is gone. One test. | patch |
| 9 | Docstring slips in `test_proposers.py` `_state`, `kernel.py` (story order) and `ledger.py` (reflow) (BH) | low | Each reads as described; text-only fixes. | patch |
| 10 | The recap count (no event copy) can differ from the sticker by one, and only the spec says so; epics.md and epic-5-context.md aren't updated where 5.2 departs from or settles them (BH) | low | EXPERIENCE «Recap», epics.md Story 5.2 and epic-5-context.md («The kernel knows only the `event` kind so far», the «Carried over from 5.1» items) have no note. CLAUDE.md asks for the story and source to be updated in the same PR. Doc notes. | patch |
| 11 | `interest_earned_so_far` will count BSU interest once 3.2 merges (BH) | maybe-false | 3.2 wasn't on main at review time; `add_interest` documents a separate cause for BSU, but whether it books into the same `interest.earned` part decided it. Medium if true. Settled in the same PR (2026-12-10): 3.2 merged, BSU interest is in `interest.earned`, and M-008 now reads «Sparingen din …»; see Implementation Notes. | defer |
| 12 | A stored message whose version changed fails the whole `GET /api/game` (BH) | false | The frozen intent requires it: «A stored version that differs from the library's raises `ContentIdMissing`, as a missing id does». A fix would edit the spec. | reject |
| 13 | sprint-status says `in-progress` while the spec says `in-review` (BH) | false | Step 5 of the build moves sprint-status with the spec; the two are not out of step at the end of the run. | reject |
| 14 | A bank message carried from month 60 is never delivered (EC) | low | Bank candidates are at most one threshold and one interest message a month, so with the cap at 3 nothing overflows; only a config cap of 1 reaches it, and the life ends anyway. Fix adds a branch. | reject |
| 15 | A proposer's `category` isn't checked against the message's arrival (EC) | low | Both proposers set the category from the arrival; no producer mismatches it. Fix adds a guard for a future proposer (6.2). | reject |
| 16 | A message proposer returning a plain `StoredItem` is silently dropped (EC) | low | Same pattern as the event half; both phone proposers return `MessageCandidate`, and the playthrough test catches an empty result. Fix adds a guard. | reject |
| 17 | A carried threshold message can be untrue when it arrives (BH) | low | Carrying needs bank overflow, which the cap of 3 never reaches (see 14). Fix adds a re-check. | reject |
| 18 | A bank message could name a non-bank sender (BH) | low | All bank messages in v1 and test-v1 name `bank`; the fix adds a content rule. | reject |
| 19 | No e2e sees real messages arrive through the running stack (BH) | low | `backend/tests/test_messages.py` plays 60 months through the real kernel and pipeline; the fix adds an e2e. | reject |
| 20 | The reload test proves little (BH) | low | The view is pure and the step runs once per month open; nothing re-runs it on a reload. Fix adds a test of a path that doesn't exist. | reject |
| 21 | The savings-interest message has different ids per fixture set, and `CAP` is hard-coded in a test (BH) | low | Readability only; tests pass and are correct against their own fixtures. | reject |
