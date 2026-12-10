import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  COMPLETED_VIEW,
  EVENT_DONE_VIEW,
  EVENT_ENVELOPE,
  EVENT_RESULT_ENVELOPE,
  EVENT_VIEW,
  HUB_VIEW,
  NONE_ENVELOPE,
  NONE_VIEW,
  PLAYTHROUGH_ID,
  QUIET_ENVELOPE,
  RESULT_ENVELOPE,
  RESULT_ID,
  SETUP_ENVELOPE,
  SETUP_VIEW,
  envelope,
} from "@/shared/test/fixtures/envelopes";
import type {
  GameApiResult,
  GameEnvelope,
  GameRequest,
  PlayerView,
  SequencedResult,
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

// The client's game calls. Each answer gets the next sequence number when it is sent, as in
// the real client; getGame feeds the store as the real one does.
const postAction = vi.fn<(body: GameRequest) => Promise<GameApiResult>>();
const fetchGame = vi.fn<() => Promise<GameApiResult>>();
const getGame = vi.fn<(options?: { raise?: boolean }) => Promise<GameApiResult>>();
vi.mock("./client", async () => {
  const store = await import("./store");
  const epochs = await import("./reset");
  const sequenced = async (answer: Promise<GameApiResult>): Promise<SequencedResult> => {
    const seq = store.nextSeq();
    return { ...(await answer), seq };
  };
  return {
    postAction: (body: GameRequest) => sequenced(postAction(body)),
    fetchGame: () => sequenced(fetchGame()),
    // As the real one: it waits while an action is out, and sends nothing after a reset().
    getGame: async (
      _signal?: AbortSignal,
      options: { raise?: boolean } = {},
    ): Promise<SequencedResult> => {
      const epoch = epochs.currentEpoch();
      await store.actionSettled();
      if (epoch !== epochs.currentEpoch()) return { kind: "aborted", seq: 0 };
      const result = await sequenced(getGame(options));
      const raise = options.raise;
      if (result.kind === "ok" && store.acceptEnvelope(result.data, result.seq, undefined, raise)) {
        store.setChrome(null);
      }
      return result;
    },
  };
});
const announce = vi.fn<(message: string) => void>();
const clearAnnouncements = vi.fn<() => void>();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
  clearAnnouncements: () => clearAnnouncements(),
}));

const { holdAmountField, loadGame, onLoggedOut, retryNow, sendAction, useGame } =
  await import("./game");
const { reset } = await import("./reset");
const {
  acceptEnvelope,
  acceptView,
  closeRecap,
  closeResult,
  getSnapshot,
  newPageSession,
  nextSeq,
  playAgain,
  setChrome,
  subscribe,
} = await import("./store");

const START = { type: "start", life_goal: "debt_free", library_version: "v1" } as const;
const CHOICE = { type: "gift_choice", option: 1 } as const;
const TRANSPORT: GameApiResult = { kind: "transport" };
const INTERNAL: GameApiResult = { kind: "transport", internalError: true };

function refusal(status: number, code: string, state: unknown): GameApiResult {
  return {
    kind: "refused",
    status,
    error: { code, message: "x", state } as never,
  };
}

function accept(value = NONE_ENVELOPE): void {
  acceptEnvelope(value, nextSeq());
}

/** A request that stays out until `answer` is called. */
function held(): { promise: Promise<GameApiResult>; answer: (result: GameApiResult) => void } {
  let answer: (result: GameApiResult) => void = () => {};
  const promise = new Promise<GameApiResult>((resolve) => (answer = resolve));
  return { promise, answer };
}

let visibility: DocumentVisibilityState = "visible";
let online = true;
Object.defineProperty(document, "visibilityState", { configurable: true, get: () => visibility });
Object.defineProperty(navigator, "onLine", { configurable: true, get: () => online });

function setVisibility(value: DocumentVisibilityState): void {
  visibility = value;
  document.dispatchEvent(new Event("visibilitychange"));
}

function setOnline(value: boolean): void {
  online = value;
  window.dispatchEvent(new Event(value ? "online" : "offline"));
}

const bodies = () => postAction.mock.calls.map(([body]) => body);

beforeEach(() => {
  accept();
});

afterEach(() => {
  if (visibility !== "visible") setVisibility("visible");
  if (!online) setOnline(true);
  reset();
  vi.useRealTimers();
  postAction.mockReset();
  fetchGame.mockReset();
  getGame.mockReset();
  announce.mockReset();
  clearAnnouncements.mockReset();
});

