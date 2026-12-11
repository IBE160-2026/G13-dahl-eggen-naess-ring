// The game store's state (AD-18). Only shared/api/ writes it: getGame and sendAction feed
// it, and reset() clears it. Components read it through useGame() in ./game.ts.
import type { components } from "./schema";

export type GameEnvelope = components["schemas"]["GameEnvelope"];
export type PlayerView = components["schemas"]["PlayerView"];
type GameRequest = components["schemas"]["GameRequest"];
export type MessageRow = components["schemas"]["MessageRowView"];

/** The page-session record: never persisted, cleared when `playthrough_id` changes.
 *  `playAgain` (Story 4.6) puts the start screens up over a `completed` life: «Spill på nytt»
 *  and the menu's «Start et nytt liv» set it, and only the life-goal screen sends the start
 *  (AD-17). The new life's `playthrough_id` clears the record, and the flag with it.
 *  `shownResult` is the result entry the player has yet to close with «Fortsett»: set by an
 *  action's answer that names one, so a reload shows no result gate (AD-17).
 *  `closedYearEnd` is the month whose year end was closed (Story 4.1): with the record's
 *  `playthroughId` it keys the closed gate as (`playthrough_id`, month), so a reload may show
 *  the year end once more. `savedMonth` is the month «Ferdig for nå» closed it in: the hub
 *  shows the saved line while that month is open. `closedCrisisEnd` is the month whose crisis
 *  end screen was closed with «Fortsett» (Story 7.7), keyed the same way.
 *  `openedMessages` holds the keys of the phone's rows opened in this page, and
 *  `toastClosedMonth` the month whose message toast was closed (Story 5.1). Reading is
 *  never sent to the server or stored (FR-54): a reload shows the marks and the toast
 *  again. `openedMonth` is the month this page saw open (`acceptEnvelope`): only then
 *  does the hub announce the month's new messages, so a load or a reload, the recap's
 *  included, announces nothing.
 *  `recapDue` puts the recap gate up (Story 4.3): raised by `acceptEnvelope`'s one rule,
 *  cleared by the recap's button (`closeRecap`) and by any view that can't show a recap (a
 *  setup step, or a life no longer active). `recapClosedFor` is the `last_action_at` the
 *  recap was closed for, so one break never raises it twice.
 *  `seenDisclosures` holds the «Forenklet» disclosures marked as seen in this page (Story
 *  9.3): `seeDisclosure` adds one after the server stored it, so the note goes with no
 *  refetch. The view's own `seen` is the account's record; this only bridges the page until
 *  the next view carries it. Never written before the server answered (AD-18). */
export type PageSession = {
  playthroughId: string | null;
  shownResult: string | null;
  closedYearEnd?: number | null;
  closedCrisisEnd?: number | null;
  savedMonth?: number | null;
  openedMessages: readonly string[];
  toastClosedMonth: number | null;
  openedMonth?: number | null;
  recapDue?: boolean;
  recapClosedFor?: string | null;
  playAgain?: boolean;
  seenDisclosures?: readonly string[];
};

/** A fresh page-session record for `playthroughId`. */
export function newPageSession(playthroughId: string | null): PageSession {
  return { playthroughId, shownResult: null, openedMessages: [], toastClosedMonth: null };
}

/** The game action that is out, until it settles (Story 2.8). A screen that remounts reads
 *  from it which control reads «Lagrer …»; a retry resends `request` as stored, never a
 *  body rebuilt from a newer view. */
export type PendingAction = {
  action: GameRequest["action"];
  request: GameRequest;
  /** `client_times.saving_notice_s` has passed: «Prøver fortsatt …» and «Prøv igjen». */
  stillTrying: boolean;
};

/** The last amount refusal (Story 3.1) of the view the player acted on: its code and the
 *  server's message, for the amount field. The next action, or the field's screen closing,
 *  clears it. */
export type Refusal = { code: string; message: string };

