import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  NONE_ENVELOPE,
  NONE_VIEW,
  PLAYTHROUGH_ID,
  SETUP_ENVELOPE,
  SETUP_VIEW,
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
}));

const { sendAction, useGame } = await import("./game");
const { reset } = await import("./reset");
const { acceptEnvelope, getSnapshot } = await import("./store");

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

describe("the game store", () => {
  it("reset() clears it", () => {
    expect(getSnapshot().envelope).not.toBeNull();
    reset();
    expect(getSnapshot()).toEqual({ envelope: null, session: null, pending: false, chrome: null });
  });

  it("clears the page-session record when the playthrough changes", () => {
    const before = getSnapshot().session;
    expect(before).toEqual({ playthroughId: null });
    acceptEnvelope(NONE_ENVELOPE);
    expect(getSnapshot().session).toBe(before);
    acceptEnvelope(SETUP_ENVELOPE);
    expect(getSnapshot().session).toEqual({ playthroughId: PLAYTHROUGH_ID });
    expect(getSnapshot().session).not.toBe(before);
  });

  it("useGame re-renders with each change", () => {
    const { result } = renderHook(() => useGame());
    expect(result.current.envelope).toEqual(NONE_ENVELOPE);
    act(() => acceptEnvelope(SETUP_ENVELOPE));
    expect(result.current.envelope).toEqual(SETUP_ENVELOPE);
  });
});
