// Game envelopes for unit tests, in the shape GET /api/game returns. Every view is
// dumped from a CI seed user (Story 2.9, AD-20): `python -m app.cli seed`, then
// `python -m app.cli dump-view-fixtures` writes `views/*.json`, and
// `backend/tests/test_seed.py` fails when they are stale. The CI users play stored
// choices on test content, so a content PR never moves them; only an engine or view
// change does, and then the fixtures are regenerated (README «Testspillere»).
//
// Each CI user is one stage of the same life (seed, goal, look and gift), so the views
// share one `playthrough_id` here, as one player's views would; the seed gives each user
// its own.
import type { GameEnvelope, PlayerView } from "@/shared/api/client";

import ciAarsslutt from "./views/ci-aarsslutt.json";
import ciFerdig from "./views/ci-ferdig.json";
import ciGave from "./views/ci-gave.json";
import ciHendelseValgt from "./views/ci-hendelse-valgt.json";
import ciHendelse from "./views/ci-hendelse.json";
import ciNy from "./views/ci-ny.json";
import ciResultat from "./views/ci-resultat.json";
import ciSiste from "./views/ci-siste.json";
import ciStart from "./views/ci-start.json";
import ciStille from "./views/ci-stille.json";

const RESULT_VIEW = ciResultat as PlayerView;

export type Room = NonNullable<PlayerView["room"]>;

/** The life's id, shared by every stage's view. */
export const PLAYTHROUGH_ID = RESULT_VIEW.playthrough_id!;

function stage(dumped: unknown): PlayerView {
  const shown = dumped as PlayerView;
  return shown.playthrough_id === null ? shown : { ...shown, playthrough_id: PLAYTHROUGH_ID };
}

/** No life yet: the goal screen (ci-ny). */
export const NONE_VIEW = stage(ciNy);

/** The look step (surface 06), right after the goal: the start's answer (ci-start). */
export const AVATAR_VIEW = stage(ciStart);

/** The gift step (surface 07), after «Lilla genser» was picked (ci-gave). */
export const SETUP_VIEW = stage(ciGave);

/** January after «Spar halvparten, bruk resten» on the gift (ci-resultat). */
export const HUB_VIEW = stage(ciResultat);

/** January on the calendar (FR-46a). */
export const CALENDAR: NonNullable<PlayerView["calendar"]> = HUB_VIEW.calendar!;

/** The hub's texts in January (surface 08, Story 2.6). */
export const HUB: NonNullable<PlayerView["hub"]> = HUB_VIEW.hub!;

/** «Denne måneden»'s sentence in month 1, after the pengegave (#257). */
export const FIRST_SUMMARY = HUB.summary!;

export const RESULT_ID = HUB_VIEW.results[0].id;

// The room (Story 8.1). The CI users play `library/test-v1`, which has library v1's room,
// so every dumped view carries its room: in the default states for these lives.

/** January's room: no moped, no licence, a whole phone, and its result's «Rommet er som
 *  før.» (ci-resultat). */
export const ROOM: Room = HUB_VIEW.room!;
/** The room's text alternative in its default states. */
export const ROOM_ALT = ROOM.alt;
/** The room's line on a result that changed nothing in it. */
export const ROOM_SAME = ROOM.results[0].outcomes[0].text;

/** February after a continue from January: a quiet month, nothing pending and no
 *  results yet (ci-stille). */
export const QUIET_VIEW = stage(ciStille);

/** February's interest chip (Story 3.1, UX-DR10/UX-DR16): the month opened on the
 *  half-saved gift in savings, so rule 2 paid interest on it (ci-stille). */
export const INTEREST_CHIP = QUIET_VIEW.hub!.chips[0];

/** April opened by a continue from March: its drawn event waits, with a paid option
 *  locked with what it lacks, since the gift left the current account at 0
 *  (ci-hendelse). Month 1 never draws an event. */
export const APRIL_EVENT_VIEW = stage(ciHendelse);
/** Surface 12 (Story 2.5): the month's stored event. */
export const EVENT_VIEW = APRIL_EVENT_VIEW;
export const APRIL_CALENDAR: NonNullable<PlayerView["calendar"]> = EVENT_VIEW.calendar!;
export const EVENT_ID = EVENT_VIEW.event!.event_id;
export const EVENT_TITLE = EVENT_VIEW.event!.title;

