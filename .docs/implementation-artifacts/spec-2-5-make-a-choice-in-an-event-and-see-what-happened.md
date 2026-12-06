---
title: 'Story 2.5: Make a choice in an event and see what happened'
type: 'feature'
created: '2026-12-06'
status: 'done'
baseline_commit: '946033f6cf828ba626829a70d9de2ed76dc76141'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/.docs/implementation-artifacts/epic-2-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** After the pengegave nothing can happen: there is no `event` step, no stored month event, no typed option effects or effect handlers, and the result screen only knows the gift. Story 2.5 lets a player read an event, pick an option and see what changed (FR-13, FR-45, FR-36, F10, NFR-7; AD-4, AD-8, AD-9, AD-13, AD-17, AD-21; UX-DR20).

**Approach:** A new kernel extension point, effect handlers, turns each option's typed effects into state changes. `life` registers the events' own kinds. A new `event_choice` action checks every effect's `possible` on the state before the option, applies them in content order under one choice number with the option as cause, and appends a generic result entry. Surface 12 shows the event, and the existing result gate shows the outcome. The month's event is read from a stored item. Story 2.6 writes that item through the selection step; until then, tests prepare the state.

**Decisions:**
- **Affordability follows the story, not all of FR-45 yet:** an option is possible only if its one-off cost fits the current account. Story 3.4 adds cover from savings, and Epic 7 adds the card. The missing amount is the cost minus the current account, never counting a negative balance, shown as «Mangler <beløp>». A monthly cost is not paid at the pick: it is stored and charged by Story 3.3's fixed-cost step.
- **Refusal for an unaffordable or locked option:** `422 invalid_option`, which the spine's AD-13 row already defines as "an option not open for this player now". No new code.
- **Effect kinds in 2.5, all owned by `life`:** `money` (signed whole kroner, ≠ 0, `card_payable`), `monthly_cost` (> 0, `card_payable`, `binding_months`), `flag_set` and `flag_clear` (flag and text). `lists.yaml` gets `effect_kinds: [{kind, owner}]`. Wellbeing (`stress`, `social`) stays a required option field stored on the choice record (Story 2.7 applies it), because wellbeing is a kernel writer, not a slice effect.
- **Where the month's event lives:** a new kernel section `selection` `{month, event: {source: "library", id, version} | null}` (AD-8's stored-item shape). `pending` is `event` when the active life is past the gift, `selection.month` is the current month, an event is stored, and no choice record exists for it this month. `STATE_SCHEMA` goes to 2 with an upgrade step that adds the empty section (AD-21: a new section needs one).
- **Surface 12:** top bar and «Meny» as on surface 07, an inert timeline, and the mirror dimmed (DESIGN `scene-dim` on the glass only) with the nickname marker. Event titles don't fit the 16-character marker. Then the h1 «Hva gjør du?» from texts, the event's `text`, four facts (Brukskonto, Sparekonto, Gjeld «0 kr» until Epic 7, Faste utgifter «−N kr i mnd.»), and options as `EventOption` with signed kroner. A locked option has `aria-disabled`, a lock icon, and «Mangler …» linked by `aria-describedby`. The title is «<event title> · LifeMode».
- **Result:** the gift's `ResultEntry` becomes a generic entry: ids, the choice number, before and after balances as integers, and effect lines with their cause key. The money chip kinds add `received`. Outcome lines are current account and savings before → after, a fixed-cost line for a monthly cost, and each flag change's own text. The scene keeps the `glad` art (Story 2.7 adds wellbeing).
- **Effects in YAML (decided by the human, 2026-12-06):** each option has `effects: [{kind, …params}]`, for example `{kind: money, amount: -2500, card_payable: true}`. This replaces `money`, `monthly_cost`, `card_payable`, `binding_months`, `flags_set` and `flags_cleared`. All ten events are migrated, and the PRD addendum's option fields are updated. `is_free` means no effect costs money. An option with no money effect shows «0 kr».
- **Result texts (decided by the human, 2026-12-06):** each regular option gets a required `result` (the heading, e.g. «Du reparerte skjermen.») and a `marker` (at most 16 characters, e.g. «Hel igjen»), as the gift options and the mockup have. The agent drafts Norwegian texts for all 24 options, and the group can edit them later.
- **Spec size kept** at about 3,300 tokens, one story (decided by the human, 2026-12-06).
- **E2E:** a Playwright helper prepares the month's event in the database with `docker compose exec -T db psql`, as CI already does in `ci.yml:218`, until Story 2.9's seeds replace it.

