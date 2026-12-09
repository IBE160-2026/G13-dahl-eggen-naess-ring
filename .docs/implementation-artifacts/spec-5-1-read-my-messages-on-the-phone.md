---
title: 'Story 5.1: Read my messages on the phone'
type: 'feature'
created: '2026-12-08'
status: 'done'
baseline_commit: 'e8e3f9096cc926d02323d9cbebbb7a2901b0f45a'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-5-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The game world can't talk to the player. There is no phone: no inbox (surface 10), no thread (11), no toast (09), no unread marks, and events with a sender never reach the player as a message (FR-1, FR-54, NFR-1, NFR-2; AD-8, AD-13, AD-17, AD-18, AD-21; UX-DR3, UX-DR9, UX-DR17, UX-DR18, UX-DR40; #112, #123).

**Approach:** Add the `phone` slice. It has a `phone` state section for arrived messages, `messages/` content items, and a `phone` view part that lists stored messages plus the copy of each highlight event with a sender. Add `/mobil` and `/mobil/[id]`, the Mobil tab with its badge, the phone sticker, the toast below 1100 px and the inbox in the right pane from 1100 px. Unread marks live only in the page session. The content check gets the nickname-genitive rule.

**Decisions:**
- **Scope:** kept as one spec and one PR, genitive rule included (decided by the human, 2026-12-08).
- **Pane from 1100 px:** the pane shows the inbox on Hjem and Penger, with no toast. A row opens `/mobil/[id]` in the centre column, and `/mobil` works the same at every width. «Area routes open in the pane» stays deferred, as 3.1 did for the bank. Both EXPERIENCE's ≥1100 row and its desktop navigation line (line 59) say so, and `deferred-work.md` gets an entry (decided by the human, 2026-12-08).
- **Arrival:** 5.1 adds no arrival mechanism. Messages land in `phone.messages` only through tests: backend state builders, and an e2e `prepareMessages` that writes the state with psql, like `prepareEvent`. In real play the phone shows the event copies. Story 5.2's selection writes messages from then on.
- **Stored shape:** `ArrivedMessage` is `month` plus the `StoredItem` fields (`source`, `id`, `version`) plus `params: dict[str, str]`. The row key is `m<month>-<index in phone.messages>` for a stored message and `e<month>-<event id>` for an event copy. It is unique per arrival, even when 5.2 repeats a message id, and is what `/mobil/[id]` and the opened ids use.
- **Event copy:** this covers every regular `Event` in the choice records, plus the month's open event. Each one shows only when its pinned library has the same id and version and a `sender`. The gift (`GiftEvent`) and missing or changed items are skipped, as in `eligible_events`. A copy shows `sender.text` under the sender's name, carries `kind: event`, is new in its month and is never stored in `phone`.
- **Order:** months run newest first. Within a month the event copy comes first, then stored messages in stored order, until 5.2 sets the fill order. The toast takes the first new message in that order.
- **Engine texts:** the headings «Nye i <måned>» (`{month}`) and «Tidligere» (no placeholder) are texts of a new kind `phone`, at T-120 to T-139. This range is reserved for 5.1 so it doesn't collide with #293 (T-079–T-108), and the range is noted on #294. A `Message` text may use `{nickname}`, `{month}` and its own `params` keys. Sender names come from `lists.yaml` through the view.
- **Frontend chrome texts:** these are added to EXPERIENCE's word table, because they depend on the page session:
  - «1 ny» / «N nye», named «1 ny melding» / «N nye meldinger»
  - «Mobil, 1 ny» / «Mobil, N nye»
  - «Ny melding fra X.» / «Ny melding fra X, og N til.»
  - «Ingen meldinger ennå.»
  - the not-found text
- **Sender look:** initials are the first letter of the list name. The colour key is `emma` for Emma, `friend` for other friends, `family`, `job` for employer and `bank` (cobalt).
- **Sticker:** `Hub.tsx` builds it from `view.phone` rows minus the opened ids. It links to `/mobil`, reads «1 ny» / «N nye» with the coral dot and ink ring, or «Mobil» with no new messages. `SceneSticker` gets an accessible-name field. The kernel's `hub.scene` is unchanged.
- **Announcement:**
  - The sentence «Ny melding fra X[, og N til].» goes as `FocusManager`'s `message` on the gate change that shows the hub after a month opens. It is merged with any chrome message, and nothing calls `announce()` a second time. «og N til» gives the spine's number of new messages.
  - On a first load or a reload nothing is announced. The toast shows again, unannounced, because the page session is gone.
