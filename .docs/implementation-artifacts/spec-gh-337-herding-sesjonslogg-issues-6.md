---
title: 'Herding 6: server errors are not offline, export review leftovers, e2e sheet race, guard on macOS in CI, post-it shadow'
type: 'bugfix'
created: '2026-12-09'
status: 'done'
route: 'dispatch'
baseline_commit: 'c4b220a466376d28c12ed89adc6023c6f358755e'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/spec-2-8-keep-playing-on-a-bad-connection-and-on-another-device.md'
  - '{project-root}/.docs/implementation-artifacts/spec-10-2-export-the-records-by-tester-code.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** These open `sesjonslogg` issues don't depend on Story 3.2, 5.1 or 9.1 and need no group decision:
- **#337 (Epic 2 retro R3/B5):** an `internal_error` turns on the offline bar, and a `GET /api/game` that keeps getting `internal_error` is retried forever, with every control locked.
- **#328:** Story 10.2's review leftovers: `_export` misses `SQLAlchemyError`/`KeyError`, `testers_left` is never tested non-zero, and the runbook's `pg_restore --clean` has no check that it targets an empty, different database.
- **#318:** the `-` (stdout) export mode has only its success path tested.
- **#332:** four e2e specs copy `waitForAnimations` instead of importing it.
- **#314:** `nickname.spec.ts:124` fails in Chromium: the sheet doesn't open the second time.
- **#330:** `check-playtest-mode.sh guard`'s `gtimeout` path and its missing-tool line run in no workflow.
- **#311:** the year-end/recap post-it uses `--elevation-resting`; DESIGN «Stuck on» says `--elevation-stuck`.
- **#321, #322:** already done on main (herding 5, #329; A1/A3/A7/A9 are `done`). Closed by the PR.

**Approach:** One commit per issue on `herding/sesjonslogg-issues-6`, as in herding 1–5.

Decisions (the user approved this scope 2026-12-09):
- **#337** follows retro B5 (accepted by the group in PR #333): an `internal_error` is a server answer, so it never sets the offline flag and clears one a transport failure set. It is retried once, with the same schedule and `request_id`. A second one ends the operation with the `TRANSPORT_MESSAGE` chrome line. This applies to actions, the check before an input, and fetches alike. With no envelope yet, the screen shows its h1 and that line with «Prøv igjen» in place of «Laster …»; with an envelope the line has no button, as today for actions. A later `ok` fetch clears that line. The spine (AD-18) and spec 2.8's error-class note get this in the same PR.
- **#337, the check before an input:** its first `internal_error` keeps the action pending («Lagrer …») and retries the check once inside the action's operation; a second ends it with the transport line and drops the input.
- **#337, an input while a `GET` retry waits** after its first `internal_error` (the user, 2026-12-09): the input cancels the waiting retry and goes out, with the check before it when one is due. Its answer brings the game. A `GET` retry after a transport failure still answers `offline`, since the bar is up then.
- **#328** follows A2 in the issue: the code changes, the frozen 10.2 block stays.
- **#339 is left out** (larger e2e rewrite, retro R7).

## Boundaries & Constraints

**Always:**
- The PR closes #337, #328, #318, #332, #314, #330, #311, #321 and #322 (`Closes #…`). A resolved deferral keeps its entry, with «(Resolved 2026-12-09 in herding 6 …)» at the start of its summary.

