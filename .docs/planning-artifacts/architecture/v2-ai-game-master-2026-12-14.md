---
name: 'LifeMode V2: AI game master, the hybrid model'
type: design-note
status: proposal
created: '2026-12-14'
scope: 'V2 only. Nothing here is built in the MVP, and the MVP stays playable with zero AI calls (F6).'
builds_on:
  - ARCHITECTURE-SPINE.md (AD-5, AD-6, AD-7, AD-8, AD-13)
  - ../../prds/prd-IBE160-G13-2026-10-22/prd.md (§4.3, F5, F6, NFR-3, NFR-5, NFR-8, NFR-10)
  - ../../prds/prd-IBE160-G13-2026-10-22/addendum.md ("Ready for V2: AI as game master")
  - ../../briefs/brief-Ibe160-prosjektmappe-2026-09-17/addendum.md ("AI Safety & Content Moderation")
---

# V2: AI game master, the hybrid model

## 1. Why this note

The PRD puts "AI as the game master" in V2 (§4.3), and the PRD addendum lists what the MVP does to keep that cheap ("Ready for V2"). This note picks one way to do it, so V2 starts from a decision and not a blank page.

The question was how much the AI should decide. We looked at two levels:

- **Level 1, the AI as director:** it picks which pre-written event arrives, based on the player's story so far. Every text the player sees is already approved.
- **Level 2, the AI as author:** it writes new events, including new choices and effects.

Level 1 is safe but changes only the order of things. Level 2 is the most dynamic, but a new choice or effect from the AI could break the rules the engine guards (NFR-4) and would skip the group's text approval. We choose a mix.

## 2. The hybrid model in one sentence

**The AI chooses and tells; the library and the engine decide.** The AI picks the month's event among those the engine finds eligible, rewrites its text so it fits the player's story, and may add a short bridge line. The choices, effects, amounts and cause links always come from the library item it rewrites.

| Part of a month | Who decides | Why |
|---|---|---|
| Which events are eligible (age, flags, rule 10, affordability) | Engine | Already the eligibility check in AD-8 |
| Crisis events and other triggered items (rule 8, offers, follow-ups) | Engine | Triggers are rules, not story; the AI never overrides them |
| Which eligible drawn event arrives | **AI**, as a proposal the engine checks | Where most of the felt dynamics come from |
| The event's text, and an optional bridge line | **AI**, checked against the original | Makes the month read as part of the player's story |
| The choices (count and ids), effects, prices, amounts | Library and config | NFR-4: the AI never sets an amount |
| Results, cause links, the ending screen | Engine, from the library item | The ending explains choices by the original's mechanics |

A fourth role sits outside the running game: **the AI as authoring assistant.** The group uses it to draft new library events, and they go through the normal schema gate and text approval by PR. The library grows faster, and no unreviewed mechanics reach a player.

## 3. A month with the hybrid model

The AI call never happens while the player waits on "Continue". It runs in the background during month *n* and prepares month *n+1*.

1. **Month *n* is saved** as today (AD-4). The shell then starts a background job for month *n+1*.
2. **The shell asks the engine for the candidates.** Eligibility is checked in the same pure function the selection step uses, on the saved state. That is a best guess, since the month's end can still change flags and balances; the final check comes in step 6. A month with a triggered event (a crisis, for example) needs no AI call for the event.
3. **The shell sends the AI a summary, not the state.** The summary holds the age, the goal, a few derived facts in words ("card balance rising for three months", "has said no to friends twice"), the last few events' ids and chosen options, and the eligible candidates' ids and short descriptions. It holds no email, no nickname and no account id (§7).
4. **The AI answers in a fixed schema** (structured output): the chosen candidate id, the rewritten event text and option labels, and an optional bridge line.
5. **The shell checks the answer** (§4). If it passes, the shell stores it as a *prepared variant* for month *n+1*. If not, it stores nothing.
6. **Month *n+1* opens** when the player presses "Continue". The AI's pick reaches the engine as a proposal. The selection step checks it like any other candidate. If it is still eligible, it arrives with the stored variant; if not, the ordinary seed draw decides, as in the MVP.
7. **What arrived is stored with the playthrough** (AD-8, FR-12). A reload, a retry or a replay reads it and never asks the AI again.

The engine stays pure (AD-1): it never calls the AI and never waits for it. The AI's pick reaches the engine as data the shell stored, like any other input.

## 4. Checking a generated variant

A variant passes only if every check passes. Most are mechanical.

**Against the original library item:**

