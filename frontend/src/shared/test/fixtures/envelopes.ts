// Game envelopes for unit tests, written by hand for Stories 2.2-2.4 in the shape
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
  avatar: null,
  gift: null,
  life: { goal: null, look: "look-1" },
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
  life: { goal: { id: "save_big", name: "Spare til noe stort" }, look: "look-1" },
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
  avatar: null,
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
  start: null,
};

export const RESULT_ID = "1-1";

/** After «Spar halvparten, bruk resten» on the 18 000 kr gift. */
export const HUB_VIEW: PlayerView = {
  ...SETUP_VIEW,
  state_version: 3,
  pending: "none",
  gift: null,
  results: [
    {
      id: RESULT_ID,
      heading: "Du sparte halvparten.",
      scene: { alt: "Speilbildet smiler: Litt av begge", marker: "Litt av begge" },
      chips: [
        { kind: "saved", amount: 9000, text: `9${NBSP}000${NBSP}kr på sparekontoen` },
        { kind: "spent", amount: -9000, text: `−9${NBSP}000${NBSP}kr brukt` },
      ],
      outcomes: [
        { direction: "up", text: `Sparekontoen: 0${NBSP}kr → 9${NBSP}000${NBSP}kr` },
        { direction: "down", text: `Brukskontoen: 18${NBSP}000${NBSP}kr → 0${NBSP}kr` },
        { direction: "same", text: "Rommet er som før." },
      ],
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
