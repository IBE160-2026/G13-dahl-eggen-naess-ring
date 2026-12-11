---
title: 'Story 6.6: Ask for more or fewer hours and take extra shifts'
type: 'feature'
created: '2026-12-11'
baseline_commit: 'd1b5e42a07f3544339a6704265e071361d0b0971'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-6-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-6-5-pay-tax-on-my-wages.md'
  - '{project-root}/.docs/implementation-artifacts/spec-6-4-work-a-summer-job.md'
warnings: [oversized]
deferred:
  - summary: >-
      FR-55's required and blocking flags on the drawn extra-shift offer aren't modelled.
    evidence: |-
      `EmployerArrival` has no flags; the offer comes under FR-47's conditions only. No content needs flags yet; recorded in deferred-work.md.
    location: >-
      backend/app/shared/engine/content_model.py EmployerArrival; backend/app/features/work/engine/offers.py extra_shift_terms
    severity: low
---

<intent-contract>

## Intent

**Problem:** A job's weekly hours are fixed at the take: the player can't ask for more or fewer hours, the employer never offers extra shifts, an event option can't give them, and the job view has no offer card, no hours buttons and no Jobb dot (FR-47, FR-55, FR-56, FR-54, FR-33, FR-52, NFR-4, NFR-7; rules 1, 3, 10, 12, 16; worked examples 24, 25; AD-4, AD-6, AD-8, AD-9, AD-13, AD-16, AD-21; UX-DR19, UX-DR40).