describe("sendAction", () => {
  it("builds the request from the shown view with a new request_id each time", async () => {
    postAction.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    expect(await sendAction(START, NONE_VIEW)).toBe("sent");
    accept();
    await sendAction(START, NONE_VIEW);
    const [first, second] = bodies();
    expect(first).toMatchObject({ playthrough_id: null, month: 1, action: START });
    expect(first.request_id).toMatch(/^[0-9a-f-]{36}$/);
    expect(first.request_id).not.toBe(second.request_id);
  });

  it("is single-flight: a second call while one is out sends nothing", async () => {
    const first = held();
    postAction.mockReturnValueOnce(first.promise);
    const sent = sendAction(START, NONE_VIEW);
    expect(getSnapshot().pendingAction).toMatchObject({ action: START, stillTrying: false });
    expect(announce).toHaveBeenCalledWith(SAVING_MESSAGE);
    expect(await sendAction(START, NONE_VIEW)).toBe("busy");
    first.answer({ kind: "ok", data: SETUP_ENVELOPE });
    expect(await sent).toBe("sent");
    expect(postAction).toHaveBeenCalledOnce();
    expect(getSnapshot().pendingAction).toBeNull();
    expect(getSnapshot().envelope).toEqual(SETUP_ENVELOPE);
  });

  it("keeps the pending action and its body in the store until it settles", async () => {
    const first = held();
    postAction.mockReturnValueOnce(first.promise);
    const sent = sendAction(START, NONE_VIEW);
    await vi.waitFor(() => expect(postAction).toHaveBeenCalledOnce());
    expect(getSnapshot().pendingAction?.request).toEqual(bodies()[0]);
    first.answer({ kind: "ok", data: SETUP_ENVELOPE });
    await sent;
    expect(getSnapshot().pendingAction).toBeNull();
  });

  it("a 409 with the same playthrough shows the start again with the figures line", async () => {
    const newer = { ...NONE_VIEW, start: { ...NONE_VIEW.start!, library_version: "v2" } };
    postAction.mockResolvedValue(refusal(409, "game_changed", newer));
    expect(await sendAction(START, NONE_VIEW)).toBe("refused");
    expect(getSnapshot().envelope?.state).toEqual(newer);
    expect(getSnapshot().chrome).toBe(FIGURES_CHANGED_MESSAGE);
    expect(announce).toHaveBeenLastCalledWith(FIGURES_CHANGED_MESSAGE);
    expect(fetchGame).not.toHaveBeenCalled();
  });

  it("a 409 whose view names another playthrough says it changed on another device", async () => {
    postAction.mockResolvedValue(refusal(409, "game_changed", SETUP_VIEW));
    expect(await sendAction(START, NONE_VIEW)).toBe("refused");
    expect(getSnapshot().envelope?.state.playthrough_id).toBe(PLAYTHROUGH_ID);
    expect(getSnapshot().chrome).toBe(OTHER_DEVICE_MESSAGE);
  });

  it.each(["wrong_month", "already_chosen", "wrong_step", "plan_changed"])(
    "the turn refusal %s takes its view and shows the other-device line",
    async (code) => {
      // Another device chose first: its view is newer than the event's.
      accept(EVENT_ENVELOPE);
      postAction.mockResolvedValue(refusal(409, code, EVENT_DONE_VIEW));
      expect(await sendAction({ type: "event_choice", option: 1 }, EVENT_VIEW)).toBe("refused");
      expect(getSnapshot().envelope?.state).toEqual(EVENT_DONE_VIEW);
      expect(getSnapshot().chrome).toBe(OTHER_DEVICE_MESSAGE);
      expect(announce).toHaveBeenLastCalledWith(OTHER_DEVICE_MESSAGE);
      expect(getSnapshot().pendingAction).toBeNull();
    },
  );

  it.each(["amount_not_whole", "amount_not_positive", "amount_out_of_range", "bsu_cap_used"])(
    "the amount refusal %s takes its view and is kept for the field, with no chrome line",
    async (code) => {
      const release = holdAmountField();
      try {
        accept(RESULT_ENVELOPE);
        announce.mockClear();
        postAction.mockResolvedValue(refusal(422, code, HUB_VIEW));
        const transfer = { type: "transfer", source: "savings", amount: 9001 } as const;
        expect(await sendAction(transfer, HUB_VIEW)).toBe("refused");
        expect(getSnapshot().envelope?.state).toEqual(HUB_VIEW);
        expect(getSnapshot().refusal).toEqual({ code, message: "x" });
        expect(getSnapshot().chrome).toBeNull();
        // Only «Lagrer …» was announced: the field reads the refusal through its description.
        expect(announce.mock.calls).toEqual([["Lagrer …"]]);
        // The next action clears it.
        postAction.mockResolvedValue({ kind: "ok", data: RESULT_ENVELOPE });
        await sendAction({ ...transfer, amount: 10 }, HUB_VIEW);
        expect(getSnapshot().refusal).toBeNull();
      } finally {
        release();
      }
    },
  );

  it("an amount refusal with no amount field on screen is a chrome notice", async () => {
    // The bank was left while the transfer saved: nothing would show the field's text.
    const release = holdAmountField();
    release();
    release(); // a second release changes nothing
    accept(RESULT_ENVELOPE);
    // The server's real message for amount_out_of_range (backend MESSAGES).
    const server = "Velg et beløp du har på kontoen du flytter fra.";
    postAction.mockResolvedValue({
      kind: "refused",
      status: 422,
      error: { code: "amount_out_of_range", message: server, state: HUB_VIEW } as never,
    });
    const transfer = { type: "transfer", source: "savings", amount: 9001 } as const;
    expect(await sendAction(transfer, HUB_VIEW)).toBe("refused");
    expect(getSnapshot().refusal).toBeNull();
    const notice = `${NOT_MOVED_MESSAGE} ${server}`;
    expect(notice).toBe(
      "Pengene ble ikke flyttet. Velg et beløp du har på kontoen du flytter fra.",
    );
    expect(getSnapshot().chrome).toBe(notice);
    expect(announce).toHaveBeenLastCalledWith(notice);
  });

  it("an amount refusal whose bank differs only in its entries has no chrome line", async () => {
    const release = holdAmountField();
    try {
      accept(RESULT_ENVELOPE);
      const other = { ...HUB_VIEW, bank: { ...HUB_VIEW.bank!, entries: [] } };
      postAction.mockResolvedValue(refusal(422, "amount_out_of_range", other));
      const transfer = { type: "transfer", source: "savings", amount: 9001 } as const;
      expect(await sendAction(transfer, HUB_VIEW)).toBe("refused");
      expect(getSnapshot().refusal).toEqual({ code: "amount_out_of_range", message: "x" });
      expect(getSnapshot().chrome).toBeNull();
    } finally {
      release();
    }
  });

  it("an amount refusal whose range moved on another device is kept and said in chrome", async () => {
    const release = holdAmountField();
    try {
      accept(RESULT_ENVELOPE);
      // Savings fell to 300 kr meanwhile: the acted-on direction's max differs.
      const bank = HUB_VIEW.bank!;
      const moved = {
        ...HUB_VIEW,
        bank: {
          ...bank,
          directions: bank.directions.map((d) => (d.source === "savings" ? { ...d, max: 300 } : d)),
        },
      };
      postAction.mockResolvedValue(refusal(422, "amount_out_of_range", moved));
      const transfer = { type: "transfer", source: "savings", amount: 9001 } as const;
      expect(await sendAction(transfer, HUB_VIEW)).toBe("refused");
      expect(getSnapshot().refusal).toEqual({ code: "amount_out_of_range", message: "x" });
      expect(getSnapshot().chrome).toBe(OTHER_DEVICE_MESSAGE);
      expect(announce).toHaveBeenLastCalledWith(OTHER_DEVICE_MESSAGE);
    } finally {
      release();
    }
  });

  it("a BSU deposit refused after the cap was used on another device says so in chrome", async () => {
    const release = holdAmountField();
    try {
      accept(RESULT_ENVELOPE);
      // Same `max`, but the year's cap is used up meanwhile (Story 3.2).
      const bank = HUB_VIEW.bank!;
      const used = {
        ...HUB_VIEW,
        bank: {
          ...bank,
          directions: bank.directions.map((d) =>
            d.kind === "bsu_deposit" ? { ...d, cap_left: 0 } : d,
          ),
        },
      };
      postAction.mockResolvedValue(refusal(422, "bsu_cap_used", used));
      const deposit = { type: "bsu_deposit", amount: 10 } as const;
      expect(await sendAction(deposit, HUB_VIEW)).toBe("refused");
      expect(getSnapshot().refusal).toEqual({ code: "bsu_cap_used", message: "x" });
      expect(getSnapshot().chrome).toBe(OTHER_DEVICE_MESSAGE);
      // The same view again: nothing changed, so no chrome line.
      setChrome(null);
      postAction.mockResolvedValue(refusal(422, "bsu_cap_used", used));
      expect(await sendAction(deposit, used)).toBe("refused");
      expect(getSnapshot().chrome).toBeNull();
    } finally {
      release();
    }
  });

  it("another refusal is chrome only: no refusal for the field", async () => {
    accept(EVENT_ENVELOPE);
    postAction.mockResolvedValue(refusal(409, "wrong_month", HUB_VIEW));
    await sendAction({ type: "event_choice", option: 1 }, EVENT_VIEW);
    expect(getSnapshot().refusal).toBeNull();
    expect(getSnapshot().chrome).toBe(OTHER_DEVICE_MESSAGE);
  });

  it("an amount refusal naming another playthrough is chrome only", async () => {
    accept(RESULT_ENVELOPE);
    postAction.mockResolvedValue(refusal(422, "amount_out_of_range", NONE_VIEW));
    const transfer = { type: "transfer", source: "savings", amount: 10 } as const;
    expect(await sendAction(transfer, HUB_VIEW)).toBe("refused");
    expect(getSnapshot().refusal).toBeNull();
    expect(getSnapshot().chrome).toBe(OTHER_DEVICE_MESSAGE);
  });

  it("a refusal with state null never touches the store, and asks GET /api/game once", async () => {
    postAction.mockResolvedValue(refusal(422, "invalid_input", null));
    const answer = held();
    fetchGame.mockReturnValueOnce(answer.promise);
    const sent = sendAction(START, NONE_VIEW);
    await vi.waitFor(() => expect(fetchGame).toHaveBeenCalledOnce());
    expect(getSnapshot().envelope).toEqual(NONE_ENVELOPE);
    answer.answer({ kind: "ok", data: NONE_ENVELOPE });
    expect(await sent).toBe("refetched");
    expect(getSnapshot().chrome).toBeNull();
  });

  it("a 401 on that refetch resets the client and reports the logout", async () => {
    postAction.mockResolvedValue(refusal(422, "invalid_input", null));
    fetchGame.mockResolvedValue(refusal(401, "not_logged_in", null));
    expect(await sendAction(START, NONE_VIEW)).toBe("logged-out");
    expect(getSnapshot().envelope).toBeNull();
  });

  it("a transport failure on that refetch unlocks and fetches the game again later", async () => {
    vi.useFakeTimers();
    postAction.mockResolvedValue(refusal(422, "invalid_input", null));
    fetchGame.mockResolvedValue(TRANSPORT);
    getGame.mockResolvedValue({ kind: "ok", data: NONE_ENVELOPE });
    expect(await sendAction(START, NONE_VIEW)).toBe("transport");
    expect(getSnapshot()).toMatchObject({ pendingAction: null, offline: true });
    expect(announce).toHaveBeenLastCalledWith(OFFLINE_MESSAGE);
    await vi.advanceTimersByTimeAsync(2000);
    expect(getGame).toHaveBeenCalledOnce();
    expect(getSnapshot().offline).toBe(false);
  });

  it("an internal_error on that refetch is retried once, never offline, then the transport line", async () => {
    vi.useFakeTimers();
    postAction.mockResolvedValue(refusal(422, "invalid_input", null));
    fetchGame.mockResolvedValue(INTERNAL);
    getGame.mockResolvedValue(INTERNAL);
    expect(await sendAction(START, NONE_VIEW)).toBe("transport");
    expect(getSnapshot()).toMatchObject({ pendingAction: null, offline: false });
    await vi.advanceTimersByTimeAsync(2000);
    expect(getGame).toHaveBeenCalledOnce();
    expect(getSnapshot()).toMatchObject({ offline: false, chrome: TRANSPORT_MESSAGE });
    expect(announce).not.toHaveBeenCalledWith(OFFLINE_MESSAGE);
    expect(vi.getTimerCount()).toBe(0);
  });

  it("a 401 resets the client, reports the logout and tells the listeners", async () => {
    const listener = vi.fn();
    const stop = onLoggedOut(listener);
    postAction.mockResolvedValue(refusal(401, "not_logged_in", null));
    expect(await sendAction(START, NONE_VIEW)).toBe("logged-out");
    stop();
    expect(getSnapshot().envelope).toBeNull();
    expect(listener).toHaveBeenCalledOnce();
    expect(fetchGame).not.toHaveBeenCalled();
  });
});

