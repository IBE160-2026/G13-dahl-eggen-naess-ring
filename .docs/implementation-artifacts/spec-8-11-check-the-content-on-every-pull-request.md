---
title: 'Story 8.11: Check the content on every pull request'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_revision: '3e2ecfd1743308fefcd6b050359fe0ce861ed841'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/.docs/implementation-artifacts/epic-8-context.md'
warnings: ['oversized']
deferred:
  - summary: >-
      The hollow-win run, worked example 17b's boundary runs and careless run a2 are SKIP until Story 6.6 brings set weekly hours, and the careful crisis policy waits for Story 7.7; a SKIP never passes, so a frozen v1 fails the check until then.
    evidence: |-
      seeded_runs.py marks these runs `skipped` (HOURS_MISSING, A2_MISSING) and `hollow_win` is a non-waivable `minimum` gate. Nothing in Stories 6.6 or 7.7 says to wire them in. Settled when 6.6 adds the hours action (play the runs, drop `skipped`) and 7.7 adds a crisis policy, before the content freeze (10.3). Needs a GitHub issue (main session). Issue #406. The 6.6 half was resolved 2026-12-11 on `fiks/kreditt-kommende-og-innholdssjekk`: the money chaser and careless a2 ask for hours through `ask_hours` and `answer_work_offer` and play to the end, worked example 26c and 17b's boundary runs (25 h, 26 h) are set test states (`set_wellbeing`, rule 12 alone), and no run is skipped. `hollow_win` takes the highest over goals 1-3 of 26c and the played money chaser, which must complete and reach goal 1 (review of PR #439). The crisis policy and rule 8's crisis-per-trigger gate still wait for 7.7.
    location: >-
      backend/app/seeded_runs.py catalogue(), run_gates() hollow_win
    severity: medium
---

<intent-contract>

## Intent

