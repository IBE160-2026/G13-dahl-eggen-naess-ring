---
title: 'Fiks: innholdet i library/v1 gjennom portene før frysen (#488, #457, #369)'
type: 'bugfix'
created: '2026-12-12'
status: 'done'
baseline_revision: 'e5dea971be7ee53c58dc421939c6e2ffa8e8ef49'
review_loop_iteration: 0
followup_review_recommended: false
context: []
warnings: ['multiple-goals', 'oversized']
deferred:
  - summary: >-
      Follow-ups E-241, E-243, E-281 and E-288 can still be dropped `no_fit` if crises push them out; the content check prints a NOTE for each.
    evidence: |-
      Edge Case Hunter and Verification gap layers. Today's seeds drop none («dropped follow-ups: none»), so no gate misses; widening them is the same change as E-201/E-203/E-205 and belongs to their stories' content.
    location: >-
      content/library/v1/events/E-241.yaml, E-243.yaml, E-281.yaml, E-288.yaml
  - summary: >-
      Season and age price for the new invitation activities: A-031 (ski day) and A-030 (amusement park) can come in any month, and A-031 charges the youth price (NOK 450) also from 18 (adult NOK 540); E-394 pays the age-16 extra-help day also after 18.
    evidence: |-
      Blind Hunter and Edge Case Hunter. Activities and invitations have no season in the game (FR-53, FR-55), and one figure has one price; changing that is mechanics or a #48 tuning choice for the group. Listed in #501.
    location: >-
      content/library/v1/activities/A-030.yaml, A-031.yaml; content/library/v1/events/E-394.yaml
---

<intent-contract>

## Intent

