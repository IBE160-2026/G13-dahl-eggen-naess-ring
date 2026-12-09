---
title: 'Story 9.1: Ask why something changed'
type: 'feature'
created: '2026-12-09'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '2983ce12c7816bbe2ea6876535786fee870c2b49'
context:
  - '{project-root}/.docs/implementation-artifacts/epic-9-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The engine stores a cause link on every effect (FR-36), but the player can't see it. Nothing says which choice or rule caused a result or a bank entry. Savings interest also drops its per-choice shares once it is booked, so its causes can't be shown afterwards.

**Approach:** A new `explain` slice adds one view part that renders a «Hvorfor?» explanation for every result and every bank entry of the open month, from the ledger's cause links (FR-38, AD-9, AD-13). A shared `Why` control in `frontend/src/shared/ui/` expands each explanation in place with `aria-expanded` (UX-DR20). Interest entries keep their shares, and the explanation lists the three largest and sums the rest (FR-36). Cites FR-36, FR-38, NFR-4, AD-9, AD-13, AD-19, AD-21 and UX-DR20.

Decisions (2026-12-09):
- **Where:** on the result (surface 13) and on every transaction row in Penger (surface 17). The hub's interest chip keeps its (i) sheet, and `/aaret` gets nothing.
- **What a result explains:** it names the choice («I {month} valgte du «{option}».»), then one line per account the result changed, with the amount beside the text. When there is a wellbeing chip, it adds one line saying the choice set it.
- **What a bank entry explains:** a `system:` cause gets its rule text (kind `explain`, key = `system.<cause name>`). A `choice:` cause names the choice. An interest entry also lists its shares.
- **BSU comparison line:** not built. BSU (3.2, #307) isn't merged, and the in-play lines are on the cut list. A `deferred-work.md` entry records it.
- **Texts:** T-160–T-179 (reserved on #294), marked as drafts, in `v1` and `test-v1`. An issue asks the group to approve them.

## Boundaries & Constraints

**Always:**
- `explain` imports only itself and `shared`, and reads only the ledger, choice records, results and the library. Amounts sit beside the text as `amount`/`amount_text`, never as placeholders. Only `{month}`, `{option}` and `{rate}` may be placeholders.
- Shares come from the stored entry, never re-derived. Shown shares + rest = the entry amount exactly.
- The content check requires an `explain` text for every name in `SYSTEM_CAUSES`.
- Focus stays on the «Hvorfor?» button when it toggles. The panel has no `aria-live`, and nothing calls `announce()`.

**Never:**
- No state-schema bump and no migration: `LedgerEntry.shares` defaults to `{}`.
- No new endpoint: explanations ship in the view.
- No explanation figure computed in the frontend.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|---|---|---|---|
| Gift result | Pengegave choice in month 1 | «Hvorfor?» names the choice, then one line per account that changed, with its amount | N/A |
| Interest, one cause | Savings all `choice:1` | Rule line with `{rate}`, then one share line: the January choice, amount = the entry | N/A |
| Interest, two causes | 4 000 + 2 000, interest 113 | Shares 75 and 38, sum 113 | N/A |
| Interest, five causes | Five parts | The three largest (ties to the earliest cause), then «Resten» = the sum of the other two | N/A |
| Old interest entry | `shares == {}` (booked before deploy) | Rule line only | N/A |
| Transfer or pengegave row | `system:transfer` / `system:pengegave` | That cause's rule text | Missing text fails the content check, not the view |
| Empty month | No entries, no result | No «Hvorfor?» rendered | N/A |

</frozen-after-approval>

## Code Map

- `backend/app/shared/engine/ledger.py` -- `LedgerEntry` (L101): add `shares`. `add_interest` (L350) already computes `_shares` and passes them to `_booked` (L237): store them on the entry. `largest_remainder` (L168) is already there, so reuse it. Add `entry_id(month, index)`, shared by `money` and `explain`.
- `backend/app/shared/engine/causes.py` -- `_causes` (L23-38): include entry shares in the F10 walk.
- `backend/app/shared/engine/results.py` -- `ResultEntry{id, choice, current/savings before/after, lines}`; `ResultLine.cause` is always `choice:<seq>`.
- `backend/app/shared/engine/choices.py` -- `ChoiceRecord{seq, month, event_id, option}`. Render the option label the way the event gate does (`shared/engine/view.py`, `render_result` L484, and the option-text helper near it).
- `backend/app/shared/content/content_model.py` -- `TextKind` (L835), `REQUIRED_TEXT_KEYS` (L867), `TEXT_KIND_PLACEHOLDERS` (L979): add kind `explain`. `shared/content/check.py` `missing_text_keys` (L553).
- `backend/app/features/money/engine/view.py` -- `EntryView` (L90) and `_entry_view` (L155): add `id` from `entry_id`. Bank entries are `reversed(book.entries)` (L238). This is a registration-only touch.
- `backend/app/features/year/` -- template for a new slice (`contrib.py`, `engine/view.py`, `engine/ruff.toml`, `tests/`). `backend/app/registry.py` `SLICES` (L25). `kernel.py` `add_view_part` (L664). Precedent for a part keyed by `result_id`: `belongings/engine/view.py` L51-71.
- `content/library/{v1,test-v1}/texts/` -- texts are `{id, version, kind, key, placeholders, text}`, like `T-001.yaml`.
- `frontend/src/shared/ui/ResultView/ResultView.tsx` -- chips at L70-76, outcome list at L77-86. Put «Hvorfor?» between them (mockup `index.html:866`). Takes a `why` prop from `app/(start)/hjem/HjemStatus.tsx` (L169-175).
- `frontend/src/app/(start)/penger/Bank.tsx` -- `TransactionRow` list at L277-295, keyed by index (L285). Key it by entry `id` instead.
- `frontend/src/shared/ui/Icon` -- `q` icon. `shared/ui/<Name>/` conventions (tsx + module.css + test, const labels).

## Tasks & Acceptance

**Execution:**
- [x] `backend/app/shared/engine/ledger.py`, `causes.py` -- store interest shares, add `entry_id`, F10 covers shares -- the source of the shared-cause lines.
- [x] `backend/app/shared/content/*`, `content/library/{v1,test-v1}/texts/T-160…` -- kind `explain`: keys `choice`, `rest`, `account.current`, `account.savings`, `wellbeing`, `system.<name>` for each `SYSTEM_CAUSES` entry, all drafts -- the rule and choice texts.
- [x] `backend/app/features/explain/` (new) + `registry.py` -- view part `explain{results:[{result_id, lines}], entries:[{entry_id, lines}]}`, with `lines: [{text, amount|None, amount_text|None}]`, and `top_shares(shares, n=3)` -- the explanations.
- [x] `backend/app/features/money/engine/view.py` -- `EntryView.id` -- a stable key.
- [x] Backend tests -- `top_shares` (113 → 75+38, five causes, ties, the sum), stored shares, F10 with shares, the view part for every row of the matrix, the content check requiring `system.<name>` -- the matrix.
- [x] `frontend/src/shared/ui/Why/` (new) -- button «Hvorfor?» + `q` icon, `aria-expanded`/`aria-controls`, panel `<ul>` of lines -- the shared control.
- [x] `frontend/src/features/explain/` (new) -- lookups `whyForResult(view, id)` / `whyForEntry(view, id)`, no arithmetic. Wire them into `HjemStatus` → `ResultView` and into `Bank.tsx`.
- [x] Frontend tests -- `Why.test.tsx` (toggle, aria, focus), `ResultView.test.tsx`, `BankStatus.test.tsx`. In e2e (`event.spec.ts`/`gift.spec.ts`, `penger.spec.ts`): expand, axe, `expectOneLiveRegion`, widths.
- [x] Regenerate -- `state_schema.json`, `kernel_order.txt`, `openapi.json`, `schema.d.ts`, `ci-*.json` fixtures.
- [x] `deferred-work.md` (BSU line), `sprint-status.yaml` (9-1, epic-9), `epics.md` As built note.

**Acceptance Criteria:**
- Given a result or a bank entry, when I press «Hvorfor?», then the panel opens in place under it, `aria-expanded` is `true`, focus stays on the button, and a second press closes it.
- Given any explanation, when its lines are rendered, then every figure is the engine's `amount_text`, and every named choice exists in the playthrough (F10).
- Given 320 px and 200 % zoom, when the panel is open, then there is no horizontal scroll and axe has no serious findings.

## Implementation Notes

- Texts T-160–T-170 are used (11 of the 20 reserved). They are drafts, and the group approves them through a `sesjonslogg` issue (#342). T-168–T-170 (`share.<name>`) came from the PR review.
- **Deviation:** `lists.yaml` in `v1` and `test-v1` adds the placeholder `option`. Without it the content check refuses `{option}`.
- **Deviation:** the PRD addendum's «Text schema» calls this "kind system cause". It now names kind `explain`, its keys and its placeholders, per CLAUDE.md (update the source in the same PR).
- Bank rows use a compact form of `Why`: a small underlined text button over a paper-coloured panel. The mockup only shows the result's pill, so the compact form is our own design call. Account lines show signed amounts («−18 000 kr», «+18 000 kr»).
- The 200 % zoom AC is checked at 320 px, which is the CSS width of a 640 px window at 200 %.
- The `ci-*.json` fixtures were dumped from a scratch database `lifemode_fixtures`. That left the local `lifemode` lives untouched.

## Spec Change Log

- 2026-12-09, PR review of #345 (sarahnaess): the frozen Decisions line said the rule text's key is «the cause name». The code, the Tasks list, the PRD addendum and the spine use `system.<cause name>`. The human chose to change the block, not the code: the prefix keeps the rule texts apart from the kind's other keys (`choice`, `rest`, …) and lets the content check require one per name in `SYSTEM_CAUSES`. The intent is the same.

## Review Triage Log

Iteration 0 (2026-12-09). Layers: blind-hunter (BH), edge-case-hunter (EC), verification-gap (VG).

| # | Layer | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|---|
| 1 | EC, BH | A choice is named by month only. In month 13+ the explanation says «I januar» for a choice from an earlier year | medium | `ci-ferdig.json`/`ci-siste.json` (month 60) name a month-1 choice as «I januar». `_Texts.choice` takes only `MONTH_NAMES[(month-1) % 12]` | patch: give the year when the choice was made in an earlier year |
| 2 | EC | A missing choice record raises and breaks the whole view | false | F10 (`cause_link_errors`, run after every effect) guarantees every `choice:` cause has a record. A loud failure on an unreachable state is correct | rejected |
| 3 | EC | The `record is not None` guard in `explain_result` is dead after `texts.choice` | low | `texts.choice` raises first, so the guard never takes its else branch | patch: look up once |
| 4 | EC, BH | An interest share held by a `system:` cause reads the whole rule sentence | low | In the real game, the gift relabels the pengegave to its choice, and transfers carry choice parts, so savings hold only `choice:` parts today. Reachable only with a future cause (wage). The fix needs a new text key | rejected (low, no producer yet, fix adds surface) |
| 5 | BH | A split result («Spar halvparten») shows −19 000 / +9 500 with no line for what was spent | low | The frozen decision is one line per account changed. The outcome list beside it shows the same figures | rejected (intent decides) |
| 6 | BH | Bank rows from the same choice get the same explanation | low | The frozen decision: a `choice:` cause names the choice | rejected (intent decides) |
| 7 | BH | EXPERIENCE Flow 4's example line («I januar satte du 5 000 kr …») is not updated | low | EXPERIENCE.md:328 still shows the old wording, which also writes an amount in the text (against AD-13). CLAUDE.md asks for the source to be updated | patch |
| 8 | BH | The spine is not updated for `LedgerEntry.shares`, `entry_id` or kind `explain` | low | ARCHITECTURE-SPINE «Entries» lists the fields `{flow_class, …, cause}` without `shares` | patch |
| 9 | BH | The PRD addendum text-schema row is only half migrated | low | The `key` column still has "a cause id", and the "Checked" column leaves out the explain keys | patch |
| 10 | BH | `epic-9-context.md` still says "kind system cause, key = cause id" | low | epic-9-context.md:20 | patch |
| 11 | BH | `{rate}` is allowed on every `system.*` key | low | `TEXT_KEY_PLACEHOLDERS` gives `rate` to all `EXPLAIN_SYSTEM_KEYS`, so a `system.transfer` text with `{rate}` would show the savings rate | patch: only `system.savings_interest` takes `rate`. Drop the unreachable `bsu_interest` branch (Story 3.2 adds it with its cause) |
| 12 | BH | One missing text breaks the whole view | false | The loader fails a library that lacks a required key (`loader.py:288` `missing_text_keys`), so a loaded library always has every explain key | rejected |
| 13 | BH | Each new system cause means editing every library | false | This is the PRD's rule (every system cause has a text) and the epic context's (L50). This story didn't cause it, and the spine allows text edits on frozen versions | rejected |
| 14 | BH | The `_sign` path for charged interest and the BSU branch are untested | low | No producer today (Epic 7, Story 3.2). The BSU branch is removed in row 11 | rejected |
| 15 | BH | The spec is not in the diff | false | The spec was left out on purpose (it goes to the edge-case layer as claims), and it is committed with the code | rejected |
| 16 | BH | `WhyLine` is hand-written instead of derived from the schema | low | `Why.tsx` declares `{text; amount_text}` itself, while `ResultView` uses `components["schemas"]` | patch |
| 17 | BH | No frontend test checks that every bank row has an explanation | false | Backend `tests/test_explain.py` `_ids_match` checks this on the real kernel | rejected |
| 18 | BH | The tests are tied to TransactionRow's DOM | low | It only matters when the markup changes, and the fix adds test hooks | rejected |
| 19 | BH | The wellbeing line doesn't say what changed | low | The frozen decision: one line saying the choice set it. The chip above shows the change | rejected (intent decides) |
| 20 | BH | The `content_model.py` docstring has a ragged line break | low | «…Story\n4.1). Crisis events, the card warning,\n» | patch |
| 21 | VG | The keying test would still pass if the old count key came back | low | Pre-verified. Adding a row keeps the old counted key the same | patch: extend the test with same-count rows under new ids |

Iteration 1 (2026-12-09, PR review of #345 by sarahnaess). Lenses: adversarial (AD), edge-case hunter (EC), verification gap (VG). Log: `.logs/sarahnaess/949-2026-12-09-20-01-01-review-pr-345-story-9-1.md`.

| # | Lens | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|---|
| 22 | AD, EC | Row 4 again: an interest share held by `system:pengegave` reads the whole pengegave sentence, and it happens in today's game | high | A purchase option (`GiftOption.split` → `(0, price)`) leaves the rest of the gift under `system:pengegave`; the bank's transfer (`carry_parts=True`) carries it to savings; `test_money_engine.py` already showed `shares={system:pengegave: 12}`. Row 4's premise was wrong | patch: kind `explain` key `share.<name>` per system cause (T-168–T-170), used for a share held by a rule; slice test and a real-kernel test (Gaming-PC, rest to savings, next month) |
| 23 | VG, AD | No test sees which choice a share line names: every multi-share test used one choice, and the F10 test compared a set with one string | medium | `_saved` built every part from E-001/1 | patch: distinct choices per part, ordered `(text, amount_text)` for 75/38 and the five-cause tie, and the F10 test zips `top_shares` with the lines |
| 24 | AD | `_ids_match` used a set, so duplicates and order went unseen | low | `backend/tests/test_explain.py` | patch: ordered list, the bank's ids = explain's reversed |
| 25 | AD | `ResultView` has no key, so an open panel would carry over to the next result | low | `HjemStatus.tsx` reused the instance | patch: `key={result.id}`. No test: no fixture has two results in a row |
| 26 | AD, EC | Every bank row's «Hvorfor?» has the same accessible name, with nothing tying it to its row | medium | WCAG 2.4.6 | patch: `Why` takes `describedBy`; `TransactionRow` passes its text's id. Tested in `Why.test.tsx` and `BankStatus.test.tsx` |
| 27 | AD | A line's text and amount run together when read aloud | low | «Brukskontoen−20 000 kr» | patch: a visually hidden «, » between them; unit and e2e expectations updated |
| 28 | AD | `rule()` passes the savings rate to every system cause | low | Story 3.2's `bsu_interest` would read 2,87 % | patch: a rate only for a rule in the rate map (`savings_interest`) |
| 29 | AD | The month (with its year) is formatted locally, and `lists.yaml` says `month` never carries a year | low | `phone` had its own copy too | patch: `format_month` in `shared/engine/format.py`, used by `explain` and `phone`; `lists.yaml` documents the year |
| 30 | AD | `signed=False` is never used, and `amount`/`amount_text` may be null apart | low | `_line`, `ExplainLine` | patch: `signed` removed, a validator on `ExplainLine` |
| 31 | AD, EC | `sprint-status` says `review`, the spec says `done` | low | The project sets done on the story branch | patch: `done` |
| 32 | EC | Row 7 was half applied: EXPERIENCE Flow 4 kept the old line with the amount in the text | low | EXPERIENCE.md Flow 4 step 3 | patch: the line replaced |
| 33 | AD | DESIGN.md has no «Hvorfor?» component, and the transaction row doesn't mention it | low | CLAUDE.md: update the source | patch: «Why» entry with both forms, transaction row amended |
| 34 | EC | Frozen block «key = the cause name» vs `system.<name>` | low | Wording only | patch (human): the block changed, see the Spec Change Log |
| 35 | AD | `_Texts.choice` assumes every choice is an event's; a non-event choice would fail the whole view | low | Only the gift and regular events record choices today (`life/engine/event.py`, `gift.py`) | defer: `deferred-work.md`; the story that records another kind gives it a label |
| 36 | AD | Two choices of the same option in the same month would read the same share line | low | No producer: one event a month, and the gift is its own event | defer: `deferred-work.md`, with the first repeatable choice (activities) |

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache && uv run pytest` -- all pass (`APP_ENV=ci DATABASE_URL=…` for the DB tests)
- `cd frontend && npm run lint && npm run format:check && npm run stylelint && npm run typecheck && npm test && npm run api:check` -- clean
- `cd frontend && npx playwright test penger.spec.ts event.spec.ts gift.spec.ts` (compose stack up) -- passes in three browsers
