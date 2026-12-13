# Fiks: familiepenger først fra brukskontoen

## 2026-12-13 kl. 21:19 — Myggsaa

### Oppgave
Følge opp #541 (fra reviewen av #540): med kortbruk på gikk reparasjonen på kortet, mens mammas penger ble liggende på brukskontoen, så spilleren skyldte både familien og kortet. Gruppas beslutning 2026-12-13 var: «Det må ordnes slik at personen ikke skylder dobbelt.»

### Plan
- Lese kjernen: `ledger.pay`, `missing_for_choice`, `life`s `money`-effekt, `credit`s `family.py` og `event_choice`.
- Legge regelen i `ledger.pay`, som et argument (`accounts_first`) og ikke en ny rad.
- Gi familiepengene videre som et faktum fra `credit`, og avgrense dem til hendelsens egne alternativer med `for_event`.
- Skrive tester, oppdatere dokumentene og åpne en PR uten merge.
- Spec: `.docs/implementation-artifacts/spec-gh-541-familiepenger-forst-brukskonto.md`

### Resultat
- PR #545 (gren `fiks/familiepenger-forst-brukskonto`, commit 3b208c4a). PR-en er ikke merget, fordi en egen reviewer skal gjøre det.
- Regelen: har familien gitt lån eller gave til den åpne hendelsen samme måned, betales en kortbetalbar kostnad i hendelsens alternativ fra kontoene først (rad `choice`), opp til beløpet familien ga. Resten går som før etter FR-26/FR-45. Et gratis eller billigere valg lar pengene ligge. Andre kostnader påvirkes ikke.
- Endret kode:
  - `shared/engine/ledger.py`: `accounts_first` i `pay` og `missing_for_choice`
  - `credit/engine/family.py` og `credit/contrib.py`: faktumet `family_money_for_event`, orden 108
  - `shared/engine/facts.py`
  - `tests/kernel_order.txt`
  - `life/engine/effects.py`: `for_event` og `accounts_first`
  - `life/engine/event.py`
  - `life/engine/view.py`: låsen og «Mangler»
  - fixture: E-090s reparasjon er nå `card_payable`
- Tester:
  - nye i `test_ledger_card.py` (7) og `tests/test_family_help.py` (8)
  - målrettede filer grønne lokalt (blant annet life-, credit- og ledger-testene, `test_kernel`, `test_card_use`, `test_card_warning` og `test_crisis_month`)
  - ruff er ren
  - fem av de nye testene feiler med `for_event` slått av
- Dokumenter oppdatert:
  - PRD: FR-27 (beslutningen for #418) og FR-45s tabell
  - EXPERIENCE: «Event option»
  - spinen: AD-9 og AD-16
  - epics: Story 7.4
- Frontend er ikke endret. Ingen innholds-ID eller versjon er endret, så spilldataene trenger ikke tømmes.

### Åpne punkter
- Tekstutkastet for delvis kortbetaling, «Resten ble betalt med kortet.», må godkjennes eller forkastes. Det er ført som kommentar på #541 sammen med punktet om familievalgets `stress`/`result`/`marker` (#541).
