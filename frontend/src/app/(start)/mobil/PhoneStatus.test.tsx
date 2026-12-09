// /mobil through the real game store (Story 5.1): the inbox under the event and result
// gates, and the full-screen gates that send the player to /hjem. The client's calls are
// mocked as in BankStatus.test.tsx.
import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { GameApiResult, GameRequest } from "@/shared/api/client";
import {
  EVENT_ENVELOPE,
  EVENT_RESULT_ENVELOPE,
  HUB_VIEW,
  NONE_ENVELOPE,
  SETUP_ENVELOPE,
  envelope,
} from "@/shared/test/fixtures/envelopes";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

const getGameAnswer = vi.fn<() => Promise<GameApiResult>>();
const postAction = vi.fn<(body: GameRequest) => Promise<GameApiResult>>();
vi.mock("@/shared/api/client", async () => {
  const store = await import("@/shared/api/store");
  const sequenced = async (answer: Promise<GameApiResult>) => {
    const seq = store.nextSeq();
    return { ...(await answer), seq };
  };
  return {
    getGame: async () => {
      await store.actionSettled();
      const result = await sequenced(getGameAnswer());
      if (result.kind === "ok" && store.acceptEnvelope(result.data, result.seq)) {
        store.setChrome(null);
      }
      return result;
    },
    fetchGame: () => sequenced(getGameAnswer()),
    postAction: (body: GameRequest) => sequenced(postAction(body)),
  };
});

const announce = vi.fn<(message: string) => void>();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
  clearAnnouncements: () => {},
}));

const { PhoneStatus } = await import("./PhoneStatus");
const { reset } = await import("@/shared/api/reset");

afterEach(() => {
  reset();
  replace.mockReset();
  getGameAnswer.mockReset();
  postAction.mockReset();
  announce.mockReset();
});

describe("/mobil, the inbox", () => {
  it.each([
    ["the event gate", EVENT_ENVELOPE],
    ["the result gate", EVENT_RESULT_ENVELOPE],
  ])("shows under %s, with the tabs", async (_name, data) => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data });
    render(<PhoneStatus />);
    expect(await screen.findByRole("heading", { level: 1, name: "Meldinger" })).toBeInTheDocument();
    expect(screen.getAllByRole("navigation", { name: "Hovedmeny" })).toHaveLength(2);
    expect(replace).not.toHaveBeenCalled();
  });

  it.each([
    ["the start", NONE_ENVELOPE],
    ["a setup step", SETUP_ENVELOPE],
    // A page load two hours after the last action (server_time 12:00): the recap (Story 4.3).
    ["the recap", envelope({ ...HUB_VIEW, last_action_at: "2026-12-02T10:00:00Z" })],
  ])("sends the player to /hjem under %s, with no tabs", async (_name, data) => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data });
    render(<PhoneStatus />);
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/hjem"));
    expect(screen.queryByRole("navigation")).toBeNull();
    expect(screen.queryByRole("heading", { name: "Meldinger" })).toBeNull();
  });
});