**Problem:** On `fiks/innholdssjekk-fro` (#489, own seed per run) three run gates for `library/v1` warn, and they fail once v1 is frozen: `months_without_event` 15 (at most 1, careless e), `months_without_invitation` 3 (at most 2, careless a4 at 15) and `follow_ups_per_run` 1.88 (at least 3), with E-201 dropped `no_fit` twice. `borrows_car` (Story 8.5) has no event (#457), and #369 asks what is left of the offer gate.

**Approach:** Find why each gate misses and fix the cause in content where the cause is content: more boomerang pairs whose reference pick opens them (new pairs and existing year events made openers), follow-ups whose age lasts the game, five every-age invitations, and car events for `borrows_car`. Where the cause is not content, report it with the fix instead of working around it. Keep the free-option share before 18 at or above half (FR-17).

IDs: FR-17, FR-46b, FR-46c, FR-55, FR-58, FR-43, FR-30; NFR-8; AD-7. Issues #488, #457, #369, #294 (ID register), #48 (no tuning figure changes).

## Boundaries & Constraints

**Always:** content IDs from #294's range for this fix (E-380–E-419, M-290–M-309, A-030–A-049); an item whose mechanics change gets a higher `version`; every new text is a draft (NFR-8) listed in one issue for the group; new figures carry a source and date and sit beside related keys in both `config/v1` and `config/test-v1` (all `ConfigFigures` fields are required); new flags in their own `lists.yaml` block; tests that pin v1 content are recounted, not loosened.

**Never:** change `shared/content` (gates, `waived_gates`, fingerprint), `backend/app/cli.py`, `kernel.py`, the credit/explain/year slices or the test players' seeds; change the files of PR #489 while it is open (`backend/app/seeded_runs.py`, `backend/tests/test_seeded_runs.py`, `backend/tests/test_upcoming.py`; after its merge, only `_record_month`'s counting and its test, see Spec Change Log); change an existing figure (#48); set `frozen`; add crisis events before 18 or offer messages while their gates are green; game a gate with content that makes no sense in the game.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Reference pick opens | each fix pair's opener, the first free option | sets the flag its follow-up requires; the last option opens nothing | none |
| Follow-up way out | every option of a fix follow-up | clears the pair's flag; one option is free | none |
| Pushed out | a fix or widened follow-up (E-201, E-203, E-205) pushed by crises | its age runs to 19y11m, so never dropped `no_fit` | none |
| NOK 0 before 18 | a new event that can come before 18 | two options with no cost | none |
| Car | E-388, E-390 | only with `borrows_car`, from 18 | none |
| Invitations | M-290–M-294 | no flags, ages 15y0m–19y11m, each names its invitation activity | none |

</intent-contract>

## Code Map

- `backend/app/seeded_runs.py:642-667` `_record_month` -- recorded `selection.event` only; a crisis month stores its event in `selection.crisis`, so it was recorded as `event=None`, and `_empty_active_months` counted it. Root cause of `months_without_event` (Design Notes); now records the crisis as the month's event. Test in `backend/tests/test_seeded_runs.py`.
- `backend/app/shared/engine/selection.py:600-625` `select_month` -- read-only: `EVENT_ORDER` puts the crisis first and breaks, so a crisis month gets no drawn event (FR-46c).
- `backend/app/shared/engine/follow_ups.py` -- read-only: a due follow-up out of its age range is dropped `no_fit`; `opener_drawable` keeps an opener out of the pool when its longest delay passes the last active month, so an every-age opener needs no age cut.
- `content/library/v1/events/` -- new E-380–E-395; E-201, E-203, E-205 widened (v2); E-246, E-286, E-324 made openers (v2).
- `content/library/v1/{activities,messages}/` -- new A-030–A-034, M-290–M-294.
- `content/library/v1/lists.yaml:47-63` -- the fix's flag blocks (#488, #457).
- `content/config/{v1,test-v1}/figures.yaml` -- `pay_cat_sitting_week` (after `pay_babysitting_evening`), `price_bike_tube_repair`, `price_gift_share` (after `price_skin_care_set`), `price_ski_day_pass` (after `price_cabin_trip`).
- `backend/app/shared/engine/content_model.py:420-445,494-497` `ConfigFigures` -- the four figure fields.
- `backend/tests/test_year_{3,4,5}_content.py`, `backend/tests/test_content_check.py:503` -- story tests that pin v1; `backend/tests/test_content_for_freeze.py` pins this fix.

## Tasks & Acceptance

**Execution:**
- `content/library/v1/events/E-380.yaml`–`E-387.yaml`, `E-391.yaml`, `E-392.yaml` -- five pairs (`cat_sitting`, `lent_bike`, `concert_planned`, `gift_pool`, `club_trial`): opener's first free option sets the flag, last opens nothing, both opener options free; follow-ups to 19y11m, every option clears the flag, two free -- follow-ups per run (FR-17).
- `E-246.yaml` (→ `skin_care_wait`, E-393), `E-286.yaml` (→ `volunteer_shift`, E-394), `E-324.yaml` (→ `loan_ads`, E-395) -- the option the reference runs pick sets a new flag; version 2 -- more openers without a bigger pool.
- `E-201.yaml`, `E-203.yaml`, `E-205.yaml` -- age to 19y11m, version 2 -- no `no_fit` drop.
- `E-388.yaml`, `E-389.yaml`, `E-390.yaml` -- #457: pair `lift_promised` and one event, `requires_flags: [borrows_car]`, no money (fuel is charged by rule 14).
- `activities/A-030.yaml`–`A-034.yaml`, `messages/M-290.yaml`–`M-294.yaml` -- five every-age invitations (20 activities, FR-17's top) -- FR-55.
- `lists.yaml`, both `figures.yaml`, `content_model.py` -- flags and figures above.
- `backend/tests/test_content_for_freeze.py` -- the matrix rows; year 3/4 tests accept the converted pairs, year 5 test's range is the story's own E-360–E-374, the invitation test lists A-030–A-034.

**Acceptance Criteria:**
- Given v1, when `uv run python -m app.cli content check` runs, then it exits 0, `months_without_invitation` ≤ 2, `follow_ups_per_run` ≥ 3, `random_pair_overlap` and `same_seed_follow_up` 0, no dropped follow-up, and the free-option share before 18 ≥ 50 %.
- Given the seed against a fresh database, when `python -m app.cli seed` runs, then no examiner or CI user warns or fails.

## Design Notes

**Why `months_without_event` was not content.** Every empty active month in every run is a crisis month: careless e (no job before 55, gift spent, crises ignored) is below zero from month 10 and gets a crisis (E-130/E-372) in every active month 10–52, while 9–15 regular events are eligible each time. FR-46c puts the crisis first, and the crisis is stored in `selection.crisis`, not `selection.event`, so `_record_month` records `event=None`. FR-46b and the spine count «an active month without an eligible event», which a crisis month is not. The fix is three lines in `seeded_runs._record_month`, out of bounds while #489 was open and applied after its merge (Spec Change Log); it gives `months_without_event: 0`:

```python
    # A crisis takes the month first (FR-46c) and is stored in `crisis`, never as `event`;
    # the month still had its event, so it is no quiet month (FR-46b, #488).
    taken = selection.event or selection.crisis
    event = taken.id if taken is not None and selection.month == month else None
```

What the PRD says (`prd.md`, FR-46b, the line the gate counts): «**No eligible event:** the active month becomes a quiet month. The content check runs seeded test playthroughs, reports every month this happens, and fails if it happens in more than one active month per playthrough (configuration).» And FR-46c: «**When events collide:** a crisis month comes first (FR-32), then a card warning (FR-31). Follow-ups come next, in the order they're due, and a drawn event comes last.» FR-46b doesn't name the crisis; it counts the month that becomes quiet because no event is eligible. A crisis month is neither: it shows its crisis event, and 9–15 regular events were eligible. The feature list (§ content check) and the spine's playtest minimum say the same: «at most one active month without an eligible event».

**Why year openers and not only every-age pairs.** A follow-up takes an active month, so every pair also steals a draw from the others, and every-age events are met in most runs, which raises the random pairs' overlap (FR-43): with five every-age pairs, follow-ups reached only 3.07 and random pair 4 shared 13 of 19 events. The new pairs now span three to four years each, and three existing year events became openers (more openers, same pool): 3.31 and at most 8 of 19 shared.

**Choices the group can turn (NFR-8, #48).** Four new figures are assumptions or from the activity catalogue research (`status: assumption` where no source was read). E-246's option «Vente en uke» became «Vente en stund» so the follow-up 2–3 months later fits. The car events move no money, since rule 14 already charges fuel each borrowed month.

## Verification

**Commands:**
- `cd backend && uv run python -m app.cli content check` -- expected: exit 0, 0 failed gates, the gates above.
- `cd backend && APP_ENV=local PUBLIC_BASE_URL=http://localhost:3000 DATABASE_URL=postgresql://lifemode:lifemode@127.0.0.1:5432/lifemode_f4 uv run pytest tests/test_content_for_freeze.py tests/test_content_check.py tests/test_content_loader.py tests/test_seeded_runs.py tests/test_year_3_content.py tests/test_year_4_content.py tests/test_year_5_content.py app/shared/tests -q -n auto` -- expected: pass.
- `cd backend && uv run ruff check && uv run ruff format --check && uv run lint-imports --no-cache` -- expected: clean.
- `cd backend && uv run python -m app.cli schema upgrade && uv run python -m app.cli seed` on the test database, then `dump-view-fixtures` -- expected: no examiner or CI user warns or fails, no fixture diff.

## Spec Change Log

### 2026-12-12 — `_record_month` in scope after #489's merge
- trigger: the coordinator, after #489 merged into main and this branch merged main: `seeded_runs.py` is Pakke F's file, and the ban held only while #489 was open.
- change: Never no longer forbids #489's files after the merge; `_record_month` records a crisis as the month's event (Design Notes, with the FR-46b and FR-46c lines); a test in `test_seeded_runs.py` fails without it; `months_without_event` leaves `deferred`.
- avoids: a playtest-minimum gate (`months_without_event`, not waivable) failing at the freeze for a counting fault, not a content one.
- keep: no gate, `waived_gates`, fingerprint or `cli.py` change; the gate's limit (at most 1) is unchanged.

## Review Triage Log

### 2026-12-12 — Review pass
- verdicts: 22 findings — high 0, medium 4, low 18, false 0, maybe-false 0 (rows from several layers with the same root cause are listed once and the layers named)
- findings:
  - `[medium]` `[patch]` (Blind) E-395 says Reservasjonsregisteret stops e-mail and SMS from the lender, and a click gives the lender no contact details — the text now says the player typed in e-mail and phone number to see what they could borrow; the way out is to withdraw the consent and unsubscribe (markedsføringsloven § 15); option 2 now lets the messages keep coming. Draft, in #501.
  - `[medium]` `[patch]` (Verification gap) the run gates only warn while v1 is unfrozen, so an edit to the openers' ages can undo `follow_ups_per_run` with CI green — `test_the_openers_keep_their_ages_and_the_converted_ones_are_v2` pins the nine openers' ages and E-246/E-286/E-324's version 2. The gate values themselves stay the content check's (AD-7; `test_seeded_runs.py` pins no v1 outcome by design).
  - `[medium]` `[defer]` (Intent, Edge, Verification gap) `months_without_event` is still 15 — not content; the patch is in Design Notes (PR #489's file). Resolved after #489's merge: patched with a test (Spec Change Log).
  - `[medium]` `[reject]` (Edge) the version bump of E-201/E-203/E-205 drops a follow-up waiting in an existing save (`follow_ups.py`, version mismatch) — v1 is not frozen (`frozen: false`), the saves are test and examiner users that the seed recreates; a bump is what the project's rule asks for a mechanics change.
  - `[low]` `[patch]` (Blind) E-388's option 2 «Si at du må spørre mamma om bilen først» reads as a postponement but opens nothing — now «Si at du ikke kan love noe med bilen», result «Du sa at du ikke kan love Emma skyss.», social −1.
  - `[low]` `[patch]` (Blind) E-384's «begynne å spare til billetten» promises saving nothing in the game does — now «Si ja til å bli med»; the teaching point stays advice.
  - `[low]` `[patch]` (Blind) E-246's new result is in the present tense — «Du ventet med å bestemme deg.»
  - `[low]` `[patch]` (Blind) A-032 and M-292 ask the player to bring snacks for a free activity — A-032 «Det koster ingenting å være med.», M-292 «Bare kom, jeg har spillene.»
  - `[low]` `[patch]` (Blind) the reused figures' `rule_set_row` and comments don't name their new users — `pay_extra_help_day` (E-394), `price_skin_care_set` (E-393), `price_amusement_park_online` (A-030) now name them in both configs; numbers unchanged (#48). The «every-age pairs» comment is now «the new pairs».
  - `[low]` `[patch]` (Blind) `_picked_by_reference` doesn't skip an option answered by its own action, as `seeded_runs._event_option` does — it now skips them; no new option is locked (none needs a flag or money).
  - `[low]` `[patch]` (Blind) no version check for the converted openers — in the new pin test above.
  - `[low]` `[patch]` (Intent, Blind) the spec lacks the before/after WARN lines, the texts issue and #369's outcome — in Auto Run Result; texts issue #501.
  - `[low]` `[patch]` (Intent) the texts issue, the issue comments, the commits and the push were not done — done at finalize (#501; comments on #488, #457, #369).
  - `[low]` `[defer]` (Edge, Verification gap) E-241/E-243/E-281/E-288 can still be dropped if pushed out — frontmatter `deferred`.
  - `[low]` `[defer]` (Blind, Edge) A-031/A-030 ignore the season, A-031 charges the youth price from 18, E-394 pays the age-16 day after 18 — frontmatter `deferred`, in #501 for the group.
  - `[low]` `[reject]` (Blind, Edge) E-389 lets the player drive though `borrows_car` may have ended — the car is the parents'; option 1 asks mom for it that one morning, which is the event's point. The header comment says so.
  - `[low]` `[reject]` (Blind) E-394's «fortsette som frivillig» clears `culture_house_volunteer` — the flag only keeps the pair open (nothing else reads it), and every follow-up option must close it (FR-17 pair rule); the text says the player stays a volunteer.
  - `[low]` `[reject]` (Intent, Blind) the year 3/4 tests skip the converted pairs (`continue`) instead of recounting — the pairs are recounted in the expected set and pinned in `test_content_for_freeze.py`; the skipped check (flag set in the opener's own year) does not hold for a pair built on purpose across years.
  - `[low]` `[reject]` (Edge) the year 5 test's narrowed range no longer checks E-375–E-399 — #294 gave those IDs to this fix; E-388/E-390 are checked in `test_content_for_freeze.py`.
  - `[low]` `[reject]` (Intent) `_picked_by_reference` mirrors the run policy instead of calling it — `_event_option` takes a view object from a run, not content; the mirror is four lines and documented.
  - `[low]` `[reject]` (Verification gap) the spec's Verification leaves out `test_seed.py` — the seed was run on lifemode_f4 (schema upgrade, seed, clear-game-data and seed again) with no WARNING or FAILED, and `dump-view-fixtures` gave no diff; line added under Verification.
  - `[low]` `[reject]` (Blind) the spec names #369 without acting on it — the offer gate is 8 of 8 after #480; the task says to add no offer message while it is green. Commented on #369.

## Auto Run Result

Status: done

**Summary.** #488: seven boomerang pairs (five new: E-380/381, E-382/383, E-384/385, E-386/387, E-391/392; three existing year events made openers: E-246→E-393, E-286→E-394, E-324→E-395) and E-201/E-203/E-205 widened to 19y11m, so `follow_ups_per_run` is 3.31 and no follow-up is dropped. Five every-age invitations (A-030–A-034, M-290–M-294) take `months_without_invitation` to 0. #457: the car pair E-388/E-389 and E-390 for `borrows_car`, from 18, no money (rule 14 charges fuel). #369: `offer_messages` is 8 of 8 after #480; nothing added. `months_without_event` 15 → 0: not content but the seeded runs' counting; `_record_month` now records a crisis month's crisis as its event (FR-46b, FR-46c; Design Notes), with a test in `test_seeded_runs.py`.

**Files.** `content/library/v1/events/E-380.yaml`–`E-395.yaml` (new), `E-201`, `E-203`, `E-205`, `E-246`, `E-286`, `E-324` (v2); `content/library/v1/activities/A-030`–`A-034`, `messages/M-290`–`M-294` (new); `content/library/v1/lists.yaml`; `content/config/{v1,test-v1}/figures.yaml` (four new figures, three rows' text); `backend/app/shared/engine/content_model.py` (`ConfigFigures`); `backend/app/seeded_runs.py` (`_record_month`), `backend/tests/test_seeded_runs.py` (the crisis-month test); `backend/tests/test_content_for_freeze.py` (new), `test_year_{3,4,5}_content.py`, `test_content_check.py`.

**Content check, library/v1, before** (baseline):

```
WARN  library/v1: months_without_event: 15 (at most 1); most in careless e (goal 1): months 10, 13, 16, 19, 22, 25, 28, 31, 34, 37, 40, 43, 46, 49, 52
WARN  library/v1: months_without_invitation: 3 (at most 2); most in careless a4 (goal 1) at 15: months 10, 11, 12
WARN  library/v1: follow_ups_per_run: 1.88 (minimum 3); over 42 runs
```

Free-option share before 18: 6 of 11 (55 %). Dropped follow-ups: E-201 `no_fit` ×2.

**Content check, library/v1, after** (with the review patches and the `_record_month` patch): no WARN line for library/v1.

```
ok    library/v1: months_without_event: 0 (at most 1)
ok    library/v1: months_without_invitation: 0 (at most 2)
ok    library/v1: follow_ups_per_run: 3.31 (minimum 3); over 42 runs
```

`months_without_event` 0, `months_without_invitation` 0, `follow_ups_per_run` 3.31, `random_pair_overlap` 0, `same_seed_follow_up` 0, `offer_messages` 8 of 8. Free-option share before 18: 9 of 11 (82 %). Dropped follow-ups: none. Exit 0, 0 failed gates, 12 warnings, all test-v1's.

**Review.** 22 rows: 11 patched (2 medium, 9 low), 3 deferred (1 medium, 2 low), 8 rejected (1 medium, 7 low). Patches applied in the parent session.

**Follow-up review:** false (no high; the medium patches are draft texts and one test).

**Verification.** Fast tests on lifemode_f4 (content_for_freeze, content_check, content_loader, seeded_runs, year 3/4/5, `app/shared/tests`): 1198 passed. `ruff check`, `ruff format --check`, `lint-imports` clean. Seed on lifemode_f4: every examiner and CI user created and played, no WARNING or FAILED; `dump-view-fixtures` no diff; no changed ID or text in `frontend/e2e` or `frontend/src`. Implementation subagent: full backend suite 3882 passed. After the `_record_month` patch (main merged in): the fast tests above plus `test_content_defaults`, `test_car` and `test_crisis_check`, 1243 passed; the new test fails without the patch (checked by stashing it).

**Residual risks.** All new texts and four figures are drafts for the group (#501).
