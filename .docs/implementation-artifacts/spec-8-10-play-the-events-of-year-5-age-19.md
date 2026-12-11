---
title: 'Story 8.10: Play the events of year 5 (age 19)'
type: 'feature'
created: '2026-12-11'
status: 'review'
context:
  - '{project-root}/.docs/implementation-artifacts/epic-8-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-8-9-play-the-events-of-year-4-age-18.md'
---

<intent-contract>

## Intent

**Problem:** Library v1 had 7 events that cover age 19, all general (E-001-E-010), below the minimum of 8, and the seeded runs had no unseen event left at year 5's last active month (`drawn events left ... 19: 0`). Nobody held Story 8.10 (#294's packages gave 8.5-8.8 to Pakke D and 8.9 to Pakke C). E1 in the Epic 5 retro: decide #249 and write the events for months 34-58.

**Approach:** Content only, in `content/library/v1/`, as Story 8.9: 12 regular events for in-game year 5 (E-360-E-371), one boomerang pair, and one content flag in `lists.yaml`. Every amount is an existing config figure. A backend test pins the story's acceptance criteria on its own ID range. The content lead (SE, decided in #249) approves the texts before the commit.

Cites: FR-17, FR-19, FR-46b, NFR-4, NFR-8; AD-7, AD-13, AD-16. No UX-DR (content shown by existing screens).

## Boundaries & Constraints

**Always:**
- Only the IDs reserved on #294 for 8.10: E-360-E-399 (T-882-T-899, M-280-M-299, A-180-A-199 and U-180-U-199 are reserved and unused).
- Every regular event has a free option; each item carries LK20 codes from `lists.yaml`; no typed amount, year or month name in game text; markers at most 16 characters.
- Every option amount equals a cited config figure (PRD addendum «Event schema», source row).
- A payment to a friend (Jonas, Ida) isn't card-payable, as lending to Jonas in E-006 isn't.

**Never:**
- No change to year 1-4 content (Stories 8.6-8.9), to `shared/content`, `test-v1` or `figures.yaml`.
- No crisis events: Story 7.7 isn't built, so the crisis events for years 4 and 5 move to 7.7 (note in `epics.md` under 7.7 and 8.10).
- No new invitation activities: v1 has 15 (FR-17 allows 12-20), and all 15 already cover age 19.

## Design Notes

**The events.** Flag-free and covering 19y0m-19y11m (9): E-360 «Escape room med gjengen» (`price_escape_room`), E-361 «Hodetelefonene sluttet å virke» (opener of `headphones_complaint`), E-363 «Fotballkamp med Jonas» (`price_football_match`, youth 16-25), E-364 «Amir har hatt en tung uke» (`price_cafe`), E-365 «Ny gaming-PC» (`price_gaming_pc`), E-366 «Språkreise med Emma» (`price_language_trip`), E-367 «Naboen skal flytte» (`pay_extra_help_day`), E-368 «Jakka er slitt» (`price_shopping_trip`), E-369 «Klubbkonsert med Ida» (`price_club_concert`). Others: E-362 «Svar på klagen» (follow-up, two free ways), E-370 «Skattemeldingen» (19y2m-19y4m, since the tax return comes in the spring), E-371 «Lønnsslippen» (`has_job`).

**The pair.** E-361's first option, «Klage til butikken der du kjøpte dem», is free and sets `headphones_complained`, so the seeded reference runs take it (they take the first option with no money) and meet E-362. The complaint is upheld: forbrukerkjøpsloven § 27 gives two years, five for a thing meant to last clearly longer, and the headphones were bought «i fjor». Delay 2-3 months, so the opener is drawable at 19 until month 57.

**Mechanisms.** everyday_spending (E-360, E-363-E-366, E-368, E-369), unexpected_expenses (E-361, E-362), saving_and_bsu (E-366), wages_and_hours (E-367, E-371), tax (E-367, E-370, E-371). Every mechanism already had an event from 18 (Story 8.9).

**Sources checked 2026-12-11.** Forbrukerkjøpsloven § 27 (regjeringen.no, Prop. 49 LS (2022-2023), ch. 9; Høyesterett HR-2007-01592-A), and Skatteetaten «Lønn for arbeid i hjemmet» (up to NOK 6,000 a year from one household is tax-free).

## Verification

- `cd backend && uv run python -m app.cli content check` -- `content check passed: 0 schema errors, 0 failed gates`; `events at age 19` 7 -> 16; regular events 55; boomerang pairs 10; `goal_reachability: 0`; `months_without_event: 0`; drawn events left at 19: 0 -> 4; reference runs unchanged (NOK 106,990 and 102,219), careless runs all below the goal.
- `cd backend && uv run pytest tests/test_year_5_content.py tests/test_year_4_content.py tests/test_content_check.py tests/test_content_loader.py tests/test_seed.py tests/test_messages.py tests/test_seeded_runs.py app/features/life/tests/test_seeds.py` -- 403 passed.
- A script played the 42 catalogue runs: in year 5 the runs meet 4 events each (one every third month), E-364, E-367, E-368 and E-371 most often; E-361 was met in two random runs, which picked an option without the complaint, so no E-362 arrived, as designed.

</intent-contract>
