// @vitest-environment node
// Node's own fetch, Request and AbortSignal: jsdom's AbortSignal can't go into Node's Request.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { HUB_VIEW, envelope } from "@/shared/test/fixtures/envelopes";
import { getDisclosures, markDisclosureSeen } from "./client";
import { acknowledgeDisclosure } from "./disclosures";
import { onLoggedOut } from "./game";
import { reset } from "./reset";
import { acceptEnvelope, getSnapshot, nextSeq, setOffline } from "./store";

const fetchMock = vi.fn<(request: Request) => Promise<Response>>();

beforeEach(() => {
  vi.stubGlobal("location", { origin: "http://lifemode.test" });
  vi.stubGlobal("fetch", fetchMock);
  acceptEnvelope(envelope(HUB_VIEW), nextSeq());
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

/** HUB_VIEW with D17 seen by the account. */
function seenView() {
  const explain = HUB_VIEW.explain!;
  return {
    ...HUB_VIEW,
    explain: {
      ...explain,
      disclosures: explain.disclosures.map((d) => (d.id === "D17" ? { ...d, seen: true } : d)),
    },
  };
}

const PAGE = {
  groups: [{ name: "Penger og skatt", items: [{ id: "D1", title: "Skatt", text: "Skatten …" }] }],
};

describe("the disclosure calls", () => {
  it("posts {disclosure_id} to /api/disclosures/seen", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    expect(await markDisclosureSeen({ disclosure_id: "D26" })).toEqual({
      kind: "ok",
      data: undefined,
    });
    const request = fetchMock.mock.calls[0][0];
    expect(request.method).toBe("POST");
    expect(request.url).toBe("http://lifemode.test/api/disclosures/seen");
    expect(await request.json()).toEqual({ disclosure_id: "D26" });
  });

  it("reads «Om tallene» from GET /api/disclosures, leaving the store alone", async () => {
    fetchMock.mockResolvedValue(json(200, PAGE));
    const before = getSnapshot();
    expect(await getDisclosures()).toEqual({ kind: "ok", data: PAGE });
    const request = fetchMock.mock.calls[0][0];
    expect(request.method).toBe("GET");
    expect(request.url).toBe("http://lifemode.test/api/disclosures");
    expect(getSnapshot()).toBe(before);
  });
});

describe("acknowledgeDisclosure («Skjønner»)", () => {
  it("on a 204 adds the id to the page session, with no refetch", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    expect(await acknowledgeDisclosure("D17")).toBe("ok");
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(getSnapshot().session?.seenDisclosures).toEqual(["D17"]);
  });

  it("offline sends nothing and stores nothing", async () => {
    setOffline(true);
    expect(await acknowledgeDisclosure("D17")).toBe("offline");
    expect(fetchMock).not.toHaveBeenCalled();
    expect(getSnapshot().session?.seenDisclosures).toBeUndefined();
  });

  it("after a lost answer fetches GET /api/game once and stores nothing on the device", async () => {
    fetchMock.mockRejectedValueOnce(new TypeError("network"));
    fetchMock.mockResolvedValueOnce(json(200, envelope(HUB_VIEW)));
    expect(await acknowledgeDisclosure("D17")).toBe("transport");
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls[1][0].url).toBe("http://lifemode.test/api/game");
    expect(getSnapshot().session?.seenDisclosures).toBeUndefined();
  });

  it("after a lost answer that was stored, the refetched view decides: ok", async () => {
    fetchMock.mockRejectedValueOnce(new TypeError("network"));
    fetchMock.mockResolvedValueOnce(json(200, envelope(seenView())));
    expect(await acknowledgeDisclosure("D17")).toBe("ok");
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(getSnapshot().session?.seenDisclosures).toEqual(["D17"]);
  });

  it("after a lost answer, the refetched view decides even when the store keeps a newer one", async () => {
    // The held envelope is newer than the refetch, so the refetch isn't accepted.
    acceptEnvelope(envelope({ ...HUB_VIEW, state_version: HUB_VIEW.state_version + 5 }), nextSeq());
    const held = getSnapshot().envelope;
    fetchMock.mockRejectedValueOnce(new TypeError("network"));
    fetchMock.mockResolvedValueOnce(json(200, envelope(seenView())));
    expect(await acknowledgeDisclosure("D17")).toBe("ok");
    expect(getSnapshot().envelope).toBe(held);
    expect(getSnapshot().session?.seenDisclosures).toEqual(["D17"]);
  });

  it("after a lost answer, a refused GET /api/game other than 401 is `refused`", async () => {
    fetchMock.mockRejectedValueOnce(new TypeError("network"));
    fetchMock.mockResolvedValueOnce(
      json(422, { code: "invalid_input", message: "Noe mangler.", state: null }),
    );
    expect(await acknowledgeDisclosure("D17")).toBe("refused");
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(getSnapshot().session?.seenDisclosures).toBeUndefined();
  });

  it("a refusal is `refused` and is never retried", async () => {
    fetchMock.mockResolvedValue(
      json(422, { code: "invalid_input", message: "Noe mangler.", state: null }),
    );
    expect(await acknowledgeDisclosure("D17")).toBe("refused");
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(getSnapshot().session?.seenDisclosures).toBeUndefined();
  });

  it("a 401 resets and tells the screen to go to the login page", async () => {
    const listener = vi.fn();
    const stop = onLoggedOut(listener);
    fetchMock.mockResolvedValue(json(401, { code: "not_logged_in", message: "", state: null }));
    expect(await acknowledgeDisclosure("D17")).toBe("logged-out");
    expect(listener).toHaveBeenCalledTimes(1);
    expect(getSnapshot().envelope).toBeNull();
    stop();
  });

  it("is single-flight per id", async () => {
    let answer: (response: Response) => void = () => {};
    fetchMock.mockReturnValue(new Promise((resolve) => (answer = resolve)));
    const first = acknowledgeDisclosure("D17");
    expect(await acknowledgeDisclosure("D17")).toBe("aborted");
    answer(new Response(null, { status: 204 }));
    expect(await first).toBe("ok");
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
