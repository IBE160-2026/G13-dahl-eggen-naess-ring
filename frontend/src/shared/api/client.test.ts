// @vitest-environment node
// Node's own fetch, Request and AbortSignal: jsdom's AbortSignal can't go into Node's Request.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  HUB_VIEW,
  NONE_ENVELOPE,
  SETUP_ENVELOPE,
  envelope,
} from "@/shared/test/fixtures/envelopes";
import {
  changeNickname,
  changePassword,
  completeReset,
  deleteAccount,
  getGame,
  logIn,
  logOut,
  logOutEverywhere,
  postAction,
  requestReset,
  signUp,
} from "./client";
import { reset } from "./reset";
import { acceptEnvelope, getSnapshot, nextSeq, setChrome, setPendingAction } from "./store";

const fetchMock = vi.fn<(request: Request) => Promise<Response>>();

beforeEach(() => {
  vi.stubGlobal("location", { origin: "http://lifemode.test" });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  reset();
  fetchMock.mockReset();
  vi.unstubAllGlobals();
});

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

const BODY = { email: "ola@eks.no", password: "hemmelig1", nickname: "Mak", stay_logged_in: false };

describe("the API client", () => {
  it("posts the sign-up to /api/account on this origin", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    expect(await signUp(BODY)).toEqual({ kind: "ok", data: undefined });
    const request = fetchMock.mock.calls[0][0];
    expect(request.method).toBe("POST");
    expect(request.url).toBe("http://lifemode.test/api/account");
    expect(await request.json()).toEqual(BODY);
  });

  it("posts the login to /api/session", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    const body = { email: "ola@eks.no", password: "hemmelig1", stay_logged_in: true };
    expect(await logIn(body)).toEqual({ kind: "ok", data: undefined });
    const request = fetchMock.mock.calls[0][0];
    expect(request.method).toBe("POST");
    expect(request.url).toBe("http://lifemode.test/api/session");
    expect(await request.json()).toEqual(body);
  });

  it("gives a failed login its refusal, not a transport failure", async () => {
    const error = { code: "login_failed", message: "Feil e-post eller passord.", state: null };
    fetchMock.mockResolvedValue(json(401, { ...error, fields: [] }));
    expect(await logIn({ email: "a@b.no", password: "x", stay_logged_in: false })).toEqual({
      kind: "refused",
      status: 401,
      error: { ...error, fields: [] },
    });
  });

  it("posts a reset request to /api/password-reset and returns reset_by", async () => {
    fetchMock.mockResolvedValue(json(200, { reset_by: "team" }));
    expect(await requestReset({ email: "ola@eks.no" })).toEqual({
      kind: "ok",
      data: { reset_by: "team" },
    });
    const request = fetchMock.mock.calls[0][0];
    expect(request.method).toBe("POST");
    expect(request.url).toBe("http://lifemode.test/api/password-reset");
    expect(await request.json()).toEqual({ email: "ola@eks.no" });
  });

  it("posts a completed reset to /api/password-reset/complete", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    const body = { token: "abc", password: "nytt passord" };
    expect(await completeReset(body)).toEqual({ kind: "ok", data: undefined });
    const request = fetchMock.mock.calls[0][0];
    expect(request.method).toBe("POST");
    expect(request.url).toBe("http://lifemode.test/api/password-reset/complete");
    expect(await request.json()).toEqual(body);
  });

  it("gives a gone link its refusal with reset_by", async () => {
    const error = {
      code: "reset_link_invalid",
      message: "Lenken virker ikke lenger.",
      state: null,
      reset_by: "email",
    };
    fetchMock.mockResolvedValue(json(410, error));
    expect(await completeReset({ token: "x", password: "nytt passord" })).toEqual({
      kind: "refused",
      status: 410,
      error,
    });
  });

  it.each([
    ["logOut", logOut, "/api/session"],
    ["logOutEverywhere", logOutEverywhere, "/api/sessions"],
  ])("%s sends DELETE %s", async (_, call, path) => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    expect(await call()).toEqual({ kind: "ok", data: undefined });
    const request = fetchMock.mock.calls[0][0];
    expect(request.method).toBe("DELETE");
    expect(request.url).toBe(`http://lifemode.test${path}`);
  });

  it("a caller's own signal aborts the request, and its answer is ignored", async () => {
    let signal: AbortSignal | undefined;
    fetchMock.mockImplementation(
      (request) =>
        new Promise((_, reject) => {
          signal = request.signal;
          request.signal.addEventListener("abort", () =>
            reject(new DOMException("", "AbortError")),
          );
        }),
    );
    const controller = new AbortController();
    const pending = getGame(controller.signal);
    await vi.waitFor(() => expect(signal).toBeDefined());
    controller.abort();
    expect(signal!.aborted).toBe(true);
    expect(await pending).toMatchObject({ kind: "aborted" });
  });

  it("the caller's signal aborts the request without AbortSignal.any", async () => {
    vi.stubGlobal("AbortSignal", Object.assign(Object.create(AbortSignal), { any: undefined }));
    expect(AbortSignal.any).toBeUndefined();
    let signal: AbortSignal | undefined;
    fetchMock.mockImplementation(
      (request) =>
        new Promise((_, reject) => {
          signal = request.signal;
          request.signal.addEventListener("abort", () =>
            reject(new DOMException("", "AbortError")),
          );
        }),
    );
    const controller = new AbortController();
    const pending = getGame(controller.signal);
    await vi.waitFor(() => expect(signal).toBeDefined());
    controller.abort();
    expect(signal!.aborted).toBe(true);
    expect(await pending).toMatchObject({ kind: "aborted" });
  });

  it("an already aborted signal sends nothing", async () => {
    const controller = new AbortController();
    controller.abort();
    expect(await getGame(controller.signal)).toMatchObject({ kind: "aborted" });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("an answer after the caller's signal aborted is ignored, and other requests go on", async () => {
    let answer: (response: Response) => void = () => {};
    fetchMock.mockImplementationOnce(() => new Promise((resolve) => (answer = resolve)));
    const controller = new AbortController();
    const check = getGame(controller.signal);
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalled());
    controller.abort();
    answer(json(200, NONE_ENVELOPE));
    expect(await check).toMatchObject({ kind: "aborted" });

    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    expect(await logOut()).toEqual({ kind: "ok", data: undefined });
  });

  it("returns the game on a 200 and puts it in the game store", async () => {
    fetchMock.mockResolvedValue(json(200, NONE_ENVELOPE));
    expect(await getGame()).toMatchObject({ kind: "ok", data: NONE_ENVELOPE });
    expect(getSnapshot().envelope).toEqual(NONE_ENVELOPE);
  });

  it("a raising GET passes `raise` to the store: a break of an hour raises the recap (Story 4.3)", async () => {
    const view = { ...HUB_VIEW, last_action_at: "2026-12-02T10:00:00Z" };
    const away = envelope(view, { server_time: "2026-12-02T11:00:00Z" });
    acceptEnvelope(envelope(HUB_VIEW), nextSeq());
    fetchMock.mockResolvedValueOnce(json(200, away));
    await getGame();
    expect(getSnapshot().session?.recapDue ?? false).toBe(false);
    fetchMock.mockResolvedValueOnce(json(200, away));
    await getGame(undefined, { raise: true });
    expect(getSnapshot().session?.recapDue).toBe(true);
  });

  it("numbers every game request when it is sent, and a GET leaves a newer envelope be", async () => {
    let answer: (response: Response) => void = () => {};
    fetchMock.mockImplementationOnce(() => new Promise((resolve) => (answer = resolve)));
    const older = getGame();
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalledOnce());
    fetchMock.mockResolvedValueOnce(json(200, SETUP_ENVELOPE));
    const body = {
      request_id: "0b7f8a4e-1c2d-4e5f-8a9b-0c1d2e3f4a5b",
      playthrough_id: null,
      month: 1,
      action: { type: "start" as const, life_goal: "save_big" as const, library_version: "v1" },
    };
    const newer = await postAction(body);
    acceptEnvelope(SETUP_ENVELOPE, newer.seq);
    answer(json(200, NONE_ENVELOPE));
    const stale = await older;
    expect(stale.seq).toBeLessThan(newer.seq);
    expect(getSnapshot().envelope).toEqual(SETUP_ENVELOPE);
  });

  it("a GET waits while a game action is out, and goes once it settles", async () => {
    const body = {
      request_id: "0b7f8a4e-1c2d-4e5f-8a9b-0c1d2e3f4a5b",
      playthrough_id: null,
      month: 1,
      action: { type: "start" as const, life_goal: "save_big" as const, library_version: "v1" },
    };
    setPendingAction({ action: body.action, request: body, stillTrying: false });
    fetchMock.mockResolvedValue(json(200, NONE_ENVELOPE));
    const waiting = getGame();
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(fetchMock).not.toHaveBeenCalled();
    setPendingAction(null);
    expect(await waiting).toMatchObject({ kind: "ok" });
    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it("a GET waiting on an action answers aborted when its caller's signal aborts", async () => {
    const body = {
      request_id: "0b7f8a4e-1c2d-4e5f-8a9b-0c1d2e3f4a5b",
      playthrough_id: null,
      month: 1,
      action: { type: "start" as const, life_goal: "save_big" as const, library_version: "v1" },
    };
    setPendingAction({ action: body.action, request: body, stillTrying: false });
    const controller = new AbortController();
    const waiting = getGame(controller.signal);
    controller.abort();
    expect(await waiting).toMatchObject({ kind: "aborted" });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("a GET waits for an action at most the request timeout, then sends", async () => {
    vi.useFakeTimers();
    try {
      const body = {
        request_id: "0b7f8a4e-1c2d-4e5f-8a9b-0c1d2e3f4a5b",
        playthrough_id: null,
        month: 1,
        action: { type: "start" as const, life_goal: "save_big" as const, library_version: "v1" },
      };
      setPendingAction({ action: body.action, request: body, stillTrying: false });
      fetchMock.mockResolvedValue(json(200, NONE_ENVELOPE));
      const waiting = getGame();
      await vi.advanceTimersByTimeAsync(14_999);
      expect(fetchMock).not.toHaveBeenCalled();
      await vi.advanceTimersByTimeAsync(1);
      expect(await waiting).toMatchObject({ kind: "ok" });
      expect(fetchMock).toHaveBeenCalledOnce();
    } finally {
      vi.useRealTimers();
    }
  });

  it("a GET waiting on an action sends nothing if reset() runs meanwhile", async () => {
    const body = {
      request_id: "0b7f8a4e-1c2d-4e5f-8a9b-0c1d2e3f4a5b",
      playthrough_id: null,
      month: 1,
      action: { type: "start" as const, life_goal: "save_big" as const, library_version: "v1" },
    };
    setPendingAction({ action: body.action, request: body, stillTrying: false });
    const waiting = getGame();
    reset();
    expect(await waiting).toMatchObject({ kind: "aborted" });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("a game request still out after 15 s is aborted as a transport failure", async () => {
    vi.useFakeTimers();
    try {
      let signal: AbortSignal | undefined;
      fetchMock.mockImplementation(
        (request) =>
          new Promise((_, reject) => {
            signal = request.signal;
            request.signal.addEventListener("abort", () =>
              reject(new DOMException("", "AbortError")),
            );
          }),
      );
      const pending = getGame();
      await vi.advanceTimersByTimeAsync(14_999);
      expect(signal!.aborted).toBe(false);
      await vi.advanceTimersByTimeAsync(1);
      expect(await pending).toMatchObject({ kind: "transport" });
    } finally {
      vi.useRealTimers();
    }
  });

  it("clears an earlier chrome line when a fresh game arrives", async () => {
    setChrome("Fikk ikke kontakt med LifeMode.");
    fetchMock.mockResolvedValue(json(200, NONE_ENVELOPE));
    await getGame();
    expect(getSnapshot().chrome).toBeNull();
  });

  it("leaves the store alone on a refusal", async () => {
    fetchMock.mockResolvedValue(json(401, { code: "not_logged_in", message: "x", state: null }));
    expect((await getGame()).kind).toBe("refused");
    expect(getSnapshot().envelope).toBeNull();
  });

  it("posts a game action once, and doesn't touch the store itself", async () => {
    const body = {
      request_id: "0b7f8a4e-1c2d-4e5f-8a9b-0c1d2e3f4a5b",
      playthrough_id: null,
      month: 1,
      action: { type: "start" as const, life_goal: "save_big" as const, library_version: "v1" },
    };
    fetchMock.mockResolvedValue(json(500, { code: "internal_error", message: "x" }));
    expect(await postAction(body)).toMatchObject({ kind: "transport", internalError: true });
    expect(fetchMock).toHaveBeenCalledOnce();
    const request = fetchMock.mock.calls[0][0];
    expect(request.method).toBe("POST");
    expect(request.url).toBe("http://lifemode.test/api/game/actions");
    expect(await request.json()).toEqual(body);

    fetchMock.mockResolvedValue(json(200, SETUP_ENVELOPE));
    expect(await postAction(body)).toMatchObject({ kind: "ok", data: SETUP_ENVELOPE });
    expect(getSnapshot().envelope).toBeNull();
  });

  it("sends the nickname change as PATCH /api/account", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    expect(await changeNickname({ nickname: " Mak " })).toEqual({ kind: "ok", data: undefined });
    const request = fetchMock.mock.calls[0][0];
    expect(request.method).toBe("PATCH");
    expect(request.url).toBe("http://lifemode.test/api/account");
    expect(await request.json()).toEqual({ nickname: " Mak " });
  });

  it("sends the deletion as DELETE /api/account with the password", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    expect(await deleteAccount({ password: "riktig hest" })).toEqual({
      kind: "ok",
      data: undefined,
    });
    const request = fetchMock.mock.calls[0][0];
    expect(request.method).toBe("DELETE");
    expect(request.url).toBe("http://lifemode.test/api/account");
    expect(await request.json()).toEqual({ password: "riktig hest" });
  });

  it("gives a wrong password its refusal with the field code", async () => {
    const error = {
      code: "wrong_password",
      message: "Feil passord.",
      state: null,
      fields: [{ field: "password", code: "wrong_password" }],
    };
    fetchMock.mockResolvedValue(json(403, error));
    expect(await deleteAccount({ password: "feil" })).toEqual({
      kind: "refused",
      status: 403,
      error,
    });
  });

  it("sends the password change as PUT /api/account/password with both passwords", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    const body = { current_password: "riktig hest", new_password: "nytt passord" };
    expect(await changePassword(body)).toEqual({ kind: "ok", data: undefined });
    expect(fetchMock).toHaveBeenCalledOnce();
    const request = fetchMock.mock.calls[0][0];
    expect(request.method).toBe("PUT");
    expect(request.url).toBe("http://lifemode.test/api/account/password");
    expect(await request.json()).toEqual(body);
  });

  it("gives a wrong current password its refusal with the field code", async () => {
    const error = {
      code: "wrong_password",
      message: "Feil passord.",
      state: null,
      fields: [{ field: "current_password", code: "wrong_password" }],
    };
    fetchMock.mockResolvedValue(json(403, error));
    expect(
      await changePassword({ current_password: "feil", new_password: "nytt passord" }),
    ).toEqual({ kind: "refused", status: 403, error });
  });

  it("gives an invalid nickname its refusal with the field code", async () => {
    const error = {
      code: "invalid_input",
      message: "…",
      state: null,
      fields: [{ field: "nickname", code: "too_short" }],
    };
    fetchMock.mockResolvedValue(json(422, error));
    expect(await changeNickname({ nickname: "M" })).toEqual({
      kind: "refused",
      status: 422,
      error,
    });
  });

  it("gives a refusal its envelope and status", async () => {
    const error = {
      code: "email_in_use",
      message: "…",
      state: null,
      fields: [{ field: "email", code: "email_in_use" }],
    };
    fetchMock.mockResolvedValue(json(409, error));
    expect(await signUp(BODY)).toEqual({ kind: "refused", status: 409, error });
  });

  it.each([
    ["no answer", () => Promise.reject(new TypeError("Failed to fetch"))],
    ["unavailable", () => Promise.resolve(json(503, { code: "unavailable", message: "x" }))],
    ["origin_refused", () => Promise.resolve(json(403, { code: "origin_refused", message: "x" }))],
    [
      "no envelope",
      () => Promise.resolve(new Response("<html>Bad gateway</html>", { status: 502 })),
    ],
  ])("treats %s as a transport failure, and never retries", async (_, answer) => {
    fetchMock.mockImplementation(answer);
    expect(await signUp(BODY)).toEqual({ kind: "transport" });
    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it("treats internal_error as a transport failure marked for the game client", async () => {
    fetchMock.mockResolvedValue(json(500, { code: "internal_error", message: "x" }));
    expect(await signUp(BODY)).toEqual({ kind: "transport", internalError: true });
    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it("never times out an account call", async () => {
    vi.useFakeTimers();
    try {
      let answer: (response: Response) => void = () => {};
      fetchMock.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
      const pending = signUp(BODY);
      await vi.advanceTimersByTimeAsync(60_000);
      answer(new Response(null, { status: 204 }));
      expect(await pending).toEqual({ kind: "ok", data: undefined });
    } finally {
      vi.useRealTimers();
    }
  });

  it("reset() aborts a request in flight, and its answer is ignored", async () => {
    let signal: AbortSignal | undefined;
    fetchMock.mockImplementation(
      (request) =>
        new Promise((_, reject) => {
          signal = request.signal;
          request.signal.addEventListener("abort", () =>
            reject(new DOMException("", "AbortError")),
          );
        }),
    );
    const pending = getGame();
    await vi.waitFor(() => expect(signal).toBeDefined());
    reset();
    expect(signal!.aborted).toBe(true);
    expect(await pending).toMatchObject({ kind: "aborted" });
  });

  it("ignores an answer that arrives after reset()", async () => {
    let answer: (response: Response) => void = () => {};
    fetchMock.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    const pending = getGame();
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalled());
    reset();
    answer(json(200, NONE_ENVELOPE));
    expect(await pending).toMatchObject({ kind: "aborted" });
  });
});
