// The game client (AD-18): the store's hook, the one way to send a game action, and the
// rules that keep a choice safe across a dropped connection and another device (Story 2.8).
//
// sendAction is single-flight: while an action is out, every game control is locked and
// the chosen one reads «Lagrer …». It builds {request_id, playthrough_id, month, action}
// from the view the player acted on, with a new request_id per action, and keeps the
// pending action in the store, so a remounted screen, «Prøv igjen», `online` and reset()
// all act on the same request. A transport failure is retried with the same body 2, 5 and
// 10 s after each failure, then every 30 s while the tab is visible. An `internal_error` is
// the server's answer, not a lost connection (retro B5, herding 6): it never sets offline,
// and it clears an offline state a transport failure set. It is retried once on the same
// schedule, with the same request_id; a second one ends the operation (an action, the check
// before an input, or a `GET`) with the transport chrome line. An input made while a `GET`
// retries after an `internal_error` (waiting or out) cancels that retry and goes out. After
// `saving_notice_s` the option reads
// «Prøver fortsatt …» and «Prøv igjen» shows. While offline nothing is sent or queued. Before
// an input after `idle_refetch_s` or a return to the tab, the game is fetched first, and the
// input is dropped if the game moved on. An answer naming a result opens the result gate.
// These retries are the only timed requests (AD-10). An amount refusal of the view the
// player acted on is kept in the store for the amount field until the next action, and it
// skips the chrome line, while an amount field is on screen (`holdAmountField`); with none,
// it is a chrome notice, «Pengene ble ikke flyttet.» and the server's message. When the
// refused view's `max` for the acted-on direction differs from the one shown, the field
// shows the new range and the chrome line says another device changed it (Story 3.1); for a
// BSU deposit its `cap_left` counts too, so a cap used up elsewhere is a change (Story 3.2).
//
// The recap (Story 4.3): the check before an input after a return to the tab, and the fetch
// after a bfcache restore (`pageshow`), may raise the recap when the break reached
// `recap_threshold` (the rule is the store's `acceptEnvelope`). When the check raises it,
// the input is dropped silently and the live region is emptied of «Lagrer …»: the recap
// gate's heading is the announcement, or, after a redirect from /penger or /aaret, the
// focused h1 (a fresh FocusManager doesn't announce its first gate). A retry of
// a raising fetch stays raising, and a failed raising check leaves the tab return standing,
// so the next input checks again. Idle and `online` fetches never raise it.
import { useSyncExternalStore } from "react";
import { announce, clearAnnouncements } from "@/shared/ui/LiveRegion/announce";
import {
  fetchGame,
  getGame,
  postAction,
  type GameAction,
  type GameRequest,
  type PlayerView,
  type SequencedResult,
} from "./client";
import {
  FIGURES_CHANGED_MESSAGE,
  NOT_MOVED_MESSAGE,
  OFFLINE_MESSAGE,
  ONLINE_AGAIN_MESSAGE,
  OTHER_DEVICE_MESSAGE,
  SAVING_MESSAGE,
  STILL_TRYING_MESSAGE,
  TRANSPORT_MESSAGE,
} from "./messages";
import { onReset, reset } from "./reset";
import {
  EMPTY_STORE,
  acceptEnvelope,
  acceptView,
  getSnapshot,
  setChrome,
  setOffline,
  setPendingAction,
  setRefusal,
  setStillTrying,
  showLateResult,
  subscribe,
  type GameStoreState,
  type PendingAction,
} from "./store";

export type { GameStoreState, PendingAction, Refusal } from "./store";

/** What a sendAction call came to. The screen only acts on `logged-out` (it routes);
 *  everything else is already in the store. `dropped`: the check before the input found the
 *  game changed, or couldn't reach the server, so nothing was sent. */
export type SendOutcome =
  | "sent"
  | "busy"
  | "offline"
  | "dropped"
  | "refused"
  | "refetched"
  | "logged-out"
  | "transport"
  | "aborted";

/** Seconds before the retry after the first, second and third failure (FR-6, AD-18). */
export const RETRY_DELAYS_S: readonly number[] = [2, 5, 10];
/** Seconds between later retries; they wait while the tab is hidden. */
export const SLOW_RETRY_S = 30;

