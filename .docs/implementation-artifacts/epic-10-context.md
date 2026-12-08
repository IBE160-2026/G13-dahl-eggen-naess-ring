# Epic 10 Context: Playtesten

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Make the 3-day playtest with 10-20 invited 18-20-year-old testers measurable, fair and clean. The game keeps a small per-account record so the success metrics can be counted on the server. The records are exported by tester code, never by email. Testers only play a tuned, frozen content version. Device, accessibility and speed checks are done by hand and written down. The examiner gets ready-made players near each ending. Everything is deleted afterwards, so no data outlives the project and nothing keeps costing money. Epic 1 already covers the tester-only sign-up, the playtest environment and the daily check.

## Stories

- Story 10.1: Record what testers do
- Story 10.2: Export the records by tester code
- Story 10.3: Freeze and tune the content before the playtest
- Story 10.4: Check devices, accessibility and speed by hand before the playtest
- Story 10.5: Log in as a test player close to each ending
- Story 10.6: Clean up after the playtest

## Requirements & Constraints

- **Records hold only what serves a metric:**
  - time from account creation to the first confirmed real choice (server time)
  - session lengths: gaps between confirmed actions within one in-game year, ignoring gaps above 10 minutes (a constant in the slice)
  - play days as Europe/Oslo dates
  - the highest month per playthrough
  - completed playthroughs with ending, goal and net savings at 20
  - playing again after an ending, counted apart from starting over before 20
  - months with applied activities, and months whose activities differ from the month before
  - month-plan time (first change to continue)
  - invitations whose activity was applied
- **Never stored:** choices, game content, email or nickname in records or export. The quiz, written explanations and survey are collected outside the game by tester code.
- **Records survive a new life:** they are updated before the old playthrough is deleted. They are deleted with the account.
- **`testers_left`** counts deletions with no link to anyone. A returning tester stays in it once per deletion, and the export shows them as the same code with a new record.
- **Off by default:** the feature is off in the examiner's local run and on only in the playtest. A test covers both states. Test accounts (`users.is_test`) are never recorded or exported.
- **Playtest minimum (always fails the content check, never waivable):** every item passes its schema, open options agree, the reference run reaches goals 1 and 2, no hollow-win run reaches 50, at most one active month with no event, every offer message exists, each rule 8 trigger has a crisis event, and the basic activities exist. Only the size and variety gates may be waived.
- **Responsiveness targets (mid-range phone, throttled 4G, playtest env):**
  - result after a choice, a quiet month, or placing/removing an activity: 9 of 10 within 1 s, all within 3 s
  - first visit usable within 3 s
  - after the server slept: loading message within 1 s, usable within 10 s
  - server time for processing and saving a month: p90 at most 300 ms
- **Devices:** Safari on iPhone, Chrome on Android, a tablet, and Chrome or Edge on a Windows laptop. Also a keyboard-only run and a phone screen-reader run covering WCAG 2.5.7, 2.5.8 and 3.3.7.
- **Cleanup deadline:** no later than the December delivery. Nothing may keep costing money after the analysis.
- **If the core isn't playable by 8 Dec:** the playtest still runs. SM-3, SM-5 and SM-8 are reported as not measured.

## Technical Decisions

- **One switch:** `PLAYTEST_RECORDS` gates everything playtest-only: the records hook, the tester-code table and loader, the sign-up guard and `testers_left`. Never gate on `APP_ENV`.
- **Records hook:**
  - `features/playtest` registers one on-action hook, `records.on_action(session, user, before, after, action, now, kernel)`. The pipeline calls it in the same transaction after the engine step.
  - Times come only from the pipeline's `now`. Records are never rebuilt from `action_log`.
  - Records live in their own `playtest_records` table, keyed by account.
  - Game facts (`ending`, `life_goal`, `applied_activity_count`, `invitation_applied`) are read from `facts.py` and the kernel's results, never from another slice's state section.
  - The record row is locked through the extra-locks hook after the playthrough lock.
- **Account deletion:**
  - Every deletion goes through `delete_account`, which runs the on-account-deleted hook `hook(session, DeletedUser(user_id, normalized_email, is_test, playtest_records))`.
  - The playtest hook deletes the record.
  - It adds 1 to `testers_left` (in `playtest_counters`, row created by migration) only when the row was removed, the switch is on, the account isn't `is_test`, and the address is in `tester_codes`.