/** April after its event is chosen with the free option: nothing pending, the event's
 *  result appended, and the hub says something happened (ci-hendelse-valgt). */
export const APRIL_DONE_VIEW = stage(ciHendelseValgt);
export const EVENT_DONE_VIEW = APRIL_DONE_VIEW;
export const EVENT_RESULT_ID = EVENT_DONE_VIEW.results[EVENT_DONE_VIEW.results.length - 1].id;

/** December of the first year, month 12, nothing pending: the year end is due, with the
 *  moped licence teaser (ci-aarsslutt, Story 4.1). */
export const YEAR_END_VIEW = stage(ciAarsslutt);
export const YEAR_END = YEAR_END_VIEW.year!.end!;

/** Month 60 as ci-siste left it (Story 7.7): month 60's crisis ignored, so its end screen
 *  (`crisis.ended`) comes before the year end. */
export const LAST_MONTH_CRISIS_VIEW = stage(ciSiste);

/** December of the last year, month 60: the year end with the ending teaser; behind it the
 *  CTA reads «Se hvordan det gikk», and «Denne måneden» says continuing ends this life
 *  (ci-siste, with month 60's crisis end screen closed: these views are about the year end). */
export const LAST_MONTH_VIEW: PlayerView = {
  ...LAST_MONTH_CRISIS_VIEW,
  crisis: LAST_MONTH_CRISIS_VIEW.crisis && { ...LAST_MONTH_CRISIS_VIEW.crisis, ended: null },
};

/** «Denne måneden»'s sentence while month 60 is open (FR-49). */
export const LAST_SUMMARY = LAST_MONTH_VIEW.hub!.summary!;

/** After the continue in month 60: the life is completed and the hub has no CTA
 *  (ci-ferdig). */
export const COMPLETED_VIEW = stage(ciFerdig);

/** The wellbeing tile's texts and figures (Story 2.7, UX-DR13), from the dumped views:
 *  January's start values before the gift (ci-start), January after the half-saved gift
 *  (ci-resultat), and a completed life with its average (ci-ferdig). */
export const WELLBEING_START = AVATAR_VIEW.wellbeing!;
export const WELLBEING = HUB_VIEW.wellbeing!;
/** Month 60's figures with every band showing, on ci-ferdig's wellbeing. The CI life ends
 *  with every part «bra» (it saves and answers each event freely), so no seed user shows
 *  the warn and bad bands; only the figures, words and footer are set here, and every
 *  label and text comes from the dump. */
export const WELLBEING_LATE: NonNullable<PlayerView["wellbeing"]> = {
  ...COMPLETED_VIEW.wellbeing!,
  score: { value: 54, band: "warn", word: "Helt ok" },
  stress: { value: 45, band: "warn", word: "middels" },
  free_time: { value: 76, band: "good", word: "bra" },
  social: { value: 38, band: "bad", word: "lite" },
  average: { value: 61, band: "good", word: "Det går bra" },
  footer: "Snittet ditt er 61. Trivselsmålet er 50.",
};

// The phone (Story 5.1). Messages arrive only with Story 5.2, so the dumped views hold the
// copies of the events with a sender: month 60's inbox has earlier months' copies under
// «Tidligere» (ci-siste), and January's has none (ci-resultat).
export type PhonePart = NonNullable<PlayerView["phone"]>;
export type PhoneRow = PhonePart["rows"][number];
export const PHONE_EMPTY: PhonePart = HUB_VIEW.phone!;
export const PHONE_LATE: PhonePart = LAST_MONTH_VIEW.phone!;
/** The newest copy in month 60's inbox, from an earlier month. */
export const EARLIER_COPY: PhoneRow = PHONE_LATE.rows[0];
/** A copy as it shows while new (its month still open), and a second one: the shape of the
 *  view's rows in the month an event with a sender arrives. */
export const NEW_COPY: PhoneRow = { ...EARLIER_COPY, new: true };
export const NEW_COPY_2: PhoneRow = { ...PHONE_LATE.rows[1], new: true };

