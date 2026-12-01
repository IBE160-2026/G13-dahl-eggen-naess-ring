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