describe("retries (FR-6, AD-18)", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    accept(SETUP_ENVELOPE);
  });

  it("a lost response is retried at 2 s with the same body, and the replay opens the result", async () => {
    postAction.mockResolvedValueOnce(TRANSPORT);
    const replayed = envelope(HUB_VIEW, { result: { result_id: RESULT_ID, replayed: true } });
    postAction.mockResolvedValueOnce({ kind: "ok", data: replayed });
    const sent = sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(0);
    expect(postAction).toHaveBeenCalledOnce();
    // Locked and «Lagrer …» while it waits; the gate is unchanged.
    expect(getSnapshot().pendingAction).not.toBeNull();
    expect(getSnapshot().envelope).toEqual(SETUP_ENVELOPE);
    await vi.advanceTimersByTimeAsync(1999);
    expect(postAction).toHaveBeenCalledOnce();
    await vi.advanceTimersByTimeAsync(1);
    expect(await sent).toBe("sent");
    const [first, second] = bodies();
    expect(second).toEqual(first);
    expect(getSnapshot().session?.shownResult).toBe(RESULT_ID);
    expect(getSnapshot().pendingAction).toBeNull();
  });

  it("a GET sent after the retry and answered first still lets the replay open the result", async () => {
    // getGame waits behind an action at most the request timeout, so on a slow line a GET
    // (from /meny or a remount) can be sent after a retry and answer before it.
    postAction.mockResolvedValueOnce(TRANSPORT);
    const retry = held();
    postAction.mockReturnValueOnce(retry.promise);
    const sent = sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(2000);
    expect(postAction).toHaveBeenCalledTimes(2);
    accept(envelope(HUB_VIEW));
    retry.answer({
      kind: "ok",
      data: envelope(HUB_VIEW, { result: { result_id: RESULT_ID, replayed: true } }),
    });
    expect(await sent).toBe("sent");
    expect(getSnapshot().envelope?.state).toEqual(HUB_VIEW);
    expect(getSnapshot().session?.shownResult).toBe(RESULT_ID);
  });

  it("a late replay opens no result when a later move is already held", async () => {
    postAction.mockResolvedValueOnce(TRANSPORT);
    const retry = held();
    postAction.mockReturnValueOnce(retry.promise);
    const sent = sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(2000);
    const later = { ...HUB_VIEW, state_version: HUB_VIEW.state_version + 1 };
    accept(envelope(later));
    retry.answer({
      kind: "ok",
      data: envelope(HUB_VIEW, { result: { result_id: RESULT_ID, replayed: true } }),
    });
    expect(await sent).toBe("sent");
    expect(getSnapshot().envelope?.state).toEqual(later);
    expect(getSnapshot().session?.shownResult).toBeNull();
  });

  it("retries 2, 5 and 10 s after each failure, then every 30 s", async () => {
    postAction.mockResolvedValue(TRANSPORT);
    void sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(0);
    const calls = [1];
    for (const wait of [2000, 5000, 10000, 30000, 30000]) {
      await vi.advanceTimersByTimeAsync(wait - 1);
      expect(postAction).toHaveBeenCalledTimes(calls.length);
      await vi.advanceTimersByTimeAsync(1);
      calls.push(1);
      expect(postAction).toHaveBeenCalledTimes(calls.length);
    }
    expect(new Set(bodies().map((body) => body.request_id)).size).toBe(1);
  });

  it("a 30 s retry waits while the tab is hidden and runs at once when it is visible", async () => {
    postAction.mockResolvedValue(TRANSPORT);
    void sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(0);
    await vi.advanceTimersByTimeAsync(2000 + 5000 + 10000);
    expect(postAction).toHaveBeenCalledTimes(4);
    setVisibility("hidden");
    await vi.advanceTimersByTimeAsync(120_000);
    expect(postAction).toHaveBeenCalledTimes(4);
    setVisibility("visible");
    await vi.advanceTimersByTimeAsync(0);
    expect(postAction).toHaveBeenCalledTimes(5);
  });

  it("no answer, a timeout or no JSON code is a transport failure: retried, offline set", async () => {
    postAction.mockResolvedValueOnce(TRANSPORT);
    postAction.mockResolvedValueOnce({ kind: "ok", data: RESULT_ENVELOPE });
    const sent = sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(0);
    expect(getSnapshot().offline).toBe(true);
    expect(announce).toHaveBeenLastCalledWith(OFFLINE_MESSAGE);
    await vi.advanceTimersByTimeAsync(2000);
    expect(await sent).toBe("sent");
    // The next successful answer clears it, and coming back is announced once.
    expect(getSnapshot().offline).toBe(false);
    expect(announce.mock.calls.filter(([m]) => m === ONLINE_AGAIN_MESSAGE)).toHaveLength(1);
    expect(announce.mock.calls.filter(([m]) => m === OFFLINE_MESSAGE)).toHaveLength(1);
  });

  it("the first internal_error is retried at 2 s, and offline is never set (retro B5)", async () => {
    postAction.mockResolvedValueOnce(INTERNAL);
    postAction.mockResolvedValueOnce({ kind: "ok", data: RESULT_ENVELOPE });
    const sent = sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(0);
    expect(getSnapshot().offline).toBe(false);
    expect(getSnapshot().pendingAction).not.toBeNull();
    await vi.advanceTimersByTimeAsync(1999);
    expect(postAction).toHaveBeenCalledOnce();
    await vi.advanceTimersByTimeAsync(1);
    expect(await sent).toBe("sent");
    expect(bodies()[1]).toEqual(bodies()[0]);
    expect(getSnapshot().offline).toBe(false);
    expect(announce).not.toHaveBeenCalledWith(OFFLINE_MESSAGE);
    expect(announce).not.toHaveBeenCalledWith(ONLINE_AGAIN_MESSAGE);
  });

  it("an internal_error after a transport failure ends the offline state; one more retry", async () => {
    postAction.mockResolvedValueOnce(TRANSPORT);
    postAction.mockResolvedValueOnce(INTERNAL);
    postAction.mockResolvedValueOnce(INTERNAL);
    const sent = sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(0);
    expect(getSnapshot().offline).toBe(true);
    await vi.advanceTimersByTimeAsync(2000);
    // The server answered: the bar goes, and coming back is announced once.
    expect(getSnapshot().offline).toBe(false);
    expect(getSnapshot().pendingAction).not.toBeNull();
    expect(announce.mock.calls.filter(([m]) => m === ONLINE_AGAIN_MESSAGE)).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(5000);
    expect(await sent).toBe("transport");
    expect(postAction).toHaveBeenCalledTimes(3);
    expect(getSnapshot()).toMatchObject({
      pendingAction: null,
      offline: false,
      chrome: TRANSPORT_MESSAGE,
    });
    expect(announce.mock.calls.filter(([m]) => m === ONLINE_AGAIN_MESSAGE)).toHaveLength(1);
  });

  it("a second internal_error ends it: no more retries, unlocked, the transport line", async () => {
    postAction.mockResolvedValueOnce(INTERNAL);
    postAction.mockResolvedValueOnce(TRANSPORT);
    postAction.mockResolvedValueOnce(INTERNAL);
    const sent = sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(2000 + 5000);
    expect(await sent).toBe("transport");
    expect(postAction).toHaveBeenCalledTimes(3);
    expect(getSnapshot()).toMatchObject({
      pendingAction: null,
      offline: false,
      chrome: TRANSPORT_MESSAGE,
    });
    expect(announce).toHaveBeenLastCalledWith(TRANSPORT_MESSAGE);
    await vi.advanceTimersByTimeAsync(120_000);
    expect(postAction).toHaveBeenCalledTimes(3);
  });

  it("a refusal on a retry is a refusal: no more retries", async () => {
    postAction.mockResolvedValueOnce(TRANSPORT);
    postAction.mockResolvedValueOnce(refusal(409, "already_chosen", HUB_VIEW));
    const sent = sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(2000);
    expect(await sent).toBe("refused");
    expect(getSnapshot().chrome).toBe(OTHER_DEVICE_MESSAGE);
    // Any server answer ends the offline state the failure set, so the controls unlock.
    expect(getSnapshot().offline).toBe(false);
    expect(announce.mock.calls.filter(([m]) => m === ONLINE_AGAIN_MESSAGE)).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(60_000);
    expect(postAction).toHaveBeenCalledTimes(2);
  });

  it("still trying after saving_notice_s: announced once, «Prøv igjen» sends now", async () => {
    const first = held();
    postAction.mockReturnValueOnce(first.promise);
    postAction.mockResolvedValueOnce({ kind: "ok", data: RESULT_ENVELOPE });
    const sent = sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(4999);
    expect(getSnapshot().pendingAction?.stillTrying).toBe(false);
    await vi.advanceTimersByTimeAsync(1);
    expect(getSnapshot().pendingAction?.stillTrying).toBe(true);
    expect(announce).toHaveBeenLastCalledWith(STILL_TRYING_MESSAGE);
    await vi.advanceTimersByTimeAsync(10_000);
    expect(announce.mock.calls.filter(([m]) => m === STILL_TRYING_MESSAGE)).toHaveLength(1);

    retryNow();
    expect(await sent).toBe("sent");
    expect(postAction).toHaveBeenCalledTimes(2);
    expect(bodies()[1]).toEqual(bodies()[0]);
    // The first attempt's late answer is ignored.
    first.answer({ kind: "transport" });
    await vi.advanceTimersByTimeAsync(60_000);
    expect(postAction).toHaveBeenCalledTimes(2);
    expect(getSnapshot().session?.shownResult).toBe(RESULT_ID);
  });

  it("«Prøv igjen» during the wait sends at once, and only once", async () => {
    postAction.mockResolvedValueOnce(TRANSPORT);
    postAction.mockResolvedValueOnce({ kind: "ok", data: RESULT_ENVELOPE });
    const sent = sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(0);
    retryNow();
    expect(await sent).toBe("sent");
    await vi.advanceTimersByTimeAsync(60_000);
    expect(postAction).toHaveBeenCalledTimes(2);
  });

  it("online sends a waiting retry at once", async () => {
    postAction.mockResolvedValueOnce(TRANSPORT);
    postAction.mockResolvedValueOnce({ kind: "ok", data: RESULT_ENVELOPE });
    const sent = sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(0);
    setOnline(false);
    setOnline(true);
    expect(await sent).toBe("sent");
    expect(postAction).toHaveBeenCalledTimes(2);
  });

  it("reset() cancels every pending retry", async () => {
    postAction.mockResolvedValue(TRANSPORT);
    const sent = sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(0);
    reset();
    expect(await sent).toBe("aborted");
    await vi.advanceTimersByTimeAsync(120_000);
    expect(postAction).toHaveBeenCalledOnce();
    expect(getSnapshot()).toMatchObject({ pendingAction: null, offline: false });
  });
});

