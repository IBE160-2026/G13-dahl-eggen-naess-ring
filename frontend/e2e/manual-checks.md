# Manual checks (AD-20)

Before each playtest, write the results of the checks no automated test covers here: the
NFR-1 devices, the NFR-2 keyboard and screen-reader runs (including 2.5.7 dragging, 2.5.8
target size and 3.3.7 redundant entry) and the NFR-10 throttled-network measurement.

The automated checks run in CI on every PR: `npm run e2e` against the compose stack in
Chromium, WebKit and Firefox at 320, 390, 900 and 1280 px, with axe at WCAG 2.2 AA.

**An empty row means «not run».** On 2026-12-15 the team dropped the remaining hand checks,
because there was no time before the delivery (#484, Story 10.4 in `epics.md`). Only the rows
with a result below have been checked by a person or an agent. The form is kept for a later
playtest.

## Story 1.2: first screen

No manual run yet. The first round is due before the playtest (planned from about 8 Dec 2026).

| Check                                                                              | Device / tool | Result | Date | By  |
| ---------------------------------------------------------------------------------- | ------------- | ------ | ---- | --- |
| NFR-1: `/` on a phone (iOS Safari, Android Chrome)                                 |               |        |      |     |
| NFR-2: keyboard only on `/` and `/finnes-ikke` (focus ring visible, order logical) |               |        |      |     |
| NFR-2: screen reader (VoiceOver or NVDA) reads title, heading, lead and both links |               |        |      |     |
| NFR-2: 200 % zoom and 320 px reflow, no horizontal scroll                          |               |        |      |     |
| NFR-10: `/` on a throttled «Fast 3G» profile                                       |               |        |      |     |

## Story 1.8: sign-up closed to uninvited addresses

Compose keeps `PLAYTEST_RECORDS` off by default, so Playwright can't reach this state. Run
it by hand against a backend with the switch on and a tester list loaded. Locally, from the
repo root, with a `../codes.csv` of `email,code` rows. Use made-up addresses, never the real
tester list, and keep the file outside the repo, so it can't be committed (NFR-3):

1. Start the stack with the switch on (it is read from the shell, like
   `SIGN_UP_LIMIT_PER_HOUR`):
   - Git Bash: `PLAYTEST_RECORDS=true docker compose up -d --build --wait`
   - PowerShell: `$env:PLAYTEST_RECORDS = "true"; docker compose up -d --build --wait`
2. Load the list:
   - Git Bash: `docker compose exec -T backend python -m app.cli playtest load-codes - < ../codes.csv`
   - PowerShell: `Get-Content ../codes.csv | docker compose exec -T backend python -m app.cli playtest load-codes -`
3. Afterwards, empty the list (both shells:
   `echo email,code | docker compose exec -T backend python -m app.cli playtest load-codes -`),
   delete `../codes.csv`, and start the stack again without the variable (PowerShell:
   `Remove-Item Env:PLAYTEST_RECORDS`) to open sign-up again.

| Check                                                                                                                                                                                | Device / tool                                           | Result | Date       | By                          |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------- | ------ | ---------- | --------------------------- |
| FR-50: an unlisted address on `/ny-bruker` shows «Påmeldingen er bare for inviterte testere. …» on the email field, focus there, no links, and no user is made (`/hjem` not reached) | Chromium (Playwright 1.65.1), Windows 11, compose stack | OK     | 2026-12-03 | Sara-se-dev (run by Claude) |
| FR-50: an unlisted address that already has a user shows the same sign-up-closed text, never the email-in-use text or its links                                                      | Chromium (Playwright 1.65.1), Windows 11, compose stack | OK     | 2026-12-03 | Sara-se-dev (run by Claude) |
| FR-50: a listed address on `/ny-bruker` reaches `/hjem`                                                                                                                              | Chromium (Playwright 1.65.1), Windows 11, compose stack | OK     | 2026-12-03 | Sara-se-dev (run by Claude) |

## Story 3.1: the bank, the transfer and the interest chip

`penger.spec.ts` covers a transfer, a refusal at the field, the event gate and the interest
chip with its sheet. These checks need a person. No manual run yet.

| Check                                                                                                                                       | Device / tool | Result | Date | By  |
| ------------------------------------------------------------------------------------------------------------------------------------------- | ------------- | ------ | ---- | --- |
| NFR-1: `/penger` on a phone (iOS Safari, Android Chrome): the numeric keyboard opens for «Beløp å flytte», and «kr» stays inside the field  |               |        |      |     |
| NFR-2: keyboard only on `/penger`: the toggles, the field, «Flytt» (Enter in the field sends), and focus kept in the field after a transfer |               |        |      |     |
| NFR-2: screen reader: the hint is read with the field, a refusal is read after it, and the newest transaction is announced after a transfer |               |        |      |     |
| NFR-2: screen reader on Hjem: the interest chip is a button, and the sheet reads the four lines in order                                    |               |        |      |     |
| NFR-2: screen reader (#323): every sheet reads its body text after its title when it opens                                                  |               |        |      |     |
| NFR-2: 320 px at 200 % zoom: the toggles wrap without cutting text, and nothing hides behind the tab bar                                    |               |        |      |     |

## Story 3.2: the BSU

`penger.spec.ts` covers a deposit, a deposit cut to the year's cap, the withdrawal's
confirm sheet and the closed BSU, with axe at every width. These checks need a person. First manual run 2026-12-09
on the `story/3.2-bsu` stack (`374ec97`).

| Check                                                                                                                                                                                    | Device / tool             | Result                                                                                                                                                                          | Date       | By           |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------- | ------------ |
| NFR-2: keyboard only on `/penger`: «Til BSU», the deposit, «Ta ut hele BSU-en», Esc and «Avbryt» close the sheet and return focus to the button                                          | macOS, keyboard           | Pass at normal width; at 320 px / 200 % see the zoom row                                                                                                                        | 2026-12-09 | Sara H Naess |
| NFR-2: screen reader: the cap left is read with the field, a cut deposit's note is announced, and after the withdrawal focus is on «Kontoene dine» and «BSU-en er tatt ut: X kr» is read | macOS, VoiceOver          | Partly: the sheets' body text (figures, intro) is not read when a sheet opens, only the heading and the buttons. `Sheet` has `aria-labelledby` but no `aria-describedby` (#323) | 2026-12-09 | Sara H Naess |
| NFR-2: 320 px at 200 % zoom: «Til BSU» takes its own row in the segmented control without cutting text, and the sheet's two figures and buttons fit                                      | macOS, 320 px, 200 % zoom | Pass for layout; with the keyboard the focus ring is drawn away from the focused button (#324)                                                                                  | 2026-12-09 | Sara H Naess |
| Year end with a BSU: the expected deduction line under the money chips reads «Forventet BSU-fradrag: …» with the reason                                                                  | macOS                     | Pass: «Forventet BSU-fradrag: 0 kr. Du har ingen skatt å redusere, …»                                                                                                           | 2026-12-09 | Sara H Naess |

## Story 7.5: the crisis check before continuing

No Playwright spec: the compose stack has no seeded users, and no path the specs play
through the API reaches a rule 8 trigger in reasonable time (every money action stops at
0 kr, so below zero needs months of charges with no wage; the card paths keep a steady
wage). Story 7.7 adds the seeded user «in debt with a crisis due», which an e2e spec can use.
Vitest covers the band, the sheet and the focus move; the backend covers the cadence on the
real kernel (`backend/tests/test_crisis_check.py`). By hand, on a local stack with the test
players: `ci-siste@lifemode.test` is in month 60 with the current account below 0 at the
end of month 59 too, so the bank and Hjem show «Spillet slutter med gjeld hvis du fortsetter
nå», and «Se hvordan det gikk» opens the confirm sheet. (2026-12-11, D5 in the Epic 4
retro: `siste-maned` now plays carefully and ends above 0, so it shows no crisis.)

| Check                                                                                | Device / tool | Result | Date | By  |
| ------------------------------------------------------------------------------------ | ------------- | ------ | ---- | --- |
| `/penger`: the band on top, its words read once, the dot and colour only repeat them |               |        |      |     |
| `/hjem`: the band above the CTA; the CTA opens the sheet, «Til banken» first         |               |        |      |     |
| Sheet: Esc and × close it with focus back on the CTA; «Til banken» opens `/penger`   |               |        |      |     |
| «Fortsett likevel» goes on to the ending; offline it is locked, described by the bar |               |        |      |     |
| NFR-2: screen reader reads the sheet's title and the sentence when it opens          |               |        |      |     |

## Story 10.4: devices, accessibility and speed before the playtest

**Not run before the delivery (2026-12-15, #484).** What follows is how to run it later.

Part 2 of Story 10.4. Run these by hand against the playtest environment after the content
freeze (Story 10.3) and before the testers get their invitations. Fill in one row per run:

- **Result:** «Pass», «Fail: …» with an issue number, or «Partly: …» with what failed.
- **Device / tool:** the model, the OS version and the browser version, plus the screen
  reader or network profile where the row asks for one.
- **Date:** `YYYY-MM-DD`. **By:** your name, and «run by Claude» if an agent ran it.

Which NFR-7 refusal has which automated test is in [`nfr-7-coverage.md`](nfr-7-coverage.md)
(part 1 of the story), so this form is only what a person has to do. The IDs on each row are
the requirements it checks: NFR-1, NFR-2 (with the WCAG criterion), NFR-9, NFR-10, FR-5 (the
redirects), UX-DR41 (focus), UX-DR42 (the live region) and UX-DR43 (tap or select, targets,
no dragging).

**When a row fails.** Open an issue and write its number in «Result». The team decides at the
core checkpoint, the day before the playtest, whether a failure holds back the invitations: a
blocker on the main flow, a keyboard or screen-reader dead end, or an NFR-10 time above 3 s
does, unless it is fixed and the row is run again first.

**How the results land.** Fill the form in on a branch from `main` and merge it in a PR titled
`Story 10.4: resultatene fra de manuelle sjekkene`. That PR sets Story 10.4 `done` in
`sprint-status.yaml` once every row has a result; the aggregated playtest results (section G)
come in their own PR after the analysis.

**Before you start**

1. Fetch first, then write the commit deployed on `playtest` in the table below:
   `git fetch origin playtest && git rev-parse origin/playtest`. Check that Vercel's
   production deployment shows the same commit. The team doesn't deploy while these checks
   run (runbook, «Deploy i testperioden»), so every row measures the same build.
2. Use the team's own addresses, which are on the code list (runbook step 7): one per device
   in section A, and one more for sections E and F. **Never use or delete the daily check's
   test account** (`DAILY_CHECK_EMAIL`): the daily GitHub Action logs in with it. Sign up
   through the app, then mark each user as a test account straight away, so the playtest
   records never count it (FR-50):
   `railway run --service backend uv run python -m app.cli playtest mark-test <e-post>`.
   Delete these users with «Slett bruker» when the checks are done.
3. Never write a password, a reset link or a tester's address in this file. Write `********`
   if a step shows one.

| Build measured                                         | Commit | Date | By  |
| ------------------------------------------------------ | ------ | ---- | --- |
| `origin/playtest`, and the same on Vercel's deployment |        |      |     |

### A. Devices (NFR-1)

The main flow: create a user on `/ny-bruker` (with the email check and the player
information), choose a life goal, pick an avatar, choose the pengegave, make an event choice,
continue, get a quiet month, place and remove an activity on `/plan`, open `/penger`,
`/jobb`, `/mobil` and `/aaret`, and then play on to month 60, «Se hvordan det gikk» and the
ending screen, and start a new life from it.

A whole life takes about an hour, and the playtest has no month-59 test players (seeding runs
only locally and in CI). So on each device: create the user and play the first three months
there, play on to month 58 from any device (the game lives on the server, Story 2.8), and play
months 59 and 60 and the ending on the device again. On every device, check that nothing
scrolls sideways (portrait and landscape), that the text is readable without zooming, that
nothing needs hover, and that amount fields open the number keyboard.

| Check                                                                                                                                       | Device / tool | Result | Date | By  |
| ------------------------------------------------------------------------------------------------------------------------------------------- | ------------- | ------ | ---- | --- |
| NFR-1: Safari on an iPhone, the main flow from creating a user to the ending                                                                |               |        |      |     |
| NFR-1: Chrome on an Android phone, the main flow from creating a user to the ending                                                         |               |        |      |     |
| NFR-1: a tablet (iPad or Android), portrait and landscape, the main flow to the ending                                                      |               |        |      |     |
| NFR-1: Chrome or Edge on a Windows laptop, the main flow from creating a user to the end                                                    |               |        |      |     |
| NFR-1: at 320 CSS px wide (DevTools device toolbar, 320 × 640), every screen of the main flow has no sideways scroll and no text cut off    |               |        |      |     |
| NFR-2 (WCAG 1.4.4, 1.4.10): browser zoom at 200 % on the laptop, every screen of the main flow reflows into one column with nothing cut off |               |        |      |     |

### B. Keyboard only (NFR-2)

On the Windows laptop or a Mac, with the mouse and touchpad left alone: Tab, Shift+Tab,
Enter, Space, the arrow keys and Esc.

| Check                                                                                                                                                                                                                                            | Device / tool | Result | Date | By  |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------- | ------ | ---- | --- |
| NFR-2: the main flow from `/ny-bruker` to the ending with the keyboard alone; focus is visible on every control and moves in a logical order                                                                                                     |               |        |      |     |
| NFR-2, UX-DR41: focus moves as EXPERIENCE's table says: a new screen to its `h1`, a placed activity to the filled evening, a removed one to that evening's «Legg til», a closed sheet back to its opener                                         |               |        |      |     |
| NFR-2 (WCAG 2.4.11), UX-DR41: at 320 × 640 (DevTools device toolbar), tabbing through every screen, the focused control is never hidden behind the fixed CTA or the tab bar                                                                      |               |        |      |     |
| NFR-2 (WCAG 2.5.7 dragging), UX-DR43: on `/plan`, place, change and remove an activity with Enter or Space only; nothing needs dragging, and on a phone the same works by tapping alone                                                          |               |        |      |     |
| NFR-2 (WCAG 2.5.8 target size), UX-DR43: at 320 px, inspect the tab bar, the round back button, the option cards, «Legg til», the stepper, Året's month arrows and a sheet's ×: at least 24 × 24 px, 44 × 44 for options, round buttons and tabs |               |        |      |     |
| NFR-2 (WCAG 3.3.7 redundant entry): on `/ny-bruker` the email is typed once; «Sjekk at e-posten er riktig» shows it back, and «Endre e-post» goes back with what was typed kept                                                                  |               |        |      |     |
| NFR-2 (WCAG 3.3.8 accessible login): a password manager fills the login form, and pasting works in every email and password field                                                                                                                |               |        |      |     |

### C. Screen reader on a phone (NFR-2)

VoiceOver on an iPhone (Safari) or TalkBack on an Android phone (Chrome): swipe to move,
double-tap to act. Write which screen reader and version in «Device / tool».

| Check                                                                                                                                                                   | Device / tool | Result | Date | By  |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------- | ------ | ---- | --- |
| NFR-2: the main flow from `/ny-bruker` to the ending with the screen reader alone; each screen's title («… · LifeMode») and `h1` are read                               |               |        |      |     |
| NFR-2: the room's text, the stickers, the moped (once owned), the echo badges and the wellbeing parts with their status words are read; nothing is said by colour alone |               |        |      |     |
| NFR-2, UX-DR42: «lagret», the offline bar, the card warning, a placed or removed activity and new messages are read out, without cutting off what is being read         |               |        |      |     |
| NFR-2 (WCAG 2.5.7), UX-DR43: each evening on `/plan` is read as empty or with its activity, and the plan works with double-taps alone                                   |               |        |      |     |
| NFR-2: a locked control is read with its reason, and a sheet reads its title and its body text when it opens (#323)                                                     |               |        |      |     |
| NFR-2 (WCAG 3.3.7): the email check on `/ny-bruker` reads the address back, and a refused field reads its message                                                       |               |        |      |     |

### D. Sessions and redirects (FR-5, Story 1.4, by hand)

`login.spec.ts` checks these on the compose stack; here they are repeated in the playtest
environment. To end a session and keep its cookie: log in with the same user in two browsers,
and in one of them choose «Logg ut på alle enheter» in `/meny`. Use the other for the first
row.

| Check                                                                                                          | Device / tool | Result | Date | By  |
| -------------------------------------------------------------------------------------------------------------- | ------------- | ------ | ---- | --- |
| FR-5: an ended session, with its cookie still in the browser, opening `/hjem` ends on `/logg-inn` with no loop |               |        |      |     |
| FR-5: logged in, opening `/` ends on `/hjem`                                                                   |               |        |      |     |
| FR-5: logged in, opening `/logg-inn` ends on `/hjem`                                                           |               |        |      |     |
| FR-5: logged in, opening `/ny-bruker` ends on `/hjem`                                                          |               |        |      |     |

For «no loop», watch the address bar for a few seconds, and in DevTools → Network (with
«Preserve log» on) check that `/logg-inn` loads once.

### E. Speed on a throttled phone (NFR-10)

**The phone and the network.** Use a mid-range Android phone (write the model and year) with
Chrome, connected by USB to a laptop. Open `chrome://inspect` on the laptop, choose «inspect»
on the game's tab, and in DevTools → Network set the throttling to «Slow 4G» (write the
profile you used). Leave CPU throttling off: the phone is the real device. If no Android phone
is at hand, use Chrome on the laptop with the device toolbar, «Slow 4G» and CPU «4x slowdown»,
and write «laptop, emulated» in «Device / tool». That is a fallback, not the NFR's setup, so
its best result is «Partly: emulated», and the row is run again on a phone before the
playtest if one can be found.

**What a time is.** For a choice, a quiet month and an activity, the time is from the tap to
the result on screen. Read it in DevTools → Network as the «Time» of the
`POST /api/game/actions` the tap sent, which is most of it. For the first three samples of
each kind, also record them in DevTools → Performance and check that the result is painted
within 100 ms of the response; if it isn't, read every sample from Performance (from the
click to the frame with the result).

**First visit.** In a new incognito tab with «Disable cache» on, use Performance → «Record and
reload» on the game's address (`/`, the first screen a new tester opens). Usable means the
first screen is painted (LCP) and its links answer. Take three samples.

**After the server was asleep.** Railway's Serverless is off, so the backend doesn't sleep in
the playtest (AD-14). To see the wake-up anyway: a team member with Railway access restarts
`backend` (Railway → backend → Deployments → Restart) before the invitations go out, never
while testers play, and opens `/hjem` right away. Check that «Laster …» shows within 1 s and
the screen is usable within 10 s.

| Measurement (10 samples unless the row says otherwise)                | Times (ms) | 9 of 10 ≤ 1 s | All ≤ 3 s | Device / tool | Result | Date | By  |
| --------------------------------------------------------------------- | ---------- | ------------- | --------- | ------------- | ------ | ---- | --- |
| NFR-10: the result after an event choice                              |            |               |           |               |        |      |     |
| NFR-10: the summary after a quiet month (continue with no event)      |            |               |           |               |        |      |     |
| NFR-10: the plan after placing an activity                            |            |               |           |               |        |      |     |
| NFR-10: the plan after removing an activity                           |            |               |           |               |        |      |     |
| NFR-10: the first visit is usable within 3 s (3 samples)              |            | —             | —         |               |        |      |     |
| NFR-10: after a restart, «Laster …» within 1 s and usable within 10 s |            | —             | —         |               |        |      |     |

### F. Server time per month (NFR-9)

The backend writes one access line per request, with `duration_ms`, the server time of the
request (`backend/app/shared/api/middleware.py`). A month is a `continue`, the
`POST /api/game/actions` that moves to the next month. That request's access line also
carries `action`, the action's type (`"continue"`), and `replayed`, which is `true` when a
retry of the same request was answered from the action log without running the month again
(#485). Neither field says whose request it was, and no access line carries a player's
email, nickname or `user_id`. So the months can be picked out of any window of the log, with
other players' traffic in it:

1. Make sure there are months in the log. Before the testers start, play the test user from
   section E for at least 20 months; others may play at the same time. Once the playtest
   runs, the testers' own months count, and any window will do. Write down the window (UTC)
   you read.
2. Read the lines from a checkout of the deployed commit, with `--since` reaching back past
   the start of the window (for example `2h` for a window that started under two hours ago):
   `railway logs --service backend --since 2h --json > ~/playtest-data/access.jsonl`
   (outside the repo; the file has no email or password, but it also holds the backend's
   other lines, some with a `user_id`, so it stays out of git).
3. Keep the lines whose `logger` is `app.access`, `action` is `continue`, `status` is `200`
   and `replayed` is `false`, and whose `ts` is in your window. A refused `continue` (status
   409 or 422) has no `replayed`, and a replay is not a month, so neither counts. Lines
   written before #485 was deployed have no `action` and are left out.
4. Count them: at least 20 are needed. With fewer, widen `--since` or play more months,
   and read the log again before taking the p90.
5. Sort their `duration_ms` and take the nearest-rank p90: with n samples, the
   ceil(0.9 × n)-th smallest (with 20 samples, the 18th). Write the slowest one in «Max».

The CI gate (`backend/tests/test_month_p90.py`) is only the regression bound; this row is the
measurement NFR-9 asks for.

| Measurement                                                       | Window (UTC) | Samples | p90 (ms) | Max (ms) | Device / tool | Result | Date | By  |
| ----------------------------------------------------------------- | ------------ | ------- | -------- | -------- | ------------- | ------ | ---- | --- |
| NFR-9: server time per month process and save, p90 at most 300 ms |              |         |          |          |               |        |      |     |

### G. After the playtest

The aggregated playtest results (the success metrics from the export, by tester code only)
are committed to `.docs/planning-artifacts/playtest/` once the analysis is done (NFR-9). No
row here holds a tester's data.

| Check                                                                              | File | Result | Date | By  |
| ---------------------------------------------------------------------------------- | ---- | ------ | ---- | --- |
| NFR-9: the aggregated playtest results are in `.docs/planning-artifacts/playtest/` |      |        |      |     |