export type GameStoreState = {
  envelope: GameEnvelope | null;
  session: PageSession | null;
  /** A game action is out: every game control is locked («Lagrer …»). */
  pendingAction: PendingAction | null;
  /** No network, or a game request failed in transport and no answer has come since: every
   *  game control is locked and the offline bar shows (FR-8). */
  offline: boolean;
  /** One line of UI chrome under the controls, e.g. after a refusal. */
  chrome: string | null;
  /** The last amount refusal for the amount field, until the next action is sent. */
  refusal: Refusal | null;
  /** The sequence number of the request whose envelope is held (0: none). */
  heldSeq: number;
  /** When the held envelope arrived (`Date.now()`), for the idle refetch (FR-8). */
  lastAnswerAt: number | null;
  /** A login or a completed reset cleared the store (Story 4.3): the first envelope taken
   *  raises the recap whatever the break. That envelope, or a plain reset(), clears it. */
  recapOnEntry: boolean;
};

export const EMPTY_STORE: GameStoreState = {
  envelope: null,
  session: null,
  pendingAction: null,
  offline: false,
  chrome: null,
  refusal: null,
  heldSeq: 0,
  lastAnswerAt: null,
  recapOnEntry: false,
};

let state: GameStoreState = EMPTY_STORE;
const listeners = new Set<() => void>();
// Never reset: a request sent after reset() still numbers above every earlier one.
let sequence = 0;
let settledWaiters: (() => void)[] = [];

