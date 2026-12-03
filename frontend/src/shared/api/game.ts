// The game client (AD-18): the store's hook and the one way to send a game action.
// sendAction is single-flight: while a request is out, every game control is locked and
// reads «Lagrer …». It builds {request_id, playthrough_id, month, action} from the view the
// player acted on, with a new request_id per action. An answer naming a result opens the
// result gate. Nothing is retried in this story.
import { useSyncExternalStore } from "react";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { getGame, postAction, type GameAction, type PlayerView } from "./client";
import {
  FIGURES_CHANGED_MESSAGE,
  OTHER_DEVICE_MESSAGE,
  SAVING_MESSAGE,
  TRANSPORT_MESSAGE,
} from "./messages";
import { reset } from "./reset";
import {
  EMPTY_STORE,
  acceptEnvelope,
  acceptView,
  getSnapshot,
  setChrome,
  setPending,
  subscribe,
  type GameStoreState,
} from "./store";

export type { GameStoreState } from "./store";

/** What a sendAction call came to. The screen only acts on `logged-out` (it routes);
 *  everything else is already in the store. */
export type SendOutcome =
  "sent" | "busy" | "refused" | "refetched" | "logged-out" | "transport" | "aborted";

let inFlight = false;

function monthFor(action: GameAction, shown: PlayerView): number {
  // A start opens month 1 (AD-4). Later actions send the month of the view acted on.
  if (action.type === "start") return 1;
  if (shown.calendar) return shown.calendar.month;
  throw new Error(`no month to send ${action.type} with`);
}

export async function sendAction(action: GameAction, shown: PlayerView): Promise<SendOutcome> {
  if (inFlight) return "busy";
  inFlight = true;
  setChrome(null);
  setPending(true);
  announce(SAVING_MESSAGE);
  try {
    const result = await postAction({
      request_id: crypto.randomUUID(),
      playthrough_id: shown.playthrough_id,
      month: monthFor(action, shown),
      action,
    });
    if (result.kind === "ok") {
      // A result to show (replayed or not) opens the result gate in the same update.
      acceptEnvelope(result.data, result.data.result?.result_id ?? null);
      return "sent";
    }
    if (result.kind === "aborted") return "aborted";
    if (result.kind === "transport") {
      setChrome(TRANSPORT_MESSAGE);
      announce(TRANSPORT_MESSAGE);
      return "transport";
    }
    if (result.status === 401) {
      reset();
      return "logged-out";
    }
    const view = result.error.state;
    if (view) {
      acceptView(view);
      // Another playthrough: another device. game_changed on the same one: newer figures
      // (Story 2.2). Every other refusal (already_chosen, invalid_option, …) says its own.
      const message =
        view.playthrough_id !== shown.playthrough_id
          ? OTHER_DEVICE_MESSAGE
          : result.error.code === "game_changed"
            ? FIGURES_CHANGED_MESSAGE
            : result.error.message;
      setChrome(message);
      announce(message);
      return "refused";
    }
    // A refusal without a view (a bad body): ask for the current game once. Its own 401
    // and network failure are handled as above.
    const refetch = await getGame();
    if (refetch.kind === "refused" && refetch.status === 401) {
      reset();
      return "logged-out";
    }
    if (refetch.kind === "transport") {
      setChrome(TRANSPORT_MESSAGE);
      announce(TRANSPORT_MESSAGE);
      return "transport";
    }
    return "refetched";
  } finally {
    inFlight = false;
    setPending(false);
  }
}

function getServerSnapshot(): GameStoreState {
  return EMPTY_STORE;
}

/** The game store, for components. They read the view and never derive a figure. */
export function useGame(): GameStoreState {
  return useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
}
