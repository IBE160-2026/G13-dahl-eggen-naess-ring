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

**Approach:** Content only, in `content/library/v1/`, as Story 8.9: 12 regular events for in-game year 5 (E-360-E-371), one boomerang pair, one content flag in `lists.yaml`, and, since Story 7.7 merged during review, three crisis events for ages 18-19 (E-372-E-374). Every amount is an existing config figure. A backend test pins the story's acceptance criteria on its own ID range. The content lead (SE, decided in #249) approves the texts before the commit.

Cites: FR-17, FR-19, FR-46b, NFR-4, NFR-8; AD-7, AD-13, AD-16. No UX-DR (content shown by existing screens).

## Boundaries & Constraints

**Always:**
- Only the IDs reserved on #294 for 8.10: E-360-E-399 (T-882-T-899, M-280-M-299, A-180-A-199 and U-180-U-199 are reserved and unused).
- Every regular event has a free option; each item carries LK20 codes from `lists.yaml`; no typed amount, year or month name in game text; markers at most 16 characters.
- Every option amount equals a cited config figure (PRD addendum «Event schema», source row).
- A payment to a friend (Jonas, Ida) isn't card-payable, as lending to Jonas in E-006 isn't.

**Never:**
- No change to year 1-4 content (Stories 8.6-8.9), to `shared/content`, `test-v1` or `figures.yaml`.
- No crisis events before 18 and no car events: #457 (sarahnaess) asks for both in 8.10, but the content lead hasn't settled who writes them.
- No new invitation activities: v1 has 15 (FR-17 allows 12-20), and all 15 already cover age 19.

## Design Notes

**The events.** Flag-free and covering 19y0m-19y11m (9): E-360 «Escape room med gjengen» (`price_escape_room`), E-361 «Hodetelefonene sluttet å virke» (opener of `headphones_complaint`), E-363 «Fotballkamp med Jonas» (`price_football_match`, youth 16-25), E-364 «Amir har hatt en tung uke» (`price_cafe`), E-365 «Ny gaming-PC» (`price_gaming_pc`), E-366 «Språkreise med Emma» (`price_language_trip`), E-367 «Naboen skal flytte» (`pay_extra_help_day`), E-368 «Jakka er slitt» (`price_shopping_trip`), E-369 «Klubbkonsert med Ida» (`price_club_concert`). Others: E-362 «Svar på klagen» (follow-up, two free ways), E-370 «Skattemeldingen» (19y2m-19y4m, since the tax return comes in the spring), E-371 «Lønnsslippen» (`has_job`).

**The pair.** E-361's first option, «Klage til butikken der du kjøpte dem», is free and sets `headphones_complained`, so the seeded reference runs take it (they take the first option with no money) and meet E-362. The complaint is upheld: forbrukerkjøpsloven § 27 gives two years, five for a thing meant to last clearly longer, and the headphones were bought «i fjor». Delay 2-3 months, so the opener is drawable at 19 until month 57.

**Mechanisms.** everyday_spending (E-360, E-363-E-366, E-368, E-369), unexpected_expenses (E-361, E-362), saving_and_bsu (E-366), wages_and_hours (E-367, E-371), tax (E-367, E-370, E-371). Every mechanism already had an event from 18 (Story 8.9).

**Crisis events (added after /code-review).** E-372 «Kontoen er under null» (`below_zero`), E-373 «Kortregningen er ikke betalt» (`missed_minimum`), E-374 «Gjelden vokser» (`debt`), all 18y0m-19y11m, beside 7.7's starters E-130-E-132: the crisis proposer picks the one seen longest ago, so a second crisis reads differently. The engine options' texts are the starters' word for word, so an action keeps its name.

**Sources checked 2026-12-11.** Forbrukerkjøpsloven § 27 (regjeringen.no, Prop. 49 LS (2022-2023), ch. 9; Høyesterett HR-2007-01592-A), and Skatteetaten «Lønn for arbeid i hjemmet» (up to NOK 6,000 a year from one household is tax-free).