/** The refusals that mean the turn moved on, here or on another device (AD-18). */
const TURN_REFUSALS: ReadonlySet<string> = new Set([
  "wrong_month",
  "already_chosen",
  "wrong_step",
  "plan_changed",
]);

/** The amount refusals (Story 3.1): the amount field shows them, so they skip the chrome
 *  line and its announcement. */
export const AMOUNT_REFUSALS: ReadonlySet<string> = new Set([
  "amount_not_whole",
  "amount_not_positive",
  "amount_out_of_range",
  "bsu_cap_used",
  // Story 7.1: the card's fixed amount is in whole hundreds.
  "amount_not_in_steps",
]);

// Used only before any envelope has named its client_times.
const FALLBACK_TIMES = { saving_notice_s: 5, idle_refetch_s: 300 };

type Timer = ReturnType<typeof setTimeout>;

/** What is out or waiting to be sent again: the pending action, or a `GET` of the game. */
type Operation = {
  kind: "action" | "fetch";
  /** The view the player acted on (an action only), for the refusal's message. */
  shown: PlayerView | null;
  failures: number;
  internalErrors: number;
  /** What the last failure was: no answer (`transport`) or the server's `internal_error`
   *  (`internal`). A `GET` waiting to retry after an `internal_error` gives way to an input. */
  lastFailure: "transport" | "internal" | null;
  /** The next retry. */
  timer: Timer | null;
  /** «Prøver fortsatt …» after `saving_notice_s` (an action only). */
  noticeTimer: Timer | null;
  /** A 30 s retry came due while the tab was hidden: it runs when the tab is visible. */
  dueWhenVisible: boolean;
  /** The attempt that is out; «Prøv igjen» aborts it and sends again. */
  controller: AbortController | null;
  /** The operation is in its check before the input, out or waiting to be retried after an
   *  `internal_error`: a retry, and «Prøv igjen», restart the check, not the send. */
  checking: boolean;
  /** Its answer may raise the recap (Story 4.3): a check after a tab return, a bfcache
   *  restore's fetch, or a retry of either. */
  raise: boolean;
  finish: (outcome: SendOutcome) => void;
};

let op: Operation | null = null;
/** The amount fields on screen: an amount refusal goes to the field only while one is. */
let amountFields = 0;
let navigatorOffline = false;
let transportOffline = false;
let hidden = false;
let tabReturned = false;
const loggedOutListeners = new Set<() => void>();

function times(): { saving_notice_s: number; idle_refetch_s: number } {
  return getSnapshot().envelope?.client_times ?? FALLBACK_TIMES;
}

function monthFor(action: GameAction, shown: PlayerView): number {
  // A start opens month 1 (AD-4). Later actions send the month of the view acted on.
  if (action.type === "start") return 1;
  if (shown.calendar) return shown.calendar.month;
  throw new Error(`no month to send ${action.type} with`);
}

/** Sets the offline flag from its two sources and announces each change once. */
function updateOffline(quiet = false): void {
  const next = navigatorOffline || transportOffline;
  if (getSnapshot().offline === next) return;
  setOffline(next);
  if (!quiet) announce(next ? OFFLINE_MESSAGE : ONLINE_AGAIN_MESSAGE);
}

/** The server answered: whatever failed in transport before is over. */
function answered(quiet = false): void {
  transportOffline = false;
  updateOffline(quiet);
}

function failedInTransport(): void {
  transportOffline = true;
  updateOffline();
}

/** A 401 on a game request: reset() and tell /hjem to go to the login page. */
function loggedOut(): void {
  reset();
  for (const listener of loggedOutListeners) listener();
}

/** A non-game request found the session gone (a `401`, Story 9.3's disclosure): the same
 *  reset and the onLoggedOut listeners, so the screen goes to the login page. */
export function sessionEnded(): void {
  loggedOut();
}

/** Calls `listener` when a game request finds the session gone, after reset(). /hjem uses
 *  it to go to the login page also when no screen is waiting on the request. */
export function onLoggedOut(listener: () => void): () => void {
  loggedOutListeners.add(listener);
  return () => {
    loggedOutListeners.delete(listener);
  };
}

function stopTimers(current: Operation): void {
  if (current.timer !== null) clearTimeout(current.timer);
  if (current.noticeTimer !== null) clearTimeout(current.noticeTimer);
  current.timer = null;
  current.noticeTimer = null;
  current.dueWhenVisible = false;
}

