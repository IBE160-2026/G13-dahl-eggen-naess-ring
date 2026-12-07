// Game envelopes for unit tests, written by hand for Stories 2.2-2.6 in the shape
// GET /api/game returns. Story 2.9 replaces them with views dumped from the seed states
// (AD-20).
import type { GameEnvelope, PlayerView } from "@/shared/api/client";

const NBSP = "\u00a0";

export const PLAYTHROUGH_ID = "6f1c2b9e-3d4a-4b5c-8d7e-9f0a1b2c3d4e";

export const NONE_VIEW: PlayerView = {
  status: "none",
  playthrough_id: null,
  state_version: 0,
  plan_version: 0,
  pending: "none",
  nickname: "Mak",
  calendar: null,
  results: [],
  hub: null,
  no_effect_actions: [],
  avatar: null,
  gift: null,
  event: null,
  life: { goal: null, look: "look-1" },
  wellbeing: null,
  bank: null,
  start: {
    heading: "Hei, Mak",
    question: "Hva vil du ha klart når du fyller 20?",
    library_version: "v1",
    goals: [
      {
        id: "save_big",
        name: "Spare til noe stort",
        target: 100000,
        target_text: `100${NBSP}000${NBSP}kr`,
        meaning: "Spart når du er 20",
      },
      {
        id: "debt_free",
        name: "Ingen gjeld og en buffer",
        target: 30000,
        target_text: `30${NBSP}000${NBSP}kr`,
        meaning: "På konto hele det siste året, og ingen gjeld",
      },
      {
        id: "experience",
        name: "En stor opplevelse",
        target: 60000,
        target_text: `60${NBSP}000${NBSP}kr`,
        meaning: "Interrail i åtte uker, uten lån",
      },
    ],
  },
};

export const CALENDAR: NonNullable<PlayerView["calendar"]> = {
  month: 1,
  calendar_month: 1,
  year: 2026,
  age: 15,
  month_name: "Januar",
  meta: "15 år · 2026",
  heading: "Januar · 15 år · 2026",
  month_labels: [
    "jan",
    "feb",
    "mar",
    "apr",
    "mai",
    "jun",
    "jul",
    "aug",
    "sep",
    "okt",
    "nov",
    "des",
  ],
  next_month_name: "Februar",
};

/** «Denne måneden»'s sentence for a month that held an event, once it is chosen. */
export const EVENT_SUMMARY = "Det skjedde noe denne måneden, og du tok et valg.";

/** The hub's texts in January (surface 08, Story 2.6). */
export const HUB: NonNullable<PlayerView["hub"]> = {
  heading: "Hjem, januar",
  scene: { alt: "Speilet: Mak tar en speilselfie på rommet sitt.", marker: "Mak" },
  summary: "En rolig måned. Ingenting nytt skjedde.",
  chips: [],
  continue_label: "Fortsett til februar",
  completed: null,
};

type BankPart = NonNullable<PlayerView["bank"]>;
type Direction = BankPart["directions"][number];

/** The engine's kroner format for a fixture's whole positive amount: «12 300 kr». */
const kr = (amount: number) => `${String(amount).replace(/\B(?=(\d{3})+$)/g, NBSP)}${NBSP}kr`;

/** A transfer direction as the engine builds it (Story 3.1): from 1 kr up to `max`. */
function direction(source: "current" | "savings", max: number, locked?: string): Direction {
  return {
    source,
    target: source === "current" ? "savings" : "current",
    min: 1,
    max,
    step: 1,
    min_text: `1${NBSP}kr`,
    max_text: kr(max),
    step_text: `1${NBSP}kr`,
    range_hint: `Fra 1${NBSP}kr til ${kr(max)}`,
    range_error: `Velg et beløp fra 1${NBSP}kr til ${kr(max)}.`,
    locked_reason: locked ?? (max < 1 ? "Du har ingen penger å flytte herfra." : null),
  };
}

/** The bank (surface 17, Story 3.1) with `current` and `savings` on the accounts. */
export function bank(current: number, savings: number, entries: BankPart["entries"] = []) {
  const part: BankPart = {
    accounts: [
      {
        key: "current",
        title: "Brukskonto",
        sub: "Til hverdagen",
        amount: current,
        amount_text: kr(current),
      },
      {
        key: "savings",
        title: "Sparekonto",
        sub: `Gir 2,87${NBSP}% rente i året`,
        amount: savings,
        amount_text: kr(savings),
      },
    ],
    entries,
    entries_empty: "Ingenting har skjedd på kontoene ennå denne måneden.",
    directions: [direction("current", current), direction("savings", savings)],
  };
  return part;
}