- **Toast:** below 1100 px, with a visible «og N til» line when there is more than one new message. Its closed state is per month (`toastClosedMonth`). Esc closes it only while focus is inside the toast.
- **Gates:** under a full-screen gate (start screens or setup), `/mobil` and `/mobil/[id]` send the player to `/hjem`, like `BankStatus`. Under the event and result gates the phone shows with the tabs.

## Boundaries & Constraints

**Always:**
- Every message text is rendered by the engine with `render()`. Only `{nickname}` and `{month}` are resolved at view time, and figures come from stored `params`.
- `phone` reads other slices only through facts and kernel sections, and `shared` never imports `phone`. Every registration updates `kernel_order.txt` and `state_schema.json`.
- New view types go into `openapi.json` and `schema.d.ts`. Frontend UX work loads the `impeccable` skill.
- Opened ids and `toastClosedMonth` live in the store's `PageSession`. They are never sent to the server or persisted.

**Never:**
- Message selection, cap, fill order, bank thresholds (5.2), offers, unlocks or option actions (5.3/5.4), invitation buttons (6.2), or follow-ups (5.5).
- Reading stored server-side, or an unread badge for an earlier month.
- A `STATE_SCHEMA` bump, since the `phone` section has defaults.
- Tabs or links to `/plan` or `/jobb`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Two new | 2 stored this month, 1 from month 3 | «Nye i <måned>» with 2 `new`, «Tidligere» with 1; sticker «2 nye»; tab «Mobil, 2 nye»; toast «og 1 til» | N/A |
| One new | only this month's event copy | sticker «1 ny» (named «1 ny melding»), tab «Mobil, 1 ny» | N/A |
| Event copy | open event E-002 (sender ida) | first row, Ida «I», `friend` colour, sender text; not in `phone` | N/A |
| No copy | open event without `sender`; gift E-000; id gone or version changed | no copy | skipped, no error |
| Open in page | open a new thread, go back | dot and bold cleared, count −1; a reload restores them | N/A |
| Next month | earlier month's message never opened | under «Tidligere», no dot, not counted | N/A |
| Empty | nothing stored, no copies | «Ingen meldinger ennå.», sticker «Mobil», no toast | N/A |
| Unknown id | `/mobil/ukjent` | not-found text and a back link to `/mobil` | no request |
| Genitive | text `{nickname}s`, `{nickname}'`, `{nickname}’` | content check fails, naming file and key | CI fails |
| Old state | document from before 5.1 | loads with an empty `phone` section | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/registry.py:23-29` -- add `phone` to `SLICES`; `backend/tests/test_boundaries.py:25` -- add `phone` (and the missing `belongings`); `pyproject.toml:75` `shared-no-slices`
- `backend/app/features/money/contrib.py` + `engine/section.py` -- the pattern to copy: `add_state_section`, `add_view_part`, a section with defaults
- `backend/app/shared/engine/kernel.py:552,602` -- `add_state_section`, `add_view_part`; `view.py:183` `ViewBase`, `ViewContext.nickname`
- `backend/app/shared/engine/selection.py:43,68,106-118` -- `StoredItem`, `open_event`, version-checked lookup to copy; `choices.py` `ChoicesSection.records`
- `backend/app/shared/engine/format.py:86` `render`, `MONTH_NAMES`
- `backend/app/shared/engine/content_model.py:770` `TextKind`, `:791` `REQUIRED_TEXT_KEYS`, `:884-960` placeholder tables, `:602` `Event.sender`, `:1030` `LibraryVersion`; `lists.yaml:39-46` senders
- `backend/app/shared/content/loader.py:276-312` -- load `messages/` like `events/`; `check.py:244,275` -- `game_texts`, `_text_errors` (genitive rule); tests `backend/tests/test_content_check.py`, `content_fixtures.py`
- `frontend/src/shared/ui/AppShell/AppShell.tsx:21-31` -- `GAME_TABS`, `pane`; `shared/ui/Scene/Scene.tsx:56-60` `SceneSticker`; `shared/gates/FocusManager.tsx:46-57` (`message`)
- `frontend/src/shared/api/store.ts:13,104-119` -- `PageSession`
- `frontend/src/app/(start)/hjem/{HjemStatus,Hub}.tsx`, `penger/BankStatus.tsx:41-46` -- shell use, gate redirect, «Denne måneden» focus target
- `frontend/e2e/helpers.ts:87` `prepareEvent` -- pattern for `prepareMessages`; `WIDTHS`, axe helpers

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/shared/engine/content_model.py`, `content/library/{v1,test-v1}/messages/M-001..003.yaml`, `texts/T-120..121.yaml` -- the `Message` item (`id`, `version`, `kind: info`, `sender`, `text`), `TextKind` `phone` with its placeholder entries -- prepared content
- [x] `backend/app/shared/content/{loader,check}.py` -- load and check `messages/`, and the genitive rule over all game texts, with a failing-fixture test
- [x] `backend/app/features/phone/{contrib.py,engine/section.py,engine/view.py,tests/}` -- `PhoneSection`, `ArrivedMessage`, `PhonePart` (headings, rows: key, sender name/initial/colour, text, month, `new`, kind) and event copies; tests for the matrix and the old-state load
- [x] `backend/app/registry.py`, `tests/test_boundaries.py`, `kernel_order.txt`, `state_schema.json`, `openapi.json` -- the registration and goldens
- [x] `frontend/src/features/phone/` -- `Inbox`, `Thread`, `MessageRow` and `Toast`, with Vitest tests; `app/(start)/mobil/{page,[id]/page}.tsx` with the gate redirect
- [x] `frontend/src/shared/{api/store.ts,ui/AppShell,ui/Scene}`, `app/(start)/hjem/*`, `penger/BankStatus.tsx` -- the page-session fields and selectors, the Mobil tab with its badge text, the sticker, the announcement via `FocusManager`, and the pane on Hjem and Penger
- [x] `frontend/src/shared/test/fixtures/views/`, `schema.d.ts` -- regenerate. Vitest uses the dumped event-copy fixtures; stored messages, 2 new and «og N til» are covered by backend tests and e2e
- [x] `EXPERIENCE.md` (line 59, the ≥1100 row, the word table), `deferred-work.md`, `sprint-status.yaml` -- the pane deviation and why, the chrome texts, the deferred «area routes in the pane», and 5.1's status
- [x] `frontend/e2e/phone.spec.ts`, `helpers.ts` -- `prepareMessages`, then inbox, thread, toast, the pane, a reload restoring the marks, and axe at `WIDTHS`

