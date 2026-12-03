---
title: 'Story 1.8: Let only invited testers sign up in the playtest'
type: 'feature'
created: '2026-12-02'
status: 'done'
route: 'dispatch'
baseline_commit: '59bda077c82bdb9c0ce04281feac306f3e7be0dd'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-1-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Sign-up is open to every address. The playtest may only include the invited 18–20-year-olds that the privacy assessment covers. Today there is no tester list, no guard and no way to mark the team's own accounts (FR-50, #125).

**Approach:** Add the `playtest` slice. It has a `tester_codes` table, a CLI command that loads the email-to-code list and one that sets `users.is_test`, and a `sign_up_guard`. The guard registers through a new kernel shell-hook point, and sign-up runs it before the email-in-use check while `PLAYTEST_RECORDS` is on. The sign-up form shows the refusal on the email field.

Cites: FR-50, FR-1, FR-44 (only `is_test` for 10.1/10.2); NFR-3, NFR-7, NFR-11; AD-3, AD-4, AD-13, AD-14, AD-15, AD-21; UX-DR36 (surface 02, EXPERIENCE State Patterns «Sign-up closed»). Slice: `shared` (`users.is_test`, the guard point, email normalization) + `playtest`. Extension points: shell hooks (sign-up guard).

## Boundaries & Constraints

**Always:**
- **Setting:** `PLAYTEST_RECORDS: bool = False`, added to settings, `.env.example`, compose (`"false"`) and conftest's `SETTINGS_ENV`. It is the only switch (AD-15). `APP_ENV` is never read for this.
- **Tables:** migration `0003_playtest` creates `tester_codes(normalized_address text PK, code text NOT NULL, UNIQUE (code) DEFERRABLE INITIALLY DEFERRED)` with RLS and no FK to `users`. It adds `users.is_test boolean NOT NULL server_default false`. The models match it, so `test_migrations_match_the_models` passes.
- **Guard:**
  - It is an `async sign_up_guard(session, normalized_email) -> AppError | None` in `features/playtest`. Sign-up passes it the request session (`db`) and `valid.email`.
  - It runs `SELECT … FROM tester_codes WHERE normalized_address = :e FOR SHARE`. No row returns `AppError(sign_up_closed, 403, [FieldError("email", sign_up_closed)])`.
  - The kernel gets the point `add_sign_up_guard(order, guard)`, typed `Callable[[Any, str], Awaitable[Exception | None]]` so the kernel stays pure. `build()` refuses a duplicate `order`, and the guards are kept sorted by `order`. Each registration records its owner slice, the one added last.
  - `build_account_router(kernel)` takes the kernel. Sign-up runs every guard only when `settings.playtest_records` is on, in the request transaction, after validation and bcrypt and just before the `INSERT … ON CONFLICT`.
  - The first refusal is raised through `_refuse`, so only `code` is logged. A result that isn't an `AppError` raises `TypeError` (a programming error, so a 500).
  - The route declares `403` (`sign_up_closed`) in `responses`.
- **Copy:** «Påmeldingen er bare for inviterte testere. Bruk e-postadressen invitasjonen ble sendt til, eller ta kontakt med teamet.» It is the backend `MESSAGES[ErrorCode.sign_up_closed]` and the frontend `FIELD_MESSAGES.email.sign_up_closed` in `messages.ts`. `FieldCode.sign_up_closed` is only a code. In the form it shows on the email field with focus there and no links, using the existing field-error path.
- **Shared email functions:** `normalize_email` and `is_valid_email` move to `app/shared/api/email.py` (rule of two). `account/validation.py` imports them from there, so existing imports of them from `validation` keep working.
- **CLI:**
  - `python -m app.cli playtest load-codes <file|->` (`-` reads stdin, for `railway ssh`) and `python -m app.cli playtest mark-test <email>…` live in `features/playtest/cli.py`.
  - They are registered through a new kernel point, `add_cli_command(name, help, configure(parser), run(args, settings) -> int)` (AD-21 «CLI, jobs, seeds»). `build()` refuses a duplicate name. `app/cli.py` adds one subparser per registered command and dispatches to it.
  - Both refuse with exit 1 while `PLAYTEST_RECORDS` is off.
  - Both are all-or-nothing: any bad line or argument changes nothing and exits 1.
  - Their output names line or argument numbers and counts, never an address or a code. Their logs carry counts only (NFR-3).
  - A database error is caught (`DBAPIError`): the command prints one fixed line to stderr and exits 1, because a Postgres DETAIL names the value. `create_null_pool_engine` also gets `hide_parameters=True`.
