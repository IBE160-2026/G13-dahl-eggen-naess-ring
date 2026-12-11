---
title: 'Story 9.3: Read what the game simplifies'
type: 'feature'
created: '2026-12-11'
status: 'done'
route: 'dispatch'
baseline_commit: 'f7e1e848cdc36b59b18845432e28a70ca484120c'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.docs/implementation-artifacts/epic-9-context.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** The game simplifies real life in 26 places (D1-D26 in the brief's addendum), but it never says so. FR-40 (Extension, which A-23 and SM-2 rest on) wants a «Forenklet» note the first time a mechanism appears, a record of seen notes per account that survives a new life (FR-43), and an «Om tallene» page listing all 26.

**Approach:** The kernel gets the `seen_disclosures` table (migration 0007) and two disclosure endpoints: mark one as seen, and read all 26 for «Om tallene». The `explain` view part lists the disclosures whose mechanism is on screen now, each with its screen and a `seen` flag read from the table. A shared «Forenklet» note card and a 24px (i) beside the heading show them on six screens, and `/om-tallene` opens from the menu. Cites FR-40, FR-43, NFR-4, NFR-7, AD-2, AD-5, AD-10, AD-13, AD-17, AD-18, AD-21, UX-DR28, UX-DR33 and UX-DR39.

Decisions (2026-12-11, made by the unattended loop; reasons in Design Notes):
- **Ids and texts:** the API id is the D-number (`D1`-`D26`). The text is kind `disclosure` with key `d1`-`d26` (`TextKey` must be lower case), T-650-T-675 in `v1` and `test-v1`. The note's label «Forenklet» is key `label`, T-676. The brief's texts are copied without their leading «Forenklet: », since the card's label already says it. T-677-T-679 stay unused.
- **Groups and titles:** «Om tallene»'s six themes and each row's short title (mockup `TALL`) go in `lists.yaml` as `disclosure_groups`. They are display names like `senders` and `activity_kinds`, and 30 T-ids aren't enough for 26 titles and six group names too.
- **Triggers:** only mechanisms that exist today. Each one is a row in the `explain` slice's trigger table, and it reads only `app.shared`: facts, rows, the ledger, the wellbeing section and the unlock table. D4, D5, D7, D8, D9, D10, D11, D20 and D21 have no trigger yet, because the card, loans, payment plans, family loans and the moped are Epic 7 and 8. They are on «Om tallene», and the story that builds each mechanism adds its row.
- **One note at a time per screen:** the first unseen active disclosure in table order. The next one shows after «Skjønner».

## Boundaries & Constraints

**Always:**
- The seen record is keyed by `user_id`, cascades on account deletion, is never touched by a new life, and is written by an idempotent upsert outside the game pipeline (AD-5).
- The disclosure call is single-flight and never retried automatically. On success the id goes into the page-session record, with no refetch. After a lost response the client fetches `GET /api/game`. When offline or after a failure, the note stays and an error shows with «Prøv igjen». A disclosure is never marked as seen on the device alone (AD-18).
- «Om tallene» renders from the playthrough's pinned library when the life is `active` or `completed`, otherwise from the start versions (AD-13). The page is reachable over full-screen gates, and it has no tabs.
- Every text comes from the backend. The client's own words are only chrome: «Skjønner», «Om tallene», the page's lead, the sheet's pointer to «Om tallene» and the error lines. Only `announce()`'s region is live.
- `explain` imports only itself and `app.shared`.

**Never:**
- Don't touch credit, `ledger.py` or `work/` (Pakke A). Don't add figures to `figures.yaml`.
- No game action, state field or result for a disclosure. No e2e changes to shared files.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| First plan | Active life past setup, D26 not seen | `/plan` shows the D26 note under its heading | N/A |
| Skjønner | POST `{disclosure_id: "D26"}` | 204, row upserted, the note is gone, focus is on the (i) beside the heading, and the (i) sheet holds D26's text | N/A |
| Repeat | POST the same id again | 204, still one row | N/A |
| Unknown id | `{disclosure_id: "D27"}`, `null`, missing or wrongly typed | 422 `invalid_input` | Envelope with the field |
| Logged out | No session | 401 `not_logged_in` | Client: login page |
| Offline / transport | No network, or a lost response | The note stays, an error with «Prøv igjen» shows, and after a lost response one `GET /api/game` runs | Nothing is stored locally |
| New life | D26 seen, then end early and start again | The new life's view has D26 `seen: true`, and the row is still there | N/A |
| Another device | Seen on device A | Device B's view has `seen: true`, so no note shows | N/A |
| Om tallene | Active, completed, ended or no life | 26 rows in 6 groups from the right library | 401 when logged out |
| Several due | Bank with D6 and D24 unseen | Only D6's note shows; D24 shows after «Skjønner» | N/A |
| No playthrough | `state` None | `explain` is null, so no notes show | N/A |

</intent-contract>

## Code Map

- `backend/app/shared/persistence/models/` -- new `seen_disclosures.py`, like `sessions.py` (`Uuid` FK `users.id` `ondelete="CASCADE"`), registered in `models/__init__.py`. No `registry.py` change: the spine puts the table in the kernel, not in a slice's `models.py`.
- `backend/migrations/versions/0006_playtest_records.py` -- the shape for `0007_seen_disclosures.py` (`revision="0007"`, `down_revision="0006"`, `op.f("pk_…")`, `enable_rls` from `migrations/rls.py`). `tests/test_schema.py` checks RLS, the single head and that the models match.
- `backend/app/features/account/api.py:257,328-362` -- the pattern for an authenticated non-game endpoint (`APIRouter(prefix="/api")`, `CurrentSession`, `DbSession`, 204 returning None, `AppError(ErrorCode.invalid_input, 422, [FieldError…])`). The router is mounted in `backend/app/main.py:103-107`.
- `backend/app/shared/persistence/game.py:136 _view`, `:204 load_envelope`, `:246 run_game_request`, `:366` (start), `:446` (`_apply_action`), `:65 start_versions` -- read the seen ids once per request and pass them to `view()`.
- `backend/app/shared/engine/view.py:651 view()` and `backend/app/shared/engine/context.py:53 ViewContext` -- new `seen_disclosure_ids: frozenset[str] = frozenset()`.
- `backend/app/shared/engine/content_model.py` -- `TextKind` (:1504) adds `disclosure`, and `REQUIRED_TEXT_KEYS` (:1671) adds `disclosure: label, d1…d26`. `DISCLOSURE_IDS` and the `Lists.disclosure_groups` model go here too. `Lists` (:688) is strict: give the new field a default of `[]`.
- `backend/app/shared/content/check.py:390-424 _text_errors` -- exempt a `TextItem` of kind `disclosure` from the year and month-name rules only (AD-13: disclosure texts name real dates). Add a library check that `disclosure_groups` lists each of `DISCLOSURE_IDS` exactly once, next to `missing_text_keys` (:761).
- `backend/app/features/explain/engine/view.py` -- `ExplainPart` gets `disclosures`, and `build_explain` calls the new `engine/disclosures.py`. Facts are in `vctx.facts`: `has_bsu`, `bsu_closed`, `life_goal`, `gift_done`. Rows are in `vctx.rows["hub_summary"]`. The ledger (`LedgerSection`: `current`, `bsu`, `entries[].cause`, `totals`, `closed[].totals`) and `WellbeingSection.choice_totals`/`rule_totals` are read-only. `app/shared/engine/unlocks.py` has `row_for` and `has_opened`.
- `backend/app/shared/tests/engine_fixtures.py` and `features/explain/tests/test_explain.py` -- the stub kernel. `backend/tests/test_explain.py`, `tests/helpers.py` (`sign_up`, `start_life`) and `tests/test_change_nickname.py` -- the endpoint tests' shape.
- `frontend/src/shared/api/client.ts` (`changeNickname` :146) and `store.ts` (`PageSession` :30, `openMessage` :261) -- the request and the store write.
- `frontend/src/features/account/NicknameSheet.tsx:95-153` -- single flight, and a transport failure leads to `getGame()`. `MenuActions.tsx:343-355` -- the menu row («Om tallene» goes before «Dette lagrer vi», as in the mockup). `MenuActions.test.tsx:130-136` checks the row texts.
- `frontend/src/shared/ui/PastChoiceNote/` -- the card shape to follow. `Sheet/Sheet.tsx` -- the (i) sheet. `Icon/Icon.tsx` -- add `about` (mockup `i-about`, line 517).
- Headings: `app/(start)/plan/Plan.tsx:207`, `penger/Bank.tsx:328`, `jobb/Job.tsx:102`, `hjem/Hub.tsx:150` (the h1 is hidden, so the (i) goes by the «Denne måneden» h2 at :163), `features/year/RecapScreen.tsx:31` and `EndingScreen.tsx:56`. `features/year` can't import `features/explain`, so `hjem/HjemStatus.tsx:258-262` passes the items in.
- `frontend/src/app/(start)/personvern/page.tsx` -- the static `AppShell` page that `/om-tallene` follows. `EndingScreen.tsx:86-103` -- the `<details>` choice row.

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/shared/persistence/models/seen_disclosures.py`, `models/__init__.py`, `backend/migrations/versions/0007_seen_disclosures.py` -- table `seen_disclosures(user_id FK cascade, disclosure_id varchar(3), seen_at timestamptz default now(), PK(user_id, disclosure_id))`, with RLS.
- [x] `backend/app/shared/engine/content_model.py`, `shared/content/check.py` -- add kind `disclosure` (keys `label`, `d1`-`d26`, no placeholders), `DISCLOSURE_IDS`, `DisclosureGroup{name, items:[{id, title}]}` in `Lists.disclosure_groups`, the group check and the year/month exemption.
- [x] `content/library/{v1,test-v1}/texts/T-650.yaml`-`T-676.yaml` and both `lists.yaml` -- the 26 texts (from the brief, without «Forenklet: »), `label`, and the six groups with titles in the mockup's order.
- [x] `backend/app/shared/engine/{view,context}.py`, `shared/persistence/game.py`, `shared/tests/engine_fixtures.py` -- pass `seen_disclosure_ids` through, and give the fixtures the texts and groups.
- [x] `backend/app/shared/api/disclosures.py` (new), `main.py` -- `POST /api/disclosures/seen` (`{disclosure_id}` strict, 204, upsert `on_conflict_do_nothing`) and `GET /api/disclosures` → `DisclosurePage{groups:[{name, items:[{id, title, text}]}]}`, both behind `CurrentSession`.
- [x] `backend/app/features/explain/engine/disclosures.py` (new), `engine/view.py` -- the trigger table (Design Notes) and `ExplainDisclosure{id, screen, label, title, text, seen}`, for active ones only, in table order. Update the docstrings.
- [x] Tests: `features/explain/tests/test_explain.py` (every trigger, `seen`, ordering, no state) and new `backend/tests/test_disclosures.py` (matrix rows: 204 and idempotent, 422 cases, 401, survives a new life, cascade on deletion, the GET's library choice, the view's `seen` after POST). Also `test_content_check.py` (exemption, group check).
- [x] Regenerate `openapi.json`, `frontend/src/shared/api/schema.d.ts` and the `ci-*.json` view fixtures (scratch database `lifemode_b2_fixtures`).
- [x] `frontend/src/shared/api/{client,store,disclosures}.ts` -- `markDisclosureSeen`, `getDisclosures`, `PageSession.seenDisclosures` with `seeDisclosure(id)`, and `acknowledgeDisclosure(id)`: offline gives `offline` without sending, a transport failure gives `transport` after one `getGame()`, a refusal gives `refused`, and `ok` writes the store.
- [x] `frontend/src/shared/ui/Disclosure/` (new: tsx, css, test) -- `DisclosureNote` (paper card, 32px cobalt (i), label, text max 62ch, small secondary «Skjønner», error and «Prøv igjen»), `DisclosureInfo` (24px cobalt round (i) button with `aria-haspopup="dialog"`, a sheet with the seen texts and «Alle forklaringene står under Om tallene i menyen.»), and `HeadingRow`.
- [x] `frontend/src/features/explain/disclosures.ts` (+ test) -- `disclosuresFor(view, session, screen) → {note, seen}`.
- [x] `Plan.tsx`, `Bank.tsx`, `Job.tsx`, `Hub.tsx`, `HjemStatus.tsx`, `RecapScreen.tsx`, `EndingScreen.tsx` (+ tests) -- wire them in.
- [x] `frontend/src/app/(start)/om-tallene/page.tsx`, `features/explain/AboutNumbers.tsx` (+ test, css), `MenuActions.tsx` (+ test), `Icon.tsx` -- the page and the menu row.
- [x] Docs -- As built in `epics.md`, the epic-9 context, `EXPERIENCE.md` (surface 27 and the disclosure row), `DESIGN.md` (Disclosure), the PRD addendum's text-schema row (kind disclosure keys and `disclosure_groups`), the spine's content layout line, and `sprint-status.yaml` 9-3 → `review`.

**Acceptance Criteria:**
- Given a disclosure whose mechanism is on screen and that the account hasn't seen, when the screen shows, then a «Forenklet» card with its text and «Skjønner» shows under the heading.
- Given «Skjønner» succeeds, then the id is stored for the account and added to the page session without a refetch, the note is gone, and focus is on the (i) beside the heading, whose sheet shows the text.
- Given I open «Om tallene» from the menu, when the page loads, then 26 rows show in six themed groups as expandable rows, and the page works over a full-screen gate.
- Given 320 px, when a note or «Om tallene» shows, then nothing scrolls horizontally.

## Spec Change Log

- 2026-12-11 (implementation): after a lost answer, `acknowledgeDisclosure` still sends one `GET /api/game`, but it returns `ok` when that view shows the id as seen (the POST got through), and `transport` only when it doesn't. Why: the spec's I/O row says a lost response is decided by the one GET; marking the note as failed when the server already holds the id would show «Prøv igjen» for a stored disclosure. Nothing is ever marked as seen on the device alone.
- 2026-12-11 (implementation): `POST /api/disclosures/seen` ignores fields beside `disclosure_id` (a `user_id` too), as the account routes do; the player is always the session's. `tests/test_isolation.py` covers both new routes.

- 2026-12-11 (after PR #399, from the main session): (1) CI's e2e `penger.spec.ts:188` counts the buttons in the «Denne måneden» region and found the hub note's «Skjønner». The hub's note now sits right after the month's section, outside it: the region keeps only the month's own content (as `penger.spec.ts` expects), and UX-DR38's timeline, scene, heading and CTA stay in view at 320 px. The (i) stays beside «Denne måneden», the hub's only visible heading, as DESIGN puts the (i) beside the heading; a fresh e2e account never has a seen disclosure, so no e2e meets it there. The e2e locator is unchanged. No other e2e counts buttons or notes on the six screens (searched `frontend/e2e`). (2) D10 and D11 got triggers on the bank, since 8.2 (the licence offer) and 7.1 (the card) are on main; D8 and D9 wait for 8.3. (3) After a lost answer, a refused `GET /api/game` other than 401 is now `refused`, not `transport`. (4) `cli clear-game-data` also empties `seen_disclosures`, so the playtest's testers meet every note for the first time after the freeze's clear (spine Freeze rule and README updated).

## Review Triage Log

### 2026-12-11 — Review pass
Layers: verification-gap (VG, 1 gap + 1 other), intent-alignment (IA, 7 divergences counted as findings), blind-hunter (BH, 13), edge-case-hunter (EC, 8). No earlier triage log for this story.
- verdicts: 30 findings — high 0, medium 0, low 25, false 5, maybe-false 0
- findings:
  - `low` `patch` VG: no screen test proves that a successful «Skjønner» hides the note through the real store and session wiring — Added a test each to `BankStatus.test.tsx` and `Plan.test.tsx`: `markDisclosureSeen` answers ok, «Skjønner» is clicked, the note goes, the (i) has focus and no refetch runs.
  - `low` `patch` VG: the epics As built describes D22 more narrowly than the code — Corrected with BH1/EC7.
  - `low` `reject` IA: registry.py was not touched, against the dispatch's «explain-modellene» — The spine (shell row and AD-5) and the story's Slice line put `seen_disclosures` in the kernel's `shared/persistence/models/`, which `registry.py` already imports. The spine wins on how to build it (CLAUDE.md). Recorded in the Code Map.
  - `low` `reject` IA: only 17 of the 26 have a trigger — Recorded decision (Intent Decisions, Design Notes, epics As built). The card, loans, payment plans, family loans, the moped and the licences don't exist yet, and the dispatch forbids touching credit.
  - `low` `reject` IA: the note is state-based ("on screen now"), not a "first appearance" event — Recorded decision. A note is never marked as seen without «Skjønner», so the first appearance always shows it. An event-based version would need a state field, which the story rules out.
  - `low` `reject` IA: «Om tallene» pins a `completed` life to its library — AD-13 says «the shown playthrough's pinned library», and a completed life is the one shown. Tested in `test_the_page_follows_the_shown_playthroughs_library`.
  - `low` `reject` IA: no e2e drives a real view to a visible note — The dispatch says not to run e2e locally. The backend's view and the frontend's rendering are each tested, and the regenerated fixtures carry real disclosures.
  - `false` `reject` IA: the change also edits the PRD addendum, spine, DESIGN, EXPERIENCE and epics — CLAUDE.md requires the sources to be updated in the same PR when the build adds to them.
  - `false` `reject` IA: the spec is not in the patch — It was left out of the review diff on purpose (the edge-case layer reads it as claims), and it is committed with the code.
  - `low` `patch` BH: the epics As built gives the wrong conditions for D24 and D22 — Corrected: D24 when the BSU has been opened (or closed), D22 at the first deposit (or closed).
  - `low` `patch` BH: a seen note leaves the (i) in a month when its mechanism isn't on screen — Intended (Design Notes: only items on screen now, AD-13's "content for what the player can see"). EXPERIENCE now states it.
  - `low` `patch` BH: a stale focus request can steal focus on a later visit — `DisclosureNote` now cancels its ask when it unmounts.
  - `low` `reject` BH: «Skjønner» isn't locked offline, and its offline line is a second wording — The story's AC asks that offline press shows an error with «Prøv igjen», so a locked button would break it. The shared `OFFLINE_MESSAGE` («… du kan se, men ikke velge …») doesn't read as the reason a save failed.
  - `low` `patch` BH: the disclosure text lookup is defined twice (rule of two) — Moved to one shared helper, used by the view and the endpoint.
  - `low` `patch` BH: one 500 path in `GET /api/disclosures` logs nothing — It now raises `ContentIdMissing`, which the access middleware logs, as `view()` does.
  - `false` `reject` BH: the plan's note sits after the summary, not under the heading — The summary («4 frie kvelder · 1 planlagt») is the head's meta line. The mockup puts the note right after it too (`V.plan`, lines 783-784).
  - `low` `patch` BH: «Om tallene»'s retry isn't aborted, and the page has no FocusManager — The retry now aborts on a new retry and on unmount. The focus part is rejected: the other static pages (`/personvern`) have none, and Next's route announcer reads the title.
  - `false` `reject` BH: the spec file is missing — Committed with the code; left out of the review diff on purpose.
  - `low` `reject` BH: the database accepts any 3-character id — Only the endpoint writes the table, and it accepts `D1`-`D26` only (tested). A CHECK would duplicate the id list in a migration with no reachable bad write.
  - `false` `reject` BH: the seen body ignores unknown fields — NFR-7 and the spine: "unknown fields are ignored". Strict applies to the field's type (Spec Change Log).
  - `low` `reject` BH: a missing title falls back to the D-number — The content check fails a library whose groups don't list each id once, so no loaded library reaches the fallback.
  - `low` `reject` BH: test gaps (the (i) in a later month, D6/D14/D15 on an ended life, fixtures without the bank's BSU and wage disclosures) — The trigger tests cover each condition. The fixtures come from the seeded CI users, and no seed reaches those states.
  - `low` `patch` EC: stale focus request — Same fix as BH3.
  - `low` `reject` EC: the seen POST has no timeout — Every account and session form call uses the same `send` without a timeout (house pattern). A stalled request ends when the browser gives up.
  - `low` `patch` EC: «Om tallene»'s 401 goes to login without resetting the store — It now calls `sessionEnded()` first, as the note does.
  - `low` `patch` EC: «Om tallene»'s retry isn't aborted — Same fix as BH8.
  - `low` `patch` EC: after a lost answer, `ok` is read from the held envelope — It is now read from the refetched view, and the page session is written.
  - `low` `patch` EC: unlogged 500 — Same fix as BH6.
  - `low` `patch` EC: the epics As built wording for D24 — Same fix as BH1.
  - `low` `patch` EC: the lost-answer `ok` doesn't write the page session — Same fix as the lost-answer row above.

## Design Notes

**Trigger table** (screen; when active). Order within a screen is the order of display:
- `hub`: D17 (an active life past the gift: «the first session»), D23 (the `hub_summary` rows aren't empty: «the first month summary»), D16 (`WellbeingSection` has any choice or rule total: «the first wellbeing change»).
- `plan`: D26 (an active life past the gift).
- `bank`: D6 (any life: the bank shows the rates, which D6 has no trigger for), D24 (`has_bsu` or `bsu_closed`), D3 (`has_bsu`), D22 (`ledger.bsu.amount > 0` or `bsu_closed`), D18 (an open-month entry with cause `system:savings_cover`), D19 (`ledger.current.amount < 0`), D25 (an `in/wage` total above 0 in any month: «the first wage»), D1 (a `tax/tax` total above 0 in any month), D10 (the `moped_licence` row has opened, month 13: «the first licence offer», Story 8.2; added after PR #399), D11 (the `credit_card` row has opened, month 37: «when the card opens», Story 7.1; added after PR #399).
- `job`: D12 and D2 (`part_time_job` has opened), D13 (`full_time_job` has opened).
- `recap`: D14 (always: the note renders only on the recap). `ending`: D15 (life `completed`).

"Active" means the mechanism is present now, so a note left unacknowledged shows again the next time. It is never marked as seen without «Skjønner». D2, D6 and D1 have no "shown first when" in the brief, so each gets the screen that shows its figure. The crisis step has no screen yet, so D19 sits on the bank. D17 sits on the hub, where the first session lands.

**Why the (i) sits by the heading, not inside it.** A button inside an h1 would change the heading's accessible name, which tests and screen readers use. `HeadingRow` is a flex row holding the heading and the (i). On the hub the h1 is visually hidden, so the (i) sits by «Denne måneden».

**Focus after «Skjønner».** The note asks `DisclosureInfo` for its screen to take focus before the request. When the stored id shows the (i), it focuses it. A failure cancels the ask. It announces «Forklaringen ligger bak i-knappen og under Om tallene.», as the mockup does.

**Endpoints.** `POST /api/disclosures/seen` and `GET /api/disclosures` live in the kernel (`shared/api`), as the spine says. The GET returns the texts rendered with no placeholders. The page fetches it as a plain read, kept in the page's own state and never in the store (like quotes).

**No e2e.** The loop runs none locally, and the unit tests cover the note, the focus and the page. **IDs used:** T-650-T-676 only. No M, E, U or A ids.

## Verification

**Working rules:** work only in `/Users/saranaess/Documents/IBE160/G13-dahl-eggen-naess-ring/.claude/worktrees/story-9.3`, with absolute paths, and do not commit or push. Before UI work, load `impeccable` and follow `DESIGN.md`/`EXPERIENCE.md`. Don't run e2e or the whole backend suite. Dump the fixtures from the scratch database `lifemode_b2_fixtures`.

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports` -- clean
- `cd backend && APP_ENV=ci DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode_b2 uv run pytest app/features/explain tests/test_explain.py tests/test_disclosures.py tests/test_schema.py tests/test_content_check.py tests/test_content_loader.py tests/test_seed.py app/shared/tests/test_content_model.py -n auto --dist load` -- pass
- `cd frontend && npm run typecheck && npm run tokens:check && npm run api:check && npm test` -- pass

## Auto Run Result

Status: done (2026-12-11). `sprint-status.yaml` 9-3 is `review`. Under the Pakke B dispatch rule, a later logg PR sets `done`.

**Summary:** «Forenklet» (FR-40) is built end to end:
- **Seen record:** the kernel table `seen_disclosures` (migration 0007) holds the record per account. It survives a new life and cascades with the account.
- **Endpoints:** `POST /api/disclosures/seen` stores an id with an idempotent upsert. `GET /api/disclosures` serves «Om tallene» from the shown life's pinned library, or from the start versions when no life is shown.
- **View:** the `explain` part lists the disclosures whose mechanism is on screen now. 19 of the 26 have a trigger (17 at first; D10 and D11 were added after PR #399, once 8.2 and 7.1 were on main).
- **Frontend:** a shared note card and a 24px (i) show them on the hub, `/plan`, `/penger`, `/jobb`, the recap and the ending. «Om tallene» lists all 26 in six groups at `/om-tallene`, opened from the menu.

**Files changed:**
- Backend:
  - `shared/persistence/models/seen_disclosures.py` and `migrations/versions/0007_seen_disclosures.py`: the table.
  - `shared/api/disclosures.py` and `main.py`: the two endpoints.
  - `shared/engine/{content_model,view,context}.py` and `shared/persistence/game.py`: the kind `disclosure`, `DISCLOSURE_IDS`, `disclosure_groups`, the shared `disclosure_text` and `disclosure_label`, and `seen_disclosure_ids` passed to the view.
  - `shared/content/{check,loader}.py`: the year and month exemption, and the group check.
  - `features/explain/engine/{disclosures,view}.py`: the trigger table and `ExplainDisclosure`.
- Tests: `features/explain/tests/test_explain.py`, `tests/test_disclosures.py` (new), `test_content_check.py`, `test_content_loader.py`, `test_isolation.py`, `content_fixtures.py` and `engine_fixtures.py`.
- Content: `content/library/{v1,test-v1}/texts/T-650`-`T-676.yaml`, both `lists.yaml` (`disclosure_groups`), and the test-v1 manifest note.
- Generated: `openapi.json`, `frontend/src/shared/api/schema.d.ts` and every `ci-*.json` view fixture.
- Frontend:
  - `shared/api/{client,store,game,messages,disclosures}.ts`: the calls, `seenDisclosures` and `acknowledgeDisclosure`.
  - `shared/ui/Disclosure/` (new): the note, the (i) and `HeadingRow`.
  - `shared/ui/Icon/Icon.tsx`: the `about` icon.
  - `features/explain/{disclosures.ts,AboutNumbers.tsx}` and `app/(start)/om-tallene/page.tsx`: the lookup and the page.
  - The screens, with their tests: Plan, Bank, Job, Hub, HjemStatus, RecapScreen, EndingScreen and MenuActions.
- Docs: As built in `epics.md`, `epic-9-context.md`, `EXPERIENCE.md`, `DESIGN.md`, the PRD addendum's text-schema rows, the spine's content layout line and `sprint-status.yaml`.

**Review:** 30 findings (high 0, medium 0, low 25, false 5).
- **Patched (14 rows, 8 fixes):**
  - a screen-level «Skjønner» test on the bank and the plan
  - the epics wording for D24 and D22
  - the EXPERIENCE note on the (i)
  - the stale focus request
  - the shared text helper (rule of two)
  - the logged 500 for a missing library
  - «Om tallene»'s aborted retry and its 401 reset
  - the lost-answer outcome read from the refetched view
- **Deferred:** none.
- **Rejected (16):** each with its reason in the triage log:
  - the five IA divergences that are recorded decisions
  - doc edits and the spec outside the diff (false)
  - the offline lock and its wording
  - the plan note's place (false)
  - the missing spec (false)
  - a DB CHECK
  - unknown fields (false, NFR-7)
  - the title fallback
  - extra fixture coverage
  - the POST timeout (house pattern)

Follow-up review recommended: false. No high or medium entry was patched (patched: high 0, medium 0, low 8 entries).

**Verification:**
- Backend: ruff, ruff format and lint-imports are clean. pytest passed 581 tests on `lifemode_b2`: explain, disclosures, schema (single head, RLS, models), content check and loader, seed fixtures, content model, isolation, openapi, account deletion and new life.
- Frontend: typecheck, tokens:check, api:check and lint are clean. Vitest passed 879 tests.
- e2e was not run (CI runs it).

**Residual risks:**
- e2e hasn't run. `continue.spec.ts` checks the hub at 320×800. The hub's note sits under «Denne måneden», and the CTA is fixed, so the checked parts should stay in view, but CI decides. The axe check of `role="note"` is also unrun.
- The trigger placements (D1, D2, D6 and D19 on screens the brief doesn't name) and the 19-of-26 coverage should be confirmed by the group. D8 and D9 were added by Story 8.3 (PR #400, 2026-12-11) on the bank: D8 while `owns_moped`, D9 while the open month has a moped running cost. Open: D4, D5, D7, D20 and D21 come with the stories that build loans, payment plans and family loans; each adds its row to `TRIGGERS`.
- Nobody has looked at the notes and «Om tallene» in a browser.
- **IDs used:** T-650-T-676. T-677-T-679 stay unused. No M, E, U or A ids.