## Boundaries & Constraints

**Always:** the engine stays pure (AD-1), and `ledger.py` is the only balance writer, with a cause, flow class `out`/`in` and part `purchases`/`other`. Each handler writes only its own section. Refusals happen before the first write and return the view. No wellbeing for an unpicked option appears in the view (a test fails if it does). The frontend never formats or computes a figure. Colours come only from tokens. There is one polite live region.

**Never:** the month loop, the selection step or a continue action (Story 2.6); the wellbeing chip or score (Story 2.7); «Hvorfor?» or the past-choice note (Epic 9); savings cover or the card (Story 3.4 and Epic 7); charging monthly costs (Story 3.3); a seed CLI (Story 2.9).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Event shown | gift done, `selection` holds E-004 for the current month | `pending` `event`; `view.event` has the title, text, four facts, and options with `amount`/`amount_text` and `locked`/`missing_text`; no `stress`/`social` anywhere | N/A |
| Choose | `event_choice{option: 0}`, current account ≥ 2 500 | ledger `pay` 2 500 with cause `choice:<seq>`; the choice record holds stress and social; the result is appended; `pending` is `none`; `result.result_id` set | N/A |
| Several effects | an option with `money`, `monthly_cost` and `flag_set` | effects apply in content order under one seq; `life.costs` and `life.flags` are updated | N/A |
| Can't afford | the cost is greater than the current account | the option is locked with «Mangler <cost − max(current, 0)>» | sent anyway: `422 invalid_option` + view, nothing saved |
| Again / double tap | `event_choice` after the choice | nothing changes | `409 already_chosen` + view; the same `request_id` gives a replay |
| No event | `event_choice` while `pending` is a setup step or `none` with no event | nothing changes | `409 wrong_step` (setup) / `409 already_chosen` (none) |
| Bad index or body | `option: 9`; `option: null` / omitted / `"0"` (each tested separately) | nothing changes | `422 invalid_option` + view / `422 invalid_input`, field `action.option`, `state` null |
| Bad content | an effect whose params miss its `ParamModel`; a kind not in `lists.yaml`; a listed kind with no handler, or a handler from another slice | the loader rejects it; startup and `content check` exit non-zero | named error |

</frozen-after-approval>

## Code Map

**Content and loader**
- `backend/app/shared/engine/content_model.py:404-488`. Today `Option` has flat money fields; `is_free` and `has_amount` (`:436-444`) feed `Event._rules`. It gets typed effects, an `EffectRef{kind: Name, params}` validated through the kernel's `ParamModel`, and the `Event` rules move to the effects. `Lists` (`:271-304`) gains `effect_kinds`. `TextKind`/`REQUIRED_TEXT_KEYS` (`:594-636`) gain kind `event` (`heading`, `scene_alt` with `{nickname}`, `fact.current`, `fact.savings`, `fact.debt`, `fact.fixed`, `missing`, `per_month`) and the result keys `chip.received` and `outcome.fixed_costs`.
- `backend/app/shared/content/check.py:91-98, 433-461` (`CheckContext`, `check_item`), `loader.py:184`, `check_runner.py:114`. These take the kernel's effect table. `main.py:45` and `cli.py:95,129` pass `build_kernel()` (spine AD-21).
- `content/library/v1/lists.yaml`, `events/E-001..E-010.yaml`, and new `texts/T-0xx.yaml`. Fixtures: `backend/tests/content_fixtures.py` (`option()` `:84`, `event()` `:88`), and `backend/app/shared/tests/engine_fixtures.py` (`library()` `:226` gets regular events).

