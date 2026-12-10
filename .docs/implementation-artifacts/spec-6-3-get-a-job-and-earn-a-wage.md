---
title: 'Story 6.3: Get a job and earn a wage'
type: 'feature'
created: '2026-12-10'
baseline_commit: '2a1164a98da526c530481b59d001f9576700d1b3'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-6-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-3-3-pay-my-costs-and-choose-how-much-i-spend.md'
  - '{project-root}/.docs/implementation-artifacts/spec-5-3-unlock-options-as-i-grow-up.md'
warnings: [oversized]
deferred:
  - 'Story 5.4: «Nei takk» and expiry on the job offer card and thread; the preview after costs and bills'
  - 'Group: /jobb chrome copy to work texts, the hand-written JOB_OPTIONS set, shared CSS values'
  - 'Group (#368): examiner users take no job'
  - 'UX: the Jobb tab dot and the job view in the pane' 
---

<intent-contract>

## Intent

**Problem:** The player can't work. Nothing takes a job, the `income` slot is empty, `wage_after_tax` has no provider (so spending stays at 0 kr), rule 12 never sees work hours, there is no job view (`/jobb`, surface 16), v1 has no job offer message (offer gate, #369), and Hjem still shows the stop-gap sentences T-029/T-032 (#276) (FR-18, FR-20, FR-23, FR-33, FR-36, FR-47, FR-48, FR-52, FR-56, NFR-4, NFR-7; rules 1, 2, 8, 10, 12, 16; AD-4, AD-6, AD-9, AD-13, AD-16, AD-17, AD-21; UX-DR3, UX-DR10, UX-DR19).

**Approach:** A new `work` slice: the actions `take_job` and `quit_job` (both from next month), a `work` section with the jobs held and the wages paid, the income step paying rule 10's wage under `system:wage`, the facts, the `job` view part with previews, and the wage chip. `money` gets a spending chip. v1 gets the part-time and full-time offer messages. The frontend gets `/jobb`, a Jobb tab, the offer's take button in the thread, and Hjem's chips without T-029/T-032.