## Verification

- `cd backend && uv run python -m app.cli content check` -- `content check passed: 0 schema errors, 0 failed gates`; `events at age 19` 7 -> 16; regular events 54 -> 66 and boomerang pairs 11 -> 12 (with Story 8.8 merged); mechanisms before and after 18 10 of 10; crisis events fit every trigger at every age; `months_without_event` 14 in careless run e is the same on main without this story (7.7's crisis months); `goal_reachability: 0`; `months_without_event: 0`; drawn events left at 19: 0 -> 6; reference runs unchanged (NOK 106,990 and 102,219), careless runs all below the goal.
- `cd backend && uv run pytest tests/test_year_5_content.py tests/test_year_4_content.py tests/test_content_check.py tests/test_content_loader.py tests/test_seed.py tests/test_messages.py tests/test_seeded_runs.py app/features/life/tests/test_seeds.py` -- 403 passed.
- A script played the 42 catalogue runs: in year 5 the runs meet 4 events each (one every third month), E-364, E-367, E-368 and E-371 most often; E-361 was met in two random runs, which picked an option without the complaint, so no E-362 arrived, as designed.

</intent-contract>

## Review Triage Log

### 2026-12-11 — /code-review (D4, PR #460, head f280bd07)
- verdicts: 7 findings — high 1, medium 3, low 3; all patched
- findings:
  - `[high]` `[patch]` E-371 said tax is withheld from the pay slip, but nothing is withheld under the frikort (rule 3, T-433, E-247) — the text, teaching point, second option, results and tip now speak of reading the slip, brutto and netto, and the frikort.
  - `[medium]` `[patch]` Conflicts with main (Story 8.8's flags, `last_updated`) and stale counts — main merged, both flag blocks kept, the counts in «As built» redone.
  - `[medium]` `[patch]` The crisis events for years 4-5 had no owner: this PR moved them to 7.7, which was already merged — the 7.7 note is gone, and 8.10 writes E-372-E-374.
  - `[medium]` `[patch]` E-370 fit one active month (19y2m-19y4m) — 19y3m-19y9m, as E-289 at 17, pinned in the test.
  - `[low]` `[patch]` E-367 paid a day at the 16-year-old rate — 7.5 h × 195.04 = NOK 1,463 with the calculation cited.
  - `[low]` `[patch]` E-366 and E-368 cite figures meant for younger buyers — noted in their comments.
  - `[low]` `[patch]` E-360 paid Amir by card — not card-payable, and the test pins the three friend payments.

### 2026-12-11 — second /code-review (D4, PR #460, head 5dc9a4dd)
- verdicts: 6 findings — high 1, medium 2, low 2, nit 1; all patched (E-132's «lønna di», the same as E-374's, is 7.7's starter and left to its owner)
- findings:
  - `[high]` `[patch]` E-373's teaching point said paying the minimum stops interest; rule 5 charges interest on the whole balance unless it is paid in full — «Betal minst det minste hver måned, så det ikke hoper seg opp. Betaler du hele regningen, slipper du renter.»
  - `[medium]` `[patch]` E-372's title «… igjen» could show on a first crisis (the proposer draws among unseen events) — «Kontoen er under null».
  - `[medium]` `[patch]` E-373's `used_up` named the card bill when only the debt trigger may remain — «Noe er fortsatt ikke betalt …».
  - `[low]` `[patch]` E-372 «Denne måneden gikk det mer …» is false for a carried deficit (worked example 10) — «Det har gått mer …», as E-130.
  - `[low]` `[patch]` E-374 «lønna di» assumes a wage; the debt trigger also fires with none (example 9d) — «med det du tjener».
  - `[nit]` `[patch]` E-371's comment said no tax is withheld under the frikort, without «until the year's income passes it».
