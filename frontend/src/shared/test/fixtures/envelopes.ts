// Game envelopes for unit tests, written by hand for Story 2.2 in the shape GET /api/game
// returns. Story 2.9 replaces them with views dumped from the seed states (AD-20).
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
  life: { goal: null },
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

export const SETUP_VIEW: PlayerView = {
  status: "active",
  playthrough_id: PLAYTHROUGH_ID,
  state_version: 1,
  plan_version: 0,
  pending: "setup_gift",
  nickname: "Mak",
  life: { goal: { id: "save_big", name: "Spare til noe stort" } },
  start: null,
};

export const HUB_VIEW: PlayerView = { ...SETUP_VIEW, pending: "none" };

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
export const SETUP_ENVELOPE = envelope(SETUP_VIEW, {
  result: { result_id: null, replayed: false },
});