/** Ends `current`: no more retries, the controls unlock. */
function end(current: Operation, outcome: SendOutcome): void {
  if (op !== current) return;
  op = null;
  stopTimers(current);
  current.controller = null;
  if (current.kind === "action") setPendingAction(null);
  current.finish(outcome);
}

function run(current: Operation): void {
  if (current.kind === "fetch") void attemptFetch(current);
  else if (current.checking) void checkThenSend(current);
  else void attemptAction(current);
}

/** Schedules the next retry after a failure: 2, 5, 10 s, then every 30 s while visible. */
function scheduleRetry(current: Operation): void {
  const slow = current.failures > RETRY_DELAYS_S.length;
  const delay = slow ? SLOW_RETRY_S : (RETRY_DELAYS_S[current.failures - 1] ?? SLOW_RETRY_S);
  current.timer = setTimeout(() => {
    current.timer = null;
    if (op !== current) return;
    if (slow && document.visibilityState === "hidden") {
      current.dueWhenVisible = true;
      return;
    }
    run(current);
  }, delay * 1000);
}

/** A failed attempt: retried on the schedule. `internal`: the server answered
 *  `internal_error`, so offline isn't set, and one set by a transport failure is cleared. */
function failed(current: Operation, internal = false): void {
  current.failures += 1;
  current.lastFailure = internal ? "internal" : "transport";
  if (internal) answered();
  else failedInTransport();
  scheduleRetry(current);
}

/** A second `internal_error` for `current`: the server answers but can't do it. No more
 *  retries, the controls unlock, and the transport line shows. */
function endInternal(current: Operation, outcome: SendOutcome): void {
  end(current, outcome);
  answered(true);
  notice(TRANSPORT_MESSAGE);
}

/** Starts retrying `GET /api/game` after a failed one (AD-18: the offline bar with
 *  «Prøv igjen» shows meanwhile after a transport failure). `raise`: the failed request may
 *  raise the recap, and so may its retries. `internal`: it failed with `internal_error`, so
 *  one more is the end. */
function retryFetchLater(raise = false, internal = false): void {
  const current: Operation = {
    kind: "fetch",
    shown: null,
    failures: 0,
    internalErrors: internal ? 1 : 0,
    lastFailure: null,
    timer: null,
    noticeTimer: null,
    dueWhenVisible: false,
    controller: null,
    checking: false,
    raise,
    finish: () => {},
  };
  op = current;
  failed(current, internal);
}

/** The message for a refusal that carries a view (AD-18). */
function refusalMessage(code: string, message: string, view: PlayerView, shown: PlayerView) {
  if (view.playthrough_id !== shown.playthrough_id) return OTHER_DEVICE_MESSAGE;
  if (TURN_REFUSALS.has(code)) return OTHER_DEVICE_MESSAGE;
  if (code === "game_changed") return FIGURES_CHANGED_MESSAGE;
  return message;
}

/** What limits the bank direction an amount action sent, if it has one: its `max`, and a
 *  BSU deposit's `cap_left` (Story 3.2). Two views with different keys show another range. */
function sourceMax(view: PlayerView, action: GameAction): string | undefined {
  const directions = view.bank?.directions;
  if (action.type === "transfer") {
    const direction = directions?.find((d) => d.kind === "transfer" && d.source === action.source);
    return direction && `${direction.max}`;
  }
  if (action.type === "bsu_deposit") {
    const direction = directions?.find((d) => d.kind === "bsu_deposit");
    return direction && `${direction.max}:${direction.cap_left}`;
  }
  return undefined;
}

function notice(message: string): void {
  setChrome(message);
  announce(message);
}