/** January's hub with one or two new rows in its phone. */
export function withNewRows(view: PlayerView, rows: PhoneRow[]): PlayerView {
  return { ...view, phone: { ...view.phone!, rows } };
}

/** `view` with the «Forenklet» disclosures `ids` seen by the account (Story 9.3). */
export function withSeenDisclosures(view: PlayerView, ids: readonly string[]): PlayerView {
  const explain = view.explain!;
  return {
    ...view,
    explain: {
      ...explain,
      disclosures: explain.disclosures.map((d) => ({ ...d, seen: ids.includes(d.id) })),
    },
  };
}

// Open options (Story 5.4). The CI users play test-v1, which has no open option, so the
// dumped views list none: these are the shapes the engine's `OptionView` takes for goal 3's
// experience (v1's texts), by status.
export type OpenOption = NonNullable<PhoneRow["option"]>;
const EXPERIENCE_BASE = {
  option: "experience",
  name: "Den store opplevelsen",
  description: "Interrail i åtte uker, betalt med det du har spart.",
  tip: "Det du har igjen etterpå, er bufferen din fram til du fyller 20.",
  price: 60000,
  price_text: `60\u00a0000\u00a0kr`,
  action_label: "Kjøp opplevelsen",
} as const;
/** The confirm sheet an available paid option carries (#382), in v1's draft texts. */
export const EXPERIENCE_CONFIRM: NonNullable<OpenOption["confirm"]> = {
  heading: "Vil du kjøpe dette?",
  lines: [
    `Den store opplevelsen koster 60\u00a0000\u00a0kr.`,
    `40\u00a0000\u00a0kr tas fra brukskontoen og 20\u00a0000\u00a0kr fra sparekontoen.`,
    "Kjøpet kan ikke angres.",
  ],
  confirm_label: "Kjøp opplevelsen",
};
/** The experience by status, as the bank and its offer's thread show it. */
export const EXPERIENCE: Record<OpenOption["status"], OpenOption> = {
  available: {
    ...EXPERIENCE_BASE,
    status: "available",
    status_text: null,
    locked: false,
    confirm: EXPERIENCE_CONFIRM,
  },
  missing_money: {
    ...EXPERIENCE_BASE,
    status: "missing_money",
    status_text: `Mangler 12\u00a0000\u00a0kr`,
    locked: true,
  },
  locked: { ...EXPERIENCE_BASE, status: "locked", status_text: "fra 18 år", locked: true },
  blocked: {
    ...EXPERIENCE_BASE,
    status: "blocked",
    status_text: "Du trenger en jobb først.",
    locked: true,
  },
  taken: { ...EXPERIENCE_BASE, status: "taken", status_text: "Kjøpt.", locked: true },
  expired: {
    ...EXPERIENCE_BASE,
    status: "expired",
    status_text: "Tilbudet varte ut august.",
    locked: true,
  },
};
/** `text` as Testing Library reads it: the engine's no-break spaces as plain spaces. */
export const plain = (text: string) => text.replace(/\u00a0/g, " ");
/** The experience's offer (M-040) from the bank, new in its month, with `option`. */
export function offerRow(option: OpenOption): PhoneRow {
  return {
    ...NEW_COPY,
    key: "m44-0",
    kind: "offer",
    sender_name: "Banken",
    sender_initial: "B",
    sender_colour: "bank",
    text: "Nå kan du kjøpe den store opplevelsen du har spart til.",
    option,
  };
}
/** A view whose phone holds the experience's offer and lists `listed` in the bank. */
export function withOption(
  view: PlayerView,
  thread: OpenOption,
  listed: OpenOption[] = [thread],
): PlayerView {
  return { ...view, phone: { ...view.phone!, rows: [offerRow(thread)], options: listed } };
}