**Never:**
- No new texts (reuse `TRANSPORT_MESSAGE`, `RETRY_LABEL`), no content edits, no state-schema bump, no migration.
- Don't touch `.docs/implementation-artifacts/epic-10-context.md` (an uncommitted local edit), Story 3.2's branch, PR #327 or PR #333.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Action, one 500 | `internal_error`, then `ok` | `offline` stays false, no offline announcement; sent after 2 s | N/A |
| Action, two 500s | `internal_error` twice | unchanged: ends, unlocked, `TRANSPORT_MESSAGE` | N/A |
| Transport, then 500 | an action fails in transport, then gets `internal_error` | the offline bar goes, «Du er på nett igjen.» once; one more retry | a further `internal_error` ends it |
| Load, server always 500 | `GET` answers `internal_error` every time | two attempts, then no more; `offline` false; h1 and the `TRANSPORT_MESSAGE` line with «Prøv igjen» in place of «Laster …»; `sendAction` no longer answers `offline` | «Prøv igjen» fetches again; its `ok` clears the line |
| Input during a 500's retry | a `GET` got one `internal_error`, retry waiting; the player taps | the retry is cancelled, the action goes out | its own `internal_error` rules apply |
| Check before input, 500 | tab return, input, check gets `internal_error` once then `ok` | «Lagrer …» stays; the check is retried after 2 s; the input is sent | two in a row: the transport line, input dropped |
| Load, network down | `GET` fails in transport | unchanged: offline bar, retried on the schedule | N/A |
| Export read error | `_read_snapshot` raises a non-DBAPI `SQLAlchemyError` or `KeyError` | exit 1, no file, `READ_ERROR` only | N/A |
| `-` mode failures | stdout write raises `OSError` / switch off / read fails | `WRITE_ERROR` / switch-off line / `READ_ERROR` on stderr; stdout empty; root handlers point at stdout again | N/A |

</frozen-after-approval>

## Code Map

