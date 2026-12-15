# Deferred work

- source_spec: `.docs/implementation-artifacts/spec-1-1-run-the-app-from-the-readme-with-one-command.md`
  summary: (Resolved 2026-12-04 by `herding/sesjonslogg-issues`, #168.) Widen AD-1's engine-pure import contract (e.g. `uuid`, `asyncpg`, `starlette`, `alembic`, `subprocess`, `socket`) in the spine and in `backend/pyproject.toml`, with plantings in `tests/test_boundaries.py`.
  evidence: The contract mirrors the spine's list exactly, so an engine module can import `starlette` or `asyncpg` directly or draw randomness via `uuid4()`; changing it is a spine decision, not a Story 1.1 defect.
- source_spec: `.docs/implementation-artifacts/spec-2-1-write-game-figures-and-events-as-checked-yaml.md`
  summary: Test `python -m app.cli content fingerprint` on a failing tree, and print a fingerprint only for a version whose only error is the frozen mismatch, not for a partly loaded library.
  evidence: The CLI prints fingerprints even when other errors left items out, so a partial hash could be copied into a frozen manifest; matters first at the freeze (#126, Story 10.3).
  resolved: 2026-12-12 by Story 10.3 part 1 (`spec-10-3-del-1-frys-sjekker.md`). `LoadResult.fingerprints` holds a version's fingerprint only when every file of it loaded and checked (the only errors left may be the freeze's own: the mismatch and the unfrozen config); `cli content fingerprint` prints those, every error on stderr, and exits 1 on any error. Tested on a broken tree and in the freeze workflow (`test_content_loader.py`).
- source_spec: `.docs/implementation-artifacts/spec-2-1-write-game-figures-and-events-as-checked-yaml.md`
  summary: Fail when a frozen library names an unfrozen config, or put the config's fingerprint into the library's.
  evidence: Library v1 could be frozen while config v1 still changes figures under pinned playthroughs (NFR-4); a freeze gate, so Story 10.3.
  resolved: 2026-12-12 by Story 10.3 part 1. The first option: a frozen library whose named config is unfrozen is a schema error on the library manifest (`loader._load_library`); the config isn't hashed into the library, each keeps its own fingerprint.
- source_spec: `.docs/implementation-artifacts/spec-2-1-write-game-figures-and-events-as-checked-yaml.md`
  summary: Support the manifest's `waived_gates` so a short library can be frozen with its size and variety gates reporting instead of failing (#126).
  evidence: `size_gates` fails every size gate once `frozen: true`; PRD §4.4 lets the freeze PR waive them.
  resolved: 2026-12-11 by Story 8.11 (`waived_gates`, `check_runner.WAIVABLE_GATES`); Story 10.3 part 1 (2026-12-12) gave the playtest minimum's eight parts ids (`PLAYTEST_MINIMUM`), so a waiver of any of them is refused by name.
- source_spec: `.docs/implementation-artifacts/spec-2-1-write-game-figures-and-events-as-checked-yaml.md`
  summary: Check that a boomerang follow-up's age range can be reached from its opener's age range plus the delay, and report dropped follow-ups.
  evidence: `_boomerang_errors` checks the pair and the flag only; E-006/E-007 were lined up by hand (Story 5.5 drops and reports unreachable follow-ups; 8.11 reports).
  resolved: 2026-12-10 by Story 5.5 (#179). `_follow_up_reach_errors` fails a follow-up whose age range misses a month its opener can bring it in on the regular schedule, and an opener that is never drawable; `follow_up_notes` reports the months a pushed-out follow-up would be dropped in. The engine keeps dropped follow-ups with their reason in the kernel section `follow_ups`; the seeded-run report of them stays with Story 8.11.
- source_spec: `.docs/implementation-artifacts/spec-2-1-write-game-figures-and-events-as-checked-yaml.md`
  summary: Report which LK20 aims the library covers in the content check (FR-17, FR-58 reports).
  evidence: `CheckReport.lines()` lists errors and size gates only; the reports belong with Story 8.11.
  resolved: 2026-12-10 by Story 5.5 (#179). `CheckReport.notes` holds `lk20_note`: the `lists.yaml` LK20 aims the regular events cover and the ones they don't, printed as `NOTE` lines that never fail.
- source_spec: `.docs/implementation-artifacts/spec-1-3-create-a-user.md`
  summary: (Resolved by Story 1.7 (PR #201, `account.old_attempts` in `backend/app/features/account/jobs.py` deletes `auth_attempts` rows older than 24 hours); confirmed 2026-12-04 in `herding/sesjonslogg-issues-2` (#182).) Build the daily cleanup job from spine AD-14/Jobs that deletes `auth_attempts` rows older than 24 hours (with expired sessions and reset links), so the table stops growing and the privacy text's "en kort stund" holds.
  evidence: Story 1.3 counts every sign-up request, refused ones included, in `auth_attempts`, and nothing deletes the rows yet; no story in Epic 1 names the job explicitly.

## Deferred from: code review of spec-1-2-open-the-first-screen-on-any-device.md (2026-12-01)

- The focus halo over `LockedButton` and `Button variant="cta"` box-shadows (review row B2, `!important` in `global.css`) has no browser test; add the Playwright focus-ring check in the first story that puts either on a page. (The sheet focus check it was to sit beside is resolved 2026-12-04 by `herding/sesjonslogg-issues-2`, #171: `frontend/e2e/nickname.spec.ts` checks focus into the sheet and back to the row after a scrim click and after ×, in all three browsers. The focus halo stays open.)
- No story owns adding the mirror-selfie scene and its stickers to surface 01 (spec 1.2 Decision says "Epic 8"; epics.md maps the scene, UX-DR7, to 2.3 and 8.1); name it in the story that builds the shared scene primitive (2.3). **Owned by Story 2.6** (decided by the human, 2026-12-03, in spec 2.3): Story 2.3 builds the `Scene` primitive in `shared/ui/`, and Story 2.6 puts it on surface 01 with the hub's stickers; added to 2.6's acceptance criteria in `epics.md`.

## Deferred from: code review of spec-1-3-create-a-user.md (2026-12-01)

- (Resolved 2026-12-04 by `herding/sesjonslogg-issues-2`, #182: the text was checked against what Stories 1.7 and 1.8 built, and item 6 now says that in the playtest the tester list keeps the email and tester code until the analysis is done.) The privacy text (`frontend/src/features/account/privacy.ts`) describes «Slett bruker» in the menu (Story 1.7) and sign-up only for invited testers aged 18–20 (Story 1.8), neither of which exists after 1.3; add an AC to 1.7 and 1.8 to re-check the text, so a cut scope doesn't leave false statements live.
- (Resolved by Story 1.7 (PR #201, `account.old_attempts` deletes the rows after 24 hours); confirmed 2026-12-04 in `herding/sesjonslogg-issues-2` (#182).) The privacy text's «en kort stund» for network addresses stays false until the `auth_attempts` cleanup job above ships (already tracked; restated here so the 1.3 review trail points to it).
- (Resolved 2026-12-14 by #568: #181 was closed as not planned. No player outside the team signs up, so no data holder is named.) Privacy item 2 (NFR-3 item 2) names no playtest data holder: `frontend/src/features/account/privacy.ts` says only «teamet bak LifeMode» / «en i teamet», with no name or email. Story 1.9 must fill in the name and email before the playtest environment opens to testers. Reason for deferring: the group hasn't chosen the data holder yet, and no real players reach the app before 1.9.

- source_spec: `.docs/implementation-artifacts/spec-1-4-log-in-stay-logged-in-and-log-out.md`
  summary: (Resolved by Story 1.7 (PR #201, `account.old_attempts` deletes every attempt row, `login_failed` included, after 24 hours); confirmed 2026-12-04 in `herding/sesjonslogg-issues-2` (#182).) `login_failed` rows in `auth_attempts` for pairs that never log in successfully are never deleted, so build the daily cleanup job (attempt rows older than 24 h). The missing `address_key` index is done: Story 1.5's migration `0003` adds `(kind, address_key, created_at)`, which the pause query and the reset limits both use. The reset cap's query (`kind = 'reset_sent'` and the UTC day) uses neither index; harmless at 80 rows a day.
  evidence: Story 1.4 review (E7, B2): the spine's cleanup job is not built yet, so rows grow without limit; with fewer than 10 failures for an address the pause query scans every `login_failed` row of the network. Harmless at playtest scale (tens of testers).

- source_spec: `.docs/implementation-artifacts/spec-1-6-change-my-nickname.md`
  summary: The "user deleted after the session check → 401 not_logged_in" branches in `PATCH /api/account` (`account/api.py`) and `GET /api/game` (`life/api.py`) have no test; Story 1.7 should cover them once deletion exists.
  evidence: Story 1.6 review (V4): every test stops at the session check before the handlers run; removing either None check would give a 500 (GET) or a silent 204 (PATCH) with no test failing.

- source_spec: `.docs/implementation-artifacts/spec-1-5-get-a-new-password-with-a-reset-link.md`
  summary: (Resolved 2026-12-04 by `herding/sesjonslogg-issues`, #186.) The outer `except` in `send_reset_email` (`backend/app/features/account/reset_api.py`), which logs `reset email failed` with `code` and `user_id` only, never runs in a test; add one where the `reset_sent` insert fails or the sender raises, asserting a 200 and no address or link in any log record.
  evidence: Story 1.5 review (V3): `ResendSender.send` catches the common failure itself, so the outer handler is reached only by a DB error after an accepted send or a render error; removing it or logging the address keeps every test green.

- source_spec: `.docs/implementation-artifacts/spec-1-5-get-a-new-password-with-a-reset-link.md`
  summary: Every `POST /api/password-reset` for a new address writes a `reset_requested` row with no per-network cap and no `max_length` on `email` or `token`; the daily cleanup job (#174) must also delete `reset_requested`/`reset_sent` rows and expired `reset_links`, and a per-network write cap that still answers 200 should be considered.
  evidence: Story 1.5 review (B7): a script can write rows without bound while every answer stays 200; expired `reset_links` rows stay until a new link or logout everywhere.

- source_spec: `.docs/implementation-artifacts/spec-1-5-get-a-new-password-with-a-reset-link.md`
  summary: (Resolved 2026-12-04 by `herding/sesjonslogg-issues`, #185.) `log_in` (Story 1.4, `sessions_api.py`) never locks `users`, so a login with the old password that is mid-bcrypt when a reset or logout everywhere commits can insert a session afterwards; lock `users … FOR UPDATE` and re-check `password_hash` before creating the session.
  evidence: Story 1.5 review (E8): the spine's "no session left alive after a completed reset" and FR-5's logout everywhere both assume no session is created concurrently; the window is the ~250 ms bcrypt. Pre-existing since Story 1.4. Story 1.7 (PR #201 review) adds a second trigger: a login mid-bcrypt when `DELETE /api/account` commits inserts a session for a deleted user, a foreign-key violation that gives `500 internal_error` and an `error` log line the daily monitoring alerts on. The same lock and re-check fixes it, answering `401` when the user is gone. Story 1.10 (build review, EC2) adds a third trigger: a login with the old password mid-bcrypt when `PUT /api/account/password` commits still creates a session, so another device stays logged in after the change, though FR-4 promises every other device logged out. The same lock and re-check fixes it.

- source_spec: `.docs/implementation-artifacts/spec-1-7-delete-my-user.md`
  summary: (Resolved 2026-12-04 by `herding/sesjonslogg-issues`, #198.) Test the job runner's path where `pg_advisory_unlock` fails, so the lock connection is invalidated and the next run takes the lock again.
  evidence: Story 1.7 review (C4): no test reaches `lock.invalidate()` in `backend/app/shared/jobs/runner.py`; removing it would return a lock-holding connection to the pool and later runs would skip the job.

- source_spec: `.docs/implementation-artifacts/spec-2-2-choose-my-life-goal-and-start-a-life.md`
  summary: (Resolved 2026-12-04 by `herding/sesjonslogg-issues`, #194.) The content check doesn't enforce the PRD addendum's "no typed-in amounts" rule for game texts (events, and since Story 2.2 the `start` texts).
  evidence: `backend/app/shared/content/check.py` `_text_errors` checks placeholders, years and month names only, so a meaning like «Spar 100 000 kr» passes. The gap dates from Story 2.1's event check (review of 2.2, BH8).

## Deferred from: code review of spec-2-2-choose-my-life-goal-and-start-a-life (2026-12-03)

- source_spec: `.docs/implementation-artifacts/spec-2-2-choose-my-life-goal-and-start-a-life.md`
  summary: (Fixed 2026-12-03, #202.) A checked option radio may be indistinguishable in forced-colors mode (Windows High Contrast).
  evidence: Unverified, medium if true. `frontend/src/shared/ui/OptionRadio/OptionRadio.module.css` sets `appearance: none` on `.input` and draws the checked state as a `radial-gradient` background plus a border-colour change; there is no `@media (forced-colors: active)` rule. Settle it by emulating forced colors (Chrome DevTools → Rendering) and checking that a picked goal is visible (review 2 of PR #196, BH). Resolution: confirmed with Chrome's forced-colors emulation (no dot, only the thicker border); `OptionRadio.module.css` now has a forced-colors rule that draws the dot and a card outline in `Highlight`, checked by the human in Chrome.
- source_spec: `.docs/implementation-artifacts/spec-2-2-choose-my-life-goal-and-start-a-life.md`
  summary: (Resolved 2026-12-06 by Story 2.8: the store holds the pending action, and the four screens derive the saving control from it.) For Story 2.8: a game screen that remounts while a save is still pending should show «Lagrer …» / «Prøver fortsatt …», not its idle locked state.
  evidence: `pending` lives in the game store and survives navigation, but the picked option is the screen's local state. Leaving via «Meny» mid-save and coming back shows `LifeGoalScreen` with locked radios and the pick-first `LockedButton` until the answer arrives. Invisible with millisecond saves; with 2.8's retries it can last seconds (review 2 of PR #196, decision on «Meny» staying live).

## Deferred from: spec-2-3-get-the-pengegave-and-make-my-first-choice.md (2026-12-03)

- source_spec: `.docs/implementation-artifacts/spec-2-3-get-the-pengegave-and-make-my-first-choice.md`
  summary: (Resolved 2026-12-08 in herding 5, `spec-gh-273-herding-sesjonslogg-issues-5.md`: Story 2.6's selection step proposes only `ctx.content.regular_events`, `backend/app/features/life/engine/month.py:21`.) Story 2.6's selection step must never draw the gift event (`type: gift`, `E-000`); propose only `LibraryVersion.regular_events`.
  evidence: The gift event lives in `events/` beside the regular events (spec 2.3 Decisions); the content check already skips it in the regular counts. Added to Story 2.6's acceptance criteria in `epics.md`.

## Deferred from: code review of spec-1-10-change-my-password (2026-12-03)

- source_spec: `.docs/implementation-artifacts/spec-1-10-change-my-password.md`
  summary: (Resolved 2026-12-04 by `herding/sesjonslogg-issues`, #210.) Locked controls in `/meny` (the submits in `ChangePasswordSheet`, `DeleteAccountSheet` and `NicknameSheet`, and the `MenuActions` rows) set `aria-disabled` but no `aria-describedby` pointing at the reason, against the Epic 1 rule for locked controls.
  evidence: PR #207 review (Acceptance Auditor): `epic-1-context.md` says "a locked submit uses `aria-disabled` and stays focusable, with `aria-describedby` pointing at the reason". Pre-existing since Stories 1.6 and 1.7; Story 1.10 copied the pattern. Fix it once for every menu control.

## Deferred from: code review of spec-2-3-get-the-pengegave-and-make-my-first-choice.md (2026-12-03)

- source_spec: `.docs/implementation-artifacts/spec-2-3-get-the-pengegave-and-make-my-first-choice.md`
  summary: (Resolved 2026-12-08 in herding 5, `spec-gh-273-herding-sesjonslogg-issues-5.md`: Story 2.4 replaced the branch. `HjemStatus.tsx` now falls back to the hub only when the setup step has neither its looks nor its gift, which the server never sends, and `HjemStatus.test.tsx` tests both cases.) For Story 2.4: a setup gate without `view.gift` (`setup_avatar`, or `setup_gift` with no gift) falls back to the hub body with the title «Hjem», with no test and no way to finish setup. Story 2.4 must replace this branch and test it.
  evidence: PR #209 review (Blind Hunter, Edge Case Hunter, Verification Gap): `HjemStatus.tsx` has `if (gate === "setup" && !view.gift) gate = "hub"` and `SetupPlaceholder.tsx` is deleted. Not reachable in Story 2.3, since the engine sends `setup_gift` only with a gift.

## Deferred from: spec-gh-185-herding-sesjonslogg-issues.md (2026-12-04)

- source_spec: `.docs/implementation-artifacts/spec-gh-185-herding-sesjonslogg-issues.md`
  summary: (Resolved 2026-12-04 by `herding/sesjonslogg-issues-2`, #216: the engine `ruff.toml` files ban `builtins.open`, and an AST check in `test_boundaries.py` catches the bare name.) Engine packages can still call the builtin open().
  evidence: AD-1's intent bans files but no rule catches builtins.open; check whether ruff banned-api can ban a builtin before adding it. (#184, the refusal that dropped the refreshed cookie, had no entry here: spec-1-4 recorded it as E1, now marked fixed there.)

## Deferred from: spec-gh-205-herding-sesjonslogg-issues-2.md (2026-12-04)

- source_spec: `.docs/implementation-artifacts/spec-gh-205-herding-sesjonslogg-issues-2.md`
  summary: (Resolved 2026-12-04 by `herding/sesjonslogg-issues-3`, #219.) AD-1's engine-pure contract still lets an engine read files through other stdlib modules (`codecs`, `gzip`, `bz2`, `lzma`, `zipfile`, `tarfile`, `fileinput`, `mmap`, `sqlite3`, `dbm`, `shelve`, `tokenize`, `importlib.resources`, `pkgutil.get_data`) or reach the builtin through `getattr(builtins, "open")` / `__builtins__`.
  evidence: Review of the #216 fix (blind, edge): #168's forbidden list and the new `builtins.open` ban don't cover these. No engine uses any of them today; widening the list is a spine decision (AD-1) with plantings in `test_boundaries.py`, as #168 did.
- source_spec: `.docs/implementation-artifacts/spec-2-4-pick-my-avatar.md`
  summary: (Resolved 2026-12-04 by `herding/sesjonslogg-issues-3`, #222.) Move the setup screens' shared top bar (wordmark, «Meny»), chrome line and saving-button CSS into one `shared/ui` piece; LifeGoalScreen, GiftScreen and AvatarScreen each hold a copy.
  evidence: `AvatarScreen.module.css` and `GiftScreen.module.css` copy `.top`, `.menu`, `.wordmark`, `.chrome` and `.saving` from `LifeGoalScreen.module.css`; the next setup or full-screen gate would add a fourth copy. Tracked in issue #222.

## Deferred from: code review of spec-2-4-pick-my-avatar.md (2026-12-04)

- source_spec: `.docs/implementation-artifacts/spec-2-4-pick-my-avatar.md`
  summary: (Resolved 2026-12-04 by `herding/sesjonslogg-issues-3`, #224.) Story 2.8's list of turn refusals that get the other-device notice (`wrong_month`, `already_chosen`, later `plan_changed`) doesn't include `wrong_step`, added in Story 2.4.
  evidence: `epics.md:1151`. `wrong_step` comes from a stale tab (a `gift_choice` while `setup_avatar` is pending) and today shows the server's own line. Story 2.8 owns the notice and can add it there.
- source_spec: `.docs/implementation-artifacts/spec-1-9-reach-the-app-in-the-playtest-environment.md`
  summary: Story 1.9's second half: deploy to Vercel, Railway and Supabase from the `playtest` branch, set the dashboard toggles (Serverless off, Data API off) and the USD 6 alert and USD 10 hard limit, turn `PLAYTEST_RECORDS` on, run the #92 spike, fill in `docs/playtest/spike-results.md`, set `CLIENT_IP_HEADERS` from the finding, and close #92.
  evidence: Split by the human on 2026-12-04. It needs the team's cloud accounts and manual dashboard work that CI can't do; the repo side is delivered first.

## Deferred from: code review of spec-1-9-reach-the-app-in-the-playtest-environment.md (2026-12-04)

- source_spec: `.docs/implementation-artifacts/spec-1-9-reach-the-app-in-the-playtest-environment.md`
  summary: Check how the daily check's `"level":"error"` filter (`.github/workflows/daily-check.yml`) behaves on real `railway logs --json` output: it must catch a planted error line, and must give 0 on a normal day (no stderr lines Railway tags as error from Uvicorn, Alembic or Caddy, and no Caddy errors on client aborts or deploy 502s).
  evidence: Unverified (maybe-false, medium if true). Review 1 of Story 1.9 (V3, B8, E3): nobody has seen Railway's `--json` shape. It needs a Railway account, so it belongs to the follow-up PR `Story 1.9: spike-resultater` (spike item 15).

## Deferred from: code review of spec-2-10-see-only-my-own-game.md (2026-12-04)

- source_spec: `.docs/implementation-artifacts/spec-2-10-see-only-my-own-game.md`
  summary: (Resolved 2026-12-08 in herding 5, `spec-gh-273-herding-sesjonslogg-issues-5.md`: the line is gone from `epic-2-context.md`.) `epic-2-context.md` still tells Story 2.4 to replace the old branch and decide how, although 2.4 is done (#223).
  evidence: `epic-2-context.md:36`. It is an agent-context file, so it is updated when Epic 2's context is next refreshed.
- source_spec: `.docs/implementation-artifacts/spec-2-5-make-a-choice-in-an-event-and-see-what-happened.md`
  summary: A content fingerprint includes every model field's default, so adding a defaulted field to a content model or an effect ParamModel changes a frozen library's fingerprint without a content edit.
  evidence: `shared/content/fingerprint.py` `canonical()` walks all `model_fields`; it matters once library v1 is frozen (#126). Not a 2.5 defect: true for every content model since Story 2.1. AD-7's backfill (`content/config/backfill.yaml`) is the planned fix, built with the other freeze checks (#178).
  resolved: 2026-12-12 by Story 10.3 part 1 (#178). `canonical()` leaves out a model field whose value equals its default, so a defaulted field added to a content model, an effect's params or a manifest keeps every frozen fingerprint; `backfill.yaml` stays AD-7's way for a later field that needs another value for an older version, built when first needed.

## Deferred from: code review of spec-1-9-reach-the-app-in-the-playtest-environment.md (2026-12-06)

- The daily check (`.github/workflows/daily-check.yml`) passes when `railway logs --since 1d --json` returns zero lines (wrong service name, token scope, no deployment), so a check that read no logs is green. Unverified (medium if true): zero lines may be normal, since the backend runs with `--no-access-log`. Spike item 15 settles it by reading a normal day's real output. If a normal day has lines, fail on zero lines for `backend`.
- (Resolved 2026-12-06 in the same code review: the check-head patch rewrote the sentence.) `spec-1-9-caddy-healthcheck-and-schema-head-check.md` said «The last two fake one side» about the `check-head` tests, but `test_schema_check_head_reads_the_real_heads` fakes nothing (it only reads the database). Cosmetic; correct the sentence the next time that spec is touched.

## Deferred from: code review of spec-gh-244-herding-sesjonslogg-issues-4.md (2026-12-06)

- (Resolved 2026-12-08 in herding 5, `spec-gh-273-herding-sesjonslogg-issues-5.md`, #242: the frozen 401 rule now says «…and the check after it couldn't decide», with a Spec Change Log line. Matrix row 107 stays, since its check answers `401`, and triage C10 is history.) `spec-1-7-delete-my-user.md`'s frozen block (l. 69, matrix row 107) and triage C10 (l. 224) still state the old rule: a 401 after a lost delete always goes to `/`. Herding 4 (#244) narrowed it, and only the Spec Change Log (l. 186) points there. Updating the frozen block needs the human's renegotiation (A2, #242).

## Deferred from: spec-2-8-keep-playing-on-a-bad-connection-and-on-another-device.md (2026-12-06)

- source_spec: `.docs/implementation-artifacts/spec-2-8-keep-playing-on-a-bad-connection-and-on-another-device.md`
  summary: (Resolved 2026-12-07 in PR #258 by merging `main` into Story 2.6: `Hub.tsx` takes `pendingAction` and `offline`, tests in `Hub.test.tsx`; #254.) For Story 2.6: the hub's «Fortsett» (continue) must read `offline` and the pending action from the game store as the event options do: locked (`aria-disabled`) and described by the offline bar (`OFFLINE_BAR_ID`) while offline, «Lagrer …» / «Prøver fortsatt …» from `pendingAction` (also after a remount), and «Prøv igjen» in the chrome line once `stillTrying`.
  evidence: Story 2.8 built these rules into `shared/api/` and the four screens of Epic 2 so far (`LifeGoalScreen`, `AvatarScreen`, `GiftScreen`, `EventScreen`); 2.6 runs in parallel and adds the continue control, which 2.8 can't reach.

## Deferred from: scope split of Story 2.6 (2026-12-06)

- source_spec: .docs/implementation-artifacts/spec-2-6-continue-to-the-next-month.md
  summary: (Resolved 2026-12-06 by `spec-2-6-mirror-scene-on-the-first-screen.md`: 01 has the selfie scene with no marker and the mockup's three teaser stickers as text, in the shared sticker look.) Story 2.6, part 2: the first screen (surface 01) gets the mirror-selfie scene built with Story 2.3's `Scene` primitive and the hub's stickers, as the 2026-11-11 mockup draws it (moved from Epic 8, spec 2.3).
  evidence: Split from Story 2.6 by the user's choice (SE, 2026-12-06). It doesn't depend on the month loop and can be merged on its own as a `Story 2.6:` PR.
- source_spec: .docs/implementation-artifacts/spec-2-6-continue-to-the-next-month.md
  summary: (Resolved 2026-12-06 by `spec-2-6-p90-timing-gate-in-ci.md`: the CI step «Month p90 bound (NFR-9)» plays a seeded life on the play library over HTTP against Postgres and fails when the nearest-rank p90 of its 60 `continue`s' logged `duration_ms` is above `MONTH_P90_BOUND_MS`, default 200 ms.) Story 2.6, part 3: CI times month process and save over a seeded run and fails when the p90 is above the bound in config, which sits below NFR-9's 300 ms.
  evidence: Split from Story 2.6 by the user's choice (SE, 2026-12-06). It needs the continue action from part 1 and comes as its own `Story 2.6:` PR after it.

## Deferred from: review 2 of spec-2-6-continue-to-the-next-month.md (2026-12-07)

- (Resolved 2026-12-08 in herding 5, `spec-gh-273-herding-sesjonslogg-issues-5.md`, no code change: the playtest database is created at Story 1.9's deploy (#92; #237 decided to go live with a database), so it holds no row from before 2026-12-03. Reset a local stack that still has one with `docker compose down -v`, then `docker compose up` again.) A stored game whose `ledger.month` is not its `current_month` makes `close_month` raise `LedgerError` on every continue, which nothing maps, so the player gets a 500. Every start has called `open_month(1)` since Story 2.3 (`c8d55d0`, 2026-12-03), so only a row started before that and still active is affected. Before the playtest, either confirm that no such row exists, or add a `STATE_SCHEMA` step that sets `ledger.month` from `current_month` for an active life whose ledger month is 0.

## Deferred from: spec-gh-256-firefox-axe-crash.md (2026-12-07)

- source_spec: `.docs/implementation-artifacts/spec-gh-256-firefox-axe-crash.md`
  summary: Report the Firefox crash upstream (Playwright or Mozilla) and add a canary that shows when a Playwright upgrade fixes it, so `dropAriaElementReflection` in `frontend/e2e/helpers.ts` can go.
  evidence: The workaround is pinned to Firefox build 1572 in prose only. A static page with `<section aria-labelledby>` crashes when the property is read from both worlds (see the spec). Filing upstream is outward-facing, so the group decides.
  decision: The group won't report it upstream (2026-12-07). The workaround stays. After a Playwright upgrade, `frontend/e2e/axe-check.spec.ts` run without it shows whether it can go.
- source_spec: `.docs/implementation-artifacts/spec-2-9-log-in-as-a-seeded-test-player.md`
  summary: (Resolved 2026-12-08 in herding 5, `spec-gh-273-herding-sesjonslogg-issues-5.md`, #273: `hub_for` shows `summary_event` only once the month's event is answered, from `open_event`; `ci-hendelse.json` now has the quiet sentence.) The hub's «Denne måneden» says «Det skjedde noe denne måneden, og du tok et valg.» while the month's event still waits, since `backend/app/shared/engine/view.py:240` keys `summary_event` on a stored event, not on a chosen one.
  evidence: The dumped `ci-hendelse.json` (pending `event`, no results) has that summary. It doesn't show today, because the event gate hides the hub until the choice is made. It came with Story 2.6, not 2.9.

## Deferred from: spec-3-1-move-money-to-savings-and-earn-interest.md (2026-12-07)

- source_spec: `.docs/implementation-artifacts/spec-3-1-move-money-to-savings-and-earn-interest.md`
  summary: The hub's accounts tile (mockup V.hjem `.tile`, «Brukskonto» with the savings line and «Åpne banken») beside the wellbeing tile, and the bank in the right pane from 1100 px (UX-DR3; DESIGN «Phone, bank and job» in the device frame).
  evidence: The hub has no tile grid and no pane yet (the wellbeing tile is full width, Story 2.7), so Story 3.1 reaches the bank through the Penger tab only. The tile also shows the savings target, which comes with Story 3.4 (FR-57).
  decision: 2026-12-13, by the group (#280): after the playtest. The Penger tab covers the way in for the playtest; EXPERIENCE surface 17 says so.

## Deferred from: code review of spec-3-1-move-money-to-savings-and-earn-interest.md (2026-12-07)

- source_spec: `.docs/implementation-artifacts/spec-3-1-move-money-to-savings-and-earn-interest.md`
  summary: At 390 px the interest chip under «Denne måneden» sits partly behind the fixed CTA and the tab bar until the player scrolls (`frontend/src/app/(start)/hjem/Hub.module.css`).
  evidence: Story 3.1 moved the CTA above the tab bar and added the chips; keyboard focus still scrolls the chip clear (`scroll-margin-bottom`). Tracked in #286; the fix is a hub layout choice (more room under the section, or a different CTA place).

## Deferred from: code review of spec-3-1-pr-284-review-fixes.md (2026-12-08)

- source_spec: `.docs/implementation-artifacts/spec-3-1-pr-284-review-fixes.md`
  summary: Two e2e tests failed once and passed on a rerun in the local full run: `frontend/e2e/reset.spec.ts` (/glemt-passord axe, WebKit) and `frontend/e2e/continue.spec.ts` (Firefox).
  evidence: Seen while verifying the review fixes of PR #284 on a loaded machine; neither file was changed by Story 3.1. If CI shows them again, they need a look at timing.

## Deferred from: review of PR #283, Story 8.1 (2026-12-08)

- source_spec: `.docs/implementation-artifacts/spec-8-1-room-in-test-v1.md`
  summary: Adding a field with a default to `Lists` (as Story 8.1 did with `room_layers`) changes every library's fingerprint, because `canonical` in `backend/app/shared/content/fingerprint.py` hashes every non-text field, defaults included. After the content freeze (#126), the next story that adds a list field would fail `_check_frozen` for every frozen library.
  evidence: Unverified, medium if true. Harmless today, since v1 and test-v1 are both `frozen: false`. To settle it, freeze a copy of a library, add a defaulted field to `Lists`, and run the content check. Then decide before the freeze whether `canonical` skips fields left at their default or such additions need a new library version.
  resolved: 2026-12-12 by Story 10.3 part 1 (#178): `canonical` skips fields left at their default (`test_a_defaulted_field_keeps_the_canonical_form`).

- source_spec: `.docs/implementation-artifacts/spec-8-1-see-my-belongings-in-the-room.md`
  summary: The `belongings` slice has no `frontend/src/features/belongings/`. The picture-key map (`PICTURES`) lives in `frontend/src/shared/ui/Scene/Scene.tsx`, but the spine's Slices rule says each slice has the same name in `backend/app/features/` and `frontend/src/features/`.
  evidence: Low. Stories 8.2-8.5 will add picture keys to a shared component that no slice owns. The fix edits the spine (say the map lives in `shared/ui/Scene`, because every surface's scene uses it) or moves the map into the slice. The group decides.
  resolved: 2026-12-13 by `fiks/issue-pakke-a` (#288): the spine's Slices rule says the map lives in `shared/ui/Scene`, beside the drawing, because every surface that shows the mirror draws every layer and `shared/` never imports a slice.

## Deferred from: bmad-review of PR #283, Story 8.1 (2026-12-08)

The review rested on three lenses (adversarial, edge-case, verification-gap). The test-v1 T-015 comment, a test for a layer going back to its default, and tests for `blocks` and `changed` in the room check were fixed in the PR. These wait:

- source_spec: `.docs/implementation-artifacts/spec-8-1-see-my-belongings-in-the-room.md`
  summary: A room state's `picture` isn't checked against the picture keys the frontend draws (`PICTURES` in `frontend/src/shared/ui/Scene/Scene.tsx`). A typo passes `content check`, and the scene draws nothing while the alt says the belonging is there.
  evidence: Medium once Stories 8.2-8.5 add picture keys. Belongs with the item above on where the picture map lives: a shared list of keys could serve both the check and the scene.
  resolved: 2026-12-13 by `fiks/issue-pakke-a` (#288): one list, `RoomPicture`/`ROOM_PICTURES` in `content_model.py`, types `RoomState.picture` (the content check refuses a typo, `test_a_typod_picture_is_one_error_naming_the_keys_the_scene_draws`) and `RoomLayerView.picture`, whose OpenAPI enum makes `PICTURES` a `Record<RoomPicture, …>` that tsc checks.

- source_spec: `.docs/implementation-artifacts/spec-8-1-room-in-test-v1.md`
  summary: The room exists in three hand-kept copies: `library/v1/room/`, `library/test-v1/room/` and `ROOM_STATES` in `backend/app/shared/tests/engine_fixtures.py`. No test checks that they match, so a change to v1's room leaves Vitest and the engine tests on a stale room.
  evidence: Low today (the copies match). A test that compares the non-text fields of the three would close it.
  resolved: 2026-12-12 by `spec-fiks-rom-og-sjekk.md` (#289): `test_the_rooms_three_copies_agree_outside_their_texts` in `backend/tests/test_content_check.py`.

- source_spec: `.docs/implementation-artifacts/spec-8-1-see-my-belongings-in-the-room.md`
  summary: `frontend/e2e/room.spec.ts` swaps only `room.layers` and leaves `room.alt` on the default room, so no browser test checks that the alt matches the drawing. It also hard-codes the RGB values of `--sc-phone`, `--sc-phone-used` and `--sc-phone-used-shade`, so a token change turns it red.
  evidence: Low. Scene.test.tsx checks the alt in Vitest.
  resolved: 2026-12-12 by `spec-fiks-rom-og-sjekk.md` (#289): the e2e swaps `room.alt` with the layers and checks the image's name ends with it (and the server's alt before the swap); the colours are read from the tokens on the page.

- source_spec: `.docs/implementation-artifacts/spec-8-1-see-my-belongings-in-the-room.md`
  summary: `room` is an optional prop on `AvatarScreen`, `GiftScreen`, `EventScreen` and `ResultView`, though they already get `view.room`. A new surface that forgets it shows an empty room with no room alt and no type error.
  evidence: Low. Make it required (`SceneRoom | null`) or read it from `view` when the next surface (crisis, month summary) is built.
  resolved: 2026-12-12 by `spec-fiks-rom-og-sjekk.md` (#289): required (`X | null`) on those four and on `CardWarning`, `CrisisStep` and `CrisisEnd`, which came later with the same optional prop; `YearEndScreen`, which drew no room at all, now gets it too. `Scene` keeps it optional for the start page, which has no life.

- source_spec: `.docs/implementation-artifacts/spec-8-1-see-my-belongings-in-the-room.md`
  summary: Smaller content-check slips: a room state that parses but fails `check_item` (a typo'd flag) still feeds `room_errors`, so one typo gives many coverage errors (`backend/app/shared/content/loader.py:288-292`); a file named `room` instead of a folder is skipped silently (`loader.py:268`); an unlisted placeholder in a room text gives two errors; and `sceneAlt` in `Scene.tsx:94-98` adds a full stop after an alt that ends in `»` or `)`.
  evidence: Low. Each shows a confusing message or odd punctuation, never a wrong room.
  resolved: 2026-12-12 by `spec-fiks-rom-og-sjekk.md` (#289): `room_errors` takes only the states that passed `check_item`; a file in place of any item folder is named as a file, and its folder's library rule doesn't also report every item missing; the written-as-is kinds (room, expense, activity, open option) name an unlisted placeholder once; `sceneAlt` adds no full stop after a closing quote or bracket with a sentence end inside it (a full stop after «Kino» or (sprukket) with none inside is right and stays).

## Deferred from: spec-4-1-close-the-year-in-december.md (2026-12-08)

- source_spec: `.docs/implementation-artifacts/spec-4-1-close-the-year-in-december.md`
  summary: The year end's chips leave out charged interest (`interest.charged`), so once Epic 7 brings card and loan interest the year end shows less going out than did.
  evidence: `backend/app/features/year/engine/view.py` `build_year` makes chips for in, out and interest earned only; `test_the_chips_sum_this_years_months_and_show_interest_only_above_0` has `charged: 9` and the out chip stays −493.

- source_spec: `.docs/implementation-artifacts/spec-4-1-close-the-year-in-december.md`
  summary: Money booked in December's continue phase (slots `planned_activities` and `december_bsu`) falls in no year end, since the year end shows before continue and the next one sums from month 13.
  evidence: The slots have no handlers yet (`backend/tests/kernel_order.txt`). Stories 6.1 and 6.5 should decide whether the year end shows it as expected, as the spine does for the BSU deduction. Story 6.5 (2026-12-10): tax is charged in the open phase, so it is in the year end's figures; the December BSU deduction, now real with tax, is shown as expected by the BSU line («… kommer inn på brukskontoen når du fortsetter») and counts in December's closed totals (/aaret), so 6.5 adds nothing more. The activities part stays with 6.1. Story 6.2 (2026-12-10): December's applied activities are paid at December's continue and count in December's closed totals (/aaret), but the year end, which shows before that continue, has no line for them; its drops show on January's Hjem after the year end. Still open: whether the year end shows December's planned activities as expected.

- source_spec: `.docs/implementation-artifacts/spec-4-1-close-the-year-in-december.md`
  summary: The config `unlock_table` holds only each FR-18 row's opening month and age, not its offer-message month, the summer job's repeat months (30, 42) or the experience's closing month (56).
  evidence: PRD FR-18's table has those columns; Story 5.3 reads the same table to open the options and send the offers, and will need to add them.

## Deferred from: code review of spec-10-1-record-what-testers-do.md (2026-12-08)

- source_spec: `.docs/implementation-artifacts/spec-10-1-record-what-testers-do.md`
  summary: An account marked `users.is_test` after it was recorded keeps its `playtest_records` row until the account is deleted. `records.on_action` only stops new writes.
  evidence: `backend/app/features/playtest/records.py` `on_action` returns early for `is_test` and never deletes the row. Story 10.2's export must filter on `users.is_test`, or `playtest mark-test` must delete the record.

- source_spec: `.docs/implementation-artifacts/spec-10-1-record-what-testers-do.md`
  summary: (Resolved 2026-12-12 in `fiks/playtest-record`, #299.) Stories 3.6 (net savings at 20), 4.4 (ending), 5.2, 6.1 and 6.2 (CM-4 counts, plan time, invitations) have no acceptance criterion telling them to fill the playtest record. It is only in Story 10.1's "As built" note in `epics.md`.
  evidence: New fields on `PlaythroughEntry` (JSONB) need defaults, so that rows written during the playtest still pass `model_validate`.
  note: 2026-12-09, Story 5.2 adds nothing to the record: its spec leaves invitations and `invitation_applied` to Story 6.2.
  note: 2026-12-10, Story 3.6 does its part (#299): `PlaythroughEntry.net_savings_at_20` (already defaulted to null) is set to `goals.net_savings` by the action that completes the playthrough and kept after; epics.md's 3.6 has the AC. Rows written before stay valid with null. Left: 4.4 (ending), 6.1 and 6.2.
  note: 2026-12-10, Story 4.4 does its part (#299): `PlaythroughEntry.ending` (already defaulted to null) is set from the fact `ending` by the action that completes the playthrough and kept after; epics.md's 4.4 has the AC. Left: 6.1 and 6.2.
  note: 2026-12-12, resolved by `fiks/playtest-record` (#299, #385 point 4): the six CM-4 and plan-time fields on `PlaythroughEntry`, null by default; epics.md's 6.1 and 6.2 have the ACs, and 5.2's «As built» a note that it adds nothing.

## Deferred from: code review of spec-4-2-see-my-year.md (2026-12-08)

- source_spec: `.docs/implementation-artifacts/spec-4-2-see-my-year.md`
  summary: (Resolved 2026-12-09 in herding 6, `spec-gh-337-herding-sesjonslogg-issues-6.md`, #311: the rule moved to `Teaser.module.css` in Story 4.3 and now uses `--elevation-stuck`.) The year end's post-it (`YearEndScreen.module.css:109`) uses `--elevation-resting`, but DESIGN «Stuck on» gives post-its `--elevation-stuck`.
  evidence: Pre-existing from Story 4.1. Story 4.2's Never list rules out year-end changes, so Året's post-it is fixed there and the year end's waits for a story that touches it.

## Deferred from: code review of spec-gh-273-herding-sesjonslogg-issues-5.md (2026-12-08)

- source_spec: `.docs/implementation-artifacts/spec-gh-273-herding-sesjonslogg-issues-5.md`
  summary: (Resolved 2026-12-09 in herding 6, `spec-gh-337-herding-sesjonslogg-issues-6.md`, #330: `compose-smoke` runs `guard` with neither tool, which must stop with one line, and with a shim PATH that has only `gtimeout`.) The `gtimeout` path and the missing-tool failure in `infra/check-playtest-mode.sh guard` (#234) run in no workflow; CI runs `guard` on Linux, where `timeout` exists.
  evidence: Checked by hand only (PATH without `timeout`). Settle it with a CI step that runs `guard` with a shim PATH that has only `gtimeout`, or by someone running `guard` on a Mac.

## Deferred from: code review of spec-10-2-export-the-records-by-tester-code.md (2026-12-09)

- source_spec: `.docs/implementation-artifacts/spec-10-2-export-the-records-by-tester-code.md`
  summary: (Resolved 2026-12-09 in herding 6, `spec-gh-337-herding-sesjonslogg-issues-6.md`, #318: `test_playtest_export.py` covers the stdout write error, an empty stdout with the switch off and after a failed read, and the log handler back on stdout.) `playtest export -` has no tests for its failure paths: an `OSError` writing stdout, stdout staying empty when the switch is off or the read fails, and the moved log handlers pointing back at stdout afterwards.
  evidence: `test_playtest_export.py` covers only the `-` success path. The runbook doesn't offer `railway ssh` with `-` until it is checked, so add these tests then.

- source_spec: `.docs/implementation-artifacts/spec-10-2-export-the-records-by-tester-code.md`
  summary: (unverified, medium if true) The fallback's `pg_restore --exit-on-error` may stop on objects Supabase keeps in `public`, such as RLS policies naming `anon`/`authenticated` or defaults pointing at the `extensions` schema. The rehearsal used compose Postgres, not Supabase.
  evidence: Settled by taking `pg_dump --schema-only --schema=public` of the real Supabase project and restoring it into an empty `postgres:17` with the runbook's flags.

## Deferred from: code review of spec-gh-337-herding-sesjonslogg-issues-6.md (2026-12-09)

- source_spec: `.docs/implementation-artifacts/spec-gh-337-herding-sesjonslogg-issues-6.md`
  summary: (Resolved 2026-12-12 in `fiks/sheet-esc-enter`, #343: Esc closes at once through `cancel`; vitest and e2e cover Esc then Enter.) Esc closes `Sheet` through the late `close` event, so Enter on the opener before that event still loses the reopen, as #314 did for × and the scrim.
  evidence: Pre-existing; herding 6 kept Esc on the `close` event (Code Map). Settle it by handling `cancel` (preventDefault, then the same immediate close work) and an e2e test that presses Esc then Enter.

## Deferred from: spec-5-1-read-my-messages-on-the-phone.md (2026-12-08)

- source_spec: `.docs/implementation-artifacts/spec-5-1-read-my-messages-on-the-phone.md`
  summary: Area routes in the right pane from 1100 px (EXPERIENCE «Navigation», the ≥ 1100 row; DESIGN «Layout»): Melding, Penger and Jobb should open in the pane while the centre stays on Hjem. Story 5.1 shows the inbox in the pane on Hjem and Penger, and a row opens `/mobil/[id]` in the centre column; `/mobil` and `/mobil/[id]` have no pane beside them.
  evidence: Decided by the human on 2026-12-08, as Story 3.1 decided for the bank. Opening a route in the pane needs a pane router (parallel routes, or a pane state in the page session) and focus rules for the pane's h1 (EXPERIENCE «Focus moves»). It belongs with the bank in the pane (the Story 3.1 item above), so both move together.
- source_spec: `.docs/implementation-artifacts/spec-5-1-read-my-messages-on-the-phone.md`
  summary: When Story 5.2 writes `phone.messages`, a stored message's `params` must cover every placeholder its text uses besides `{nickname}` and `{month}`, and a stored version that no longer matches the library's must have a defined outcome. Today `_stored_row` (`backend/app/features/phone/engine/view.py`) renders with whatever is stored and ignores `arrived.version`, so a missing param raises `KeyError` and fails the whole `GET /api/game` view.
  evidence: Medium, unverified for 5.1. Nothing outside tests writes `phone.messages` in 5.1, so it can't happen yet. To settle it: have 5.2's selection step (or a `placeholders` field on `Message`, checked by the content check) guarantee the params, and test a version mismatch.
  resolved: 2026-12-09 by Story 5.2. The content check limits a message's placeholders to `{nickname}`, `{month}` and what its arrival stores (`{amount}` for the two bank arrivals), the bank proposer always stores `amount`, and a stored version that isn't the library's raises `ContentIdMissing` as a missing id does (`test_a_stored_version_the_library_doesnt_have_is_content_id_missing`).
- source_spec: `.docs/implementation-artifacts/spec-5-1-read-my-messages-on-the-phone.md`
  summary: (UX question for 5.2) In 5.1 the only rows are event copies, so the toast and the arrival sentence always show the copy of the event the player has just answered (event → result → hub). The frozen block and the matrix make the copy new in its month, so 5.1 keeps it. When 5.2 sends real messages, decide whether a resolved event's copy should start the toast and the sentence, or only sit unread in the inbox.
  evidence: PR review of #341, 2026-12-09 (adversarial lens). Settled by a UX decision in EXPERIENCE «Toast» and a test in `Hub.test.tsx`.
  resolved: 2026-12-09 by Story 5.2 (decided by the human): within a month the stored messages come first in fill order, then the event copy, so the toast shows a real message when there is one. EXPERIENCE «Toast» has the note; the order is the view's (`test_the_open_events_copy_comes_after_the_stored_messages_and_is_never_stored`).
- source_spec: `.docs/implementation-artifacts/spec-5-1-read-my-messages-on-the-phone.md`
  summary: A stored row's key is `m<month>-<index in phone.messages>` (`backend/app/features/phone/engine/view.py`, `_stored_row`). If Story 5.2 removes or reorders entries (for example a bank message a higher threshold replaces), later keys shift: `openedMessages` marks the wrong row and `/mobil/m4-2` opens another message.
  evidence: PR review of #341, 2026-12-09. Settled by 5.2 keeping `phone.messages` append-only (with a test), or storing an arrival sequence number on `ArrivedMessage` and keying by it.
  resolved: 2026-12-09 by Story 5.2. The arrivals moved to the kernel section `messages`, whose `arrived` is append-only (`test_arrived_is_append_only_across_months`); a replaced bank message waits in `carried` and is dropped there, never removed from `arrived`.
- source_spec: `.docs/implementation-artifacts/spec-5-1-read-my-messages-on-the-phone.md`
  summary: A row shows only its month («mar», «I mars»), with no year or age, so under «Tidligere» March in year 1 and March in year 3 look and sound the same. It matters once 5.2 fills the inbox and 5.5's follow-ups refer to earlier months.
  evidence: PR review of #341, 2026-12-09. Settled by adding an age marker to `MessageRowView` (for example «16 år», never a four-digit year), shown in the thread and the earlier rows.
  resolved: 2026-12-12 by `fiks/meldingsalder` (#348, `spec-fiks-meldingsalder.md`). `MessageRowView` has `age` (`age_in_months(month) // 12`) and `age_label` («16 år», from the shared `format_age`, which the calendar's meta uses too), for stored messages and event copies alike. An earlier row shows the age under its month (screen readers hear «mars» and «16 år»); a row new this month never shows the age (its dot shows until it is opened; its age is the calendar heading's); the thread reads «I mars · 16 år». Never a four-digit year.

## Deferred from: spec-9-1-ask-why-something-changed.md (2026-12-09)

- source_spec: `.docs/implementation-artifacts/spec-9-1-ask-why-something-changed.md`
  summary: «Hvorfor?» has no BSU comparison line («I BSU ville dette vært …») on savings interest.
  evidence: BSU (Story 3.2, #307) isn't merged, and the in-play lines are on the cut list (epics Story 9.1). If the team keeps those lines, Story 3.2 or a later one adds the line to the `explain` part's interest explanation in `backend/app/features/explain/engine/view.py`, with the BSU rate from config and the figure as a view field beside the text (AD-13).
- source_spec: `.docs/implementation-artifacts/spec-9-1-ask-why-something-changed.md`
  summary: «Hvorfor?» names a choice through its event's option (`_Texts.choice` in `backend/app/features/explain/engine/view.py`). A choice that isn't an event's (an activity, a one-off shift, an hours offer, the moped sale, per the spine's «Choice ids») would raise `ContentIdMissing` and fail the whole `GET /api/game` view.
  evidence: PR review of #345, 2026-12-09 (adversarial lens). Only the gift and regular events call `record_choice` today. Settled by the first story that records another kind of choice giving it a label in `explain` (for example a `kind` on `ChoiceRecord` and one label per kind), with a test.
- source_spec: `.docs/implementation-artifacts/spec-9-1-ask-why-something-changed.md`
  summary: Two choices of the same option in the same month would read the same share line on an interest entry, with different amounts.
  evidence: PR review of #345, 2026-12-09. No producer today: one event a month, and the gift is its own event. Settled when repeatable choices arrive (activities, Epic 6) by merging shares with the same label or naming them apart.

## Deferred from: spec-5-2-get-the-right-messages-each-month.md (2026-12-09)

- source_spec: `.docs/implementation-artifacts/spec-5-2-get-the-right-messages-each-month.md`
  summary: Once Story 3.2 (BSU) merges, `ledger.interest_earned_so_far` will also count BSU interest, so the savings-interest message («Sparekontoen har gitt deg {amount} i rente») can come early and show a figure that isn't the savings account's alone.
  evidence: Code review of Story 5.2 (blind hunter), 2026-12-09; severity medium, unverified, since 3.2 isn't on main. `interest_earned_so_far` sums the month totals' `interest.earned`, and `ledger.add_interest`'s docstring says BSU books its interest with cause `system:bsu_interest`. Whether BSU interest lands in the same `interest.earned` part settles it. If it does, 3.2 (or whichever of 3.2 and 5.2 merges last) counts only the cause `system:savings_interest`, with a test. **Settled 2026-12-10 in the 5.2 PR:** 3.2 merged first, and BSU interest is booked as `interest.earned`. Closed months keep only totals, so the sum counts both, and M-008 now says «Sparingen din har gitt deg …» (see the 5.2 spec's Implementation Notes).

## Deferred from: spec-3-3-pay-my-costs-and-choose-how-much-i-spend.md (2026-12-10)

- source_spec: `.docs/implementation-artifacts/spec-3-3-pay-my-costs-and-choose-how-much-i-spend.md`
  summary: Event options that *change* or *stop* an everyday cost (FR-23 «some event options start, change, or stop a monthly everyday cost»), and options that change the spending level, are not built. Starting a cost from an option, and stopping it from the bank, are.
  evidence: No v1 event uses either, and there is no design yet for how an option names the cost it changes or stops (a cost's id is its starting choice's cause, `choice:<seq>`, which content can't know). Settled by the first story whose content needs it, with an effect handler in `life` (cost) or `money` (spending) and a content-model field that names the cost, for example by the starting event and option.
- source_spec: `.docs/implementation-artifacts/spec-3-3-pay-my-costs-and-choose-how-much-i-spend.md`
  summary: Until Story 3.4's savings cover, an `always` charge (fixed and everyday costs) can leave the current account below 0 while savings hold money. The seed targets (`ci-siste`, `ci-ferdig`) and the examiner ranges in `life/seeds.py` were opened for it.
  evidence: Story 3.3's interim; 3.4 tightens the ranges again once savings cover the costs.
  resolved: 2026-12-10 by Story 3.4. Savings now cover the costs, so the current account goes below 0 only once savings are 0. `CI_LAST_BALANCE` is −55 668 kr (savings 0 at month 60) and `hendelse-venter` keeps `balance ≥ 0`. `midt-i-livet` and `siste-maned` keep an open balance range with `savings ≥ 0`: their rule now pays options from savings too and empties them, which the comment in `life/seeds.py` says. `backend/tests/test_savings_cover.py` replays every scenario and checks the invariant after every action.
- source_spec: `.docs/implementation-artifacts/spec-3-3-pay-my-costs-and-choose-how-much-i-spend.md`
  summary: For Story 3.4: the explain texts T-202 (`system.mobile`) and T-203 (`system.transport`) say the bill is taken «også når brukskontoen ikke har nok», which describes the interim with no savings cover. Reword them when savings cover the bill first.
  evidence: PR review of Story 3.3, 2026-12-10. True only until 3.4 puts savings cover in front of the `always` row.
  resolved: 2026-12-10 by Story 3.4. T-202 and T-203 (both libraries) now say «Det trekkes hver måned. Har ikke brukskontoen nok, dekker sparekontoen resten.»
- source_spec: `.docs/implementation-artifacts/spec-3-3-pay-my-costs-and-choose-how-much-i-spend.md`
  summary: For Story 3.4: `money_possible` checks the current account only, so from month 37 a negative current account (the bills) locks every event option that costs money, even while savings hold enough.
  evidence: PR review of Story 3.3, 2026-12-10. Settled when 3.4 lets savings cover a choice (FR-45), and `money_possible` counts the cover.
  resolved: 2026-12-10 by Story 3.4. `money_possible` is `ledger.missing_for_choice(state, cost) == 0`, the current account plus savings counted ≥ 0, and the event view's «Mangler» reads the same function; options pay through the row `choice`, covered from savings.
- source_spec: `.docs/implementation-artifacts/spec-3-3-pay-my-costs-and-choose-how-much-i-spend.md`
  summary: For Story 8.3: `summary.bills` (T-201) always names «mobilen og månedskortet», which is wrong for a player who owns a moped in the month they turn 18, once `owns_moped` gets a provider (no ticket is charged then).
  evidence: PR review of Story 3.3, 2026-12-10. `owns_moped` is false until 8.3, so the text is right today; 8.3 needs a moped variant or a text without the ticket.
  resolved: 2026-12-14 by `spec-fiks-c1-regningslinje-moped.md` (C1, #529). `build_bills_row` shows T-980 (`summary.bills_moped`, mobile only) when the month's ledger holds no `system:transport` charge, and T-201 when it does; both libraries.

## Deferred from: spec-5-3-unlock-options-as-i-grow-up.md (2026-12-10)

- source_spec: `.docs/implementation-artifacts/spec-5-3-unlock-options-as-i-grow-up.md`
  summary: (Resolved 2026-12-10 by Story 6.4: a rule of its own, `unlocks.offered_now`: the summer job can be taken only in an offer month of its row, for the July after, so no per-July `closes` is needed; it is paid in that July by `work`'s income step.) For Story 6.4: the summer job is offered in 18, 30 and 42 (`offers` in `unlock_table`), but its per-July closing (19/31/43) and its pay months are not in the table. `is_open` keeps it open from 18 to the end of the life.
  evidence: Story 5.3's decision: the summer job's closing and pay months belong to the job story. The table has one `closes` per row, so 6.4 needs either a closing per offer (a dated offer, «expires» in the option item, epic 5 context) or its own rule in the option.
- source_spec: `.docs/implementation-artifacts/spec-5-3-unlock-options-as-i-grow-up.md`
  summary: (Resolved 2026-12-12 by #431: M-130, the consumer loan's plain offer message, makes it 8 of 8.) The content check's offer gate («every offer row has its message») only warns: v1 has no offer message yet (0 of 8). It fails once library v1 is frozen (#126), so each option's story (5.4, 6.3/6.4, 7.1, 7.3, 8.2-8.5) must add its offer message before the freeze, and the freeze PR can't waive it (spine «Playtest minimum»: every offer message).
  evidence: Story 5.3 adds the gate beside the size gates (`offer_gate` in `backend/app/shared/content/check_runner.py`), blocking only when the manifest says `frozen: true`. The waiver list (`waived_gates`) isn't built yet; when it is, it must refuse this gate.
  resolved: 2026-12-12 by Story 10.3 part 1: `offer_messages` is in `check_runner.PLAYTEST_MINIMUM`, and a waiver of it is a schema error. The gate itself still warns on v1 (7 of 8) until the freeze.
- source_spec: `.docs/implementation-artifacts/spec-5-3-unlock-options-as-i-grow-up.md`
  summary: (Resolved 2026-12-10 by Story 5.4: `/aaret` drops a row past its `closes` (`has_closed` in `unlocks.py`), and the bank and the offer's thread show the option as expired with «Tilbudet varte ut august.».) For Story 5.4: after the experience closes (month 56), its `/aaret` post-it still shows as open (white) in months 57-60, while `require_open` refuses it. The post-it needs a closed or expired state.
  evidence: Code review of Story 5.3, 2026-12-10 (edge case hunter, blind hunter). `year/engine/view.py` sets `open=opens_at(row) <= month`. The yellow post-it means «not yet» (UX-DR31), so showing it as locked would mislead too. Expired offers are 5.4's (FR-48 «Dated offers»).
- source_spec: `.docs/implementation-artifacts/spec-5-3-unlock-options-as-i-grow-up.md`
  summary: (Resolved 2026-12-11 by Story 8.4: kind `offer` now also goes with arrival `drawn_offer`, which 6.6's extra shifts can reuse with their own offer kind.) For Stories 6.6 and 8.4: `Message` requires that kind `offer` and arrival `offer` (an FR-18 row) go together, so drawn offers (extra shifts, the gift moped) and the employer's answer about hours can't be kind `offer` yet. Those stories widen the rule with their own arrival.
  evidence: Code review of Story 5.3, 2026-12-10 (blind hunter). PRD FR-54 lists offers that aren't FR-18 rows; 5.3 built only the table's offers.
- source_spec: `.docs/implementation-artifacts/spec-5-3-unlock-options-as-i-grow-up.md`
  summary: (Resolved 2026-12-11 by Story 8.5: no variants. The miss is M-180, the paid licence's plain offer message (the gate counts it), and the gift is M-181 with its own arrival `family_gift`, outside the offer gate; the check wants at most one message per gift kind.) For the car licence story (8.x, FR-30): the month-37 car licence message carries the result of the gift draw, so it depends on the outcome. The offer gate counts `car_licence` as a row that needs a plain offer message. That story decides whether its message is an `offer` arrival with outcome variants or its own arrival, and updates the gate.
  evidence: Code review of Story 5.3, 2026-12-10 (blind hunter). An offer message has no parameters and at most one message per option.

## Deferred from: code review of spec-3-4-let-savings-cover-what-the-current-account-can-t.md (2026-12-10)

- source_spec: `.docs/implementation-artifacts/spec-3-4-let-savings-cover-what-the-current-account-can-t.md`
  summary: The examiner rule `first_free_option` picks the first option that isn't locked. With savings cover every paid option is unlocked, so the examiner users `midt-i-livet` (−1 131 kr at month 30) and `siste-maned` (−51 339 kr at month 60) spend their savings on options and end with savings 0 and the current account below 0. Their balance ranges stay open.
  evidence: Review of Story 3.4, 2026-12-10 (blind hunter, intent alignment). These are the users sensor sees. Settled by the group deciding how the examiner users play, for example the first unlocked option with no cost (FR-17 guarantees one), and then tightening the ranges to `balance ≥ 0` where the run allows it.
  resolved: 2026-12-11 by D5 in the Epic 4 retro (#368). The examiner users play `careful_option`: they take the part-time job and pick the first option the current account can pay, else the first free one. `midt-i-livet` ends month 30 at 8 718 kr with 23 049 kr saved, `siste-maned` month 60 at 10 050 kr with 24 762 kr saved, and every balance range is 0 or more.
- source_spec: `.docs/implementation-artifacts/spec-3-4-let-savings-cover-what-the-current-account-can-t.md`
  summary: Hjem's «Hva gikk pengene til?» shows «Flyttet fra sparekontoen» when savings paid for an event option, but has no row for the purchase itself, since UX's month summary lists spending, fixed costs, automatic transfers, evenings and the bills line only.
  evidence: Review of Story 3.4, 2026-12-10 (blind hunter), rejected for 3.4 as a new UX surface. Settled by a UX decision on whether the summary lists the month's purchases (a `money.purchases` row from the open month's `out/purchases` entries, named by their events), which would also show the gift's purchase in month 1.

## Deferred from: spec-3-6-see-how-close-i-am-to-my-life-goal.md (2026-12-10)

- source_spec: `.docs/implementation-artifacts/spec-3-6-see-how-close-i-am-to-my-life-goal.md`
  summary: What later stories own around rule 13's life goal. Story 5.4 enforces the month-56 purchase window and gives goal 3's card its states for «can afford it, buy it» (before the purchase the bar can show 100 % while `check` is not reached) and «too late» (not bought after month 56). Epic 7 makes `goals.debt()` real; goal 2's card must then not read as reached at 100 % while debt is above 0. Stories 6.1 and 6.5 build the after-the-plan copy with the December step, so the month-60 card equals `goal_result` once tax (and with it the BSU deduction) exists. Story 6.5 (2026-12-10) gives the deduction a value, so this is now reachable in month 60 with a BSU; the after-the-plan copy with the December step is 6.1's (AD-4's `apply_plan` copy). Story 4.4 must handle a life completed before 3.6, whose `goal_result` is None (done 2026-12-10 in Story 4.4: the ending runs `goals.check` on read when `goal_result` is None).
  evidence: Review of Story 3.6, 2026-12-10. `debt()` returns 0, `experience_bought` has no provider, and `build_bank`'s `after` is the state itself, so none of these cases can happen in play today.

## Deferred from: code review of spec-3-5-meet-unexpected-expenses.md (2026-12-10)

- source_spec: `.docs/implementation-artifacts/spec-3-5-meet-unexpected-expenses.md`
  summary: For Story 9.4 (FR-57 upcoming costs): a planned unexpected expense is drawn ahead of its month but is meant to be unexpected, so 9.4 must decide whether it is listed among next month's known costs.
  evidence: Review of Story 3.5, 2026-12-10 (blind hunter). The spine's upcoming-costs row wants a test that the costs listed in month M equal those charged when M+1 opens; an `out/unexpected` charge not listed breaks it, and listing it removes the surprise FR-24 teaches. Settled by 9.4 leaving `out/unexpected` out of that test, or by a UX decision to list it. (2026-12-11, Story 9.4) Resolved: the unexpected expense is not listed, and the test compares only `out/costs` and `tax/tax`, so `out/unexpected` is left out.

## Deferred from: spec-5-4-take-options-that-stay-open-including-the-big-experience.md (2026-12-10)

- source_spec: `.docs/implementation-artifacts/spec-5-4-take-options-that-stay-open-including-the-big-experience.md`
  summary: An option whose effect isn't possible now (`option_possible` false) is refused by `take_option` with `invalid_option`, but its view still says `available` with an open «Kjøp». No v1 option has such an effect yet; the first story whose option can hit it (a belonging or licence already held, Epic 8) should show it as `blocked` with a reason.
  evidence: Story 5.4 checks `option_possible` only in the action, since the view's statuses come from the FR-18 table, the rule, the conditions and the price.
- source_spec: `.docs/implementation-artifacts/spec-5-4-take-options-that-stay-open-including-the-big-experience.md`
  summary: For Story 6.3: the job options' `OptionView`s are built (`option_view`), but the job view that lists them isn't; 6.3 shows them there and decides whether the bank's «Kan kjøpes eller selges» keeps listing the jobs.
  evidence: Story 5.4 lists every open option in `phone.options` (the bank's section), as only the experience has an item.
- source_spec: `.docs/implementation-artifacts/spec-5-4-take-options-that-stay-open-including-the-big-experience.md`
  summary: Library test-v1 has no open option, so the CI users' dumped views list none and the frontend's option tests use hand-built `OptionView`s (`EXPERIENCE` in `envelopes.ts`). A seed user who plays goal 3 to month 44 on v1 would give a dumped view to test against.
  evidence: The CI seed users play test-v1 (worked examples' figures); adding an option there would change their runs.
- source_spec: `.docs/implementation-artifacts/spec-5-4-take-options-that-stay-open-including-the-big-experience.md`
  summary: (Resolved 2026-12-11 by Story 8.4 for the gift moped only: the gift isn't an open option, and its card has its own `taken` line «Du tok imot mopeden.».) A held one-at-a-time option (a job, a loan, a gift moped) shows T-341 «Kjøpt.», and the frontend announces «<navn> er kjøpt.», which is wrong for anything not bought. The first job, loan or moped story (6.3, 7.3, 8.4) adds a `held` status or a status text per option.
  evidence: `option_state` returns `taken` for a spent or a held option and the view has one text. v1's only option is the experience, which is bought. Found in the 5.4 review (BH1), decided without a human 2026-12-10.
- source_spec: `.docs/implementation-artifacts/spec-5-4-take-options-that-stay-open-including-the-big-experience.md`
  summary: A one-at-a-time option is held only while the owning slice's fact turns its `held_flag` true (AD-16; an option effect can't set a derived flag). Each option story (6.3/6.4, 7.3, 8.3) must make taking the option lead there through its own effect kind, and test «taken, then not offered or takeable while held»; otherwise the option can be bought again and again.
  evidence: The content check can't see which flag an effect kind's section leads to. No v1 option is one-at-a-time. Found in the 5.4 review (BH3, EC3).
- source_spec: `.docs/implementation-artifacts/spec-5-4-take-options-that-stay-open-including-the-big-experience.md`
  summary: The bank names an option purchase only by the generic «Kjøp» entry text, and Hjem's «Hva gikk pengene til?» has no purchases row; only «Hvorfor?» names the option.
  evidence: Event purchases show the same way today. Naming the row by the option would need the money view to read choice records. Found in the 5.4 review (BH5).

## Deferred from: spec-6-3-get-a-job-and-earn-a-wage.md (2026-12-10)

- source_spec: `.docs/implementation-artifacts/spec-6-3-get-a-job-and-earn-a-wage.md`
  summary: (Story 6.4, 2026-12-10: the summer job follows the jobs, taken with `take_job{option: "summer_job"}`, its item held by the `work` fact `has_summer_job`, tested twice-taken; the question below stays open for a clean-up.) For a later job story (6.4 summer job, or a clean-up): after merging Story 5.4 (#371) the part-time and full-time jobs have `options/` items (texts for the offer's thread, `has_job` as held flag), but are still taken with `work`'s `take_job`, since a job starts next month with config terms and can replace another; `take_option` refuses them. Whether the jobs' terms move onto their items, and `take_job` becomes an effect kind of `take_option` (5.4's «each option story leads to its held flag through its own effect kind»), is open. The after-school part-time job has no item (it isn't in FR-48's rule table) and is named by its teaser name.
  evidence: Merge of main into 6.3 (2026-12-10). The coordinator asked to keep 5.4 stable and adapt 6.3 with the smallest change.
- source_spec: `.docs/implementation-artifacts/spec-6-3-get-a-job-and-earn-a-wage.md`
  summary: For Stories 6.6 and 6.7: quitting, and the full-time job replacing the part-time one, must also end extra shifts, cancel a pending hours request and lapse an open hours offer (epics 6.3's last criterion). 6.3 has none of these, so `quit_job` only sets `end_month`.
  evidence: Story 6.3's acceptance criteria name 6.6 and 6.7 as the stories that add those tests.
- source_spec: `.docs/implementation-artifacts/spec-6-3-get-a-job-and-earn-a-wage.md`
  summary: For the group (#368): the examiner users' rule plays events only, so they never take a job and their balances show no wage. Whether the examiner lives should work is a seed decision.
  evidence: Spec 6.3 «Never» forbids changing examiner rules in this story.
  resolved: 2026-12-11 by D5 in the Epic 4 retro (#368). The examiner users play `careful_option`: they take the part-time job and pick the first option the current account can pay, else the first free one. `midt-i-livet` ends month 30 at 8 718 kr with 23 049 kr saved, `siste-maned` month 60 at 10 050 kr with 24 762 kr saved, and every balance range is 0 or more.
- source_spec: `.docs/implementation-artifacts/spec-6-3-get-a-job-and-earn-a-wage.md`
  summary: UX follow-ups for /jobb: the Jobb tab has no «noe nytt» dot for an unanswered offer (EXPERIENCE «Something new in an area»), the job view doesn't open in the right pane from 1100px (the pane still shows Meldinger, as for the bank), and «Si opp jobben» sends at once with the preview beside it, with no confirm sheet. Each needs a UX decision or its own story.
  evidence: Story 6.3 built the route, the tab and the offer card only; the pane deferral is the one Story 3.1 recorded for the bank.
- source_spec: `.docs/implementation-artifacts/spec-6-3-get-a-job-and-earn-a-wage.md`
  summary: For Story 5.4 (offers): the job offer card has no «Nei takk» and no expiry, and the M-020/M-021 thread keeps «Ta jobben» for as long as the option is open (FR-56's no and the offer's expiry come with 5.4's offer handling). The job preview shows the wage left after spending only, not after the running costs and bills.
  evidence: Review of Story 6.3, 2026-12-10 (intent alignment). 6.3's AC names the take, not the no; the preview's figure follows EXPERIENCE «Offer card» («kroner left after spending»).
- source_spec: `.docs/implementation-artifacts/spec-6-3-get-a-job-and-earn-a-wage.md`
  summary: Taking the full-time job ends the part-time job at the month it is taken in; quitting the full-time job in that same month (before it starts) removes it and leaves no job, since the part-time job was already ended. Whether that quit should give the part-time job back is a UX decision (an undo of the swap, or a confirm step on «Ta jobben» for the full-time job).
  evidence: Review of Story 6.3, 2026-12-10 (edge case hunter). The engine is consistent (two acts, the take and the quit) and the view says the part-time job ends; the swap is offered from month 55 only.
  resolved: 2026-12-10 by the review after merge (`fiks/review-etter-merge`). Quitting a job before it starts undoes the swap: the full-time job keeps the replaced part-time job's `choice_seq` in `Job.replaces`, and quitting it in that month holds the part-time job again (`test_quitting_the_full_time_job_in_its_swap_month_keeps_the_part_time_job`). A part-time job the player quit by hand first is not given back. Nor is one that hadn't started when the full-time job was taken: the swap removed it and its record (review of #380; v1 never meets this).
- source_spec: `.docs/implementation-artifacts/spec-6-3-get-a-job-and-earn-a-wage.md`
  summary: Copy and styling clean-up for the group: /jobb's chrome strings (engine constants in `work/engine/view.py`, among them a copy of money's `LOCKED_LAST_MONTH`) could move to `work` texts, the frontend's `JOB_OPTIONS` set in `PhoneStatus.tsx` is hand-written beside the API type, and `Job.module.css` repeats a few values the bank's CSS also has.
  evidence: Review of Story 6.3, 2026-12-10 (blind hunter). Each follows a pattern an earlier story set (money's chrome constants, the bank's CSS module); a shared move is its own change.

## Deferred from: spec-6-5-pay-tax-on-my-wages.md (2026-12-10)

- source_spec: `.docs/implementation-artifacts/spec-6-5-pay-tax-on-my-wages.md`
  summary: For Story 6.6 (the offer card): the job view's previews (`work/engine/view.py` `preview`, «… igjen etter forbruk hver måned») still use the gross wage, so with tax the kroner left after spending are too high for a job whose year's wages pass the trygdeavgift's lower limit. Tax in a preview needs the rest of the year's wages, which differ by the month the job starts; 6.6's offer card decides how to show it.
  evidence: Spec 6.5 «Never» leaves tax in the job view's previews to 6.6's offer card.

- source_spec: `.docs/implementation-artifacts/spec-6-5-pay-tax-on-my-wages.md`
  summary: For FR-40's disclosure story: tax now shows (the month summary's «Skatt», the bank's «Skatt», the year end's line), but the D1 disclosure («Forenklet: Skatten regnes ut fra hele årsinntekten din …», Rule Set D1) is not shown yet, and the frikort's 50 % withholding is not modelled (rule 3).
  evidence: Spec 6.5 «Never» leaves the D1 card to FR-40's story; review of Story 6.5, 2026-12-10 (blind hunter).

## Deferred from: spec-6-4-work-a-summer-job.md (2026-12-10)

- source_spec: `.docs/implementation-artifacts/spec-6-4-work-a-summer-job.md`
  summary: For Story 6.6: warn before an hours change or extra shifts would cut a summer job the player has taken (FR-47), and count extra shifts in July's cut. Until then the cut reads the running job's paid twelfths only, and raised hours are prepared states in the tests.
  evidence: Spec 6.4 «Never»; epic 6 context «Until 6.6 exists, raised hours and extra shifts are tested with prepared states».
- source_spec: `.docs/implementation-artifacts/spec-6-4-work-a-summer-job.md`
  summary: For Story 6.6: the summer offer's July preview (the summer pay left after spending) uses the gross pay, like the other previews; 6.6's offer card decides how tax shows there.
  evidence: Story 6.5's deferral of tax in the previews covers the job offers; the summer offer reuses the same preview.

## Deferred from: spec-6-1-plan-my-free-evenings.md (2026-12-10)

- source_spec: `.docs/implementation-artifacts/spec-6-1-plan-my-free-evenings.md`
  summary: For Story 6.2: the plan is not applied at continue yet (payment, drops with notes, the wellbeing effect, «Vanligvis n», invitations). Until then `money`'s goal card builds the after-the-plan copy itself from the fact `planned_costs` (`ledger.pay(row="choice")` on a copy, each cost only if it fits, cause `choice:0`); 6.2's `apply_plan` on the copy replaces it.
  evidence: Spec 6.1 «Never» and «Fact `planned_costs`».
  note: 2026-12-10, resolved by Story 6.2: the `planned_activities` step applies the plan at continue, `pipeline.apply_plan` runs it on the view's copy (`ViewContext.after_plan`), and `planned_costs` and `money.after_plan` are gone.
- source_spec: `.docs/implementation-artifacts/spec-6-1-plan-my-free-evenings.md`
  summary: Deferred from 6.1: the hub sticker «Planlegg n kvelder», D26's first-plan disclosure, the playtest's CM-4 counts, one-off shifts in the Jobb filter (6.7) and card-paid activities (Epic 7). The activity names and descriptions (A-001–A-007) and the plan's chrome lines are drafts for the group.
  evidence: Spec 6.1 «Never».
- source_spec: `.docs/implementation-artifacts/spec-6-1-plan-my-free-evenings.md`
  summary: From 6.1's review: no browser test of `/plan` (axe and the keyboard on the Plan tab's dot, the 1100 px switch between the sheet and the side list, focus from 1100 px); proposed `frontend/e2e/plan.spec.ts`.
  evidence: The story's AC says the dot is "checked with axe and the keyboard"; the component tests run in jsdom, which applies no CSS.
- source_spec: `.docs/implementation-artifacts/spec-6-1-plan-my-free-evenings.md`
  summary: From 6.1's review: PRD FR-53 «at most once a month (configuration)» is a fixed rule in `plan.py`, not a config figure; the group decides whether to add one.
  evidence: `apply_place_activity` refuses a second placement of the same activity with a fixed check.
- source_spec: `.docs/implementation-artifacts/spec-6-1-plan-my-free-evenings.md`
  summary: For Story 6.2: a placed activity that later spending no longer covers still counts in «Aktivitetene koster», while the goal card's copy skips it; 6.2's month-end drop can mark it.
  evidence: `missing_for` and `after_plan` skip one that no longer fits; `PlanPart.total` sums every placed cost.
  note: 2026-12-10, resolved by Story 6.2 (PR #379 review fix): «Aktivitetene koster» is what the after-the-plan copy pays, and an evening the copy drops carries its warning.
- source_spec: `.docs/implementation-artifacts/spec-6-1-plan-my-free-evenings.md`
  summary: From 6.1's review: A-006 says «med binding» but is paid once for one evening, and A-007 says «del av årsavgiften» with its price from a senior fee; the group checks the wording and the price sources (#57).
  evidence: `content/library/v1/activities/A-006.yaml`, `A-007.yaml` and `content/config/v1/figures.yaml`.

## Deferred from: spec-6-2-live-my-planned-activities-when-the-month-ends.md (2026-12-10)

- source_spec: `.docs/implementation-artifacts/spec-6-2-live-my-planned-activities-when-the-month-ends.md`
  summary: Deferred from 6.2: card-paid activities (7.2), one-off shifts (6.7), FR-58's invitations-per-year report and its seeded-run gate (8.11), and the playtest record's CM-4 counts and `invitation_applied` (#299). The 15 invitation activities (A-008–A-022), their messages (M-030–M-039, M-050–M-054) and the new chrome lines («Blir ikke noe av: …», «… ble ikke noe av. Du manglet …», «Invitasjon fra …», «Kveldene i <måned>») are drafts for the group; T-320–T-339 stay reserved on #294, unused.
  evidence: Spec 6.2 «Never» and «Content (v1 only)».
- source_spec: `.docs/implementation-artifacts/spec-6-2-live-my-planned-activities-when-the-month-ends.md`
  summary: No browser test of an invitation's thread or the «Ble ikke noe av» note cards: `test-v1` has no invitations (so the CI seeds keep their messages), and no seed user leaves a planned activity unpaid, so e2e can't reach them; they run in jsdom component tests only.
  evidence: Spec 6.2 «Never: invitations in `test-v1`»; Playwright isn't run locally.
- source_spec: `.docs/implementation-artifacts/spec-6-2-live-my-planned-activities-when-the-month-ends.md`
  summary: The after-the-plan copy stops after the wellbeing step (no December step, no rule 8), so in December the goal card doesn't include the BSU deduction and the trigger status reads the state, not the copy.
  evidence: Spec 6.2 «`apply_plan` (kernel)»: the December step on the copy would mark the goal card «Etter planlagte aktiviteter» in every December with no plan; the spine's AD-4 note says so. A later change could run it and compare only the plan's own effect.
- source_spec: `.docs/implementation-artifacts/spec-6-2-live-my-planned-activities-when-the-month-ends.md`
  summary: The content check doesn't fail a library below FR-17's invitation minimums: 12-20 invitation activities, and at least 6 invitations whose age range covers each game year. v1 meets both today (15 activities, 15 messages).
  evidence: Review of Story 6.2, 2026-12-11 (blind hunter). `invitation_errors` in `backend/app/shared/content/check.py` checks links, ages and flags only; PRD FR-17/FR-58 «the library is below its minimums … invitations per in-game year». Belongs with 8.11's content gates.
- source_spec: `.docs/implementation-artifacts/spec-6-2-live-my-planned-activities-when-the-month-ends.md`
  summary: The player never sees an applied activity's «Hvorfor?» line in the bank: it is paid at continue and the next month's `open_month` empties the ledger's entries, as for every month-end entry. Only month 60 keeps it. The next month's Hjem row «Kveldene i <måned>» shows what was paid.
  evidence: Review of Story 6.2, 2026-12-11 (edge case hunter). `ledger.open_month`; the acceptance criterion checks `explain_entry` on the copy's entry (`backend/tests/test_explain.py`). A later story could keep last month's entries readable.

## Deferred from: spec-5-5-meet-follow-ups-to-my-earlier-choices.md (2026-12-10)

- source_spec: `.docs/implementation-artifacts/spec-5-5-meet-follow-ups-to-my-earlier-choices.md`
  summary: For Story 8.11: report the follow-ups the engine dropped (`follow_ups.items` with status `dropped` and its reason `flag_cleared`, `no_fit` or `no_month`) from the seeded runs (FR-58 «dropped follow-ups»).
  evidence: Review of Story 5.5, 2026-12-10 (intent alignment). The engine stores every drop; no surface reads them yet.
- source_spec: `.docs/implementation-artifacts/spec-5-5-meet-follow-ups-to-my-earlier-choices.md`
  summary: The content check could refuse a follow-up whose `blocks_flags` hold a flag its own opener's option sets (it would always be dropped as `no_fit`).
  evidence: Review of Story 5.5, 2026-12-10 (edge case hunter). No v1 pair does it; a new rule beside `_follow_up_reach_errors`.
- source_spec: `.docs/implementation-artifacts/spec-5-5-meet-follow-ups-to-my-earlier-choices.md`
  summary: Reserve an order range for kernel state sections (for example slices from 20) and have `add_state_section` refuse a slice order inside it.
  evidence: Review of Story 5.5, 2026-12-10 (blind hunter). The kernel's `follow_ups` (10) made three test kernels move their sections from 10 to 15; 7.6/7.7's kernel sections would meet the same.

## Deferred from: spec-6-6-ask-for-more-or-fewer-hours-and-take-extra-shifts.md (2026-12-11)

- source_spec: `.docs/implementation-artifacts/spec-6-6-ask-for-more-or-fewer-hours-and-take-extra-shifts.md`
  summary: A yes to an hours offer or to extra shifts makes no choice record, and the extra wage is booked under `system:wage` with the job's own, so FR-42's three choices and «Hvorfor?» can't name «Ja takk til ekstravakter» as the cause of the extra pay.
  evidence: Spec 6.6 «Never: choice records»; the spine's AD-9 note (2026-12-11). A later story could give an accepted offer its own sequence number and split the wage's cause parts.
  decision: 2026-12-13, by the group (#415): kept for the playtest. Accepted hours, extra shifts and placed one-off shifts are booked under their system cause and are not choices the ending can name; choice records for them come after the playtest. AD-9, Story 6.7 in `epics.md` and PRD FR-42/FR-47 say so.
- source_spec: `.docs/implementation-artifacts/spec-6-6-ask-for-more-or-fewer-hours-and-take-extra-shifts.md`
  summary: Extra shifts offered by an event option (the effect kind `extra_shifts` is registered and tested, but no event content uses it), and one-off shifts (6.7).
  evidence: Spec 6.6 «Never: event content using extra_shifts, one-off shifts»; Epic 8 writes the events.
- source_spec: `.docs/implementation-artifacts/spec-6-6-ask-for-more-or-fewer-hours-and-take-extra-shifts.md`
  summary: `extra_shift_chance` (0.5) is a tuning value, and the texts of M-060–M-064 and the job view's new lines are drafts for the group.
  evidence: `content/config/{v1,test-v1}/figures.yaml` (status tuning); no rule in the brief's addendum fixes how often the employer offers extra shifts.
- source_spec: `.docs/implementation-artifacts/spec-6-6-ask-for-more-or-fewer-hours-and-take-extra-shifts.md`
  summary: `frontend/e2e/work-offers.spec.ts` and `uv run mypy app` were not run locally (Playwright needs the compose stack; mypy isn't a dev dependency of the backend); CI runs the e2e test.
  evidence: Implementation of Story 6.6, 2026-12-11.
- source_spec: `.docs/implementation-artifacts/spec-6-6-ask-for-more-or-fewer-hours-and-take-extra-shifts.md`
  summary: The yearly chance of an extra-shift offer is in effect below `extra_shift_chance`: the drawn month can fall before the job runs, at the limit or while extra shifts run, and that year's offer is then lost. (2026-12-12, #416) FR-55's flags on the extra-shift message are one more such condition: a month drawn before they start to hold is lost too. Tune it at the playtest (or redraw the month among the months that qualify). (Resolved 2026-12-13 by #416 point 2: the month is drawn only among the months where the offer can come, each such month drawing among the months left of the year, so a year brings its offer with the chance `extra_shift_chance` whenever the offer can come in the year's last month (December, or 59); a year whose job ends, or reaches the limit, before then can still lose it, less often than before. The number itself stays 0.5; tuning it is #48.)
  evidence: Review of Story 6.6, 2026-12-11. `offers.py` module docstring; `_drawn_month` draws the month once per year at its first month.
- source_spec: `.docs/implementation-artifacts/spec-6-6-ask-for-more-or-fewer-hours-and-take-extra-shifts.md`
  summary: FR-55's required and blocking flags for the employer's drawn offers aren't modelled (the `employer` arrival has no flags); add them when content needs them. (Resolved 2026-12-12 by #416 point 1: the `employer` arrival takes `requires_flags`/`blocks_flags` for `extra_shifts`, checked in `work`'s `employer_offers` before the draws. No v1 content names a flag.)
  evidence: Review of Story 6.6, 2026-12-11. `EmployerArrival` in `content_model.py`; `offers.py` module docstring.

## Deferred from: spec-8-3-buy-own-and-sell-a-moped.md (2026-12-11)

- source_spec: `.docs/implementation-artifacts/spec-8-3-buy-own-and-sell-a-moped.md`
  summary: Selling the moped as a crisis option (FR-32b) is built with the crisis months in Story 7.7; 8.3 sells it from the bank only.
  evidence: Spec 8.3 «Never» and «Crisis sale moved»; noted in `epics.md` and PRD FR-29.
- source_spec: `.docs/implementation-artifacts/spec-8-3-buy-own-and-sell-a-moped.md`
  summary: The moped's insurance and fuel are booked `out/costs` under the buying choice's cause, so the bank shows them as the generic fixed-cost row, not «Mopedforsikring»/«Bensin». FR-57's upcoming costs and the event screen's fixed-cost fact don't list them either. Own system causes and explain texts need `ledger.SYSTEM_CAUSES` (Pakke A). (2026-12-11, Story 9.4) The FR-57 half is resolved: «Hva kommer neste måned» lists them as «Mopedforsikring» and «Bensin til mopeden» (T-684, T-685). The bank row's label and the event screen's fact stay open.
  evidence: Spec 8.3 «Running costs under the buying choice's cause».
- source_spec: `.docs/implementation-artifacts/spec-8-3-buy-own-and-sell-a-moped.md`
  summary: A moped bought and sold in the same month returns its full price (0 months of depreciation) and costs nothing; rule 14 says nothing about it. A rule (e.g. no sale in the buying month, or a dealer margin) is for the group to decide. (2026-12-11, Story 8.4) The gift-moped half is resolved in PR #405's review: a gift moped can't be sold in the month it was taken (`can_sell`, `invalid_option`; «Selg» locked with T-699). The bought-moped half stays open for the group. (Resolved 2026-12-11 by #423, built on Story 8.5's branch: a bought moped sold in its buying month returns its price less a random 10-20 % loss, config `moped_same_month_loss_min`/`_max`, drawn and stored at the buy as `OwnedMoped.same_month_loss`, draw `moped:same_month_loss`.)
  evidence: `resale_value` with months = 0; `apply_moped_costs` starts the month after buying.
- source_spec: `.docs/implementation-artifacts/spec-8-3-buy-own-and-sell-a-moped.md`
  summary: No browser test of buying or selling the moped: `test-v1` has no moped item, so the CI seeds have no moped rows; it runs in jsdom component tests and the whole-kernel tests on v1 only. v1 has no moped event besides the repairs U-002–U-005.
  evidence: Spec 8.3 «add no e2e for now».
- source_spec: `.docs/implementation-artifacts/spec-8-3-buy-own-and-sell-a-moped.md`
  summary: Texts T-610–T-628 (kind `belongings`, and the ending's T-626–T-628) and the chrome «Mopeden er solgt.» are drafts for the group; T-629 stays reserved on #294, unused.
  evidence: Spec 8.3 «Texts … drafts the group may polish».
- source_spec: `.docs/implementation-artifacts/spec-8-3-buy-own-and-sell-a-moped.md`
  summary: The ending's line for a moped bought has no kroner figure (T-626). The exact figure is the price grown from the buying month plus each month's insurance and fuel grown from the month paid, less each month's ticket the moped saved from 18, grown from its month. The buy's rank still uses AD-9's choice money, which leaves the saved tickets out.
  evidence: PR #400 review, 2026-12-11: the first version grew the whole choice money from the buying month and ignored the tickets (about 11 750 kr of running costs grown from month 13, about 10 000 kr of tickets left out, for a moped kept 13-60). The ledger keeps only the sum per cause, and year can't import `belongings`' or `money`'s rules; building it needs a fact with the moped's owned months and monthly cost (or a shared pure rule), then a `run_diff`-like walk. The sale's own name, line and tip were fixed in the same review (T-625, T-627, T-628).
- source_spec: `.docs/implementation-artifacts/spec-6-7-take-one-off-shifts.md`
  summary: A placed one-off shift writes no choice record, so its pay is booked under the system cause `one_off_shift`, not the shift's own `choice:<seq>` (spine AD-9 lists placed one-off shifts among the choices). A choice record of its own needs a kind that `explain` and `year` can name (`option_name`, `library.event()` read event and option records), outside the `work` slice; the same holds for Story 6.6's hours and extra-shift answers.
  evidence: Spec 6.7 Design Notes; epics Story 6.7 «linked to the shift as its cause».
  decision: 2026-12-13, by the group (#415): kept for the playtest, see the Story 6.6 entry above; the choice record comes after the playtest.
- source_spec: `.docs/implementation-artifacts/spec-6-7-take-one-off-shifts.md`
  summary: The one-off shifts are config rows (`id`, `hours`, `from_age`, `to_age`) with names as `work` texts, not `library/shifts/` items: no version, flags, source per shift or short description (PRD addendum «One-off shift schema»). A library folder needs the shared content loader and check.
  evidence: Spec 6.7 Design Notes; PRD addendum note of 2026-12-11.
  resolved: 2026-12-13, decided by the group (#417): the shifts stay in the config, and the as-built row is the schema. The PRD addendum's «One-off shift schema» and the spine's AD-7 layout say so.
- source_spec: `.docs/implementation-artifacts/spec-6-7-take-one-off-shifts.md`
  summary: Shift names (T-482-T-485), the explain texts (T-480, T-481), the view lines («Vakter du kan ta i <måned>», «For mange timer: …») and the shift lengths and count per month are drafts and tuning values for the group; T-486-T-489 stay reserved on #294, unused.
  evidence: Spec 6.7 «Texts».

## Deferred from: spec-9-4-see-what-s-coming-next-month.md (2026-12-11)

- source_spec: `.docs/implementation-artifacts/spec-9-4-see-what-s-coming-next-month.md`
  summary: Texts T-680-T-686 (explain `upcoming.*`, belongings `upcoming.moped_*`; T-686 `upcoming.ended` added in the review of #421) and the chrome «Hva kommer neste måned» are drafts for the group; T-687-T-689 stay reserved on #294, unused.
  evidence: Spec 9.4 «Text IDs».
- source_spec: `.docs/implementation-artifacts/spec-9-4-see-what-s-coming-next-month.md`
  summary: The spending note shows while the fact `has_job` is true (a job held runs next month). A summer job or one-off shifts paid next month without a job held give spending too, but no note. (2026-12-11, review of #421) Resolved: `work`'s provider adds `UpcomingWage` (next month's wage after tax from its own income and tax steps), and the note follows it; the seeded runs check it against M+1's `wage_after_tax`.
  evidence: `features/explain/engine/upcoming.py`; `explain` reads only facts, and no fact says whether next month pays a wage.
- source_spec: `.docs/implementation-artifacts/spec-9-4-see-what-s-coming-next-month.md`
  summary: Half of 9.4's acceptance criterion is still open: the card shown as its current balance, and the consumer-loan, payment-plan and family-loan instalments. 7.1, 7.2 and 7.6 already built the card, but `credit` registers no upcoming-cost provider. Its next-month bill and interest aren't listed either. Pakke A (Epic 7) registers them at orders 50-59, as the note in `epics.md` says. (2026-12-11, #422) Resolved but for the payment plan (Story 7.8): `credit` lists the family-loan instalment (50), the consumer-loan instalment (51) and the card as its current balance (59). Its bill and interest are not listed, on purpose (FR-57: the card is not a forecast; the bill depends on M+1's card purchases, interest and money). (2026-12-14, retro action I5) Resolved for the payment plan too: Story 7.8 registers its instalment at order 52 (`upcoming_plan`), and `credit/tests/test_plan.py` compares it with the next month's booking.
  evidence: The 9.4 intent forbids touching `features/credit/`. `backend/tests/test_upcoming.py`'s `COMPARED` covers only `out/costs` and `tax/tax`, so it can't catch a credit row that's missing. Raised in review of 9.4, 2026-12-11 (blind hunter, edge-case hunter, intent audit).
  resolved: 2026-12-14 (Epic 9 retro I5, #553): `credit` lists all four rows (family loan 50, consumer loan 51, payment plan 52, card balance 59). The three instalments book `internal/transfer`, so `credit`'s own tests compare them with the next month's booking (`test_family.py`, `test_loan.py`, `test_plan.py`), not `COMPARED`.

## Deferred from: spec-8-5-get-the-car-licence-and-borrow-the-car.md (2026-12-11)

- source_spec: `.docs/implementation-artifacts/spec-8-5-get-the-car-licence-and-borrow-the-car.md`
  summary: Texts T-820–T-832 (kind `belongings` and the explain keys `system.car_fuel`/`share.car_fuel`), M-180, M-181 and the item «Billappen» are drafts for the group (NFR-8); T-831's wording was not given by the spec. T-833–T-839 stay reserved, unused. `car_licence_gift_chance` 0.50 is a tuning value.
  evidence: Spec 8.5 «Texts (drafts, NFR-8)» and «Choices made without asking».
- source_spec: `.docs/implementation-artifacts/spec-8-5-get-the-car-licence-and-borrow-the-car.md`
  summary: No browser test of the car: no seeded test player can borrow it (test-v1 has no paid licence item and `ci-siste` is month 60, where the control is locked and, since #458 (2026-12-12), `borrow_car` is refused `invalid_option`). It is covered by `backend/tests/test_car.py` (whole kernel on v1) and the jsdom tests of `CarPanel` and `/penger`.
  evidence: Spec 8.5 «No e2e».
- source_spec: `.docs/implementation-artifacts/spec-8-5-get-the-car-licence-and-borrow-the-car.md`
  summary: No car events yet: `borrows_car` opens M-054 «Biltur med venner» (A-022), but the car events FR-30 names are content for Stories 8.9 and 8.10. The ending (FR-42) doesn't count the fuel as a choice's money, since borrowing is no choice record; whether «Låne bilen» should show on the ending is for the group.
  evidence: Spec 8.5 «Borrowing is not a choice record, fuel is a system cause».
- source_spec: `.docs/implementation-artifacts/spec-8-5-get-the-car-licence-and-borrow-the-car.md`
  summary: A document already past month 37 when this story is deployed gets its draw in its next month, and on a miss `belongings`' proposer sends M-180 then, since `phone`'s offer proposer sends it only in month 37 (a slight extension of the spec, so each player still gets one family message). A late gift brings M-181 as usual. Between the deploy and that month, such a player has no car licence and the paid one is refused (no stored draw). (Review of PR #450: the bank now shows «Billappen» blocked with «Familien har ikke sagt ennå om de gir deg billappen.» then, since the item requires `car_licence_gift_missed`.)
  evidence: `belongings/engine/car.py` `propose_car_licence_message`.
- source_spec: `.docs/implementation-artifacts/spec-9-5-pin-a-savings-target-and-see-this-year-s-activity-spend.md`
  summary: M-007 (goal 1 at 100 %, approved content) says «Du har nådd sparemålet ditt», while 9.5's M-173 uses «sparemålet» for the pinned target (the UX wording keeps «sparemålet» for the target and «livsmålet» for the life goal); M-170/M-171 open with «Bra jobba!»/«Halvveis!» like M-004/M-005. M-170–M-173 and T-800–T-817 are drafts for the content lead.
  evidence: Review of Story 9.5 (triage row 6): a goal-1 player can get M-007 and a savings-target message in the same game.
- source_spec: `.docs/implementation-artifacts/spec-9-5-pin-a-savings-target-and-see-this-year-s-activity-spend.md`
  summary: The result's outcome line for the savings target («Sparemålet <navn>: x % → y %») and the hub tile's after-plan mark for the target. EXPERIENCE described both, but they weren't in Story 9.5's acceptance criteria, and 9.5 didn't build them (#471).
  evidence: `after_plan` is only in the savings target's own view (`explain/engine/savings_target.py`); building them needs new draft texts before the freeze.
  decision: 2026-12-13, by the group (#471): removed from EXPERIENCE (the wording table, the savings target row and Flow 5's climax) and reconsidered after the playtest.
- source_spec: `.docs/implementation-artifacts/spec-7-8-split-my-card-debt-into-a-payment-plan.md`
  summary: (Resolved 2026-12-12 by #467: `loan.instalments_by_last` counts both, stopping at month 60.) A consumer loan taken late shows «Avdrag igjen» counting instalments past month 60, though what is left at 20 is debt (rule 13). The payment plan's part is fixed in Story 7.8 (2026-12-12): its note and end screen name the months by month 60 and add that the rest becomes debt (T-795), and `plan.instalments_left` stops at month 60.
  evidence: The consumer loan's `view._instalments_left` loops until the balance is 0, with no stop at `LAST_MONTH` (Story 7.8 review, finding 11).
- source_spec: `.docs/implementation-artifacts/spec-7-8-split-my-card-debt-into-a-payment-plan.md`
  summary: (Resolved 2026-12-12 by #468: `plan.left_each_month` takes off the consumer loan's next instalment and the family loan's next stored instalment. T-792's wording is unchanged; see the entry from spec-fiks-kreditt-for-frysen.) «What is left each month» in the payment plan's crisis note leaves out the consumer and family loans' instalments, so with a loan running it is too high and «Avdraget trekkes hver måned, også når pengene ikke strekker til» may not show.
  evidence: `plan.left_each_month` is the wage after tax less the month's booked `out/costs` (the spec's definition); the loans' instalments are `internal/transfer` (Story 7.8 review, finding 3).

## Deferred from: spec-fiks-kreditt-for-frysen.md (2026-12-12)

- source_spec: `.docs/implementation-artifacts/spec-fiks-kreditt-for-frysen.md`
  summary: M-130 (the consumer loan's offer, #431) is a plain bank message with no open-option item, so its thread shows the bubble only and no loan card under it; the loan offer is in Penger. Whether the thread should show the loan offer (an item, `OWN_ACTION_OPTIONS` in `phone`, a thread answer in `PhoneStatus.tsx`, the open-option gate's FR-48 checks) is open. M-130's text is a draft for the content lead (NFR-8).
  evidence: Spec «M-130 without an option item». The library check's open-option rule names the exception (`PLAIN_OFFER_OPTIONS` in `backend/app/shared/content/check.py`).
  decision: 2026-12-13, by the group (#431): M-130 stays a plain message for the playtest; the loan card in the thread is built after the playtest. PRD FR-19 and FR-25 say so.
- source_spec: `.docs/implementation-artifacts/spec-fiks-kreditt-for-frysen.md`
  summary: T-792 («… igjen av lønna hver måned etter kostnadene») still names only the costs, though `left_each_month` now also takes off the loans' next instalments (#468). A wording that names the instalments is for the content lead.
  evidence: Spec «Left each month»: T-792 is another content owner's approved draft.
- source_spec: `.docs/implementation-artifacts/spec-fiks-kreditt-for-frysen.md`
  summary: (Resolved 2026-12-12 by #493, `spec-fiks-laanekort-rest.md`: the loan's `current` view has `rest_note`, T-795 reused unchanged, shown on the loan card when the instalments by month 60 don't pay the loan off.) A consumer loan taken late shows «Avdrag igjen» counted only to month 60 (#467), but the loan card has no line saying the rest becomes debt at 20, as the payment plan has with T-795. Adding it needs a new text, a field on the loan's view part and a frontend change.
  evidence: Review of fiks/kreditt-for-frysen (Blind Hunter finding 8); `credit/engine/view.py` `_loan_current`.

## Deferred from: spec-fiks-bil-maaned-60.md (2026-12-12)

- source_spec: `.docs/implementation-artifacts/spec-fiks-bil-maaned-60.md`
  summary: A slow BSU withdrawal whose sheet is closed (offline with ×, then back online, or after leaving the bank and coming back) shows no «Prøv igjen» anywhere: the transfer section leaves out its own whenever `bsu_withdraw` is pending, and the offline bar has none while an action is pending. #458 fixed the same gap for the moped's sell sheet (`sellSheetOpen` in `Bank.tsx`).
  evidence: Review of fiks/bil-maaned-60 (Edge Case Hunter). Pre-existing since Story 3.2; the fix would track the BSU sheet's open state the same way.
- source_spec: `.docs/implementation-artifacts/spec-fiks-bil-maaned-60.md`
  summary: In month 60 the view's `no_effect_actions` still lists `borrow_car` (and `ask_hours`), though the backend now refuses both with `invalid_option`. No frontend code reads the list.
  evidence: Review of fiks/bil-maaned-60 (Blind Hunter, verification gap, intent audit). The list comes from `kernel.next_month_actions` (`shared/engine/view.py`); excluding refused actions needs a change in the shared engine, and `kernel.py` was frozen this round.
  resolved: 2026-12-13 by `fiks/issue-pakke-a` (#505): `add_action(..., refused_in_last_month=True)` on `borrow_car` and `ask_hours`, and the view lists `kernel.last_month_no_effect_actions` (`test_month_60s_next_month_actions_have_no_effect`).

## Deferred from: Story 10.3 part 1, the freeze checks (2026-12-12)

- source_spec: `.docs/implementation-artifacts/spec-10-3-del-1-frys-sjekker.md`
  summary: Before the freeze PR (Story 10.3 part 2), count a crisis month's event in the seeded runs: `seeded_runs._record_month` reads only `selection.event`, while a crisis month's event sits in `selection.crisis` (Story 7.7), so v1's `months_without_event` shows 14 (careless e's crisis months 13, 16, …, 52) where PRD «Highlight event» counts a crisis event as the month's event.
  evidence: `months_without_event` is a non-waivable playtest-minimum gate, so a frozen v1 fails the check until this is fixed. The fix is in `backend/app/seeded_runs.py`, which Pakke F owned in this loop; #406's last comment names the same warning.
  resolved: 2026-12-12 by `fiks/innhold-for-frysen` (#488, PR #503): `_record_month` takes `selection.event or selection.crisis`. v1's `months_without_event` is 0 (content check 2026-12-14).
- source_spec: `.docs/implementation-artifacts/spec-10-3-del-1-frys-sjekker.md`
  summary: Guard against changing an existing content-model field's default after a freeze: the fingerprint leaves out a field at its default (#178), so a frozen version that leaves the field out would play the new default with an unchanged fingerprint.
  evidence: Review of 10.3 part 1 (blind, edge case and verification layers), e.g. `MoneyParams.card_payable: bool = False`. The spine (AD-7 Loading) now says a default never changes once a version is frozen; a test that pins every content model's and effect params' defaults would enforce it. Medium; before or with part 2.
  resolved: 2026-12-12 by Story 10.3 part 1, after the code review of PR #490: `backend/tests/test_content_defaults.py` pins the default of every field of every content model and effect kind's params (found from `ContentModel`'s subclasses and the kernel's effect table, never a list) against `backend/tests/content_defaults.json`, and fails CI on a changed or removed default with the reason; `uv run python -m tests.test_content_defaults` only adds new entries.
- source_spec: `.docs/implementation-artifacts/spec-10-3-del-1-frys-sjekker.md`
  summary: Let `seeded_runs.crisis_coverage` reuse `check_runner.CRISIS_TRIGGER_AGES` and the gate's coverage rule instead of its own table and loop.
  evidence: Two tables and two loops today; a test pins the tables equal, not the loops (the gate counts month by month, the report by whole year). `seeded_runs.py` was Pakke F's in this loop.

## Deferred from: spec-fiks-laanekort-rest.md (2026-12-12)

- source_spec: `.docs/implementation-artifacts/spec-fiks-laanekort-rest.md`
  summary: The loan offer's sheet («Se hva et lån koster») says nothing about the rest becoming debt at 20 before the loan is taken, though every 24- and 36-month loan (the loan opens in month 37) and every 12-month loan taken after month 48 runs past month 60. Only the running loan's card says it (#493).
  evidence: Review of fiks/laanekort-rest (Blind Hunter finding 1). `loan.quote` doesn't know the month; a line in the sheet needs a quote or offer field and a text decision (reuse T-795 or a new draft), which is the group's (FR-19, FR-25).
- source_spec: `.docs/implementation-artifacts/spec-fiks-laanekort-rest.md`
  summary: T-795 (`plan.rest`) is now used on the loan card too, but its YAML comment names only the payment plan; a rewrite for the plan alone would change the loan card as well.
  evidence: Review of fiks/laanekort-rest (Blind Hunter finding 8). The fix may not edit v1 texts; for the content lead when polishing T-795 (NFR-8).

## Deferred from: spec-gh-48-seeded-runs-laan-og-vakter.md (2026-12-13)

- source_spec: `.docs/implementation-artifacts/spec-gh-48-seeded-runs-laan-og-vakter.md`
  summary: A careful seeded run's spending policy (`_month_action`'s `spending`) sets its own level again the month after a crisis step lowered it, so «Senk forbruket» lasts one month in the runs (the job-losing card borrower lowers it 11 times on v1).
  evidence: Seen in the new borrower run's crisis steps. The behaviour is older than this fix and shared by every careful run (NOK 0 included), so changing it would move the reference catalogue's figures; for the 10.3 tuning (#48) to decide whether a careful run keeps the lowered level.

## Deferred from: spec-fiks-beslutninger-2026-12-13.md (2026-12-13)

- source_spec: `.docs/implementation-artifacts/spec-fiks-beslutninger-2026-12-13.md`
  summary: #411 point 2, after the playtest (group decision 2026-12-13): the month summary doesn't say what went on the card, and «Hverdagsforbruk» counts the card's share, so its amount can be larger than what the current account fell.
  evidence: Deferred in Story 7.2 (#401) and #411; needs a UX choice and new draft texts, which the group put after the playtest. Point 1 (the declined activity) is built in this fix.
- source_spec: `.docs/implementation-artifacts/spec-fiks-beslutninger-2026-12-13.md`
  summary: #411 point 3, after the playtest (group decision 2026-12-13): the savings goal's «Etter planlagte aktiviteter» doesn't show that activities on the card raise the card debt.
  evidence: Deferred in Story 7.2 (#401) and #411; needs a UX choice (Epic 9 retro R5 waits on it), which the group put after the playtest.

## Deferred from: spec-fiks-kjop-bekreftelse.md (2026-12-13)

- source_spec: `.docs/implementation-artifacts/spec-fiks-kjop-bekreftelse.md`
  summary: On /mobil, a purchase still trying whose confirm sheet was closed offline leaves no «Prøv igjen» on the screen, since the offline bar drops its retry while an action is pending and the thread has no chrome line.
  evidence: Review of fiks/kjop-bekreftelse-382 (Edge Case Hunter). `PhoneStatus.tsx:246` gives `OfflineBar` no `onRetry` while `pendingAction` is set; the same holds before #382 for the gift moped's «Ta imot». The save still retries by itself once the connection is back (FR-6).
- source_spec: `.docs/implementation-artifacts/spec-fiks-kjop-bekreftelse.md`
  summary: The moped's confirm sheet doesn't repeat that insurance and fuel start the month after, and «Kjøpet kan ikke angres.» reads oddly for a moped that can be sold later; a per-item consequence line would need a text decision.
  evidence: Review of fiks/kjop-bekreftelse-382 (Blind Hunter). The row's description already says «Forsikring og bensin kommer i tillegg.»; the wording is the group's (NFR-8), listed in the PR with the other drafts.
- source_spec: `.docs/implementation-artifacts/spec-fiks-kjop-bekreftelse.md`
  summary: No e2e buys anything through the confirm sheet: test-v1 has no `options/` and no moped item, so no seeded CI player sees a paid row.
  evidence: Adding them to test-v1 changes the seeded views (seed and fixture dump). Joins the Epic 8 retro's R6/H8 (no browser test buys, sells or borrows).

## Deferred from: spec-gh-418-393-familiepenger-og-om-tallene.md (2026-12-13)

- source_spec: `.docs/implementation-artifacts/spec-gh-418-393-familiepenger-og-om-tallene.md`
  summary: After the playtest, let «Hvorfor?» and «Tidligere valg» read what was booked when the previous month ended (planned activities, and everything else the month step books), which never shows today because `continue` books it and `ledger.open_month` empties the entries in the same action (#393, option (b)); then remove the month-end note «Når en ny måned starter» from «Om tallene» (`frontend/src/features/explain/AboutNumbers.tsx`).
  evidence: The group decided on 2026-12-13 to accept the limit for the playtest and document it on «Om tallene» (#393, option (a)). Keeping the previous month's entries touches the ledger section's shape (a state-schema step), `explain` and the bank's rows, which is too large before the content freeze. Spec 9.2 deferred the same limit (its `deferred` frontmatter, `ledger.py` `open_month`).
- source_spec: `.docs/implementation-artifacts/spec-gh-549-kjop-laast-grunn.md`
  summary: The owned moped's «Selg», the car's «Lån bilen» and the gift moped's «Ta imot» are locked in the setup and on a finished life with no reason (UX-DR11), as open options' «Kjøp» was before #549.
  evidence: `OwnedMopedView.sell_reason` covers only the gift's first month, `CarView.locked_reason` only month 60, and `GiftMopedOffer.tsx` describes its button only offline.
- source_spec: `.docs/implementation-artifacts/spec-gh-549-kjop-laast-grunn.md`
  summary: In the thread, an answer still trying («Prøver fortsatt …») has no «Prøv igjen» on screen (`JobOffer`, `GiftMopedOffer`, and `OptionCard`'s no-sheet take).
  evidence: `PhoneStatus.tsx` renders no `ChromeLine` with `retryNow`, and the offline bar hides its retry while an action is pending.

## Deferred from: spec-fiks-h3-sluttips-engangsbelop.md (2026-12-14)

- source_spec: `.docs/implementation-artifacts/spec-fiks-h3-sluttips-engangsbelop.md`
  summary: Only one-off pay under `wages_and_hours` is guarded; a new event with a sale or a big one-off purchase and no `ending_text` gets the mechanism's general tip («Små kjøp hver uke …», «Litt mindre forbruk hver måned …») again with no failure.
  evidence: H3 review. A guard needs a rule for what counts as big or a sale (an amount threshold, or a field), which is a content decision; until then the authoring rule is to write `ending_text` on such options.

- source_spec: `.docs/implementation-artifacts/spec-fiks-tekstgjennomgang.md`
  summary: Engine-owned lock reasons («Livet er ferdig, så du kan ikke …» in credit/engine/view.py, credit/engine/plan_view.py, work/engine/plan_view.py, phone/engine/options.py, belongings/engine/moped_view.py, money/engine/view.py, work/engine/view.py; «Dette livet er ferdig.» in shared/api/errors.py) and T-165/T-738 still say the life is over, beside the text review's «Spillet er avsluttet».
  evidence: Review 1 of the text review (2026-12-14), blind hunter; the strings are in the files named, outside the 20 commented texts. Review 2 added money/view.py, work/view.py and errors.py.
  resolved: 2026-12-14 on `fiks/spillet-er-avsluttet-569` (#569): every lock reason says «Spillet er avsluttet, så du kan ikke …», `game_ended` says «Spillet er avsluttet.», and T-165/T-738 say «spillet».

## Deferred from: sprint-change-proposal-2026-12-14.md (#568)

- source_spec: `.docs/implementation-artifacts/spec-10-3-del-1-frys-sjekker.md`
  summary: Count a crisis month's event in the seeded runs (`seeded_runs._record_month` reads only `selection.event`), so the non-waivable `months_without_event` gate stops counting crisis months as months without an event (14 on v1).
  evidence: Needed only to make the v1 freeze go green (Story 10.3 part 2). The freeze is cut because no playtest is run before the delivery (#568), so the gate keeps warning on the unfrozen v1.
  resolved: 2026-12-15, review of #578: it was already fixed on 2026-12-12 (#488, PR #503), before #568 moved it here; see the 10.3 part 1 entry above.

## Deferred from: the issue clean-up before the delivery (2026-12-15)

Moved here from GitHub issues that are closed because V1 doesn't include them.

- source_spec: `.docs/implementation-artifacts/spec-4-6-start-a-new-life.md`
  summary: The life-goal screen after «Spill på nytt» has no way back to the ending, except reloading the page (#383 point 1).
  evidence: `playAgain` in `frontend/src/shared/api/store.ts` is only set, and a new `playthrough_id` clears it. The finished life isn't replaced until the new one starts, so nothing is lost. Points 2 to 4 are done (`ending.spec.ts`, `StatusPill`, `test_disclosures.py`).
- source_spec: `.docs/implementation-artifacts/spec-7-4-ask-my-family-for-help.md`
  summary: Messages can't ask family for help, the family option doesn't say how much is asked for or over how many months, and «Hun har allerede lånt deg …» isn't built (#419 points 1 to 3).
  evidence: The content check refuses `family_help` outside a regular event's options, and open options refuse it too, so the first point is a missing feature and not a crash. The other two need a text ID and a UX choice. Point 4 (D7) is done in #522.
- source_spec: `.docs/implementation-artifacts/spec-7-6-get-a-card-warning.md`
  summary: The card warning isn't an event in the library (the addendum's schema, content check, LK20 code), has no result screen after the answer, no line under «Ikke gjør noe nå» and no alt text of its own (#413).
  evidence: Spec 7.6's `deferred` list and triage rows 8, 15 and 18. The warning works with `credit` texts and view fields. When the result screen is built, `card_warning` needs a label in `explain/engine/view.py` (`option_name`), or «Hvorfor?» shows an id that isn't in the library. The browser tests (#531) and the minimum amount's label (#571) are done.