describe("offline (FR-8)", () => {
  it("locks, sends nothing, queues nothing, and announces each way once", async () => {
    getGame.mockResolvedValue({ kind: "ok", data: NONE_ENVELOPE });
    setOnline(false);
    expect(getSnapshot().offline).toBe(true);
    expect(announce).toHaveBeenCalledExactlyOnceWith(OFFLINE_MESSAGE);
    expect(await sendAction(START, NONE_VIEW)).toBe("offline");
    expect(postAction).not.toHaveBeenCalled();
    expect(getSnapshot().pendingAction).toBeNull();

    setOnline(true);
    expect(getSnapshot().offline).toBe(false);
    expect(announce).toHaveBeenLastCalledWith(ONLINE_AGAIN_MESSAGE);
    expect(announce).toHaveBeenCalledTimes(2);
    // Nothing was queued: coming back sends no action, and fetches the game once.
    await vi.waitFor(() => expect(getGame).toHaveBeenCalledOnce());
    expect(postAction).not.toHaveBeenCalled();
  });
});

describe("the check before an input (FR-8)", () => {
  beforeEach(() => {
    accept(SETUP_ENVELOPE);
  });

  it("after a return to the tab, a changed game drops the input and shows the notice", async () => {
    setVisibility("hidden");
    setVisibility("visible");
    fetchGame.mockResolvedValue({ kind: "ok", data: envelope(HUB_VIEW) });
    expect(await sendAction(CHOICE, SETUP_VIEW)).toBe("dropped");
    expect(postAction).not.toHaveBeenCalled();
    expect(getSnapshot().envelope?.state).toEqual(HUB_VIEW);
    expect(getSnapshot()).toMatchObject({ pendingAction: null, chrome: OTHER_DEVICE_MESSAGE });
    expect(announce).toHaveBeenLastCalledWith(OTHER_DEVICE_MESSAGE);
  });

  it("after a return to the tab, an unchanged game sends the input, and only once", async () => {
    setVisibility("hidden");
    setVisibility("visible");
    fetchGame.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    postAction.mockResolvedValue({ kind: "ok", data: RESULT_ENVELOPE });
    expect(await sendAction(CHOICE, SETUP_VIEW)).toBe("sent");
    expect(fetchGame).toHaveBeenCalledOnce();
    expect(postAction).toHaveBeenCalledOnce();
    // The return is used up: the next input goes straight out.
    accept(SETUP_ENVELOPE);
    postAction.mockResolvedValue({ kind: "ok", data: RESULT_ENVELOPE });
    await sendAction(CHOICE, SETUP_VIEW);
    expect(fetchGame).toHaveBeenCalledOnce();
  });

  it("after idle_refetch_s, the game is fetched before the input", async () => {
    vi.useFakeTimers();
    accept(SETUP_ENVELOPE);
    fetchGame.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    postAction.mockResolvedValue({ kind: "ok", data: RESULT_ENVELOPE });
    vi.setSystemTime(Date.now() + 299_000);
    await sendAction(CHOICE, SETUP_VIEW);
    expect(fetchGame).not.toHaveBeenCalled();

    accept(SETUP_ENVELOPE);
    vi.setSystemTime(Date.now() + 300_000);
    await sendAction(CHOICE, SETUP_VIEW);
    expect(fetchGame).toHaveBeenCalledOnce();
  });

  it("«Prøv igjen» during a slow check sends a new check, and a changed game still drops the input", async () => {
    vi.useFakeTimers();
    setVisibility("hidden");
    setVisibility("visible");
    const slow = held();
    fetchGame.mockReturnValueOnce(slow.promise);
    fetchGame.mockResolvedValueOnce({ kind: "ok", data: envelope(HUB_VIEW) });
    const sent = sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(5000);
    expect(getSnapshot().pendingAction?.stillTrying).toBe(true);
    retryNow();
    expect(await sent).toBe("dropped");
    expect(fetchGame).toHaveBeenCalledTimes(2);
    expect(postAction).not.toHaveBeenCalled();
    expect(getSnapshot()).toMatchObject({ pendingAction: null, chrome: OTHER_DEVICE_MESSAGE });
    // The first check's late answer changes nothing.
    slow.answer({ kind: "ok", data: SETUP_ENVELOPE });
    await vi.advanceTimersByTimeAsync(60_000);
    expect(postAction).not.toHaveBeenCalled();
    expect(getSnapshot().envelope?.state).toEqual(HUB_VIEW);
  });

  it("uses the envelope's client_times: still trying at 8 s, a check after 60 s idle", async () => {
    vi.useFakeTimers();
    const times = { saving_notice_s: 8, idle_refetch_s: 60 };
    accept(envelope(SETUP_VIEW, { client_times: times }));
    const first = held();
    postAction.mockReturnValueOnce(first.promise);
    const sent = sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(5000);
    expect(getSnapshot().pendingAction?.stillTrying).toBe(false);
    await vi.advanceTimersByTimeAsync(3000);
    expect(getSnapshot().pendingAction?.stillTrying).toBe(true);
    first.answer({ kind: "ok", data: envelope(SETUP_VIEW, { client_times: times }) });
    expect(await sent).toBe("sent");

    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(SETUP_VIEW, { client_times: times }),
    });
    fetchGame.mockResolvedValue({
      kind: "ok",
      data: envelope(SETUP_VIEW, { client_times: times }),
    });
    vi.setSystemTime(Date.now() + 59_000);
    await sendAction(CHOICE, SETUP_VIEW);
    expect(fetchGame).not.toHaveBeenCalled();
    vi.setSystemTime(Date.now() + 60_000);
    await sendAction(CHOICE, SETUP_VIEW);
    expect(fetchGame).toHaveBeenCalledOnce();
  });

  it("a failed check drops the input, sets offline and fetches the game again later", async () => {
    vi.useFakeTimers();
    setVisibility("hidden");
    setVisibility("visible");
    fetchGame.mockResolvedValue(TRANSPORT);
    getGame.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    expect(await sendAction(CHOICE, SETUP_VIEW)).toBe("dropped");
    expect(postAction).not.toHaveBeenCalled();
    expect(getSnapshot()).toMatchObject({ pendingAction: null, offline: true });
    expect(await sendAction(CHOICE, SETUP_VIEW)).toBe("offline");
    await vi.advanceTimersByTimeAsync(2000);
    expect(getGame).toHaveBeenCalledOnce();
    expect(getSnapshot().offline).toBe(false);
    expect(postAction).not.toHaveBeenCalled();
  });

  it("a 401 on the check logs out at once: no send, no offline bar", async () => {
    const listener = vi.fn();
    const stop = onLoggedOut(listener);
    setVisibility("hidden");
    setVisibility("visible");
    fetchGame.mockResolvedValue(refusal(401, "not_logged_in", null));
    expect(await sendAction(CHOICE, SETUP_VIEW)).toBe("logged-out");
    stop();
    expect(listener).toHaveBeenCalledOnce();
    expect(postAction).not.toHaveBeenCalled();
    expect(getSnapshot()).toMatchObject({ envelope: null, pendingAction: null, offline: false });
  });

  it("an internal_error on the check keeps «Lagrer …», checks again at 2 s, then sends", async () => {
    vi.useFakeTimers();
    setVisibility("hidden");
    setVisibility("visible");
    fetchGame.mockResolvedValueOnce(INTERNAL);
    fetchGame.mockResolvedValueOnce({ kind: "ok", data: SETUP_ENVELOPE });
    postAction.mockResolvedValue({ kind: "ok", data: RESULT_ENVELOPE });
    const sent = sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(0);
    expect(fetchGame).toHaveBeenCalledOnce();
    expect(getSnapshot().pendingAction).not.toBeNull();
    expect(getSnapshot()).toMatchObject({ offline: false, chrome: null });
    expect(postAction).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(1999);
    expect(fetchGame).toHaveBeenCalledOnce();
    await vi.advanceTimersByTimeAsync(1);
    expect(await sent).toBe("sent");
    expect(fetchGame).toHaveBeenCalledTimes(2);
    expect(postAction).toHaveBeenCalledOnce();
    expect(announce).not.toHaveBeenCalledWith(OFFLINE_MESSAGE);
  });

  it("two internal_errors on the check drop the input with the transport line", async () => {
    vi.useFakeTimers();
    setVisibility("hidden");
    setVisibility("visible");
    fetchGame.mockResolvedValue(INTERNAL);
    const sent = sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(2000);
    expect(await sent).toBe("dropped");
    expect(postAction).not.toHaveBeenCalled();
    expect(getSnapshot()).toMatchObject({
      pendingAction: null,
      offline: false,
      chrome: TRANSPORT_MESSAGE,
    });
    expect(announce).toHaveBeenLastCalledWith(TRANSPORT_MESSAGE);
    await vi.advanceTimersByTimeAsync(120_000);
    expect(fetchGame).toHaveBeenCalledTimes(2);
    expect(getGame).not.toHaveBeenCalled();
  });

  it("«Prøv igjen» while the check waits after an internal_error checks again at once", async () => {
    vi.useFakeTimers();
    setVisibility("hidden");
    setVisibility("visible");
    fetchGame.mockResolvedValueOnce(INTERNAL);
    fetchGame.mockResolvedValueOnce({ kind: "ok", data: envelope(HUB_VIEW) });
    const sent = sendAction(CHOICE, SETUP_VIEW);
    await vi.advanceTimersByTimeAsync(0);
    retryNow();
    expect(await sent).toBe("dropped");
    expect(fetchGame).toHaveBeenCalledTimes(2);
    expect(postAction).not.toHaveBeenCalled();
    expect(getSnapshot().chrome).toBe(OTHER_DEVICE_MESSAGE);
  });
});