**Kernel**
- `backend/app/shared/engine/kernel.py`. Add an `EffectHandler(kind, owner, param_model, possible, apply)` dataclass, `KernelBuilder.add_effect_handler` (a duplicate kind is a `build()` error), `Kernel.effect_handlers`, and `order_lines()` (`:192`). Model the pattern on `add_action` (`:275`).
- `backend/app/shared/engine/selection.py` (new) holds the `SelectionSection`. `state.py` (`STATE_SCHEMA = 2`, `UPGRADES`) gets the upgrade step.
- `backend/app/shared/engine/view.py`. `PENDING_PRECEDENCE` (`:114-133`) gets the `event` row. `render_result` (`:177-209`) is generalised; it raises `TypeError` today for non-gift events. `ChipView` (`:67`) gains `received`.
- `backend/app/shared/engine/results.py:16-64`: the generic entry. The gift path (`features/life/engine/gift.py:44-98`) writes it too.
- `backend/app/shared/engine/ledger.py`: reuse `pay`/`receive` (`:281,291`), `choice_cause`, and `system_cause`. Check the cost against `current` before calling, because an overdraw is a `LedgerError` (`:233`). `choices.py:13-32` `record_choice` is reused as it is.

**`life` slice**
- `features/life/engine/effects.py` (new): the four kinds' `ParamModel`, `possible` and `apply`. `section.py` gets `costs: list[RecurringCost]` (amount, card_payable, binding_months, cause, from_month) and `flags: list[str]`, both defaulted.
- `features/life/engine/event.py` (new): `EventChoiceAction{type: "event_choice", option: int}` and its handler, modelled on `gift.py`. `view.py` gets `EventPart` (built only on `pending == "event"`). `facts.py` gets `fixed_costs`. `contrib.py` registers them all.

**Shell and generated files**
- Regenerate `backend/tests/{kernel_order.txt,state_schema.json}`, `openapi.json` and `frontend/src/shared/api/schema.d.ts`.
- `backend/tests/helpers.py`: `event_body()` and `prepare_event(session, pt, event_id)` (an SQL `jsonb_set`, the same pattern as `test_game_api.py:600`).

**Frontend**
- `src/shared/gates/gateFor.ts:9-18` gets the `event` gate after `result`. `app/(start)/hjem/HjemStatus.tsx:31-110` gets the event branch, title and `gateKey` `event:<event_id>`.
- `src/features/life/EventScreen.tsx` (new, plus CSS module and test) follows `GiftScreen.tsx` (`:27-67`).
- `src/shared/ui/EventOption/EventOption.tsx` gets a `reason` prop with `useId` and `aria-describedby`, copied from `LockedButton.tsx`.
- `src/shared/ui/Scene/Scene.tsx` gets a `dim` prop (mockup `.scene.dim`, `index.html:156-159`; DESIGN `scene-dim`).
- `src/shared/ui/ResultView/ResultView.tsx` gets the `received` chip.
- `src/shared/api/client.ts:16` gets the `GameAction` member. `src/shared/test/fixtures/envelopes.ts` gets `EVENT_VIEW`, and `event: null` on the other views.
- `frontend/e2e/event.spec.ts` (new) and an e2e helper `prepareEvent()` (psql).

## Tasks & Acceptance