**Problem:** The content check (`python -m app.cli content check`, CI step «Content check») checks items and FR-17's size gates, but plays no seeded runs. So a content or config change can break goal reachability (FR-9b), the hollow win (FR-33), event and invitation supply (FR-46b, FR-55), replay variety (FR-43) or the open-option identity (FR-48) without anyone seeing it. FR-58's reports (#48 tuning, #386 dropped follow-ups, #392 invitations) don't exist either.

**Approach:** The item gates stay in `shared/content/check_runner.py` and get the missing library gates. A new module `app/seeded_runs.py` plays pure, in-memory seeded lives (`pipeline.apply` + `view`, no database) with the careless and careful policies of FR-9b. It reads the player view the way the seed rules do, and the kernel comes from `cli.py`'s `registry.build_kernel()` (AD-21). Every gate has a kind: while the library is unfrozen, only the schema gate and the open-option gate fail. From the freeze on every gate fails, except a size or variety gate named in the manifest's `waived_gates` (AD-7).

Cites: FR-58, FR-9b, FR-17, FR-33, FR-43, FR-46b, FR-46c, FR-48, FR-52, FR-53, FR-55; NFR-9; AD-7, AD-21. No UX-DR (CLI and CI only).

## Boundaries & Constraints

**Always:**
- Pre-freeze, the CI step stays green on today's library: only schema errors, refused waivers and the open-option gate are blocking. Every other gate prints `WARN`.
- Seeded runs play only the candidate (play) libraries (`content.candidate_libraries`), never `test-vN`.
- A run that raises (a refusal of a policy action, or an unknown `pending`) is caught. It becomes `the run stopped: …` on the gates that read it, never a crash of the check.
- The open-option gate fails only when the engine refuses a `take_option`/`take_job` for an option the view showed as takeable (`locked` false / no `locked_reason`). That is FR-48's «the views and the engine agree».
- The runs are deterministic: fixed seeds, and random choices from `random.Random(f"{seed}:{run}")` in the shell module (never in an engine).
- `figures.yaml`: the one new key goes right after `moped_parents_insurance_share` in both configs, never at the end.

**Never:**
- No change to an engine's behaviour, to `ledger.py`, `credit/` or `work/`. No new game text, no API change, no DB access in the runs.
- No hollow-win or boundary run invented around missing actions: a run needing an action the kernel lacks is `skipped` with the reason.
- No crisis policy before Story 7.7 builds crises (no crisis `pending` exists yet).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Today's repo | v1 unfrozen, 10 events | Exit 0; size, variety, run gates `WARN`; reports printed | No error expected |
| Schema error | an item breaks its schema | `ERROR …`, exit 1, frozen or not | — |
| Frozen, size gate short | `frozen: true`, events < 40 | `FAIL`, exit 1 | — |
| Frozen, waived | gate id in `waived_gates` and waivable | `WARN … (waived)`, exit 0 if nothing else fails | — |
| Waiver of a minimum gate | `waived_gates: [goal_reachability]` | `ERROR manifest: waived_gates: … can't be waived`, exit 1 | — |
| Unknown waiver | `waived_gates: [nope]` | `ERROR` naming the known ids, exit 1 | — |
| View/engine disagree | take_option refused while the view showed it open | open-option gate `FAIL`, exit 1 even unfrozen | — |
| Run crashes | unknown pending / refused transfer | the run's gates `WARN`/`FAIL` with «the run stopped» | caught per run |
| Missing action | hollow-win run needs hours above 10 h | gate `SKIP` (WARN unfrozen, FAIL frozen) with reason | — |
| `--no-runs` | flag given | item check and library gates only | — |

</intent-contract>

## Code Map

- `backend/app/shared/content/check_runner.py` -- `GateResult`, `CheckReport`, `size_gates`, `offer_gate`, notes; gains gate ids/kinds, at-most and skipped gates, waiver handling, new library gates and `reports`.
- `backend/app/shared/content/check.py` -- `opener_months` (per-year drawability, #378), `ACTIVITY_MIN_BASIC`, `option_flags` (used by `check_runner.blocked_follow_up_notes`, #386, a note since the PR #407 review), `_open_option_errors` (#378 effect-kind message).
- `backend/app/cli.py` -- `content_check(root)`: builds the kernel, runs items + seeded runs, prints, exits; argparse for `content check`.
- `backend/app/shared/engine/pipeline.py` `apply`, `state.new_state`, `view.view` -- the pure loop the runs drive (as `persistence/game.py` does).
- `backend/app/features/life/seeds.py` `first_free_option` -- pattern: a policy is a pure function of the view.
- `backend/app/shared/engine/{selection,follow_ups,goals,wellbeing,facts}.py` -- `SelectionSection`, `MessagesSection`, `message_eligible`, `event_eligible`, `FollowUpsSection`, `net_savings`/`buffer_measure`/`debt`/`goal_result`, `average_from_19`, `merged_facts`/`event_flags_set`.
- `backend/app/shared/engine/content_model.py` -- `LibraryManifest` (+`waived_gates`), `ConfigFigures` (+`check_min_invitations_per_year`, validated ≥1 by the `check_min_` rule).
- `content/config/{v1,test-v1}/figures.yaml`, `backend/tests/content_fixtures.py` -- the new figure.
- `backend/tests/test_content_check.py`, new `backend/tests/test_seeded_runs.py` -- tests.
- `.github/workflows/ci.yml` -- step «Content check» exists; comment only.

## Tasks & Acceptance

**Execution:**
- `backend/app/shared/engine/content_model.py` -- `LibraryManifest.waived_gates: list[Name] = []` (in the fingerprint); `ConfigFigures.check_min_invitations_per_year: Figure[int]`.
- `content/config/v1/figures.yaml`, `content/config/test-v1/figures.yaml`, `backend/tests/content_fixtures.py` -- `check_min_invitations_per_year: 6` (FR-17 «at least 6 invitations whose age range covers it»).
- `backend/app/shared/content/check.py` -- reject a follow-up whose `blocks_flags` holds a flag its opener's opening option sets; name the missing `lists.yaml` kind for an open option's unknown effect; `INVITATION_ACTIVITIES_MIN = 12`, `FOLLOW_UPS_PER_RUN_MIN = 3`.
- `backend/app/shared/content/check_runner.py` -- gate `id` + `kind` (`open_option`, `minimum`, `size`, `variety`); `limit` with `at_least`/`at_most`; `skipped`; blocking = kind `open_option`, or frozen and not (waivable and waived). New library gates: invitation activities, invitations per year, mechanisms before and after 18. Per-year events count an opener only in years with a drawable month. Validate `waived_gates`. `CheckReport.reports`. LK20 note includes the gift event.
- `backend/app/seeded_runs.py` -- new: driver, policies, run catalogue, run gates and reports (Design Notes).
- `backend/app/cli.py` -- `content check [--root] [--no-runs]`: items, then runs on each candidate library with `build_kernel()`; one report; exit 1 iff not `ok`.
- `backend/tests/test_content_check.py`, `backend/tests/test_seeded_runs.py` -- gate kinds, waivers, frozen/unfrozen, the run gates on a stub, the policies on the play library (reference reaches, careless misses or warns as measured), determinism.
- `.github/workflows/ci.yml` -- update the step comment only.
- `.docs/planning-artifacts/epics.md`, PRD FR-58, spine AD-7 -- «As built» notes; `README.md` content-check line if it describes it.
- `.docs/implementation-artifacts/sprint-status.yaml` -- 8.11 → `review`.

**Acceptance Criteria:**
- Given today's repo, when CI runs `uv run python -m app.cli content check`, then it exits 0, prints every gate in AC 1 of the story with `ok`/`WARN`/`SKIP` and every report in AC 2, in under 30 s.
- Given seeded runs, when they play, then the reference run follows worked example 20 (summer jobs, part-time from 20, full-time from 55, normal spending, surplus to savings, experience in 56 for goal 3) with the run's own unexpected expenses, and each careless run of worked example 21 that the kernel can play is checked to miss goals 1, 2 and 3.
- Given a frozen library, when any gate fails, then the check exits 1, unless the gate is waivable and listed in `waived_gates`, where it prints `WARN … (waived)`.
- Given `import-linter`, when it runs, then `app.seeded_runs` imports no slice, and `shared/content` still imports none.

## Spec Change Log

### 2026-12-11 — /code-review on PR #407

Six findings, all fixed; the rule behind them: the content check must not stop another PR before the freeze, through pytest either.

1. **Tests read test-v1, never v1** (important). `test_seeded_runs.py` asserted what v1 gives today (empty active months, no invitation at 58, `real_win`, every careless run missing every goal, `pengegave_min == 10_000`). A content PR in 8.6-8.10 would have turned pytest red, and it broke the spine's rule that only the content check, seed-state, replay and the timing gate load a play library. Now the runs play `test-v1` (about 0.2 s a run), the tests assert the policies' actions and relations (careless saves less than the reference, the second reference spends more and feels better), the gates are judged on stub records, and the end-to-end test only checks that `content check` runs, prints each gate and the time, never plays test-v1, and exits 0. It asserts no gate status, report value or library outcome: v1's outcomes are the check's own WARN/FAIL lines.
2. **The card is probed** (important). `_takeable` adds `credit.offer` → `take_card` while its `locked_reason` is None, with the offer's first payment choice (a fixed amount at the range's minimum). On v1 and test-v1 it is probed 26 times a reference run, no refusal. The consumer loan has no offer view yet (7.3); `_takeable`'s docstring names where it goes. Story 8.4's gift moped card (merged in the same round) is probed too: `belongings.gift` not locked → `take_gift_moped`.
3. **The mopeds are probed** (nit). An open option the probe applies (the licence) has the options it makes takeable probed from the state after it, once per game year. On v1 the mopeds are now applied (used and new), no refusal.
4. **Re-probed when the takeable set changes** (nit). The probe key is (month, option, the month's takeable set), so an option that becomes takeable later in the month, or every option after the set changes, is probed again. Runtime unchanged (11.1 s).
5. **Goal reachability is stopped only by the runs it judges** (nit). `GOAL_KEYS` lists them; the second reference's goal 3 run no longer marks it stopped.
6. **#386 is a note, not a schema error** (nit, but it touched the main rule). A static rule can't prove a follow-up is always dropped: the engine opens a pair on any required flag, and a later item can clear a blocking flag. So `check_runner.blocked_follow_up_notes` notes a follow-up only when an option of its opener sets every flag it requires and a flag it blocks that no item of the library clears. It never fails CI; the seeded runs' dropped follow-ups report shows the real drops. Chosen over a narrowed error because any false positive would block every PR before the freeze, which the story forbids.

### 2026-12-11 — second /code-review on PR #407

Seven small findings, all fixed; same rule as above.

1. **The probe's side branch skips an open step.** After the licence on the side, the options in the next view are probed only if that view's `pending` is `none`; under an open step they wait for its answer, and taking them would give false FR-48 failures.
2. **Only a refusal is an open-option failure.** `_try` catches only `ActionRefused`. Any other error (a `ValidationError` of an action the harness built, an engine error) stops the run: its gates warn, the check goes on, and `open_options` doesn't fail.
3. **A failed reference seed search stops only the runs on that seed.** The random and same-seed pairs have their own seeds and still play.
4. **`open_options` names what it saw.** Its detail gives the hubs probed and the runs that stopped before the end (their later hubs unprobed). It doesn't take `stopped`: the gate is kind `open_option`, which fails even unfrozen, so `stopped` would fail every PR for a run that met no refusal. v1 today: `ok … 0 (at most 0); 2066 hubs probed over 39 runs`.
5. **The #386 note follows the engine.** `phone`'s `propose_follow_ups` opens a pair when the option sets any flag the follow-up requires, and `follow_ups._drop_reason` lets it arrive only with all of them and none it blocks. So the note now fires on overlap (an option setting some required flag and a blocking flag no item clears).
6. **The end-to-end tests don't read the repo.** `test_the_check_with_the_runs_runs_and_exits_0` and `test_no_runs_leaves_the_run_gates_out` run `content check --root` on a temporary root holding only test-v1's config and library, copied in as `v1` so the runs play it (about 9 s).
7. The stale `(month, option)` field comment in `RunRecord` is gone.

## Review Triage Log

### 2026-12-11 — Review pass
- verdicts: 38 findings — high 0, medium 6, low 21, false 11, maybe-false 0
- findings:
  - `false` `reject` (blind) The spec is missing from the diff — it was left out of the reviewers' diff on purpose and is committed with the code.
  - `low` `patch` (blind) The playtest minimum's crisis gate and basic activities have no gate id — the check_runner docstring and the spine's as-built now say the crisis gate comes with 7.7 and the basic activities are `activity_errors`, which always fails.
  - `medium` `defer` (blind) Nothing tells 6.6/7.7 to wire in the skipped runs, and SKIP fails a frozen library — deferred (frontmatter); needs an issue.
  - `low` `patch` (blind) `waived_gates` accepted on an unfrozen manifest — `waiver_errors` now refuses it; test added.
  - `false` `reject` (blind) Two minimums are constants, not config — FR-17 marks only the per-year counts «(configuration)»; 12 invitation activities and 3 follow-ups are fixed numbers there.
  - `low` `reject` (blind) `check_min_invitations_per_year` sits before the check section — the Pakke B rule puts new keys right after the moped keys to avoid merge conflicts.
  - `false` `reject` (blind) The epic context is rewritten and loses detail — it is the workflow's compile step from today's sources; the details named are in the code and config.
  - `false` `reject` (blind) Sprint status should be done — the caller's rule for this run is «at most review».
  - `low` `reject` (blind) The as-built paragraph in epics.md is long — cosmetic; it follows the earlier as-built notes' form.
  - `low` `reject` (blind) The runs play on content with schema errors — the check fails anyway, and the runs on the loaded items still inform; skipping adds a branch for no user.
  - `low` `patch` (blind) The free-option share counts locked options and shows no target — counts only unlocked options with amount 0 and prints «(FR-17: at least half)».
  - `low` `patch` (blind) `worst_pair` is the first pair over the limit — now the pair with the largest shared share.
  - `low` `patch` (blind) Gift «half» is dead code; the 30 s assertion can flake — «half» removed; the timing assertion dropped.
  - `low` `reject` (blind) Untested fallback branches; invitation months count all months — fallback-only paths; FR-55 counts «months a year», all of them.
  - `low` `patch` (edge) `for … else` raises when the life completes on the last allowed action — raises only if still active.
  - `low` `reject` (edge) `open_options` shows ok when every run stopped — by design: the always-blocking gate must not fail on an unrelated stop (another story's new `pending`); stopped runs show on every other run gate.
  - `false` `reject` (edge) A same-seed pair with no follow-ups fails for the wrong reason — the verdict is FR-43's: the pair differs in no follow-up.
  - `low` `reject` (edge) No current spending level gives the reason «StopIteration» — the view always marks one; only the message would differ.
  - `false` `reject` (edge) The second reference run's goal 3 isn't gated — FR-9b gates it on goals 1 and 2; goal 3 is reported.
  - `low` `patch` (edge) Locked free options counted — same fix as the blind finding above.
  - `false` `reject` (edge) Invitations per year count flag-gated invitations — FR-17's rule is «whose age range covers it», no flags.
  - `false` `reject` (edge) The mechanism gate counts follow-ups and flagged events — FR-17 asks for events before and after 18, not drawable ones.
  - `low` `patch` (edge) Waivers in an unfrozen manifest — same fix as the blind finding above.
  - `low` `patch` (edge) An error outside `play`'s try is blamed on the seed search — `_last_active_months` moved inside the try; `reference_seed` has its own try.
  - `low` `reject` (edge) The fixture sets the new figure to 1, not 6 — fixture minimums are kept small like the other `check_min_*` (2, 1, 1).
  - `medium` `patch` (edge) The open-option gate sees only the jobs and the experience a policy takes — every hub now probes every option the views show takeable (`take_option`, `buy_moped`, `take_job`) on the side; v1 accepts all (moped_licence 1101, jobs 1223, experience 30 probes); +0.2 s.
  - `medium` `patch` (verification) Month records never checked on a real run — test added against `SelectionSection` and a known invitation month.
  - `medium` `patch` (verification) Activity policies unverified — test added: the second reference run spends more (NOK 102,219 vs 106,990) and ends happier (83 vs 76); slot runs 77/79/81/81.
  - `low` `patch` (verification) `consumer_loans` exemption untested — the mechanism test is parametrized over both.
  - `low` `patch` (verification) `_finish` re-implements rule 13 — goals 1 and 2 now come from `goals.check` with `life_goal` set in turn.
  - `medium` `patch` (intent) The open-option gate compares engine refusals, not the views — same group as the probe above; identity across offer message and views is also structural (one item per option, checked by `option_errors`).
  - `medium` `defer` (intent) SKIP ties the freeze to Story 6.6 — same group as the deferred blind finding.
  - `false` `reject` (intent) The goal gate is stricter than §4.4 — AD-7 makes «goal reachability (FR-9b)» non-waivable, which covers the reference and careless runs.
  - `low` `patch` (intent) Crisis and basic activities have no gate id — same fix as the blind finding above.
  - `low` `reject` (intent) The waivable set is wider than the spine's list — a recorded deviation; the spine is updated in this branch.
  - `false` `reject` (intent) Gate logic sits in shared/content — `check_runner.py` already lived there and imports no slice; the runs are outside it.
  - `low` `patch` (intent) Tests add CI time and assert timing — the timing assertion is dropped; the one end-to-end play stays, since it tests the AC's surface (about 10 s on one xdist worker).
  - `false` `reject` (intent) The epic context is rewritten and the base is behind main — the compile step's output; main is merged before the push.

## Design Notes

**Where the runs live.** `app/seeded_runs.py` imports only `shared` and gets the kernel from `cli.py`, so `cli.py` stays the composition root that runs them (AD-21). It doesn't sit in `shared/content`: only the item check lives there, and the runs need every slice's registrations. Policies read the view as `Any`, like `life/seeds.py`.

**Driver.** `state = new_state(...)`, then `apply(state, adapter.validate_python(action), content, seed, kernel)` and `view(...)` after every action, until `status != "active"`. After each `continue` it records the opened month: active or not, `SelectionSection.event`, arrived messages, and whether an invitation was eligible (one arrived, or `message_eligible` holds for an invitation not yet arrived this game year). At each year's last active month it also records the unseen eligible regular events. At the end it records goal measures (goal 1: `net_savings` ≥ target; goal 2: `debt` 0 and `buffer_measure` ≥ buffer, as `goals.check` does), `goal_result`, `average_from_19`, the ending fact, the follow-up items and the regular events met.

**Policies** (one `Policy` dataclass, every field explicit):
- Gift: `save_all` (option with the largest positive amount), `spend` (the most negative amount), or `half`.
- Jobs: summer jobs in their offer months, a part-time job taken in month 19 (from 20), full-time taken in 54 (from 55); each is skippable.
- Spending: a level per month range (set the month before it applies).
- Surplus to savings each month: the `to_savings` direction's max.
- Activities: n slots with free basic activities, plus optionally the cheapest paid basic one once a month.
- Goal 3: take `experience` in month 56 when the view shows it available.
- Events: the first unlocked option with amount 0, else the first unlocked option. Random runs pick a random unlocked option.

**Run catalogue per library.** reference (goal 1 and goal 3 runs); second reference (same, plus activities); careless a, a3, a4, a5, b, d, e (goal 1 and goal 3 runs); a2 is `skipped` (needs 40 h, Story 6.6); 4 random-choice pairs and 3 same-seed pairs (first vs last unlocked option); a NOK 0 run (gift spent, no job, no saving); slot runs with 1-4 free activities; 21c; the hollow-win run (17b's money chaser) and 17b's boundary runs are `skipped` until the jobs allow 12/25/26/40 h. Goals 1 and 2 are read from one run, since the policy doesn't depend on the goal; goal 3 needs its own run (only the experience goal sees the offer). Reference seeds: the first seed from 20 261 211 whose pengegave is `pengegave_min`, so the gift is worked example 20's 10 000 kr; the careless runs use the same seed.

**Gates from runs.** `goal_reachability` (minimum; reference reaches 1-3, second reference reaches 1-2, careless reaches none), `hollow_win` (minimum; the highest hollow-win ending wellbeing ≤ 49), `months_without_event` (minimum; the most active months after month 1 with no event in one run ≤ 1), `months_without_invitation` (variety; the most months in one game year with none eligible ≤ 2), `follow_ups_per_run` (size; average arrived ≥ 3), `random_pair_overlap` (variety; 3·shared ≤ 2·min(|A|,|B|) in every pair), `same_seed_follow_up` (variety; every pair differs in its arrived follow-ups), `open_options` (always blocking).

**Waivable ids** (AD-7): `regular_events`, `events_per_year`, `boomerang_pairs`, `follow_ups_per_run`, `mechanisms_around_18`, `invitation_activities`, `invitations_per_year`, `months_without_invitation`, `random_pair_overlap`, `same_seed_follow_up`. Never: `offer_messages`, `open_options`, `goal_reachability`, `hollow_win`, `months_without_event`. Crisis events per rule 8 trigger come with Story 7.7. The basic activities are already a library rule (`activity_errors`).

**Mechanisms around 18.** Each listed mechanism needs a regular event reaching below 18 and one reaching 18 or later. The before-18 side is waived for `credit_card` and `consumer_loans` when their FR-18 rows (`credit_card`, `consumer_loan`) open at 18 or later: «where its rules allow it».

**Reports** (`REPORT` lines): goal results with and without the paid activity; the free-option share before 18 from the NOK 0 run (events met with ≥2 options of amount 0); LK20 coverage; drawn events left per game year (min over runs); dropped follow-ups (id, reason, count, #386); ending wellbeing at 1-4 slots; invitations per game year (min/average); 21c's net savings, wellbeing and goals; 17b «not playable yet».

**IDs.** No game text and no content items: no T, M, E, U or A ids used (T-630–T-639 stay free).

**Hub probe (added at review).** At each hub (`pending` none) every played run applies, on the side, every option the views show takeable (`phone.options` → `take_option`, `belongings.moped_offers` → `buy_moped`, `job.offers` → `take_job`, `credit.offer` → `take_card` with its first payment choice, `belongings.gift` → `take_gift_moped` from Story 8.4); `apply` is pure, so the run is unchanged. It probes again whenever the month's takeable set changes, and an open option that makes more options takeable (the licence and the mopeds) has those probed from the state after it, once per game year, unless that state has an open step. A refusal there is an `open_options` failure, deduped per month and option; any other error stops the run (its gates warn). The gate's detail names the hubs probed and the runs that stopped before the end.

**Working place and commands.** Work only in `/Users/saranaess/Documents/IBE160/G13-dahl-eggen-naess-ring/.claude/worktrees/story-8.11` (absolute paths, `cd` in every shell call; never the main checkout or another worktree). Tests use the database `lifemode_b1` (`APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode_b1`), only the affected tests with `-n auto --dist load`, never e2e or the whole suite. If a test needs `backend/tests/kernel_order.txt` or `state_schema.json` regenerated, use `cd backend && uv run python -m tests.test_kernel`, never by hand. Don't commit; the caller commits. `sprint-status.yaml`: change only the 8.11 line.

## Verification

**Commands:**
- `cd backend && uv run python -m app.cli content check` -- expected: exit 0 on today's repo, the run gates `WARN`, the time printed.
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode_b1 uv run pytest tests/test_content_check.py tests/test_seeded_runs.py tests/test_content_loader.py tests/test_cli.py -n auto --dist load` -- expected: pass.
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports` -- expected: clean.

## Auto Run Result

Status: done

**Summary.** `python -m app.cli content check` now plays seeded, in-memory lives on each play library (`backend/app/seeded_runs.py`, kernel from `cli.py`'s `build_kernel()`), beside the item check and the library gates. Every gate has an id and a kind. Before the freeze only schema errors, refused waivers and `open_options` fail; the rest warn. From the freeze every gate fails, except a waived size or variety gate. The FR-58 reports are printed as `REPORT` lines.

**Files.**
- `backend/app/seeded_runs.py` -- new: policies, run catalogue, pure driver, hub probe, run gates and reports.
- `backend/app/shared/content/check_runner.py` -- gate ids/kinds, at-most/skipped gates, waivers, invitation and mechanism gates, opener-aware per-year count, LK20 report with the gift event, the #386 note (`blocked_follow_up_notes`).
- `backend/app/shared/content/check.py` -- `option_flags` for the #386 note, #378 effect-kind message, `opener_months(…, age)`, the two constants.
- `backend/app/cli.py` -- `content check [--root] [--no-runs]`, prints the time.
- `backend/app/shared/engine/content_model.py`, `content/config/{v1,test-v1}/figures.yaml`, `backend/tests/content_fixtures.py` -- `check_min_invitations_per_year`, `LibraryManifest.waived_gates`.
- `backend/pyproject.toml`, `backend/tests/test_boundaries.py` -- contract `seeded-runs-no-slices` and its planting.
- `backend/tests/test_content_check.py`, `backend/tests/test_seeded_runs.py` -- tests.
- `.github/workflows/ci.yml` -- the content-check step's comment only (the command is unchanged).
- `README.md`, `epics.md`, PRD FR-58, spine AD-7 -- as-built notes; `epic-8-context.md` recompiled; `sprint-status.yaml` 8.11 → review.

**Review.** 38 findings: 16 patched (medium 4: the hub probe group (2 rows), month records, activity policies; low 12), 1 group deferred (2 rows, medium: skipped runs until 6.6/7.7), 20 rejected with reasons in the triage log (11 false, 9 low).

**Follow-up review recommended: true.** Three medium entries were patched. The unverified risk: the hub probe is new and blocks the check on any refusal of a takeable option. Since the PR #407 review it also takes the card and buys the mopeds after the licence; v1 accepts both. The consumer loan (7.3) has no offer view yet, so it isn't probed until `_takeable` gets it.

**Verification.** `content check`: exit 0, 0 failed gates, 23 warnings, 10.1 s (the reference run reaches goals 1-3, the second reference goals 1-2, every careless run misses all three; `months_without_event` 10, `months_without_invitation` 3, `follow_ups_per_run` 0.18, `random_pair_overlap` 4 warn; `hollow_win` SKIP). Pytest (content check, seeded runs, loader, cli, boundaries, kernel; lifemode_b1, `-n auto`): 341 passed. `ruff check`, `ruff format --check`, `lint-imports` (5 contracts): clean.

**After the PR #407 reviews.** `content check`: exit 0, 0 failed gates, 23 warnings, 11.2 s (CI's command, local machine), `open_options` 2066 hubs probed over 39 runs. Pytest (seeded runs, content check, boundaries, kernel, openapi, `app/shared/tests`, `app/features/belongings`; lifemode_b1, `-n auto`): 997 passed. `ruff check`, `ruff format --check`, `lint-imports` (5 contracts): clean.

**Residual risks.** The probe takes each option one way only (the card with its first payment choice, the mopeds after the licence alone), so a refusal that only another choice or path meets isn't seen. The loan isn't probed until it has an offer view (7.3). The gift moped card is wired and stub-tested, but no v1 run holds the licence when its offer comes, so it isn't reached on real content (over all v1 runs: card 903, licence 1200, used moped 53, new 26 probes). A run that stops (for example a new `pending` from Story 7.6/7.7) only warns, so the run gates go blind until a policy answers it. The skipped runs fail a frozen library until 6.6/7.7 (deferred).