/** One attempt at the pending action, with the body as stored. */
async function attemptAction(current: Operation): Promise<void> {
  const pending = getSnapshot().pendingAction;
  const shown = current.shown;
  if (!pending || !shown) return;
  const controller = new AbortController();
  current.controller = controller;
  current.dueWhenVisible = false;
  const result = await postAction(pending.request, controller.signal);
  // reset() ran, or «Prøv igjen» started a newer attempt.
  if (op !== current || current.controller !== controller) return;
  current.controller = null;
  if (result.kind === "aborted") {
    end(current, "aborted");
    return;
  }
  if (result.kind === "transport") {
    if (result.internalError && current.internalErrors > 0) {
      // A second internal_error: the server answers but can't save it. Stop, unlock.
      endInternal(current, "transport");
      return;
    }
    if (result.internalError) current.internalErrors += 1;
    failed(current, result.internalError === true);
    return;
  }
  answered();
  if (result.kind === "ok") {
    // A result to show (replayed or not) opens the result gate in the same update. A `GET`
    // sent after this attempt may have answered first with the same state: the result is
    // still the player's own, so its gate opens.
    const resultId = result.data.result?.result_id ?? null;
    if (!acceptEnvelope(result.data, result.seq, resultId) && resultId !== null) {
      showLateResult(result.data.state, resultId);
    }
    end(current, "sent");
    return;
  }
  if (result.status === 401) {
    end(current, "logged-out");
    loggedOut();
    return;
  }
  const view = result.error.state;
  if (view) {
    end(current, "refused");
    acceptView(view, result.seq);
    const { code, message } = result.error;
    // The field shows an amount refusal of the view the player acted on while it is on
    // screen; with no field it is a chrome notice that says what didn't happen. A range
    // that moved meanwhile (another device) is said in chrome as well. Another
    // playthrough's refusal, and every other refusal, is chrome.
    if (AMOUNT_REFUSALS.has(code) && view.playthrough_id === shown.playthrough_id) {
      if (amountFields === 0) {
        notice(`${NOT_MOVED_MESSAGE} ${message}`);
        return;
      }
      setRefusal({ code, message });
      const action = pending.action;
      if (sourceMax(view, action) !== sourceMax(shown, action)) notice(OTHER_DEVICE_MESSAGE);
      return;
    }
    notice(refusalMessage(code, message, view, shown));
    return;
  }
  // A refusal without a view (a bad body): ask for the current game once.
  const again = new AbortController();
  current.controller = again;
  const refetch = await fetchGame(again.signal);
  if (op !== current || current.controller !== again) return;
  current.controller = null;
  if (refetch.kind === "ok") {
    end(current, "refetched");
    if (acceptEnvelope(refetch.data, refetch.seq)) setChrome(null);
    return;
  }
  if (refetch.kind === "refused" && refetch.status === 401) {
    end(current, "logged-out");
    loggedOut();
    return;
  }
  end(current, "transport");
  if (refetch.kind === "aborted") return;
  retryFetchLater(false, refetch.kind === "transport" && refetch.internalError === true);
}

/** One attempt at `GET /api/game`, by a load or a retry of one. `raise`: its answer may
 *  raise the recap (a retry keeps its operation's). */
async function attemptFetch(
  current: Operation | null,
  raise = current?.raise ?? false,
): Promise<SequencedResult> {
  const controller = new AbortController();
  if (current) {
    current.controller = controller;
    current.dueWhenVisible = false;
  }
  const result = await getGame(controller.signal, { raise });
  if (current && (op !== current || current.controller !== controller)) return result;
  if (current) current.controller = null;
  if (result.kind === "aborted") {
    if (current) end(current, "aborted");
    return result;
  }
  if (result.kind === "transport") {
    const internal = result.internalError === true;
    if (current && internal && current.internalErrors > 0) {
      // A second internal_error: no more retries; the transport line, with «Prøv igjen»
      // when there is no game to show yet.
      endInternal(current, "transport");
    } else if (current) {
      if (internal) current.internalErrors += 1;
      failed(current, internal);
    } else if (op === null) {
      retryFetchLater(raise, internal);
    }
    return result;
  }
  answered();
  if (current) end(current, result.kind === "ok" ? "refetched" : "refused");
  // The game came: a transport line from an earlier failure is over. Any other line stays.
  if (result.kind === "ok" && getSnapshot().chrome === TRANSPORT_MESSAGE) setChrome(null);
  if (result.kind === "refused" && result.status === 401) loggedOut();
  return result;
}

/** Loads the game for a game route (`/hjem`). A failure shows the offline bar with
 *  «Prøv igjen» and is retried on the schedule; a 401 resets and calls the onLoggedOut
 *  listeners. Answers the first attempt's result. `raise`: the answer may raise the recap
 *  after a break (Story 4.3); a raising retry that is waiting stays raising. */