describe("loading the game", () => {
  it("a failed load sets offline and is retried on the schedule", async () => {
    vi.useFakeTimers();
    reset();
    getGame.mockResolvedValueOnce(TRANSPORT);
    getGame.mockResolvedValueOnce(TRANSPORT);
    getGame.mockResolvedValueOnce({ kind: "ok", data: NONE_ENVELOPE });
    expect((await loadGame()).kind).toBe("transport");
    expect(getSnapshot()).toMatchObject({ envelope: null, offline: true });
    await vi.advanceTimersByTimeAsync(2000);
    expect(getGame).toHaveBeenCalledTimes(2);
    await vi.advanceTimersByTimeAsync(5000);
    expect(getGame).toHaveBeenCalledTimes(3);
    expect(getSnapshot()).toMatchObject({ envelope: NONE_ENVELOPE, offline: false });
  });

  it("«Prøv igjen» on a failed load fetches at once", async () => {
    vi.useFakeTimers();
    reset();
    getGame.mockResolvedValueOnce(TRANSPORT);
    getGame.mockResolvedValueOnce({ kind: "ok", data: NONE_ENVELOPE });
    await loadGame();
    retryNow();
    await vi.advanceTimersByTimeAsync(0);
    expect(getGame).toHaveBeenCalledTimes(2);
    expect(getSnapshot().envelope).toEqual(NONE_ENVELOPE);
    await vi.advanceTimersByTimeAsync(60_000);
    expect(getGame).toHaveBeenCalledTimes(2);
  });

  it("online during a failed load's retry fetches at once", async () => {
    vi.useFakeTimers();
    reset();
    getGame.mockResolvedValueOnce(TRANSPORT);
    getGame.mockResolvedValueOnce({ kind: "ok", data: NONE_ENVELOPE });
    await loadGame();
    setOnline(false);
    setOnline(true);
    await vi.advanceTimersByTimeAsync(0);
    expect(getGame).toHaveBeenCalledTimes(2);
    expect(getSnapshot()).toMatchObject({ envelope: NONE_ENVELOPE, offline: false });
  });

  it("a server that always answers internal_error: two attempts, no offline, the transport line", async () => {
    vi.useFakeTimers();
    reset();
    getGame.mockResolvedValue(INTERNAL);
    expect((await loadGame()).kind).toBe("transport");
    expect(getSnapshot()).toMatchObject({ envelope: null, offline: false, chrome: null });
    await vi.advanceTimersByTimeAsync(2000);
    expect(getGame).toHaveBeenCalledTimes(2);
    expect(getSnapshot()).toMatchObject({ offline: false, chrome: TRANSPORT_MESSAGE });
    expect(announce).toHaveBeenLastCalledWith(TRANSPORT_MESSAGE);
    expect(announce).not.toHaveBeenCalledWith(OFFLINE_MESSAGE);
    expect(vi.getTimerCount()).toBe(0);
    await vi.advanceTimersByTimeAsync(120_000);
    expect(getGame).toHaveBeenCalledTimes(2);
    // «Prøv igjen» fetches again, and its game clears the line.
    getGame.mockResolvedValueOnce({ kind: "ok", data: NONE_ENVELOPE });
    retryNow();
    await vi.advanceTimersByTimeAsync(0);
    expect(getGame).toHaveBeenCalledTimes(3);
    expect(getSnapshot()).toMatchObject({ envelope: NONE_ENVELOPE, chrome: null });
  });

  it("after a load that ended on internal_error, an input goes out", async () => {
    vi.useFakeTimers();
    getGame.mockResolvedValue(INTERNAL);
    await loadGame();
    await vi.advanceTimersByTimeAsync(2000);
    expect(getSnapshot().chrome).toBe(TRANSPORT_MESSAGE);
    postAction.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    expect(await sendAction(START, NONE_VIEW)).toBe("sent");
    expect(getSnapshot()).toMatchObject({ envelope: SETUP_ENVELOPE, chrome: null });
  });

  it("an ok fetch clears the transport line even when its game is older, and no other line", async () => {
    const newer = envelope({ ...HUB_VIEW, state_version: HUB_VIEW.state_version + 5 });
    accept(newer);
    getGame.mockResolvedValue({ kind: "ok", data: envelope(HUB_VIEW) });
    setChrome(OTHER_DEVICE_MESSAGE);
    retryNow();
    await vi.waitFor(() => expect(getGame).toHaveBeenCalledOnce());
    await Promise.resolve();
    expect(getSnapshot().chrome).toBe(OTHER_DEVICE_MESSAGE);
    setChrome(TRANSPORT_MESSAGE);
    retryNow();
    await vi.waitFor(() => expect(getSnapshot().chrome).toBeNull());
    expect(getSnapshot().envelope).toEqual(newer);
  });

  it("an input while a GET waits to retry after an internal_error cancels it and goes out", async () => {
    vi.useFakeTimers();
    accept(SETUP_ENVELOPE);
    getGame.mockResolvedValueOnce(INTERNAL);
    await loadGame();
    expect(getSnapshot().offline).toBe(false);
    postAction.mockResolvedValue({ kind: "ok", data: RESULT_ENVELOPE });
    expect(await sendAction(CHOICE, SETUP_VIEW)).toBe("sent");
    expect(getSnapshot().envelope).toEqual(RESULT_ENVELOPE);
    await vi.advanceTimersByTimeAsync(120_000);
    expect(getGame).toHaveBeenCalledOnce();
    expect(postAction).toHaveBeenCalledOnce();
  });

  it("an input while a GET retry after an internal_error is out aborts it and goes out", async () => {
    vi.useFakeTimers();
    accept(SETUP_ENVELOPE);
    const retry = held();
    getGame.mockResolvedValueOnce(INTERNAL);
    getGame.mockReturnValueOnce(retry.promise);
    await loadGame();
    await vi.advanceTimersByTimeAsync(2000);
    expect(getGame).toHaveBeenCalledTimes(2);
    postAction.mockResolvedValue({ kind: "ok", data: RESULT_ENVELOPE });
    expect(await sendAction(CHOICE, SETUP_VIEW)).toBe("sent");
    expect(postAction).toHaveBeenCalledOnce();
    // The aborted GET's late answer changes nothing.
    retry.answer({ kind: "ok", data: SETUP_ENVELOPE });
    await vi.advanceTimersByTimeAsync(60_000);
    expect(getSnapshot()).toMatchObject({ envelope: RESULT_ENVELOPE, chrome: null });
    expect(getGame).toHaveBeenCalledTimes(2);
  });

  it("a GET that fails in transport, then gets internal_error twice, ends with the transport line", async () => {
    vi.useFakeTimers();
    reset();
    getGame.mockResolvedValueOnce(TRANSPORT);
    getGame.mockResolvedValueOnce(INTERNAL);
    getGame.mockResolvedValueOnce(INTERNAL);
    await loadGame();
    expect(getSnapshot().offline).toBe(true);
    await vi.advanceTimersByTimeAsync(2000);
    expect(getSnapshot().offline).toBe(false);
    expect(announce.mock.calls.filter(([m]) => m === OFFLINE_MESSAGE)).toHaveLength(1);
    expect(announce.mock.calls.filter(([m]) => m === ONLINE_AGAIN_MESSAGE)).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(5000);
    expect(getGame).toHaveBeenCalledTimes(3);
    expect(getSnapshot()).toMatchObject({ offline: false, chrome: TRANSPORT_MESSAGE });
    expect(announce.mock.calls.filter(([m]) => m === OFFLINE_MESSAGE)).toHaveLength(1);
    expect(vi.getTimerCount()).toBe(0);
  });

  it("an input while a GET waits to retry after a transport failure answers offline", async () => {
    vi.useFakeTimers();
    accept(SETUP_ENVELOPE);
    getGame.mockResolvedValueOnce(TRANSPORT);
    await loadGame();
    expect(await sendAction(CHOICE, SETUP_VIEW)).toBe("offline");
    expect(postAction).not.toHaveBeenCalled();
  });

  it("an input cancelling a raising GET retry checks the game first", async () => {
    vi.useFakeTimers();
    accept(SETUP_ENVELOPE);
    getGame.mockResolvedValueOnce(INTERNAL);
    await loadGame({ raise: true });
    fetchGame.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    postAction.mockResolvedValue({ kind: "ok", data: RESULT_ENVELOPE });
    expect(await sendAction(CHOICE, SETUP_VIEW)).toBe("sent");
    expect(fetchGame).toHaveBeenCalledOnce();
    expect(postAction).toHaveBeenCalledOnce();
  });

  it("a 401 on a retried load resets and tells the listeners", async () => {
    vi.useFakeTimers();
    const listener = vi.fn();
    const stop = onLoggedOut(listener);
    getGame.mockResolvedValueOnce(TRANSPORT);
    getGame.mockResolvedValueOnce(refusal(401, "not_logged_in", null));
    await loadGame();
    await vi.advanceTimersByTimeAsync(2000);
    stop();
    expect(listener).toHaveBeenCalledOnce();
    expect(getSnapshot().envelope).toBeNull();
  });
});