- The chosen id is one of the candidates the engine sent, and still eligible when the month opens.
- Same number of options, the same option ids in the same order. The AI rewrites the labels and cannot add, remove or reorder options.
- No mechanical field is present in the answer. The schema the AI answers in has text fields only, so effects, prices and flags can't be written at all.
- The text uses only the placeholders the original uses (AD-13's `params`, such as the amount or the month), and every amount in the text comes from a placeholder. A digit outside a placeholder fails the check. This keeps "the engine decides every amount" true for what the player reads, too.

**The existing schema gate (AD-7):**

- The rewritten item goes through `check_item` in `shared/content/check.py`, the same single-item check the loader and the content check use, as AD-7 already plans for V2. That includes the year and month-name rule.

**Text rules:**

- Length limits per field, close to the original's length.
- A content filter before display (brief addendum, safety principle 3): banned words and topics from NFR-8, and a moderation check.
- The nickname appears only as a placeholder the server fills in (§7).

**The bridge line:** at most one short sentence, no placeholder for amounts, the same text rules. It is shown above the event text and has no effect on anything.

## 5. What is stored

AD-8 already gives each stored item `source: library` with its id and version, and reserves `source: generated` for V2. The hybrid model stores a generated variant that points to its base item (the event and texts below are an illustration):

```yaml
selection:
  month: 27
  event:
    source: generated
    base: {id: E-041, version: 3}   # mechanics, results and cause links come from here
    text:                            # what the player reads
      body: "Etter mopedkjøpet er kontoen tynn, og nå spør Emma om du blir med til Berlin. Turen koster {amount}."
      options:
        - {id: yes, label: "Bli med, det ordner seg"}
        - {id: no,  label: "Si nei og bli hjemme"}
    bridge: "Det har vært en lang høst."
    generator: {model: "<model id>", prompt_version: 1}
```

Everything the engine computes reads `base`. Only the player view's texts read `text` and `bridge`. Replay, the ending screen and the tests therefore behave as if the library item had arrived. `generator` records which model and prompt produced the variant, for debugging; it changes nothing in the game.

Prepared variants that never arrived (the player ended the life, or the pick was no longer eligible) are deleted with the playthrough or after a short time. They are never shown.

The state schema grows by one variant of the stored item. AD-5's JSONB state already leaves room (spine, "Deferred": "V2: storing generated content with the playthrough").

## 6. When something fails

| Failure | What the player gets |
|---|---|
| The AI call times out or fails | The seed draw and the library text, as in the MVP |
| The answer breaks a check in §4 | The same; the failure is logged without player data |
| The AI's pick is not eligible when the month opens | The seed draw decides; the variant is dropped |
| Cost limit for the playthrough reached | No more AI calls; the rest of the life runs on the library |
| The AI provider is down | The game runs as the MVP does |

This is F5: an invalid, malformed or unsafe AI event gives a pre-written event, never a blank screen. F6 holds unchanged: a whole life can be played with zero AI calls, and the CI keeps testing that path.

## 7. Privacy and safety

The players are 15 to 20, so these are conditions for V2 and not nice-to-haves.

- **A new processor.** The AI provider becomes a service that handles game data. NFR-3's player information lists every such service, so the list and the privacy text must be updated before V2 goes live, and the privacy review (PRD §4.3, #24) must cover it.
- **Data minimization.** The AI gets the summary in §3 and nothing else: no email, no nickname, no account id, no free text from the player.
- **The nickname stays home.** Generated text uses a placeholder for the nickname, which the server fills in (PRD addendum, "Ready for V2", point 6).
- **No free text from the player to the AI.** The player only picks options, as in the MVP (brief addendum, safety principle 2).
- **Filter before display, not after** (safety principle 3), with the fallback in §6.
- **No one reads individual players' sessions** (safety principle 4). Quality is followed through check failures and aggregates.
- **Tone (NFR-8).** The AI's instructions repeat NFR-8's rules, and the content filter enforces the hard ones.

## 8. Cost and speed

- **Speed (NFR-10).** The call runs in the background during the month before (§3), so "Continue" is as fast as in the MVP. The month timing gate in CI is unchanged, because the engine path doesn't call the AI.
- **Cost (NFR-5).** One call per active month without a triggered event, about 60 months a life at most. Each playthrough gets a token budget. When it is spent, the rest of the life runs on the library (§6).
- **The model: Claude Haiku 5.5** (`claude-haiku-5-5`), *decided by the group 2026-12-14*. Rewriting a short event text is a small task, and Haiku is the cheapest Claude model: $0.10 per million input tokens and $0.50 per million output tokens (Anthropic's list price, November 2026). With about 3,000 tokens in and 1,000 out per call, a life of about 50 calls costs about $0.03, and a test round of 30 lives about $1. The quality set (§10) confirms the choice before the AI is switched on outside `local`; if Haiku falls short there, the group picks again.
- **Model settings.** Effort `low`, set explicitly, since Haiku 5.5's default is `medium`. Whether thinking is turned off at that level is decided with the quality set. Haiku 5.5 has no server-side fallback when it refuses a request, so a refusal counts as a failed check, and the library is used (§6).
- **Caching.** The AI's instructions and the description of the rules are the same for every call, so they are sent first and cached; only the summary and the candidates change.

## 9. What changes in the code

Mostly additions; the MVP paths stay.

| Where | Change |
|---|---|
| Shell, new `shared/ai/` | The adapter: builds the summary, calls the provider with structured output, runs the checks in §4, stores the prepared variant. The only module that talks to the AI provider |
| Shell, background job | Prepares month *n+1* after month *n* is saved |
| `shared/engine/selection.py` | Reads the prepared pick as a proposal and keeps it only if it is eligible. Proposers still never draw (AD-8) |
| `shared/engine/state.py` | The `source: generated` variant with `base`, `text`, `bridge` and `generator` (§5), one `STATE_SCHEMA` step |
| `shared/engine/view.py` and text formatting | Use `text` and `bridge` when the stored item is generated, `base`'s library text otherwise |
| `shared/content/check.py` | No change to `check_item`; a new check that compares a variant with its base (§4) |
| `shared/persistence/` | Storage for prepared variants, with a migration |
| Settings | Provider key, model, timeout, token budget per playthrough, and an off switch. Off is the default in `local` and `ci` |

## 10. Tests

- **F6, the AI off:** the existing tests are the AI-off path and stay green unchanged.
- **F5, the AI wrong:** a fake adapter returns each kind of bad answer (wrong id, an extra option, a digit outside a placeholder, an unknown placeholder, too long, a filtered word, a timeout), and each test checks that the library event arrives.
- **The AI right:** a fake adapter returns a fixed valid variant, and the tests check that the view shows its text while results, the ledger and the ending match the base item exactly.
- **Replay:** a playthrough with stored variants replays with the adapter switched off and gives the same state.
- **Quality, outside CI:** a fixed set of game states is sent to the real model now and then, and the group reads the answers. This set is also how the model is chosen (§8).

## 11. Decisions for the group before V2 is built

1. **Text approval.** Today every game text is approved by PR. Rewritten texts can't be. Is the check in §4 plus the content filter enough, or should the AI only be allowed to rewrite items the group has marked as safe to rewrite?
2. **Bridge lines:** on from the start, or after the rewrites have been followed for a while?
3. **Privacy:** the update to NFR-3's player information and the privacy review (#24) for a new processor serving minors.
4. **Budget:** the cost limit per playthrough, and what that means for the "low cost" goal in NFR-5. With Haiku 5.5 (§8) a whole life costs about $0.03, so the limit is mostly a guard against errors.
5. **Provider:** the Anthropic API directly, or a reseller such as Runware. A reseller adds a second processor of the players' data to NFR-3's list, and Runware's zero data retention doesn't cover Claude text models (its own pages, 2026-12-14). Either way, the terms and the data processing agreement are checked before the AI is switched on outside `local`.
6. **Process:** V2 starts with a new PRD version and an AD in the spine for the AI adapter (this note is the input), and then epics and stories, as the MVP did.

## 12. Trace

| Topic | Source |
|---|---|
| AI as game master is V2 | PRD §4.3; PRD line "Next (V2)" |
| How the MVP keeps V2 cheap | PRD addendum, "Ready for V2: AI as game master", points 1–6 |
| One selection step, propose then check, `source: generated` | AD-8 |
| Determinism, draws, stored and not regenerated | AD-6, FR-12 |
| The single-item check reused for generated items | AD-7, "One item at a time" |
| Texts with placeholders, the engine formats amounts | AD-13 |
| The engine is pure and owns every rule | AD-1 |
| JSONB state with room for generated content | AD-5; spine, "Deferred" |
| Fallback and playable without AI | F5, F6 (PRD §7.3) |
| Privacy, cost, tone, speed | NFR-3, NFR-5, NFR-8, NFR-10 |
| Safety principles for minors | Brief addendum, "AI Safety & Content Moderation" |