export function loadGame(options: { raise?: boolean } = {}): Promise<SequencedResult> {
  const current = op?.kind === "fetch" ? op : null;
  const raise = (options.raise ?? false) || (current?.raise ?? false);
  if (current) {
    stopTimers(current);
    current.controller?.abort();
    current.raise = raise;
  }
  return attemptFetch(current, raise);
}

/** The saving control's label while `pending` is out (EXPERIENCE «Still trying»): «Lagrer …»,
 *  and «Prøver fortsatt …» in the same place once it is still trying (FR-6). */
export function savingMessage(pending: PendingAction | null): string {
  return pending?.stillTrying ? STILL_TRYING_MESSAGE : SAVING_MESSAGE;
}

/** «Prøv igjen»: sends the pending retry now, or fetches the game again. */
export function retryNow(): void {
  const current = op;
  if (current === null) {
    void attemptFetch(null);
    return;
  }
  if (current.timer !== null) clearTimeout(current.timer);
  current.timer = null;
  current.controller?.abort();
  current.controller = null;
  run(current);
}

/** Whether the next input must fetch the game first (FR-8): after a return to the tab, or
 *  when the last answer is older than `idle_refetch_s`. */
function needsRefetch(): boolean {
  if (tabReturned) return true;
  const { lastAnswerAt } = getSnapshot();
  if (lastAnswerAt === null) return false;
  return Date.now() - lastAnswerAt >= times().idle_refetch_s * 1000;
}

/** Fetches the game before the input; true when the input may go out as it is. After a
 *  return to the tab the check may raise the recap (Story 4.3); then the input is dropped
 *  silently and «Lagrer …» leaves the live region, since the recap's heading takes over.
 *  A raising check that doesn't come back `ok` leaves the tab return standing, and its
 *  retry stays raising. */
async function checkBeforeInput(current: Operation, shown: PlayerView): Promise<boolean> {
  const raising = current.raise || tabReturned;
  current.raise = raising;
  tabReturned = false;
  current.checking = true;
  const controller = new AbortController();
  current.controller = controller;
  const result = await fetchGame(controller.signal);
  // reset() ran, or «Prøv igjen» started the check again.
  if (op !== current || current.controller !== controller) return false;
  current.controller = null;
  current.checking = false;
  if (result.kind === "ok") {
    answered();
    const fresh = result.data.state;
    const changed =
      fresh.playthrough_id !== shown.playthrough_id || fresh.state_version !== shown.state_version;
    const wasDue = getSnapshot().session?.recapDue ?? false;
    if (changed) end(current, "dropped");
    acceptEnvelope(result.data, result.seq, undefined, raising);
    if (!wasDue && (getSnapshot().session?.recapDue ?? false)) {
      // The check raised the recap: the input is dropped, and the recap gate's heading is
      // the announcement, so no chrome line. «Lagrer …» goes from the live region, since
      // nothing is being saved: on /hjem the gate change writes the heading over it, but
      // /penger and /aaret redirect to a fresh /hjem, which only moves focus.
      clearAnnouncements();
      if (!changed) end(current, "dropped");
      return false;
    }
    if (!changed) return true;
    notice(OTHER_DEVICE_MESSAGE);
    return false;
  }
  if (result.kind === "refused" && result.status === 401) {
    end(current, "logged-out");
    loggedOut();
    return false;
  }
  if (raising) tabReturned = true;
  if (result.kind === "aborted") {
    end(current, "aborted");
    return false;
  }
  if (result.kind === "transport" && result.internalError) {
    // The server answered internal_error: a second one drops the input with the transport
    // line. The first keeps the action pending («Lagrer …») and checks again on the
    // schedule, inside this operation.
    if (current.internalErrors > 0) {
      endInternal(current, "dropped");
      return false;
    }
    current.internalErrors += 1;
    current.checking = true;
    failed(current, true);
    return false;
  }
  // Couldn't reach the server: the input is dropped, and the game is fetched again.
  end(current, "dropped");
  retryFetchLater(raising);
  return false;
}

/** The check before the input, then the action if the game is unchanged. */
async function checkThenSend(current: Operation): Promise<void> {
  if (!current.shown || !(await checkBeforeInput(current, current.shown))) return;
  await attemptAction(current);
}

