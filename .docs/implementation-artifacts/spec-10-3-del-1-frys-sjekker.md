---
title: 'Story 10.3 part 1: the freeze checks'
type: 'feature'
created: '2026-12-12'
status: 'done'
route: 'one-shot'
review_loop_iteration: 0
followup_review_recommended: false
baseline_commit: '2125b692aaaceb89807e0539f92f6b9e248d231c'
context:
  - '{project-root}/.docs/implementation-artifacts/epic-10-context.md'
  - '{project-root}/.docs/implementation-artifacts/spec-8-11-check-the-content-on-every-pull-request.md'
warnings: ['oversized']
deferred:
  - summary: >-
      (Resolved 2026-12-12 after the code review of PR #490: tests/test_content_defaults.py pins every default.) Changing an existing content-model field's default after a freeze changes frozen mechanics under an unchanged fingerprint, since the fingerprint leaves out fields at their default (#178).
    evidence: |-
      Blind, edge-case and verification layers (e.g. MoneyParams.card_payable: bool = False). The spine now states the rule (a default never changes once a version is frozen); a test pinning every content model's and effect params' defaults would enforce it. Before or with part 2.
    location: >-
      backend/app/shared/content/fingerprint.py:_is_default
    severity: medium
  - summary: >-
      v1's months_without_event (14) are crisis months: seeded_runs._record_month reads only selection.event, not selection.crisis, so the non-waivable gate fails a frozen v1.
    evidence: |-
      PRD «Highlight event» counts a crisis event. The fix is in backend/app/seeded_runs.py (Pakke F's file this loop); prerequisite for part 2, written into epics.md and deferred-work.md.
    location: >-
      backend/app/seeded_runs.py:_record_month
    severity: medium
  - summary: >-
      seeded_runs.crisis_coverage keeps its own trigger table and whole-year loop beside check_runner's gate.
    evidence: |-
      A test pins the tables equal, not the loops; reuse when seeded_runs.py is next opened.
    location: >-
      backend/app/seeded_runs.py:crisis_coverage
    severity: low
---

<intent-contract>

## Intent

**Problem:** The freeze PR (Story 10.3 part 2) will set `frozen: true` on library v1, but the checks that make a freeze safe are missing or partial: a frozen library can name an unfrozen config (NFR-4), the playtest minimum's crisis part has no gate (#406), a waiver of the schema or the basic activities is refused only as «unknown», a template that gains a placeholder keeps its fingerprint (AD-13, #123), a defaulted field added to a content model moves every frozen fingerprint (#178), and `content fingerprint` prints a hash for a partly loaded version (spec 2.1's deferred list).

**Approach:** Part 1 of Story 10.3 (split 2026-12-12, written into `epics.md`): build every freeze check in `shared/content` and `cli.py`, so part 2 only tunes the figures (#48), sets `frozen: true` and the fingerprints, and lists its `waived_gates`. Nothing is frozen here and no figure changes.

Cites: FR-58, FR-32b (crisis events per trigger), FR-46b, FR-53, FR-33, FR-9b, FR-48; NFR-4; AD-7, AD-13; no UX-DR (no screen). Issues #126 (closed), #178, #406, #123, #48 (part 2).

## Boundaries & Constraints

**Always:**
- **Frozen library, frozen config:** a library manifest with `frozen: true` whose named config loaded with `frozen: false` is a schema error on the library manifest (AD-7, NFR-4). The config is not hashed into the library; each keeps its own fingerprint.
- **`waived_gates`** (built in 8.11) stays as is: only size and variety gate ids, only in a frozen library, in the fingerprint.
- **Playtest minimum, never waivable:** the eight parts get ids: `schema`, `open_options`, `goal_reachability`, `hollow_win`, `months_without_event`, `offer_messages`, `crisis_events`, `basic_activities`. A waiver of any of them is a schema error «can't be waived; it is part of the playtest minimum». `schema` and `basic_activities` stay schema errors (they always fail), so they have no gate line; they exist only so a waiver of them is refused by name.
- **Crisis gate** `crisis_events` (kind `minimum`): for each rule 8 trigger and each game year it can occur in (below zero 15-19; missed minimum and debt from 18, when the card opens), a crisis event of that trigger whose age range covers the year. `actual` = covered cells, `limit` = all cells (9). A cell only the `general` fallback covers counts as missing (PRD FR-32b: «covers every trigger that can occur at each age»). A library gate in `check_runner`, so it runs with `--no-runs` and on test-v1 too. The table matches `seeded_runs.CRISIS_TRIGGER_AGES` (the report), checked by a test.
- **When gates stop:** unchanged AD-7 rule: while a library is unfrozen only `open_options` fails; every other gate, the minimum included, prints `WARN`. So `months_without_event` (14 on v1 today) stays a `minimum` gate that fails only once v1 is frozen, and CI on main stays green while Pakke F works on content.
- **Placeholders in the fingerprint:** a text field (`Text`, `SourceText`, also inside a list such as a crisis event's `steps`) contributes the sorted set of its placeholder names (`{name}`, `{name:arg}` → `name`); a text with no placeholder contributes nothing, so wording-only edits keep the fingerprint.
- **Defaults (#178):** `canonical` leaves out a model field whose value equals its default, so adding a defaulted field to a content model, an effect's params or the manifest keeps every frozen fingerprint.
- **`content fingerprint`:** prints a version's fingerprint only when all its files loaded and checked (the only errors left may be the freeze's own: the fingerprint mismatch, the unfrozen config); exits 1 on any error, each on stderr.

**Never:** set `frozen: true`, change a figure (#48), touch `content/library/v1/`, `seeded_runs.py`, `kernel.py`, `belongings` or `work`; hash the config into the library; build `content/config/backfill.yaml` (no field has been added after a freeze yet).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Frozen library, unfrozen config | library `frozen: true`, config `frozen: false` | `ERROR library/v1/manifest.yaml: frozen: …config 'v1' isn't frozen…`; exit 1 | schema error |
| Both frozen | config and library frozen with their fingerprints | no error | — |
| Waiver of a minimum part | frozen, `waived_gates: [crisis_events]` (each of the 8) | `ERROR …'crisis_events' can't be waived; it is part of the playtest minimum` | schema error |
| Crisis gap, unfrozen | no `debt` event at 18 | `WARN … crisis events per trigger and age [crisis_events]: 8 (minimum 9); missing: debt at 18` | warn |
| Crisis gap, frozen | same, frozen | `FAIL …` and exit 1 | gate fails |
| Placeholder added | frozen tree, `{month}` added to a message text | fingerprint mismatch error; exit 1 | schema error |
| Wording change | frozen tree, same placeholders, new words | no error | — |
| Defaulted field added | a model subclass with one more defaulted field | same canonical form | — |
| Broken file | an event file that fails its schema | `content fingerprint` prints no line for that library, prints the config's, exits 1 | errors on stderr |
| Freeze workflow | `frozen: true`, no fingerprint yet | prints the fingerprint, exits 1 (mismatch) | — |

</intent-contract>

## Code Map

- `backend/app/shared/content/fingerprint.py` -- `canonical()`: walk fields with their annotations; text → placeholder names; skip defaults.
- `backend/app/shared/content/check.py:209,417` -- `PLACEHOLDER` and `_placeholder_name`: the one placeholder parse to reuse.
- `backend/app/shared/engine/content_model.py:67-84` -- `Text`, `SourceText`, `text_marker` (read only; CrisisEvent `steps: list[Text]` is the one nested text field).
- `backend/app/shared/content/loader.py` -- `_load_config`, `_load_library`, `_check_frozen`, `LoadResult.fingerprints`: frozen-config rule and complete-only fingerprints.
- `backend/app/shared/content/check_runner.py` -- `GATE_KINDS`, `WAIVABLE_GATES`, `waiver_errors`, `run_content_check`; add `crisis_events`, `PLAYTEST_MINIMUM`, `crisis_gate`; docstring.
- `backend/app/seeded_runs.py:1453-1480` -- `CRISIS_TRIGGER_AGES`, `crisis_coverage` (read only: the report stays).
- `backend/app/cli.py:253` -- `content_fingerprint`.
- `backend/tests/content_fixtures.py` -- `Tree`: add `freeze()` (config, then library, with fingerprints).
- `backend/tests/test_content_check.py`, `tests/test_content_loader.py` -- freeze tests now freeze the config too.
- `.docs/planning-artifacts/epics.md` (Story 10.3), `ARCHITECTURE-SPINE.md` (AD-7), `deferred-work.md`, `sprint-status.yaml`.

## Tasks & Acceptance

**Execution:**
- `backend/app/shared/content/fingerprint.py` -- annotation-aware `canonical`, `placeholder_names`, default skipping -- AD-13, #178.
- `backend/app/shared/content/loader.py` -- frozen library needs a frozen config; fingerprints only for complete versions; library checked against a config whose only error is its freeze mismatch -- AD-7, spec 2.1 deferred.
- `backend/app/shared/content/check_runner.py` -- `crisis_events` gate, `PLAYTEST_MINIMUM` with `schema`/`basic_activities`, waiver message -- #406, AC 3.
- `backend/app/cli.py` -- `content fingerprint` prints complete versions only; docstring.
- `backend/tests/content_fixtures.py` -- `Tree.freeze`.
- `backend/tests/test_content_check.py` -- crisis gate (warn, fail when frozen, fallback counts missing, table matches the report), waiver refused for each of the 8, placeholder fingerprint (fails / passes), frozen config rule through the CLI.
- `backend/tests/test_content_loader.py` -- defaults keep canonical, nested crisis steps, `content fingerprint` on a broken tree and in the freeze workflow.
- docs -- epics split, spine as-built, deferred-work resolved, sprint-status `in-progress`.

**Acceptance Criteria:**
- Given library v1 today, when `python -m app.cli content check` runs, then it exits 0 with `ok` on `crisis_events` (9 of 9) and the same four WARN lines as before.
- Given a frozen fixture, when a test adds a placeholder to a template, then `content check` exits 1 on the fingerprint; when it only rewords, then it exits 0.
- Given a frozen fixture, when its manifest waives any one of the eight minimum ids, then the check exits 1 naming that id.

## Spec Change Log

### 2026-12-13 — Group decision (#495)
- The end check for the examiner users (`slutt-*` on v1 in `backend/tests/test_ending_players.py`) stays strict before the freeze; it is not turned into a warning like AD-7's gates.
- Part 2 (the freeze PR) re-checks it after the tuning and `frozen: true`: every examiner user still reaches its ending on frozen v1, or its policy is re-recorded in the same PR. Written into Story 10.3's split paragraph in `epics.md`.

### 2026-12-12 — Follow-up: code review of PR #490 (`/code-review high`)
- Finding: `fingerprint._is_default` drops a field at its default, so changing a default after the freeze (e.g. `MoneyParams.card_payable` False → True) changes a frozen version's mechanics under an unchanged fingerprint (NFR-4). It was deferred in the review pass above; the coordinator asked for it now.
- Amended: added `backend/tests/test_content_defaults.py` and `backend/tests/content_defaults.json`. Chosen over hashing defaults into the fingerprint, which would undo #178 (a new defaulted field would move every frozen fingerprint again). The test finds the models itself (every `ContentModel` subclass in `app` after `build_kernel()` imports the slices, plus every `param_model` in the effect table), records each defaulted field's default in `canonical` form, and fails on a changed or removed default with the reason (keep the default and add a field, or a new version folder; edit by hand only while nothing is frozen) and on a new one until `python -m tests.test_content_defaults` adds it. The writer is append-only, like AD-7's backfill entries. Spine AD-7 Loading and `deferred-work.md` updated.
- KEEP: the default skipping in `canonical` (#178) and everything else in part 1.

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 30 findings — high 0, medium 8, low 16, false 6, maybe-false 0
- findings:
  - `[medium]` `[defer]` (blind 1) A changed default goes unnoticed by the fingerprint — real trade-off of #178's fix; spine now says a default never changes after a freeze; the pinning test is deferred (frontmatter).
  - `[medium]` `[patch]` (blind 2) Part 2 is blocked by `months_without_event` with nothing tracking it — added a `deferred-work.md` entry and named it as part 2's prerequisite in the epics split; the fix itself is in `seeded_runs.py` (deferred, frontmatter).
  - `[low]` `[patch]` (blind 3) Stale fingerprint sentence in `content_model.py`'s docstring — reworded (docstring only).
  - `[low]` `[reject]` (blind 4) Spine keeps the Manifest/backfill sentences beside the as-built note — the as-built note is the spine's convention (8.11 did the same) and says what is built; the backfill rule still applies to a field that needs it.
  - `[low]` `[reject]` (blind 5) Crisis gate's card age is fixed at 18, not read from config — `ADULT_FROM_MONTHS` is the content model's own rule for adult crisis triggers; the card's FR-18 row isn't being tuned (#48 tunes figures, not unlock ages), and reading config adds branches.
  - `[low]` `[reject]` (blind 6) Trigger table and loop exist twice — a test pins the tables; reuse needs `seeded_runs.py` (not ours this loop); recorded in deferred (frontmatter, low).
  - `[medium]` `[patch]` (blind 7) Nothing asserts v1's crisis coverage — repo test now pins 9 of 9 on v1 and test-v1.
  - `[low]` `[patch]` (blind 8) `Tree.freeze()` raises a bare KeyError on a broken tree — it now asserts with the loader's errors.
  - `[low]` `[patch]` (blind 9) `waived_gates` items in `deferred-work.md` still read as open — both marked resolved.
  - `[low]` `[reject]` (blind 10) A placeholder's argument (`{month:+3}`) isn't in the fingerprint — the story counts the set of placeholder names, which is what a stored item captures; the argument changes no captured parameter.
  - `[low]` `[reject]` (blind 11) `fingerprint.py` imports `check.py` — one placeholder parser, no cycle (lint-imports clean, loader already imports both); moving it is churn.
  - `[low]` `[patch]` (blind 12) Crisis-steps test docstring doesn't match — the step-count change is now its own assertion with unchanged placeholders.
  - `[low]` `[patch]` (blind 13) Frozen-config test replaces the whole config manifest — now sets only `frozen` and drops `fingerprint`.
  - `[false]` `[reject]` (blind 14) `get_default(call_default_factory=True)` breaks on a data-taking factory — no content model or effect params has one; the loud failure on an unreachable case is correct behaviour.
  - `[false]` `[reject]` (blind 15) The oversized spec records no review — this entry is that review.
  - `[false]` `[reject]` (intent 1) The crisis gate counts 9 cells, not 3 triggers — the PRD (FR-32b, addendum «Every trigger is covered at each age») is the stricter source; spec Boundaries and Design Note 3 record it; v1 passes 9 of 9.
  - `[false]` `[reject]` (intent 2) #406's careful crisis policy isn't exercised — Story 7.7 built it in `seeded_runs.py` (`Policy.crisis`, `CAREFUL_CRISIS`); only the gate was left, and this change builds it.
  - `[low]` `[patch]` (intent 3) Part 2's prerequisite is only in the as-built note — same root as blind 2; now in the split paragraph.
  - `[false]` `[reject]` (intent 4) `waived_gates` isn't added to the v1 manifest — any waiver in an unfrozen manifest is a schema error (8.11); the freeze PR adds them.
  - `[low]` `[reject]` (intent 5) Defaults fix is beyond the six items — the intent names #178 and asks whether it is done; documented in spine and spec.
  - `[low]` `[reject]` (intent 6) The placeholder CLI test uses a message only — the AC asks for one frozen-fixture template; `canonical` treats every text field alike, and unit tests cover nested texts.
  - `[false]` `[reject]` (intent 7) The epics split doesn't match Story 1.9's — 1.9 records its split in its spec (code first, deploy after), not in `epics.md`; this split is written in both.
  - `[medium]` `[patch]` (verification 1) No test that a clean library under a stale frozen config stays out and the check exits 1 — test extended (library not in the content set, `content check --no-runs` exits 1 with the mismatch).
  - `[medium]` `[patch]` (verification 2) Only a library-side break is tested for `content fingerprint` — a config-side break is added (neither line printed, exit 1).
  - `[medium]` `[patch]` (verification 3 = blind 7) Same as blind 7.
  - `[low]` `[patch]` (edge 2) Two same-trigger events that split a year report a false gap — the gate now counts a cell covered when every month of the year is inside some event of that trigger; test added.
  - `[low]` `[reject]` (edge 4) `content fingerprint` prints a fingerprint over a refused waiver — the waiver check is the content check's, which CI runs on the same PR and which fails; the fingerprint is over what the manifest says.
  - `[medium]` `[defer]` (verification 4) A changed default can change frozen content without moving the fingerprint — same root as blind 1; deferred.
  - `[medium]` `[defer]` (edge 1) Same as blind 1 (a changed default after a freeze) — deferred.
  - `[low]` `[patch]` (edge 3) `Tree.freeze()` KeyError on a broken tree — same root as blind 8; patched there.

## Design Notes

**Decisions made without a human (the group may turn them before the freeze):**
1. *Frozen config rule as an error, not a hash of the config in the library* -- simpler, and part 2 freezes both in one PR anyway; the deferred item offered both.
2. *`months_without_event` stays blocking only when frozen* -- the existing AD-7 rule for every gate but open options; no per-gate switch, so CI on main stays green. The 14 months on v1 are crisis months: `seeded_runs._record_month` reads only `selection.event`, while a crisis event sits in `selection.crisis` (Story 7.7). PRD «Highlight event» counts a crisis event, so the gate over-counts. The fix is in `seeded_runs.py` (Pakke F's file) and is an open point for part 2.
3. *Crisis cells covered only by `general` count as missing* -- FR-32b and the addendum ask for each trigger at each age.
4. *Skip defaults instead of building `backfill.yaml` now (#178)* -- the issue's own options; the backfill file stays AD-7's way for a later field whose old versions need another value or a required figure, built when first needed.
5. *Text with no placeholder contributes nothing* -- so the existing fingerprints of placeholder-free texts and adding an optional plain text stay text-only edits.

## Verification

**Commands:**
- `cd backend; uv run pytest tests/test_content_check.py tests/test_content_loader.py tests/test_cli.py tests/test_seeded_runs.py -q` -- expected: pass.
- `uv run ruff check . ; uv run ruff format --check . ; uv run lint-imports --no-cache` -- expected: clean.
- `uv run python -m app.cli content check` -- expected: exit 0, `crisis_events` ok.
- `uv run python -m app.cli content fingerprint` -- expected: four lines, exit 0.

## Auto Run Result

Status: done (part 1 of Story 10.3; the story stays `in-progress` in sprint-status until part 2, the freeze PR). *(2026-12-14, #568)* Part 2 is cut, so the story is done with part 1. The tuning is tracked in #48 (`sprint-change-proposal-2026-12-14.md`).

**Summary.** The freeze checks: a frozen library needs a frozen config; the playtest minimum's eight parts have ids and none can be waived; the crisis gate `crisis_events` (9 cells, month by month, `general` doesn't count); the fingerprint counts each text by its placeholder names and leaves out fields at their default (#178); `content fingerprint` prints only complete versions and exits 1 on any error. Nothing frozen, no figure changed, no content touched.

**Files.**
- `backend/app/shared/content/fingerprint.py` -- annotation-aware `canonical`, `placeholder_names`, default skipping.
- `backend/app/shared/content/loader.py` -- frozen config rule; fingerprints only for complete versions; libraries checked against a config whose only error is its freeze mismatch.
- `backend/app/shared/content/check_runner.py` -- `crisis_events` gate, `CRISIS_TRIGGER_AGES`, `PLAYTEST_MINIMUM`, waiver message, docstring.
- `backend/app/shared/content/check.py` -- `_placeholder_name` made public (`placeholder_name`) for the fingerprint.
- `backend/app/shared/engine/content_model.py` -- module docstring only.
- `backend/app/cli.py` -- `content fingerprint` docstrings.
- `backend/tests/content_fixtures.py`, `tests/test_content_check.py`, `tests/test_content_loader.py` -- `Tree.freeze`, crisis gate, waivers, placeholder fingerprint, defaults, fingerprint command, frozen config.
- `.docs/planning-artifacts/epics.md` (split and as-built), `ARCHITECTURE-SPINE.md` (AD-7 as-built), `deferred-work.md`, `sprint-status.yaml` (10.3 `in-progress`).

**Review.** 30 findings: 13 rows patched in 10 entries (medium 4 entries: the part-2 prerequisite tracked, v1's crisis coverage pinned, the stale-config library test, the config-side fingerprint test; low 6 entries), 3 deferred (a test pinning model defaults, medium; the crisis-month count in `seeded_runs.py`, medium; the duplicated trigger table, low), 15 rejected with reasons in the triage log (6 false, 9 low). Follow-up review: false. Four medium entries were patched, but they are tests and docs; the one code patch (the month-by-month crisis cell) is low and tested, so no unverified risk can be named.

**Verification.**
- pytest `tests/test_content_check.py tests/test_content_loader.py tests/test_cli.py tests/test_seeded_runs.py` before the review patches: 370 passed, 13 errors (DB-backed tests in `test_cli.py` and one in `test_content_loader.py`: no `DATABASE_URL` locally, setup error; CI runs them). After the patches: `test_content_check.py` and `test_content_loader.py`: 315 passed, 1 deselected (`test_missing_id_in_a_request_is_internal_error_with_one_log_line`, needs the database).
- ruff check, ruff format --check, lint-imports (5 contracts kept): clean.
- `content check`: exit 0, 0 failed gates, 16 warnings; v1's WARN lines as before (offer_messages 7/8, months_without_event 14, months_without_invitation 3, follow_ups_per_run 2.17); `crisis_events` 9 of 9 on v1 and test-v1.
- `content fingerprint`: four lines, exit 0.

**Residual risks.** Every version's fingerprint changed (nothing frozen, so nothing breaks; part 2 takes fresh values). Changing an existing field's default after the freeze fails `tests/test_content_defaults.py` (added after the code review of PR #490). Part 2 can't go green until `seeded_runs._record_month` counts crisis months.