**Execution:**
- [x] Kernel `effect handlers` point, `lists.yaml` `effect_kinds`, content model and loader/check wiring. Tests: an unknown kind, a missing handler, a wrong owner and bad params each fail; the repo content passes.
- [x] Migrate the ten events to the chosen effect form, add the result texts and the new `event`/`result` text keys, and update the fixtures.
- [x] `selection` section, `STATE_SCHEMA` 2 with its upgrade step, and the `event` pending row. Engine tests: the pending table, the upgrade from a schema-1 document, and no wellbeing in the view.
- [x] `life` effects, `event_choice`, `EventPart`, `fixed_costs`, the generic result (gift included). Engine tests: every matrix row, several effects in content order under one seq, and a **cause-link test** over every result line and ledger part (each `choice:N` exists in `choices`; each `system:X` is a known rule), written so later stories' effects run through it.
- [x] `backend/tests/test_game_api.py`: each matrix row over HTTP (refusals leave the row and the log unchanged; replay). Update `HANDLER_ACTIONS` and `VALID_ACTIONS`, and the gift tests for the generic result. Regenerate the golden files and contracts.
- [x] Frontend: `gateFor`, `HjemStatus`, `EventScreen`, `EventOption` `reason`, `Scene` `dim`, the `ResultView` chip, and fixtures. Vitest: the gate order (result before event), the facts and options from the view, a locked option's `aria-describedby` text, a double tap sends once, «Lagrer …» with every option locked, focus/title/announcement, and the result gate after a choice.
- [x] `frontend/e2e/event.spec.ts`: sign up through the gift, `prepareEvent`, reload; then the event screen, the locked option reads «Mangler …», choose, the result gate, «Fortsett», the hub. Axe, no horizontal scroll and one live region at 320/390/900/1280 px.
- [x] Sources: the PRD addendum's option fields and fixed lists (`effect_kinds`); the spine's AD-13 `invalid_option` note on unaffordable options; EXPERIENCE row 12 if the marker or title differ from it.

**Acceptance Criteria:**
- Given a prepared April event, when I open Hjem, then surface 12 shows the dimmed mirror, the four facts and the options with signed kroner, and no wellbeing figure is in the response.
- Given I pick an option, when the result gate shows, then its chips and outcome list match the engine's order, and «Fortsett» returns to the hub.
- Given the repo content, when `content check` runs, then it exits 0 and the backend starts.

## Implementation Notes

