// The game store's state (AD-18). Only shared/api/ writes it: getGame and sendAction feed
// it, and reset() clears it. Components read it through useGame() in ./game.ts.
import type { components } from "./schema";

export type GameEnvelope = components["schemas"]["GameEnvelope"];
export type PlayerView = components["schemas"]["PlayerView"];

/** The page-session record: never persisted, cleared when `playthrough_id` changes. Later
 *  stories add recapDue, playAgain, dismissed gates and the rest.
 *  `shownResult` is the result entry the player has yet to close with «Fortsett»: set by an
 *  action's answer that names one, so a reload shows no result gate (AD-17). */
export type PageSession = { playthroughId: string | null; shownResult: string | null };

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
 *  page-session record. `shownResult`, when given, is set in the same update, so no
 *  render shows the gate behind the result in between. Stale-response ordering comes with
 *  Story 2.8. */
export function acceptEnvelope(envelope: GameEnvelope, shownResult?: string | null): void {
  const id = envelope.state.playthrough_id;
  const kept = state.session && state.session.playthroughId === id ? state.session : null;
  let session = kept ?? { playthroughId: id, shownResult: null };
  if (shownResult !== undefined && shownResult !== null) session = { ...session, shownResult };
  emit({ ...state, envelope, session });
}

/** «Fortsett»: the result gate closes. */
export function closeResult(): void {
  if (!state.session || state.session.shownResult === null) return;
  emit({ ...state, session: { ...state.session, shownResult: null } });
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
