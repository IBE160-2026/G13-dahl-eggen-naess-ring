---
title: 'Story 4.4: Reach one of four endings at 20'
type: 'feature'
created: '2026-12-10'
baseline_commit: '3e6960a0518a6976fcbf9fbfc4953c7a5e0133b5'
status: 'done'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-4-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-3-6-see-how-close-i-am-to-my-life-goal.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** After month 60 the life only turns `completed` and the hub shows a stand-in line («Livet ditt er ferdig. Slutten kommer snart.»): no ending is chosen, rule 8's month-end triggers are never kept, so the loss rule can't be checked, and the playtest record's `ending` stays null (#299) (FR-41, FR-9a, FR-10, FR-43, FR-49, FR-50; rules 2, 8, 12, 13; worked examples 11 and 18; NFR-2, NFR-8; AD-4, AD-13, AD-15, AD-16, AD-17, AD-21; UX-DR21, UX-DR34).

**Approach:** A kernel `triggers.py` evaluates the rule 8 triggers that exist (below zero) at each month end and keeps the last two month-ends; `year` registers the `ending` slot handler, which picks one of four endings from those two month-ends, `state.goal_result` and the ending wellbeing, and stores it in a new `year` section; the view's `year.ending` feeds a full-screen ending gate (surface 25).

