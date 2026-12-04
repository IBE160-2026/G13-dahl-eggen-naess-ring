# herding-sesjonslogg-issues-3

## 2026-12-04 kl. 13:36 — sarahnaess

### Oppgave
Brukeren ba om å fikse issue #222 og andre åpne issues som kan løses nå. Etter en avklaring var rammen «bare de som kan løses trygt nå».

### Plan
- Gikk gjennom de 18 åpne sesjonslogg-issuene. Valgte #222, #224, #219 og #169.
- Utelatt med vilje:
  - #204: gjelder bare Windows og kan ikke verifiseres fra Mac.
  - #215 og #200: flaky tester som ikke lar seg reprodusere pålitelig.
  - #218, #181 og #24: venter på en beslutning i gruppa.
  - #197 og #92: trenger Vercel-miljøet til playtesten.
  - Resten hører til senere storyer.
- `bmad-build` på grenen `herding/sesjonslogg-issues-3`, etter mønsteret fra PR #217 og #220. Spec: [spec-gh-222-herding-sesjonslogg-issues-3.md](../../.docs/implementation-artifacts/spec-gh-222-herding-sesjonslogg-issues-3.md).
- Alt ble gjort inline, uten subagenter. Brukeren godkjente specen med «approve and continue».

### Resultat
Én commit per issue på `herding/sesjonslogg-issues-3`:
- `8a658da` #222:
  - Nye `shared/ui/GateTop` (ordmerket og «Meny») og `shared/ui/ChromeLine`.
  - `Button` har fått `saving`: `aria-disabled` og progress-markøren.
  - LifeGoalScreen, AvatarScreen og GiftScreen bruker disse i stedet for hver sin kopi.
- `9ce998d` #224: `wrong_step` står nå i lista over turavslag som viser «annen enhet»-beskjeden, i Story 2.8 i `epics.md` og i spinen. `.memlog.md` er oppdatert.
- `ebc217b` #219:
  - `engine-pure` forbyr 17 moduler til (`builtins`, `codecs`, `gzip`, `zipfile`, `sqlite3`, `importlib`, `pkgutil` m.fl.).
  - AST-sjekken fanger `__builtins__` i motorene.
  - Plantinger finnes i `test_boundaries.py`. En mutasjonssjekk viser at testen biter.
  - AD-1 og `.memlog.md` er oppdatert.
- `692882e` #169:
  - `DATABASE_URL` tar bare `sslmode` eller `ssl`, én gang og med en libpq-verdi.
  - I playtesten må `PUBLIC_BASE_URL` være `https://host[:port]`.
  - En avvist innstilling viser ikke lenger verdien. Før lekket passordet i `DATABASE_URL` i feilmeldingen ved oppstart.
  - `.env.example`, AD-14 og `.memlog.md` er oppdatert.
- `4b44bb3`: punktene i `deferred-work.md` er merket løst.
- `2d2b7d4`: review fant en fjerde kopi av toppfeltet i `ResultView`. Den bruker nå `GateTop`.
- `ef966f4`: specen, med status `done`.

Reviewen ble gjort inline med tre linser, ikke av uavhengige subagenter. Den ga 7 funn: 2 er rettet (R1 og R2), 3 lave er avvist og 2 stemte ikke. Triage-loggen står i specen.

Verifisert:
- Backend: ruff, format og lint-imports (4 kontrakter) er rene, og hele pytest-suiten ga 884 passerte.
- Frontend: lint, typecheck, format, stylelint og lint:selftest er grønne, og Vitest ga 289 passerte.
- Playwright: `life-goal`, `avatar` og `gift` passerte 15/15 i Chromium, WebKit og Firefox mot en nybygd compose-frontend.

Grenen er pushet, og [PR #227](https://github.com/IBE160-2026/G13-dahl-eggen-naess-ring/pull/227) lukker #222, #224, #219 og #169 ved merge.

### Åpne punkter
Ingen nye. De utelatte issuene står fortsatt åpne (#204, #215, #200, #218, #181, #24, #197, #92 og de som tilhører storyer).