**Decisions (taken without a human, 2026-12-10, from PRD, spine, brief and the caller's brief):**
- **Job options:** `JobOption = part_time_job | part_time_job_after_school | full_time_job` (FR-18 rows). Hours are config `job_weekly_hours` (`"10"`, `"10"`, `"37.5"`, Rule Set «Job hours»). Both part-time rows give the same part-time job; full-time is the only full-time one. The PRD addendum's `options/` item schema is not built: the terms are config and the workplace and role are `work` texts (deviation, recorded in epics, the PRD addendum and `deferred-work.md`; Story 5.4 owns open-option items).
- **take_job{option}** (`starts_next_month=True`), refusals in order: `wrong_step` (setup open) → `invalid_option` (`unlocks.require_open`; also hours over the weekly limit of the start month, unreachable with valid config) → `job_held` (409, new): a job is held (taken and not quit) unless the new one is full-time and the held one part-time. It records a choice (`ChoiceRecord.open_option = option`, `event_id=""`, version 0, option 0, no wellbeing; FR-48 «counts as a choice», not the month's real choice) and stores `Job{option, weekly_hours, start_month=M+1, end_month=None, choice_seq}`. Full-time over part-time ends the part-time job at M (or removes it if it hadn't started), so two jobs never run in one month.
- **quit_job{}** (`starts_next_month=True`): `wrong_step` → `no_job` (409, new: no held job). Sets `end_month = M`; a job that hadn't started is removed. No choice, no wellbeing. FR-47's «pending hours request / open hours offer / placed shifts» parts are 6.6/6.7's: the section has nothing of them yet.
- **Rule 10, in `features/work/engine/hours.py`, `Decimal` only:** weekly limit `weekly_hours_limit_school` (12) in months 1–18 (`wellbeing.GRUNNSKOLE_LAST`), else `weekly_hours_limit` (40); monthly cap = `floor(limit × 52 / 12)` (52, 173). Checks compare twelfths: `weekly × 52 + 12 × other ≤ 12 × cap`. Paid twelfths = `min(weekly × 52, 12 × cap)`; pay = `round_half_up(paid × rate / 12)`, rate from `hourly_wage_rates` (`[{from_age: 15, rate: "136.41"}, {16, "139.40"}, {18, "195.04"}]`, age = `age_in_months(M) // 12`).
- **Income step** (`income` slot, `work` order 10): the job running in M (start ≤ M ≤ end) is paid by `ledger.receive(..., cause="system:wage", flow_class="in", part="wage")` (PRD addendum: wages stay a system cause) and recorded as `WageRecord{month, amount}` in `work.wages`. `SYSTEM_CAUSES` gets `wage`; explain texts `system.wage` and `share.wage`.
- **Facts** (`work`): `has_job` (held job, derived flag); `weekly_work_hours` (new, `Fraction`, the open month's paid twelfths / 52, 0 without a job; `wellbeing.month_inputs` reads it, so rule 12's free time drops); `wage_after_tax` (the open month's wage; gross until 6.5 brings tax); `average_wage_3m` (new, `Fraction`: wages of M, M−1, M−2 / 3, missing months 0); `steady_monthly_wage` (the open month's wage when all three months paid above 0, else None).
- **Evenings for previews:** config `evening_free_time_divisor` (20) and `evenings_max` (4) (Rule Set «Activity slots»); `wellbeing.evenings(free_time, config) = clamp(free // divisor, 1, max)`, which 6.1 reuses.
- **Job view part `job`:** null with no life. `current` (workplace, role, rate «136,41 kr i timen», «10 t i uka», «43,3 t denne måneden», the limit, expected pay, `starts_text`/`ends_text`, «Si opp jobben» with `quit_locked_reason` and its preview); `offers` (each open job option the player can't hold already, with title, terms, `starts_text`, `replaces_text`, preview, `locked_reason`); `next_text` when no offer is open and another job row opens later; `sticker` «Jobb 10 t i uka» while a job runs. **Preview** = kroner left after spending each month (`wage − round(share × wage)` at the level next month uses), next month's free evenings, and a warning when next month's free time < `free_time_low` (50). Locked reasons follow the bank's (setup, finished life).
- **Offer messages:** M-020 (`boss`, `part_time_job`, `blocks_flags: [has_job]`) and M-021 (`boss`, `full_time_job`). v1 only (test-v1 gets no messages: its seeds stay put). `MessageRowView.option` names an offer's option; the thread shows the `job` part's offer for it with «Ta jobben», or «Tilbudet er ikke åpent nå.».
- **Hub (#276):** chips `wage` («+8 452 kr lønn», `work`, `hub_month` 10) and `spending` («−6 339 kr brukt», `money`, 20) before interest (30). `HubView.summary` becomes nullable: `summary_first` (month 1) and `summary_last` (month 60) stay; T-029 and T-032 are deleted from both libraries; otherwise, with no chip, `summary_none` «Ingen lønn denne måneden.», and with chips nothing. Lukker #276.
- **Texts:** T-260–T-279 reserved on #294. Used T-260–T-270: `work` `workplace.<option>`/`role.<option>` ×3 (T-260–T-265; a text key has at most two segments, see the Spec Change Log), `work` `chip.wage` (T-266), `money` `chip.spending` (T-267), `hub` `summary_none` (T-268), `explain` `system.wage`, `share.wage` (T-269, T-270). New text kind `work`. Messages M-020, M-021.
- **#368:** examiner users take no job (their rule plays events only), so wages don't change their balances; noted in the spec result.

## Boundaries & Constraints

**Always:** `work` imports no slice; it reads spending only through facts and the shares in config. Every balance change through `ledger.py`. No float. Every registration updates `kernel_order.txt`; every new refusal code goes into `REFUSALS`, `ErrorCode`, `MESSAGES`, `openapi.json`, `schema.d.ts`, `messages.ts` and the spine's error table; every figure into both configs and both fixture sets; every text into both libraries and the engine fixtures. Every new state field defaults (old documents load).

**Never:** tax (6.5), summer jobs (6.4), hours requests/offers and extra shifts (6.6), one-off shifts (6.7), the plan (6.1), open-option items or a generic take action (5.4), card/loan rules (Epic 7), changing examiner rules (#368).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Take part-time | month 3, no job | job from 4, choice recorded; month 4 pays 5 911 kr | — |
| Pay at 18 | 10 h in month 37 / 37.5 h / 40 h | 8 452 / 31 694 / 33 742 kr | — |
| Grunnskole cap | 12 h, month 10 | 7 093 kr (52 h, fits); 12.5 h doesn't fit the limit | — |
| Before its month | take `full_time_job` in 53 | unchanged | 422 `invalid_option` |
| Held | part-time held, take part-time | unchanged | 409 `job_held` |
| Replace | part-time held, take full-time in 54 | part-time ends 54, full-time from 55; never both | — |
| Quit | job held, quit in M | M still paid; nothing from M+1 | — |
| Quit nothing | no job / quit twice | unchanged | 409 `no_job` |
| Setup | either action before the gift | unchanged | 409 `wrong_step` |
| Bad input | option null, omitted, unknown | unchanged | 422 `invalid_input` |
| Spending | 10 h at 18, normal | spent round(0.75 × 8 452) = 6 339 | — |
| 3-month | wages 0, 8 452, 8 452 | average 16 904/3, steady None | — |
| Free time | 10 h in a school month | free time 80, 4 evenings | — |
| Hub | wage month / no chip / month 1 / month 60 | chips, no sentence / `summary_none` / T-078 / T-033 | — |

</intent-contract>

## Code Map

- `backend/app/shared/engine/content_model.py` -- `ConfigFigures` (:271; add `job_weekly_hours`, `hourly_wage_rates`, `weekly_hours_limit_school`, `weekly_hours_limit`, `evening_free_time_divisor`, `evenings_max` with checks); `TextKind` (:1075, add `work`); `REQUIRED_TEXT_KEYS` (hub keys :1236, money `chip.spending`), `TEXT_KEY_PLACEHOLDERS`; `UnlockOption` for `JobOption`.
- `backend/app/shared/engine/{choices.py,ledger.py,facts.py,wellbeing.py,view.py,refusals.py,unlocks.py,selection.py}` -- `ChoiceRecord` (kind `option` for a job, Story 5.4's model after the merge); `SYSTEM_CAUSES` + `wage`; declare `weekly_work_hours`, `average_wage_3m`; `month_inputs` reads hours, `evenings()`; `HubChipKind`, nullable `summary`, `hub_for` (:472); codes `job_held`, `no_job`; `next_opening` helper; `seen_events` skips open-option records.
- `backend/app/features/explain/engine/view.py:144` -- `choice()` names an open option by `teaser` `name.<option>`.
- `backend/app/features/work/` (new) -- `contrib.py`, `engine/{section.py,hours.py,jobs.py,income.py,facts.py,view.py}`, `tests/`; `registry.py` SLICES.
- `backend/app/features/money/{contrib.py,engine/view.py}` -- spending chip.
- `backend/app/features/phone/engine/view.py` -- `MessageRowView.option`.
- `backend/app/shared/api/{errors.py,game.py}` -- codes and their descriptions.
- `content/config/{v1,test-v1}/figures.yaml`, `content/library/{v1,test-v1}/texts/T-260…T-270`, delete T-029/T-032, `content/library/v1/messages/M-020.yaml`, `M-021.yaml`.
- Fixtures: `backend/app/shared/tests/engine_fixtures.py`, `backend/tests/content_fixtures.py`; goldens `backend/tests/{kernel_order.txt,state_schema.json}`, `openapi.json`, `frontend/src/shared/api/schema.d.ts`, `frontend/src/shared/test/fixtures/views/*.json` (scratch DB dump).
- Frontend -- `src/app/(start)/jobb/{page.tsx,JobStatus.tsx,Job.tsx,Job.module.css,Job.test.tsx}`, `src/shared/ui/AppShell/AppShell.tsx` (`GAME_TABS` + Jobb), `src/app/(start)/hjem/Hub.tsx` (chip keys, nullable summary, job sticker), `src/features/phone/Thread.tsx` + `PhoneStatus.tsx` (offer action), `src/shared/api/{messages.ts,game.ts}`.

## Tasks & Acceptance

**Execution:**
- [x] kernel files above -- choices, causes, facts, rule 12 hours, evenings, hub chips/summary, codes, config models -- with unit tests in `app/shared/tests`
- [x] `features/work/**` + `registry.py` -- section, rule 10, actions, income, facts, view part, wage chip -- tests for every matrix row in `app/features/work/tests`
- [x] `money`, `phone`, `explain` touches -- spending chip, row option, open-option choice line -- tests
- [x] content, configs, fixtures -- figures, 11 texts ×2, 2 messages, deletions
- [x] `backend/tests/` -- goldens, HTTP tests for both actions and each refusal, content check (offer gate 2 of 8 in v1)
- [x] frontend -- `/jobb`, tab, thread action, hub; Vitest
- [x] docs -- spine (AD-9 `wage`, AD-13 codes, AD-16 facts, AD-21 `work`), EXPERIENCE (quiet month #276, job view built), PRD addendum (options/ deferral note), epics (6.3 «As built»), `deferred-work.md`, `sprint-status.yaml` (`review`)

**Acceptance Criteria:**
- Given an active life in month 3, when the player opens the part-time offer in /mobil or /jobb and takes it, then /jobb shows the job from April with its pay, and April's Hjem shows the wage chip and no T-029/T-032 sentence.
- Given a job, when /jobb loads, then it shows workplace, role, rate, weekly and month hours, the limit, expected pay and «Si opp jobben» with its preview; with no job it shows the open offers or when the next job opens.

## Spec Change Log

- 2026-12-10, implementation. **Text keys:** `workplace.<option>` and `role.<option>` instead of `job.<option>.workplace`/`.role`. Why: the text model allows at most two key segments, and the job's two texts are two kinds of the same option. Intent updated.
- 2026-12-10, implementation. **`WageRecord.paid_twelfths`:** the wage record keeps the paid hours in twelfths beside the amount. Why: a fact provider gets only the state, not config, and `weekly_work_hours` must give the hours actually paid this month (the cap applied) without rule 10's config. The spec named only `WageRecord{month, amount}`.
- 2026-12-10, implementation. **New money fact `next_spending_level`** (`"normal"`; the level picked for next month, else the level in use). Why: the previews must use «the level next month uses», and `work` may read money only as a fact (AD-16). Spine AD-16 updated.
- 2026-12-10, implementation. **`take_job`'s hour check is the weekly limit of the start month** (`weekly_hours ≤ limit`), not the twelfths check against the monthly cap. Why: rule 10 caps the paid hours at 173 a month, and 40 h × 52 = 2 080 twelfths is above 12 × 173 = 2 076, so the cap check would refuse a 40-hour week that rule 10 allows (it is paid for 173 h). The twelfths check stays in `hours.within_cap` for the hour changes of Stories 6.6 and 6.7, and in `paid_twelfths` for the pay.
- 2026-12-10, implementation. **`hub_for` signature:** `selection` and `event_waiting` are no longer parameters, since the sentence no longer depends on the month's event (#276); the summary is `summary_none` with no chip, `summary_first` in month 1 and `summary_last` in an active month 60, else None.
- 2026-12-10, implementation. **Facts in their own module:** the `work` facts live in `engine/facts.py` (in the Code Map), and the hours in `engine/hours.py`; the spec named both, kept as is.
- 2026-12-10, implementation. **Thread action:** the phone slice can't import `work` (AD-21), so `Thread` takes an `answer` slot and `/mobil`'s route composes the job offer card (`src/features/work/JobOffer.tsx`, shared by `/jobb` and the thread). A held job's offer reads «Du har tatt denne jobben.». An offer row for a non-job option (credit card and others) shows no answer until its story.
- 2026-12-10, merge of main (Story 5.4, #371). **One choice-record model:** 5.4 added `ChoiceRecord.kind` (`event` or `option`, the option's id in `event_id`) for open options taken; 6.3's `ChoiceRecord.open_option` is dropped and `take_job` writes a `kind="option"` record with `event_id` the job's option and `event_version` its item's version (0 with no item). One field is enough: both say «an open option was taken, which one», and 5.4's is on main. The Intent's `open_option` wording is superseded by this entry. **Jobs as 5.4 items:** main's content check needs an item for every offer message's option, so v1 gets `options/part_time_job.yaml` and `full_time_job.yaml` (texts for the thread, `one_at_a_time`). They are still taken with `take_job` (a job starts next month with config terms and can replace one), so `take_option` refuses the jobs and the bank's list leaves them out; the thread shows the job view's offer in place of the option card. 5.4's two deferrals to 6.3: an item gets an optional `held` line («Du har en jobb.») shown for `taken` instead of «Kjøpt.», and the held flags are `has_job` (part-time) and a new derived flag `has_full_time_job` (full-time; `has_job` would hide the full-time offer from a part-time worker), tested whole-kernel: taking a job marks its item taken, it isn't offered or takeable again, and the full-time offer stays open beside a part-time job. The after-school part-time job has no item (not in FR-48's rule table); «Hvorfor?» names it by its teaser name. Main's tests that took the part-time job with `take_option` take the moped now. Work's fact orders moved to 65-70, after `experience_bought` (60).

- 2026-12-10, review after merge (/code-review, `fiks/review-etter-merge`). **Undoing a job that hasn't started:** `quit_job` (and the swap) removing a job before it starts also removes its choice record, and quitting the full-time job in its swap month holds the replaced part-time job again (`Job.replaces`). Why: the job never ran, so the take is undone; the Intent's «a job that hadn't started is removed» holds, and «records a choice» now holds for a job that runs. **Config check:** a job's first start is the month after `unlocks.opens_at`. Triage rows 21-24.

## Review Triage Log

Review 2026-12-10, four layers over the diff from `2a1164a` (blind hunter 12, edge case hunter 10, verification gap 0 gaps and 3 other findings, intent alignment 8 divergences). Findings with one root cause are grouped; each row gives the verdict and the route.

| # | Finding (layers) | Verdict | Route | What was done |
|---|---|---|---|---|
| 1 | Spine AD-16 says the steady wage is «the wage when the last three months paid the same»; the code gives the open month's wage when each of the three paid above 0 (blind, intent) | high | patch | Spine AD-16 sentence fixed to the code (rule 8 asks for a wage in each month, not equal wages) |
| 2 | The config check doesn't hold job hours to the weekly limit, so `take_job`'s «unreachable» `invalid_option` was reachable with a bad config, and the view could offer a job it then refuses (blind, edge ×3) | high | patch | `_work_ok` refuses job hours over the weekly limit of the first month the job can start in (its unlock month + 1; the limit only grows). `GRUNNSKOLE_LAST` moved to `content_model` (wellbeing and hours import it). Two refusal tests; the handler's guard is tested past the validation |
| 3 | Rates shown with `:.2f` round half-even and hide a third decimal (edge) | medium | patch | `HourlyWageRate` refuses a rate that isn't whole øre; test added |
| 4 | «Ingen lønn denne måneden.» is missing in a month with only an interest chip (blind) | medium | patch | The hub's sentence is null only beside a wage or spending chip; a month with only interest, or none, says «Ingen lønn denne måneden.». View fixtures regenerated; HjemStatus, money tests, T-268's comment, EXPERIENCE and epics «As built» updated |
| 5 | After «Ta jobben» in a /mobil thread the card is replaced and focus is lost; JobOffer is rendered with no `onTaken` (blind, edge) | medium | patch | The answer line is focusable and gets focus after a take; test added |
| 6 | The M-020 thread says «Tilbudet er ikke åpent nå.» while another job is held (edge, verification) | medium | patch | New line «Du har allerede en jobb.» for another job held; test added |
| 7 | Spine misses the `take_job`/`quit_job` actions row, the open-option choice record and the `hub_month` rows (blind) | medium | patch | AD-21 Actions and View parts rows and AD-9 «Choice ids» got Story 6.3 sentences |
| 8 | Wrong stories in `Job.tsx`'s comment (6.4/6.5 for 6.6/6.7); explain's docstring says every choice is an event's (blind, verification) | low | patch | Both comments fixed |
| 9 | Spec records out of date: `deferred: []`, mypy in Verification, «Not committed» (blind) | low | patch | Frontmatter, Verification and Auto Run Result rewritten here |
| 10 | Rule 10 says hours are checked in twelfths; `take_job` checks the weekly limit (intent) | low | patch (doc) | The deviation was in the Change Log; epics 6.3 «As built» now says it and why (40 h × 52 = 2 080 > 12 × 173) |
| 11 | `take_job`/`quit_job` are accepted in month 60, the job starting in 61 (blind, edge) | false | reject | By design: both are `starts_next_month=True`, so month 60 lists them in `no_effect_actions` (AD-21), like `set_spending_level`; the view locks them with the last-month reason |
| 12 | A taken job's choice record stays when a not-started job is removed; take → quit → take adds records (blind, edge) | false | reject | AD-9: choice records are append-only history, and taking a job counts as a choice (FR-48) even when it is undone; no money or wellbeing hangs on the record |
| 13 | In the swap month `current` shows the full-time job while the sticker shows the part-time 10 h (blind) | false | reject | Intended: `current` is the job held (with «Starter i …»), the sticker is what runs this month |
| 14 | Quitting a job that hasn't started removes the job card, so focus has nowhere to go (edge) | medium | patch | «Du har ingen jobb.» is focusable and takes focus when the card is gone; test added |
| 15 | Quitting the full-time job in its swap month leaves no job (edge) | medium | defer | A UX decision (undo the swap or confirm the take), in `deferred-work.md` |
| 16 | The offer card has no «Nei takk» and no expiry; the thread keeps «Ta jobben»; the preview ignores costs (intent) | medium | defer | Story 5.4's offer handling; `deferred-work.md` |
| 17 | Duplicated `LOCKED_LAST_MONTH`, engine chrome not in content, hand-written frontend `JOB_OPTIONS`, repeated CSS (blind) | low | defer | Follows earlier stories' patterns; one clean-up entry in `deferred-work.md` |
| 18 | The job choice record reaches wellbeing's totals as a 0/0 choice (verification) | low | reject | A 0/0 choice adds nothing to FR-42's ranking or to wellbeing; the record is filtered where it would show as an event copy |
| 19 | FR-25 and FR-26 (the credit rules that read the wage facts) are not in the Intent list (intent) | low | intent_gap (recorded) | The Intent is frozen; the IDs are listed here and in the hand-off, and the facts follow the story's rule 8 criterion |
| 20 | Cause link only at the choice-record level; pane and dot deferred (intent) | false | reject | The wage is `system:wage` by the PRD addendum, and the pane and dot were already deferred at implementation |

Etter merge (/code-review, 2026-12-10): a review of #372 after it was merged. Each finding was checked against the code on `main` and fixed on `fiks/review-etter-merge`.

| # | Finding | Verdict | Route | What was done |
|---|---|---|---|---|
| 21 | Etter merge (/code-review, 2026-12-10): taking the full-time job and quitting it in the same month leaves no job: the part-time job's `end_month` is M and nothing gives it back (row 15, deferred) | high | patch | `Job.replaces` (default None, so no `STATE_SCHEMA` step; `state_schema.json` rewritten) keeps the `choice_seq` of the running part-time job the full-time job replaced; quitting a job before it starts holds that job again. A part-time job the player quit by hand is not given back (`replaces` is only set by the swap). Choice: a part-time job that hadn't started is still removed by the swap and not given back either, since it never ran and the player replaced it in the same month. Two tests |
| 22 | Etter merge (/code-review, 2026-12-10): take, quit and take again in one month leave two `kind="option"` records, and each 0/0 record becomes a cause in FR-42's ranking totals (`wellbeing.add` writes an entry for a 0 delta) (rows 12 and 18, rejected) | medium | patch | A job removed before it starts (quit, or replaced by the full-time job) takes its choice record with it (`choices.withdraw_choice`); the sequence number is not given out again, and nothing (ledger, results, causes) refers to a job that never ran. Choice: remove, not mark, so no reader needs a filter. Spine AD-9 «Choice ids» and the `choices.py` docstring say records are appended except for this undo. Two tests (`cause_link_errors` stays empty) |
| 23 | Etter merge (/code-review, 2026-12-10): `_work_ok` finds a job's first start from `row.month + 1`, but the job can be taken from `unlocks.opens_at(row)` (an earlier offer month, as the full-time job's 54 before its month 55) | medium | patch | The check uses `min(row.month, *row.offers) + 1` (`unlocks` imports `content_model`, so the expression is repeated, not imported) and the school limit when that month is 18 or earlier. Test: the full-time row offered in month 17 is refused |
| 24 | Etter merge (/code-review, 2026-12-10): «As built» in epics.md and the PRD addendum's open-option paragraph describe the jobs from before the 5.4 merge (no `options/` items, offer gate 2 of 8) | low | patch (doc) | Both rewritten to the code: the items, the held flags, `take_job` not `take_option`, the gate 3 of 8 at merge (4 of 8 after 6.4), `replaces` and the undo |

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports` -- clean (mypy isn't installed in the backend environment and CI has no backend type check)
- `cd backend && uv run pytest app -n auto` -- pass
- `cd backend && uv run pytest tests/test_kernel.py tests/test_seed.py tests/test_content_check.py tests/test_content_loader.py tests/test_openapi.py tests/test_game_api.py` (scratch database) -- pass
- `cd frontend && npm run api:check && npm run typecheck && npm run lint && npm run format:check && npx vitest run` -- pass

## Auto Run Result

**Status:** done (2026-12-10): implemented, reviewed, review patches applied, committed on `story/6.3-jobb-og-lonn`.

**Built:** the `work` slice (section, rule 10 in `hours.py`, `take_job`/`quit_job`, the `income` step, five facts, the `job` view part and the wage chip), the kernel changes (choice records naming an open option, `system:wage`, `job_held`/`no_job`, `weekly_work_hours` into rule 12, `evenings()`, `next_opening()`, `seen_events` skipping taken options, nullable hub summary, `wage`/`spending` chip kinds), money's spending chip and `next_spending_level`, phone's `MessageRowView.option`, explain's open-option choice line, the six figures in both configs, T-260–T-270 in both libraries, T-029/T-032 deleted (Lukker #276), M-020/M-021 in v1 (offer gate 2 of 8, #369), and the frontend (`/jobb`, the Jobb tab, the hub's chips and the job sticker, the offer card in a job offer's thread).

**Review findings:** 20 groups: 11 patched, 3 deferred (plus 2 deferrals from implementation), 5 rejected, 1 intent gap recorded. See the Review Triage Log.

**Follow-up review:** not recommended. The patches are small and local (a config check, the hub sentence rule, two focus targets, a line of copy, docs), and each has a test.

**Verified:**
- Backend: `ruff check`, `ruff format --check`, `lint-imports` (4 kept), `python -m app.cli content check` (0 errors), `pytest app -n auto` (1 457 passed), and against a scratch database `lifemode_s63`: `test_seed`, `test_content_check`, `test_content_loader`, `test_openapi`, `test_game_api`, `test_kernel`, `test_explain`, `test_messages`, `test_refusals`, `test_replay`, `test_year_end`, `test_costs` (443 passed). Before the review the implementation also ran 27 DB test files, all passed. The whole backend suite was not run; `test_playtest_export` fails on Windows (#340).
- The I/O matrix's spending row runs through the whole kernel in `tests/test_kernel.py` (month 37: wage 8 452, spent 6 339).
- Goldens: `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts` from implementation; the view fixtures regenerated after the review.
- Frontend: `typecheck`, `lint`, `format:check`, `api:check`, `vitest` (60 files, 743 tests): pass.

**#368:** the examiner users' rule plays events only, so they take no job and their balances show no wage; wages don't change their picture. Examiner rules are unchanged (spec «Never»), in `deferred-work.md`.

**Residual risks:** the chrome copy on /jobb and «Du har allerede en jobb.» are drafts for the group; the swap-then-quit case leaves no job (deferred; fixed after merge, row 21); the scratch database `lifemode_s63` is still on the local Postgres.

**Merge of main (#371, Story 5.4), 2026-12-10:** 18 files conflicted; resolved as in the Spec Change Log (one choice-record model, the jobs' items, `has_full_time_job`, the `held` line). Verified after the merge: backend `ruff`, `lint-imports` (4 kept), `content check` (0 errors; offer gate 3 of 8), `pytest app` (1 503 passed) and, against `lifemode_s63`, `test_seed`, `test_content_check`, `test_content_loader`, `test_openapi`, `test_game_api`, `test_kernel`, `test_explain`, `test_messages`, `test_refusals`, `test_replay`, `test_schema` (445 passed); `openapi.json`, `schema.d.ts`, `kernel_order.txt`, `state_schema.json` and the view fixtures regenerated; frontend `typecheck`, `lint`, `format:check`, `api:check`, `tokens:check` and `vitest` (61 files, 762 tests) pass.