**Acceptance Criteria:**
- Given a new message below 1100 px, when the hub shows, then the toast is first in reading order, never takes focus or closes itself, opens the thread, and × or Esc closes it with focus to «Denne måneden».
- Given 1100 px or wider, when Hjem or Penger shows, then the pane holds the inbox with no toast, and a row opens the thread (surface 11) at `/mobil/[id]` in the centre column.
- Given a new, unopened message, then its row has the coral dot with the ink ring and bold text. Opening it clears both in this page only.
- Given the month opens with new messages, then the live region gets one write: the hub's gate announcement with the sentence attached.
- Given a game text using `{nickname}`, then every text in `v1` and `test-v1` passes the genitive rule.
- Given any width from 320 px, then `/mobil` and `/mobil/[id]` have no horizontal scroll and no serious axe findings.

## Spec Change Log

## Review Triage Log

- Spec review 2026-12-08 (subagent, before approval). All 11 findings were accepted and amended:
  - high: the sticker was in the kernel (`shared-no-slices`)
  - high: the announcement overwrote `FocusManager`'s
  - medium: the singular «1 ny» was missing
  - medium: the fixtures can't hold stored messages
  - medium: `ArrivedMessage` and the row key were undefined, and toast-closed wasn't per month
  - medium: the event-copy lookup raised on the gift and on version drift
  - medium: acceptance criteria were missing
  - medium: the `/mobil` gate behaviour was undefined
  - low: who owns which chrome text was unstated
  - low: the `phone` placeholder entries were missing
  - low: EXPERIENCE line 59, and Esc limited to the toast
