import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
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
import type { GameApiResult, GameRequest } from "./client";
import {
  FIGURES_CHANGED_MESSAGE,
  OTHER_DEVICE_MESSAGE,
  SAVING_MESSAGE,
  TRANSPORT_MESSAGE,
} from "./messages";

const postAction = vi.fn<(body: GameRequest) => Promise<GameApiResult>>();
const getGame = vi.fn<() => Promise<GameApiResult>>();
vi.mock("./client", () => ({
  postAction: (body: GameRequest) => postAction(body),
  getGame: () => getGame(),
}));
const announce = vi.fn<(message: string) => void>();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
  clearAnnouncements: () => {},
}));

const { sendAction, useGame } = await import("./game");
const { reset } = await import("./reset");
const { acceptEnvelope, acceptView, closeResult, getSnapshot, subscribe } = await import("./store");

const START = { type: "start", life_goal: "debt_free", library_version: "v1" } as const;

function refusal(status: number, code: string, state: unknown): GameApiResult {
  return {
    kind: "refused",
    status,
    error: { code, message: "x", state } as never,
  };
}

beforeEach(() => {
  acceptEnvelope(NONE_ENVELOPE);
});

afterEach(() => {
  reset();
  postAction.mockReset();
  getGame.mockReset();
  announce.mockReset();
});

describe("sendAction", () => {
  it("builds the request from the shown view with a new request_id each time", async () => {
    postAction.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    expect(await sendAction(START, NONE_VIEW)).toBe("sent");
    acceptEnvelope(NONE_ENVELOPE);
    await sendAction(START, NONE_VIEW);
    const [first, second] = postAction.mock.calls.map(([body]) => body);
    expect(first).toMatchObject({ playthrough_id: null, month: 1, action: START });
    expect(first.request_id).toMatch(/^[0-9a-f-]{36}$/);
    expect(first.request_id).not.toBe(second.request_id);
  });

  it("is single-flight: a second call while one is out sends nothing", async () => {
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    const first = sendAction(START, NONE_VIEW);
    expect(getSnapshot().pending).toBe(true);
    expect(announce).toHaveBeenCalledWith(SAVING_MESSAGE);
    expect(await sendAction(START, NONE_VIEW)).toBe("busy");
    answer({ kind: "ok", data: SETUP_ENVELOPE });
    expect(await first).toBe("sent");
    expect(postAction).toHaveBeenCalledOnce();
    expect(getSnapshot().pending).toBe(false);
    expect(getSnapshot().envelope).toEqual(SETUP_ENVELOPE);
  });

  it("a 409 with the same playthrough shows the start again with the figures line", async () => {
    const newer = { ...NONE_VIEW, start: { ...NONE_VIEW.start!, library_version: "v2" } };
    postAction.mockResolvedValue(refusal(409, "game_changed", newer));
    expect(await sendAction(START, NONE_VIEW)).toBe("refused");
    expect(getSnapshot().envelope?.state).toEqual(newer);
    expect(getSnapshot().chrome).toBe(FIGURES_CHANGED_MESSAGE);
    expect(announce).toHaveBeenLastCalledWith(FIGURES_CHANGED_MESSAGE);
    expect(getGame).not.toHaveBeenCalled();
  });

  it("a 409 whose view names another playthrough says it changed on another device", async () => {
    postAction.mockResolvedValue(refusal(409, "game_changed", SETUP_VIEW));
    expect(await sendAction(START, NONE_VIEW)).toBe("refused");
    expect(getSnapshot().envelope?.state.playthrough_id).toBe(PLAYTHROUGH_ID);
    expect(getSnapshot().chrome).toBe(OTHER_DEVICE_MESSAGE);
  });

  it("a refusal with state null asks GET /api/game once", async () => {
    postAction.mockResolvedValue(refusal(422, "invalid_input", null));
    getGame.mockResolvedValue({ kind: "ok", data: NONE_ENVELOPE });
    expect(await sendAction(START, NONE_VIEW)).toBe("refetched");
    expect(getGame).toHaveBeenCalledOnce();
    expect(getSnapshot().chrome).toBeNull();
  });

  it("a 401 on that refetch resets the client and reports the logout", async () => {
    postAction.mockResolvedValue(refusal(422, "invalid_input", null));
    getGame.mockResolvedValue(refusal(401, "not_logged_in", null));
    expect(await sendAction(START, NONE_VIEW)).toBe("logged-out");
    expect(getSnapshot().envelope).toBeNull();
  });

  it("a transport failure on that refetch shows and announces the transport line", async () => {
    postAction.mockResolvedValue(refusal(422, "invalid_input", null));
    getGame.mockResolvedValue({ kind: "transport" });
    expect(await sendAction(START, NONE_VIEW)).toBe("transport");
    expect(getSnapshot()).toMatchObject({ pending: false, chrome: TRANSPORT_MESSAGE });
    expect(announce).toHaveBeenLastCalledWith(TRANSPORT_MESSAGE);
    expect(getSnapshot().envelope).toEqual(NONE_ENVELOPE);
  });

  it("a 401 resets the client and reports the logout", async () => {
    postAction.mockResolvedValue(refusal(401, "not_logged_in", null));
    expect(await sendAction(START, NONE_VIEW)).toBe("logged-out");
    expect(getSnapshot().envelope).toBeNull();
    expect(getGame).not.toHaveBeenCalled();
  });

  it("a transport failure shows the transport line and unlocks", async () => {
    postAction.mockResolvedValue({ kind: "transport" });
    expect(await sendAction(START, NONE_VIEW)).toBe("transport");
    expect(getSnapshot()).toMatchObject({ pending: false, chrome: TRANSPORT_MESSAGE });
    expect(getSnapshot().envelope).toEqual(NONE_ENVELOPE);
    expect(postAction).toHaveBeenCalledOnce();
  });
});