/** The bank after the half-saved gift: 9 000 kr in savings, nothing on the current account. */
export const BANK = bank(0, 9000, [
  { key: "out", text: "Kjøp", amount: -9000, amount_text: `\u22129${NBSP}000${NBSP}kr` },
  { key: "move", text: "Flyttet til sparekontoen", amount: 9000, amount_text: kr(9000) },
  { key: "in", text: "Penger inn", amount: 18000, amount_text: `+18${NBSP}000${NBSP}kr` },
]);

/** The interest chip in February on 9 000 kr (rule 2: 9 000 × 2,87 % ÷ 12 = 22 kr). */
export const INTEREST_CHIP: NonNullable<PlayerView["hub"]>["chips"][number] = {
  kind: "interest",
  amount: 22,
  text: `+22${NBSP}kr rente`,
  sheet: {
    title: "Rente",
    intro:
      "Banken betaler deg for å ha penger på sparekontoen. Jo mer du har der, og jo lenger, jo mer får du.",
    lines: [kr(9000), `× 2,87${NBSP}%`, "÷ 12 måneder", `= 22${NBSP}kr denne måneden`],
    pointer: "Vil du ha mer? Spar mer, eller tjen mer med flere timer eller sommerjobb.",
    bsu: `BSU er sparing til egen bolig og gir 5,61${NBSP}% rente. Du kan bare ta ut alt på en gang, og da forsvinner skattefradraget.`,
  },
};

type WellbeingPart = NonNullable<PlayerView["wellbeing"]>;

/** The wellbeing tile's texts (Story 2.7, UX-DR13), with January's start values: stress
 *  20, free time 100, social life 60, score 80 (goal 1's weights). */
export const WELLBEING_START: WellbeingPart = {
  label: "Trivsel",
  info_label: "Hva er trivselsmålet?",
  info_title: "Trivselsmålet",
  info_body:
    "Trivsel er stress, fritid og sosialt liv, fra 0 til 100. Trivselsmålet er 50. Har du minst 50 i snitt fra sommeren du er 16 til du fyller 20, har du klart deg både med penger og med livet.",
  score: { value: 80, band: "good", word: "Det går bra" },
  stress: { value: 20, band: "good", word: "lavt" },
  free_time: { value: 100, band: "good", word: "bra" },
  social: { value: 60, band: "good", word: "bra" },
  part_labels: { stress: "Stress", free_time: "Fritid", social: "Sosialt" },
  average: null,
  footer: "Trivselsmålet er 50.",
};

/** After the half-saved gift (social +2): social life 62, score 81. */
export const WELLBEING: WellbeingPart = {
  ...WELLBEING_START,
  score: { value: 81, band: "good", word: "Det går bra" },
  social: { value: 62, band: "good", word: "bra" },
};

/** Month 60's stored figures with the average from month 19 (a completed life): every
 *  band shows, and the footer starts with the average. */
export const WELLBEING_LATE: WellbeingPart = {
  ...WELLBEING_START,
  score: { value: 54, band: "warn", word: "Helt ok" },
  stress: { value: 45, band: "warn", word: "middels" },
  free_time: { value: 76, band: "good", word: "bra" },
  social: { value: 38, band: "bad", word: "lite" },
  average: { value: 61, band: "good", word: "Det går bra" },
  footer: "Snittet ditt er 61. Trivselsmålet er 50.",
};

/** The look step (surface 06), right after the goal: the start's answer. */
export const AVATAR_VIEW: PlayerView = {
  status: "active",
  playthrough_id: PLAYTHROUGH_ID,
  state_version: 1,
  plan_version: 0,
  pending: "setup_avatar",
  nickname: "Mak",
  calendar: CALENDAR,
  results: [],
  hub: HUB,
  no_effect_actions: [],
  avatar: {
    heading: "Hvordan ser du ut?",
    scene: { alt: "Speilet: Mak ser seg selv.", marker: "Mak" },
    looks: [
      { id: "look-1", name: "Blå genser" },
      { id: "look-2", name: "Gul genser" },
      { id: "look-3", name: "Grønn genser" },
      { id: "look-4", name: "Lilla genser" },
      { id: "look-5", name: "Svart genser" },
      { id: "look-6", name: "Rød genser" },
    ],
    selected: "look-1",
  },
  gift: null,
  event: null,
  life: { goal: { id: "save_big", name: "Spare til noe stort" }, look: "look-1" },
  wellbeing: WELLBEING_START,
  bank: bank(0, 0),
  start: null,
};

