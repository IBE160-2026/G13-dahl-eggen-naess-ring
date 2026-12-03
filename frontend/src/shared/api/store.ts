// The game store's state (AD-18). Only shared/api/ writes it: getGame and sendAction feed
// it, and reset() clears it. Components read it through useGame() in ./game.ts.
import type { components } from "./schema";

export type GameEnvelope = components["schemas"]["GameEnvelope"];
export type PlayerView = components["schemas"]["PlayerView"];

/** The page-session record: never persisted, cleared when `playthrough_id` changes. Later
 *  stories add recapDue, playAgain, dismissed gates, shownResult and the rest. */
export type PageSession = { playthroughId: string | null };

export type GameStoreState = {
  envelope: GameEnvelope | null;
  session: PageSession | null;
  /** A game request is in flight: every game control is locked («Lagrer …»). */
  pending: boolean;
  /** One line of UI chrome under the controls, e.g. after a refusal. */
  chrome: string | null;
};

export const EMPTY_STORE: GameStoreState = {
  envelope: null,
  session: null,
  pending: false,
  chrome: null,
};

let state: GameStoreState = EMPTY_STORE;
const listeners = new Set<() => void>();

function emit(next: GameStoreState): void {
  state = next;
  for (const listener of listeners) listener();
}

export function getSnapshot(): GameStoreState {
  return state;
}

export function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** Takes in a newer envelope. The first envelope into an empty store isn't a change of
 *  playthrough; going from one `playthrough_id` (or none) to another is, and clears the
 *  page-session record. Stale-response ordering comes with Story 2.8. */
export function acceptEnvelope(envelope: GameEnvelope): void {
  const id = envelope.state.playthrough_id;
  const session = state.session && state.session.playthroughId === id ? state.session : null;
  emit({ ...state, envelope, session: session ?? { playthroughId: id } });
}

/** A refusal's view replaces the held one; the envelope's other fields stay. */
export function acceptView(view: PlayerView): void {
  if (!state.envelope) return;
  acceptEnvelope({ ...state.envelope, state: view });
}

export function setPending(pending: boolean): void {
  emit({ ...state, pending });
}

export function setChrome(chrome: string | null): void {
  emit({ ...state, chrome });
}

/** Called by reset() only. */
export function clearStore(): void {
  emit(EMPTY_STORE);
}