export function sendAction(action: GameAction, shown: PlayerView): Promise<SendOutcome> {
  if (op?.kind === "action") return Promise.resolve("busy");
  if (getSnapshot().offline) return Promise.resolve("offline");
  const waiting = op;
  if (waiting?.lastFailure === "internal") {
    // A `GET` retries after an internal_error, waiting or out: the server is there, so the
    // input goes out instead, and its answer brings the game. A retry that is out is
    // aborted (a GET only reads), so one request is out. A raising retry leaves the tab
    // return standing, so the input checks first.
    if (waiting.raise) tabReturned = true;
    waiting.controller?.abort();
    end(waiting, "aborted");
  }
  if (op !== null) return Promise.resolve("offline");
  const request: GameRequest = {
    request_id: crypto.randomUUID(),
    playthrough_id: shown.playthrough_id,
    month: monthFor(action, shown),
    action,
  };
  return new Promise<SendOutcome>((resolve) => {
    const current: Operation = {
      kind: "action",
      shown,
      failures: 0,
      internalErrors: 0,
      lastFailure: null,
      timer: null,
      noticeTimer: null,
      dueWhenVisible: false,
      controller: null,
      checking: false,
      raise: false,
      finish: resolve,
    };
    op = current;
    setChrome(null);
    setRefusal(null);
    setPendingAction({ action, request, stillTrying: false });
    announce(SAVING_MESSAGE);
    current.noticeTimer = setTimeout(() => {
      current.noticeTimer = null;
      if (op !== current) return;
      setStillTrying();
      announce(STILL_TRYING_MESSAGE);
    }, times().saving_notice_s * 1000);
    void (needsRefetch() ? checkThenSend(current) : attemptAction(current));
  });
}

/** Clears the last refusal, e.g. when the player picks another transfer direction. */
export function dismissRefusal(): void {
  setRefusal(null);
}

/** An amount field is on screen until the returned release runs: an amount refusal that
 *  lands meanwhile goes to the field, else it is a chrome notice. */
export function holdAmountField(): () => void {
  amountFields += 1;
  let held = true;
  return () => {
    if (!held) return;
    held = false;
    amountFields -= 1;
  };
}

function onOnline(): void {
  navigatorOffline = false;
  updateOffline();
  // A retry is waiting: send it now. With none, fetch the game once (AD-18), so what
  // another device did meanwhile shows; an input is never queued.
  if (op !== null) {
    if (op.controller === null) retryNow();
  } else if (getSnapshot().envelope !== null) {
    void attemptFetch(null);
  }
}

function onOffline(): void {
  navigatorOffline = true;
  updateOffline();
}

function onVisibility(): void {
  if (document.visibilityState === "hidden") {
    hidden = true;
    return;
  }
  if (hidden) {
    hidden = false;
    tabReturned = true;
  }
  const current = op;
  if (current?.dueWhenVisible) {
    current.dueWhenVisible = false;
    run(current);
  }
}

/** A page restored from the bfcache (Story 4.3): fetch the game with a raising fetch, so a
 *  break of `recap_threshold` shows the recap, and the tab return is used up. While a
 *  request is out, only the tab return is noted, so the next input checks first. */
function onPageShow(event: PageTransitionEvent): void {
  if (!event.persisted || getSnapshot().envelope === null) return;
  if (op !== null) {
    tabReturned = true;
    return;
  }
  tabReturned = false;
  void attemptFetch(null, true);
}

// reset() cancels every retry, and the store it cleared keeps only the network's state.
onReset(() => {
  const current = op;
  op = null;
  transportOffline = false;
  tabReturned = false;
  if (current) {
    stopTimers(current);
    current.controller = null;
    current.finish("aborted");
  }
  updateOffline(true);
});

// Installed once, in the browser.
if (typeof window !== "undefined") {
  navigatorOffline = !navigator.onLine;
  hidden = document.visibilityState === "hidden";
  window.addEventListener("online", onOnline);
  window.addEventListener("offline", onOffline);
  document.addEventListener("visibilitychange", onVisibility);
  window.addEventListener("pageshow", onPageShow);
  updateOffline(true);
}

function getServerSnapshot(): GameStoreState {
  return EMPTY_STORE;
}

/** The game store, for components. They read the view and never derive a figure. */
export function useGame(): GameStoreState {
  return useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
}