function emit(next: GameStoreState): void {
  state = next;
  if (state.pendingAction === null && settledWaiters.length > 0) {
    const waiters = settledWaiters;
    settledWaiters = [];
    for (const waiter of waiters) waiter();
  }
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

/** The next client sequence number; every game request takes one when it is sent (AD-18). */
export function nextSeq(): number {
  sequence += 1;
  return sequence;
}

/** Resolves once no game action is out: a `GET` waits for it (AD-18). */
export function actionSettled(): Promise<void> {
  if (state.pendingAction === null) return Promise.resolve();
  return new Promise((resolve) => settledWaiters.push(resolve));
}

const SETUP_STEPS: ReadonlySet<string> = new Set(["setup_avatar", "setup_gift"]);

/** A setup step is pending: no recap, it would reveal the pengegave (FR-16). */
function isSetup(view: PlayerView): boolean {
  return SETUP_STEPS.has(view.pending);
}

/** The life can show a recap: active, and no setup step pending (the engine's own rule
 *  for `year.recap`). A completed life gets its ending instead (Story 4.4). */
function recapEligible(view: PlayerView): boolean {
  return view.status === "active" && !isSetup(view);
}

/** The month `view` opens after `held`, in this page (Story 5.1): an active life moved to
 *  another month, or out of setup into its first. Null when no month opened. */
function monthOpened(held: PlayerView, view: PlayerView): number | null {
  const month = view.calendar?.month ?? null;
  if (month === null || view.status !== "active" || isSetup(view)) return null;
  if (held.calendar?.month !== month || isSetup(held)) return month;
  return null;
}

/** The break reached `recap_threshold`: `server_time − last_action_at`, both the
 *  envelope's own, never the device clock (AD-17). False with no `last_action_at`, and for
 *  the break the recap was already closed for. */
function gapReached(envelope: GameEnvelope, session: PageSession | null): boolean {
  const at = envelope.state.last_action_at;
  if (at === null || at === undefined) return false;
  if (session?.recapClosedFor === at) return false;
  const gap = Date.parse(envelope.server_time) - Date.parse(at);
  return gap >= envelope.recap_threshold * 1000;
}

/** Takes in the envelope of the request numbered `seq`, if it is newer than the held one:
 *  its request was sent later and, for the same `playthrough_id`, its `state_version` isn't
 *  lower (AD-18). Returns whether it was taken. The first envelope into an empty store isn't
 *  a change of playthrough; going from one `playthrough_id` (or none) to another is, and
 *  clears the page-session record. `shownResult`, when given, is set in the same update, so
 *  no render shows the gate behind the result in between.
 *
 *  The recap (Story 4.3) has one rule: an eligible life raises `recapDue` on the first
 *  envelope into an empty store after a login or a reset (`recapOnEntry`), or when the break
 *  reached the threshold on that first envelope or on a `raise` call (a bfcache restore, or
 *  the check before an input after a tab return). A view that can't show it (a setup step,
 *  or a life that is no longer active) clears it. A stale envelope, not taken, raises
 *  nothing. */
export function acceptEnvelope(
  envelope: GameEnvelope,
  seq: number,
  shownResult?: string | null,
  raise = false,
): boolean {
  if (seq <= state.heldSeq) return false;
  const view = envelope.state;
  const id = view.playthrough_id;
  const held = state.envelope?.state;
  if (held && held.playthrough_id === id && view.state_version < held.state_version) {
    return false;
  }
  const first = state.envelope === null;
  const kept = state.session && state.session.playthroughId === id ? state.session : null;
  let session = kept ?? newPageSession(id);
  if (shownResult !== undefined && shownResult !== null) session = { ...session, shownResult };
  // Not on the first envelope: a load opens no month in this page.
  const opened = kept && held ? monthOpened(held, view) : null;
  if (opened !== null) session = { ...session, openedMonth: opened };
  const gap = () => gapReached(envelope, kept);
  const due = recapEligible(view) && ((first && (state.recapOnEntry || gap())) || (raise && gap()));
  const recapDue = recapEligible(view) && ((kept?.recapDue ?? false) || due);
  if ((session.recapDue ?? false) !== recapDue) session = { ...session, recapDue };
  emit({
    ...state,
    envelope,
    session,
    heldSeq: seq,
    lastAnswerAt: Date.now(),
    recapOnEntry: false,
  });
  return true;
}

/** Opens the gate of the player's own result whose envelope came too late: a `GET` sent after
 *  its request was taken first (the wait behind an action is capped). Only when the held view
 *  is the very state the result led to (same `playthrough_id` and `state_version`), so a move
 *  made after it never shows an old result. Returns whether it opened. */
export function showLateResult(view: PlayerView, resultId: string): boolean {
  const held = state.envelope?.state;
  if (!held || !state.session) return false;
  if (held.playthrough_id !== view.playthrough_id || held.state_version !== view.state_version) {
    return false;
  }
  emit({ ...state, session: { ...state.session, shownResult: resultId } });
  return true;
}

/** «Fortsett»: the result gate closes. */
export function closeResult(): void {
  if (!state.session || state.session.shownResult === null) return;
  emit({ ...state, session: { ...state.session, shownResult: null } });
}

/** «Fortsett» or «Ferdig for nå» on the year end of `month`: it closes in this page session.
 *  `saved` («Ferdig for nå») also shows the hub's line that everything is saved. */
export function closeYearEnd(month: number, saved: boolean): void {
  if (!state.session) return;
  const session = { ...state.session, closedYearEnd: month, savedMonth: saved ? month : null };
  emit({ ...state, session });
}

/** «Fortsett» on the crisis end screen of `month` (Story 7.7): it closes in this page
 *  session; nothing is sent. */
export function closeCrisisEnd(month: number): void {
  if (!state.session) return;
  emit({ ...state, session: { ...state.session, closedCrisisEnd: month } });
}

/** The recap's button: the recap closes for the held view's break (Story 4.3). */
export function closeRecap(): void {
  if (!state.session || !state.session.recapDue) return;
  const recapClosedFor = state.envelope?.state.last_action_at ?? null;
  emit({ ...state, session: { ...state.session, recapDue: false, recapClosedFor } });
}

/** «Spill på nytt», or «Start et nytt liv» on a finished life (Story 4.6): the start
 *  screens show while the held view is `completed` or `ended`. Nothing is sent. */
export function playAgain(): void {
  const status = state.envelope?.state.status;
  if (!state.session || state.session.playAgain) return;
  if (status !== "completed" && status !== "ended") return;
  emit({ ...state, session: { ...state.session, playAgain: true } });
}

/** A row of the phone was opened (Story 5.1): its mark goes, in this page only. */
export function openMessage(key: string): void {
  if (!state.session || state.session.openedMessages.includes(key)) return;
  const openedMessages = [...state.session.openedMessages, key];
  emit({ ...state, session: { ...state.session, openedMessages } });
}

/** A «Forenklet» disclosure the server stored as seen (Story 9.3): its note goes, and it
 *  stays behind the (i). Only ./disclosures.ts calls it, after a 204. */
export function seeDisclosure(id: string): void {
  if (!state.session || (state.session.seenDisclosures ?? []).includes(id)) return;
  const seenDisclosures = [...(state.session.seenDisclosures ?? []), id];
  emit({ ...state, session: { ...state.session, seenDisclosures } });
}

/** The message toast was closed with × or Esc (Story 5.1): it stays closed this month. */
export function closeToast(month: number): void {
  if (!state.session || state.session.toastClosedMonth === month) return;
  emit({ ...state, session: { ...state.session, toastClosedMonth: month } });
}

/** A new row not opened in this page: it has the dot and bold text, and it counts
 *  (FR-54, UX-DR40). An earlier month's row is never new. */
export function isUnread(row: MessageRow, session: PageSession | null): boolean {
  return row.new && !(session?.openedMessages ?? []).includes(row.key);
}

/** The phone's unread rows, in the view's order. */
export function unreadMessages(view: PlayerView, session: PageSession | null): MessageRow[] {
  return (view.phone?.rows ?? []).filter((row) => isUnread(row, session));
}

/** The tabs' dots (UX-DR40, Story 6.1): Plan while the open month has free evenings left
 *  and the plan can be changed (none on a life that is over). Story 6.6: Jobb while an
 *  hours answer or an extra-shift offer waits for its answer (the engine's `job.dot`). */
export function tabDots(view: PlayerView): { Plan: boolean; Jobb: boolean } {
  return {
    Plan: (view.plan?.free ?? 0) > 0 && !view.plan?.locked_reason,
    Jobb: view.job?.dot ?? false,
  };
}

/** What the toast shows (UX-DR18): the first unread row in the view's order and how many
 *  more there are; null with none, or once the toast was closed this month. */
export function toastOf(
  view: PlayerView,
  session: PageSession | null,
): { row: MessageRow; more: number } | null {
  const unread = unreadMessages(view, session);
  const month = view.calendar?.month ?? null;
  if (unread.length === 0 || month === null || session?.toastClosedMonth === month) return null;
  return { row: unread[0], more: unread.length - 1 };
}

/** A refusal's view replaces the held one, by the same rule as an envelope; the envelope's
 *  other fields stay. */
export function acceptView(view: PlayerView, seq: number): boolean {
  if (!state.envelope) return false;
  return acceptEnvelope({ ...state.envelope, state: view }, seq);
}

export function setPendingAction(pendingAction: PendingAction | null): void {
  emit({ ...state, pendingAction });
}

/** The pending action is still out after `saving_notice_s`. */
export function setStillTrying(): void {
  if (!state.pendingAction || state.pendingAction.stillTrying) return;
  emit({ ...state, pendingAction: { ...state.pendingAction, stillTrying: true } });
}

export function setOffline(offline: boolean): void {
  if (state.offline === offline) return;
  emit({ ...state, offline });
}

export function setChrome(chrome: string | null): void {
  emit({ ...state, chrome });
}

export function setRefusal(refusal: Refusal | null): void {
  if (state.refusal === refusal) return;
  emit({ ...state, refusal });
}

/** Called by reset() only. `recapOnEntry`: a login or a completed reset, so the first
 *  envelope after it raises the recap. */
export function clearStore(recapOnEntry = false): void {
  emit({ ...EMPTY_STORE, recapOnEntry });
}
