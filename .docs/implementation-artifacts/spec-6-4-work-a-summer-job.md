---
title: 'Story 6.4: Work a summer job'
type: 'feature'
created: '2026-12-10'
baseline_commit: '6aa4bb5e883fe446a90e693f62c6ac8fc6a5df77'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-6-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-6-3-get-a-job-and-earn-a-wage.md'
  - '{project-root}/.docs/implementation-artifacts/spec-6-5-pay-tax-on-my-wages.md'
warnings: [oversized]
deferred:
  - summary: >-
      The summer offer's lock order (`summer.cap_full` before the turn lock) has no test.
    evidence: |-
      Verification-gap review 2026-12-10: test_summer.py tests a full cap with no turn lock and a turn lock with room, never both. The overlap needs a full July cap in month 18, 30 or 42 of a life that isn't active, which play doesn't reach; one parametrized case in test_summer.py would pin the order.
    location: >-
      backend/app/features/work/engine/view.py _summer_offer
    severity: low
---

<intent-contract>

## Intent

**Problem:** The summer job (FR-18 row `summer_job`, offered in months 18, 30 and 42, paid in July: 19, 31, 43) can't be taken: there is no offer message, no item, no way to take it, and the income step pays only the part-time or full-time job, so worked example 1 (F7) and rule 10's shared 173 h cap are not in the game (FR-20, FR-47, FR-48, FR-55, NFR-7; rules 1, 2, 3, 10, 12, 16; worked example 1, F7; #123; AD-6, AD-7, AD-8, AD-9, AD-13, AD-16, AD-21; UX-DR19).

**Approach:** The `work` slice takes the summer job with its own `take_job` (option `summer_job`), stores it as a `SummerJob` taken for the coming July, and July's income step pays it beside the running job, cut to the cap that month's job hours leave (cancelled with a note at 0 h). The job view offers it with the cap check as it stands now (locked with why when full) and shows the taken summer job; v1 gets the offer message and the item.

**Decisions (taken without a human, 2026-12-10, from the PRD, the Rule Set, the spine and the caller's brief):**
- **`take_job`, not `take_option` (the open point in `deferred-work.md`):** the summer job is taken with `take_job{option: "summer_job"}`. Like the other jobs it starts next month with config terms and is paid by the income step, and the thread and `/jobb` already answer a job offer with `take_job`. 6.3's jobs are not rebuilt; `take_option` refuses the summer job as it refuses the jobs. `WorkOption = JobOption | "summer_job"` (`content_model.WORK_OPTIONS`) is the action's and the offer card's option; `JobOption` stays the type of a held job.
- **When it can be taken:** only in an offer month of its FR-18 row (`unlocks.offered_now`: open and `month in row.offers`), i.e. 18, 30, 42, so the July it pays in is `month + 1` and the offer is gone after July's income step (PRD «Dated offers»). No change to `is_open`, `/aaret` or the teaser.
- **Refusals, in order:** `wrong_step` (setup) → `invalid_option` (not an offer month) → `job_held` (409, a summer job is already taken for that July) → `invalid_option` (July's hours as they stand leave 0 h: the running job's paid twelfths in July ≥ 12 × cap). No new codes.
- **State:** `SummerJob{month (the July), hours (config), choice_seq, paid_twelfths: Decimal | None = None, amount: int | None = None}` in `work.summer_jobs`; `paid_twelfths`/`amount` are set by July's income step (0 twelfths = cancelled). Taking it records a choice of kind `option` (`event_id="summer_job"`, its item's version), as 6.3's jobs do.
- **Rule 10 at July's income step:** job twelfths `j` = the running job's paid twelfths (prepared states stand in for raised hours and extra shifts until 6.6); summer twelfths `s = max(min(hours × 12, 12 × cap − j), 0)`, not rounded; each pay rounded on its own (`round_half_up(twelfths × rate / 12)`) and added. One `ledger.receive` of the sum under `system:wage`; one `WageRecord` with the sum and `j + s` (so rule 8, rule 12, rule 3 and rule 16 read all wages). `s = 0` cancels it with a note.
- **Fact `has_summer_job`** (derived flag, `work`): a summer job taken and not yet paid; the item's `held_flag`, so it isn't offered or takeable twice, and the next year's offer arrives again.
- **Config:** `summer_job_hours` `"120"` (Rule Set worked example 1, PRD FR-20) in both configs and both fixture sets; above 0.
- **Job view:** the summer offer joins `offers` while offered now (title `name.summer_job`, terms «120 t i juli · 139,40 kr i timen · 16 728 kr», a new `cut_text` when the cap cuts it now, a July preview: summer pay left after spending, July's evenings with both jobs' hours); `locked_reason` `summer.cap_full` when 0 h are left, else the turn lock. New `JobPart.summer`: the taken summer job from the take through its July (title, workplace · role, terms with the hours it gets, `status_text`: «Starter i juli», then «Betalt i juli.», the cut note or the cancel note).
- **Note:** in the July it was cut or cancelled, a line row `work.summer` in «Hva gikk pengene til?» (`hub_summary`, order 6) with `summer.cut` or `summer.cancelled`; the same text is the summer card's status.
- **Offer message:** M-022 (`boss`, `summer_job`, no blocking flag), v1 only, so it arrives even when the cap is full (FR-55). Its text never changes (texts are captured on arrival); the cap status is the offer card under it, which is live (rule 10, #123: «the message keeps the text it arrived with»). Item `options/summer_job.yaml` (`one_at_a_time`, `held_flag: has_summer_job`, `held` «Du har tatt sommerjobben.»). An expired summer offer's thread reads 6.3's «Tilbudet er ikke åpent nå.».
- **Texts:** T-290–T-299 reserved on #294. `work` `workplace.summer_job`, `role.summer_job` (T-290, T-291), `summer.cap_full` {limit}, `summer.cut` {hours, limit}, `summer.cancelled` {limit} (T-292–T-294). New placeholder `hours` in both `lists.yaml`. Content IDs: M-022.

## Boundaries & Constraints

**Always:** `work` imports no slice. `Decimal`/twelfths only, no float; hours cut to the cap aren't rounded. Every balance change through `ledger.py`. Every registration in `kernel_order.txt`; every figure in both configs and both fixture sets; every text in both libraries and the engine fixtures; new state fields default (old documents load).

**Never:** the warning before an hours change or extra shifts would cut a taken summer job, and extra shifts in the cut (6.6); one-off shifts (6.7); quitting a summer job; a new refusal code; changing 6.3's `take_job` path for the other jobs or `take_option`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| WE 1 / F7 | take in 18, no job | month 19 pays 16 728 kr, tax 0 | — |
| Beside part-time | 10 h job + summer, month 19 | 6 041 + 16 728 kr, 163⅓ h, no cut | — |
| Cut | prepared 30 h job running in 19 + summer | summer 43 h, 5 994 kr; job 18 122 kr; note `summer.cut` | — |
| Cut to 0 | prepared 40 h job + summer taken | summer cancelled, 0 kr; job 24 116 kr (173 h); note `summer.cancelled` | non-refusal |
| Cap full at offer | 40 h job running in 19, month 18 | offer locked with `summer.cap_full`; take refused | 422 `invalid_option` |
| Room made in June | quit the 40 h job in 18, then take | offer open in thread and `/jobb`; take works; M-022's text unchanged | — |
| Twice | summer taken, take again in 18 | unchanged | 409 `job_held` |
| Not offered now | month 17, 19, 29 | unchanged | 422 `invalid_option` |
| Age 18 | take in 42 | month 43 pays 23 405 kr | — |
| Next year | after 19 paid | `has_summer_job` false; M-022 arrives in 30 | — |

</intent-contract>

## Code Map

- `backend/app/shared/engine/content_model.py` -- `JobOption`/`JOB_OPTIONS` (:231): add `WorkOption`, `WORK_OPTIONS`, `SUMMER_JOB`; `ConfigFigures` (:395) + `summer_job_hours: Figure[Rate]`, `_work_ok` (:487) check > 0; `WORK_TEXT_KEYS` (:1374) + summer workplace/role; new `WORK_SUMMER_PLACEHOLDERS` into `REQUIRED_TEXT_KEYS["work"]` (:1569), `TEXT_KIND_PLACEHOLDERS["work"]` (:1599), `TEXT_KEY_PLACEHOLDERS` (:1655).
- `backend/app/shared/engine/facts.py:33` -- `DERIVED_FLAGS` + `has_summer_job` (after `has_full_time_job`); both `lists.yaml` flags + placeholder `hours`.
- `backend/app/shared/engine/unlocks.py` -- new `offered_now(config, option, month, goal)`.
- `backend/app/features/work/engine/section.py` -- `SummerJob`, `WorkSection.summer_jobs`.
- `backend/app/features/work/engine/summer.py` (new) -- `summer_for(work, july)`, `pending_summer`, `room_twelfths`, `summer_twelfths`, the take branch helpers.
- `backend/app/features/work/engine/{jobs.py,income.py,facts.py,view.py}`, `contrib.py` -- `TakeJobAction.option: WorkOption`, summer branch in `apply_take_job`; income pays and records both; fact `has_summer_job` (order 72); `JobOfferView.option: WorkOption` + `cut_text`, `SummerJobView`, `JobPart.summer`, `build_summer_row` (`HUB_SUMMARY` 6).
- `backend/app/features/phone/engine/options.py` -- `JOB_OPTIONS` uses → `WORK_OPTIONS` (take_option refusal, bank list).
- `backend/app/shared/tests/engine_fixtures.py` (`WORK_VALUES`, `WORK_TEXTS`, placeholders, flags), `backend/tests/content_fixtures.py`.
- `content/config/{v1,test-v1}/figures.yaml`; `content/library/{v1,test-v1}/texts/T-290…T-294`, `lists.yaml`; `content/library/v1/options/summer_job.yaml`, `messages/M-022.yaml`.
- Goldens: `backend/tests/kernel_order.txt`, `state_schema.json`, `openapi.json`, `frontend/src/shared/api/schema.d.ts`, view fixtures `frontend/src/shared/test/fixtures/views/*.json`; `backend/tests/test_content_loader.py` text-ID list; `backend/tests/test_content_check.py:430` v1 options list.
- Frontend -- `src/features/work/JobOffer.tsx` (`cut_text`), `src/app/(start)/jobb/Job.tsx` (summer card), `src/app/(start)/mobil/PhoneStatus.tsx` (`JOB_OPTIONS` + summer answer line), their tests.

## Tasks & Acceptance

**Execution:**
- [x] `content_model.py`, `facts.py`, `unlocks.py`, configs, fixtures, lists -- option type, figure, flag, placeholder, `offered_now`, text keys.
- [x] `features/work/**` -- section, summer module, take branch, income, fact, view, row; tests in `features/work/tests/test_summer.py` for every matrix row.
- [x] `features/phone/engine/options.py` -- summer job like the jobs; test.
- [x] content -- T-290–T-294 ×2, M-022, `options/summer_job.yaml`.
- [x] `backend/tests/` -- goldens, content check/loader lists, whole-kernel test: M-022 arrives in 18 with a full cap and its text is unchanged after the quit.
- [x] frontend -- offer `cut_text`, `/jobb` summer card, thread answer; Vitest; e2e text search.
- [x] docs -- spine (AD-9 wage, AD-16 `has_summer_job`, AD-21 rows/actions), PRD addendum options note, EXPERIENCE (summer card, note), epics 6.4 «As built», `deferred-work.md`, `sprint-status.yaml` (`review`).

**Acceptance Criteria:**
- Given month 18 at 16 with no job, when the player opens M-022 or `/jobb` and takes the summer job, then `/jobb` shows it as starting in July, and July's Hjem shows the wage chip «+16 728 kr lønn» and no tax.
- Given a 40 h job running in July, when M-022 arrives in month 18, then its thread and `/jobb` show the offer locked with why the cap is full; after quitting in June the same offer shows open and can be taken.

## Spec Change Log

- 2026-12-10, implementation. **The take branch lives in `summer.py`:** `jobs.apply_take_job` hands `option == "summer_job"` to `summer.apply_take_summer_job` after the `wrong_step` check; `summer.py` reads the running job's twelfths itself (`job_twelfths`) instead of importing `jobs.running_job`, since `jobs.py` imports `summer.py`. `hours.twelfths_pay(paid, month, config)` is new: the job's `monthly_pay` and the summer job's pay are both `round_half_up(paid × rate / 12)`. Why: no import cycle, one pay formula.
- 2026-12-10, implementation. **`SummerJobView.month`** (the summer job's July, raw), not in the Decisions' field list. Why: the thread must tell whether the summer job taken answers *its* message. With it, `/mobil`'s thread answers M-022 with the live offer only when the message arrived in the open month (the offer is for the July after it); a message from an earlier year reads «Tilbudet er ikke åpent nå.» even while this year's offer is open, and a summer job taken for the message's July reads «Du har tatt sommerjobben.» (the item's `held` line), whatever job is held. Without the check, month 18's message would show month 30's offer.
- 2026-12-10, implementation. **Where the summer offer sits and what it hides:** it is appended after the job offers (not in FR-18 order, where it would sit between the two part-time rows), and `next_text` is still computed from the job offers alone, so «Fulltidsjobb kan du ta fra …» isn't hidden by a summer offer; `/jobb` now shows `next_text` whenever the engine gives it, also below «Ledige jobber». Why: 6.3's next-job line answers «when can I get a job», which the summer offer doesn't.
- 2026-12-10, implementation. **`locked_reason` precedence:** `summer.cap_full` comes before the turn lock, as the Decisions word it («`summer.cap_full` when 0 h are left, else the turn lock»).
- 2026-12-10, implementation. **No month name in M-022 or the item:** the content check refuses a month name in game text, so M-022 says «i sommerferien», the item's description «Sommervikar på hagesenteret i sommerferien.» and its tip «… deler på timene du kan jobbe i måneden.»; the summer texts T-292–T-294 say «i måneden», and the engine writes July's name only in the view's own strings («Starter i juli», «120 t i juli …», «Betalt i juli.»). The workplace and role are «Hagesenteret» and «Sommervikar». Drafts for the group.
- 2026-12-10, implementation. **Tests outside `test_summer.py`:** `work/tests/test_work_engine.py` and `tests/test_game_api.py` used `summer_job` as an invalid `take_job` option (422 `invalid_input`); it is valid now, so both use `moped` (the API test is renamed «outside the work options»), and `test_game_api.py` checks that the summer job outside its offer months is 422 `invalid_option` over HTTP. `phone/tests/test_options.py` tests `take_option`'s refusal, the bank list and the held line; `tests/test_kernel.py` the whole-kernel M-022 case; `tests/test_content_check.py` the item, M-022 and the offer gate (4 of 8). The view fixtures change only by the new null fields (`cut_text`, `summer`), regenerated with the seed dump.

- 2026-12-10, after review. **Fixes:** before July the summer card's status is `summer.cut` or `summer.cap_full` when July's job hours as they stand cut it (the terms already showed the cut hours), else «Starter i juli»; M-022's thread adds the summer card's status under «Du har tatt sommerjobben.», so a cut or cancel note shows there as on /jobb and Hjem; focus after a summer take falls back to the job card or «Du har ingen jobb.»; T-292 no longer says «plass» (UX word list): «Sommerjobben får ingen timer: …»; M-022 reads «Hagesenteret trenger sommervikarer i sommerferien. Vil du jobbe der?», since its sender «Sjefen» is also the shop job's boss. Tests: the pending card's cut and cap-full status, July's wage chip alone and beside a 10 h job (AC 1), a cancelled card in the thread, and an earlier year's M-022 beside this year's summer card. `epic-6-context.md` now says what 6.4 built.

- 2026-12-10, review after merge (/code-review, `fiks/review-etter-merge`). **Previews count the summer job:** in June the quit and job previews add the summer job taken for July (pay and hours, cut as July's income step cuts them). **Config check:** `summer_job_hours` fits the monthly cap of each July it can be taken for. Why: the preview is «what next month would be like» (FR-47), and July with a summer job taken is not July without it. See the Review Triage Log's «Etter merge» section.

## Review Triage Log

### 2026-12-10 — Review pass
- verdicts: 32 findings — high 0, medium 0, low 24, false 8, maybe-false 0
- findings:
  - `[low]` `[reject]` (edge) The summer offer shows `summer.cap_full` before the turn lock, while `take_job` refuses `wrong_step` first — the Intent fixes this order («`summer.cap_full` when 0 h are left, else the turn lock»), and the overlap needs a full cap in month 18/30/42 of a life in setup (only month 1) or not active (only after 60, or a replaced life, which isn't shown); never met in play.
  - `[low]` `[patch]` (edge) Before July the summer card reads «Starter i juli» with cut (or 0 h) terms and no note — the pending card now shows `summer.cut` when the projection is cut and `summer.cap_full` at 0 h; test with a prepared 30 h job.
  - `[low]` `[reject]` (edge) A job offer's preview leaves out the summer hours and doesn't warn that taking it would cut the summer job — unreachable in v1 (the only job open in June is 10 h, which never cuts 120 h; full-time opens at 54); the warning before a cut is 6.6's (PRD FR-47, `deferred-work.md`).
  - `[low]` `[reject]` (edge) A config offer month of 60 would make July 61, never paid — config has 18/30/42; the fix is a new config guard for a value no config has.
  - `[false]` `[reject]` (edge) July's steady wage includes the one-off summer pay — rule 8 defines wage income as the hourly wages paid at the income steps, which the summer job's are; the Intent says every reader of wages sees both.
  - `[low]` `[reject]` (edge) A cap room under 0.05 h shows «0 t» in the cut note — needs weekly hours within 0.05 h of the cap; v1's are 10 and 37.5 (room steps of 26 twelfths); the fix adds a display branch.
  - `[false]` `[reject]` (edge) A null `view.calendar` makes the thread read closed in the offer month — `view.job` and `view.phone` are only there with a playthrough, which always has a calendar.
  - `[low]` `[patch]` (edge) The thread says «Du har tatt sommerjobben.» for a summer job July cancelled — the thread now adds the summer card's status (the cut or cancel note) under the taken line; Vitest.
  - `[low]` `[patch]` (edge) `focusSummer` has no fallback when the card isn't there — falls back to the job heading or «Du har ingen jobb.», as `focusCurrent` does.
  - `[low]` `[patch]` (edge, claim) Same root as the «Starter i juli» row — same patch.
  - `[low]` `[patch]` (verification) No test of an earlier year's M-022 beside this year's taken summer card — Vitest added: the old row reads «Tilbudet er ikke åpent nå.», not «Du har tatt sommerjobben.».
  - `[low]` `[defer]` (verification) The `summer.cap_full`-before-turn-lock order is untested — kept as the Intent words it (see the first row); a parametrized case is low value, recorded in frontmatter `deferred`.
  - `[low]` `[patch]` (blind) Thread says taken after a cancel — grouped with the edge row; same patch.
  - `[low]` `[reject]` (blind) View and action disagree on lock order — grouped with the first row; same reason.
  - `[low]` `[patch]` (blind) A taken summer job shows cut hours with no reason — grouped with the «Starter i juli» row; same patch.
  - `[low]` `[reject]` (blind) The card's cut/cancel status is styled as meta, not warn, and July's change isn't announced — reachable only with 6.6's raised hours or extra shifts; a warn style needs a new view field. Noted for 6.6 in `deferred-work.md`.
  - `[low]` `[patch]` (blind) T-292 uses «plass», a word the UX word list forbids — reworded in both libraries: «Sommerjobben får ingen timer: …».
  - `[low]` `[reject]` (blind) «Summer jobs use the limits for weeks without school» isn't checked, nor that offers are Junes or hours ≤ the cap — July is month 19, 31 or 43, after grunnskole, so the 40 h limit (the no-school one) applies, and the 173 h cap bounds the hours at pay; the offer months are config 18/30/42; extra config checks guard nothing a config has.
  - `[low]` `[patch]` (blind) `epic-6-context.md` still says the summer job doesn't exist and its path is open — the lines are updated to what 6.4 built.
  - `[low]` `[reject]` (blind) The whole-kernel «text unchanged» check uses a static fixture text — under the Intent's reading the text is library content captured on arrival (Story 5.2's `ArrivedMessage`, tested there); the test asserts the AC's surface: the row's text before and after the quit.
  - `[low]` `[patch]` (blind) AC 1's wage chip «+16 728 kr lønn» and the merged chip aren't tested — test added for both.
  - `[low]` `[reject]` (blind) The Code Map names `test_content_loader.py`'s list, untouched; no e2e search result; `test_game_api.py` missing from Verification — the loader test counts `WORK_TEXTS` and passes unchanged; the fix is a spec edit. The e2e search and the extra test files are recorded in the Auto Run Result.
  - `[low]` `[patch]` (blind) M-022 is sent by «Sjefen» (the shop's sender) but says «hos oss» for the garden centre — the text is neutral now: «Hagesenteret trenger sommervikarer i sommerferien. Vil du jobbe der?».
  - `[low]` `[reject]` (blind) test-v1 has no summer item or message, so seeds and e2e never show it — as 6.3: test-v1 gets no messages so the CI users' seeds stay put; Vitest and the whole-kernel test cover the surfaces.
  - `[low]` `[reject]` (intent A) Cut, cancel, cap-full and quit-then-take are tested only on prepared states — the story allows prepared states until 6.6, and v1 can't reach a full July before 6.6.
  - `[low]` `[reject]` (intent B) No M-022 in test-v1 — same as the blind row.
  - `[false]` `[reject]` (intent C) The cap-full «why» is on the offer card under the message, not in its text — the thread is what «the message shows»; the Intent chose the live card and a fixed text (R3′).
  - `[false]` `[reject]` (intent D) «Keeps its text» holds by construction — that is the claim the AC asks to test; same as the blind row.
  - `[false]` `[reject]` (intent E) Extra shifts aren't in the cut — they don't exist until 6.6; the AC says prepared states stand in.
  - `[false]` `[reject]` (intent F) Behaviour beyond the ACs (card, note row, previews, next_text) — each is in the Intent's Decisions or the Change Log and documented in EXPERIENCE/spine; no defect named.
  - `[false]` `[reject]` (intent G) `is_open` and `offered_now` differ — on purpose (Intent: no change to `is_open`); every surface that offers or takes the summer job uses `offered_now`, and `/aaret` shows it unlocked, which it is.
  - `[false]` `[reject]` (intent H) The WE1 test also asserts no tax — adds to the AC, contradicts nothing.

### 2026-12-10 — Etter merge (/code-review)
- A review of #376 after it was merged; each finding checked against the code on `main` and fixed on `fiks/review-etter-merge`.
- findings:
  - `[medium]` `[patch]` Etter merge (/code-review, 2026-12-10): in June the quit and job-offer previews on /jobb show July as if the summer job taken didn't exist (quitting reads «0 kr igjen» though July pays 16 728 kr). `preview()` takes the summer job taken for next month (`summer_for(work, month + 1)`) and adds its pay and twelfths, cut to the room the job's hours under the change leave (`summer.room_beside`, the cut `room_twelfths` and July's income step make), as `_summer_offer` already counts the job's hours. The earlier reject («unreachable in v1») was about the offer cutting the summer job; the quit preview is reachable with the 10 h job. Test: the quit preview (4 182 kr left), the 10 h offer (5 692 kr), and the cut at 30 h and 40 h.
  - `[low]` `[patch]` Etter merge (/code-review, 2026-12-10): `_work_ok` lets `summer_job_hours` exceed the monthly cap of a July it can be taken for (the earlier reject: «extra config checks guard nothing a config has»). The check now refuses hours over the cap of each July after an offer month (weekly limit × 52 // 12, the school limit when July is month 18 or earlier), so with no other job the summer job is never cut. Tests: 174 h, and an offer in month 17 (July 18, 52 h).

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports` -- clean
- `cd backend && uv run pytest app/features/work app/features/phone app/shared -n auto` -- pass
- `cd backend && uv run pytest tests/test_kernel.py tests/test_content_check.py tests/test_content_loader.py tests/test_openapi.py` (scratch DB, dropped after) -- pass
- `cd backend && uv run python -m app.cli content check` -- 0 errors
- `cd frontend && npm run api:check && npm run typecheck && npm run lint && npm run format:check && npx vitest run src/features/work "src/app/(start)/jobb" "src/app/(start)/mobil"` -- pass

## Auto Run Result

**Status:** done (2026-12-10): implemented, reviewed, review patches applied, committed on `story/6.4-sommerjobb`.

**Built:** the summer job in the `work` slice: `take_job{option: "summer_job"}` in an offer month (`unlocks.offered_now`: 18, 30, 42), `SummerJob` in `work.summer_jobs`, July's income step paying it beside the running job, cut to the 173 h cap the job's hours leave (each pay rounded on its own, one `receive` and one `WageRecord`), cancelled at 0 h with a note (`work.summer` row on Hjem and the summer card); the derived flag `has_summer_job`; the job view's summer offer (terms, `cut_text`, July preview, `summer.cap_full` lock) and summer card (`JobPart.summer`); `take_option` and the bank leave the summer job to `take_job`; config `summer_job_hours` (120); T-290–T-294 in both libraries, placeholder `hours`; v1 M-022 and `options/summer_job.yaml` (offer gate 4 of 8); frontend: the summer card on `/jobb`, `cut_text` on the offer card, M-022's thread answer.

**Files (main):** `backend/app/features/work/engine/{summer.py (new: cap maths, take branch), section.py, income.py, jobs.py, facts.py, hours.py, view.py}`, `contrib.py`; `backend/app/shared/engine/{content_model.py, facts.py, unlocks.py}`; `backend/app/features/phone/engine/options.py`; tests `work/tests/test_summer.py` (new), `phone/tests/test_options.py`, `tests/{test_kernel,test_content_check,test_game_api}.py`; content configs, texts, lists, M-022, item; goldens (`kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts`, nine `ci-*.json`); frontend `JobOffer.tsx`, `jobb/Job.tsx` (+ test, CSS), `mobil/PhoneStatus.tsx`; docs (spine, PRD addendum, EXPERIENCE, epics «As built», `deferred-work.md`, `epic-6-context.md`, `sprint-status.yaml`).

**Review findings:** 32 (high 0, medium 0, low 24, false 8). Patched 8 entries (all low): the pending summer card's cut/cap-full status, the thread's status line for a cut or cancelled summer job, `focusSummer`'s fallback, an earlier-year thread test, T-292 without «plass», M-022's neutral text, the July wage-chip test, `epic-6-context.md`. Deferred 1 (low): the lock-order test. Rejected 23, each with its reason in the Review Triage Log (lock order fixed by the Intent; cases unreachable in v1 before 6.6; rule 8 counts summer pay; reviewer readings the Intent already settles).

**Follow-up review:** not recommended (no high and no medium entry patched; patched: low 8).

**Verified:** backend `ruff check`, `ruff format --check`, `lint-imports` (4 kept), `content check` (0 errors), `pytest app/features/work app/features/phone app/shared` (763 passed after the patches); DB-backed against a scratch database (dropped after): `test_kernel`, `test_content_check`, `test_content_loader` (counts `WORK_TEXTS`, so its list needed no edit), `test_openapi`, `test_seed`, `test_game_api`, `test_messages`, `test_explain`, `test_costs`, `test_savings_cover`, `test_year_end`, `test_replay`, `test_bsu`, `test_schema` — pass; frontend `api:check`, `typecheck`, `lint`, `format:check`, Vitest on `features/work`, `/jobb`, `/mobil`, `/hjem` (112 passed). `frontend/e2e/*.spec.ts` holds none of the changed texts, so no e2e change. Not run: the whole backend suite, Playwright (CI).

**Residual risks:** all game texts and the chrome lines «Du har tatt sommerjobben.», «Betalt i juli.» are drafts for the group; the cut and cancel cases are reachable in v1 only once 6.6 adds raised hours and extra shifts (6.6 owns the warning before a cut and the extra shifts in it); test-v1 has no summer message, so the CI seeds never show it.

**Merge of main (c00e97b: #373 Story 4.4, #374 Story 6.5, #375 Story 4.6), 2026-12-10:** four files conflicted. `kernel_order.txt` keeps both facts (`has_summer_job` 72, 4.4's `ending` 80); `content_model.py` keeps 6.4's `work` keys and placeholders beside 4.4's `ending` kind; the spine is merged word by word (6.4's notes and 4.4/4.6's edits on the same lines); `sprint-status.yaml` takes main's (6.3 and 6.5 `done`, 4.6 untouched) with 6.4 `review`. Regenerated against a scratch database (dropped after): `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts` and the nine view fixtures — all equal to the merged files. Verified after the merge: backend `ruff`, `lint-imports` (4 kept), `content check` (0 errors), `pytest app` (1 609 passed), DB-backed `test_kernel`, `test_content_check`, `test_content_loader`, `test_openapi`, `test_seed`, `test_game_api`, `test_messages`, `test_explain`, `test_ending`, `test_new_life`, `test_year_end`, `test_bsu`, `test_schema`, `test_replay`, `test_costs` (479 passed); frontend `api:check`, `typecheck`, `lint`, `format:check`, Vitest (62 files, 803 tests).
