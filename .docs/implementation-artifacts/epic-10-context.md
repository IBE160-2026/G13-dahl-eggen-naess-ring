# Epic 10 Context: Playtesten

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Let the group run the 3-day playtest with invited 18-20-year-old testers in a way that is measurable, fair and clean. The game keeps a small per-account record so the success metrics can be counted on the server. Records are exported by tester code, never by email. Testers play only a tuned, frozen content version. What CI can't measure (devices, keyboard, screen reader, speed) is checked by hand and written down. The examiner gets ready-made players in month 59 close to each ending, so every ending can be seen without playing a whole life. Afterwards everything is deleted, so no data outlives the project and nothing keeps costing money. Epic 1 already covers the tester-only sign-up, the playtest environment and the daily check.

## Stories

- Story 10.1: Record what testers do
- Story 10.2: Export the records by tester code
- Story 10.3: Freeze and tune the content before the playtest
- Story 10.4: Check devices, accessibility and speed by hand before the playtest
- Story 10.5: Log in as a test player close to each ending
- Story 10.6: Clean up after the playtest

## Requirements & Constraints

- **Records hold only what serves a metric:** time from sign-up to the first confirmed real choice; session lengths (gaps between confirmed actions within one in-game year, ignoring gaps above 10 minutes); play days as Europe/Oslo dates; highest month per playthrough; completed playthroughs with ending, goal and net savings at 20; playing again, counted apart from starting over; months with applied activities and months whose activities changed; month-plan time; invitations whose activity was applied.
- **Never stored in the game:** choices, game content, email or nickname. Quiz, written explanations and survey are collected outside the game by tester code.
- Records survive a new life (updated before the old playthrough is deleted) and are deleted with the account. `testers_left` counts deletions; a returning tester gets a new record joined to the same code.
- Records are off by default (examiner's local run) and on only in the playtest; test accounts (`users.is_test`) are never recorded or exported.
- **Playtest minimum, never waivable:** schema, open options, goal reachability, no hollow-win run reaching 50, at most one active month with no event, every offer message, a crisis event per rule 8 trigger, the basic activities. Only size and variety gates may be waived.
- **Responsiveness (mid-range phone, throttled 4G):** result after a choice, quiet month or activity change 9/10 within 1 s, all within 3 s; first visit usable within 3 s; after server sleep, loading message within 1 s and usable within 10 s; server month process + save p90 ≤ 300 ms.
- **Devices:** Safari/iPhone, Chrome/Android, a tablet, Chrome or Edge on a Windows laptop; plus a keyboard-only and a phone screen-reader run covering WCAG 2.5.7, 2.5.8 and 3.3.7.
- **Endings (for the month-59 users):** checked after month 60 in order: loss (a rule 8 trigger true at the end of month 59 is still true at the end of month 60), real win (goal reached and ending wellbeing at or above the threshold), hollow win (goal reached, wellbeing below), goal not reached. A trigger true at the end of month 59 makes month 60 a crisis month even in a cooldown; a trigger first true at month 60 is no loss.
- **Examiner test users:** made by a script that plays from month 1 with stored choices, never by writing state, so cause links, the ending summary and replay work for them. The README lists each user, its state and its password.
- Cleanup no later than the December delivery; nothing may keep costing money.

## Technical Decisions

- **One switch, `PLAYTEST_RECORDS`,** gates everything playtest-only (records hook, tester-code table and loader, sign-up guard, `testers_left`). Never gate it on `APP_ENV`.
- **Records hook:** `features/playtest` registers an on-action hook `records.on_action(session, user, before, after, action, now, kernel)`, run in the same transaction after the engine step; the record row is locked after the playthrough lock. Times come only from the pipeline's `now`; records are never rebuilt from `action_log`. Game facts (`ending`, `life_goal`, `applied_activity_count`, `invitation_applied`) come from facts and the kernel's results, never another slice's state section.
- **Deletion:** every deletion goes through `delete_account` and the on-account-deleted hook; `testers_left` rises only when the row was removed, the switch is on, the account isn't a test account, and the address is in `tester_codes`.
- **Tester codes** have no link to `users`; the code is resolved once at export through the normalized address. Ops commands run with `railway run` from a checkout of the deployed `playtest` commit, so output stays local.
- **Database fallback (Railway Postgres 17):** stop backend, add Postgres, restore a `pg_dump` of Supabase, match row counts of `users`, `playthroughs`, `action_log`, `playtest_records`, then change `DATABASE_URL`. No switch without a dump; record it as a deviation.
- **Content freeze:** `frozen: true` in the PR that opens the playtest, merged by the core checkpoint; then a failing gate fails CI, mechanics changes need a new version folder, only text edits are allowed, and `cli clear-game-data` runs once. Waived gates go in `waived_gates` (part of the fingerprint). Each template's placeholder-name set is a non-text field in the fingerprint. Tuning values are due 3 days before the freeze.
- **Month-59 seed users:** registered as `SeedScenario(name, seed, library_version, actions, rule, targets, ranges, nickname)` in the `year` slice, importing no other slice. They exist in both seed sets: CI users replay stored action JSON on `test-v1` with exact `targets`; examiner users use a pure `rule(view) → action | None` on the newest library with `ranges`. Targets and ranges are read by a pure `seed_facts(state, view)`. The CLI fills `request_id`, `playthrough_id`, `month` and `plan_version` from the current view, validates each request with `kernel.game_request_type` and runs it through the pipeline. Seeding runs only when `APP_ENV` is `local` or `ci`. Each scenario adds a `seed_scenario <name> owner=…` line to `backend/tests/kernel_order.txt`. Seed assertions live in `backend/tests/`.
- **View fixtures** for Vitest are dumped from the seed states by one backend CLI command into `frontend/src/shared/test/fixtures/`, with a staleness check; hand edits only remove fields.
- **E2E:** Playwright runs against the full compose stack from a freshly seeded database; each spec owns a named seeded user or copies a seeded life on `test-v1` (`copySeededLife`), and specs sharing a user run serially.
- Manual check results go in `frontend/e2e/manual-checks.md`; aggregated playtest results are committed afterwards.

## UX & Interaction Patterns

- The four ending screens (real win, hollow win, goal not reached, loss) are checked by Playwright and axe using the month-59 users. Axe tags `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa`; a serious or critical finding fails the run. Screens must not scroll horizontally at 320, 390, 900 and 1280 px.
- In month 59 and 60 the continue warning names the crisis risk (`month_59`, `month_60`); the hub CTA in month 60 is «Se hvordan det gikk».
- The manual check repeats the redirect rules: an ended session with its cookie lands on `/logg-inn` with no loop; a logged-in player opening `/`, `/logg-inn` or `/ny-bruker` lands on `/hjem`.

## Cross-Story Dependencies

- **Epic 1:** 1.8 gives `tester_codes`, its loader, `users.is_test` and the sign-up guard; 1.7 gives `delete_account` and the inactivity job; 1.9 gives the playtest environment and `daily-check.yml`; 1.4 gives the automated redirect tests that 10.4 repeats by hand.
- **10.1** is built; activity, plan and invitation fields are added by Stories 6.1, 6.2 and 5.2. **10.2** (built) exports 10.1's records; 10.6 deletes its exports and any fallback dump.
- **10.3** needs the content check from Epic 8 and tuning on the drafted events; the core checkpoint is the day before the playtest.
- **10.5** waits for every story that changes play (wages, open options, activities, crises) and builds on Story 2.9's two seed sets, `SeedScenario` and the fixture dump.
- **10.4** runs against the deployed playtest environment after the freeze and checks that every NFR-7 refusal and non-refusal case has an automated test.
- **10.6** comes last: deletes tester codes, records, playtest accounts, the Railway, Vercel and Supabase projects (cancelling the Railway plan), the email-to-code list, local exports, any dump and the form answers; disables `daily-check.yml`, revokes its secrets, and records the deletion date in the repo.