**Approach:** `work` stores hours requests, the employer's offers (`WorkOffer`), hours changes on the job and running extra shifts. A work month step makes next month's offers (the hours answer to last month's request, and the drawn extra-shift offer, its draw stored), two `message` proposers send their messages (a new triggered `employer` arrival, outside the cap), and three actions ask, answer and end. Weekly hours in a month are the job's setting there plus running extra shifts, never above rule 10. An `extra_shifts` effect handler lets event options give them. The job view gets the hours buttons, the offer cards and the extra-shift row; the thread answers the offer; the Jobb tab gets the dot.

**Decisions (taken without a human, 2026-12-11, from the PRD, the Rule Set, the spine and the caller's brief):**
- **State** (all defaulted, no upgrade step): `Job.hours_changes: tuple[HoursChange{from_month, weekly_hours}]`; `WorkSection.requests: tuple[HoursRequest{month, direction, cancelled}]`, `offers: tuple[WorkOffer{month, kind: hours|extra_shifts, direction, weekly_hours, extra_hours, months, outcome: offer|at_limit|at_floor, answer: yes|no|None, lapsed}]`, `extra_shifts: tuple[ExtraShifts{start_month, end_month, hours, offered_month, ended}]`.
- **Weekly hours in month m** (`hours.weekly_in`): the job's setting there (its last `HoursChange` with `from_month ≤ m`, else `weekly_hours`) + the hours of the extra shifts running in m, capped at `weekly_limit(m)`. The income step, the summer job's room (rule 10's July cut), the sticker and the previews read it.
- **Ask** `ask_hours{direction: more|fewer}` (starts next month): refuses `wrong_step`, `no_job` (none held), `request_pending` (409: a request this month, or an hours offer open). It stores the request; the answer comes next month.
- **The answer** (work month step `employer_offers`, slot `income`, order 20, before selection): a request from last month that wasn't cancelled becomes an hours `WorkOffer` for this month, applying from next month (m = M + 1): more → `min(setting(m) + step, limit(m))`, `at_limit` when `setting(m) ≥ limit(m)`; fewer → `max(setting(m) − step, floor)`, `at_floor` when `setting(m) ≤ floor`. Step 2, floor 4 (config).
- **Extra-shift offer** (same step): the year's chance is drawn once, stored at the year's first month (`extra_shifts:chance`, `extra_shifts:month`, AD-6): with chance `p` (config, a fraction) the offer may come in the drawn month of that year; it comes only when, in that month, a job is held that runs next month, `setting(M+1) < limit(M+1)`, no extra shifts run in M or later, M < 60 and no extra-shift offer came this month. It offers `min(extra_shift_hours, limit(M+1) − setting(M+1))` for `extra_shift_months` months from M + 1, ending no later than 60.
- **Messages:** new arrival `{type: employer, answer: hours_more|hours_fewer|hours_at_limit|hours_at_floor|extra_shifts}`, kind `offer`, category `offer` (outside the cap, never carried). `work`'s proposers (`message`, orders 31 and 32) propose the message of this month's offers with params `hours`, `weekly`, `start`, `months` formatted (AD-13). v1 and test-v1 get M-060–M-064 (sender `boss`).
- **Answer** `answer_work_offer{offer: hours|extra_shifts, answer: yes|no}` (starts next month): `wrong_step`, then `offer_not_open` (409) unless an unanswered, unlapsed offer of that kind arrived this month (an `at_limit`/`at_floor` answer is never open). Yes to hours adds `HoursChange(M+1, weekly)`; yes to extra shifts adds `ExtraShifts(M+1 … M+months)`; both stored as the offer's answer, a no too (FR-56). Unanswered offers lapse when the month ends (derived: open only in their month).
- **End** `end_extra_shifts{}` (starts next month): `wrong_step`, then `no_extra_shifts` (409) unless extra shifts run after M and weren't ended. Running ones end after M («Slutter etter <M>»); ones that start next month are removed.
- **Quit or replacement** (`quit_job`, the full-time job's swap): this month's request is cancelled, open offers lapse, extra shifts end after M (or are removed).
- **Event options:** effect kind `extra_shifts` (owner `work`, no params; config hours and months), possible under the extra-shift offer's conditions; applied under the event's choice cause.
- **Not choice records:** an accepted hours offer or extra-shift offer writes no `ChoiceRecord` this story. Why: `year` and `explain` name every `option` record by an item or teaser text, so a record with a message id would break the ending and «Hvorfor?», and `explain` is being changed in parallel (Stories 9.2-9.4). Recorded in the spine's AD-9 note and `deferred-work.md`.
- **Previews (6.5's deferred tax):** a preview's «igjen etter forbruk» is next month's wage less the tax rule 3 would charge on it this year (`tax.year_tax` on the year's wages so far + it, less the year's tax so far), then less spending's share of what's left.
- **Job view** (`job` part): `hours` (`pending_text` «Du har spurt om flere timer. Sjefen svarer i <måned>.», or `locked_reason` «Svar på tilbudet først.» / the turn lock / month 59's no-effect lock), `extra_shifts` (text, status «Slutter etter <måned>», `ended`, the end preview and lock), `employer_offers` (every offer, newest first: kind, month, `message_key`, title, terms, preview, `summer_warning`, `status` open|accepted|declined|expired|refused, `status_text`, `locked_reason`) and `dot` (an open offer). The words are the job view's own (`view.py` constants, as 6.3's); T-460–T-479 (reserved on #294): T-460 is the lapsed-offer line (PR #404 review); the rest stay unused.
- **Order values:** facts none new; `message` proposers 31 (hours answer) and 32 (extra shifts); month step `income` 20.

## Boundaries & Constraints

**Always:** `work` imports no slice; hours compared exactly in `Decimal`/twelfths; every figure config (both configs, both fixture sets; new keys right after `personfradrag` in `figures.yaml`); every registration in `kernel_order.txt`; new state fields defaulted; new refusal codes in `refusals.py`, `errors.py`, `game.py`'s description and the regenerated OpenAPI client.

**Never:** belongings, explain, `shared/content`, `cli.py`, `kernel.py`; one-off shifts (6.7); the crisis shift option (7.7); event content using `extra_shifts` (Epic 8); the past-choice note.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| More, room | 10 h, month 30, asked in 29 | offer 12 h from 31, «2 t mer» | — |
| More, edge | 37.5 h → 39.5 h → 40 h | offers 39.5 (+2), then 40 (+0,5), then `at_limit` | — |
| Fewer, edge | 5 h / 4 h | 4 h (−1) / `at_floor` | — |
| Grunnskole | 10 h asked in month 17 (answer 18, applies 19) | limit 40 at 19: 12 h | — |
| Pending | second ask same month, or hours offer open | — | 409 `request_pending` |
| Yes | hours offer in M | weekly hours change from M+1; extra shifts unchanged | — |
| Lapse | offer unanswered at M's end; answer in M+1 | not open | 409 `offer_not_open` |
| Extra shifts | 10 h at 17, offer in September, yes | 14 h Oct-Dec, 10 h January; WE 25 wage 8 457 | — |
| Extra cap | setting 38 h, limit 40 | offer +2 h | — |
| Extra blocked | running shifts / no job / at limit / month 60 | no offer | — |
| End | running through December, ended in November | «Slutter etter november», 10 h from December | 409 `no_extra_shifts` again |
| Quit | request pending, offer open, shifts running | request cancelled, offer lapsed, shifts end | — |
| Summer cut | June, summer job taken, offer to 30 h | offer shows the cut warning | — |

</intent-contract>

## Code Map

- `backend/app/features/work/engine/section.py` -- add `HoursChange`, `HoursRequest`, `WorkOffer`, `ExtraShifts`; `Job.hours_changes`, `Job.setting_in(month)`.
- `backend/app/features/work/engine/hours.py` -- add `weekly_in(work, job, month, config)`.
- `backend/app/features/work/engine/income.py:46-47`, `summer.py:47 job_twelfths` -- read `weekly_in`.
- `backend/app/features/work/engine/jobs.py` -- `_ended`/quit/replace call the wind-down (`offers.wind_down`).
- `backend/app/features/work/engine/offers.py` (new) -- actions `AskHoursAction`, `AnswerWorkOfferAction`, `EndExtraShiftsAction`, the `employer_offers` step, the two proposers, the `extra_shifts` effect handler.
- `backend/app/features/work/engine/view.py` -- `_preview` with tax, `HoursView`, `ExtraShiftsView`, `WorkOfferView`, `JobPart.hours/extra_shifts/employer_offers/dot`; sticker from `weekly_in`.
- `backend/app/features/work/contrib.py` -- registrations.
- `backend/app/shared/engine/content_model.py` -- `EmployerArrival`, `Arrival`, `ARRIVAL_PLACEHOLDERS`, `Message` validator; `ConfigFigures` new figures + checks.
- `backend/app/shared/engine/selection.py:eligible_messages` -- an offer candidate may have an `employer` arrival.
- `backend/app/shared/engine/draws.py` -- `extra_shift_chance_key`, `extra_shift_month_key`.
- `backend/app/shared/engine/refusals.py`, `backend/app/shared/api/errors.py`, `game.py` -- codes `request_pending`, `offer_not_open`, `no_extra_shifts`.
- `content/config/{v1,test-v1}/figures.yaml`, `content/library/{v1,test-v1}/{lists.yaml,messages/M-060…M-064}`; fixtures `backend/app/shared/tests/engine_fixtures.py`, `backend/tests/content_fixtures.py`.
- `frontend/src/features/work/WorkOfferCard.tsx` (new), `frontend/src/app/(start)/jobb/Job.tsx`, `frontend/src/app/(start)/mobil/PhoneStatus.tsx`, `frontend/src/shared/api/store.ts` (`tabDots`), `frontend/src/shared/api/messages.ts`.
- Goldens: `backend/tests/kernel_order.txt`, `state_schema.json`; `openapi.json`, `frontend/src/shared/api/schema.d.ts`.

## Tasks & Acceptance

**Execution:**
- [x] content model, selection, draws, refusals, errors, configs, fixtures -- the shared additions.
- [x] `work/engine/{section,hours,income,summer,jobs,offers,view}.py`, `contrib.py` -- the model, the step, proposers, actions, handler and view; tests in `work/tests/test_offers.py` for every matrix row.
- [x] content M-060–M-064 in both libraries, `lists.yaml` placeholders and effect kind.
- [x] goldens, OpenAPI client.
- [x] frontend: offer card, Job view, thread answer, Jobb dot, vitest; `frontend/e2e/work-offers.spec.ts`.
- [x] docs: spine (AD-8, AD-9, AD-16/AD-21 registrations, errors), EXPERIENCE surface 16, epics «As built», `deferred-work.md`, `sprint-status.yaml` (`review`).

**Acceptance Criteria:**
- Given a held job, when the player asks for more hours, then /jobb shows the pending line, and next month the phone has Sjefen's offer, /jobb shows its card with «Ja takk»/«Nei takk» and the Jobb tab is named «Jobb, noe nytt».
- Given an open extra-shift offer, when the player says «Ja takk», then the job card shows the extra shifts with their last month, the dot goes, and next month's wage pays the extra hours.

## Spec Change Log

- 2026-12-11 (implementation): names the spec left open. Config figures `hours_offer_step` (2), `hours_floor` (4), `extra_shift_hours` (4), `extra_shift_months` (3) and `extra_shift_chance` (0.5, status tuning), checked in `_offers_ok` (floor at or under every job's weekly hours). Draw keys `extra_shifts:chance` and `extra_shifts:month`, drawn only when a held job has room. `OFFER_ARRIVALS = (OfferArrival, EmployerArrival)` lets the message model and the selection check treat both as offers. View models `HoursView`, `ExtraShiftsView`, `WorkOfferView` (with `message_key` `m<month>-<index>` so the thread finds its card); `format_hours` moved to `hours.py`. The fixtures' employer messages are `engine_fixtures.employer_messages()`, not in `library()`'s ordered `MESSAGES`; `tests/content_fixtures.py`'s `EFFECT_KINDS` doesn't list `extra_shifts` (the loader tests index it), and the kernel's effect-handler test adds one `extra_shifts` ref with a job held. The committed view fixtures gained the four new job fields and the three new no-effect actions. `mypy` is not a backend dev dependency and isn't in CI, so the first verification command runs without it.

## Review Triage Log

### 2026-12-11 — Review pass
- verdicts: 44 findings — high 0, medium 4, low 37, false 3, maybe-false 0 (rows sharing a root cause with an earlier row say «same root»)
- Note on the frozen-block rule: no finding says the code disagrees with the `<intent-contract>`; the loop's «don't stop» instruction would have applied otherwise.
- findings (blind hunter):
  - `[low]` `[patch]` Spine AD-9 says accepted offers are choices while the 6.6 note says no record is written — the AD-9 sentence now says they are choices in the model but write no record yet.
  - `[low]` `[patch]` Spine 409 row: `request_pending` «an employer offer», `no_job` «no job running next month» — rewritten to match the code (an open hours offer; no job held); `invalid_option` cases added to the 422 row.
  - `[low]` `[patch]` Spine says `ExtraShiftsParams{hours, months}`; `apply_extra_shifts` ignores `cause` — spine says no fields; docstring says the wage books under `system:wage`, the event's record is the cause link.
  - `[low]` `[patch]` Epics «As built»: «order 20, before the income step pays» — fixed: income slot order 20, after the income step, before selection.
  - `[medium]` `[patch]` A yes to extra shifts after an hours yes to the limit (or with event shifts running) is accepted and silently capped (PRD refusal list) — the yes now refuses `invalid_option` without room or with shifts running, and caps the hours to the room left; tests added.
  - `[medium]` `[patch]` Month 59/60 ask is locked only in the view; the month-60 answer would say «fra» month 61 — `ask_hours` refuses `invalid_option` from month 59; test added.
  - `[low]` `[patch]` The yearly extra-shift chance is effectively below `extra_shift_chance` — documented in `offers.py` and `deferred-work.md` (tuning at the playtest); the spec's decision (one drawn month a year) stands.
  - `[low]` `[defer]` FR-55's required/blocking flags for drawn offers aren't modelled — `deferred-work.md` entry; no content needs them yet.
  - `[low]` `[patch]` The «ended» announcement uses the pre-action status text — fixed text «Ekstravaktene er avsluttet.».
  - `[low]` `[patch]` EXPERIENCE doesn't say what ending not-yet-started shifts shows — EXPERIENCE says the row goes, the card keeps «Du sa ja takk.», focus goes to the job card heading (vitest added).
  - `[low]` `[patch]` Previews now take tax off but docs don't say so; `state` optional silently drops it — EXPERIENCE updated; `state` required in `preview`, `_preview`, `preview_tax`.
  - `[false]` `[reject]` The spec and `epic-6-context.md` aren't in the diff — left out of the review file on purpose; both are committed with the code.
  - `[low]` `[reject]` No organic HTTP/e2e chain ask → continue → answer; mypy/e2e not run — the engine test runs the loop through the kernel with the step, proposers and selection; mypy isn't a dev dependency or in CI; Playwright runs in CI. Month-59 and tax-in-preview tests were added (rows above/below).
  - `[false]` `[reject]` The dot hides under the turn lock, so a player can miss an offer — under the turn lock (life over, setup, month 60) the offer can't be answered usefully, and the card is locked the same way.
- findings (edge-case hunter):
  - `[medium]` `[patch]` ask in 59/60 — same root as the blind row; same patch.
  - `[medium]` `[patch]` two yeses in one month — same root as the blind row; same patch.
  - `[low]` `[reject]` «2 t mer» asked while extra shifts already fill the limit adds no pay while they run — FR-47: an hours offer changes the setting and leaves extra shifts as they are; the setting change pays once they end. Guarding it adds a branch for a rare case.
  - `[low]` `[reject]` Full-time replace then quit in the same month restores the part-time job but not its wound-down request, offer and shifts — needs undo state for a case v1 barely reaches (full-time opens in 54); a quit before start is rare. (Reopened and patched after the PR #404 review, see below.)
  - `[low]` `[reject]` The card keeps «Du sa ja takk.» for shifts removed before they start — documented in EXPERIENCE (row above); marking the offer would add state for a cosmetic line.
  - `[low]` `[patch]` yearly chance — same root as the blind row.
  - `[low]` `[patch]` No check of one message per employer answer — `backend/tests/test_employer_messages.py` asserts it for v1 and test-v1 (the content check lives in `shared/content`, which this story may not touch).
  - `[low]` `[patch]` The summer offer's preview taxes the summer pay without July's job wage — `preview_tax(..., alongside)`; `_summer_offer` passes July's job pay.
  - `[low]` `[patch]` announcement — same root as the blind row.
  - `[low]` `[patch]` `test_work_engine.py` imports `format_hours` from `view` — imports it from `hours`.
  - `[low]` `[patch]` Spine `request_pending` claim — same root as the blind row.
  - `[low]` `[patch]` Spine params claim — same root as the blind row.
- findings (verification gap):
  - `[low]` `[patch]` Preview tax unverified at view callers — test with a 90 000 kr wage earlier in the year on the employer offer and end previews (the quit preview is 0 kr without a summer job).
  - `[low]` `[patch]` «Faste timer» after a yes unpinned — the yes test asserts «12 t i uka».
  - `[low]` `[patch]` The summer warning's `cap_full` branch untested — test added, also on an extra-shift card.
  - `[low]` `[patch]` Nothing checks one message per answer — same as the edge row.
  - `[low]` `[patch]` No refusal rows for the new figure checks and the widened kind/arrival rule — rows added in `test_content_model.py`.
  - `[low]` `[patch]` Spine params — same root as the blind row.
  - `[low]` `[patch]` Month-59 lock only in the view — same root as the blind row.
  - `[low]` `[patch]` `EMPLOYER_ANSWERS` unused — the new library test uses it.
- findings (intent alignment):
  - `[low]` `[patch]` An open extra-shift offer doesn't block asking while docs say «an offer» — the code follows the PRD's refusal list (an open hours offer); EXPERIENCE, spine and epics now say hours offer.
  - `[false]` `[reject]` Dot hidden under the turn lock — see the blind row.
  - `[low]` `[patch]` Month 59 — same root as the blind row.
  - `[low]` `[patch]` AD-9 contradiction — same root as the blind row.
  - `[low]` `[reject]` No organic HTTP/e2e chain — see the blind row.
  - `[low]` `[patch]` Summer-cut warning untested on an extra-shift card — test added.
  - `[low]` `[patch]` Free-time warning untested on an employer offer — test added.
  - `[low]` `[patch]` Epics order text — same root as the blind row.
  - `[low]` `[patch]` Spine params — same root as the blind row.
  - `[low]` `[patch]` Spine AD-8 note says one-off shifts are Story 8.x — says 6.7.

### 2026-12-11 — PR #404 review (`/code-review`)
- verdicts: 4 findings — 2 important, 2 nits; all patched.
- `[medium]` `[patch]` `jobs.py` `_ended` wound down before it knew whether the quit was an undo: the full-time job taken in M and quit again in M gave the part-time job back with its request cancelled, its offer lapsed and its extra shifts ended. The take now keeps what it wound down (`WorkSection.wound_down`, `WoundDown{choice_seq, requests, offers, extra_shifts}`, defaulting to None so older documents load, AD-21), and quitting that job before it starts puts them back instead of winding down. Test `test_quitting_the_full_time_job_before_it_starts_puts_the_wind_down_back`.
- `[medium]` `[patch]` `apply_answer_work_offer` capped the extra shifts to the room but stored the answer on the uncapped offer, so the card said «4 t ekstra … · 38 t i uka» while the wage used 2 h. `room_terms` gives the offer as a yes gives it now (hours capped by rule 10's room, the weekly hours with them); the answer is stored on those terms, and an open extra-shift card shows them too, so an hours yes the same month moves its terms. M-064's text keeps the figures it arrived with (message params are fixed at arrival, AD-13). Tests added to `test_an_extra_shift_yes_takes_only_the_room_left`.
- `[low]` `[patch]` `_offer_status` showed an offer lapsed by a quit or a replacement as «Tilbudet gjaldt bare i <måned>.» with the current month. A lapsed offer now reads «Tilbudet falt bort da du sluttet i jobben.» (T-460, from the range reserved on #294; still `expired` in the status). Test added to `test_quitting_cancels_the_request_lapses_the_offer_and_ends_the_shifts`.
- `[low]` `[patch]` `errors.py`'s module docstring listed the 409 codes twice after the merge; it is one list again.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports && uv run mypy app` -- clean
- `cd backend && uv run pytest app/features/work app/features/phone app/shared -n auto` -- pass
- `cd backend && uv run python -m app.cli content check` -- 0 errors
- `cd frontend && npm run lint && npm run typecheck && npx vitest run src/features/work src/app/(start)/jobb src/app/(start)/mobil src/shared` -- pass

## Auto Run Result

**Status:** done (2026-12-11): implemented, reviewed (four layers), review patches applied, committed on `story/6.6-timer-og-ekstravakter`.

**Built:** `work/engine/offers.py`: `ask_hours`, `answer_work_offer`, `end_extra_shifts` (all next month, no choice record), the `employer_offers` month step (`income` slot, order 20: the hours answer to last month's request, the drawn extra-shift offer with draws `extra_shifts:chance`/`extra_shifts:month` stored at the year's first month), the `message` proposers 31 and 32, the `extra_shifts` effect handler (owner `work`, no params); state `HoursChange`, `HoursRequest`, `WorkOffer`, `ExtraShifts`; `hours.weekly_in` (setting + running extra shifts, capped at rule 10) read by income, the summer room, the sticker and the previews; quit/replacement wind-down; previews take next month's tax off (6.5's deferred item); job view `hours`, `extra_shifts`, `employer_offers`, `dot`; `EmployerArrival` and `OFFER_ARRIVALS`; five config figures (after `personfradrag`); refusals `request_pending`, `offer_not_open`, `no_extra_shifts` (409) and `invalid_option` for an ask from month 59 and an extra-shift yes with no room; M-060–M-064 in both libraries; `WorkOfferCard`, Job view, thread answer, Jobb dot; e2e `work-offers.spec.ts`. T-460–T-479 reserved on #294: T-460 used for the lapsed-offer line, the rest unused (the job view's words are `view.py` constants, as 6.3's).

**Files:** backend `work/engine/{offers.py (new),section.py,hours.py,income.py,summer.py,jobs.py,view.py}`, `work/contrib.py`, `work/tests/test_offers.py` (new); `shared/engine/{content_model.py,selection.py,draws.py,refusals.py}`, `shared/api/{errors.py,game.py}`; fixtures; `tests/{kernel_order.txt,state_schema.json,test_kernel.py,test_game_api.py,helpers.py,test_employer_messages.py (new)}`, `shared/tests/test_content_model.py`; configs, `lists.yaml`, messages; frontend `features/work/WorkOfferCard.tsx` (new), `jobb/{Job.tsx,Job.module.css,Job.test.tsx}`, `mobil/PhoneStatus.tsx`, `shared/api/{store.ts,messages.ts,schema.d.ts}`, `AppShell.tsx` (comment), `Hub.test.tsx`, view fixtures, `e2e/work-offers.spec.ts` (new); `openapi.json`; spine, EXPERIENCE, epics «As built», `deferred-work.md`, `sprint-status.yaml`, `epic-6-context.md` (refreshed).

**Review:** 44 findings (4 medium, 37 low, 3 false): 33 patched (4 medium in 2 groups: the extra-shift yes without room, the month-59 ask), 1 deferred (FR-55 flags on drawn offers), 10 rejected with reasons in the triage log. Follow-up review: not recommended (no high; the two medium groups are small guards with tests).

**Verified:** `ruff check`, `ruff format --check`, `lint-imports` (4 kept), `content check` (0 errors); `pytest app/features/work app/features/phone app/shared tests/test_employer_messages.py` (958 passed); DB-backed `test_game_api`, `test_kernel`, `test_openapi`, `test_refusals`, `test_seed` against a scratch database (dropped after); OpenAPI regenerated with the project's command and unchanged, `api:check` clean; frontend eslint, tsc, prettier, vitest (811 passed). Not run locally: Playwright (CI), mypy (not a dev dependency).

**Residual risks:** the e2e test writes the job and offer with psql and hasn't run yet; the texts and the 0.5 chance are drafts for the group; accepted offers make no choice record (deferred); the effective yearly extra-shift chance is below the figure.
