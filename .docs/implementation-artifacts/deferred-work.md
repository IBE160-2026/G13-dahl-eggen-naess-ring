# Deferred work

- source_spec: `.docs/implementation-artifacts/spec-1-1-run-the-app-from-the-readme-with-one-command.md`
  summary: Widen AD-1's engine-pure import contract (e.g. `uuid`, `asyncpg`, `starlette`, `alembic`, `subprocess`, `socket`) in the spine and in `backend/pyproject.toml`, with plantings in `tests/test_boundaries.py`.
  evidence: The contract mirrors the spine's list exactly, so an engine module can import `starlette` or `asyncpg` directly or draw randomness via `uuid4()`; changing it is a spine decision, not a Story 1.1 defect.
- source_spec: `.docs/implementation-artifacts/spec-1-3-create-a-user.md`
  summary: Build the daily cleanup job from spine AD-14/Jobs that deletes `auth_attempts` rows older than 24 hours (with expired sessions and reset links), so the table stops growing and the privacy text's "en kort stund" holds.
  evidence: Story 1.3 counts every sign-up request, refused ones included, in `auth_attempts`, and nothing deletes the rows yet; no story in Epic 1 names the job explicitly.

## Deferred from: code review of spec-1-2-open-the-first-screen-on-any-device.md (2026-12-01)

- The focus halo over `LockedButton` and `Button variant="cta"` box-shadows (review row B2, `!important` in `global.css`) has no browser test; add the Playwright focus-ring check in the first story that puts either on a page, beside the sheet focus check (#171).
- No story owns adding the mirror-selfie scene and its stickers to surface 01 (spec 1.2 Decision says "Epic 8"; epics.md maps the scene, UX-DR7, to 2.3 and 8.1); name it in the story that builds the shared scene primitive (2.3).