// The moped in the bank (Story 8.3). test-v1 has no moped item, so the dumped views have
// no rows: these are the engine's shapes in v1's texts, month 16 with the licence.
type BelongingsPart = NonNullable<PlayerView["belongings"]>;
export type MopedOffer = BelongingsPart["moped_offers"][number];
export type OwnedMopedView = NonNullable<BelongingsPart["moped"]>;
const MOPED_TIP = "En moped taper seg i verdi for hvert år du har den.";
export const MOPED_OFFERS: MopedOffer[] = [
  {
    option: "moped",
    model: "used",
    name: "Brukt moped",
    description:
      "Rundt sju-åtte år gammel, fra en privat selger. Forsikring og bensin kommer i tillegg.",
    tip: MOPED_TIP,
    price: 11645,
    price_text: `11\u00a0645\u00a0kr`,
    status: "available",
    status_text: null,
    action_label: "Kjøp brukt moped",
    locked: false,
    confirm: {
      heading: "Vil du kjøpe dette?",
      lines: [
        `Brukt moped koster 11\u00a0645\u00a0kr.`,
        "Pengene tas fra brukskontoen.",
        "Kjøpet kan ikke angres.",
      ],
      confirm_label: "Kjøp brukt moped",
    },
  },
  {
    option: "moped",
    model: "new",
    name: "Ny moped",
    description: "Helt ny, rett fra butikken. Forsikring og bensin kommer i tillegg.",
    tip: MOPED_TIP,
    price: 29000,
    price_text: `29\u00a0000\u00a0kr`,
    status: "missing_money",
    status_text: `Mangler 9\u00a0000\u00a0kr`,
    action_label: "Kjøp ny moped",
    locked: true,
  },
];
/** The used moped bought in month 16, in month 40: worth 8 152 kr. */
export const OWNED_MOPED: OwnedMopedView = {
  model: "used",
  name: "Mopeden din",
  value: 8152,
  value_text: `8\u00a0152\u00a0kr`,
  value_label: "Verdi nå",
  sub: [
    `Kjøpt for 11\u00a0645\u00a0kr.`,
    `Forsikring 250\u00a0kr i måneden, og bensin deler av året.`,
  ],
  action_label: "Selg",
  locked: false,
  sheet_heading: "Selge mopeden?",
  sheet_value: `Du får 8\u00a0152\u00a0kr nå.`,
  sheet_changes:
    "Fra neste måned slipper du forsikring og bensin, og du tar bussen igjen. Mopeden " +
    "forsvinner fra rommet ditt.",
  sheet_confirm: "Selg mopeden",
};
/** A view whose bank has the moped's rows, or the moped owned. */
export function withMoped(
  view: PlayerView,
  offers: MopedOffer[],
  moped: OwnedMopedView | null = null,
): PlayerView {
  return { ...view, belongings: { moped_offers: offers, moped } };
}

// The gift moped (Story 8.4): M-081 from Mamma in month 17 (May), a drawn offer, and the
// gift card `belongings` gives, in v1's texts. test-v1 has no M-081, so the dumped views
// have none.
export type GiftMopedView = NonNullable<BelongingsPart["gift"]>;
const GIFT_BASE: GiftMopedView = {
  month: 17,
  name: "Brukt moped i gave",
  description:
    "Rundt sju-åtte år gammel. Den er gratis, men forsikring og bensin kommer i tillegg.",
  tip: MOPED_TIP,
  value_text: `Verdi 11\u00a0645\u00a0kr`,
  status: "available",
  status_text: null,
  action_label: "Ta imot",
  locked: false,
};
export const GIFT_MOPED: Record<GiftMopedView["status"], GiftMopedView> = {
  available: GIFT_BASE,
  taken: { ...GIFT_BASE, status: "taken", status_text: "Du tok imot mopeden.", locked: true },
  expired: {
    ...GIFT_BASE,
    status: "expired",
    status_text: "Tilbudet varte ut mai.",
    locked: true,
  },
  blocked: {
    ...GIFT_BASE,
    status: "blocked",
    status_text: "Du har allerede en moped.",
    locked: true,
  },
};
/** A view whose phone holds M-081 (row `m17-0`) and whose `belongings` has `gift`. */
export function withGift(view: PlayerView, gift: GiftMopedView | null): PlayerView {
  const row: PhoneRow = {
    ...NEW_COPY,
    key: "m17-0",
    kind: "offer",
    sender_name: "Mamma",
    sender_initial: "M",
    sender_colour: "family",
    text: "Ola, du har flaks! Onkel Per skal kvitte seg med den gamle mopeden sin.",
    month: 17,
    month_label: "mai",
    month_name: "mai",
    age: 16,
    age_label: "16 år",
    option: null,
    drawn_offer: "gift_moped",
  };
  return {
    ...view,
    phone: { ...view.phone!, rows: [row], options: [] },
    belongings: { moped_offers: [], moped: null, gift },
  };
}