/** The gift step (surface 07), after «Lilla genser» was picked. */
export const SETUP_VIEW: PlayerView = {
  status: "active",
  playthrough_id: PLAYTHROUGH_ID,
  state_version: 2,
  plan_version: 0,
  pending: "setup_gift",
  nickname: "Mak",
  calendar: CALENDAR,
  results: [],
  hub: HUB,
  no_effect_actions: [],
  avatar: null,
  event: null,
  gift: {
    amount: 18000,
    heading: `Du har fått 18${NBSP}000${NBSP}kr`,
    question: "Hva gjør du med pengegaven?",
    scene: { alt: "Speilet: Mak har fått en pengegave.", marker: "Mak" },
    options: [
      {
        option: 0,
        text: "Sett alt på sparekontoen",
        amount: 18000,
        amount_text: `18${NBSP}000${NBSP}kr spart`,
      },
      {
        option: 1,
        text: "Spar halvparten, bruk resten",
        amount: -9000,
        amount_text: `−9${NBSP}000${NBSP}kr`,
      },
      {
        option: 3,
        text: "Kjøp den nyeste mobilen",
        amount: -15990,
        amount_text: `−15${NBSP}990${NBSP}kr`,
      },
      {
        option: 5,
        text: "Språkreise til England i to uker",
        amount: -12800,
        amount_text: `−12${NBSP}800${NBSP}kr`,
      },
    ],
  },
  life: { goal: { id: "save_big", name: "Spare til noe stort" }, look: "look-4" },
  wellbeing: WELLBEING_START,
  bank: bank(0, 0),
  start: null,
};

export const RESULT_ID = "1-1";

/** After «Spar halvparten, bruk resten» on the 18 000 kr gift. */
export const HUB_VIEW: PlayerView = {
  ...SETUP_VIEW,
  state_version: 3,
  pending: "none",
  gift: null,
  wellbeing: WELLBEING,
  bank: BANK,
  results: [
    {
      id: RESULT_ID,
      heading: "Du sparte halvparten.",
      scene: { alt: "Speilbildet smiler: Litt av begge", marker: "Litt av begge" },
      chips: [
        { kind: "saved", amount: 9000, text: `9${NBSP}000${NBSP}kr på sparekontoen` },
        { kind: "spent", amount: -9000, text: `−9${NBSP}000${NBSP}kr brukt` },
        { kind: "social", amount: 2, text: "Sosialt +2" },
      ],
      outcomes: [
        { direction: "up", text: `Sparekontoen: 0${NBSP}kr → 9${NBSP}000${NBSP}kr` },
        { direction: "down", text: `Brukskontoen: 18${NBSP}000${NBSP}kr → 0${NBSP}kr` },
        { direction: "same", text: "Rommet er som før." },
      ],
    },
  ],
};

export const EVENT_ID = "E-004";
export const EVENT_TITLE = "Skjermen sprakk";
export const EVENT_RESULT_ID = "1-2";

/** Surface 12 after the gift (Story 2.5): E-004 stored for the month. The gift was half
 *  saved and half spent, so nothing is left on the current account and the repair is
 *  locked with what it lacks. The gift's result is still in the open month's results. */
export const EVENT_VIEW: PlayerView = {
  ...HUB_VIEW,
  state_version: 3,
  pending: "event",
  event: {
    event_id: EVENT_ID,
    title: EVENT_TITLE,
    heading: "Hva gjør du?",
    text: "Mobilen glir ut av lomma og treffer asfalten.",
    scene: { alt: "Speilet: Mak tenker seg om.", marker: "Mak" },
    facts: [
      { key: "current", label: "Brukskonto", amount: 0, text: `0${NBSP}kr` },
      { key: "savings", label: "Sparekonto", amount: 9000, text: `9${NBSP}000${NBSP}kr` },
      { key: "debt", label: "Gjeld", amount: 0, text: `0${NBSP}kr` },
      { key: "fixed", label: "Faste utgifter", amount: -139, text: `−139${NBSP}kr i mnd.` },
    ],
    options: [
      {
        option: 0,
        text: "Reparere skjermen nå",
        amount: -2500,
        amount_text: `−2${NBSP}500${NBSP}kr`,
        locked: true,
        missing_text: `Mangler 2${NBSP}500${NBSP}kr`,
      },
      {
        option: 1,
        text: "Leve med sprekkene",
        amount: 0,
        amount_text: `0${NBSP}kr`,
        locked: false,
        missing_text: null,
      },
    ],
  },
};

