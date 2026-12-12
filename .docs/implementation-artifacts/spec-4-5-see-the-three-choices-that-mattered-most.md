---
title: 'Story 4.5: See the three choices that mattered most'
type: 'feature'
created: '2026-12-10'
baseline_commit: '5df027d9a2c8dd1b8f890e4ef4d4788f9211ebe4'
status: 'done'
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
- **Wellbeing effect** of a choice = `w.social × social − w.calm × stress` of its `wellbeing.choice_totals` (the goal's rule 12 weights, exact); a group sums its records. **Rule rows:** `rule12` reports each row's change (`Rule12Result.rows`), and `apply_month` keeps a defaulted `WellbeingSection.rule_totals` by row name (amended 2026-12-11 after /code-review on #388: each row measured after clamping) (`spending`, `debt_interest`, `free_time`, `social_low`, `postponed_instalment`, `crisis`, `fall`), FR-36's «a wellbeing change links to a rule».
- **Hollow win:** the choice or group (never a lone activity) with the most negative wellbeing effect, ties earliest; if it isn't in the list it takes third place (replacing the third, or appended when fewer than three). If no choice lowered wellbeing, the rule among `free_time`, `spending`, `social_low` (the ones with texts; Epic 7 adds its rows' texts) with the most negative weighted total takes that place; if none, nothing is added.
- **Line (FR-39), first that applies:** (1) **debt cost** when `choice_interest > 0`: `line.debt`; (2) **money kept** when the direct kroner effects differ: the compared option is the one in the same event whose direct effect differs most from the chosen one's (ties: listed first); `diff = other − chosen`, grown with savings interest month by month (rule 2: `round_half_up(a × rate / 12)` each month from the month after the choice to 60); `line.more` when `diff > 0`, `line.less` when `< 0`, amount positive. An open option compares with not taking it (`line.skipped`). (3) otherwise `line.none` plus `line.wellbeing` with the weighted wellbeing difference to the compared option when it isn't 0. A group: `line.group` with Σ each cost grown from its month + its interest charged, then `line.group_wellbeing` with its summed effect. A rule entry: `rule.<row>`. No line re-runs months. (Amended 2026-12-11 after /code-review on #388: an open option that paid gets `line.skipped_less`, a group that paid `line.group_less` and a 0-kr group `line.none`; the entry the hollow win adds in third place with a kroner effect ends with `line.hollow`, the wellbeing it lowered.)
- **Direct kroner effect:** gift option `−spent` of the stored gift (draw store `1:pengegave:start`; only options `eligible_for` it are compared); event option Σ `money()` of its typed effects (a monthly cost is 0 at the pick; amended 2026-12-11 after /code-review on #388: plus `−monthly_cost()` in each month of the run, the chosen option's charged months from the fact `everyday_costs`, or with no cost of its own the months after the choice to 60, the difference one running amount grown with savings interest); open option `−price` (FR-18 row) + Σ its effects' `money()`.
- **Tip (FR-42 texts):** an event option's own `ending_text` if set; else `tip.<mechanism>_<sign>` of the event's first mechanism, sign `cost` when the effect is negative and `gain` when positive (20 texts: every mechanism × both signs, required by the content check). A 0-kroner hollow entry: `tip.wellbeing`. Open option: its item's `tip`, else `tip.cost`/`tip.gain`. Group: `tip.activities`. Rule: none.
- **View:** `EndingView.choices: list[EndingChoice{id, title, amount, amount_text, line, tip}]`; `id` `choice:<seq>`, `group:<kind>`, `rule:<row>`; `title` the event's title, «Pengegaven» (explain's `share.pengegave`), the item's name (or teaser `name.<option>`), the group's name, or `rule_name.<row>`; `amount` the kroner effect and `amount_text` `format_signed_kroner`, or for a 0-kroner entry `amount.wellbeing` («Trivsel −3», `format_points`). Empty list with no choices.
- **Texts:** kind `ending`, T-410–T-452 (T-410–T-419 reserved on #294 by the coordinator; T-420–T-449 posted on #294 by this run; T-450–T-452 `line.hollow`, `line.skipped_less`, `line.group_less` posted on #294 after /code-review on #388): `choices.heading`, `line.more`, `line.less`, `line.skipped`, `line.group`, `line.debt`, `line.none`, `line.wellbeing`, `line.group_wellbeing`, `amount.wellbeing`, `tip.wellbeing`, `tip.activities`, `tip.cost`, `tip.gain`, `rule_name.{free_time,spending,social_low}`, `rule.{free_time,spending,social_low}`, `tip.<mechanism>_{cost,gain}` ×10. Placeholders: `option`, `amount`, `points`. Drafts the group may polish.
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
- 2026-12-11, the merge with main (#377, #379): Story 6.1 had made `lists.activity_kinds` a list of bare ids, while 4.5 needs the name the ending gives a group (FR-42, «Konserter og arrangementer»). 4.5's `{id, name}` shape is kept, both libraries and both fixture files get a draft name per kind (Venner, Trening og sport, Hvile, Kultur, Konserter og arrangementer, Turer og reiser, Shopping), and 6.1's activity check reads the ids. The alternative, one ending text per kind, would have needed seven more text IDs. Spine and PRD addendum say it. avgjort uten menneske 2026-12-11
- 2026-12-11, /code-review on PR #388 (the coordinator's six findings, applied on this branch): the intent's «a monthly cost is 0 at the pick» gave the canteen and the gym (ranked by their full ledger totals) the line «Valgene kostet det samme der og da.». The line's basis now matches the ranking's: an option's monthly cost counts in each month of the run, read from the stored fact `everyday_costs` (FR-39 allows the instalment rules; nothing re-runs). The run is the chosen option's charged months (so a stopped gym counts only until its stop, and an alternative monthly option is assumed to run and stop the same way), or with no cost of its own the months after the choice to 60 (an alternative cost is assumed never stopped). The difference is one running amount, interest each month on what was kept before it and then that month's cost difference, since growing each 139 kr month alone rounds its interest to 0. ci-ferdig now reads 31 649 kr more for the canteen and 13 866 kr for the gym. Also: the hollow win's added entry with a kroner effect ends with `line.hollow`; «… mindre» lines for an open option and a group that paid (`line.skipped_less`, `line.group_less`), and a 0-kr group gets `line.none`; «Hvorfor?» names an `activity` record by the activity's name (else its kind's name, else its id) instead of looking it up as an event; rule rows measured after clamping. The intent's Decisions are amended in place with dated notes, as the coordinator asked. avgjort uten menneske 2026-12-11
- 2026-12-11, after review: an entry takes the hollow place only when its weighted wellbeing change shows as −1 or lower (rounded half up), so the place never shows «Trivsel 0»; FR-42 in `prd.md` gets an as-built note for the three rule rows, this threshold and the monthly-cost line. avgjort uten menneske 2026-12-11
- 2026-12-12, #391: the gift's line stays FR-39's direct difference grown with savings interest (D15, worked example 28), while its amount is the ledger's with the interest its saved part earned (AD-9); the two differ by design, and the monthly-cost fix in b0405b5e used the same direct basis. avgjort uten menneske 2026-12-12

## Review Triage Log

### 2026-12-11 — Review pass
- context: resumed after the building session died (implementation committed at 778ee6d, no earlier triage rows); main merged first (#377, #379, commit 0b5db32), and the reviewed diff was `origin/main..HEAD` with the generated files (`openapi.json`, `schema.d.ts`, `state_schema.json`, view fixtures) left out, since they were regenerated and checked (`api:check`, `test_openapi`, `test_seed`'s staleness test). The step-03 implementation subagent was gone, so the patches were applied in this run.
- verdicts: 30 findings — high 0, medium 4, low 17, false 9, maybe-false 0
- findings:
  - `[false]` `[reject]` (blind) The diff reverts main's newer sprint statuses and deletes the session log `.logs/myggsaa/944-…`. — A two-dot diff against main e213465, which moved on after the review diff's base; against the merge-base the branch changes only the 4-5 line. Main (#387) is merged before push.
  - `[false]` `[reject]` (blind) The generated files are missing from the diff, and the spec file has uncommitted changes. — Left out of the review diff on purpose; regenerated after the merge and checked by `npm run api:check`, `tests/test_openapi.py` and `tests/test_seed.py` (all pass). The spec was mid-review (status `in-review`).
  - `[low]` `[patch]` (blind) FR-42 says the hollow place falls back to "the largest system cause, such as crisis months", while the code takes only three rule 12 rows; `prd.md` wasn't updated. — Added an «As built (2026-12-11, Story 4.5)» bullet to FR-42 in `prd.md` (the three rows with texts, the others counted with texts in Epic 7, the −1 threshold and the monthly-cost line). No crisis, debt or postponed row can happen in v1 yet, so players see no difference.
  - `[medium]` `[defer]` (blind) Amount and line can contradict: monthly-cost choices rank by their full total (canteen −29 939 kr, gym −13 262 kr in ci-ferdig) but their line says «Valgene kostet det samme der og da.»; the gift shows −9 072 kr but «10 938 kr mer». — Real, and exactly what the frozen intent decides («a monthly cost is 0 at the pick»; the kroner effect includes interest, AD-9). Changing it needs a new intent, so it is an intent-level question for the group; this unattended loop doesn't stop for it (coordinator's instruction), and it is deferred with an issue proposal instead of halting.
  - `[medium]` `[defer]` (blind) A hollow-win entry with a kroner effect never says why it is there: only 0-kr entries show «Trivsel −N», and an event choice's line is about money. — Real for an event choice whose money line applies (a group always adds `line.group_wellbeing`). The intent fixes the amount and the line order, so a fix (always add the wellbeing line in the hollow place) needs a group decision; deferred.
  - `[false]` `[reject]` (blind) The wellbeing difference compares stored `choice_totals` with the other option's declared stress/social, so anything else booked to the cause skews it. — `wellbeing.add` is called only in `apply_month` with the record's own `stress`/`social` (wellbeing.py:381-385), which are the chosen option's declared values; nothing else books to a choice's wellbeing totals.
  - `[low]` `[reject]` (blind) `rule_totals` count from month 1 while the hollow win judges months 19–60; the `spending` row nets high against low spending. — The intent defines the totals over the life; a window would add state for a fallback place. Unlikely to change which row is named in a real life.
  - `[low]` `[reject]` (blind) Spec bookkeeping: status `in-progress`, empty triage log, Change Log deferrals not in `deferred`. — Its fix edits this build's spec; the status and the log are this review's own steps.
  - `[medium]` `[defer]` (blind) `lists.activity_kinds` changes format while Story 6.2 is built in parallel. — Real: 6.2's branch (`story/6.2-lev-aktivitetene`) adds `ChoiceKind` `activity` itself and records activities without `activity_kind` (its spec says 4.5 should read the library's `activity.kind`), so after both merge an applied activity has no `activity_kind` and is never grouped, and `ChoiceKind` conflicts. Not fixable from this branch without guessing 6.2's final record shape; deferred to whichever of the two merges second.
  - `[low]` `[reject]` (blind) Untested branches: a gift with no stored amount, an open option with no money, the teaser-name fallback, a negative `line.wellbeing`, a rule tie, the «mindre» sign with v1's words, `rule_totals` through `continue`. — The rule tie is covered by the verification-gap patch below; both signs are tested on the stub kernel (the epic's «a test for each sign»), `rule_totals` build-up is tested in `test_wellbeing.py`; the rest are development-data paths.
  - `[low]` `[reject]` (blind) The tip uses `mechanisms[0]`, and `tax_*`/`wages_and_hours_*` tips can't be shown. — The intent asks for all 20 texts so every listed mechanism has its tips; unreachable texts cost content only.
  - `[low]` `[reject]` (blind) The pengegave can't have its own `ending_text`. — The intent gives `ending_text` to event options only; the gift's tip comes from its mechanism (the mockup's text). Adding a field is new public content surface.
  - `[low]` `[reject]` (blind) `line.none` («Valgene …», plural) reads oddly for an open option with diff ≤ 0 and a gift with no stored amount. — A new text for it would need new text IDs; the gift case is development data only and the open-option case is a job, whose line is rarely opened.
  - `[low]` `[reject]` (blind) The `epic-4-context.md` rewrite drops details (debt-free rules, loss edge cases, «Nytt liv» gates). — A compiled context file for Epic 4; the details stay in the PRD and epics, which Epic 7 reads.
  - `[false]` `[reject]` (blind) `_Entry.order` would raise `IndexError` on a rule entry. — Nothing calls `order` on a rule entry: `ranked` sorts only `with_effect` (records) and `min(lowered, …)` (records); the rule entry comes from `_rule_entry` alone.
  - `[low]` `[reject]` (edge) A hollow-win group of free activities (sum 0) would read «ville du hatt 0 kr mer». — v1's free activities all lower stress or raise social, so a free group can't lower wellbeing; would add a branch for unreachable content.
  - `[low]` `[patch]` (edge) A hollow entry whose weighted wellbeing is between −0.5 and 0 takes the place and shows «Trivsel 0». — `ranked` and `_rule_entry` now take an entry only when `round_half_up` of its weighted effect is below 0; tests `test_hollow_a_change_that_rounds_to_0_lowered_nothing` (choice and rule row).
  - `[low]` `[reject]` (edge) The compared option may have been locked when the player chose. — The intent compares by direct effect only; the lock state at the pick isn't stored, so a guard would need new state.
  - `[low]` `[reject]` (edge) An open option's `tip` or an option's `ending_text` with `{nickname}` would show raw. — No v1 content has a placeholder there, and the phone view shows `item.tip` raw the same way.
  - `[low]` `[reject]` (edge) An event title or option text with `{amount}`/`{month}` would show raw. — No v1 event title or option uses them; would add rendering for absent content.
  - `[low]` `[reject]` (edge) Lower-casing the first letter mangles a kind name that starts with an acronym. — The seven v1 kind names start with an ordinary word.
  - `[false]` `[reject]` (edge) The two-dot diff would revert statuses and delete the log. — Same as the first row: main is merged before push.
  - `[low]` `[patch]` (verification-gap) The new `ledger.choice_interest` check in `cause_link_errors` has no test that it reports a stray key. — `test_charged_interest_is_kept_per_choice_beside_its_money` now adds `choice:99` and asserts the error string.
  - `[low]` `[patch]` (verification-gap) Nothing pins the rule-row tie (earlier row in `ENDING_RULE_ROWS` wins). — Added `test_hollow_rule_rows_that_tie_keep_the_earlier_row` (`free_time` and `spending` both −3 → `rule:free_time`).
  - `[false]` `[reject]` (verification-gap, other) The diff is against main's newer tip, so sprint-status and the log look reverted. — As the first row.
  - `[false]` `[reject]` (verification-gap, other) The generated files weren't in the reviewed diff. — As the second row.
  - `[medium]` `[defer]` (intent) Under the player-outcome reading, the two choices ranked highest by kroner in ci-ferdig (monthly costs) get no money line. — Same root cause as the amount/line row above; deferred with it.
  - `[low]` `[defer]` (intent) The gift's amount (−9 072, with interest) and its line (10 938, direct effects) rest on different bases. — Same root cause; deferred with it.
  - `[false]` `[reject]` (intent) Generated files were filtered out of the reviewed diff. — As the second row.
  - `[false]` `[reject]` (intent) Some hunks (sprint-status, the deleted log) aren't 4.5's changes. — As the first row.
- decisions without a human (2026-12-11): the frozen-block rule says to stop when a review finds the intent itself questionable; the coordinator's instruction for this loop says not to stop, so the two intent-level findings (monthly-cost line, hollow entry's reason) are deferred with issue proposals instead, and neither the intent nor the code was changed for them.

### 2026-12-11 — /code-review på #388
- context: six findings from the coordinator's /code-review on PR #388, to be fixed on this branch (the first two were deferred in the pass above; the coordinator decided they are fixed now). The deferred list keeps its items as history; items 1 and 2 are resolved here.
- verdicts: 6 findings — high 0, medium 3, low 3, false 0, maybe-false 0
- findings:
  - `[medium]` `[patch]` choices.py `event_line`/`_directs`: a monthly-cost choice ranks by its full `choice_money` but its line says «Valgene kostet det samme der og da.» — `_Direct{pick, monthly}`; the run from `everyday_costs` (`_run`); `run_diff` as one running amount grown monthly; selection of the compared option by its total over the run. Tests: `test_a_monthly_cost_counts_over_the_months_it_ran` (canteen-like E-001, also stopped), `test_a_choice_with_no_cost_compares_with_a_cost_over_the_rest_of_the_life`, zero-difference test now with two equal monthly costs. ci-ferdig regenerated. Open options have no monthly costs (their items may not cost money), so `open_direct` is unchanged.
  - `[medium]` `[patch]` choices.py `ranked`: the entry a hollow win adds with a kroner effect doesn't show why it is there. — `ranked` returns the added id; `hollow_line` appends `line.hollow` («Av alle valgene dine trakk dette trivselen mest ned: −4.», T-450) for a choice with a kroner effect (a group already ends with its wellbeing; a 0-kr entry shows it as its amount). Test `test_hollow_the_added_entry_with_a_kroner_effect_says_the_wellbeing_it_lowered`.
  - `[medium]` `[patch]` explain `choice()`: an `activity` record is looked up as an event and would raise `ContentIdMissing` once 6.2 records activities. — `activity_name`: the activity's name from the library, else its kind's name, else the id. Test `test_an_applied_activity_is_named_by_the_activity` (three cases).
  - `[low]` `[patch]` wellbeing.py `rule12`: rows were recorded before clamping. — Each row is now the clamped value after it minus the clamped value before it; two new cases in `test_rule12_reports_what_each_row_changed` (crisis at 98 → +2; low spending at social 1 → −1). Module docstring and spine updated.
  - `[low]` `[patch]` choices.py `option_line`: an open option that paid (diff < 0) gave `line.none`. — `line.skipped_less` (T-451). Test `test_an_open_option_that_paid_reads_less`.
  - `[low]` `[patch]` choices.py `group_line`: a total ≤ 0 read «0 kr mer» or «−X kr mer». — 0 gives `line.none` + the group's wellbeing, < 0 `line.group_less` (T-452) with a positive amount. Tests `test_a_group_that_paid_reads_less`, `test_hollow_a_free_group_that_lowered_wellbeing_has_no_money_line`.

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

## Auto Run Result

Status: done (2026-12-11, resumed from the review step after the building session died).

**Summary:** The ending (surface 25) lists «Valgene som betydde mest»: up to three choices ranked by kroner effect (`ledger.choice_money`), activity groups of two or more by kind, and in a hollow win the choice, group or rule 12 row that lowered wellbeing most in third place. Each row opens to its FR-39 line (debt cost, money kept grown with savings interest to month 60, or «Valgene kostet det samme der og da.» with the wellbeing difference) and a tip (an option's `ending_text`, a tip per mechanism and sign, an open option's tip, or the shared ones). Texts T-410–T-449 (kind `ending`), on #294.

**Files changed (main ones):**
- `backend/app/features/year/engine/choices.py` (new) — ranking, hollow place, lines, tips, growth.
- `backend/app/features/year/engine/view.py` — `EndingView.choices` and `choices_heading`.
- `backend/app/shared/engine/{ledger,choices,wellbeing,content_model,causes}.py` — `choice_interest`, `activity` records with `activity_kind`, `rule_totals`/`Rule12Result.rows`, the ending text keys, `MECHANISMS`, `lists.activity_kinds` as `{id, name}`.
- `backend/app/shared/content/check.py` — mechanisms limited to the ten with tips; activity kinds read by id (after the merge with 6.1).
- `content/library/{v1,test-v1}/texts/T-410..T-449.yaml`, `lists.yaml` — the texts and the kinds' names.
- `frontend/src/features/year/EndingScreen.{tsx,module.css,test.tsx}` — the `<details>` list.
- Generated: `openapi.json`, `schema.d.ts`, `state_schema.json`, `kernel_order.txt`, view fixtures.
- Docs: spine, PRD FR-42 as-built and addendum (activity kinds), EXPERIENCE row 25, `epics.md` Built note, `sprint-status.yaml` 4.5 → review.

**Review findings:** 30 findings (high 0, medium 4, low 17, false 9). Patched 4 (all low): the hollow place needs a change that shows as −1 or lower; tests for a rule-row tie and a stray `choice_interest` key; FR-42's as-built note in `prd.md`. Deferred 3 (medium): the monthly-cost and gift line bases, the hollow entry's missing wellbeing reason, and the integration with Story 6.2's activity records. Rejected 23, each with its reason in the Review Triage Log.

**Follow-up review recommended:** false (patched: high 0, medium 0, low 4).

**After /code-review on #388 (2026-12-11):** six findings patched (medium 3, low 3), see the triage round. Texts T-450–T-452 added (posted on #294). Deferred items 1 (monthly-cost line) and 2 (hollow entry's reason) are resolved; item 3 (6.2's `activity_kind`) stays for whichever of 4.5 and 6.2 merges second, and «Hvorfor?» no longer fails on an activity record meanwhile. Verification: backend pytest on `app/shared`, `app/features`, `test_kernel`, `test_content_check`, `test_content_loader`, `test_ending`, `test_openapi`, `test_seed` (fixture staleness) — 2035 passed; ruff, format, lint-imports, content check pass; ci-ferdig regenerated (the canteen and gym lines), `openapi.json` unchanged; frontend typecheck, format, vitest `src/features/year` (29), `api:check` pass.

**Verification (2026-12-11, after merging main #377, #379, #387):**
- `uv run pytest -n auto app/shared app/features/year app/features/explain app/features/work tests/test_kernel.py tests/test_content_check.py tests/test_content_loader.py tests/test_ending.py tests/test_openapi.py` — 1156 passed (scratch database `lifemode_s45`, dropped after).
- `tests/test_seed.py -k view_fixtures` — passed (fixtures fresh); `ruff check`, `ruff format --check`, `lint-imports`, `app.cli content check` — pass.
- Frontend: `typecheck`, `lint`, `format:check`, `vitest run src/features/year` (29 passed), `api:check` — pass.
- e2e: no spec reaches the ending, and none names an activity kind; no expectation changed. Playwright runs in CI.

**Residual risks:** the three deferred items; activity groups, `choice_interest` and the debt line are tested only on prepared states until Stories 6.2 and Epic 7 write them; the kind names and most texts are drafts for the group.

**Deferred list emptied (2026-12-12, #391):** all three former items are resolved, so `deferred` is `[]`.
- The FR-39 line for monthly-cost choices and the gift: the monthly-cost line was fixed in b0405b5e (/code-review on #388, merged 4030975d), which grows the monthly costs over the months they ran. The gift's line needs no change (#391): FR-39 compares the *direct* kroner effect grown with savings interest from the month after the choice (its own example: 15 000 spent in month 1 gives 17 270 kr more; worked example 28), and D15 says the line counts only that choice's money «som om alt annet var likt, og som om pengene sto på sparekonto». The gift's amount is the ledger's (AD-9), which includes the interest the saved part actually earned (ci-ferdig: −9 072 kr), while its line grows the direct difference (9 500 from month 2 to 60: 10 938 kr). Pinned by `test_the_pengegaves_line_grows_the_direct_difference_not_the_earned_interest` and a sentence in `choices.py`'s docstring.
- The hollow-win entry's missing wellbeing reason: fixed in b0405b5e (#388), which adds `line.hollow` to the entry a hollow win puts in third place with a kroner effect.
- Story 6.2's activity records without `activity_kind`: resolved when 6.2 merged second (#389, merged 71ba5c5c); `backend/app/features/work/engine/live.py` records `activity_kind=activity.kind`, and `ChoiceKind` has `activity` once (`backend/app/shared/engine/choices.py`).

The earlier mentions of the deferred items as open (the 2026-12-11 triage context, the review breakdown and the residual risks above) describe the state before this note; the removed entries' text is in git history (baseline ea9c178441c342a082e55bb3ea3db495b2e9165b), and their findings stay in the Review Triage Log rows above. The gift's line is explained to the player by D15 on the first ending (`backend/app/features/explain/engine/disclosures.py`, trigger «ending» when the life is completed).
