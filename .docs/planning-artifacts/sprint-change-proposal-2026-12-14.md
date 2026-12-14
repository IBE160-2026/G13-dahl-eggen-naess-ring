---
title: Sprint Change Proposal, V2 AI game master (the hybrid model)
date: 2026-12-14
status: approved
approved_by: Dahl
approved: 2026-12-14
scope: major
mode: batch
trigger: group decision 2026-12-14; design note v2-ai-game-master-2026-12-14.md (PR #589)
branch: v2/ai-spillmester (integration branch; merged to main only when Epic 11 works)
---

# Sprint Change Proposal: V2 AI game master

## 1. Issue summary

**Problem.** The group wants to build "AI as game master" now, with the hybrid model from the design note: the AI picks the month's event among those the engine finds eligible and rewrites its text, and the library and the engine still decide every choice, effect and amount. The model is Claude Haiku 5.5 (`claude-haiku-5-5`). Today the plan says the opposite: the PRD puts the AI in V2 (§1, §4.3), version one never uses AI (§4.2), F5 is moved to V2 (A-26), and no epic or story covers it. The spine's scope is "MVP (stage one, no AI)" and the AI is a Deferred row.

**Discovery.** Decided by the group on 2026-12-14, after the design note was written (PR #589, branch `docs/v2-ai-spillmester`). No story revealed it. Type: **new requirement from the stakeholders** (planned V2 scope brought forward), not a failed approach.

**Timing (decided 2026-12-14, this workflow).** Epic 11 is built **in parallel with the rest of Epic 10, with the AI off**. The playtest's content freeze and environment must not move.

**Where the work happens (decided by Dahl 2026-12-14, after approval).** All of V2 is built on its own integration branch, `v2/ai-spillmester`, made from `main`. Every Epic 11 story has its own branch from it and a PR into it (`--base v2/ai-spillmester`), so each story stays a reviewed PR and CI runs on it (`ci.yml` runs on every pull request). The planning changes in this proposal (PRD, spine, UX, epics) go on the same branch. `main` gets V2 in one PR, only when Epic 11 works. That PR is open as a draft from the start, so the examiner can follow the work. **The goal is to be done before the delivery (about 17-19 Dec 2026). If V2 isn't done by then, it stays on the branch and in the draft PR as work in progress, and the delivered game on `main` is the MVP without AI.**

**Evidence.**
- PRD `prd.md` §1 ("Next (V2)"), §4.2 ("use AI anywhere"), §4.3 (first row), §7.3 (F5, F6, "F5 moves to V2"), §9 (A-26), NFR-3 (player information items 7 and 8).
- PRD `addendum.md`, "Ready for V2: AI as game master", points 1-6: the MVP's seams.
- Spine AD-7 ("One item at a time": the same check for generated items), AD-8 ("Propose, then check", `source: generated`), AD-5 (JSONB room), Deferred row "V2: storing generated content".
- The code has the seams the note relies on: `StoredItem.source` is `Literal["library"]` (`backend/app/shared/engine/selection.py:160`), `_drawn_event` proposes then checks then draws (`selection.py:517`), and `check_item` exists in `shared/content/check.py`.
- The Claude facts in the note were checked against the Claude API reference (cached 2026-11-03): model id, $0.10 / $0.50 per million tokens for prompts up to 100K, effort default `medium`, thinking can be turned off at effort `high` or below, refusals have no server-side fallback, structured outputs are supported, prompt cache minimum 512 tokens.

## 2. Impact analysis

### Checklist record

| Item | Status | Finding |
|---|---|---|
| 1.1 Trigger | [x] | No story; group decision and design note (PR #589) |
| 1.2 Problem | [x] | New stakeholder requirement: V2 scope brought forward |
| 1.3 Evidence | [x] | Section 1 |
| 2.1 Current epic | [x] | Epic 10 can finish as planned, if Epic 11 never changes content v1, the playtest settings or the state shape of running playthroughs |
| 2.2 Epic changes | [!] | Add **Epic 11: AI-spillmesteren**, 7 stories |
| 2.3 Remaining epics | [x] | No planned epic after 10; Epics 1-9 are done and unchanged |
| 2.4 Obsolete or new | [x] | None obsolete; one new (Epic 11) |
| 2.5 Order | [x] | Epic 10 keeps priority; Epic 11 runs beside it with guards (Section 3) |
| 3.1 PRD | [!] | Additive: a new §5.17 with FR-59 to FR-63, edits to §4.3, §7.3, §8, §9, NFR-3, NFR-5, NFR-6, NFR-10; MVP unchanged |
| 3.2 Architecture | [!] | New AD-22; edits to the frontmatter, AD-8, AD-14, Stack, Capability map, Deferred |
| 3.3 UX | [!] | Screen 12 (Event): the bridge line and rewritten texts; player information line |
| 3.4 Other | [!] | `.env.example`, README, `sprint-status.yaml`, the design note itself (three corrections) |
| 4.1 Direct adjustment | Viable | Effort medium, risk low to medium |
| 4.2 Rollback | Not viable | Nothing built needs undoing |
| 4.3 MVP review | Not needed | The MVP's scope and goals are unchanged |
| 4.4 Path | [x] | Direct adjustment: a new epic and additive edits to the sources |

### Epic impact

- **Epics 1-9:** done, unchanged.
- **Epic 10 (in progress):** unchanged. The guards in Section 3 make sure Epic 11 doesn't touch what 10.3, 10.4 and 10.6 depend on.
- **Epic 11 (new):** builds the hybrid model in seven stories. Stories 11.1 to 11.5 use no real AI: a fake adapter stands in for the provider. 11.6 adds the real Claude adapter, available in `local` only. 11.7 runs the quality set and records the group's decisions for switching the AI on outside `local`.

### Story impact

No existing story changes. Seven new stories (Section 4.5).

### Artifact conflicts

- **PRD:** version one stays without AI (§4.2 holds for v1 and the playtest). V2's AI gets its own section and FRs, so the trace from plan to code stays visible. F5 comes back from V2 into Epic 11.
- **Spine:** the scope widens from "no AI" to "no AI in the MVP, plus V2's AI game master, off by default". One new AD fixes where the AI lives, how its pick enters the engine without breaking AD-1, AD-4 and AD-6, and how it is switched off.
- **UX:** one screen gains an optional line. No new tokens or components.

### Technical impact

- **Engine (kernel):** `StoredItem` gains the `generated` variant (base, text, bridge, generator), the selection step takes an optional proposal for the drawn event, and the view reads the variant's text. Additive: documents already stored keep their shape.
- **Determinism (AD-6) and replay:** the AI's pick is an *input* to the continue action, recorded with it in the `action_log`, never a result the engine fetches. A replay reads the recorded input, so it gives the same state with the AI switched off. When the pick is kept, the `selection:event` draw isn't made; draws are keyed by `(seed, month, key)`, so no other draw moves.
- **The one pipeline (AD-4):** the background job writes only to its own `prepared_variants` table, never to the playthrough row. The pipeline reads the prepared variant for the month it opens and hands it to the engine. Nothing else writes game state.
- **Speed (NFR-10):** the AI is never called in a request's path. The month timing gate is unchanged.
- **Cost (NFR-5):** about 20 calls in a life, one per active month with a drawn event (FR-46a: 4 active months a year, 5 years), not the note's "about 50". With the note's 3,000 tokens in and 1,000 out per call, a life costs about $0.016 and a test round of 30 lives about $0.50. The examiner's local run costs nothing: with no key, the AI is off (NFR-6).
- **Privacy (NFR-3):** a new processor, once the AI is switched on outside `local`. The AI gets a summary with no email, no nickname, no account id and no free text.
- **CI:** no real AI call in CI. The AI-off path is today's test suite, and the fake adapter tests F5.

## 3. Recommended approach

**Selected path: Option 1, direct adjustment.** Add Epic 11 and make additive edits to the PRD, the spine and the UX. Nothing is rolled back and the MVP's scope is unchanged.

**Why:**
- The MVP was built to make this cheap (PRD addendum "Ready for V2"; AD-7, AD-8). The seams exist in the code.
- The hybrid model keeps every rule the engine guards (NFR-4) where it is: the AI writes text, not mechanics.
- A fake adapter through 11.5 lets the whole mechanism be built and tested with no key, no cost and no new processor.
- Additive PRD edits keep one PRD as the source of truth, instead of a second PRD version. **This differs from the note's §11.6** ("a new PRD version"), and the note is corrected in the same PR (Section 4.6).

**Guards (the price of building in parallel).** With the integration branch, nothing of V2 reaches `main` or a hosted environment before the final merge, and #568 says there is no playtest before the delivery. The guards still apply to the code, so the final merge is safe:
1. Epic 11 changes nothing under `content/library/v1/` or `content/config/v1/`. Test content goes in `test-v1`.
2. `ai_enabled` is `false` by default, and the settings refuse `true` outside `local` until Story 11.7 records the group's switch-on decisions. The playtest environment can't turn it on by mistake.
3. No `STATE_SCHEMA` step unless a story needs one. The `generated` variant is a new member of the stored item's union, so documents already stored load unchanged.
4. `main` is merged into `v2/ai-spillmester` regularly, at least after each Epic 11 story, so the final PR has no surprises.

**Effort:** medium, about seven stories, the size of Epic 9.
**Risk:** low to medium. The main risks are touching the selection step during a running playtest (guard 3, plus the existing replay and seeded-run checks) and text quality (11.7 decides before any player sees it).
**Timeline:** Epic 10 isn't delayed. The AI isn't switched on for players before 11.7 and the privacy work in OQ-19.

## 4. Detailed change proposals

All edits are additive unless marked. The group applies them in one documentation PR, `Docs: V2 AI game master in PRD, spine, UX and epics (correct course 2026-12-14)`, on top of PR #589.

### 4.1 PRD (`prds/prd-IBE160-G13-2026-10-22/prd.md`)

**P1. Frontmatter and status.**

OLD: `updated: 2026-11-29`
NEW: `updated: 2026-12-14`

Add to §0 **Status**, after its first paragraph:

> **V2 amendment (2026-12-14):** §5.17 adds the AI game master (FR-59 to FR-63), built in Epic 11 with the AI off by default. Version one, as described in the rest of this PRD and played in the playtest, has no AI (§4.2).

Rationale: one PRD stays the source; the amendment is marked so nobody reads it as MVP scope.

**P2. §4.3, first row.**

OLD:
`| AI as the game master: choosing and writing events and messages, including invitations, within the MVP's schemas, and AI checks | V2, after the base works. The engine still decides every amount (addendum "Ready for V2") |`

NEW:
`| AI as the game master, the hybrid model: the AI picks the month's drawn event among the eligible ones and rewrites its text, with an optional bridge line; the library and engine decide every choice, effect and amount | V2, being built in Epic 11 with the AI off by default (§5.17, FR-59 to FR-63). Design: architecture/v2-ai-game-master-2026-12-14.md |`
`| AI writing new events, messages or invitations of its own, and AI help for authors | Later. Not in Epic 11: generated mechanics would skip the schema gate's authors and text approval (NFR-4) |`

The moped insurance row stays as it is ("V2, with the AI as game master"); Epic 11 doesn't build it.

**P3. New §5.17 "AI game master (V2)"**, after §5.16 and before §6:

> ### 5.17 AI game master (V2)
>
> **Description:** In V2 the AI acts as game master for the month's drawn event: it picks which eligible event arrives and tells it in the player's story. The AI chooses and tells; the library and the engine decide. Every choice, effect, price, amount and cause link comes from the library item the AI picked. The AI is off by default, and the game is whole without it (F6). Built in Epic 11. Design: `architecture/v2-ai-game-master-2026-12-14.md`.
>
> #### FR-59: The AI picks the drawn event
>
> In an active month whose event is drawn (FR-46b), the AI may propose which eligible event arrives. Realizes UJ-3, UJ-5.
>
> **Consequences (testable):**
> - The AI proposes only among the drawn candidates the engine finds eligible. Crisis events, the card warning, follow-ups and offers are never proposed by the AI and never overridden (FR-46c's order holds).
> - The engine checks the proposal when the month opens, with the same eligibility check as any candidate. A proposal that is no longer eligible is dropped, and the seed draw decides as in the MVP.
> - The proposal is prepared in the background during the month before, never while the player waits (NFR-10).
>
> #### FR-60: The AI tells the event
>
> The AI may rewrite the picked event's text and option labels so that they fit the player's story, and may add one short bridge line.
>
> **Consequences (testable):**
> - The options keep their number, ids and order. Results, the ledger, cause links, "Hvorfor?" and the ending read the library item, never the rewritten text.
> - Every amount in a rewritten text comes from the original's placeholders (AD-13). The nickname appears only as a placeholder the server fills in.
> - The bridge line is at most one sentence, has no amount and changes nothing in the game.
> - Rewritten texts follow NFR-8.
>
> #### FR-61: Check every generated variant, and fall back to the library
>
> A generated variant reaches the player only if it passes every check; otherwise the library item arrives. Realizes F5.
>
> **Consequences (testable):**
> - The checks: the picked id was a candidate; same options in the same order; no mechanical field; only the original's placeholders and no digit outside them; the single-item schema check (AD-7); length limits; a content filter for NFR-8's banned words and topics.
> - A refusal by the model, a timeout, an error, a failed check, a spent budget or a provider that is down gives the library event as in the MVP, never a blank screen, and is logged with a reason code and no player data.
>
> #### FR-62: Stored, not generated again
>
> What arrived is stored with the playthrough (FR-12). A reload, a retry, another device or a replay shows the same event and text and never asks the AI again. The stored item points to its library base item and records the model and prompt version. Prepared variants that never arrived are deleted with the playthrough, and after the month they were made for.
>
> #### FR-63: Off switch, budget and the AI's data
>
> **Consequences (testable):**
> - The AI is off by default, and off whenever its key is missing (NFR-6). Switched off, the game behaves exactly as the MVP.
> - Each playthrough has a budget of AI calls (configuration). When it is spent, the rest of the life runs on the library.
> - The AI gets a summary of the player's story: age, goal, a few derived facts in words, the last few events and chosen options, and the candidates. Never the email address, the nickname, the account id, network addresses or free text (NFR-3).
> - The AI is switched on outside `local` only after the group has closed OQ-17 to OQ-20.

**P4. NFR-3, player information items 7 and 8.**

OLD (item 8): `8. **What isn't done:** no marketing, no sharing with others, no AI, and no analytics, advertising, or tracking.`

NEW: `8. **What isn't done:** no marketing, no sharing with others, and no analytics, advertising, or tracking. While the AI game master is off (FR-63), no AI. Before it is switched on outside local, item 7 names the AI provider and item 8 says what the AI receives (FR-63) and that it never receives the email address or the nickname.`

Add after **Scope of the privacy work**:

> **V2, the AI game master:** the AI provider is a new service that handles game data. It is added to item 7, its terms and data processing agreement are checked, and the privacy review (#24) covers it, before the AI is switched on outside `local` (FR-63, OQ-19).

**P5. NFR-5, add:** `In V2 the AI game master has a call budget per playthrough (FR-63). With Claude Haiku 5.5 a whole life is about 20 calls and costs a few cents; the examiner's local run makes no AI calls unless a key is set.`

**P6. NFR-6, add after the first paragraph's "local stand-in" sentence:** `The AI game master (FR-63) has no stand-in: with no key it is off, and the game runs on the library.`

**P7. NFR-10, add:** `The AI game master (FR-59) is never called while the player waits; its work is done in the background during the month before.`

**P8. §7.3.**

OLD: `- F5 moves to V2 (A-26).`
NEW: `- F5 applies from Epic 11 (FR-61), with the AI off by default. F6 holds for every build.`

**P9. §8, new rows** (Owner: team; Blocks: switching the AI on outside `local`, not building it):

| # | Question | Owner | Blocks |
|---|---|---|---|
| OQ-17 | Text approval: are FR-61's checks and the content filter enough, or may the AI rewrite only events the group marks as safe to rewrite? (note §11.1) | Team, Story 11.7 | AI on outside local |
| OQ-18 | Bridge lines on from the start, or after the rewrites have been followed for a while? (note §11.2) | Team, Story 11.7 | AI on outside local |
| OQ-19 | The provider (Anthropic API directly, or a reseller such as Runware) and its terms, data processing agreement and retention; NFR-3's items 7 and 8; the privacy review (#24) for a new processor serving minors (note §11.3, §11.5) | Team, before AI on outside local | AI on outside local |
| OQ-20 | The call budget per playthrough (note §11.4) | Team, Story 11.7 | AI on outside local |

**P10. §9, A-26.**

OLD: `| A-26 | F5, the fallback when the AI fails, moves to V2 with the AI, because the MVP has no AI. Settled by the team 2026-11-22: AI comes in a later version (#39) | §7.3 |`
NEW: `| A-26 | F5, the fallback when the AI fails, moves to V2 with the AI, because the MVP has no AI. Settled by the team 2026-11-22: AI comes in a later version (#39). On 2026-12-14 the team decided to build V2's AI game master in Epic 11 (FR-61 realizes F5) | §7.3 |`

**P11. Addendum, "Ready for V2: AI as game master", add a closing line:** `**Built in Epic 11 (decided 2026-12-14):** the hybrid model in architecture/v2-ai-game-master-2026-12-14.md uses points 1-6 as they stand; PRD §5.17 holds the requirements.`

### 4.2 Architecture spine (`ARCHITECTURE-SPINE.md`)

**A1. Frontmatter.**

OLD: `scope: 'LifeMode MVP (stage one, no AI): Python backend, ...`
NEW: `scope: 'LifeMode MVP (stage one, no AI), plus V2''s AI game master (AD-22, off by default, added 2026-12-14): Python backend, ...` (rest unchanged)

`updated: '2026-12-14'`; add `FR-59, FR-60, FR-61, FR-62, FR-63` to `binds`; add `../v2-ai-game-master-2026-12-14.md` to `sources`.

**A2. New AD-22**, after AD-21:

> ### AD-22 — The AI game master is one adapter in the shell, off by default
>
> - **Binds:** the `narrator` slice, the selection step, the pipeline, settings, CI; FR-59 to FR-63, F5, F6, NFR-3, NFR-5, NFR-6, NFR-8, NFR-10
> - **Prevents:** the engine waiting for or calling an AI (AD-1); an AI result that a replay can't reproduce (AD-6); a second writer of game state (AD-4); AI text setting an amount or an option (NFR-4); player data reaching the provider; the playtest switching the AI on by mistake.
> - **Rule:**
>   - **Where it lives:** the slice `narrator` (Epic 11) holds the adapter, the summary builder, the prompt, the background preparation and the `prepared_variants` table. It is the only code that talks to the AI provider. The kernel parts are the `generated` stored item (AD-8), the selection step's proposal input, the view's use of the variant's text, and `check_variant` in `shared/content/` beside `check_item` (AD-7).
>   - **Prepare, then propose:** after month *n* is committed, an after-commit hook in the shell starts the preparation of month *n+1* in the background (never in the request's path, NFR-10). It asks the engine for the drawn candidates on the saved state, sends the summary (FR-63), checks the answer (FR-61) and stores a passing variant in `prepared_variants`, keyed by playthrough and month. It never writes the playthrough row.
>   - **An input, not a fetch:** on continue, the pipeline reads the prepared variant for the month it opens and passes it to the engine as the drawn event's proposal. The engine keeps it only if it is eligible, and then doesn't make the `selection:event` draw; otherwise it draws as before. The proposal used is recorded with the action in the `action_log`, so a replay reads it and gives the same state with the adapter off. Nothing else about the action protocol changes: the client never sends a proposal (AD-2).
>   - **Provider call:** the official `anthropic` Python SDK, model `claude-haiku-5-5`, structured output (`output_config.format`) with a schema of text fields only, effort `low` set explicitly, the fixed instructions first and cached, a short timeout and few retries. A `refusal` stop reason, a timeout or any error counts as a failed check (FR-61).
>   - **Switch:** settings `ai_enabled` (default `false`), the key, the model, the timeout and `ai_calls_per_playthrough`. The settings refuse `ai_enabled=true` unless `app_env` is `local`, until Story 11.7 lifts the guard with the group's decisions (FR-63). With no key the AI is off (NFR-6).
>   - **Logs and tests:** failures are logged with a reason code, never with the summary or the text. CI never calls the provider: the AI-off path is the existing suite, and a fake adapter covers every failure kind (F5). The quality set (Story 11.7) runs by hand, outside CI.

**A3. AD-8, "Where it came from".**

OLD: `V2 adds \`source: generated\` with the item itself, so generated content is a new variant and nothing already stored changes shape.`
NEW: `V2 adds \`source: generated\` (AD-22): \`{source: generated, base: {id, version}, text: {body, options: [{id, label}]}, bridge, generator: {model, prompt_version}}\`. The engine reads \`base\` for every mechanic, and only the view reads \`text\` and \`bridge\`. It is a new variant, so nothing already stored changes shape. Only a drawn event can be generated; triggered items, follow-ups and messages stay \`library\`.`

**A4. AD-14, settings list:** add the AD-22 settings, and `ANTHROPIC_API_KEY` as an optional secret in `.env.example` (empty means off).

**A5. Stack, new row:** `| anthropic (Python SDK) | the current 1.x release at Story 11.6; exact pin in \`uv.lock\` |`

**A6. Capability map, new row:** `| AI game master (FR-59 to FR-63) | \`features/narrator\`; \`shared/engine\` (the generated variant, the selection step's proposal, the view's text), \`shared/content\` (\`check_variant\`) | AD-1, AD-4, AD-6, AD-7, AD-8, AD-22 |`

**A7. Deferred.**

OLD: `| V2: storing generated content with the playthrough | V2 | AD-5's JSONB state and AD-8's single selection step leave room; nothing is built now. The proposed hybrid model (the AI chooses and tells, the library and engine decide) is in [v2-ai-game-master-2026-12-14.md](../v2-ai-game-master-2026-12-14.md) |`
NEW: `| AI writing its own events or messages, and AI help for authors | Later | AD-22 covers the hybrid model only (Epic 11); generated mechanics would need their own AD |`

**A8. AD-21, slice table:** add `narrator` (Epic 11): the AI adapter, the summary, the prompt, the background preparation, `prepared_variants`.

### 4.3 UX (`EXPERIENCE.md`)

**U1. Screen 12 (Event), append to the row's description:** `V2 (Epic 11, FR-60): the event's title, text and option labels may be a rewritten variant, and an optional bridge line (one sentence, in the body text style) sits above the text. Layout, options, kroner and locking are unchanged; a screen reader reads the bridge line before the text.`

**U2. Player information (`/personvern`):** no change while the AI is off. Before it is switched on outside `local`, NFR-3 items 7 and 8 change (P4), and the page gets one line saying that event texts may be rewritten by an AI, and what the AI receives.

`DESIGN.md`: no change (no new tokens or components).

### 4.4 Epics (`epics.md`)

**E1. Overview, "Not in this breakdown".**

OLD: `F5 (AI fallback) is V2 (A-26).`
NEW: `F5 (AI fallback) is built in Epic 11 (FR-61), V2's AI game master, decided 2026-12-14.`

**E2. Slice table:** add `| \`narrator\` | 11 | The AI game master: adapter, summary, prompt, background preparation, prepared variants |`.

**E3. Requirements inventory:** a new block "AI game master (PRD 5.17)", FR-59 to FR-63, tier `V2`, epic 11, with the stories below. Add a tier row `| V2 | 11.1-11.7 |` to the tier table, with the note "V2 stories never block a v1 story".

**E4. Epic list, new entry:**

> ### Epic 11: AI-spillmesteren
> The AI picks the month's drawn event and tells it in the player's story, while the library and the engine decide every choice and amount. Built beside Epic 10 with the AI off by default; nothing reaches a player before Story 11.7.
> **FRs covered:** FR-59, FR-60, FR-61, FR-62, FR-63 (and F5)
> **Notes:** Design in `architecture/v2-ai-game-master-2026-12-14.md`; AD-22. Stories 11.1-11.5 use a fake adapter and need no key. Built on the integration branch `v2/ai-spillmester`: each story branches from it and its PR targets it; `main` gets Epic 11 in one PR when it works (draft PR open from the start). The guards in the correct-course proposal of 2026-12-14 apply.

### 4.5 Epic 11 stories (to add to `epics.md`)

| Story | Title | Tier | Slice | Blocked by |
|---|---|---|---|---|
| 11.1 | Show a stored event in rewritten words | V2 | `shared` (engine: stored item, view) | — |
| 11.2 | Let a prepared pick decide the drawn event | V2 | `shared` (engine: selection, pipeline, action log) | 11.1 |
| 11.3 | Check a rewritten event against its original | V2 | `shared` (content) + `narrator` | 11.1 |
| 11.4 | Prepare next month's event in the background | V2 | `narrator` | 11.2, 11.3 |
| 11.5 | Get the library event whenever the AI fails | V2 | `narrator` | 11.4 |
| 11.6 | Ask Claude Haiku 5.5 for the pick and the words | V2 | `narrator` | 11.5 |
| 11.7 | Read the AI's answers and decide on switching it on | V2 | `— (quality set and decisions)` | 11.6 |

**Story 11.1: Show a stored event in rewritten words.** *As a player, I want the month's event told in words that fit my story, so that the game feels like my life (FR-60, FR-62).*
- **Given** a selection holding a `generated` item **when** the view is built **then** the title, text and option labels come from `text`, the bridge line is shown above the text, and every placeholder is formatted by the engine (AD-13).
- **And** choosing an option gives exactly the results, ledger rows, cause links and «Hvorfor?» of the `base` library item; a test compares the two item by item.
- **And** a document with only `library` items loads and plays unchanged, with no `STATE_SCHEMA` step (guard 3).

**Story 11.2: Let a prepared pick decide the drawn event.** *As the team, I want the engine to take a prepared pick as a proposal, so that the AI never decides what's eligible (FR-59, FR-62, AD-8, AD-22).*
- **Given** a proposal for the month that opens **when** it is among the eligible drawn candidates **then** it arrives and no `selection:event` draw is made; **otherwise** the seed draw decides.
- **And** a crisis, card warning or due follow-up always wins over a proposal (FR-46c).
- **And** the proposal used is recorded with the continue action, and a replay with no adapter gives the same state.

**Story 11.3: Check a rewritten event against its original.** *As the team, I want every generated variant checked before it is stored, so that a player never sees a wrong or unsafe text (FR-61).*
- `check_variant(variant, base, library)`: the candidate id, same option ids in order, text fields only, only the base's placeholders and no digit outside them, length limits, the NFR-8 word and topic filter, then `check_item` (AD-7).
- Each failure kind has a test and a reason code.

**Story 11.4: Prepare next month's event in the background.** *As a player, I want the AI's work done before I press «Fortsett», so that the game is as fast as without it (FR-59, FR-63, NFR-10).*
- An after-commit hook prepares month *n+1* with the fake adapter, stores a passing variant in `prepared_variants` (with its migration), and never writes the playthrough row (AD-4).
- The summary holds no email, nickname, account id or free text; a test checks the summary's fields.
- The settings switch (off by default, refused outside `local`), the per-playthrough call budget, and deleting prepared variants with the playthrough and after their month.
- The month timing gate is unchanged.

**Story 11.5: Get the library event whenever the AI fails.** *As a player, I want an ordinary event when the AI fails, never a blank screen (F5, F6, FR-61).*
- A fake adapter returns each bad answer (wrong id, extra option, a digit outside a placeholder, unknown placeholder, too long, a filtered word, refusal, timeout, error, budget spent), and each test sees the library event arrive.
- The whole existing suite passes with the AI off (F6).

**Story 11.6: Ask Claude Haiku 5.5 for the pick and the words.** *As the team, I want the real adapter, so that we can try the AI locally (FR-63, NFR-5, NFR-6).*
- The `anthropic` SDK, `claude-haiku-5-5`, structured output with text fields only, effort `low`, cached fixed instructions, a short timeout; a `refusal` is a failed check.
- Works only in `local` with a key; `.env.example` and the README say how, and that with no key the AI is off.
- No real call in CI.

**Story 11.7: Read the AI's answers and decide on switching it on.** *As the team, I want to read what the AI writes before any player does, so that we decide on evidence (OQ-17 to OQ-20).*
- A fixed quality set of game states, run by hand (`python -m app.cli narrator quality`), with its cost shown before it runs. The group reads the answers.
- The group records its decisions on OQ-17, OQ-18 and OQ-20, and the state of OQ-19, in the PRD. Only then is the `local`-only guard lifted, in the same PR, for the environments the group names.

### 4.6 Other artifacts

- **Design note `v2-ai-game-master-2026-12-14.md`:** status `proposal` → `accepted (correct course 2026-12-14)`. §8: "a life of about 50 calls" → "about 20 calls (one per active month with a drawn event, FR-46a)", and the costs to match. §8: thinking can be turned off at effort `low` (checked 2026-12-14); whether to turn it off is decided with the quality set. §9: `shared/ai/` → the `narrator` slice (AD-21, AD-22). §11.6: "a new PRD version" → "PRD §5.17 and AD-22 (correct course 2026-12-14)".
- **`sprint-status.yaml`:** add `epic-11: backlog`, the seven stories as `backlog`, `epic-11-retrospective: optional`.
- **`.env.example` and README:** from Story 11.6.
- **GitHub:** Epic 11's stories are assigned by the group (they choose who takes what).

## 5. Implementation handoff

**Scope: Major in kind** (new FRs, a new AD, a new epic), but specified in full here, so the PM and Architect step is a review of this document's edits, not new design.

| Role | Who | Does |
|---|---|---|
| PM and Architect | The group, Dahl as reviewer | Approve this proposal; apply 4.1-4.4 and 4.6 in one docs PR into `v2/ai-spillmester` (#590), after #589 is merged there; check P3 and A2 word by word |
| Scrum master / PO | The group | Run `bmad-sprint-planning` to add Epic 11 to `sprint-status.yaml`; assign the stories |
| Developer | Whoever takes each story | `bmad-build` per story, on its own branch from `v2/ai-spillmester`, PR with `--base v2/ai-spillmester`, `Story 11.N:` titles, with the guards in Section 3 |

**Success criteria:**
- The PRD, spine, UX and epics agree on FR-59 to FR-63 and AD-22, and the docs PR is merged.
- Stories 11.1-11.5 are merged with the AI off by default, the existing suite green (F6), and the F5 tests green.
- Epic 10 and `main` aren't disturbed: no V2 commit reaches `main` before the final PR, no change to `content/*/v1`, and the AI can't be on outside `local`.
- The final PR from `v2/ai-spillmester` to `main` is merged only when 11.1-11.6 are merged into the branch, CI is green on it, and it is reviewed. The goal is before the delivery; if not, the draft PR shows the state of the work.
- No player sees AI text before Story 11.7's decisions and OQ-19 are recorded.
