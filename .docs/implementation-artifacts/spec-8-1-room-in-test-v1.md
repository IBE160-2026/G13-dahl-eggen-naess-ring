---
title: 'Story 8.1: the room in library test-v1, so the room tests use dumped views'
type: 'chore'
created: '2026-12-08'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/spec-8-1-see-my-belongings-in-the-room.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The CI seed users play `library/test-v1`, which has no room layers, so their dumped views carry an empty `room`. Story 8.1's room tests in Vitest therefore use a hand-written `DEFAULT_ROOM` and `withRoom(view)` in `frontend/src/shared/test/fixtures/envelopes.ts`. Those can go stale without any test failing, which is what Story 2.9's dumped fixtures exist to prevent (FR-34; AD-7, AD-20; Sara's review of PR #283, point 3).

**Approach:** Copy library v1's room into `library/test-v1`: `room/R-001`–`R-008`, `room_layers` and the content flags `phone_cracked` and `phone_used` in `lists.yaml`. Then run the seed again and regenerate the view fixtures. Finally, remove `DEFAULT_ROOM` and `withRoom` so the room tests read the room, its alt and «Rommet er som før.» from the dumped views. The fixtures are regenerated against a throwaway database, not the developer's local one, so no local life is deleted. Story 8.1's spec gets a Spec Change Log line that reverses its «hand-written `DEFAULT_ROOM`» note.

</frozen-after-approval>

## Implementation Notes

- **Content.** `library/test-v1/room/R-001`–`R-008` are byte copies of v1's, and `test-v1/lists.yaml` now equals v1's (the two phone flags, `room_layers`, and the header no longer saying that later stories add room layers). The content check passes (8 size warnings that were already there, all for test-v1's events).
- **Fixtures.** `schema upgrade`, `seed` and `dump-view-fixtures` were run against a throwaway database (`lifemode_dump81`, `APP_ENV=ci`) instead of the README's `clear-game-data` on the local database, so no local life was deleted. Only the `room` key changed in the nine `ci-*.json`: every view has moped `none`, licence `none` and phone `whole`, and `ci-resultat`/`ci-hendelse-valgt` have «Rommet er som før.» in `room.results`. The seed's draws did not move, since room states aren't events.
- **Vitest.** `envelopes.ts` drops `DEFAULT_ROOM`, `roomSame` and `withRoom` and exports `ROOM` (`HUB_VIEW.room`), with `ROOM_ALT` and `ROOM_SAME` read from it. `HjemStatus.test.tsx`, `ResultView.test.tsx` and `Scene.test.tsx` use the dumped views and `ROOM` directly.
- **Story 8.1's spec.** Its Spec Change Log gets a line that reverses the third merge's «hand-written `DEFAULT_ROOM`» note.
- **Verified:** backend `pytest` 1298 passed (including `test_seed.py`'s fresh-dump check), ruff, format and lint-imports clean; frontend Vitest 438 passed, and lint, typecheck and prettier are clean.
- **Epic 8 context.** `epic-8-context.md` was compiled again by Build's step 1, since the planning files were newer than it. It is the workflow's cache, not a source.
- **Review fixes.** The room test in `HjemStatus.test.tsx` builds its «owned» and «cracked» rooms from the dumped rooms and swaps one layer and its sentence. It had two layers and a short alt that the engine never builds. `ResultView.test.tsx` and `HjemStatus.test.tsx` check that the dumped alt holds the sentence they replace, so a changed text fails instead of making the replace do nothing. `test-v1/manifest.yaml` says when the room was copied in and who keeps it in step.

## Review Triage Log

Blind Hunter, 2026-12-08 (one-shot review of the uncommitted change).

- **The room test's «cracked» room has two layers and a short alt** — low, patched. It was there before this change, and the fix is a one-layer swap from the dumped room.
- **The «owned» alt names only the moped** — low, patched together with the finding above.
- **The «can't go stale» claim is too strong** — low, patched. Story 8.1's Change Log line now says only the default room is pinned, and the other states are swapped in by hand until a CI user reaches them (8.2-8.6).
- **`.replace("Mobilen er hel.", …)` can do nothing without failing** — low, patched with a `toContain` check before each replace.
- **Nothing keeps test-v1's room in step with v1's** — low, patched with a manifest comment. test-v1 is a fixed snapshot on purpose (AD-20), so an engine story updates it.
- **`epic-8-context.md` is rewritten with no record** — low, patched with an Implementation Notes line: it is Build's cache, compiled again because the planning files were newer.
- **`Scene.test.tsx` has a hand-written alt that doesn't match R-002** — false. `Scene` renders whatever alt it is given and has no content rule. That test is about joining the two alts.
- **`ROOM_SAME` is checked against itself, and no frontend test pins «Rommet er som før.»** — false. `e2e/gift.spec.ts:85` and `e2e/event.spec.ts:122` pin the text, and the backend room tests pin the key.
- **`HUB_VIEW.room!` and `results[0]` have no guard** — false as a defect. A stale dump fails loudly at import, and `test_seed.py` names the stale fixtures first.
- **The README still describes `clear-game-data` on the local database** — false. That procedure is valid and says it deletes every life. The throwaway database was only this run's choice.
- **The «a new life's room» Scene test gets January's room** — low, rejected. `Scene` reads only `layers` and `alt`, and those are a new life's states.
- **The spec is `in-progress` and lacks a triage log and the 2.9 context** — false. Build's last step sets the status and writes this log, and the seed procedure is in the README.

Review of the whole PR #283, 2026-12-08: `bmad-review` with the adversarial, edge-case and verification-gap lenses, on `origin/main...HEAD` without the generated files.

- **No test sees a layer drawn in a browser, or the used phone turn grey** (verification-gap and adversarial) — medium, patched. The new `e2e/room.spec.ts` keeps the server's view and swaps only the room's layers on the way to the page. It checks that moped, helmet, card and crack are visible, then that a used phone is grey (`rgb(92, 98, 112)`, shade `rgb(62, 67, 78)`) with no crack. It covers Sara's manual checks 2 and 3, and passes in Chromium, WebKit and Firefox against the local stack.
- **`toBeHidden()` in `gift.spec.ts` passes when no group matches** — low, patched with `toHaveCount(1)` first.
- **The «owned» room in `HjemStatus.test.tsx` swaps the moped by position** — low, patched to swap by layer name.
- **`ResultView.test.tsx`'s cracked room has hand-written layers** — low, patched to swap the phone in `ROOM.layers`.
- **The gift test lost `SETUP_ENVELOPE`'s `result` field** — low, patched. It uses `SETUP_ENVELOPE` again, which now carries the dumped room.
- **`outcome.room_same` sits in the kernel's required keys, but only `belongings` reads it** — low, patched with a comment naming the reader.
- **The `epics.md` 8.6 note leaves out the schema cost of comparing states** — low, patched: comparing needs each result's state from before the choice, a state-schema bump with an upgrade step (AD-5).
- **A defaulted `Lists` field moves every library's fingerprint** — maybe-false (medium if true), deferred. See `deferred-work.md`.
- **The picture-key map lives in `shared/ui/Scene`, not in a `belongings` frontend slice** — low, deferred because the fix edits the spine. See `deferred-work.md`.
- **Sprint status and both specs say `done` while the PR is open** — false. Retro item A3 says the sprint-status change goes in the story PR.
- **`sceneAlt` adds a stray full stop after «….»» or trailing space** — low, rejected. The scene alts come from texts like «Speilbildet smiler: {marker}», and none ends that way.
- **A `room` file instead of a folder goes unreported** — low, rejected: it happens only with broken content, and the loader reads `room/` only when it is a folder.
- **An unknown flag in a room state gives extra layer errors** — low, rejected: every message is correct, and it happens only with broken content.
- **`ResultView` falls back to the room's alt when a result has no room entry** — low, rejected. `build_room` makes one entry per kernel result, and `backend/tests/test_room.py` checks that the ids match.
- **The 8.1 spec has an empty `## Review Triage Log` heading** — rejected: the fix edits the reviewed spec, and its findings are under Review Findings.
- **Three type names (`Room`, `RoomPart`, `SceneRoom`) for the room** — low, rejected. `SceneRoom` is the subset `Scene` reads, and TypeScript fails when the generated type drops a field it uses.