describe("the gift choice and its result", () => {
  beforeEach(() => {
    accept(SETUP_ENVELOPE);
  });

  it("sends the shown calendar's month and opens the result in the same update", async () => {
    postAction.mockResolvedValue({ kind: "ok", data: RESULT_ENVELOPE });
    const seen: [string | undefined, string | null | undefined][] = [];
    const stop = subscribe(() => {
      const { envelope, session } = getSnapshot();
      seen.push([envelope?.state.pending, session?.shownResult]);
    });
    // A game month that is neither 1 nor its calendar month, so the test tells them apart.
    const shown = {
      ...SETUP_VIEW,
      calendar: { ...SETUP_VIEW.calendar!, month: 14, calendar_month: 2 },
    };
    expect(await sendAction(CHOICE, shown)).toBe("sent");
    stop();
    expect(bodies()[0]).toMatchObject({
      playthrough_id: PLAYTHROUGH_ID,
      month: 14,
      action: CHOICE,
    });
    // The envelope and the result arrive together: no update has the answer's view
    // (nothing pending) without the result.
    const answered = seen.filter(([pending]) => pending === "none");
    expect(answered.length).toBeGreaterThan(0);
    expect(answered.every(([, result]) => result === RESULT_ID)).toBe(true);
    expect(getSnapshot().envelope).toEqual(RESULT_ENVELOPE);
  });

  it("a replayed answer with a result opens it too", async () => {
    const replayed = envelope(RESULT_ENVELOPE.state, {
      result: { result_id: RESULT_ID, replayed: true },
    });
    postAction.mockResolvedValue({ kind: "ok", data: replayed });
    await sendAction(CHOICE, SETUP_VIEW);
    expect(getSnapshot().session?.shownResult).toBe(RESULT_ID);
  });

  it("closeResult() closes it, and a refusal's view doesn't reopen it", async () => {
    postAction.mockResolvedValue({ kind: "ok", data: RESULT_ENVELOPE });
    await sendAction(CHOICE, SETUP_VIEW);
    closeResult();
    expect(getSnapshot().session?.shownResult).toBeNull();
    acceptView(RESULT_ENVELOPE.state, nextSeq());
    expect(getSnapshot().session?.shownResult).toBeNull();
  });

  it("invalid_option shows the server's own message, not the figures line", async () => {
    const message = "Det valget finnes ikke her. Velg et av alternativene du ser.";
    postAction.mockResolvedValue({
      kind: "refused",
      status: 422,
      error: { code: "invalid_option", message, state: SETUP_VIEW },
    });
    expect(await sendAction(CHOICE, SETUP_VIEW)).toBe("refused");
    expect(getSnapshot().chrome).toBe(message);
    expect(announce).toHaveBeenLastCalledWith(message);
  });

  it("a GET's envelope opens no result", () => {
    accept(envelope(RESULT_ENVELOPE.state));
    expect(getSnapshot().session?.shownResult).toBeNull();
  });
});

describe("the game store", () => {
  it("reset() clears it", () => {
    expect(getSnapshot().envelope).not.toBeNull();
    reset();
    expect(getSnapshot()).toEqual({
      envelope: null,
      session: null,
      pendingAction: null,
      offline: false,
      chrome: null,
      refusal: null,
      heldSeq: 0,
      lastAnswerAt: null,
      recapOnEntry: false,
    });
  });

  it("ignores an answer to a request sent before the held one's (a stale answer)", () => {
    reset();
    const seven = nextSeq();
    const eight = nextSeq();
    expect(acceptEnvelope(SETUP_ENVELOPE, eight)).toBe(true);
    expect(acceptEnvelope(envelope(HUB_VIEW), seven)).toBe(false);
    expect(getSnapshot().envelope).toEqual(SETUP_ENVELOPE);
  });

  it("ignores a lower state_version for the same playthrough, not for another", () => {
    reset();
    accept(envelope(HUB_VIEW));
    expect(acceptEnvelope(SETUP_ENVELOPE, nextSeq())).toBe(false);
    expect(getSnapshot().envelope?.state).toEqual(HUB_VIEW);
    expect(acceptEnvelope(NONE_ENVELOPE, nextSeq())).toBe(true);
  });

  it("clears the page-session record when the playthrough changes", () => {
    const before = getSnapshot().session;
    expect(before).toEqual(newPageSession(null));
    accept(NONE_ENVELOPE);
    expect(getSnapshot().session).toBe(before);
    accept(SETUP_ENVELOPE);
    expect(getSnapshot().session).toEqual(newPageSession(PLAYTHROUGH_ID));
    expect(getSnapshot().session).not.toBe(before);
  });

  it("on a shared PC, the first player's late answer never reaches the next player", async () => {
    // Story 2.10 (AD-18). Player A chose in the gift; A logs out before the answer; B logs
    // in. The client answers `aborted` for a request sent before reset() (client.test.ts,
    // «ignores an answer that arrives after reset()»), so the mock answers that here.
    accept(SETUP_ENVELOPE);
    const a = held();
    postAction.mockReturnValueOnce(a.promise);
    const sent = sendAction({ type: "gift_choice", option: 0 }, SETUP_VIEW);
    await vi.waitFor(() => expect(postAction).toHaveBeenCalledOnce());

    reset(); // A's «Logg ut»
    const announcedBefore = announce.mock.calls.length;
    const bEnvelope = envelope({ ...NONE_VIEW, nickname: "Bent" });
    accept(bEnvelope); // B's GET /api/game after the login
    a.answer({ kind: "aborted" });

    expect(await sent).toBe("aborted");
    // Nothing from A's request is announced to B.
    expect(announce.mock.calls.length).toBe(announcedBefore);
    expect(getSnapshot()).toMatchObject({
      envelope: bEnvelope,
      session: { playthroughId: null, shownResult: null },
      pendingAction: null,
      offline: false,
      chrome: null,
    });
  });

  it("useGame re-renders with each change", () => {
    const { result } = renderHook(() => useGame());
    expect(result.current.envelope).toEqual(NONE_ENVELOPE);
    act(() => accept(SETUP_ENVELOPE));
    expect(result.current.envelope).toEqual(SETUP_ENVELOPE);
  });
});

