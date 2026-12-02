---
title: 'Story 2.1: Write game figures and events as checked YAML'
type: 'feature'
created: '2026-12-01'
status: 'done'
baseline_commit: '75cdabb3a6e227bc00cc5935005d1e29834999c2'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-2-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The game has no figures and no events yet. Every later story needs one source of truth for Rule Set v1 figures and for events, and a broken content file must never reach a player (FR-17, FR-58, NFR-4, NFR-9; AD-1, AD-6, AD-7, AD-16, AD-21). No UX-DR: the story has no UI.

**Approach:** Add the repo-root `content/` with config `v1` and `test-v1`, library `v1` (manifest, `lists.yaml`, starter events), the engine's Pydantic content model, and a loader in `shared/content/` that validates every version at startup through one `check_item` function, computes each version's fingerprint over its non-text fields, and refuses to start on any error. A `content check` CLI command runs the same checks and the FR-58 gates in CI.

**Decisions:**
- Config `v1` holds the figures this story names (`start_year`, the wellbeing threshold and band offset, the active months, the pengegave range and step), Epic 2's other figures (the wellbeing start values and the weights per goal), the prices the starter events cite, and the content check's minimums (FR-17). Later stories add their own figures, which is allowed because `v1` isn't frozen.
- The schema in this story covers regular events and `lists.yaml`. Crisis events, the card warning, activities, messages, open options, texts, expenses and typed option effects (job, loans, ...) are added by the stories that use them.
- Claude writes the starter set in Norwegian, at least 8 regular events and one boomerang pair, for the content lead to review in the PR. The fixed pengegave event belongs to Story 2.3.
- `cli clear-game-data` comes with the `playthroughs` table in Story 2.2. This story names it in the missing-id error and in the PR template.

## Boundaries & Constraints

**Always:**
- The content model lives in `app/shared/engine/content_model.py`, which stays pure (AD-1). `app/shared/content/` only reads YAML, runs `check_item`, fingerprints and reports.
- Every model forbids unknown keys. Amounts are `int`. Rates and weights are `Decimal`, read only from quoted strings. A YAML float anywhere fails the load (AD-6).
- Collections come back sorted by content id (AD-6).
- Versions are ordered by the integer after `v`. A `test-vN` folder is never a candidate, and a library can't name a test config.
- One YAML file per item, with the file stem equal to the item id.
- While a version is unfrozen, only the schema gate fails. The size gates (FR-17: regular events, events per in-game year, boomerang pairs) warn, and they fail once the manifest says `frozen: true`. For a frozen version, the manifest's fingerprint must match the computed one.

**Never:**
- No content in the database.
- No default for a game figure in code.
- No `float`.
- Tests never read `content/config/v1` or `content/library/v1`, except the content-check test on the repo content (Design Notes).
- No pinning logic, no backfill file, and no freeze or removed-folder gates: those come with Stories 2.2 and 10.3.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Valid content | repo `content/` | app starts; `app.state.content` has config v1, test-v1, library v1 with fingerprints; `content check` exits 0 and reports size gates as warnings | N/A |
| Float figure | `value: 0.4` in a config | load fails naming file and field | startup raises; check exits 1 |
| Year or month name in game text | option text «I mars 2027 …» | schema error for that item | fail |
| Bad reference | unknown flag, mechanism, sender, LK20 code, param key; follow-up whose flag no opener option sets; lone boomerang half; delay outside 2 ≤ min ≤ max ≤ 12 | one error per problem, all listed | fail |
| Derived flag set by option | option sets `owns_moped` | error (AD-16) | fail |
| Regular event without free option | every option has `money < 0` or `monthly_cost > 0` | error | fail |
| Frozen fingerprint mismatch | manifest `frozen: true`, stale fingerprint | error | fail |
| Missing id in a state | lookup of `E-999` in library v1 | `ContentIdMissing(kind, id, version)`; API answers `500 internal_error`; one error log line with the id and `python -m app.cli clear-game-data` | never a bare `KeyError` |

</frozen-after-approval>

## Code Map

