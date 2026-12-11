# Manual checks (AD-20)

Before each playtest, write the results of the checks no automated test covers here: the
NFR-1 devices, the NFR-2 keyboard and screen-reader runs (including 2.5.7 dragging, 2.5.8
target size and 3.3.7 redundant entry) and the NFR-10 throttled-network measurement.

The automated checks run in CI on every PR: `npm run e2e` against the compose stack in
Chromium, WebKit and Firefox at 320, 390, 900 and 1280 px, with axe at WCAG 2.2 AA.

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