describe("play again (Story 4.6)", () => {
  it("sets `playAgain` on a completed or ended life, sending nothing", () => {
    for (const status of ["completed", "ended"] as const) {
      reset();
      accept(envelope({ ...COMPLETED_VIEW, status }));
      playAgain();
      expect(getSnapshot().session?.playAgain).toBe(true);
    }
    expect(postAction).not.toHaveBeenCalled();
  });

  it("does nothing with no life or an active one", () => {
    for (const view of [NONE_VIEW, HUB_VIEW, SETUP_VIEW]) {
      reset();
      accept(envelope(view));
      playAgain();
      expect(getSnapshot().session?.playAgain).toBeUndefined();
    }
  });

  it("ends with the new life: its `playthrough_id` clears the record", () => {
    reset();
    accept(envelope(COMPLETED_VIEW));
    playAgain();
    accept(envelope({ ...SETUP_VIEW, playthrough_id: crypto.randomUUID() }));
    expect(getSnapshot().session?.playAgain).toBeUndefined();
  });
});

describe("continue (Story 2.6)", () => {
  beforeEach(() => {
    accept(envelope(HUB_VIEW));
  });

  it("sends the shown month and plan_version, and its answer opens no result", async () => {
    postAction.mockResolvedValue({ kind: "ok", data: QUIET_ENVELOPE });
    const shown = { ...HUB_VIEW, plan_version: 2 };
    expect(await sendAction({ type: "continue", plan_version: shown.plan_version }, shown)).toBe(
      "sent",
    );
    expect(postAction).toHaveBeenCalledOnce();
    expect(postAction.mock.calls[0][0]).toMatchObject({
      playthrough_id: PLAYTHROUGH_ID,
      month: 1,
      action: { type: "continue", plan_version: 2 },
    });
    expect(getSnapshot().envelope).toEqual(QUIET_ENVELOPE);
    expect(getSnapshot().session?.shownResult).toBeNull();
    expect(getSnapshot().pendingAction).toBeNull();
  });

  it("cannot_continue shows the server's own message", async () => {
    const message = "Gjør ferdig valget ditt før du fortsetter.";
    postAction.mockResolvedValue({
      kind: "refused",
      status: 409,
      error: { code: "cannot_continue", message, state: HUB_VIEW },
    });
    expect(await sendAction({ type: "continue", plan_version: 0 }, HUB_VIEW)).toBe("refused");
    expect(getSnapshot().chrome).toBe(message);
  });
});