- `frontend/src/shared/api/game.ts` -- `failed()` (:223-227) calls `failedInTransport()`; give it an `internal` flag that calls `answered()` instead (clears `transportOffline`, no offline flag). Every path that reaches `failed()` passes the kind on: `attemptAction` (:290-300, already counts `internalErrors`), `attemptFetch` (:374-378, must count them too, and on the second end the op, `notice(TRANSPORT_MESSAGE)`), `retryFetchLater` (:232-248; its callers `attemptFetch(null)` from `retryNow`, `onOnline`, `onPageShow`, `loadGame`, and the refetch after a refusal without a view, :352-353), and `checkBeforeInput` (:470-475, which retries the check once in the action's op instead of dropping the input). `sendAction` (:484-486): a waiting `GET` retry whose last failure was `internal_error` (not in flight) is cancelled and the action proceeds; keep `offline` for a transport one. The `Operation` needs to remember its last failure's kind. An `ok` fetch clears a chrome line that is `TRANSPORT_MESSAGE`, and only that one. Update the header comment (:1-28, the `internal_error` text at :8-11). The entry check and the account forms call `client.ts` directly and don't change.
- `frontend/src/app/(start)/hjem/HjemStatus.tsx:95-120`, `aaret/YearStatus.tsx:55-65`, `penger/BankStatus.tsx:55-65` -- with no view and `chrome` set (not offline), show the h1 and `ChromeLine` with `onRetry={retryNow}` instead of «Laster …», like the offline variant (HjemStatus :106-114), so focus has a heading when the button unmounts. Year/Bank test `!view`, not `away` (:51). Update the comment at HjemStatus :37-40.
- `frontend/src/shared/api/game.test.ts:447-480` -- the `it.each` row «the first internal_error … offline set» moves to its own test (offline stays false). Add a test per matrix row: a server that always answers 500 on `GET` (stops after two, no timers left, `sendAction` not `offline`, a later `ok` clears the line), transport then 500, the check before input, and an input during a 500's retry. The line in `HjemStatus`, `YearStatus` and `BankStatus` tests.
- `.docs/planning-artifacts/architecture/architecture-IBE160-G13-2026-11-09/ARCHITECTURE-SPINE.md:304-305` -- AD-18: an `internal_error` never sets offline; a second ends an action or a fetch with the transport line (changed in herding 6, retro B5). `spec-2-8-…md:23` and `:125` get a Spec Change Log line saying the same, since CLAUDE.md asks for the source and the story in one PR.
- `backend/app/features/playtest/cli.py:249-253` -- catch `SQLAlchemyError` (import from `sqlalchemy.exc`, covers `DBAPIError`) and `KeyError` too.
- `backend/tests/test_playtest_export.py` -- add: a non-DBAPI `SQLAlchemyError` and a `KeyError` from a faked `_read_snapshot` (pattern at l.287); `testers_left` non-zero read from the DB (`sql` fixture: `UPDATE playtest_counters SET testers_left = testers_left + 2 WHERE id = 1`, restored in `finally`); `-` mode: `OSError` on `sys.stdout.buffer.write` → `WRITE_ERROR`, stdout empty when off or the read fails, root `StreamHandler`s back on `sys.stdout` afterwards (cli.py:281-297). Fixtures: `cli_env`, `capsys`. Switch-off returns in `run()` (cli.py:65) before any handler moves, and the test expects that. There is no xdist, so the shared-counter update is safe.
- `docs/playtest/runbook.md:258-262` -- at the top of step 4: stop unless `"$SUPABASE_URL" != "$RAILWAY_PG_URL"` and a `psql` count of tables in `public` on `RAILWAY_PG_URL` is 0. The rerun instructions (:268, :296) say to empty the target's `public` schema first (behind the same source ≠ target check), so the check doesn't block a rerun. «Forventet utskrift» (:314-334) gets the check's line, marked not rehearsed (l.181 says what was). Norwegian, in the runbook's style.
- `frontend/e2e/nickname.spec.ts:53-59`, `change-password.spec.ts:58-65`, `delete-account.spec.ts:55-62`, `login.spec.ts:165-168` -- the loop becomes `await waitForAnimations(page)` (`helpers.ts:37`); the wrappers stay.
- `frontend/e2e/nickname.spec.ts:124-146`, `frontend/src/shared/ui/Sheet/Sheet.tsx:95-150` -- reproduce first (`npx playwright test e2e/nickname.spec.ts:124 --project=chromium --repeat-each=10`). Likely cause: Chromium fires the dialog's `close` event at the next frame, after it has already given focus back, so the test's Enter calls `setOpen(true)` while React still has `true`, and the late `onClose` shuts it. If so: at the three self-close sites (`open` going false :99, the scrim :128, × :150) `Sheet` runs its close work at once, and `handleClose` ignores a `close` event while `dialog.open` is true (a stale event after a reopen). Escape still closes through the `close` event. The unit-test polyfill fires `close` synchronously (`shared/test/setup.ts:22-26`), so the test stubs a late event. Callers only set state in `onClose`, so they're safe. If the cause is different, fix that and write it in Implementation Notes.
- `.github/workflows/ci.yml:284` (job `compose-smoke`) -- two steps: `env PATH=/nonexistent /bin/sh infra/check-playtest-mode.sh guard` must exit 1 with «guard needs timeout»; and `guard` with a shim dir as the whole PATH must pass. The shim holds `gtimeout` → `timeout` and links to `sh`, `docker`, `grep`, `sed`, `curl` and `sleep` (the guard group's tools), and no `timeout`. The negative step captures the exit code itself, since Actions runs `bash -e`. This adds a second guard run to `compose-smoke` (about ten `docker run`s).
- `frontend/src/features/year/Teaser.module.css:16` -- `--elevation-stuck` (the rule moved here from `YearEndScreen.module.css` in Story 4.3).
- `.docs/implementation-artifacts/deferred-work.md` -- mark resolved: #311 (l.247), #330 (l.253), #318 (l.259).

## Tasks & Acceptance

**Execution:**
- [x] `game.ts`, the three status components, `game.test.ts`, `HjemStatus` test, spine -- #337, a test per matrix row.
- [x] `cli.py`, `test_playtest_export.py`, `runbook.md` -- #328.
- [x] `test_playtest_export.py` -- #318.
- [x] four e2e specs -- #332.
- [x] `Sheet.tsx` (and its test) or `nickname.spec.ts` -- #314.
- [x] `ci.yml` -- #330.
- [x] `Teaser.module.css` -- #311.
- [x] `deferred-work.md` -- the tracking.

**Acceptance Criteria:**
- Given the compose stack, when `nickname.spec.ts` runs ten times in Chromium, then it passes every time, and once each in WebKit and Firefox.
- Given CI on Linux, when `compose-smoke` runs, then `guard` passes with `timeout`, passes with only `gtimeout`, and fails with one line with neither.

## Implementation Notes

- **#337, counting:** `internalErrors` counts per operation, not in a row, as Story 2.8 did for actions: `internal_error`, transport, `internal_error` still ends it. `Operation.lastFailure` (`transport` | `internal`) is what `sendAction` reads to let an input cancel a waiting `GET` retry. A cancelled retry that was raising (a bfcache restore or a tab-return check, Story 4.3) leaves the tab return standing, so the input runs the check first and the recap can still come up.
- **#337, an input during a `GET` retry (review fix):** the input also cancels a retry after an `internal_error` that is already out: it aborts it, ends the operation and goes out. The Code Map said «not in flight», but the intent's «while a `GET` retry waits» covers it, a `GET` only reads, and the abort keeps one request out. With `navigator.onLine` false the input answers `offline` before anything is cancelled.
- **#337, the check before an input:** while it waits for its one retry, the operation stays in its check (`checking` now means "in the check, out or waiting"), so the timer, `online`, a visible tab and «Prøv igjen» all restart the check, not the send (`run()` decides). Its second `internal_error` ends the action with `dropped`, and a raising check leaves the tab return standing, as a failed one already did.
- **#337, the line:** `attemptFetch` clears the chrome line after an `ok` only when it is `TRANSPORT_MESSAGE`, so a `GET` whose envelope is too old to take still clears it. `getGame` keeps clearing any line when its envelope is taken. `client.ts` changed only in its comment.
- **#337, the screens:** `/hjem` puts the new branch after the refused-load and offline ones. On `/aaret` and `/penger` it tests `!view`, so a view that sends the player to `/hjem` still shows «Laster …».
- **#314, cause confirmed:** reproduced 1 failure in 10 Chromium runs before the fix. Browsers fire `close` in a later task, while Chromium has already given focus back to the row. `Sheet` now does its close work at once when it closes itself (scrim, ×, `open` going false, the last through `useEffectEvent` so the effect needs no lint override), remembers that in `closedHereRef`, and its `handleClose` ignores the matching event, and any `close` that comes while the dialog is open again. Esc still closes through the `close` event. The unit test holds the event back with a stubbed `close()`; it fails on the old `Sheet.tsx`.
- **#328, the runbook:** the check in step 4 compares the two URL strings and counts `pg_tables` in `public` through a `psql_railway` helper fed on stdin (no nested quoting), and the rerun empties `public` with `DROP SCHEMA public CASCADE; CREATE SCHEMA public;` behind the same `ikke_supabase` check. The check was run locally against the compose database (stops: has tables; stops: same URL) and an empty database (`målet er tomt`) in `sh`, `bash` and `zsh`. The emptying, and both against Railway, are marked not rehearsed.
- **#318:** the broken stdout is a stand-in whose text side writes to the captured stdout and whose `buffer.write` raises, so `cli.main`'s JSON handler can be checked back on it. The failed-read test also checks the handler pointed at stderr while the read ran.
- **#330:** the positive step's `gtimeout` is a two-line script that runs `timeout` by its full path, so the shim needs no `timeout` on PATH and doesn't depend on how coreutils is built. Locally (macOS has neither tool) the negative step ran as written, and the positive one with a stand-in `gtimeout` that drops the duration: the whole guard group passed with only the six linked tools.

## Spec Change Log

## Review Triage Log

Review 1 (2026-12-09; blind, edge-case and verification-gap layers; no earlier triage log for this change):

| # | Layer | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|---|
| 1 | blind, edge-case (+claim), verification-gap | A tap while a `GET` retry after an `internal_error` is **in flight** returns `offline` with no bar and no line, so it does nothing | medium | `sendAction` cancels only when `controller === null`; the controls lock only on `pendingAction` or `offline` (`HjemStatus.tsx:96`, `Hub.tsx:67`), and no caller handles `"offline"`. Before herding 6 the bar was up in that state. Dropping the condition fails no test | patch: the tap aborts the in-flight retry too and goes out (the Code Map's «not in flight» narrowed the intent's «while a `GET` retry waits»; a `GET` is read-only and the abort keeps one request out); test |
| 2 | edge-case | With `navigator` offline, a tap cancels a waiting `GET` retry and is then refused as offline | low | The cancel runs before the `offline` check in `sendAction` | patch: check `offline` before cancelling |
| 3 | verification-gap, blind | No test of a `GET` that fails in transport, then gets `internal_error` twice | low | Mutating `failed(current, internal)` or the count in `attemptFetch`'s `else if (current)` fails no test (the #337 bug could come back) | patch: test |
| 4 | verification-gap | No test of an `internal_error` on the refetch after a `state: null` refusal | low | `retryFetchLater(false)` at `game.ts:376` fails no test | patch: test |
| 5 | edge-case (+claim) | `ikke_supabase` compares URL strings, so a Supabase URL in another form passes, and `DROP SCHEMA public CASCADE` would wipe the playtest data | medium | The rerun's emptying is new in this change and guarded only by the string compare | patch: `ikke_supabase` also refuses a `RAILWAY_PG_URL` that contains `supabase` |
| 6 | blind | The restore in step 4 doesn't depend on the emptiness check | low | They are separate blocks; step 5 chains with `&&` for this reason | patch: the restore starts with the same check |
| 7 | blind | The helpers are gone in a new shell, and the rerun path doesn't say so | low | Fails safe («command not found»), but the paragraph warns about variables and not functions | patch: one sentence |
| 8 | blind | `check-playtest-mode.sh`'s comment says CI has only GNU `timeout`, and nothing there says CI runs `guard` with six tools | low | l.33-34 | patch: the comment names both CI runs and the shim's tool list |
| 9 | blind | `YearStatus.test.tsx` never clicks «Prøv igjen», and no test checks focus on the `h1` after it | low | The Hjem and Bank tests click it; none checks the focus the Code Map gives as the reason for the `h1` | patch: YearStatus clicks it; the Hjem test checks focus |
| 10 | blind, edge-case | `Sheet`'s one flag runs the close work twice when two closes are pending (×, reopen, × or Esc, all before the first `close` event) | low | Traced: the second late event finds the flag false and calls `finishClose` again | reject: needs three inputs inside one task gap, and a counter needs its own stale-event rules |
| 11 | edge-case | Esc, then Enter before the late `close` event, still loses the reopen | low | Pre-existing; the Code Map keeps Esc on the `close` event | defer |
| 12 | edge-case (+claim) | The check's `internal_error` and the `POST`'s share one count | false | The intent: «a second one ends the operation»; the check is inside the action's operation | reject |
| 13 | edge-case | A later `GET` clears the line that said the save failed | false | The intent: «a later `ok` fetch clears that line» | reject |
| 14 | blind | `TRANSPORT_MESSAGE` says «Sjekk nettet» for a server error | false | The intent reuses it and forbids new texts | reject |
| 15 | blind | `EXPERIENCE.md` isn't updated | false | Its states table has no failed-load row, and the Offline row doesn't say server errors bring the bar, so nothing there contradicts the code | reject |
| 16 | blind | The spine's AD-18 «Tests» bullet isn't updated | false | It already lists «the error classes», which these tests are | reject |
| 17 | blind | The CI acceptance criterion is ticked without a CI run | false | Only a CI run can settle it; the fix is to the spec, and the PR's run will show it | reject |
| 18 | blind | The broader `except` in `_export` hides the error class | low | The matrix says `READ_ERROR` only, as `DBAPIError` already was | reject |
| 19 | blind | The planning log is out of date and there's no implementation log | false | Logs are point-in-time; the implementation log is written at the end of the session | reject |

## Verification

Run 2026-12-09 on the branch, compose stack rebuilt with `SIGN_UP_LIMIT_PER_HOUR=1000`:
- frontend lint, format, stylelint, typecheck and `npm test`: clean, 598 tests.
- backend ruff, format, lint-imports: clean; the whole `pytest` suite 1542 passed; `test_playtest_export.py` has 24, and 3 of them fail without the `cli.py` change.
- `nickname.spec.ts` 10× in Chromium (40/40), the sheet test alone 30×, once each in WebKit and Firefox; the four specs from #332 in three browsers (42/42); the whole e2e suite (207 passed).
- `sh -n infra/check-playtest-mode.sh` and both new CI steps, as in the notes above.

After the review fixes (`beb4b29`), run again 2026-12-09: backend lint and pytest 1542 passed; frontend lint, format, stylelint, typecheck and `npm test` 601 passed; the four #332 specs in three browsers 42/42 on a rebuilt frontend container; `nickname.spec.ts` 10× in Chromium 40/40; `sh -n` clean.

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode uv run pytest` -- all pass
- `cd frontend && npm run lint && npm run format:check && npm run stylelint && npm run typecheck && npm test` -- clean
- `cd frontend && npx playwright test nickname.spec.ts change-password.spec.ts delete-account.spec.ts login.spec.ts` (stack up) -- passes in three browsers
- `sh -n infra/check-playtest-mode.sh` and the two new CI commands run locally -- as the AC says
