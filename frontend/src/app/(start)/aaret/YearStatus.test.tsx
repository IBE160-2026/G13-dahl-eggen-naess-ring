// /aaret through the real game store (Story 4.2): Året on the hub's month, under the
// year-end gate, the full-screen gates that send the player to /hjem, and a load that is
// refused or fails. The client's calls are mocked as in BankStatus.test.tsx.
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { GameApiResult } from "@/shared/api/client";
import { OFFLINE_MESSAGE, TRANSPORT_MESSAGE } from "@/shared/api/messages";
import {
  COMPLETED_VIEW,
  HUB_VIEW,
  NEW_COPY,
  NEW_COPY_2,
  NONE_ENVELOPE,
  SETUP_ENVELOPE,
  YEAR_END_VIEW,
  envelope,
  withNewRows,
} from "@/shared/test/fixtures/envelopes";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

const getGameAnswer = vi.fn<() => Promise<GameApiResult>>();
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
    postAction: () => Promise.reject(new Error("Året sends nothing")),
  };
});

const announce = vi.fn<(message: string) => void>();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
  clearAnnouncements: () => {},
}));

const { YearStatus } = await import("./YearStatus");
const { reset } = await import("@/shared/api/reset");

beforeEach(() => {
  document.title = "";
});

afterEach(() => {
  reset();
  replace.mockReset();
  getGameAnswer.mockReset();
  announce.mockReset();
});

async function showYear(data = envelope(YEAR_END_VIEW)) {
  getGameAnswer.mockResolvedValue({ kind: "ok", data });
  render(<YearStatus />);
  return screen.findByRole("heading", { level: 1, name: data.state.calendar!.meta });
}

describe("/aaret, Året", () => {
  it("shows the year with focus on its h1, the title «Året» and Hjem as the current tab", async () => {
    // December's year end is a Hjem gate: Året still shows behind it.
    const h1 = await showYear();
    expect(h1).toHaveFocus();
    expect(document.title).toBe("Året · LifeMode");
    // The first screen after «Laster …» is not announced.
    expect(announce).not.toHaveBeenCalled();
    expect(replace).not.toHaveBeenCalled();
    for (const nav of screen.getAllByRole("navigation", { name: "Hovedmeny" })) {
      expect(within(nav).getByRole("link", { current: "page" })).toHaveTextContent("Hjem");
    }
    expect(screen.getByRole("link", { name: "Tilbake" })).toHaveAttribute("href", "/hjem");
    expect(screen.getByRole("group", { name: "Inn og ut per måned" })).toBeInTheDocument();
  });

  it("the Mobil tab carries its count of new messages here too (Story 5.1)", async () => {
    await showYear(envelope(withNewRows(YEAR_END_VIEW, [NEW_COPY, NEW_COPY_2])));
    for (const nav of screen.getAllByRole("navigation", { name: "Hovedmeny" })) {
      expect(within(nav).getByRole("link", { name: "Mobil, 2 nye" })).toBeInTheDocument();
    }
  });

  it("shows a completed life's last year", async () => {
    await showYear(envelope(COMPLETED_VIEW));
    expect(replace).not.toHaveBeenCalled();
  });

  it.each([
    ["the start", NONE_ENVELOPE],
    ["a setup step", SETUP_ENVELOPE],
    // A page load two hours after the last action (server_time 12:00): the recap (Story 4.3).
    ["the recap", envelope({ ...HUB_VIEW, last_action_at: "2026-12-02T10:00:00Z" })],
  ])("sends the player to /hjem under %s, with no tabs", async (_name, data) => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data });
    render(<YearStatus />);
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/hjem"));
    expect(screen.queryByRole("navigation")).toBeNull();
    expect(screen.queryByRole("heading", { level: 1 })).toBeNull();
  });

  it("a 401 on the load goes to the login page", async () => {
    getGameAnswer.mockResolvedValue({
      kind: "refused",
      status: 401,
      error: { code: "not_logged_in", message: "", state: null } as never,
    });
    render(<YearStatus />);
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/logg-inn?utlogget=1"));
  });

  it("a refused load shows the h1 «Året» and the message in place of «Laster …»", async () => {
    getGameAnswer.mockResolvedValue({
      kind: "refused",
      status: 500,
      error: { code: "internal", message: "Noe gikk galt. Prøv igjen.", state: null } as never,
    });
    render(<YearStatus />);
    expect(await screen.findByRole("heading", { level: 1, name: "Året" })).toBeInTheDocument();
    expect(screen.getByText("Noe gikk galt. Prøv igjen.")).toBeInTheDocument();
    expect(screen.queryByText("Laster …")).toBeNull();
    expect(replace).not.toHaveBeenCalled();
  });

  it("a failed load shows the h1 «Året» and the offline bar in place of «Laster …»", async () => {
    getGameAnswer.mockResolvedValue({ kind: "transport" });
    render(<YearStatus />);
    expect(await screen.findByText(OFFLINE_MESSAGE)).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: "Året" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Prøv igjen" })).toBeInTheDocument();
    expect(screen.queryByText("Laster …")).toBeNull();
    expect(replace).not.toHaveBeenCalled();
  });

  it("a load the server keeps answering with internal_error: the h1 and the transport line", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      const data = envelope(YEAR_END_VIEW);
      getGameAnswer.mockResolvedValueOnce({ kind: "transport", internalError: true });
      getGameAnswer.mockResolvedValueOnce({ kind: "transport", internalError: true });
      getGameAnswer.mockResolvedValueOnce({ kind: "ok", data });
      render(<YearStatus />);
      await act(async () => {
        await vi.advanceTimersByTimeAsync(2000);
      });
      expect(await screen.findByText(TRANSPORT_MESSAGE)).toBeInTheDocument();
      expect(screen.getByRole("heading", { level: 1, name: "Året" })).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "Prøv igjen" })).toBeInTheDocument();
      expect(screen.queryByText(OFFLINE_MESSAGE)).toBeNull();
      expect(screen.queryByText("Laster …")).toBeNull();
      expect(getGameAnswer).toHaveBeenCalledTimes(2);
      await user.click(screen.getByRole("button", { name: "Prøv igjen" }));
      expect(
        await screen.findByRole("heading", { level: 1, name: data.state.calendar!.meta }),
      ).toBeInTheDocument();
      expect(screen.queryByText(TRANSPORT_MESSAGE)).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });
});