- **Effects typed in two places, one rule set.** The shared content model can't see the kernel, so `EffectRef.params` is kept as written by `parse`; `shared/content/check.py` (`typed_effects`) types it with the kernel's `ParamModel`, and the loaded library holds the typed params. The kernel's effect dispatcher (`shared/engine/effects.py`) also types raw params, so content built in code (the shared engine fixtures, which can't import a slice) works the same. `EffectParams` (content model) is the base every `ParamModel` subclasses; its methods (`money`, `cost`, `monthly_cost`, `amounts`, `changed_flag`, `flags_set`, `exclusive_key`, `result_line`, `result_text`) let the shared check and the result renderer work without naming a kind.
- **Where the rules went.** `Event._rules` kept only the LK20 rule; the free option (FR-17), the source-for-amounts rule, the cited-param amounts, the flag names (listed, never derived) and a new rule, at most one effect per exclusive key in an option (one `money`, one `monthly_cost`, one change per flag), are in `check_item`, reading typed effects. The exclusive-key rule is what makes "every `possible` on the state before the option" safe: two money effects can't each pass alone and overdraw together.
- **Loader signatures.** `load_content`, `collect_content` and `run_content_check` take the effect table as a required argument (`Kernel.effect_table`); `main.py` passes the app's kernel and `cli.py` `build_kernel()`. An empty table fails every effect and every listed kind, so a forgotten kernel can't let an effect through. The tests pass `tests.content_fixtures.EFFECTS`.
- **Section checks.** `apply()` checked that a handler writes only its owner's section. `apply_effects` now checks each effect against its own owner right after it runs (`kernel.check_owned_sections`) and records that owner in `ctx.effect_owners_run`; `apply()` then also lets the sections of exactly those slices change, and no other (narrowed in review). The kernel's new `selection` section is one of its open sections.
- **The generic result entry** is `ResultEntry{id, choice, event_id, option, current/savings before/after, lines: [ResultLine{kind, amount, cause, effect}]}`. The gift writes `saved`/`spent` lines with no effect index; event effects write `spent`/`received`, `monthly_cost`, `flag_set`/`flag_clear` lines with their index, so the renderer finds a flag's own text in content. The schema-1 → 2 upgrade turns stored `saved`/`spent` into lines under the entry's `choice:<seq>` and adds the empty `selection`.
- **System causes.** `ledger.SYSTEM_CAUSES` lists the rules that move money without a choice (today `pengegave`); `causes.cause_link_errors(state)` checks every ledger part, the choice money and every result line against the choice records and that list. Later stories add their rule names there.
- **The option's amount.** A one-off amount shows signed («−2 500 kr», «750 kr»); a monthly cost alone shows «−139 kr i mnd.» (`event` text `per_month`); both show «−750 kr, −100 kr i mnd.»; none shows «0 kr». The four facts' fixed-cost line uses the new `fixed_costs` fact (the sum of stored monthly costs).
- **The dimmed mirror** follows the mockup's `.scene.dim` and DESIGN «Scene» (the wall behind the art turns `scene-dim`, the art drops to 55 %, the marker turns white via `--color-surface`); "on the glass only" was read as "on the scene, not the page".
- **Locked option UI.** `EventOption` got `unavailable` (lock icon, aria-disabled) and `reason` (a meta line under the button, linked by `aria-describedby`, as on `LockedButton`), so the reason is read once, as a description, not also as part of the name.
- **Month 1, not April.** The month loop is Story 2.6, so the HTTP tests and the e2e test prepare the event for month 1 (January). The engine test for E-007 moves the month by hand to show that a stored month other than 1 works; the acceptance line about an April event holds once 2.6 opens April.
- **Result texts.** Each of the 25 regular options got a draft `result` heading and `marker` (at most 16 characters); the group may polish the wording. New texts T-019..T-026 (kind `event`) and T-027..T-028 (`result` `chip.received`, `outcome.fixed_costs`).
- **Local stack.** `docker compose up -d --build --wait` publishes the database on `DB_PORT` (default 5432); on this machine 5432 is blocked, so the stack and pytest ran with `DB_PORT=55432`. Pytest needs `DATABASE_URL` with `127.0.0.1`, not `localhost`: on this Windows machine `localhost` costs about 10 s per test (the port is bound to IPv4 only), which made the full suite look hung. With `127.0.0.1` it runs in about 3.5 minutes (1003 passed). This isn't caused by Story 2.5; the baseline is equally slow.

## Spec Change Log