/** After «Leve med sprekkene»: nothing pending, the event's result appended. */
export const EVENT_DONE_VIEW: PlayerView = {
  ...EVENT_VIEW,
  state_version: 4,
  pending: "none",
  event: null,
  results: [
    ...HUB_VIEW.results,
    {
      id: EVENT_RESULT_ID,
      heading: "Du lever med sprekkene.",
      scene: { alt: "Speilbildet smiler: Sprukket", marker: "Sprukket" },
      chips: [],
      outcomes: [{ direction: "same", text: "Rommet er som før." }],
    },
  ],
};

export function envelope(state: PlayerView, extra: Partial<GameEnvelope> = {}): GameEnvelope {
  return {
    result: null,
    state,
    server_time: "2026-12-02T12:00:00Z",
    recap_threshold: 3600,
    client_times: { saving_notice_s: 5, idle_refetch_s: 300 },
    ...extra,
  };
}

export const NONE_ENVELOPE = envelope(NONE_VIEW);
/** The answer to the start: the look step. */
export const AVATAR_ENVELOPE = envelope(AVATAR_VIEW, {
  result: { result_id: null, replayed: false },
});
/** The answer to the look: the gift step. */
export const SETUP_ENVELOPE = envelope(SETUP_VIEW, {
  result: { result_id: null, replayed: false },
});

/** The answer to the gift choice: the result gate opens on it. */
export const RESULT_ENVELOPE = envelope(HUB_VIEW, {
  result: { result_id: RESULT_ID, replayed: false },
});

/** GET /api/game with the month's event waiting. */
export const EVENT_ENVELOPE = envelope(EVENT_VIEW);

/** The answer to the event choice: the result gate opens on it. */
export const EVENT_RESULT_ENVELOPE = envelope(EVENT_DONE_VIEW, {
  result: { result_id: EVENT_RESULT_ID, replayed: false },
});

/** February after a continue from January (Story 2.6): a quiet month, nothing pending
 *  and no results yet. */
export const QUIET_VIEW: PlayerView = {
  ...EVENT_DONE_VIEW,
  state_version: 5,
  calendar: {
    ...CALENDAR,
    month: 2,
    calendar_month: 2,
    month_name: "Februar",
    heading: "Februar · 15 år · 2026",
    next_month_name: "Mars",
  },
  results: [],
  hub: { ...HUB, heading: "Hjem, februar", continue_label: "Fortsett til mars" },
};

export const APRIL_CALENDAR: NonNullable<PlayerView["calendar"]> = {
  ...CALENDAR,
  month: 4,
  calendar_month: 4,
  month_name: "April",
  heading: "April · 15 år · 2026",
  next_month_name: "Mai",
};

/** April opened by a continue from March: its drawn event waits (Story 2.6). */
export const APRIL_EVENT_VIEW: PlayerView = {
  ...EVENT_VIEW,
  state_version: 7,
  calendar: APRIL_CALENDAR,
  results: [],
  hub: { ...HUB, heading: "Hjem, april", continue_label: "Fortsett til mai" },
};

/** April after its event is chosen: the hub says something happened this month. */
export const APRIL_DONE_VIEW: PlayerView = {
  ...APRIL_EVENT_VIEW,
  state_version: 8,
  pending: "none",
  event: null,
  hub: { ...APRIL_EVENT_VIEW.hub!, summary: EVENT_SUMMARY },
};

/** «Denne måneden»'s sentence while month 60 is open (FR-49). */
export const LAST_SUMMARY = "Siste måned. Når du fortsetter, er livet ferdig.";

/** December of the last year, month 60: the CTA reads «Se hvordan det gikk», and
 *  «Denne måneden» says continuing ends this life. */
export const LAST_MONTH_VIEW: PlayerView = {
  ...QUIET_VIEW,
  state_version: 80,
  calendar: {
    ...CALENDAR,
    month: 60,
    calendar_month: 12,
    year: 2030,
    age: 19,
    month_name: "Desember",
    meta: "19 år · 2030",
    heading: "Desember · 19 år · 2030",
    next_month_name: null,
  },
  hub: {
    ...HUB,
    heading: "Hjem, desember",
    summary: LAST_SUMMARY,
    continue_label: "Se hvordan det gikk",
  },
};

/** After the continue in month 60: the life is completed and the hub has no CTA. */
export const COMPLETED_VIEW: PlayerView = {
  ...LAST_MONTH_VIEW,
  status: "completed",
  state_version: 81,
  wellbeing: WELLBEING_LATE,
  hub: {
    ...LAST_MONTH_VIEW.hub!,
    summary: HUB.summary,
    continue_label: null,
    completed: "Livet ditt er ferdig. Slutten kommer snart.",
  },
};

/** The answer to a continue: no result to show. */
export const QUIET_ENVELOPE = envelope(QUIET_VIEW, {
  result: { result_id: null, replayed: false },
});
