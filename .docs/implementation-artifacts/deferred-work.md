# Deferred work

- source_spec: `.docs/implementation-artifacts/spec-1-1-run-the-app-from-the-readme-with-one-command.md`
  summary: Widen AD-1's engine-pure import contract (e.g. `uuid`, `asyncpg`, `starlette`, `alembic`, `subprocess`, `socket`) in the spine and in `backend/pyproject.toml`, with plantings in `tests/test_boundaries.py`.
  evidence: The contract mirrors the spine's list exactly, so an engine module can import `starlette` or `asyncpg` directly or draw randomness via `uuid4()`; changing it is a spine decision, not a Story 1.1 defect.
- source_spec: `.docs/implementation-artifacts/spec-1-2-open-the-first-screen-on-any-device.md`
  summary: Set Story 1.1 to `done` in `sprint-status.yaml`; it still shows `review` although PR #170 is merged.
  evidence: Review finding B11 (2026-12-01); `sprint-status.yaml` line 39 reads `1-1-run-the-app-from-the-readme-with-one-command: review`, and `git log` shows the merge of PR #170.