describe("the gift choice and its result", () => {
  const CHOICE = { type: "gift_choice", option: 1 } as const;

  beforeEach(() => {
    acceptEnvelope(SETUP_ENVELOPE);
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
    expect(postAction.mock.calls[0][0]).toMatchObject({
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
    acceptView(RESULT_ENVELOPE.state);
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
    acceptEnvelope(envelope(RESULT_ENVELOPE.state));
    expect(getSnapshot().session?.shownResult).toBeNull();
  });
});

describe("the game store", () => {
  it("reset() clears it", () => {
    expect(getSnapshot().envelope).not.toBeNull();
    reset();
    expect(getSnapshot()).toEqual({ envelope: null, session: null, pending: false, chrome: null });
  });

  it("clears the page-session record when the playthrough changes", () => {
    const before = getSnapshot().session;
    expect(before).toEqual({ playthroughId: null, shownResult: null });
    acceptEnvelope(NONE_ENVELOPE);
    expect(getSnapshot().session).toBe(before);
    acceptEnvelope(SETUP_ENVELOPE);
    expect(getSnapshot().session).toEqual({ playthroughId: PLAYTHROUGH_ID, shownResult: null });
    expect(getSnapshot().session).not.toBe(before);
  });

  it("on a shared PC, the first player's late answer never reaches the next player", async () => {
    // Story 2.10 (AD-18). Player A chose in the gift; A logs out before the answer; B logs
    // in. The client answers `aborted` for a request sent before reset() (client.test.ts,
    // «ignores an answer that arrives after reset()»), so the mock answers that here.
    acceptEnvelope(SETUP_ENVELOPE);
    let answerA: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answerA = resolve)));
    const sent = sendAction({ type: "gift_choice", option: 0 }, SETUP_VIEW);
    await vi.waitFor(() => expect(postAction).toHaveBeenCalledOnce());

    reset(); // A's «Logg ut»
    const announcedBefore = announce.mock.calls.length;
    const bEnvelope = envelope({ ...NONE_VIEW, nickname: "Bent" });
    acceptEnvelope(bEnvelope); // B's GET /api/game after the login
    answerA({ kind: "aborted" });

    expect(await sent).toBe("aborted");
    // Nothing from A's request is announced to B.
    expect(announce.mock.calls.length).toBe(announcedBefore);
    expect(getSnapshot()).toEqual({
      envelope: bEnvelope,
      session: { playthroughId: null, shownResult: null },
      pending: false,
      chrome: null,
    });
  });

  it("useGame re-renders with each change", () => {
    const { result } = renderHook(() => useGame());
    expect(result.current.envelope).toEqual(NONE_ENVELOPE);
    act(() => acceptEnvelope(SETUP_ENVELOPE));
    expect(result.current.envelope).toEqual(SETUP_ENVELOPE);
  });
});

describe("continue (Story 2.6)", () => {
  beforeEach(() => {
    acceptEnvelope(envelope(HUB_VIEW));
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
    expect(getSnapshot().pending).toBe(false);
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
