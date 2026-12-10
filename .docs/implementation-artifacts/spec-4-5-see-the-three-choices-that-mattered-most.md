---
title: 'Story 4.5: See the three choices that mattered most'
type: 'feature'
created: '2026-12-10'
baseline_commit: '5df027d9a2c8dd1b8f890e4ef4d4788f9211ebe4'
status: 'in-progress'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-4-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-4-4-reach-one-of-four-endings-at-20.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** The ending (surface 25, Story 4.4) shows how the life went but not which choices mattered: no ranking by kroner effect, no hollow-win wellbeing entry, and no «if you had chosen differently» line (FR-42, FR-39, FR-36, FR-19; NFR-4, NFR-8; AD-9, AD-13, AD-21; UX-DR34; rules 2 and 12; worked example 28; disclosure D15).

**Approach:** A pure `year/engine/choices.py` ranks the ledger's per-choice money totals (event and open-option records, and activity groups of two or more by kind), adds the hollow-win entry from the wellbeing totals (a choice, an activity group, or else the largest rule-12 row), and builds each entry's FR-39 line and tip from the pinned library and config. The view's `year.ending.choices` feeds a «Valgene som betydde mest» list of expandable rows on `EndingScreen`.

**Decisions:**
- **Kroner effect** = `ledger.choice_money[choice:<seq>]` (in − out + earned − charged, AD-9; transfers, loans and debt payments never count). Ranked: records of kind `event` or `option` with a non-zero total, and each activity group. Sort by `abs(effect)` descending, ties by (month, seq) of the record (a group: its first record). Top three; fewer when fewer have an effect.
- **Activity groups (prepared states until 6.2):** `ChoiceKind` gains `"activity"` and `ChoiceRecord` a defaulted `activity_kind: str | None = None` (the activity's kind, FR-42 groups by it; Story 6.2 records them). Records of one `activity_kind`, two or more, form one entry with the summed total; one alone is never an entry. Its title is the kind's name from a new defaulted `lists.activity_kinds: [{id, name}]` (6.1 fills it; the id is the fallback). An activity has no continuing effect, so its cost = `−money − interest charged`.
- **Interest per choice:** `LedgerSection` gains a defaulted `choice_interest: dict[str, int]`, each choice's share of `interest/charged` (written beside `choice_money`). FR-39's debt-cost line reads it (prepared states until Epic 7).
- **Wellbeing effect** of a choice = `w.social × social − w.calm × stress` of its `wellbeing.choice_totals` (the goal's rule 12 weights, exact); a group sums its records. **Rule rows:** `rule12` reports each row's change (`Rule12Result.rows`), and `apply_month` keeps a defaulted `WellbeingSection.rule_totals` by row name (`spending`, `debt_interest`, `free_time`, `social_low`, `postponed_instalment`, `crisis`, `fall`), FR-36's «a wellbeing change links to a rule».
- **Hollow win:** the choice or group (never a lone activity) with the most negative wellbeing effect, ties earliest; if it isn't in the list it takes third place (replacing the third, or appended when fewer than three). If no choice lowered wellbeing, the rule among `free_time`, `spending`, `social_low` (the ones with texts; Epic 7 adds its rows' texts) with the most negative weighted total takes that place; if none, nothing is added.
- **Line (FR-39), first that applies:** (1) **debt cost** when `choice_interest > 0`: `line.debt`; (2) **money kept** when the direct kroner effects differ: the compared option is the one in the same event whose direct effect differs most from the chosen one's (ties: listed first); `diff = other − chosen`, grown with savings interest month by month (rule 2: `round_half_up(a × rate / 12)` each month from the month after the choice to 60); `line.more` when `diff > 0`, `line.less` when `< 0`, amount positive. An open option compares with not taking it (`line.skipped`). (3) otherwise `line.none` plus `line.wellbeing` with the weighted wellbeing difference to the compared option when it isn't 0. A group: `line.group` with Σ each cost grown from its month + its interest charged, then `line.group_wellbeing` with its summed effect. A rule entry: `rule.<row>`. No line re-runs months.
- **Direct kroner effect:** gift option `−spent` of the stored gift (draw store `1:pengegave:start`; only options `eligible_for` it are compared); event option Σ `money()` of its typed effects (a monthly cost is 0 at the pick); open option `−price` (FR-18 row) + Σ its effects' `money()`.
- **Tip (FR-42 texts):** an event option's own `ending_text` if set; else `tip.<mechanism>_<sign>` of the event's first mechanism, sign `cost` when the effect is negative and `gain` when positive (20 texts: every mechanism × both signs, required by the content check). A 0-kroner hollow entry: `tip.wellbeing`. Open option: its item's `tip`, else `tip.cost`/`tip.gain`. Group: `tip.activities`. Rule: none.
- **View:** `EndingView.choices: list[EndingChoice{id, title, amount, amount_text, line, tip}]`; `id` `choice:<seq>`, `group:<kind>`, `rule:<row>`; `title` the event's title, «Pengegaven» (explain's `share.pengegave`), the item's name (or teaser `name.<option>`), the group's name, or `rule_name.<row>`; `amount` the kroner effect and `amount_text` `format_signed_kroner`, or for a 0-kroner entry `amount.wellbeing` («Trivsel −3», `format_points`). Empty list with no choices.
- **Texts:** kind `ending`, T-410–T-449 (T-410–T-419 reserved on #294 by the coordinator; T-420–T-449 posted on #294 by this run): `choices.heading`, `line.more`, `line.less`, `line.skipped`, `line.group`, `line.debt`, `line.none`, `line.wellbeing`, `line.group_wellbeing`, `amount.wellbeing`, `tip.wellbeing`, `tip.activities`, `tip.cost`, `tip.gain`, `rule_name.{free_time,spending,social_low}`, `rule.{free_time,spending,social_low}`, `tip.<mechanism>_{cost,gain}` ×10. Placeholders: `option`, `amount`, `points`. Drafts the group may polish.
- **Frontend:** `EndingScreen` gets `<section aria-labelledby>` with h2 `choices.heading` (from the view, as `choices_heading`) and one `<details>` per choice (chevron, title, amount text; opened: the line and the tip as a meta line), only when the list isn't empty.

## Boundaries & Constraints

**Always:** `year` imports only `app.shared`; every text and figure from the engine (AD-13). Defaulted fields only (no `STATE_SCHEMA` bump); regenerate `kernel_order.txt`, `state_schema.json`, `openapi.json`, `schema.d.ts` and the CI view fixtures if they change. Each text in both libraries and both fixture files; `test_content_loader` counts them.

**Never:** re-running months; activity content, the plan or applying activities (6.1/6.2); the card, loans, crises (Epic 7); D15's display (Story 9.x); FR-39 lines during play (cut list).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Ranking | totals −15 000 (m1), +800 (m5), −4 606 (m40), 0 (m7) | three entries by size; the 0 is not ranked | N/A |
| Tie | two choices −2 000 in months 10 and 4 | month 4 first; same month: lower seq first | N/A |
| Fewer | one choice with an effect | one entry | N/A |
| Example 28 | concerts 750 (m35), 400 (m39, 43, 47, 51) | one entry −2 350, month 35; line «… 2 460 kr mer …» | N/A |
| Lone activity | one activity −5 000 | not an entry, not the hollow-win place | N/A |
| Hollow choice | hollow win, choice with stress +10 not in top 3 | takes third place, amount «Trivsel …» if 0 kr | N/A |
| Hollow group | hollow win, a group lowers wellbeing most | the group takes third place | N/A |
| Hollow rule | hollow win, no choice lowers wellbeing, `free_time` total stress +20 social −20 | `rule:free_time` third | N/A |
| Money kept + | gift 30 000, chose half (−15 000), save all 0 | «Hadde du valgt «Spar alt», ville du hatt 17 270 kr mer da du fylte 20.» | N/A |
| Money kept − | chose save all, other −15 000 most different | «… 17 270 kr mindre …» | N/A |
| Zero diff | all options' direct effect equal | `line.none` + wellbeing difference | N/A |
| Debt cost | `choice_interest` 406 | `line.debt` with «406 kr» | N/A |
| Not completed | active life | `ending` null (4.4) | N/A |

</intent-contract>

## Code Map

- `backend/app/shared/engine/ledger.py:199-222, 342-376` -- `LedgerSection.choice_interest`; `_booked` adds `interest/charged` shares to it.
- `backend/app/shared/engine/choices.py` -- `ChoiceKind` + `"activity"`, `ChoiceRecord.activity_kind`.
- `backend/app/shared/engine/wellbeing.py:91-134, 170-229, 308-338` -- `rule_totals`, `Rule12Result.rows`, `apply_month` adds them; `weights_for`.
- `backend/app/shared/engine/content_model.py:1285-1310, 1590-1665, 1763` -- ending keys/placeholders; `Lists.activity_kinds`; `MECHANISMS` source = `lists.mechanisms`; `Option.ending_text`, `OpenOption.tip`, `GiftOption.eligible_for/split`, `figures.unlock_price`, `unlocks.row_for`.
- `backend/app/shared/engine/draws.py` -- `DrawStore`, `store_key(1, pengegave_key())` for the gift amount.
- `backend/app/shared/engine/effects.py` -- `handler_for`, `typed_params` for option money.
- `backend/app/features/explain/engine/view.py:148-160` -- how a record is named (pattern to copy, not import).
- `backend/app/features/year/engine/{view.py:247-290,604-645, ending.py}` -- `EndingView`, `_ending`.
- `backend/app/features/year/tests/test_ending.py` -- stub-kernel pattern; `backend/tests/test_ending.py` -- real kernel.
- `backend/app/shared/tests/engine_fixtures.py:345-370`, `backend/tests/content_fixtures.py` -- test texts; `content/library/{v1,test-v1}/texts/T-410..T-449.yaml`.
- `frontend/src/features/year/EndingScreen.{tsx,module.css,test.tsx}`; mockup `.choice-d` (index.html:201-205, 943-949).

## Tasks & Acceptance

**Execution:**
- [x] `shared/engine/{ledger,choices,wellbeing,content_model}.py` + tests -- interest per choice, activity records, rule totals, the text keys and `activity_kinds`.
- [x] `content/library/*/texts/T-410..T-449.yaml`, both fixture files, `test_content_loader` -- the texts.
- [x] `year/engine/choices.py`, `year/engine/view.py` + `year/tests/test_choices.py` -- ranking, hollow place, lines, tips, the view; every matrix row.
- [x] `backend/tests/test_ending.py` -- real kernel: a played life's ending lists its choices with v1's words.
- [x] Golden files, `openapi.json`, `schema.d.ts`, view fixtures.
- [x] `frontend/src/features/year/EndingScreen.*` -- the choice list; e2e expectations checked.
- [x] Docs: spine (choice_interest, rule_totals, activity records, `year.ending.choices`), EXPERIENCE row 25, `epics.md` Built note, `sprint-status.yaml` 4.5 → review.

**Acceptance Criteria:**
- Given a completed life with ranked choices, when `/hjem` shows the ending, then «Valgene som betydde mest» lists up to three rows with title and signed amount, and opening one shows its line and tip.
- Given a completed life with no choice with a kroner effect and no hollow win, when the ending shows, then no choice section is rendered.

## Spec Change Log

- 2026-12-10, the tips by mechanism: `REQUIRED_TEXT_KEYS` is static, so `content_model.MECHANISMS` holds the ten mechanisms `lists.yaml` lists (PRD glossary) and the 20 `tip.<mechanism>_{cost,gain}` keys are required from it; the content check fails `lists.yaml` when it lists a mechanism outside them, so every listed mechanism has its two tips. avgjort uten menneske 2026-12-10
- 2026-12-10, `line.none`'s words: a monthly cost is 0 at the pick (the intent), so in ci-ferdig the canteen and the gym (−29 939 kr and −13 262 kr over the life) reach step (3). A line saying another choice wouldn't have changed the money would be false there, so T-416 says only what is true: «Valgene kostet det samme der og da.», followed by the wellbeing difference. A line for monthly costs is a follow-up for the group. avgjort uten menneske 2026-12-10
- 2026-12-10, the wellbeing difference's sign: `points` is the chosen option's weighted effect minus the compared option's, so «Mot «X» ga valget ditt +2 i trivsel.» reads from the player's choice; rounded half up only for display. avgjort uten menneske 2026-12-10
- 2026-12-10, an open option: `line.skipped` («Hadde du latt være å ta «…», ville du hatt … mer …») when not taking it would have kept more (`diff > 0`). With `diff ≤ 0` (a job, which has no money of its own, or an option that pays) there is no money-kept text for it among the 40, so it takes step (3), `line.none` with no wellbeing line, since an open option records no wellbeing effect. No v1 option pays. avgjort uten menneske 2026-12-10
- 2026-12-10, a group: ranked only with a total other than 0, as any choice (FR-42: no kroner effect, no rank). Its line names it by its kind's name with the first letter in lower case («Hadde du droppet konserter og arrangementer, …», as worked example 28 reads), and `line.group_wellbeing` always follows, «0» included, since FR-39 names the summed wellbeing for every group. avgjort uten menneske 2026-12-10
- 2026-12-10, the hollow place is only for an ending of kind `hollow_win`; a gift with no stored amount (only development data) gives `line.none`; a choice with no kroner effect gets `tip.wellbeing` unless its option has an `ending_text`; a group's or a rule's tie with an earlier one keeps the earlier (rows in `ENDING_RULE_ROWS` order). avgjort uten menneske 2026-12-10
- 2026-12-10, the cause-link check (`causes.py`) also checks `ledger.choice_interest`'s keys, as it checks `choice_money`'s. avgjort uten menneske 2026-12-10
- 2026-12-10, the texts: `line.debt` is the mockup's («Valget sto for {amount} av rentene dine.»), the gift's `saving_and_bsu` cost tip and `tip.activities` the mockup's; the rest are drafts in the same tone (NFR-8: no scolding, free time never wasted money). Placeholders per key: `line.more/less/skipped/group` `option` and `amount`, `line.debt` `amount`, `line.wellbeing` `option` and `points`, `line.group_wellbeing` and `amount.wellbeing` `points`. avgjort uten menneske 2026-12-10
- 2026-12-10, out of scope and left as is: `explain`'s choice naming and `wellbeing.month_effects` read every record, so an `activity` record would be named as an event and count as a choice effect; Story 6.2, which writes them, owns both. avgjort uten menneske 2026-12-10
- 2026-12-10, a gift choice's kroner effect includes the interest its saved part earned (AD-9, `carry_parts`), so ci-ferdig ranks the gift at −9 072 kr while its line compares direct effects only (10 938 kr more with all saved). Both follow the intent. avgjort uten menneske 2026-12-10
- 2026-12-10, e2e: `frontend/e2e/*.spec.ts` was searched for the ending, month 60, `completed` and «Valgene»; no spec reaches the ending (`new-life.spec.ts` ends a life early, which has no ending), so no e2e expectation changes. avgjort uten menneske 2026-12-10

## Review Triage Log

## Design Notes

The weighted wellbeing effect turns stress and social totals into points on rule 12's score, so «lowered wellbeing most» compares choices on one scale; rounding happens only for display. Rule totals are kept before clamping, as `choice_totals` are.

## Verification

**Commands:**
- `cd backend && uv run pytest -q app/shared app/features/year app/features/explain tests/test_kernel.py tests/test_content_check.py tests/test_content_loader.py tests/test_ending.py && uv run ruff check . && uv run ruff format --check . && uv run lint-imports && uv run python -m app.cli content check` -- expected: pass.
- `cd frontend && npm run typecheck && npm run lint && npm run format:check && npx vitest run src/features/year && npm run api:check` -- expected: pass.

**Working rules for this run:**
- Work only in the worktree `C:\Users\Dahl\Desktop\Ibe160-prosjektmappe\.claude\worktrees\story-4.5` (branch `story/4.5-tre-viktigste-valg`), with absolute paths. Never touch the main checkout or other worktrees. Keep out of Story 5.5's follow-ups and the `work` slice beyond what this spec names.
- Commit after each Execution task; the spec file goes in with the code. Messages start `Story 4.5: ` with a short Norwegian description and end with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Never push, open a PR or merge.
- Run only the tests this story touches (the commands above). No docker compose, Playwright or full suite. `test_playtest_export` fails on Windows (#340): ignore it.
- Postgres tests, `openapi.json` and the view fixtures: a scratch database on the running `lifemode-db-1` container (127.0.0.1:55432; credentials from `docker inspect lifemode-db-1`), e.g. `lifemode_s45`, dropped after with its `_test*` databases; never the dev database `lifemode`. See how `backend/tests/conftest.py` and `app.cli` pick their database URL. Only `tests/test_openapi.py`, `tests/test_ending.py` (if it needs the DB) and `dump-view-fixtures` need it.
- Search `frontend/e2e/*.spec.ts` for anything the ending's change affects and update expectations (Playwright runs only in CI).
- Decide open questions yourself from the PRD, spine, UX and ruleset; record each choice and why in the Spec Change Log (dated 2026-12-10, «avgjort uten menneske 2026-12-10»). Don't stop for questions. Don't edit the `<intent-contract>` block.