- Code review 2026-12-08 (three layers: blind hunter, edge-case hunter, verification gap). One row per finding; duplicates name the row they join.
  - medium, patch: the month-60 completing continue (`hub:60` → `hub:60:completed`) attached the arrival sentence again, though no month opened (`HjemStatus.tsx:144-149`, confirmed against the `hubKey` at line 129 and `FocusManager`'s announce on key change).
  - medium, patch: `/mobil` has no round back button, though EXPERIENCE's 320–767 row gives the phone, bank and job one; `Bank.tsx:198` has it.
  - low, patch: the toast's link gives no «new message» context after a reload, when nothing is announced.
  - low, patch: a row's name holds the month abbreviation («mar»), which screen readers read as a word.
  - low, patch: `ArrivedMessage.month` had no 1–60 bound.
  - low, patch (verification gap): the Penger pane and the Mobil badge were untested (blind hunter's matching finding joins this row).
  - low, patch (verification gap): `toastClosedMonth` was untested across a month change.
  - low, patch (verification gap): a stored message's `{month}` as its arrival month was untested (blind hunter's matching finding joins this row).
  - low, patch (verification gap): the event copy's `{month}` was never rendered in a test.
  - low, patch (verification gap): messages in the library fingerprint were untested.
  - low, patch (verification gap): `/mobil` under the event and result gates was untested (blind hunter's matching finding joins this row).
  - low, patch (verification gap): the one-message arrival sentence was never asserted.
  - low, patch: EXPERIENCE's Story 5.1 word-table row left out «Lukk varselet», «Tilbake til meldingene» and «Ny».
  - low, patch: `epic-5-context.md` still said the routes open in the pane, and that the live region gives the total count; 5.2–5.5 build from it.
  - medium (unverified for 5.1), defer: a stored message's params aren't checked against the placeholders its text uses, so `render` raises `KeyError` and fails the whole view. The stored version isn't checked against the library's either (blind hunter and edge-case hunter, two findings each). Nothing writes `phone.messages` in 5.1 except tests, so this belongs to 5.2's arrival step (`deferred-work.md`).
  - low, patch (decided by the human, 2026-12-08: do what is safest for the grading guide's criterion 1, «avvik fra planen er forklart»): the content check now refuses any placeholder but `{nickname}` and `{month}` in an event's `sender.text`, and the PRD addendum «Event schema» Checked column didn't say so. The addendum's `sender` row now records the rule with a dated note and the reason.
  - low, reject: `decodeURIComponent` on a malformed `%E0` in `/mobil/[id]` throws (both hunters). It only happens on a hand-typed broken URL, and the fix adds a guard.
  - low, reject: no e2e test covers a month opening with messages, or a real event copy. Vitest covers acceptance criterion 4 and the copies.
  - low, reject: `NEW_COPY` is a month-28 row with `new` forced on and placed in January and February views. It is only test data, and the rendering it drives is right.
  - false: hard-coded type sizes in `Phone.module.css`. `Bank.module.css` does the same (lines 47, 66-67), so this follows the codebase.
  - false: the genitive rule should also catch «S», «´» and «`». FR-54 and the spec name exactly «s», «'» and «’». `sender.text` is a `Text` field, so `game_texts` covers it.
  - low, reject: `month_name()` repeats the hub's lower-casing. Moving it means refactoring shared code, and no caller differs today.
  - low, reject (pre-existing): `{month:+3}` or `{ nickname }` passes the check but `render` doesn't resolve it. Every text kind already has this gap, and the new `sender.text` check copies the gift's.
  - low, reject: a file named `messages` instead of a folder is skipped silently. This is the same pattern as the `room` item already in `deferred-work.md` (8.1).
  - false: the thread's back link always goes to `/mobil`. The mockup's `thread()` goes back to the inbox, and the spec's unknown-id row links to `/mobil`.
- PR review 2026-12-09 (`bmad-review` on PR #341: adversarial, edge-case hunter, verification gap). The human said "do what you recommend" for every finding, the frozen-block question included.
  - patch (frozen block kept, code changed): closing the recap after a reload announced «Ny melding fra X». The frozen block says a first load or a reload announces nothing. The page session now records `openedMonth`, the month this page saw open (an action or refetch that moves an active life to another month, or out of setup into month 1), and the hub announces only in that month. The recap test now asserts no announcement, and the month-60 test opens month 60 in the page first.
  - patch (CI red): the WebKit axe check in `continue.spec.ts` caught the toast mid-fade (2.03:1), because a resize below 1100 px restarts its entrance animation. `expectNoSeriousAxeFindings` now waits for running animations to finish (`waitForAnimations`, commit a1f50c1, pushed in parallel with this review).
  - patch: a completed life's month-60 rows stayed `new`, so the toast, the sticker count and the badge came back on every reload. The view now marks no row new once the life isn't active (both the adversarial and edge-case lenses found this).
  - patch: `Toast.test.tsx` built its regex in a template literal, so `\s*` became `s*`. It now uses `String.raw`.
  - patch: the unread rule was written twice (`Inbox.tsx` and `store.ts`). `isUnread` is now exported from the store and used by both.
  - patch: the thread's page title was only the sender's name. It is now «Mamma, januar» (WCAG 2.4.2), and the h1 stays the name.
  - patch: the `/mobil` focus key now holds the open month, so a newer view that opens another month on the phone counts as a screen change.
  - patch: sprint-status said `review` while the spec said `done`. It now says `done` on the story branch, per the group's rule.
  - reject: the genitive check also refuses a closing nested quote («sa ‘hei, {nickname}’»). The frozen matrix row «Genitive» says `{nickname}’` fails, and Norwegian text quotes with «», so a nested ‘…’ around the nickname is rare. The author can rephrase.
  - defer (UX): in 5.1 the only rows are event copies, so the toast and the arrival sentence show the copy of the event the player just answered. This follows the frozen block and the matrix (the copy is new in its month), so it stays. Whether a resolved event's copy should start the toast once 5.2 sends real messages is recorded in `deferred-work.md`.
  - defer: a stored row's key `m<month>-<index>` depends on `phone.messages` staying append-only. Recorded for 5.2 in `deferred-work.md`.
  - defer: a row shows only the month's name, so March in year 1 and year 3 look the same under «Tidligere». This matters once 5.2 fills the inbox, and is recorded in `deferred-work.md`.
  - reject: render the toast after the h1 so keyboard users meet it. EXPERIENCE «Toast» says it comes first in reading order and never takes focus, and the arrival sentence tells screen-reader users. The code follows the UX.
  - false: M-001 («Vi betaler mobilen din til du fyller 18.») and M-003 (interest every month) state rules not from Rule Set v1. FR-23 and the addendum's M5 say the parents pay the mobile until 18, and rule 2 makes interest monthly.
  - patch (claim): the PR description said the sentence is read «når måneden åpner». In an active month it comes when the hub shows after the event and result. The PR description is corrected when these fixes are pushed.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports && uv run python -m app.cli content check` -- expected: clean
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode uv run pytest` -- expected: all pass
- `cd frontend && npm run lint && npm run format:check && npm run stylelint && npm run typecheck && npm run tokens:check && npm run api:check && npm test` -- expected: all pass
- `SIGN_UP_LIMIT_PER_HOUR=1000 docker compose up -d --build --wait && cd frontend && npm run e2e` -- expected: all pass

## Implementation Notes

- The phone texts' keys are `inbox.new` («Nye i {month}», T-120) and `inbox.earlier` («Tidligere», T-121), in `v1` and `test-v1`; `{month}` is the open month's name in lower case, as the hub's heading writes it. The message's own `{month}` is its arrival month.
- `PhonePart` is `{new_heading, earlier_heading, rows}`; each row carries `key`, `kind`, `sender_name`, `sender_initial`, `sender_colour`, `text`, `month`, `month_label` («mar», beside the row) and `month_name` («mars», «I mars» in the thread). A stored message whose id the pinned library lacks raises `ContentIdMissing` (#123), as every other stored id does; the spec's skip rule is for event copies only.
- The content check also refuses a placeholder other than `{nickname}` and `{month}` in an event's `sender.text`, since the copy renders only those two and any other would raise in the view.
- The CI view fixtures were dumped from a fresh database (`lifemode_dump51`, migrated, seeded, dumped, dropped) instead of `clear-game-data` on the local one, so no local life was deleted; the diff adds only the `phone` part.
- The page-session record got `newPageSession(id)`; `openMessage`, `closeToast`, `unreadMessages` and `toastOf` live in `shared/api/store.ts`, and the chrome words in `shared/api/messages.ts`, because the shell (shared) needs the count words too.
- The pane's inbox is rendered by `Inbox inPane` (device frame, h2 title, h3 groups); `/mobil` uses the same component as a screen (h1, h2 groups) and has no pane beside it.
- The tab's name «Mobil, 2 nye» is an `aria-label`, and the badge draws its number from `data-count` with CSS. Hidden text gave «Mobil , 2 nye» in the browsers (a space before the absolutely placed span), and a visible «2» inside the link broke axe's `label-content-name-mismatch` (WCAG 2.5.3) once the name was a label.
- `openedMonth` in the page session (set by `acceptEnvelope`, never on the first envelope) is the month this page saw open; the hub's arrival sentence needs it, so a load, a reload or a recap or year end shown on load announces nothing (PR review 2026-12-09).
- A life that isn't active has no new rows: `build_phone` clears `new` once the status is `completed` or `ended`.
- The e2e specs that listed the tabs as «Hjem», «Penger» now list «Hjem», «Mobil», «Penger» (`continue`, `event`, `gift`, `penger`), and `continue.spec.ts` counts the phone sticker among the hub's links and gives Firefox the slow-test budget too.