- 2026-12-06: Implemented as written. Two additions the spec didn't name, both needed to keep its rules true: the content check's one-effect-per-key rule in an option (so the `possible` checks hold together), and `ledger.SYSTEM_CAUSES` as the list of known rules for the cause-link check. Sources updated in the same change: PRD addendum «Option fields» and «Fixed lists», spine AD-8 (where the selection is stored), AD-13 (`invalid_option` for an option the account can't cover) and the effect-handler row, EXPERIENCE row 12 (nickname marker, event title as page title).
- 2026-12-06 (after the human review): the content check refuses a placeholder in a regular option's `result`, `marker` and flag texts, which `render_result` shows as written; the gift already had this rule. This closes the deferred `{nickname}` finding (review row 10). The fingerprint finding (row 9) moves to the freeze checks (#178). E-007's result texts are polished: «Du fikk pengene tilbake.», «Jonas spanderer pizza neste gang.» and the marker «Pizza til gode» (review row 18). PRD addendum «Option fields» updated.

## Review Triage Log

Review 1 (2026-12-06; blind, edge-case and verification-gap layers):

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | `money_possible` refuses money in on a negative current account | low | patch | `0 <= current` fails below 0; unreachable until the card (Epic 7), but the docstring says money in always fits. Fixed: a cost of 0 is always possible; test added. |
| 2 | Pipeline exempts every effect-owning slice's section for every action | medium | patch | With a second effect-owning slice, an action could write its section unchecked (AD-21). Fixed: `apply_effects` records the owners it ran in `ctx.effect_owners_run`, and only those are exempt; test added. |
| 3 | Two different types named `EffectTable` | low | patch | `check.py`'s mapping vs `context.py`'s dataclass invite wrong wiring. The mapping alias was renamed `EffectHandlers`. |
| 4 | Content error paths say `effects[1].params.text`, not the flat YAML path | low | patch | `game_texts` now skips the `params` segment of an `EffectRef`. |
| 5 | Fixed-cost fact only tested at 0 kr | medium | patch | Pre-verified gap; test of `−100 kr i mnd.` after E-006 added. |
| 6 | The source-for-amounts rule lost its test when it moved | low | patch | Pre-verified gap; content check test added. |
| 7 | The one-effect-per-key rule tested only for `money` | low | patch | Pre-verified gap; parametrized over money, monthly cost and a flag. |
| 8 | E2e doesn't prove a locked tap sends nothing; no paid choice end to end | low | patch | No-POST check added. The paid choice is covered over HTTP (`test_an_event_choice_pays_records_and_shows_the_result`). |
| 9 | Fingerprint includes ParamModel defaults | medium | defer | `canonical()` walks every model field; true for every content model since Story 1.x, not only effects. Matters once v1 is frozen (#126). |
| 10 | `{nickname}` in a result heading, marker or flag text isn't rendered | low | defer | `render_result` uses `option.result` raw, as for the gift before 2.5. |
| 11 | Kernel names `life`'s chip and line kinds | low | reject | `ChipKind` is an API enum by design (spec Decisions); a new chip kind edits the contract anyway. |
| 12 | `is_free` treats untyped effects as free | low | reject | Only read after `typed_effects` succeeded in `check_item`; fixtures aren't checked content. |
| 13 | `EffectRef` accepts a nested `params` form | low | reject | Content uses the flat form; the mixed form fails loudly. |
| 14 | Stored event version isn't checked against the library | low | reject | Story 2.6's selection writes it from the pinned library; no other writer. |
| 15 | A stored id that isn't a regular event gives a 500 | false | reject | Loud failure on a state no code path writes is correct. |
| 16 | `flag_clear` on an unset flag still shows its text | low | reject | Event gating (`requires_flags`) is Story 2.6's selection; not reachable now. |
| 17 | Spec says 24 options, code has 25; status mismatch | low | reject | Fix edits this spec (frozen block); noted for the human. Sprint status is synced at the end. |
| 18 | E-007 heading and flag text say the same thing | low | reject | Draft texts; the group polishes wording. |
| 19 | Locked option with no «Mangler» reason | false | reject | After fix 1, locked means cost > max(current, 0), so the missing amount is > 0. |
| 20 | Event text placeholders other than `{nickname}` left literal | low | reject | No event uses one; adding a check is new guard code. |
| 21 | Double tap on two options moves «Lagrer …» | false | reject | React flushes discrete events, so `pending` is true before the second tap (same as GiftScreen). |
| 22 | Scene dims the whole scene, not "the glass only" | low | reject | The reading is recorded in Implementation Notes and matches DESIGN «Scene». |

## Design Notes

Effects are data plus a registered handler, so a later slice (`work`, `credit`) adds a kind without touching `life` or the kernel. `possible` runs on the state before the option for every effect, then `apply` runs in order, so an option never half-applies. Every result line keeps its cause key, so the cause-link test and Epic 9's «Hvorfor?» read the same data.

## Verification

**Commands:**
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache` -- expected: clean.
- `cd backend && uv run python -m app.cli content check` -- expected: exit 0.
- `cd backend && uv run pytest` (compose db up, `APP_ENV=ci`) -- expected: all pass.
- `cd frontend && npm run lint && npm run lint:selftest && npm run format:check && npm run stylelint && npm run typecheck && npm run tokens:check && npm run api:check && npm test` -- expected: clean.
- `docker compose up -d --build --wait && cd frontend && npx playwright test e2e/event.spec.ts e2e/gift.spec.ts` -- expected: pass.
