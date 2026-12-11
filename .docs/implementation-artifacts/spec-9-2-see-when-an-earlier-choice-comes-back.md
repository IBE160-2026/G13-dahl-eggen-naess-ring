---
title: 'Story 9.2: See when an earlier choice comes back'
type: 'feature'
created: '2026-12-11'
status: 'done'
route: 'dispatch'
baseline_commit: 'd1b5e42a07f3544339a6704265e071361d0b0971'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-9-context.md'
warnings: ['oversized']
deferred:
  - summary: >-
      Effects booked at month end (activities, later shifts) never reach the bank, so they can never carry a «Tidligere valg» note.
    evidence: |-
      ledger.open_month empties the entries when the next month opens (#393); the same limit applies to «Hvorfor?». Pre-existing, not caused by Story 9.2.
    location: >-
      backend/app/shared/engine/ledger.py:405
    severity: low
---

<intent-contract>

## Intent

**Problem:** The engine stores cause links (FR-36), and «Hvorfor?» (9.1) names the choice behind an effect, but nothing marks an effect that comes from a choice made in an earlier month. A boomerang follow-up (5.5) arrives with no sign of the choice that brought it back (FR-37: «A boomerang follow-up arrives without a badge»).

**Approach:** The `explain` view part adds a «Tidligere valg» note wherever an effect traces back to an earlier choice. The note goes on a result, on the event gate on Hjem for an arriving follow-up, and on a bank row. The engine writes the note as one sentence naming the month and the choice. A shared `PastChoiceNote` in `frontend/src/shared/ui/` shows it as a paper card with a round cobalt history icon and the cobalt label (UX-DR15). Cites FR-36, FR-37, FR-46, NFR-4, AD-9, AD-13, AD-18, AD-21 and UX-DR15.

Decisions (2026-12-11, made by the unattended loop; see Design Notes):
- **Which choice is "earlier":** a choice record whose month is before the open month. A choice made this month is also traced back when it answers an arrived boomerang follow-up. Then the earlier choice is the opener's record: the `follow_ups` item that arrived this month names the opener event and the month it was opened in.
- **Where:** on the result (surface 13), between the chips and «Hvorfor?» as in the mockup. On the event gate (surface 12, on `/hjem`) when the month's event is an arrived follow-up. On every bank row (surface 17) whose cause is `choice:<seq>` and which traces back to an earlier choice. The hub (surface 08) gets no note: its chips add up many entries, so no single effect there has a cause link of its own.
- **Interest shares** don't count. An interest entry's own cause is `system:savings_interest`, and «Hvorfor?» already names the choices behind its shares. A note on the interest row would show almost every month.
- **Text:** kind `explain`. `earlier.label` = «Tidligere valg» and `earlier` = «Du valgte «{option}» i {month}.», with T-640 and T-641 (range T-640–T-649 reserved on #294) in `v1` and `test-v1`. Both are drafts for the group. One generic sentence covers every kind of choice record, so no per-option text is needed. `{month}` uses `format_month` and carries the year when the choice was in an earlier calendar year, as in 9.1.

## Boundaries & Constraints

**Always:**
- The note is built only from stored data: the choice records, the ledger entry's cause and the `follow_ups` items (AD-9). It names only a record that exists, so the F10 rule holds by construction.
- Every text comes from the view (AD-13). The label and the sentence are separate fields. The frontend only looks them up (NFR-4).
- The icon is decorative (`aria-hidden`). A screen reader reads «Tidligere valg», a visually hidden «: » and then the sentence. The note has no `aria-live`, and nothing calls `announce()`.
- `explain` imports only itself and `app.shared`.

**Never:**
- No new endpoint, no state field and no migration.
- No note for a `system:` cause, for a choice made this month that isn't a follow-up's answer, or for an interest share.
- Don't touch credit, `ledger.py` or `work/` (Pakke A).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Monthly cost from an earlier choice | E-002 «Skaffe deg et eget abonnement» chosen in March, cost charged in May | The bank row has the note «Du valgte «Skaffe deg et eget abonnement» i mars.» | N/A |
| Same-month choice | A gift or event result in the month it was made | No note on the result or its bank row | N/A |
| System cause | Wage, spending, interest or transfer row | No note | N/A |
| Follow-up arrives | E-007 is the month's event, opened by E-006 «Låne Jonas pengene» in May | The event gate shows the note naming the E-006 choice and its month | N/A |
| Follow-up answered | The E-007 result and its +750 row | Both show the E-006 note | N/A |
| Earlier year | The choice was in an earlier calendar year | `{month}` reads «mars 2026» | N/A |
| Opener record missing | The `follow_ups` item names an opener with no matching record | No note | No error: the note is left out |
| No playthrough | `state` is None | The part is null (unchanged) | N/A |

</intent-contract>

## Code Map

- `backend/app/features/explain/engine/view.py` -- `ExplainResult`/`ExplainEntry`/`ExplainPart` get the new fields. `_Texts.choice` already renders an option's name for each record kind: split out `option_name(record)` and reuse it for the note. `build_explain` builds the records map and the open month (`book.month`). Only `vctx.pending == "event"` shows the event gate.
- `backend/app/shared/engine/follow_ups.py` -- `FollowUpsSection.items` holds `ScheduledFollowUp{id, opener, opened, status, month}`. An arrived item has `status == "arrived"` and `month` = the month it arrived in. Read-only.
- `backend/app/shared/engine/choices.py` -- `ChoiceRecord{seq, month, event_id, kind}`. `event_records(state)` returns the event-kind records. Read-only.
- `backend/app/shared/engine/ledger.py` -- `CHOICE`/`SYSTEM`, `entry_id`, `open_month` (L405: entries cleared each month, #393). Read-only (Pakke A owns it).
- `backend/app/shared/engine/content_model.py` -- `EXPLAIN_TEXT_KEYS` (~L1657) and `TEXT_KEY_PLACEHOLDERS` (~L1953): add `earlier.label` (no placeholders) and `earlier` (`month`, `option`).
- `backend/app/shared/tests/engine_fixtures.py` -- `EXPLAIN_TEXTS` (L424): add the two fixture texts.
- `content/library/{v1,test-v1}/texts/T-640.yaml, T-641.yaml` -- new, shaped like `T-160.yaml`.
- `backend/app/features/explain/tests/test_explain.py` -- stub-kernel matrix. `_choice` records in the ledger's month. `_started()`. Set `FollowUpsSection` with `with_section`.
- `backend/tests/test_explain.py` -- real-kernel tests: `_past_gift`, `_view`, `_ids_match`.
- `frontend/src/features/explain/why.ts` -- add the lookups `earlierForResult`, `earlierForEntry` and `earlierForEvent`.
- `frontend/src/shared/ui/NoteCards/` -- the sibling card (6.2): the conventions to follow, not to reuse (that one is a list with an × icon on white).
- `frontend/src/shared/ui/Icon/Icon.tsx` L90 -- the `past` icon is already there (mockup `i-past`).
- `frontend/src/shared/ui/ResultView/ResultView.tsx` -- new `earlier` prop, between the chips and `<Why>`.
- `frontend/src/features/life/EventScreen.tsx` -- new `earlier` prop under `event.text`. `features/life` can't import `features/explain`, so `HjemStatus.tsx` (L270-278) passes it in.
- `frontend/src/shared/ui/TransactionRow/TransactionRow.tsx` -- new `earlier` prop under the line, before the compact Why. `app/(start)/penger/Bank.tsx` L485 passes it in.
- Mockup `.docs/planning-artifacts/ux-designs/ux-IBE160-G13-2026-11-11/mockups/index.html` L261-263 (`.note`) and L865: paper background, a 32px round cobalt icon with a white glyph, a cobalt 13px/800 label and a 14px/600 sentence.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/shared/engine/content_model.py`, `engine_fixtures.py`, `content/library/{v1,test-v1}/texts/T-640.yaml`, `T-641.yaml` -- add explain keys `earlier.label` and `earlier`, both drafts -- the note's texts.
- [x] `backend/app/features/explain/engine/view.py` -- add `ExplainNote{label, text}`, `ExplainResult.earlier` and `ExplainEntry.earlier` (`ExplainNote | None`), and `ExplainPart.event: ExplainEvent{event_id, earlier} | None`. Add the helper `earlier_record(record)` (the record itself if its month is earlier, else the opener's record for an arrived follow-up, else None). Update the module docstring.
- [x] `backend/app/features/explain/tests/test_explain.py` -- test every row of the matrix, and that every note's named record exists (F10).
- [x] `backend/tests/test_explain.py` -- on the real kernel, a monthly cost charged the month after its choice shows the note on that row, and the bank's ids still match.
- [x] Regenerate `openapi.json`, `frontend/src/shared/api/schema.d.ts` and the `ci-*.json` view fixtures (`app.cli dump-view-fixtures`, on a scratch database).
- [x] `frontend/src/shared/ui/PastChoiceNote/` (new: tsx, module.css, test) -- the paper card, with a `compact` form for the bank row.
- [x] `frontend/src/features/explain/why.ts` (+ test) -- the three lookups, with no arithmetic.
- [x] `ResultView.tsx`, `EventScreen.tsx`, `HjemStatus.tsx`, `TransactionRow.tsx`, `Bank.tsx` (+ their tests) -- wire in the note.
- [x] Docs -- an As built note in `epics.md`, the Past-choice note row in `EXPERIENCE.md`, the component entry in `DESIGN.md`, the kind explain keys in the PRD addendum's text-schema row, and `sprint-status.yaml` 9-2 → `review`.

**Acceptance Criteria:**
- Given a result, an event gate or a bank row whose effect traces back to an earlier choice, when it shows, then a «Tidligere valg» note shows the history icon, the label and one sentence naming the month and the choice, and a screen reader reads «Tidligere valg: <sentence>».
- Given any effect with no cause link to an earlier choice, when it shows, then no note renders.
- Given 320 px, when a note shows on a result or a bank row, then the sentence wraps and nothing scrolls horizontally.

## Spec Change Log

## Review Triage Log

### 2026-12-11 — Review pass
Layers: blind-hunter (BH, 12 findings), edge-case-hunter (EC, 0), verification-gap (VG, 0 gaps), intent-alignment (IA, 8 divergences counted as findings). No earlier triage log for this story.
- verdicts: 20 findings — high 0, medium 0, low 11, false 9, maybe-false 0
- findings:
  - `false` `reject` BH: the `ci-*.json` view fixtures weren't regenerated — The fixtures were regenerated (9 files changed in the tree, `tests/test_seed.py` passes). They were left out of the review diff on purpose as generated files.
  - `false` `reject` BH: the spec file is missing, and sprint-status should say `done` — The spec was left out of the diff on purpose (it goes to EC as claims) and is committed with the code. The dispatch rule for Pakke B caps sprint-status at `review`, and a later logg PR sets `done`.
  - `low` `reject` BH: a recurring cost's row shows the note every month — Real, but intended. The PRD (FR-36) says a subscription's monthly fee links to its original choice, and the AC marks every effect with such a link. Activities don't repeat: they are booked in the closing month, and `open_month` empties the entries (VG and EC confirmed this).
  - `low` `reject` BH: `PastChoiceNote` duplicates `NoteCards` — The two have different shapes and roles: a list of white cards with an × versus one paper note with a cobalt icon. Merging them would add variant branches to both for no user-facing gain. 9.3 can decide whether a shared base pays off.
  - `low` `reject` BH: hard-coded font sizes — This is the house pattern (36 such declarations in `src/`, Why.module.css among them), and the values match the mockup's `.note`. No user-facing harm.
  - `low` `patch` BH: the compact form shows no visible separator between label and sentence — Made the «: » visible in the compact form only, so it reads «Tidligere valg: Du valgte …».
  - `low` `patch` BH: `epic-9-context.md` contradicts the as-built placement — Added the as-built placement to its UX bullet.
  - `low` `reject` BH: no real-kernel test of the follow-up path — VG found that `backend/tests/test_kernel.py:555-556` already runs the real kernel until E-007 arrives and checks the stored `opener`, `opened`, `status` and `month` that the slice reads. The stub tests use the same shape.
  - `false` `reject` BH: a dangling cause crashes the view — F10 (`cause_link_errors`, run after every effect) guarantees every `choice:` cause and every result's choice has a record. Story 9.1 rejected the same finding (row 2). Only the opener lookup, which isn't covered by F10, degrades to None, and it does.
  - `low` `patch` BH: `set(notes.values()) == {None}` is brittle — Replaced it with `all(note is None …)`.
  - `false` `reject` BH: T-640/T-641 skip ids without explanation — The range T-640–T-649 is reserved for 9.2 on #294, as the spec's Decisions say, and no branch uses it (checked on every remote branch).
  - `low` `reject` BH: the epics.md As built note is one long paragraph — Cosmetic. It follows the 9.1 note's form.
  - `low` `reject` IA: the hub (surface 08) gets no note — This is a recorded decision (Intent Decisions, Design Notes, epics As built, EXPERIENCE). No hub element shows a single effect with a cause link. The dispatch says to decide and not stop. It is flagged for the human in the PR.
  - `low` `reject` IA: one generic sentence instead of the AC's hand-written example — Recorded decision. The AC asks for "one sentence naming the month and the choice", which the template does. Per-option wording would need new content fields. The texts are drafts for the group.
  - `false` `reject` IA: results get a note only through the follow-up path — A result is always the effect of this month's choice. The follow-up's answer is the only result that traces back.
  - `false` `reject` IA: wellbeing effects from earlier choices get no note — No surface shows a per-effect wellbeing change with an earlier cause. Result chips are this month's choice, and the tile is a total.
  - `low` `defer` IA: effects booked at month end never reach the bank, so they can't carry a note — Pre-existing (#393, `open_month` empties entries). The same limit applies to «Hvorfor?». Not caused by this story.
  - `false` `reject` IA: F10 is not tested across a seeded playthrough — It holds by construction (a note is built only from an existing record). `test_every_note_names_a_record_that_exists` and the real-kernel test check it, and no seed reaches a traced effect (#386).
  - `false` `reject` IA: nothing is committed or pushed, and the patch excludes the spec and fixtures — The commit happens at Finalize, and the exclusions are deliberate (see above).
  - `false` `reject` IA: tests are synthetic, with no e2e — VG found no verification gap: every regression it tried fails a test, and the data path from view to DOM is covered. The no-e2e choice is recorded in Design Notes.

## Design Notes

- **Why the follow-up counts.** The AC says «an effect with a cause link to an earlier choice». The PRD's glossary and FR-37's cut note say the boomerang follow-up is what gets the badge. Its effects link to this month's answer, so the link to the opener is the stored `follow_ups` item (opener id and month opened), which is read and never re-derived. Treating that item as the link is the only reading that satisfies FR-37.
- **«Hjem»** in the story's extension points means the event gate on `/hjem`, where a follow-up arrives. The result also shows on `/hjem`. The hub itself has no single-cause effect to mark. If the group later wants a hub line, it can reuse `PastChoiceNote`.
- **Generic sentence.** «Du valgte «{option}» i {month}.» stands in for the UX example «Du sa ja til ekstravakter i september.». A hand-written sentence per option would need new content fields on every opener. The example's wording comes back if the group writes such texts later.
- **Compact form on the bank row.** The mockup has the note only on the result and the plan. On a bank row the note is a small inline line: a 20px cobalt icon, then the cobalt label and the sentence at 13px, with no card. A paper card inside the white bank card would be too heavy for a list. This is our own design call, like 9.1's compact Why.
- **No e2e.** The loop doesn't run e2e locally, and a follow-up needs many months or a hand-placed state. Unit tests cover the rendering and the screen-reader text, and the existing e2e files are untouched.
- **IDs used:** T-640 (`earlier.label`) and T-641 (`earlier`). No M, E, U or A ids.

## Verification

**Working rules:** work only in this worktree (`/Users/saranaess/Documents/IBE160/G13-dahl-eggen-naess-ring/.claude/worktrees/story-9.2`), with absolute paths, and don't commit. Before any frontend UI work, load the `impeccable` skill and follow `DESIGN.md`/`EXPERIENCE.md`. Run only the fast, affected tests below, never the whole backend suite, and never e2e. Dump the view fixtures from a scratch database, `lifemode_b2_fixtures`, so the other databases are untouched. Don't change `figures.yaml`.

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports` -- clean
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode_b2 uv run pytest app/features/explain tests/test_explain.py tests/test_content_check.py tests/test_content_loader.py tests/test_seed.py app/shared/tests/test_content_model.py -n auto --dist load` -- pass
- `cd frontend && npm run typecheck && npm run tokens:check && npm run api:check && npm test` -- pass

## Auto Run Result

Status: done (2026-12-11). `sprint-status.yaml` 9-2 is `review`: under the Pakke B dispatch rule, a later logg PR sets `done`.

**Summary:** the `explain` view part now carries a «Tidligere valg» note, built from stored data only, on:
- every result, bank entry and event gate whose effect traces back to an earlier choice: a choice record from an earlier month;
- the answer to a boomerang follow-up that arrived this month, which traces to the opener's record named by the stored `follow_ups` item.

A shared `PastChoiceNote` shows it in two forms: a paper card on the result and the event gate, and a compact inline line on bank rows. The hub gets none.

**Files changed:**
- `backend/app/features/explain/engine/view.py`: `ExplainNote` and `ExplainEvent`, the `earlier` fields, `option_name`, `earlier_record`, `opener`, `note` and `cause_note`.
- `backend/app/shared/engine/content_model.py`: the explain keys `earlier.label` and `earlier`.
- `backend/app/shared/tests/engine_fixtures.py`: fixture texts for the two keys.
- `content/library/{v1,test-v1}/texts/T-640.yaml`, `T-641.yaml`: the label and the sentence, both drafts.
- `backend/app/features/explain/tests/test_explain.py`: the matrix, 11 new tests.
- `backend/tests/test_explain.py`: a real-kernel test (a monthly cost charged the next month).
- `openapi.json`, `frontend/src/shared/api/schema.d.ts`, `frontend/src/shared/test/fixtures/views/ci-*.json`: regenerated.
- `frontend/src/shared/ui/PastChoiceNote/`: new component, CSS and test.
- `frontend/src/features/explain/why.ts` (+ test): `earlierForResult`, `earlierForEntry` and `earlierForEvent`.
- `ResultView`, `EventScreen`, `TransactionRow`, `HjemStatus`, `Bank` (+ tests): the note wired in.
- Docs: `epics.md` As built, `EXPERIENCE.md`, `DESIGN.md`, the PRD addendum text-schema row, `epic-9-context.md` (recompiled, then given the as-built placement), and `sprint-status.yaml`.

**Review:** 20 findings.
- 3 low findings patched: the brittle assertion, the visible «: » in the compact form, and the epic context's placement line.
- 1 low finding deferred: month-end bookings, #393.
- 16 rejected: 9 false and 7 low, each with its reason in the triage log.

Follow-up review recommended: false. Patched: high 0, medium 0, low 3.

**Verification:**
- Backend: ruff, ruff format and lint-imports are clean. pytest passed 461 tests on `lifemode_b2` (explain, content check and loader, seed fixtures, content model, openapi).
- Frontend: typecheck, `tokens:check`, `api:check`, lint, prettier and stylelint are clean. Vitest passed 833 tests.
- The implementer checked 320 px and 768 px in a scratch Playwright page: no horizontal scroll.
- e2e was not run (CI runs it).

**Residual risks:**
- No seed reaches a follow-up or a cost charged after its choice, so the note hasn't been seen in the running app.
- The compact bank-row form and the generic sentence are our own calls, and the texts are drafts.
- The hub-has-no-note decision should be confirmed by the group in the PR.

