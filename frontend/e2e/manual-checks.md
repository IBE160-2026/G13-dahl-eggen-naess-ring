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
