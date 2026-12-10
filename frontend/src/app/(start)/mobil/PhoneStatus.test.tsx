// /mobil through the real game store (Story 5.1): the inbox under the event and result
// gates, and the full-screen gates that send the player to /hjem. The client's calls are
// mocked as in BankStatus.test.tsx.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { GameApiResult, GameRequest } from "@/shared/api/client";
import { optionTakenMessage } from "@/shared/api/messages";
import {
  COMPLETED_VIEW,
  EVENT_ENVELOPE,
  EVENT_RESULT_ENVELOPE,
  EXPERIENCE,
  HUB_VIEW,
  NONE_ENVELOPE,
  SETUP_ENVELOPE,
  envelope,
  withOption,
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
    // A completed life's ending fills the screen; only the menu stays reachable (Story 4.4).
    ["the ending", envelope(COMPLETED_VIEW)],
  ])("sends the player to /hjem under %s, with no tabs", async (_name, data) => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data });
    render(<PhoneStatus />);
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/hjem"));
    expect(screen.queryByRole("navigation")).toBeNull();
    expect(screen.queryByRole("heading", { name: "Meldinger" })).toBeNull();
  });
});

describe("/mobil/[id], an offer's thread (Story 5.4)", () => {
  it("«Kjøp» sends take_option, then the card shows «Kjøpt.» and takes focus", async () => {
    const user = userEvent.setup();
    const before = withOption(HUB_VIEW, EXPERIENCE.available);
    const after = {
      ...withOption(HUB_VIEW, EXPERIENCE.taken, []),
      state_version: before.state_version + 1,
    };
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(before) });
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(after, { result: { result_id: null, replayed: false } }),
    });
    render(<PhoneStatus messageKey="m44-0" />);
    await user.click(await screen.findByRole("button", { name: "Kjøp Den store opplevelsen" }));
    expect(postAction.mock.calls[0][0]).toMatchObject({
      action: { type: "take_option", option: "experience" },
    });
    await waitFor(() => expect(screen.getByText("Kjøpt.")).toBeInTheDocument());
    expect(screen.queryByRole("button", { name: /Kjøp/ })).toBeNull();
    expect(announce).toHaveBeenCalledWith(optionTakenMessage("Den store opplevelsen"));
    await waitFor(() =>
      expect(screen.getByText("Kjøpt.").closest("[tabindex='-1']")).toHaveFocus(),
    );
  });
});
