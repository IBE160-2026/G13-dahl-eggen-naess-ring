// @vitest-environment node
// Node's own fetch, Request and AbortSignal: jsdom's AbortSignal can't go into Node's Request.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { getGame, signUp } from "./client";
import { reset } from "./reset";

const fetchMock = vi.fn<(request: Request) => Promise<Response>>();

beforeEach(() => {
  vi.stubGlobal("location", { origin: "http://lifemode.test" });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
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

  it("returns the game on a 200", async () => {
    fetchMock.mockResolvedValue(json(200, { status: "none" }));
    expect(await getGame()).toEqual({ kind: "ok", data: { status: "none" } });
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
    ["internal_error", () => Promise.resolve(json(500, { code: "internal_error", message: "x" }))],
    [
      "no envelope",
      () => Promise.resolve(new Response("<html>Bad gateway</html>", { status: 502 })),
    ],
  ])("treats %s as a transport failure, and never retries", async (_, answer) => {
    fetchMock.mockImplementation(answer);
    expect(await signUp(BODY)).toEqual({ kind: "transport" });
    expect(fetchMock).toHaveBeenCalledOnce();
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
    expect(await pending).toEqual({ kind: "aborted" });
  });

  it("ignores an answer that arrives after reset()", async () => {
    let answer: (response: Response) => void = () => {};
    fetchMock.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    const pending = getGame();
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalled());
    reset();
    answer(json(200, { status: "none" }));
    expect(await pending).toEqual({ kind: "aborted" });
  });
});