describe("the recap (Story 4.3)", () => {
  const SERVER_TIME = "2026-12-02T12:00:00Z";
  const LEFT_AT = "2026-12-02T09:00:00Z";
  const EVENT_CHOICE = { type: "event_choice", option: 1 } as const;

  /** The view left at `LEFT_AT`, answered `minutes` after it (the server's own clock). */
  function away(view: PlayerView, minutes: number, leftAt = LEFT_AT): GameEnvelope {
    const now = new Date(Date.parse(leftAt) + minutes * 60_000).toISOString();
    return envelope({ ...view, last_action_at: leftAt }, { server_time: now });
  }
  const due = () => getSnapshot().session?.recapDue ?? false;
  const ok = (data: GameEnvelope): GameApiResult => ({ kind: "ok", data });

  function returnToTab(): void {
    setVisibility("hidden");
    setVisibility("visible");
  }

  function pageShow(persisted: boolean): void {
    const event = new Event("pageshow");
    Object.defineProperty(event, "persisted", { value: persisted });
    window.dispatchEvent(event);
  }

  it("a login raises it on the first envelope of an active hub, whatever the break", async () => {
    reset({ recap: true });
    expect(getSnapshot().recapOnEntry).toBe(true);
    getGame.mockResolvedValue(ok(envelope(HUB_VIEW)));
    await loadGame();
    expect(due()).toBe(true);
    expect(getSnapshot().recapOnEntry).toBe(false);
    closeRecap();
    expect(due()).toBe(false);
  });

  it("a login during setup gives the setup step, and the recap isn't kept for later", async () => {
    reset({ recap: true });
    getGame.mockResolvedValue(ok(SETUP_ENVELOPE));
    await loadGame();
    expect(due()).toBe(false);
    expect(getSnapshot().recapOnEntry).toBe(false);
    accept(envelope(HUB_VIEW));
    expect(due()).toBe(false);
  });

  it("a login with no life gives the start screen, no recap", async () => {
    reset({ recap: true });
    getGame.mockResolvedValue(ok(NONE_ENVELOPE));
    await loadGame();
    expect(due()).toBe(false);
  });

  it("a plain reset() doesn't raise it", async () => {
    reset({ recap: true });
    reset();
    expect(getSnapshot().recapOnEntry).toBe(false);
    getGame.mockResolvedValue(ok(envelope(HUB_VIEW)));
    await loadGame();
    expect(due()).toBe(false);
  });

  it("a page load raises it after a break of an hour, not of 59 minutes", async () => {
    reset();
    getGame.mockResolvedValueOnce(ok(away(HUB_VIEW, 59)));
    await loadGame();
    expect(due()).toBe(false);
    reset();
    getGame.mockResolvedValueOnce(ok(away(HUB_VIEW, 60)));
    await loadGame();
    expect(due()).toBe(true);
  });

  it("measures the break by the envelope's times, never the device clock", async () => {
    vi.useFakeTimers();
    vi.setSystemTime(Date.parse(SERVER_TIME) + 10 * 3_600_000);
    reset();
    getGame.mockResolvedValueOnce(ok(away(HUB_VIEW, 30)));
    await loadGame();
    expect(due()).toBe(false);
  });

  it("no last_action_at never reaches the threshold", async () => {
    reset();
    getGame.mockResolvedValueOnce(ok(envelope({ ...HUB_VIEW, last_action_at: null })));
    await loadGame();
    expect(due()).toBe(false);
  });

  it("a tab return and an action after an hour: the recap, no POST, no chrome line", async () => {
    accept(away(EVENT_VIEW, 5));
    returnToTab();
    fetchGame.mockResolvedValue(ok(away(EVENT_VIEW, 120)));
    clearAnnouncements.mockClear();
    expect(await sendAction(EVENT_CHOICE, EVENT_VIEW)).toBe("dropped");
    expect(postAction).not.toHaveBeenCalled();
    expect(due()).toBe(true);
    expect(getSnapshot()).toMatchObject({ pendingAction: null, chrome: null });
    // «Lagrer …» was said, then leaves the live region: nothing is being saved. On /penger
    // and /aaret the redirect to a fresh /hjem only moves focus, so nothing else replaces it.
    expect(announce).toHaveBeenLastCalledWith(SAVING_MESSAGE);
    expect(clearAnnouncements).toHaveBeenCalledOnce();
  });

  it("a tab return after a short break sends the action as before", async () => {
    accept(away(EVENT_VIEW, 5));
    returnToTab();
    fetchGame.mockResolvedValue(ok(away(EVENT_VIEW, 40)));
    postAction.mockResolvedValue({ kind: "ok", data: EVENT_RESULT_ENVELOPE });
    clearAnnouncements.mockClear();
    expect(await sendAction(EVENT_CHOICE, EVENT_VIEW)).toBe("sent");
    expect(postAction).toHaveBeenCalledOnce();
    expect(due()).toBe(false);
    expect(clearAnnouncements).not.toHaveBeenCalled();
  });

  it("a changed game after a long break raises the recap without the other-device line", async () => {
    accept(away(EVENT_VIEW, 5));
    returnToTab();
    fetchGame.mockResolvedValue(ok(away({ ...EVENT_VIEW, state_version: 9 }, 120)));
    clearAnnouncements.mockClear();
    expect(await sendAction(EVENT_CHOICE, EVENT_VIEW)).toBe("dropped");
    expect(due()).toBe(true);
    expect(getSnapshot().chrome).toBeNull();
    expect(clearAnnouncements).toHaveBeenCalledOnce();
  });

  it("an idle check and an online fetch never raise it", async () => {
    vi.useFakeTimers();
    accept(away(EVENT_VIEW, 5));
    fetchGame.mockResolvedValue(ok(away(EVENT_VIEW, 120)));
    postAction.mockResolvedValue({ kind: "ok", data: EVENT_RESULT_ENVELOPE });
    vi.setSystemTime(Date.now() + 300_000);
    expect(await sendAction(EVENT_CHOICE, EVENT_VIEW)).toBe("sent");
    expect(fetchGame).toHaveBeenCalledOnce();
    expect(due()).toBe(false);

    getGame.mockResolvedValue(ok(away({ ...EVENT_DONE_VIEW, state_version: 20 }, 180)));
    setOnline(false);
    setOnline(true);
    await vi.advanceTimersByTimeAsync(0);
    expect(getGame).toHaveBeenCalledWith({ raise: false });
    expect(getSnapshot().envelope?.state.state_version).toBe(20);
    expect(due()).toBe(false);
  });

  it("closed, then a tab switch with the same last_action_at: no recap again, the action goes out", async () => {
    accept(away(EVENT_VIEW, 5));
    returnToTab();
    fetchGame.mockResolvedValue(ok(away(EVENT_VIEW, 120)));
    await sendAction(EVENT_CHOICE, EVENT_VIEW);
    expect(due()).toBe(true);
    closeRecap();
    expect(getSnapshot().session?.recapClosedFor).toBe(LEFT_AT);

    returnToTab();
    fetchGame.mockResolvedValue(ok(away(EVENT_VIEW, 125)));
    postAction.mockResolvedValue({ kind: "ok", data: EVENT_RESULT_ENVELOPE });
    expect(await sendAction(EVENT_CHOICE, EVENT_VIEW)).toBe("sent");
    expect(due()).toBe(false);
  });

  it("a new break after the closed one raises it again", async () => {
    accept(away(HUB_VIEW, 5));
    returnToTab();
    fetchGame.mockResolvedValueOnce(ok(away(HUB_VIEW, 120)));
    await sendAction({ type: "continue", plan_version: 0 }, HUB_VIEW);
    closeRecap();
    returnToTab();
    const later = "2026-12-03T09:00:00Z";
    fetchGame.mockResolvedValueOnce(ok(away({ ...HUB_VIEW, state_version: 9 }, 90, later)));
    expect(await sendAction({ type: "continue", plan_version: 0 }, HUB_VIEW)).toBe("dropped");
    expect(due()).toBe(true);
  });

  it("a bfcache restore raises it once; the next input doesn't check or raise again", async () => {
    accept(away(HUB_VIEW, 5));
    returnToTab();
    getGame.mockResolvedValue(ok(away(HUB_VIEW, 120)));
    pageShow(true);
    await vi.waitFor(() => expect(due()).toBe(true));
    expect(getGame).toHaveBeenCalledWith({ raise: true });
    closeRecap();
    postAction.mockResolvedValue({ kind: "ok", data: QUIET_ENVELOPE });
    expect(await sendAction({ type: "continue", plan_version: 0 }, HUB_VIEW)).toBe("sent");
    expect(fetchGame).not.toHaveBeenCalled();
    expect(due()).toBe(false);
  });

  it("a pageshow that isn't a bfcache restore fetches nothing", () => {
    accept(away(HUB_VIEW, 5));
    pageShow(false);
    expect(getGame).not.toHaveBeenCalled();
  });

  it("a bfcache restore with an empty store fetches nothing", async () => {
    // A page with no game, such as /logg-inn after a logout, restored from the bfcache:
    // no GET, so no 401 handling and no offline bar on a public page.
    reset();
    pageShow(true);
    await Promise.resolve();
    expect(getGame).not.toHaveBeenCalled();
    expect(fetchGame).not.toHaveBeenCalled();
  });

  it("a bfcache restore while a request is out only notes the tab return", async () => {
    accept(away(EVENT_VIEW, 5));
    const slow = held();
    postAction.mockReturnValueOnce(slow.promise);
    const sent = sendAction(EVENT_CHOICE, EVENT_VIEW);
    pageShow(true);
    expect(getGame).not.toHaveBeenCalled();
    slow.answer({ kind: "ok", data: EVENT_RESULT_ENVELOPE });
    await sent;
    // The next input checks first, and that check raises.
    fetchGame.mockResolvedValue(ok(away(EVENT_DONE_VIEW, 120)));
    expect(await sendAction({ type: "continue", plan_version: 0 }, EVENT_DONE_VIEW)).toBe(
      "dropped",
    );
    expect(due()).toBe(true);
  });

  it("a failed tab-return check drops the input, shows offline, and its retry still raises", async () => {
    vi.useFakeTimers();
    accept(away(EVENT_VIEW, 5));
    returnToTab();
    fetchGame.mockResolvedValue(TRANSPORT);
    getGame.mockResolvedValue(ok(away(EVENT_VIEW, 120)));
    expect(await sendAction(EVENT_CHOICE, EVENT_VIEW)).toBe("dropped");
    expect(postAction).not.toHaveBeenCalled();
    expect(getSnapshot().offline).toBe(true);
    await vi.advanceTimersByTimeAsync(2000);
    expect(getGame).toHaveBeenCalledWith({ raise: true });
    expect(due()).toBe(true);
    expect(getSnapshot().offline).toBe(false);
  });

  it("«Prøv igjen» on a slow raising check keeps it raising", async () => {
    vi.useFakeTimers();
    accept(away(EVENT_VIEW, 5));
    returnToTab();
    const slow = held();
    fetchGame.mockReturnValueOnce(slow.promise);
    fetchGame.mockResolvedValueOnce(ok(away(EVENT_VIEW, 120)));
    const sent = sendAction(EVENT_CHOICE, EVENT_VIEW);
    await vi.advanceTimersByTimeAsync(5000);
    retryNow();
    expect(await sent).toBe("dropped");
    expect(due()).toBe(true);
    expect(postAction).not.toHaveBeenCalled();
  });

  it("a setup step clears it, and so does another playthrough", () => {
    reset();
    accept(away(HUB_VIEW, 120));
    expect(due()).toBe(true);
    accept(envelope({ ...SETUP_VIEW, state_version: 9 }));
    expect(due()).toBe(false);

    reset();
    accept(away(HUB_VIEW, 120));
    accept(envelope({ ...HUB_VIEW, playthrough_id: "00000000-0000-4000-8000-000000000001" }));
    expect(due()).toBe(false);
  });

  it("a later completed envelope of the same playthrough drops a due recap", () => {
    reset();
    accept(away(HUB_VIEW, 120));
    expect(due()).toBe(true);
    accept(envelope({ ...HUB_VIEW, status: "completed", state_version: 9 }));
    expect(due()).toBe(false);
  });

  it("a plain loadGame() while a raising retry waits stays raising", async () => {
    vi.useFakeTimers();
    accept(away(EVENT_VIEW, 5));
    returnToTab();
    fetchGame.mockResolvedValue(TRANSPORT);
    expect(await sendAction(EVENT_CHOICE, EVENT_VIEW)).toBe("dropped");
    getGame.mockResolvedValue(ok(away(EVENT_VIEW, 120)));
    await loadGame();
    expect(getGame).toHaveBeenCalledWith({ raise: true });
    expect(due()).toBe(true);
  });

  it("a bfcache restore's fetch that fails in transport is retried raising", async () => {
    vi.useFakeTimers();
    accept(away(HUB_VIEW, 5));
    getGame.mockResolvedValueOnce(TRANSPORT);
    getGame.mockResolvedValueOnce(ok(away(HUB_VIEW, 120)));
    pageShow(true);
    await vi.advanceTimersByTimeAsync(0);
    expect(getGame).toHaveBeenCalledTimes(1);
    expect(due()).toBe(false);
    await vi.advanceTimersByTimeAsync(2000);
    expect(getGame).toHaveBeenCalledTimes(2);
    expect(getGame).toHaveBeenLastCalledWith({ raise: true });
    expect(due()).toBe(true);
  });

  it("a stale raising answer raises nothing", () => {
    reset();
    const old = nextSeq();
    accept(away(HUB_VIEW, 5));
    expect(acceptEnvelope(away(HUB_VIEW, 120), old, undefined, true)).toBe(false);
    expect(due()).toBe(false);
  });

  it("stays due across later envelopes until its button closes it", () => {
    reset();
    accept(away(HUB_VIEW, 120));
    accept(away({ ...HUB_VIEW, state_version: 9 }, 121));
    expect(due()).toBe(true);
    closeRecap();
    accept(away({ ...HUB_VIEW, state_version: 10 }, 122));
    expect(due()).toBe(false);
  });
});

describe("the month a page saw open (Story 5.1)", () => {
  // The hub announces new messages only in a month opened in this page; a load opens none.
  const opened = () => getSnapshot().session?.openedMonth ?? null;

  it("a first envelope opens no month: a load or a reload", () => {
    reset();
    accept(envelope(HUB_VIEW));
    expect(opened()).toBeNull();
  });

  it("the last setup step's answer opens month 1", () => {
    reset();
    accept(SETUP_ENVELOPE);
    expect(opened()).toBeNull();
    accept(envelope(HUB_VIEW));
    expect(opened()).toBe(1);
  });

  it("a continue to the next month opens it", () => {
    reset();
    accept(envelope(HUB_VIEW));
    accept(QUIET_ENVELOPE);
    expect(opened()).toBe(QUIET_ENVELOPE.state.calendar!.month);
  });

  it("a newer view of the same month opens none", () => {
    reset();
    accept(envelope(HUB_VIEW));
    accept(envelope(HUB_VIEW));
    expect(opened()).toBeNull();
  });
});