- **Tester codes:**
  - `tester_codes` (normalized address to code) has no link to `users`.
  - The code is resolved once, at export, by joining the normalized address.
  - Nothing else stores or matches codes, apart from the deletion check.
  - The export skips accounts with no code and test accounts.
- **Ops commands:** run with `railway run` from a team member's machine, from a checkout of the commit deployed on the `playtest` branch, so their output stays local.
- **Database fallback (Railway Postgres 17, EU West), in this order:**
  1. Stop the backend.
  2. Add the Postgres service to `.railway/railway.ts` and apply it with a plan that deletes nothing.
  3. Take a `pg_dump` of Supabase and restore it into Railway Postgres.
  4. Check that the row counts of `users`, `playthroughs`, `action_log` and `playtest_records` match.
  5. Change `DATABASE_URL` and start the backend.

  There is no switch without a dump: a paused Supabase project is restored from its dashboard first. The runbook is written into the repo before the playtest. The switch is recorded as a deviation from the course requirement, and the dump is playtest data.
- **Content freeze:**
  - The PR that opens the playtest sets `frozen: true` and merges by the core checkpoint.
  - From then on, a failing gate fails CI, mechanics changes need a new version folder, and only text-only edits are allowed.
  - `cli clear-game-data` runs once to clear playthroughs and the action log, keeping accounts, records and codes.
  - Waived gates go in the manifest's `waived_gates`. They are part of the fingerprint and named in the PR and the playtest report.
  - Each template's set of placeholder names counts as a non-text field in the fingerprint.
  - Tuning values (OQ-8) are due 3 days before the freeze.
- **Month-59 seed users:**
  - They are seed scenarios (`SeedScenario`) made by scripted play from month 1 through the pipeline, never by writing state. They exist in both seed sets (CI: stored actions on `test-v1` with exact targets; examiner: rule-based on the newest library with ranges).
  - Requests are validated by `kernel.game_request_type`, and the seeds import no other slice.
  - Seeding is gated by `APP_ENV` (`local`/`ci` only), never by `PLAYTEST_RECORDS`.
  - Add a `seed_scenario` line to `backend/tests/kernel_order.txt`.
  - View fixtures are dumped from the seed states and have a staleness check.
- **Manual check results** go in `frontend/e2e/manual-checks.md`. The aggregated playtest results are committed to the repo afterwards.

## UX & Interaction Patterns

- The four ending screens (real win, hollow win, goal not reached, loss) are checked by Playwright and axe using the month-59 users and their dumped views.
- Axe tags: `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa`. A serious or critical finding fails the run.
- The manual check also repeats the redirect rules by hand:
  - an ended session that still has its cookie lands on `/logg-inn` with no loop
  - a logged-in player opening `/`, `/logg-inn` or `/ny-bruker` lands on `/hjem`

## Cross-Story Dependencies

- **Epic 1:**
  - Story 1.8 provides `tester_codes`, its loader, `users.is_test` and the sign-up guard.
  - Story 1.7 provides `delete_account` and the inactivity job.
  - Story 1.9 provides the playtest environment and `daily-check.yml`.
  - Story 1.4 provides the automated redirect tests that 10.4 repeats by hand.
- **10.2** depends on 10.1's records. 10.6 deletes 10.2's exports and any fallback dump.
- **10.3** needs Epic 8's library (Story 8.11's content check) and tuning on the drafted events (#48). The core checkpoint is the day before the 8 Dec playtest.
- **10.5** waits for every story that changes play (wages, open options, activities, crises). It builds on Story 2.9's seed sets and fixture dump.
- **10.4** runs against the deployed playtest environment after the freeze, and checks that every NFR-7 refusal (and each of its five non-refusal cases) has an automated test.
- **10.6** comes last. It deletes:
  - the tester codes, the records and the playtest accounts
  - the Railway and Vercel projects (and cancels the Railway plan)
  - the Supabase project
  - the email-to-code list, every local export and any dump
  - the form answers

  It also disables `daily-check.yml`, revokes its secrets, and records the deletion date in the repo.
