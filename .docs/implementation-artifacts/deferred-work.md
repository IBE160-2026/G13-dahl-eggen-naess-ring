# Deferred work

- source_spec: `.docs/implementation-artifacts/spec-1-1-run-the-app-from-the-readme-with-one-command.md`
  summary: Widen AD-1's engine-pure import contract (e.g. `uuid`, `asyncpg`, `starlette`, `alembic`, `subprocess`, `socket`) in the spine and in `backend/pyproject.toml`, with plantings in `tests/test_boundaries.py`.
  evidence: The contract mirrors the spine's list exactly, so an engine module can import `starlette` or `asyncpg` directly or draw randomness via `uuid4()`; changing it is a spine decision, not a Story 1.1 defect.
- source_spec: `.docs/implementation-artifacts/spec-2-1-write-game-figures-and-events-as-checked-yaml.md`
  summary: Test `python -m app.cli content fingerprint` on a failing tree, and print a fingerprint only for a version whose only error is the frozen mismatch, not for a partly loaded library.
  evidence: The CLI prints fingerprints even when other errors left items out, so a partial hash could be copied into a frozen manifest; matters first at the freeze (#126, Story 10.3).
- source_spec: `.docs/implementation-artifacts/spec-2-1-write-game-figures-and-events-as-checked-yaml.md`
  summary: Fail when a frozen library names an unfrozen config, or put the config's fingerprint into the library's.
  evidence: Library v1 could be frozen while config v1 still changes figures under pinned playthroughs (NFR-4); a freeze gate, so Story 10.3.
- source_spec: `.docs/implementation-artifacts/spec-2-1-write-game-figures-and-events-as-checked-yaml.md`
  summary: Support the manifest's `waived_gates` so a short library can be frozen with its size and variety gates reporting instead of failing (#126).
  evidence: `size_gates` fails every size gate once `frozen: true`; PRD §4.4 lets the freeze PR waive them.
- source_spec: `.docs/implementation-artifacts/spec-2-1-write-game-figures-and-events-as-checked-yaml.md`
  summary: Check that a boomerang follow-up's age range can be reached from its opener's age range plus the delay, and report dropped follow-ups.
  evidence: `_boomerang_errors` checks the pair and the flag only; E-006/E-007 were lined up by hand (Story 5.5 drops and reports unreachable follow-ups; 8.11 reports).
- source_spec: `.docs/implementation-artifacts/spec-2-1-write-game-figures-and-events-as-checked-yaml.md`
  summary: Report which LK20 aims the library covers in the content check (FR-17, FR-58 reports).
  evidence: `CheckReport.lines()` lists errors and size gates only; the reports belong with Story 8.11.
- source_spec: `.docs/implementation-artifacts/spec-1-3-create-a-user.md`
  summary: Build the daily cleanup job from spine AD-14/Jobs that deletes `auth_attempts` rows older than 24 hours (with expired sessions and reset links), so the table stops growing and the privacy text's "en kort stund" holds.
  evidence: Story 1.3 counts every sign-up request, refused ones included, in `auth_attempts`, and nothing deletes the rows yet; no story in Epic 1 names the job explicitly.

## Deferred from: code review of spec-1-2-open-the-first-screen-on-any-device.md (2026-12-01)

- The focus halo over `LockedButton` and `Button variant="cta"` box-shadows (review row B2, `!important` in `global.css`) has no browser test; add the Playwright focus-ring check in the first story that puts either on a page, beside the sheet focus check (#171).
- No story owns adding the mirror-selfie scene and its stickers to surface 01 (spec 1.2 Decision says "Epic 8"; epics.md maps the scene, UX-DR7, to 2.3 and 8.1); name it in the story that builds the shared scene primitive (2.3).

## Deferred from: code review of spec-1-3-create-a-user.md (2026-12-01)

- The privacy text (`frontend/src/features/account/privacy.ts`) describes «Slett bruker» in the menu (Story 1.7) and sign-up only for invited testers aged 18–20 (Story 1.8), neither of which exists after 1.3; add an AC to 1.7 and 1.8 to re-check the text, so a cut scope doesn't leave false statements live.
- The privacy text's «en kort stund» for network addresses stays false until the `auth_attempts` cleanup job above ships (already tracked; restated here so the 1.3 review trail points to it).
- Privacy item 2 (NFR-3 item 2) names no playtest data holder: `frontend/src/features/account/privacy.ts` says only «teamet bak LifeMode» / «en i teamet», with no name or email. Story 1.9 must fill in the name and email before the playtest environment opens to testers. Reason for deferring: the group hasn't chosen the data holder yet, and no real players reach the app before 1.9.

- source_spec: `.docs/implementation-artifacts/spec-1-4-log-in-stay-logged-in-and-log-out.md`
  summary: `login_failed` rows in `auth_attempts` for pairs that never log in successfully are never deleted, and the pause query's index `(kind, network_key, created_at)` lacks `address_key`; build the daily cleanup job (attempt rows older than 24 h) and, if login rows grow, add an index on `(kind, address_key, network_key, created_at)`.
  evidence: Story 1.4 review (E7, B2): the spine's cleanup job is not built yet, so rows grow without limit; with fewer than 10 failures for an address the pause query scans every `login_failed` row of the network. Harmless at playtest scale (tens of testers).
- source_spec: `.docs/implementation-artifacts/spec-2-2-choose-my-life-goal-and-start-a-life.md`
  summary: The content check doesn't enforce the PRD addendum's "no typed-in amounts" rule for game texts (events, and since Story 2.2 the `start` texts).
  evidence: `backend/app/shared/content/check.py` `_text_errors` checks placeholders, years and month names only, so a meaning like «Spar 100 000 kr» passes. The gap dates from Story 2.1's event check (review of 2.2, BH8).

## Deferred from: code review of spec-2-2-choose-my-life-goal-and-start-a-life (2026-12-03)

- source_spec: `.docs/implementation-artifacts/spec-2-2-choose-my-life-goal-and-start-a-life.md`
  summary: (Fixed 2026-12-03, #202.) A checked option radio may be indistinguishable in forced-colors mode (Windows High Contrast).
  evidence: Unverified, medium if true. `frontend/src/shared/ui/OptionRadio/OptionRadio.module.css` sets `appearance: none` on `.input` and draws the checked state as a `radial-gradient` background plus a border-colour change; there is no `@media (forced-colors: active)` rule. Settle it by emulating forced colors (Chrome DevTools → Rendering) and checking that a picked goal is visible (review 2 of PR #196, BH). Resolution: confirmed with Chrome's forced-colors emulation (no dot, only the thicker border); `OptionRadio.module.css` now has a forced-colors rule that draws the dot and a card outline in `Highlight`, checked by the human in Chrome.
- source_spec: `.docs/implementation-artifacts/spec-2-2-choose-my-life-goal-and-start-a-life.md`
  summary: For Story 2.8: a game screen that remounts while a save is still pending should show «Lagrer …» / «Prøver fortsatt …», not its idle locked state.
  evidence: `pending` lives in the game store and survives navigation, but the picked option is the screen's local state. Leaving via «Meny» mid-save and coming back shows `LifeGoalScreen` with locked radios and the pick-first `LockedButton` until the answer arrives. Invisible with millisecond saves; with 2.8's retries it can last seconds (review 2 of PR #196, decision on «Meny» staying live).
