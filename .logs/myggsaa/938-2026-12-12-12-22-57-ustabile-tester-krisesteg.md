# Ustabile tester: krisesteget og ventetiden

## 2026-12-12 kl. 12:59 — Myggsaa

### Oppgave
Rette de ustabile testene som bremset alle PR-er: testhjelperne som spiller gjennom måneder via API-et svarte ikke på krisesteget (#469), og to Vitest-tester ga opp ventingen etter 1000 ms på CI (#441). Rydde worktreene etter Story 7.8 og 9.5.

### Plan
- Ny gren `tester/krisesteg-og-ventetid` fra main, i worktree `.claude/worktrees/tester-krisesteg`.
- Backend: hjelperne svarer på `pending == "crisis_step"` med `crisis_choice` / `ignore`, slik `tests/test_month_p90.py` alt gjør.
- Frontend: lengre `asyncUtilTimeout` for Testing Library i oppsettfila, i stedet for test for test.
- Kjøre de berørte testene flere ganger, så hele suitene.
- Fjerne worktreene og de lokale grenene for 7.8 og 9.5, som er merget.

### Resultat
- Commit `18291334` på `tester/krisesteg-og-ventetid`:
  - `backend/tests/game_api/support.py`: ny `_answer_pending` svarer på månedens hendelse og så krisesteget; `_play_to` bruker den.
  - `backend/tests/game_api/test_continue.py`: måned 60-testen svarer på det som venter før livet fullføres.
  - `backend/tests/test_playtest_records.py`: `step` ignorerer krisesteget, og ny `settle` brukes før «fortsett» i måned 60.
  - `frontend/src/shared/test/setup.ts`: `configure({ asyncUtilTimeout: 3000 })`.
- Første rettelse dekket bare `step`/`_play_to`. Gjentatte kjøringer viste at testene som fullfører livet sender «fortsett» i måned 60 selv, etter at `play_to` har stoppet, så de trengte også svaret på krisesteget.
- `tests/test_playtest_records.py` + `tests/game_api` kjørt seks ganger etter rettelsen: krisefeilen (`cannot_continue` / `crisis_step`) kom ikke igjen. Tre kjøringer hadde én annen feil, `OSError: [WinError 10055]` (Windows går tom for socket-buffer fordi hvert `sql()`-kall i testene lager en ny event-loop og tilkobling). Den gjelder bare lokal Windows, ikke CI på Linux.
- Motorhjelperne i `test_bsu`, `test_costs`, `test_messages` og `test_year_months` bruker faste frø og er ikke endret.
- Frontend: typecheck, lint og prettier rene; Vitest 1056 passed. Backend: ruff og format rene.
- Hele backend-suiten lokalt: 3837 passed, 3 failed. Alle tre var WinError 10055 (`test_continue` plan_version[null], `test_contract::test_one_valid_request_per_action_member`, `test_change_nickname::test_combining_letters_are_stored_as_nfc`), og alle består alene.
- PR #478 «Tester: testhjelperne svarer på krisesteget, og ventingen tåler treg CI»: `/code-review` (high) av egen agent ga ingen funn, ført i PR-en. CI grønn på første kjøring (Backend, Frontend, Compose smoke test, Railway IaC). Merget som `3645743b`; #469 og #441 lukket.
- Worktreene `story-7.8` og `story-9.5` fjernet, og de lokale grenene `story/7.8-nedbetalingsplan` og `story/9.5-sparemaal` slettet (begge merget i main).

### Åpne punkter
- Lokale DB-tester på Windows feiler tilfeldig med WinError 10055, fordi `sql`-fiksturen lager ny event-loop og engine per kall (#477).