- **load-codes:**
  - The file is UTF-8 CSV with two columns, `email,code`, read with the `csv` module, so quoted fields work. An optional first row `email,code` (any case) is a header. Blank lines are ignored, and a UTF-8 BOM is accepted (decided 2026-12-02).
  - Each address is normalized and must pass `is_valid_email`. Each code is trimmed, non-empty and has no whitespace or control characters.
  - A duplicate normalized address or a duplicate code refuses the file. Codes compare exactly, case included, as the UNIQUE constraint does.
  - Loading replaces the list in one transaction: upsert every row (`ON CONFLICT (normalized_address) DO UPDATE`), then delete the addresses not in the file. An address on both the old and the new list is never briefly missing. The deferred UNIQUE lets a code move to another address, or two addresses swap codes.
  - An empty list is allowed, and then nobody can sign up.
- **mark-test:** normalizes and dedupes the arguments, and refuses an invalid address by its position. In one transaction it reads which of the addresses have users. If any has none, it marks none and exits 1, naming the positions. Otherwise it runs `UPDATE users SET is_test = true WHERE email = ANY(…)`. Marking an already marked user is fine.

**Never:** no `is_test` reads (10.1/10.2), no records, no `testers_left`, no export, no deletion hook (1.7, 10.x), no un-marking, no frontend page or route for `playtest`, no codes stored anywhere but `tester_codes`, and no gating on `APP_ENV`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Listed, switch on | address in list | 204, user created | N/A |
| Not listed | switch on, address not in list | 403 `sign_up_closed`, `fields: [{email, sign_up_closed}]`, no user row, no cookie | log has `code` only |
| Not listed, user exists | switch on, a user already has the address | 403 `sign_up_closed`, never 409 | N/A |
| Switch off | address not in list | 204 (open) | N/A |
| Normalized match | list ` Ola@Eks.NO `, sign-up `ola@eks.no ` | 204 | N/A |
| Invalid input, switch on | email omitted; email `null`; `ola@` | 422 `missing`; 422 `wrong_type`; 422 `invalid_email` (separate tests) | N/A |
| Reload | old {a:A1, b:B1}, file {a:A2, c:C1} | rows {a:A2, c:C1} | N/A |
| Code moves / swap | old {b:B1}, file {c:B1}; old {a:A1, b:B1}, file {a:B1, b:A1} | rows {c:B1}; {a:B1, b:A1} | no IntegrityError |
| Listed, user exists | switch on, listed address already has a user | 409 `email_in_use` (the guard lets it through) | N/A |
| Refused still counts | 403 `sign_up_closed` | one `sign_up` row in `auth_attempts`; the existing user's row and sessions unchanged | N/A |
| DB error in CLI | forced error | one fixed stderr line, exit 1, no address or code in the output | N/A |
| Bad file | duplicate address or code, invalid address, empty code, wrong column count | exit 1, table unchanged, line numbers only | N/A |
| Mark | 2 addresses with users; one given twice; one already marked | all `is_test` true, exit 0 | one unknown or invalid → none marked, exit 1 |
| Switch off CLI | either command | exit 1, nothing changed | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/features/account/api.py` -- `responses=` (L84–98) gets the 403. `sign_up`: the count runs first (`_count_attempt`), then `validate_sign_up`, then `hash_password` in the threadpool, then `insert(User)…on_conflict_do_nothing`. The guard call goes between the hash and the insert. `_refuse` logs `code` only.
- `backend/app/main.py` -- `create_app(kernel, …)`. Pass `kernel` to `build_account_router`.
- `backend/app/shared/engine/kernel.py` -- `Kernel` (frozen dataclass) and `KernelBuilder`. Keep it pure: type the guard as `Callable[[Any, str], Awaitable[Exception | None]]`, with no sqlalchemy or `shared.api` imports (import-linter `engine-no-shell`). Tests live in `backend/app/shared/tests/test_kernel.py`.
- `backend/app/registry.py` -- add `("playtest", playtest_contrib.contribute)` to `SLICES`, plus `from app.features.playtest import models as playtest_models  # noqa: F401`.
- `backend/app/features/account/validation.py` -- `normalize_email` and `is_valid_email` (and `MAX_EMAIL_LENGTH`) move out. Their tests in `features/account/tests/test_validation.py` keep passing through the import.
- `backend/app/shared/persistence/models/users.py` -- add `is_test`. `migrations/rls.py` `enable_rls` is the one helper. The pattern is `migrations/versions/0002_accounts.py`.
- `backend/app/shared/api/errors.py` -- `ErrorCode`, `FieldCode`, `MESSAGES`. `tests/test_api_errors.py` checks that every code has a message.
- `backend/app/cli.py` -- argparse subparsers. Stories 1.5 (`reset-link`) and 2.1 (`content`) add commands directly in `main()`, so keep the kernel-command loop small to keep merge conflicts small. It builds the kernel with `build_kernel()` and passes `get_settings()` to `run`.
- `backend/app/shared/persistence/db.py:33` `create_null_pool_engine` -- add `hide_parameters=True`, as `create_app_engine` has.
- `backend/tests/kernel_order.txt` and `backend/tests/test_kernel.py` -- AD-21's golden file, from 2.2 and 1.7 on `main`. Add `sign_up_guard order=10 owner=playtest app.features.playtest.guard.sign_up_guard` and `cli_command playtest owner=playtest`; `test_kernel.py` compares the file with `build_kernel()`.
- `backend/tests/test_boundaries.py:24` `SLICES` -- add `playtest`. `tests/test_layout.py` requires `engine/ruff.toml` (copy `features/life/engine/ruff.toml`) and the models import.
- `backend/tests/helpers.py` (`sign_up_body`, `unique_email`, `user_row`, `assert_refusal`), `conftest.py` (`settings` fixture, `sql`), and `tests/test_sign_up.py` (own `Settings` and log capture) -- reuse them. `tests/test_cli.py` `cli_env` shows CLI tests against the test database.
- `frontend/src/features/account/messages.ts` -- `FIELD_MESSAGES.email.sign_up_closed`. `SignUpForm.tsx` already moves field errors to the form step and focuses the first one. `SignUpForm.test.tsx:224` (`refused(409, …)`) is the test pattern.
- `openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate them with `cd backend && APP_ENV=ci DATABASE_URL=… uv run python -m app.cli openapi --output ../openapi.json`, then `cd frontend && npm run api:types`. `tests/test_openapi.py` checks that the committed file is current.
- Tests: the playtest tests share one database and `load-codes` deletes rows, so a fixture empties `tester_codes` before and after each test that touches it.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/settings.py`, `.env.example`, `compose.yaml`, `backend/tests/conftest.py` -- `playtest_records`.
- [x] `backend/app/shared/api/email.py`, `features/account/validation.py` -- move the two email functions.
- [x] `backend/app/shared/api/errors.py` -- the codes and the message.
- [x] `backend/app/shared/engine/kernel.py`, `shared/tests/test_kernel.py`, `backend/tests/kernel_order.txt` (`tests/test_kernel.py`) -- the sign-up guard and CLI command points, sorted, duplicate `order` or name refused, owner recorded.
- [x] `backend/app/shared/persistence/models/users.py`, `features/playtest/{__init__,contrib,models,guard,codes,cli}.py`, `features/playtest/engine/{__init__.py,ruff.toml}`, `migrations/versions/0005_playtest.py`, `registry.py` -- the slice, table and migration. `codes.py` parses and validates the file, purely.
- [x] `backend/app/features/account/api.py`, `main.py`, `cli.py`, `shared/persistence/db.py` -- run the guards, declare the 403, pass the kernel in, dispatch the kernel's CLI commands, add `hide_parameters`.
- [x] `backend/app/features/playtest/tests/test_codes.py`, `backend/tests/test_sign_up_closed.py`, `backend/tests/test_playtest_cli.py`, `tests/test_boundaries.py` -- every matrix row, plus log capture with no email in any guard or CLI log line.
- [x] `openapi.json`, `frontend/src/shared/api/schema.d.ts`, `frontend/src/features/account/messages.ts`, `SignUpForm.test.tsx` -- regenerate, add the copy, and test that a 403 `sign_up_closed` shows the text on the email field with focus there and no links.
- [x] `frontend/e2e/manual-checks.md` -- a manual check: with `PLAYTEST_RECORDS=true` and a loaded list, an unlisted address on `/ny-bruker` shows the text on the email field. Compose keeps the switch off, so Playwright can't check it.
- [x] `ARCHITECTURE-SPINE.md` AD-15 and the shell-hooks row -- note «(Story 1.8)» that the guard is always registered and sign-up runs it only while `PLAYTEST_RECORDS` is on, because the kernel is built without settings.