- `backend/app/main.py` -- `create_app(kernel, settings)`: load content here (optional `content` param for tests) and store it on `app.state.content`, so a broken file stops startup.
- `backend/app/cli.py` -- argparse root; add `content check` and `content fingerprint`.
- `backend/app/shared/api/middleware.py` -- `AccessMiddleware` turns unhandled exceptions into `500 internal_error`; extend it to log `ContentIdMissing` with id and command (Starlette's handlers run outside it, Story 1.1 note).
- `backend/app/shared/api/health.py` -- docstring says content joins in 2.1; content is loaded before the app exists, so only the docstring changes.
- `backend/app/shared/engine/ruff.toml`, `pyproject.toml` `[tool.importlinter]` -- engine may not import `app.shared.content`; keep it so.
- `backend/tests/conftest.py` -- `app` fixture builds `create_app(build_kernel(), settings)`; reuse.
- `backend/Dockerfile`, `.dockerignore` -- image must copy `content/` to `/srv/content` (path = `parents[4]` of `app/shared/content/paths.py`).
- `.github/workflows/ci.yml` -- backend job; add the content check step.
- `.github/pull_request_template.md` -- add the removed/renamed-id line.
- Sources: PRD addendum «Event schema», «Fixed lists»; brief addendum «Parameters»; PRD glossary «Mechanism» (10 names); quiz LK20 codes (MAT01-06, SAF01-05, MAT05-04, SAK01-01); `activity-catalogue.md` for cited prices.

## Tasks & Acceptance

**Execution:**
- [x] `backend/pyproject.toml`, `backend/uv.lock` -- add `pyyaml` via `uv add` -- YAML parsing.
- [x] `backend/app/shared/engine/content_model.py` -- `Figure[T]` (value, rule_set_row, source, seen: date, status), `ConfigFigures`, `ConfigManifest`, `LibraryManifest` (config, frozen, fingerprint?), `Lists`, `AgeRange` (`"15y0m"` strings, 15y0m–19y11m, from ≤ to), `Sender`, `Boomerang`, `SourceRef` (`param` or `citation`+`seen`), `Option` (text, money, monthly_cost ≥ 0, card_payable, binding_months ≥ 0, stress/social required in ±20, flags_set/flags_cleared with text, tip?, ending_text?), `Event` (type `regular`, 2–4 options), `ConfigVersion`, `LibraryVersion` with `event(id)`, `ContentSet`, `ContentIdMissing`; text fields marked with a `Text` annotation for the fingerprint -- AD-1, AD-7.
- [x] `backend/app/shared/content/` -- `paths.py` (default root), `yaml_io.py` (safe load, duplicate keys and floats rejected), `check.py` (`check_item(kind, raw, ctx) -> (item | None, errors)`: schema, list names, references, year/month rule), `fingerprint.py`, `loader.py` (`load_content(root) -> ContentSet`, collecting all errors; `ContentLoadError`), `check_runner.py` (gates + report) -- AD-7.
- [x] `content/config/{v1,test-v1}/` (`manifest.yaml`, `figures.yaml`), `content/library/v1/` (`manifest.yaml`, `lists.yaml`, `events/E-0NN.yaml`) -- figures with row, source, date; at least 8 starter events, each with a free option, at least 2 that need no flags, aren't follow-ups and cover each in-game year 15–19, and one boomerang pair.
- [x] `backend/app/main.py`, `backend/app/cli.py`, `backend/app/shared/api/middleware.py` -- wire load, the CLI and the missing-id 500.
- [x] `backend/Dockerfile`, `.dockerignore`, `.github/workflows/ci.yml`, `.github/pull_request_template.md`, `README.md` (content check command) -- ship and check content.
- [x] `backend/app/shared/tests/test_content_model.py` -- pure model tests with items built in code: Decimal from string, float refused, age range, option limits, `event()` raising `ContentIdMissing`.
- [x] `backend/tests/test_content_loader.py`, `test_content_check.py` -- every I/O row on tmp fixture trees; fingerprint ignores text-only edits and changes on a non-text edit; the repo content passes `content check`; API missing-id 500 + log line via a test-only route.

**Acceptance Criteria:**
- Given the repo content, when `docker compose up` starts the backend, then `/api/health` is 200 and the backend log has no content error.
- Given a PR, when CI runs, then the backend job runs `python -m app.cli content check` and fails on any schema error.
- Given config v1, when read, then every figure carries its Rule Set row, source and date, including `start_year` 2026, threshold 50, band offset 10, active months [1, 4, 7, 10], pengegave 10,000–30,000 step 1,000.

## Implementation Notes

- **Fingerprint and `frozen`:** the manifest's own fields (minus `fingerprint`) count, so `frozen: false → true` changes it. To freeze: set `frozen: true`, run `content fingerprint` (it prints even on a mismatch), paste the value.
- **Text kinds:** `Text` (game text: fingerprint-excluded and under the year/month rule) and `SourceText` (`source`, `rule_set_row`, citations: fingerprint-excluded, exempt from the rule).
- **Senders:** `lists.yaml` holds `{id, kind, name}`; an event's `Sender` is `{id, text}`. Ids are English: `emma`, `jonas`, `amir`, `ida`, `family` («Mamma»), `boss` («Sjefen»), `bank` («Banken»). The starter pair is `jonas_borrows` with the content flag `lent_money_to_jonas`.
- **Amounts trace to params:** when an event's sources are all params, each non-zero `abs(money)` and `monthly_cost` must equal one cited param's value; an event with a citation is exempt.
- **E-008:** a year's binding (NOK 349 a month, `price_gym_month`) against month by month without binding (NOK 529, new figure `price_gym_month_no_binding`). Changed in human review (2026-12-02): the first version offered a NOK 199 day pass, but that figure is Fresh Fitness's same-day drop-in trial, and young people choose between binding and no binding, not day passes. No chain publishes a no-binding price, so 529 is an estimate (status `tuning`): Fresh Fitness says «noe høyere» than 349, and the group puts the surcharge at NOK 160-200.
- **YAML:** only plain decimal ints load; octal, base 60, `0x`/`0b` and `1_000` are refused. Hidden and OS files (`.*`, `Thumbs.db`, `desktop.ini`) are skipped. A tree without a `vN` config or library fails.
- **Placeholders:** `{name}` or `{name:arg}`; a name not in `lists.yaml` is an error.
- **Check minimums** carry `rule_set_row: "None: content check minimum, PRD FR-17 …"`, since they aren't Rule Set rows.
- **Tests and content:** conftest's `content` fixture is an empty `ContentSet`; `cli openapi` also passes an empty set, so no test reads the play library except `test_repo_content_passes_the_content_check`.
- **Life goal keys** in the weights: `save_big`, `debt_free`, `experience` (Story 2.2 may rename).
- **`test-v1` config** is a copy of `v1`, unfrozen, so later stories can add figures to both.

## Spec Change Log

- 2026-12-02, human review of PR #180: E-008's flexible option is now a no-binding monthly price (`price_gym_month_no_binding`, 529) instead of a day pass (`price_gym_day_pass`, 199, removed); four option texts in E-001, E-002, E-004 and E-005 reworded to read naturally. See Implementation Notes, E-008.

## Review Triage Log

Review pass 1 (blind, edge-case, verification-gap):

| # | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|
| 1 | Optional `Text` fields (`tip`, `ending_text`, `citation`) untested for the year rule and the fingerprint | medium | Gap layer: only plain `Text` fields are edited in the tests; the Union branch of `text_marker` has no test | patch |
| 2 | Events-per-year gate: `requires_flags` exclusion not tested on its own | medium | Gap layer: the only excluded fixture is both a follow-up and flag-gated | patch |
| 3 | Frozen config fingerprint mismatch untested | medium | Gap layer: both frozen tests freeze the library only | patch |
| 4 | Loader guards untested (not a version folder, unexpected entry, non-`.yaml` event file, empty file, unknown config, missing file) | medium | Gap and blind layers; grep finds each message only in `loader.py` | patch |
| 5 | `content fingerprint` error path untested; fingerprint printed for a partly failing library | low | Gap and edge layers; matters first at the freeze | defer |
| 6 | `ListedSender.name` is `Text` but `lists.yaml` texts skip the year and month rule | low | `check_item` runs `_text_errors` only for `Event` | patch |
| 7 | Option amounts aren't checked against the cited params | medium | Addendum: «every amount traces to a parameter or a citation»; only the presence of `source` is checked, so a tuned figure leaves the event stale. Every starter amount equals a cited value | patch |
| 8 | Year rule rejects amounts 1900-2099 and the name «August» with a misleading message | low | `YEAR` matches `2000`; amounts come from the engine, so the refusal stands, and the message is corrected | patch |
| 9 | Frozen library not tied to a frozen config | medium | Real, but the frozen Never excludes freeze gates (Story 10.3) | defer |
| 10 | Size gates always fail when frozen; no `waived_gates` | medium | Real, but waivers are freeze work (#126, Story 10.3), excluded by the frozen Never | defer |
| 11 | Fingerprint includes `Figure.seen`, `status` and `SourceRef.seen` | low | AD-7 says «all non-text fields»; a change matters only after a freeze; fix needs a new marker kind | reject |
| 12 | `sprint-status.yaml` says `in-progress`, spec `in-review` | false | Step 5 sets `review`; it is in-progress until then by design | reject |
| 13 | E-008: binding costs the same as no binding and gets the better effect | medium | Text and both options at `monthly_cost: 349` confirmed: a hollow choice | patch |
| 14 | Game ages 15-19 written separately in `check_runner.py` | low | `GAME_AGES` duplicates `MIN_AGE_MONTHS`/`MAX_AGE_MONTHS`; direct correction | patch |
| 15 | An event can require a flag no option sets | low | No starter event does; reachability is the seeded check's job (8.11) | reject |
| 16 | Follow-up age range unreachable from opener plus delay | medium | Real; dropping and reporting unreachable follow-ups is Story 5.5 / 8.11 | defer |
| 17 | One schema error also yields «has no opener» on its follow-up | low | Real but rare; the first error names the cause; fix adds branches | reject |
| 18 | YAML loading crashes: unhashable complex key (`TypeError`), recursive alias (`RecursionError`) | medium | Both reproduced by the edge layer; `load_yaml` catches only `YAMLError` | patch |
| 19 | YAML 1.1 ints: `-0500` loads as −320, `1:30` as 90 | high | Reproduced here with `yaml.safe_load`: silent wrong amounts | patch |
| 20 | `AgeRange` accepts `from_:` (`validate_by_name=True`) | low | Reproduced; breaks «forbids unknown keys»; direct correction | patch |
| 21 | Missing library or config version is a bare `KeyError` | low | Pinning is Story 2.2 (frozen Never) | reject |
| 22 | Content check doesn't report LK20 coverage | low | FR-58 report, part of Story 8.11's reports | defer |
| 23 | Content errors logged twice at startup | low | Cosmetic; not everyday | reject |
| 24 | Config ranges: `wellbeing_band_offset`, threshold + offset > 100, `start_year`, `check_min_*` = 0; `active_months` leaving more than two quiet months in a row | medium | `_in_range` checks none of these; PRD FR-46a's two-quiet-months rule | patch |
| 25 | Mixed id language (`lant_bort_til_jonas`, `jonas_laaner`, `familien`, `sjefen`, `banken` next to English ids) | medium | Ids cost a game-data clear to rename later; rename now while nothing references them | patch |
| 26 | `test-v1` is a hand copy with no drift check | low | Meant to diverge for worked examples | reject |
| 27 | `ContentIdMissing` log line lacks structured `kind`, `id`, `version` | low | Direct correction in the middleware `extra` | patch |
| 28 | Hidden or OS files (`.DS_Store`, `Thumbs.db`, `.gitkeep`) fail the load | medium | `_unexpected`/`_event_files`/`_version_dirs` report every entry; one stray file stops startup | patch |
| 29 | No version folders: startup and check pass with no playable content | medium | `collect_content` adds no error for empty `config/` or `library/` | patch |
| 30 | `check_min_*` figures have no Rule Set row | low | The spec's Decisions name them as content-check minimums (FR-17); the row says so | reject |

## Design Notes

- **Free option:** `money >= 0` and `monthly_cost == 0`. Story 2.5 adds typed effects and can refine this.
- **Year rule:** a game text fails on `\b(19|20)\d{2}\b`, or on a Norwegian month name (januar–desember, whole word, any case) once the listed `{placeholder}` tokens are stripped. `source` and `seen` are exempt.
- **Covers a year:** age `from ≤ Ny0m` and `to ≥ Ny11m`.
- **Fingerprint:** SHA-256 over canonical JSON (sorted keys, Decimal as str) of each version's manifest without `fingerprint`, and of every item's non-`Text` fields, in id order.
- **Starter-set test:** the AC is a property of library v1, so `test_content_check.py` calls the content-check runner on the repo content and asserts the per-year and boomerang counts. It is the content check, not a worked-example test, so AD-7's rule holds.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache` -- expected: clean
- `cd backend && uv run python -m app.cli content check` -- expected: exit 0, size gates reported as warnings
- `cd backend && uv run pytest` (compose db up, `APP_ENV=ci`) -- expected: all pass
- `docker compose up -d --build --wait` then `curl localhost:8080/api/health` -- expected: 200