**Decisions:**
- **Rule 8 (`shared/engine/triggers.py`):** `Trigger = Literal["below_zero", "missed_minimum", "debt"]`, in rule 8's urgency order. `true_triggers(state, facts, config)` returns the true ones: `below_zero` when the current account is below 0; `missed_minimum` and `debt` are always false until Epic 7 adds the card and loans (rule 8's debt is 0 without them, below the NOK 5,000 floor). Kernel step `triggers` in the continue phase after `december_bsu`, before `close_month` (the spine's order), writes the kernel section `triggers` (`TriggersSection`, order `CORE + 9`, all defaulted): `previous` and `latest`, each `MonthEndTriggers{month, true: tuple[Trigger, ...]} | None`. `loss_triggers(state)` = the triggers true in both the month-59 and month-60 records; `new_at_last(state)` = true at 60 and not at 59. A document stored before 4.4 has no month-59 record, so it can't be a loss (only development data).
- **The ending (`year/engine/ending.py`, pure):** `EndingKind = Literal["loss", "real_win", "hollow_win", "not_reached"]`. `decide(loss, reached, wellbeing, threshold)` checks in FR-41's order: loss if any loss trigger; real win if reached and wellbeing ≥ threshold; hollow win if reached; else not reached. Ending wellbeing is `wellbeing.average_from_19(state)` (rule 2, months 19-60); None (no month from 19 stored) counts as below the threshold. `reached` comes from `goals.goal_result(state)`; when it is None (a life completed before 3.6, or no goal) `goals.check` runs on read, and no goal is not reached. `ending_for(state, facts, config) → EndingRecord{kind, wellbeing, threshold, reached, loss_triggers, new_at_60}`.
- **Storage:** `year` gets the state section `year` (`YearSection{ending: EndingRecord | None = None}`) and the `ending` slot handler (order 10) that stores `ending_for(...)`. A completed life with no stored ending (completed before 4.4) gets it from `ending_for` on read in the view. `year` provides the fact `ending` (`EndingKind | None`, declared in `facts.py`).
- **Playtest record (#299):** the action that completes the playthrough sets `PlaythroughEntry.ending` (already defaulted to None) from the fact `ending`, beside `net_savings_at_20`; no new field. The AC is added to 4.4 in `epics.md`.
- **View (`YearPart.ending`, non-null exactly when the life is `completed`):** `EndingView{kind, heading, lead, scene: SceneView, scene_art: "glad" | "selfie", facts: [EndingFact], note: str | None}`. `scene_art` is glad for a real win and not reached, selfie for a hollow win and loss (mockup). Marker «20 år» (`LIFE_AGE`). Facts `EndingFact{id, label, sub, text, band}`: `goal` (only with a goal): label from money's texts (`goal.saved` goal 1, `goal.lowest` with `format_month(49, open_month=61)` goal 2, `goal.available` goal 3), text `format_kroner(measure)`, sub «Livsmålet var <target>» for goals 1-2, «Opplevelsen ble kjøpt» / «… ble ikke kjøpt» for goal 3; `wellbeing`: «Trivsel i snitt», sub «Trivselsmålet var <threshold>», text «61 · Det gikk bra» (past-tense status by `band`), `band`; `debt`: money's `goal.debt`, `format_kroner(debt)`. `note` names a trigger first true at the end of month 60 (`note.below_zero`; the other triggers' notes come with Epic 7). Loss's lead reflects wellbeing: `lead.loss_good` at or above the threshold, else `lead.loss_bad`.
- **Texts:** T-360–T-379 (reserved on #294), new kind `ending`: `heading.{loss,real_win,hollow_win,not_reached}`, `lead.{real_win,hollow_win,not_reached,loss_good,loss_bad}`, `scene_alt.{glad,serious}`, `fact.target` («Livsmålet var {amount}»), `fact.bought`, `fact.not_bought`, `fact.wellbeing`, `fact.threshold` («Trivselsmålet var {threshold}»), `status.{good,warn,bad}` («Det gikk bra», «Helt ok», «Tungt»), `note.below_zero`. Drafts the group may polish.
- **Frontend:** `gateFor` gets `ending` right after the start screens (the spine's order), full-screen (no tabs, `GateTop` keeps «Meny»). `EndingScreen` in `features/year`. **«Spill på nytt»** is a `LockedButton` with the reason «Du kan starte et nytt liv snart.»: the server refuses a start while a row exists until Story 4.6 builds play-again, so a live button would end in a 409. 4.6 turns it into the button that sets `playAgain`.

## Boundaries & Constraints

**Always:**
- `year` imports only `app.shared`; `triggers.py` reads ledger balances (and facts/config for Epic 7) and `ledger.py` never calls it. Every text and figure comes from the engine (AD-13); the frontend lays them out.
- Every registration and section updates `kernel_order.txt` and `state_schema.json`; each text goes into both libraries and both fixture files; `openapi.json`, `schema.d.ts` and the CI view fixtures are regenerated.
- One test per end state plus both boundaries (worked example 18 a, c-f, i, i2, j, k, k2), and the loss-rule cases on prepared trigger records.

**Never:**
- Crises, crisis months, cooldowns, the month-60 warning or the card/loan triggers' real evaluation (Epic 7); the three choices (4.5); the play-again or end-early actions (4.6); seeded users near each ending (10.5); a `STATE_SCHEMA` bump; 5.4's code beyond reading `experience_bought`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| 18a loss | below 0 at end of 59 and 60, net 120 000, wb 70 | loss, lead `loss_good` | N/A |
| 18b loss | trigger at 59 and 60, wb 30 | loss, lead `loss_bad` | N/A |
| 18c | no trigger, net 100 000 exactly, wb 62 | real win | N/A |
| 18d/e | net 112 000, months 19-60 sum 2 079 / 2 078 | real win (50) / hollow win (49) | N/A |
| 18f | net 99 999, wb 80 | not reached | N/A |
| 18i/i2 | goal 2, lowest 30 000 / 29 999, no debt | real win / not reached | N/A |
| 18j/k/k2 | goal 3 bought (5.4 option), available 1 000, wb 66 / wb 29 / not bought, 200 000 | real win / hollow / not reached | N/A |
| New at 60 | below 0 only at end of 60 | not a loss; `note` names it | N/A |
| Example 11 | `missed_minimum` at 58 and 59, none at 60 | not a loss | N/A |
| Skipped crisis | `below_zero` at 59, crisis skipped, `below_zero` at 60 | loss (only the two month-ends count) | N/A |
| Other trigger | `missed_minimum` at 59, `below_zero` only at 60 | not a loss | N/A |
| Old document | completed life without `year` section or `goal_result` | ending computed on read | N/A |

</intent-contract>

## Code Map

- `backend/app/shared/engine/kernel.py:80-124` -- `KERNEL_SECTIONS` gains `("triggers", TriggersSection, CORE_SECTION_ORDER + 9)`; `MONTH_STEPS` gains `(CONTINUE, KERNEL_STEP, "triggers")` after `december_bsu`; fix the comment at :94-104.
- `backend/app/shared/engine/pipeline.py:99-111` -- `_kernel_step` runs `triggers` with `ctx.facts`, `ctx.config`; docstring.
- `backend/app/shared/engine/goals.py` -- reuse `goal_result`, `check`, `debt`; read only.
- `backend/app/shared/engine/wellbeing.py:322-345` -- reuse `band`, `average_from_19`.
- `backend/app/shared/engine/facts.py:47-95` -- declare `ending`.
- `backend/app/shared/engine/content_model.py:1140-1154, 1290-1530` -- `"ending"` in `TextKind`, `REQUIRED_TEXT_KEYS`, `TEXT_KIND_PLACEHOLDERS` (`amount`, `threshold`), `TEXT_KEY_PLACEHOLDERS`; the module docstring's kind list.
- `backend/app/features/year/{contrib.py,engine/view.py}` -- section, slot handler, fact, `YearPart.ending`; `LIFE_AGE`, `_text` patterns; the money labels via `library.text("money", "goal.saved")` (as `money` reads `start` texts).
- `backend/app/features/playtest/records.py:72-158, 200-235` -- `updated(..., ending=...)`, set on completion; docstring.
- `backend/app/shared/tests/test_goals.py:62-125` -- the stub-kernel pattern; `backend/tests/test_goals.py:36-75` -- the real-kernel set-up (`_set_up`, `_money`, `_at`).
- `backend/app/features/phone/engine/options.py:129,292` -- `experience_bought` = a `ChoicesSection` record of kind `option` for `experience`.
- `backend/app/shared/tests/engine_fixtures.py:312`, `backend/tests/content_fixtures.py` -- test texts. `content/library/{v1,test-v1}/texts/T-360..T-379.yaml` (format of `T-230.yaml`).
- `backend/tests/{kernel_order.txt,state_schema.json}` (`uv run python -m tests.test_kernel`), `openapi.json`, `frontend/src/shared/test/fixtures/views/ci-*.json` (`python -m app.cli dump-view-fixtures` on a scratch DB).
- `frontend/src/shared/gates/gateFor.ts`, `app/(start)/hjem/HjemStatus.tsx` -- the gate, title = heading, key `ending`. `features/year/RecapScreen.tsx` -- the full-screen layout and facts card to copy; `shared/ui/LockedButton`, `features/life/WellbeingTile.module.css:83-155` -- band pill/dot tokens.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/shared/engine/{triggers,kernel,pipeline,facts}.py` + `shared/tests/test_triggers.py` -- rule 8 for below zero, the section, the step, the loss helpers; tests incl. a month-loop run on a test kernel and a pre-4.4 document.
- [x] `content_model.py`, both fixture files, `content/library/*/texts/T-360..T-379.yaml` -- the `ending` texts.
- [x] `backend/app/features/year/{engine/ending.py,engine/view.py,contrib.py}` + `year/tests/test_ending.py` -- decide, store, view, fact; every matrix row.
- [x] `backend/tests/test_ending.py` -- real kernel and v1 words: month 60's continue stores the ending; goal 3 via 5.4's taken option.
- [x] `backend/app/features/playtest/records.py` + tests -- `ending` on completion.
- [x] golden files, `openapi.json`, `schema.d.ts`, view fixtures.
- [x] `frontend/src/features/year/{EndingScreen.tsx,EndingScreen.module.css,EndingScreen.test.tsx}`, `gateFor.ts(+test)`, `HjemStatus.tsx(+test)` -- the gate.
- [x] Docs: `ARCHITECTURE-SPINE.md` (triggers section/step, `year` section, `ending` fact, read-time fallback), `EXPERIENCE.md` (the completed-hub row superseded; the locked «Spill på nytt» until 4.6), `epics.md` (4.4's #299 AC and a Built note), `deferred-work.md` (3.6's 4.4 item done), `sprint-status.yaml` (4.4 → review).

**Acceptance Criteria:**
- Given a goal-1 life at month 60 with net savings 100 000 and wellbeing averaging 62, when the player continues, then the life is `completed`, `year.ending.kind` is `real_win`, and `/hjem` shows the full-screen ending: the mirror with the player's look, the heading «Du klarte målet» and its lead, the facts «Spart 100 000 kr / Livsmålet var 100 000 kr», «Trivsel i snitt 62 · Det gikk bra», «Gjeld 0 kr», «Meny» and a locked «Spill på nytt».
- Given a goal-not-reached ending, when it shows, then its lead gives general advice and no text calls it a failure (NFR-8).
- Given a playtest record, when the completing continue is applied, then the entry's `ending` holds the ending's kind.

## Spec Change Log

- 2026-12-10, orders: `year`'s section `year` takes order 60 (after `life` 20 and `money` 30, leaving room for Epic 6's slices), the `ending` slot handler 10, and the fact `ending` 70 (after `phone`'s 60). avgjort uten menneske 2026-12-10
- 2026-12-10, merge of main (#372, Story 6.3): `work` took fact orders 65-70, so the fact `ending` moves to 80; the section `year` (60, after `work` 40) and the slot handler (10) don't collide. 6.3's `/jobb` uses `FULL_SCREEN_GATES` too, so it sends a completed life to `/hjem` like `/penger`, `/aaret` and `/mobil`; its finished-life lock test now shows ci-ferdig's job part on an active view, and a redirect test is added. `test_content_loader` counts the ending's 20 texts. avgjort uten menneske 2026-12-10
- 2026-12-10, `goals.debt` and the debt fact: the debt row reads `state.goal_result.debt` (epics' AC: «saved and debt from `state.goal_result`»), falling back to `goals.debt(state)` with no goal; both are 0 until Epic 7. avgjort uten menneske 2026-12-10
- 2026-12-10, the wellbeing fact's text «62 · Det gikk bra» is joined in the engine from the figure and the `status.<band>` text (the mockup's pill); the join is layout, not a word, so it is no text. With no month from 19 stored (only development data), the wellbeing fact is left out rather than shown with no figure, and the ending counts it as below the threshold, as the intent says. avgjort uten menneske 2026-12-10
- 2026-12-10, goal 2's label: `format_month(49, open_month=61, start_year=config.start_year)`, so the ending always names the year («Lavest fra januar 2030»); the intent's call left out `start_year`, without which the year would be missing. avgjort uten menneske 2026-12-10
- 2026-12-10, layout: the mirror comes before the h1, as in the mockup's `ending()` (the recap has it after). The facts card's sub line sits under its label as a `<small>`, the wellbeing value is DESIGN's status pill with its dot hidden from screen readers. avgjort uten menneske 2026-12-10
- 2026-12-10, the ending is in `FULL_SCREEN_GATES`, as the spine (AD-17 «Two kinds of gate») and the epic context say: only `/meny`, `/om-tallene` and `/personvern` stay reachable, so `/penger`, `/aaret` and `/mobil` now send a completed life to `/hjem`. Three tests that showed a completed life's bank or year now check that redirect; the bank's locked rendering for a finished life is tested with ci-ferdig's bank part on an active view. A completed view without `year.ending` falls back to the hub and its `completed` text. avgjort uten menneske 2026-12-10
- 2026-12-10, texts: the leads are written per ending, not per goal (the mockup's are goal 1's), and the goal-not-reached lead gives general advice («Litt fast sparing hver måned gjør store mål lettere å nå.»); a real-kernel test checks no failure word in its heading or lead (NFR-8). avgjort uten menneske 2026-12-10
- 2026-12-10, worked example 18a on the real kernel: with NOK 120,400 in savings, Story 3.4's automatic transfer covers month 60's costs, so the current account is no longer below 0 at month 60's end. The real-kernel loss test starts from a current account at −400 with no savings; 18a as written (and 18b, the skipped crisis, the other trigger) is tested on prepared trigger records in `year/tests/test_ending.py`, as the intent's matrix asks. avgjort uten menneske 2026-12-10

## Review Triage Log

### 2026-12-10 — Review pass
- Triage decisions: avgjort uten menneske 2026-12-10 (no frozen-block disagreement was found).
- verdicts: 28 findings — high 0, medium 0, low 17, false 11, maybe-false 0
- findings:
  - `[low]` `[patch]` (verification-gap) The ending's mirror is never checked to wear the player's look (AC, FR-10) — 888f6b1: `EndingScreen.test.tsx` asserts `--sc-hoodie` = `var(--sc-look-4-hoodie)` on ci-ferdig's ending.
  - `[low]` `[patch]` (blind) The spine says the ending view carries age 20 and year `start_year + 5`; `EndingView` has only the «20 år» marker — 888f6b1: the spine sentence now says what is built and why (surface 25 shows no year). Fields would add API surface for nothing shown.
  - `[low]` `[patch]` (blind) The spine lists the ending average among the `{value, band}` figures; the ending's wellbeing is an `EndingFact` with joined text and `band` — 888f6b1: the spine records the shape built (Story 4.4 note).
  - `[low]` `[patch]` (blind) A fact's label and sub line run together («SpartLivsmålet var …») for screen readers — 888f6b1: a space before the `<small>`, test updated.
  - `[low]` `[reject]` (blind) Only the first new trigger can be named (`note: str | None`) — only `below_zero` exists until Epic 7; a list is new API surface for a case that can't occur yet. Epic 7 widens it with its triggers' notes.
  - `[low]` `[reject]` (blind) The loss ending never names its cause — with `below_zero` the only trigger, the generic loss leads are exact; per-trigger loss texts belong with Epic 7's triggers.
  - `[low]` `[patch]` (blind) `triggers.record_month_end` and `goals.record_month_end` share a name — 888f6b1: renamed `record_triggers` in code, docstrings and tests.
  - `[false]` `[reject]` (blind) The spec's frontend command skips `YearStatus`, `PhoneStatus` and `BankStatus` tests — the verification run used `src/app/(start)`, which runs all three (510 passed); and a fix that edits this spec is out of triage.
  - `[low]` `[reject]` (blind) No Playwright or axe check for surface 25 — the e2e stack has no seeded users and no spec reaches month 60 (checked `frontend/e2e/`); playing 60 months in a browser is beyond this story; Vitest covers the gate, focus, title and the redirects.
  - `[low]` `[reject]` (blind) Frontend tests cover few ending kinds; the real-kernel loss test doesn't assert lead or note — ci-ferdig is a loss (selfie, bad band) and the backend stub tests assert every kind's lead, art and note; more cases add no new path.
  - `[low]` `[reject]` (blind) The pill and dot CSS is copied from `WellbeingTile.module.css` — a shared component is a refactor beyond a direct correction; both use the same tokens.
  - `[false]` `[reject]` (blind) The `epic-4-context.md` rewrite drops rules 4.5/4.6 need — the file is regenerated from the planning docs by this workflow when they change (they had); the recap and play-again rules it summarized live in the spine, which 4.5/4.6 read, and the new context keeps the `playAgain` gate rules.
  - `[low]` `[patch]` (blind) The edited 10.1 note in `epics.md` contradicts itself («stay null (both filled …)») — 888f6b1: reworded to say both are set by the completing action since 3.6 and 4.4.
  - `[low]` `[reject]` (blind) `updated(..., ending=None)` should be required — the one production caller (`on_action`) passes it; making it required changes every existing test call for no reachable bug.
  - `[low]` `[patch]` (blind) «Opplevelsen er kjøpt» is present tense among past-tense lines — 888f6b1: T-372 reads «Opplevelsen ble kjøpt» in both libraries; test and EXPERIENCE row updated.
  - `[low]` `[reject]` (edge) Goal 2's label «Lavest fra januar 2030» with a partial window or a pre-3.6 life (no lowest) — only development data reaches either (3.6 rejected the same on the card); a label branch is more than a direct correction.
  - `[false]` `[reject]` (edge) A completed view with `year.ending` null shows the hub with tabs while `/penger` redirects — `build_year` gives `ending` for every completed life (stored, or worked out on read); it is null only with no state, library or config, when the view has no `year` at all.
  - `[low]` `[patch]` (edge) «A document stored before 4.4 has no month-59 record» is true only for one stored in month 60 — 888f6b1: `triggers.py` and the spine say «stored before Story 4.4 in month 60»; the frozen intent's sentence is left as is.
  - `[false]` `[reject]` (intent) The loss-rule ACs are tested only on prepared trigger records — the AC itself says «these loss-rule tests use prepared states until crises exist (Epic 7)»; the real-kernel loss test also runs months 59→60.
  - `[false]` `[reject]` (intent) Worked example 18a isn't a loss on the real kernel — the example's −400 kr at both month-ends with 120 000 kr net savings is consistent when the savings sit in the BSU (no automatic cover); it is tested as written on prepared records, and the real-kernel test uses a state rule 8 keeps true.
  - `[low]` `[patch]` (intent) The real-kernel «first true at 60» test has no month-59 record, so no-loss follows from the missing record — 888f6b1: the test prepares a month-59 record with no trigger true.
  - `[low]` `[reject]` (intent) The wellbeing boundary (49.5 → 50) is tested only on the stub kernel — the real kernel uses the same `average_from_19` and `decide`; the stub test sets the 42 months' scores exactly.
  - `[false]` `[reject]` (intent) The three-goals AC's debt, BSU and month-56 parts aren't exercised — they are Story 3.6's `goals.check` (BSU excluded from the buffer, tested there) and 5.4's purchase window; debt is 0 until Epic 7. 4.4 reads `goal_result`.
  - `[false]` `[reject]` (intent) No e2e plays through to the ending — same as the blind e2e finding.
  - `[false]` `[reject]` (intent) «Spill på nytt» is locked — a decision in this spec: the server refuses a start while the row exists until Story 4.6; the button is present (UX-DR34) and 4.6 makes it set `playAgain`.
  - `[false]` `[reject]` (intent) «Helt ok» and «Tungt» aren't grammatically past tense — they are EXPERIENCE's words for the ending exactly («Det gikk bra» / «Helt ok» / «Tungt»).
  - `[false]` `[reject]` (intent) The ending redirects `/penger`, `/aaret` and `/mobil` — the spine makes the ending a full-screen gate with only `/meny`, `/om-tallene` and `/personvern` reachable; the AC asks only that the menu stays reachable.
  - `[false]` `[reject]` (intent) The #299 AC and the read-time fallback go beyond the intent — #299 asks 4.4 to fill the record's ending, and 3.6 deferred the missing `goal_result` to 4.4; both are recorded in `epics.md` and `deferred-work.md`.

### 2026-12-10 — Etter merge (/code-review)
- A review of #373 after it was merged; fixed on `fiks/review-etter-merge`.
- findings:
  - `[low]` `[patch]` (doc) Etter merge (/code-review, 2026-12-10): the Intent's View line still said «Opplevelsen er kjøpt», but the review patch 888f6b1 changed T-372 to «Opplevelsen ble kjøpt» (past tense, as the other lines). The Intent now quotes the text the code and both libraries have; no behaviour changes.

## Design Notes

Keeping only the last two month-end records is enough for the loss rule and for Epic 7's «next month is a crisis month» (the latest record); the ending reads them by month number, so a record from an earlier month never counts as 59's.

## Verification

**Commands:**
- `cd backend && uv run pytest -q app/shared app/features/year app/features/playtest app/features/money tests/test_kernel.py tests/test_content_check.py tests/test_goals.py tests/test_ending.py && uv run ruff check . && uv run ruff format --check . && uv run lint-imports && uv run python -m app.cli content check` -- expected: all pass (`test_playtest_export` excluded, #340).
- Against a scratch DB on `lifemode-db-1`: `tests/test_openapi.py tests/test_seed.py tests/test_playtest_records.py tests/test_year_end.py tests/test_recap.py` and `dump-view-fixtures` -- expected: pass.
- `cd frontend && npm run typecheck && npm run lint && npm run format:check && npx vitest run src/features/year src/shared "src/app/(start)/hjem" && npm run api:check` -- expected: all pass.

**Working rules for this run:**
- Work only in the worktree `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe\.claude\worktrees\story-4.4` (branch `story/4.4-fire-avslutninger`, made from Story 5.4's branch), with absolute paths. Never touch the main checkout or other worktrees. Story track A builds Epic 6 (wages, tax) in parallel: keep out of the `work` slice and the tax step. Don't change 5.4's code beyond reading `experience_bought`.
- Commit after each Execution task, so nothing is lost; the spec file goes in with the code. Messages start `Story 4.4: ` with a short Norwegian description and end with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Never push, open a PR or merge.
- Run only the tests this story touches (the commands above). No docker compose, Playwright or full suite. `test_playtest_export` fails on Windows (#340): ignore it. A missing `.env` is fine.
- Postgres tests, `openapi.json` and the view fixtures: a scratch database on the running `lifemode-db-1` container (127.0.0.1:55432; read its credentials from `docker inspect lifemode-db-1`), created for this run (e.g. `lifemode_s44`) and dropped after with its `_test*` databases, never the dev database `lifemode`. Look at how `backend/tests/conftest.py` and `app.cli` pick their database URL before running. If that takes more than a few minutes, leave those tests to CI and say so.
- Decide open questions yourself from the PRD, spine, UX and ruleset, and record each choice and why in the Spec Change Log (dated 2026-12-10, «avgjort uten menneske 2026-12-10»). Don't stop for questions. Don't edit the `<intent-contract>` block.

**E2E check (2026-12-10, after the coordinator's note):** `frontend/e2e/*.spec.ts` was searched for month 60, `completed`, the hub's completed text and the ending: no spec reaches month 60 (the stack has no seeded users; the deepest flow stops at December's year end), so no e2e expectation changes with 4.4.

## Auto Run Result

Status: done

**Summary.** Rule 8's month-end triggers are kept in a new kernel section `triggers` (kernel step `triggers` before `close_month`; only `below_zero` is evaluated until Epic 7), and after month 60 `year`'s `ending` slot handler stores one of four endings in `year`'s new section, checked in FR-41's order from the month-59 and month-60 records, `state.goal_result` and the ending wellbeing (months 19-60, rule 2). A life completed before 4.4 (or 3.6) gets its ending worked out on read. The view's `year.ending` feeds a full-screen ending gate (surface 25): the mirror with the player's look and «20 år», heading and lead (a loss's lead by wellbeing; goal not reached gives advice), the facts card (the goal's measure against the livsmål, wellbeing «62 · Det gikk bra» against the trivselsmål, debt), a note for a trigger first true at month 60, «Meny», and a locked «Spill på nytt» until Story 4.6. The playtest record stores the ending when the life completes (#299, fact `ending`).

**Files changed (main ones).**
- `backend/app/shared/engine/{triggers,kernel,pipeline,facts,content_model}.py` — rule 8, the section and step, the `ending` fact and text kind.
- `backend/app/features/year/{engine/ending.py,engine/view.py,contrib.py}` — decide/store/read the ending, `EndingView`.
- `backend/app/features/playtest/records.py` — `ending` on completion.
- `content/library/{v1,test-v1}/texts/T-360..T-379.yaml`, both fixture files.
- Tests: `shared/tests/test_triggers.py`, `year/tests/test_ending.py`, `tests/test_ending.py`, `playtest/tests/test_records.py`, `tests/test_playtest_records.py`; golden `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts`, the 10 view fixtures.
- `frontend/src/features/year/EndingScreen.{tsx,module.css,test.tsx}`, `shared/gates/gateFor.ts`, `app/(start)/hjem/HjemStatus.tsx`, and the redirect tests in `aaret`, `mobil`, `penger`.
- Docs: `ARCHITECTURE-SPINE.md`, `EXPERIENCE.md`, `epics.md` (#299 AC, Built note, 10.1 note), `deferred-work.md`, `epic-4-context.md` (recompiled), `sprint-status.yaml` (4.4 → review).

**Review.** 28 findings: 9 patched (all low; 888f6b1), 0 deferred, 19 rejected (11 false, 8 low) with reasons in the Review Triage Log. No frozen-block disagreement.

**Follow-up review recommended:** false — only low entries were patched (tests, docs, a rename, a space and a text).

**Verification.** Backend: the spec's pytest set → 1174 passed; `ruff check`, `ruff format --check`, `lint-imports`, `content check` pass. On a scratch database (`lifemode_s44`, created and dropped by the implementer): `test_openapi`, `test_seed`, `test_playtest_records`, `test_year_end`, `test_recap`, `test_goals`, `test_game_api`, `test_isolation` passed, and the view fixtures were dumped there. Frontend: `typecheck`, `lint`, `format:check`, `api:check` and Vitest on `features/year`, `shared` and `app/(start)` (510 passed). Not run: Playwright, the full suite (CI).

**Residual risks.** The T-360–T-379 texts are drafts. `kernel_order.txt`, `state_schema.json` and the view fixtures may conflict with Epic 6's branch at merge (regenerate). «Spill på nytt» stays locked until 4.6. The card and loan triggers and their notes wait for Epic 7.