**Acceptance Criteria:**
- Given `PLAYTEST_RECORDS=true` and a loaded list, when an unlisted address signs up on `/ny-bruker`, then the email field shows the sign-up-closed text, and no user is created. The backend tests and Vitest cover this, and the manual check covers it end to end.
- Given a PR, when CI runs, then ruff, lint-imports (with `playtest` independent), pytest, the openapi staleness check, `api:check`, ESLint, stylelint, tsc, Vitest and Playwright pass.

### Review Findings

Review 2 (2026-12-03), PR #191 after merging `main` with Story 2.3 (`bdd3474`): blind hunter (B), edge-case hunter (E), verification gap (V) and acceptance auditor (A), on `origin/main...HEAD` without `.logs/`.

- [x] [Review][Patch] The frozen spec text no longer matches the code, and the Spec Change Log is empty. Decided by the human on 2026-12-03 (review 2): record the three changes with their reasons in the Spec Change Log and leave the frozen text as it is — the Always list says migration `0003_playtest` (it is `0005_playtest`, #192) and compose `"false"` (it is `${PLAYTEST_RECORDS:-false}`, B10). The Never list says "no `is_test` reads", but `delete_account` now reads `users.is_test` for 1.7's hooks, as spec 1.7 asked. Each change is explained in the Implementation Notes or the Triage Log, but whoever reads the constraints sees a contradiction. The frozen section is human-owned. Low. (A)
- [x] [Review][Patch] No test pins the `LOCK TABLE` that serializes two `load-codes` runs: deleting it, or weakening it to a mode that doesn't conflict with itself, keeps every test green, and two overlapping reloads would then leave the union of both files. Add a test where one transaction holds the lock, a reload waits, and finishes with the new file once the lock is released. Medium. (V, B) [backend/tests/test_playtest_cli.py]
- [x] [Review][Patch] The lock comment says sign-ups keep going while a reload runs, but `ON CONFLICT DO UPDATE` row-locks every listed address, so a listed tester's `FOR SHARE` waits until the reload commits. Reword it to what holds: the table lock doesn't block the guard, the upserted rows do, briefly. Low. (V, E) [backend/app/features/playtest/cli.py:76]
- [x] [Review][Patch] The non-frozen spec text is stale after the merges and the first review: Tasks name `0003_playtest.py`; the Code Map calls `kernel_order.txt` new, gives the format `<point> <order> <owner>` and names the removed `test_kernel_order.py`; the Design Notes still say the migration renumbers to `0004`, and that every refused request costs the same time (B6 found that false). CLAUDE.md asks that the story is updated in the same PR. Low. (B, A) [.docs/implementation-artifacts/spec-1-8-let-only-invited-testers-sign-up-in-the-playtest.md]
- [x] [Review][Patch] The manual-check steps put `codes.csv` in the repo root, which `.gitignore` doesn't cover, and never empty the local `tester_codes` afterwards. Real tester addresses could be committed or linger in the local database (NFR-3). Use made-up addresses, keep the file outside the repo, and load an empty list in step 3. Low. (B) [frontend/e2e/manual-checks.md:24]
- [x] [Review][Patch] The spine's «CLI, jobs, seeds» row still says only «CLI commands». It should give the shape slices register (`add_cli_command(name, help, configure(parser), run(args, settings) -> int)`, a duplicate name refused at `build()`), as the shell-hooks row does for the guard. Low. (B) [.docs/planning-artifacts/architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md:358]

**Rejected**

- AC1's manual check was run by Claude with Playwright and has no screen-reader row (A, B) — accepted by the human on 2026-12-03 (review 2): the rows say honestly how they were run.
- The spec says `done` while the sprint says `review` (B, A) — false: `done` is how the build leaves a spec (1.5, 1.6, 1.7 C21, 2.3).
- `mark-test` reports an unknown address given twice as two problems (B) — false: problems are reported per argument position, as for invalid addresses; the success count is users, which is right.
- `line N` points at a quoted field's last line when it spans lines (B, E) — low: an `email,code` file with a newline inside a quoted field is not an everyday file, and the fix adds line tracking.
- The `csv.Error` branch is untested and stops at the first error (B, E) — low: with the default dialect only a field over `csv.field_size_limit()` reaches it.
- `load-codes -` with no stdin, or run at a terminal with nothing piped in (E) — low: same as Review 1 (E2); waiting for EOF is what `-` means.
- A slice CLI name that clashes with a built-in or is invalid (E) — low: argparse fails loudly at the first run. Same as Review 1 (E1).
- `app/cli.py` builds the kernel for every command (B) — low: a `KernelError` also breaks the app and the test suite, so it can't ship unnoticed.
- `validation.py` re-exports the email functions without `__all__` (B) — false: `validation.py` uses both itself, so no tool strips the import. Same as Review 1 (B13).
- The golden file lists `cli_command` without its function, and `cli_commands` is unsorted (B) — low: a command is identified by its name; no named harm.
- `delete_account` reads `is_test` in the `SELECT … FOR UPDATE`, not the `RETURNING` (A) — false: the row is locked, so the two are the same.
- CI can't be seen from the diff (A) — not a code finding: Backend and Frontend are green on `bdd3474`; the Compose smoke test failed once on 2.3's WebKit `life-goal.spec.ts` title check, the same flake 2.3's branch had, and was rerun.

## Implementation Notes

- The kernel keeps `sign_up_guards` (sorted by `order`) and `cli_commands`. Each entry records its owner, the slice added last. A registration made before any `add_slice` raises `KernelError`. `cli.py` builds the kernel, adds one subparser per command, and passes `get_settings()` to `run`.
- `load-codes` also exits 1 with one fixed line when the file is missing or isn't UTF-8 (`UNREADABLE`), instead of a traceback. This goes beyond the spec but keeps NFR-3.
- `mark-test` reads the users `FOR UPDATE` before the `UPDATE` (AD-4: `users` first). `codes.py` reports every problem in the file, not just the first.
- A test with a 200 ms `lock_timeout` shows the guard's `FOR SHARE` holds the row against a concurrent delete.
- Checked locally on 2026-12-02: backend ruff, format, lint-imports (4 contracts kept) and pytest (298 passed). Frontend lint, format, stylelint, tsc, `tokens:check`, `api:check`, Vitest (110) and `lint:selftest` (23) all passed. Playwright passed in Chromium and Firefox. Some WebKit tests failed on Windows, including `first-screen.spec.ts`, which this story doesn't touch. CI on Linux decides.
- Merged `main` on 2026-12-03, after Stories 1.5, 1.6, 1.7, 1.10 and 2.2:
  - **Migration:** renumbered to `0005_playtest` (`down_revision = "0004"`), after 1.5's `0003_reset_links` and 2.2's `0004_game`. This closes #192.
  - **Kernel:** the sign-up guards and CLI commands now sit in 2.2's and 1.7's kernel. They use its `_slice_owner()`, and `order_lines()` lists them in `kernel_order.txt`. Main's `tests/test_kernel.py` covers the golden file and the check that every ordered field is listed, so this branch's `tests/test_kernel_order.py` was removed and `sign_up_guards` added to that check's list.
  - **Deletion:** `delete_account` (1.7) passed `is_test=False` until this column existed. It now reads `users.is_test` and passes it to the on-account-deleted hooks, with a test in `test_delete_account.py`.
  - **Tests:** the sign-up-closed tests build their kernel with `KernelBuilder` and use main's `settings` and `content` fixtures.
  - **Checks run locally:** pytest (656 passed), ruff, format, lint-imports, every frontend check, Vitest (236) and `lint:selftest` (23).

## Spec Change Log

- **2026-12-03, Review 2 (code review of PR #191, decided by the human, SE):** three frozen lines no longer match the code. The frozen text stays as approved, and the changes are recorded here:
  - **Migration:** Boundaries (Tables) says `0003_playtest`. It is `0005_playtest` with `down_revision = "0004"`, because 1.5's `0003_reset_links` and 2.2's `0004_game` merged first (#192).
  - **Compose:** Boundaries (Setting) says compose sets `"false"`. It reads `${PLAYTEST_RECORDS:-false}`, as `SIGN_UP_LIMIT_PER_HOUR` does, so the manual check can turn the switch on from the shell without editing the tracked `compose.yaml` (Review 1, B10). The default is still off.
  - **`is_test` read:** Never says "no `is_test` reads (10.1/10.2)". `delete_account` now reads `users.is_test` and passes it to the on-account-deleted hooks, as Story 1.7's spec asked once this column existed. The Never line was meant for 10.1/10.2's records and exports, and nothing in 1.8 reads the flag for those.

## Review Triage Log

| # | Finding (review, 2026-12-02) | Verdict | Action |
|---|---|---|---|
| V1 | (verification-gap) No test pins upsert-then-delete. Rewriting `_replace_codes` as delete-all-then-insert keeps every test green, though a listed tester signing up during a reload could then get 403. | medium | Pre-verified. Patch: the reload test asserts `removed 1`. |
| E1 | (edge) A slice CLI command named `schema` or `openapi` makes argparse raise, so the whole CLI fails. | low | It fails loudly on the first run and in `test_cli`. No slice uses those names. A reserved-name check adds a branch. Rejected. |
| E2 | (edge) `load-codes -` with `sys.stdin` None or without `.buffer` gives an `AttributeError` traceback. | low | Only under `pythonw` or an embedded stdin. `railway ssh` and `docker exec` give a normal stream. Rejected. |
| E3 | (edge) An unreachable database raises `OSError`/`TimeoutError`, not `DBAPIError`, so the CLI prints a raw traceback. | low | Verified: `ConnectionRefusedError` traceback with `DATABASE_URL` on port 1. Patch: add `OSError` and `TimeoutError` to both `except` clauses. |
| E4 | (edge) Two overlapping `load-codes` runs leave the union of both files, because each DELETE sees only its own snapshot. | low | Verified by READ COMMITTED snapshots. Patch: one `LOCK TABLE tester_codes IN SHARE ROW EXCLUSIVE MODE` first. It conflicts with itself, not with the guard's `FOR SHARE` (ROW SHARE). |
| E5 | (edge) A `mark-test` address starting with `-` makes argparse echo it. | low | An address starting with `-` is very unlikely. Rejected. |
| B1 | (blind) Sign-up runs all guards only while `PLAYTEST_RECORDS` is on, so a future non-playtest guard would be skipped. | low | AD-21 defines this point for the playtest guard alone. No other guard is planned. Moving the gate needs settings in the guard signature. Rejected. |
| B2 | (blind) AD-15 now says both "registers while on" and "always registered". | low | Verified. Patch: rewrite the AD-15 sentence as one rule. |
| B3 | (blind) Nothing warns if the playtest runs with the switch off. | low | Story 1.9's AC requires `PLAYTEST_RECORDS` on at the first deploy, and its daily check belongs there. Rejected. |
| B4 | (blind) CLI names can collide with built-ins. | — | Same as E1. |
| B5 | (blind) The kernel types guards as `Exception \| None`, not `AppError \| None`. | low | The kernel can't import `shared.api` (`engine-no-shell`). The runtime check has a test (`test_a_guard_returning_another_exception_is_a_500`). Rejected. |
| B6 | (blind) The comment in `api.py` says every refusal costs the same time. A 422 skips bcrypt. | low | Verified. Patch: reword it to the property that holds, that an unlisted address costs the same whether or not it has a user. |
| B7 | (blind) `test_kernel_order.py` hard-codes `sign_up_guard`, so the next ordered point would slip past the golden file. | low | Verified. That erodes AD-21's rule at the next ordered point. Patch: build the list from every `Kernel` tuple field whose entries have `order` and `owner`. |
| B8 | (blind) `CodeFileError` is a frozen dataclass `Exception`. `add_note` or a setattr raises `FrozenInstanceError`. | low | Verified by dataclass semantics. Patch: a plain `Exception` subclass with `__init__(problems)`. |
| B9 | (blind) Invisible U+FEFF literals in `codes.py` and two tests. | low | Verified with grep. Patch: write `"﻿"`. |
| B10 | (blind) The manual check uses `<` (not in PowerShell) and asks testers to edit the tracked `compose.yaml`. | low | Verified. Patch: compose reads `${PLAYTEST_RECORDS:-false}`, as `SIGN_UP_LIMIT_PER_HOUR` does, and the steps get a PowerShell form. |
| B11 | (blind) The manual check lacks "unlisted address that has a user gets the same text, never the email-in-use links". | low | Patch: add that row. |
| B12 | (blind) The spec says `in-review` while the sprint says `in-progress`. | false | Step 5 moves the sprint to `review` when the build is presented, as in 1.4's B9. |
| B13 | (blind) Account callers still import the email functions through the `validation` re-export. | low | The re-export is the spec's choice (Boundaries, Shared email functions). It also keeps Story 1.5's `cli.py` import working. Rejected. |
| B14 | (blind) `guard` isn't in `SLICE_SHELL_MODULES`. `codes.py` is pure but outside `engine/`. The `planted` comment is stale. | low | An engine importing `guard` is still caught: import-linter forbids indirect imports, so it reaches sqlalchemy. The `planted` fixture overwrote `account.api` before this story too, in a temp copy. Rejected. |
| B15 | (blind) Nothing checks that the backend and frontend copies of the sign-up-closed text match. | low | The same holds for every account message since 1.3 (`email_in_use`, …), so this is not new here. Rejected. |
| B16 | (blind) The FOR SHARE test uses `pytest.raises(Exception, match="lock")`. | low | Patch: assert the lock-timeout SQLSTATE `55P03` from the wrapped error. |
| B17 | (blind) Tester codes have no length cap and may contain `@`. | low | The frozen rules (trimmed, non-empty, no whitespace or control characters) are the intent. A pasted address leaking into an export is speculative. Rejected. |
| B18 | (blind) `test_a_reload_replaces_the_list` lacks `-> None`. | low | Patch, together with V1. |

## Design Notes

- **Guard after bcrypt:** the request session then touches the database only once bcrypt is done, so a request still holds one pool connection at a time (1.3's rule). An unlisted address costs the same time whether or not it has a user, so timing doesn't reveal that; a 422 skips bcrypt, so not every refusal costs the same (Review 1, B6).
- **`FOR SHARE` and upsert-then-delete:** a reload waits for an in-flight sign-up on a removed address. An address on both lists keeps its row, so READ COMMITTED's re-check finds the updated row instead of a deleted one.
- **CLI through the kernel:** AD-21 has slices register their CLI commands. Stories 1.5 and 2.1 add theirs directly in `cli.py`, which the spine allows for a composition root. 1.8 follows the spine, so `playtest` never appears in `cli.py`.
- **Runtime gate:** `build_kernel()` takes no settings, so registration can't depend on the switch. The behaviour equals AD-15's "registers while on".
- **Migration number:** Story 1.5 (`0003_reset_links`) and 2.2 (`0004_game`) merged first, so this story's migration is `0005_playtest` with `down_revision = "0004"` (#192). `test_single_alembic_head` catches a miss.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports && uv run pytest` -- expected: all pass against Postgres 17.
- `cd frontend && npm run lint && npm run format:check && npm run stylelint && npm run typecheck && npm run tokens:check && npm run api:check && npm test && npm run lint:selftest` -- expected: all pass.
- `docker compose up -d --build --wait && cd frontend && npm run e2e` -- expected: unchanged suites still pass (the switch is off locally).