type BankPart = NonNullable<PlayerView["bank"]>;
type Direction = BankPart["directions"][number];

/** The bank (surface 17, Story 3.1) after the half-saved gift: the gift in savings,
 *  nothing on the current account, and January's three entries (ci-resultat). */
export const BANK: BankPart = HUB_VIEW.bank!;

/** The engine's reason when a direction's source is empty (ci-resultat's current). */
export const EMPTY_SOURCE_REASON = BANK.directions.find((d) => d.max < d.min)!.locked_reason!;

const NBSP = "\u00a0";

/** The engine's kroner format for a whole amount ≥ 0: «12 300 kr». */
export const kr = (amount: number) =>
  `${String(amount).replace(/\B(?=(\d{3})+$)/g, NBSP)}${NBSP}kr`;

/** `text` with its upper bound «til <from>» replaced: a range text's `max` (a BSU hint
 *  names the cap left after it, Story 3.2). */
function maxReplaced(text: string, from: string, to: string): string {
  return text.replace(`til ${from}`, `til ${to}`);
}

/** A dumped direction with another `max`: no seed user holds every balance, so a test
 *  that needs one (after a transfer, or another device's change) sets it here, with the
 *  dumped texts as the template. */
function withMax(direction: Direction, max: number): Direction {
  return {
    ...direction,
    max,
    max_text: kr(max),
    range_hint: maxReplaced(direction.range_hint, direction.max_text, kr(max)),
    range_error: maxReplaced(direction.range_error, direction.max_text, kr(max)),
    // The dumped reason of an empty source is the direction's own («Til BSU» has its own).
    locked_reason: max < direction.min ? (direction.locked_reason ?? EMPTY_SOURCE_REASON) : null,
  };
}

/** The dumped bank with other balances and entries: a state no seed user reaches. The
 *  BSU's row and withdrawal are `withBsu`'s. */
export function bank(current: number, savings: number, entries = BANK.entries): BankPart {
  const amounts = { current, savings, bsu: 0 };
  return {
    ...BANK,
    accounts: BANK.accounts.map((account) => ({
      ...account,
      amount: amounts[account.key],
      amount_text: kr(amounts[account.key]),
    })),
    entries,
    directions: BANK.directions.map((d) => withMax(d, amounts[d.source])),
  };
}

/** The engine's BSU texts (library v1, Story 3.2); no seed user has a BSU. */
export const BSU_TEXTS = {
  title: "BSU",
  sub: "Gir 5,61\u00a0% rente i året",
  closedSub: "Avsluttet",
  closedReason: "BSU-en er avsluttet.",
  capReason: "Årets BSU-tak er brukt opp.",
  sentence: "BSU-en avsluttes for resten av spillet.",
};

/** `base` with an open BSU holding `amount`, `clawback` of it deductions received; or a
 *  closed one (`closed`), whose row reads «Avsluttet» and whose deposit is locked. */
export function withBsu(
  base: BankPart,
  amount: number,
  { clawback = 0, closed = false, capLeft = 27500 } = {},
): BankPart {
  const payout = amount - clawback;
  const row = {
    key: "bsu" as const,
    title: BSU_TEXTS.title,
    sub: closed ? BSU_TEXTS.closedSub : BSU_TEXTS.sub,
    amount: closed ? 0 : amount,
    amount_text: kr(closed ? 0 : amount),
  };
  return {
    ...base,
    accounts: [...base.accounts.filter((a) => a.key !== "bsu"), row],
    directions: base.directions.map((d) => {
      if (d.kind !== "bsu_deposit") return d;
      const hint = d.range_hint.replace(/BSU-tak: .*$/, `BSU-tak: ${kr(capLeft)}.`);
      const reason = closed
        ? BSU_TEXTS.closedReason
        : capLeft < 1
          ? BSU_TEXTS.capReason
          : d.locked_reason;
      return { ...d, cap_left: capLeft, range_hint: hint, locked_reason: reason };
    }),
    bsu_withdraw: closed
      ? null
      : {
          payout,
          clawback,
          payout_text: kr(payout),
          clawback_text: kr(clawback),
          sentence: BSU_TEXTS.sentence,
          locked_reason: null,
        },
  };
}

type Spending = BankPart["spending"];
type Level = Spending["levels"][number]["level"];

/** The engine's lock in month 60 (FR-49): a change there would land in a month that never
 *  comes (ci-siste, Story 3.3). */
export const LAST_MONTH_LOCK = LAST_MONTH_VIEW.bank!.spending.locked_reason!;

/** The running everyday costs at month 60 (ci-siste, Story 3.3): four event options, none
 *  bound any more, here open to stop as in an earlier month (month 60 locks them). */
export const LATE_COSTS: BankPart["everyday_costs"] = LAST_MONTH_VIEW.bank!.everyday_costs.map(
  (cost) => ({ ...cost, stop_locked_reason: null }),
);

/** The engine's spending texts for a month with a wage (library v1, Story 3.3); no seed
 *  user has a wage before Epic 6. */
export const SPENDING_TEXTS = {
  appliesFrom: (month: string) => `Gjelder fra ${month}`,
  bindingReason: (month: string) => `Bindingstiden varer ut ${month}.`,
};

/** `base` with a wage's spending: each level's kroner, the level in use, and one picked for
 *  next month (`chosen`, with «Gjelder fra <next>»). With a wage the no-wage note is gone. */
export function withSpending(
  base: BankPart,
  amounts: Record<Level, number>,
  { current = "normal" as Level, chosen = null as Level | null, next = "februar" } = {},
): BankPart {
  return {
    ...base,
    spending: {
      ...base.spending,
      note: null,
      applies_from: chosen ? SPENDING_TEXTS.appliesFrom(next) : null,
      levels: base.spending.levels.map((level) => ({
        ...level,
        amount: amounts[level.level],
        amount_text: kr(amounts[level.level]),
        current: level.level === current,
        chosen: level.level === chosen,
      })),
    },
  };
}

/** `base` with these running everyday costs. */
export function withCosts(base: BankPart, costs: BankPart["everyday_costs"]): BankPart {
  return { ...base, everyday_costs: costs };
}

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

/** The answer to a continue: no result to show. */
export const QUIET_ENVELOPE = envelope(QUIET_VIEW, {
  result: { result_id: null, replayed: false },
});

type LifeGoalCard = NonNullable<BankPart["life_goal"]>;

/** The engine's life-goal texts (library v1, Story 3.6); the seed users all have goal 1,
 *  so goals 2 and 3 and the marking after the plan are built here from them. */
export const GOAL_TEXTS = {
  heading: (goal: string) => `Livsmål: ${goal}`,
  saved: "Spart",
  available: "Tilgjengelig",
  lowest: (month: string) => `Lavest fra ${month}`,
  target: "Målet",
  debt: "Gjeld",
  bufferRule: (month: string) =>
    `Fra ${month} teller den laveste summen ved slutten av hver måned, og du må være uten gjeld når du fyller 20.`,
  bought: "Opplevelsen er kjøpt. Målet er nådd hvis du ikke er i minus når du fyller 20.",
  afterPlan: "Etter planlagte aktiviteter",
  beforePlan: (percent: string) => `Før planen: ${percent}.`,
};

/** The engine's percent format: «42 %». */
export const pct = (percent: number) => `${percent}${NBSP}%`;

/** A goal row as the engine gives it, for an amount ≥ 0. */
export const goalRow = (label: string, amount: number) => ({
  label,
  amount,
  amount_text: kr(amount),
});

/** `base` with another life-goal card (the dumped one is goal 1's, ci-resultat). */
export function withGoal(base: BankPart, card: Partial<LifeGoalCard>): BankPart {
  return { ...base, life_goal: { ...base.life_goal!, ...card } };
}
