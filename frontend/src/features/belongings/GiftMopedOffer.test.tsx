// The gift moped's card (Story 8.4): each status as M-081's thread shows it, «Ta imot»
// sending `take_gift_moped`, the announcement and the focus on the status line after it,
// and the locks (offline, another action saving, the view's `locked`). The client's calls
// are mocked as in OptionCard.test.tsx; the store holds the view the gift is sent from.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { GameApiResult, GameRequest, PlayerView } from "@/shared/api/client";
import { GIFT_MOPED_TAKEN_MESSAGE } from "@/shared/api/messages";
import { acceptEnvelope, nextSeq } from "@/shared/api/store";
import {
  GIFT_MOPED,
  HUB_VIEW,
  envelope,
  plain,
  withGift,
  type GiftMopedView,
} from "@/shared/test/fixtures/envelopes";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

const postAction = vi.fn<(body: GameRequest) => Promise<GameApiResult>>();
vi.mock("@/shared/api/client", async () => {
  const store = await import("@/shared/api/store");
  const sequenced = async (answer: Promise<GameApiResult>) => {
    const seq = store.nextSeq();
    return { ...(await answer), seq };
  };
  return {
    getGame: async () => sequenced(Promise.reject(new Error("not in this test"))),
    fetchGame: () => sequenced(Promise.reject(new Error("not in this test"))),
    postAction: (body: GameRequest) => sequenced(postAction(body)),
  };
});

const announce = vi.fn<(message: string) => void>();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
  clearAnnouncements: () => {},
}));

const { GiftMopedOffer } = await import("./GiftMopedOffer");
const { useGame } = await import("@/shared/api/game");
const { reset } = await import("@/shared/api/reset");

const VIEW: PlayerView = withGift(HUB_VIEW, GIFT_MOPED.available);

/** The card as the thread renders it: from the store's view, as it changes. */
function Live() {
  const { envelope: shown, pendingAction, offline } = useGame();
  if (!shown) return null;
  const view = shown.state;
  const gift = view.belongings?.gift;
  return gift ? (
    <GiftMopedOffer view={view} gift={gift} pendingAction={pendingAction} offline={offline} />
  ) : null;
}

beforeEach(() => {
  acceptEnvelope(envelope(VIEW), nextSeq());
});

afterEach(() => {
  reset();
  replace.mockReset();
  postAction.mockReset();
  announce.mockReset();
});

function show(gift: GiftMopedView, offline = false) {
  render(<GiftMopedOffer view={VIEW} gift={gift} pendingAction={null} offline={offline} />);
}

const take = () => screen.getByRole("button", { name: "Ta imot Brukt moped i gave" });

describe("GiftMopedOffer (Story 8.4)", () => {
  it("available: the name, the value, the description, the tip and «Ta imot»", () => {
    show(GIFT_MOPED.available);
    expect(screen.getAllByText("Brukt moped i gave")[0]).toBeVisible();
    expect(screen.getByText(plain(GIFT_MOPED.available.value_text))).toBeInTheDocument();
    expect(screen.getByText(GIFT_MOPED.available.description)).toBeInTheDocument();
    expect(screen.getByText(GIFT_MOPED.available.tip!)).toBeInTheDocument();
    expect(take()).not.toHaveAttribute("aria-disabled");
  });

  it.each([
    ["taken", GIFT_MOPED.taken],
    ["expired", GIFT_MOPED.expired],
    ["blocked", GIFT_MOPED.blocked],
  ])("%s: no button, only the engine's line", (_, gift) => {
    show(gift);
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByText(gift.status_text!)).toBeInTheDocument();
  });

  it("the view's lock (the setup, a finished life): «Ta imot» is locked and sends nothing", async () => {
    const user = userEvent.setup();
    show({ ...GIFT_MOPED.available, locked: true });
    expect(take()).toHaveAttribute("aria-disabled", "true");
    await user.click(take());
    expect(postAction).not.toHaveBeenCalled();
  });

  it.each([
    ["the setup", "Du kan ta imot mopeden når oppstarten er ferdig."],
    ["a finished life", "Livet er ferdig, så du kan ikke ta imot mopeden."],
  ])(
    "%s: «Ta imot» is locked with the engine's reason, read with it (issue 550)",
    async (_, reason) => {
      const user = userEvent.setup();
      show({ ...GIFT_MOPED.available, locked: true, locked_reason: reason });
      expect(take()).toHaveAttribute("aria-disabled", "true");
      expect(take()).toHaveAccessibleDescription(reason);
      expect(screen.getByText(reason)).toBeVisible();
      await user.click(take());
      expect(postAction).not.toHaveBeenCalled();
    },
  );

  it("offline: «Ta imot» is locked, described by the offline bar, and sends nothing", async () => {
    const user = userEvent.setup();
    show(GIFT_MOPED.available, true);
    expect(take()).toHaveAttribute("aria-disabled", "true");
    expect(take()).toHaveAttribute("aria-describedby", OFFLINE_BAR_ID);
    await user.click(take());
    expect(postAction).not.toHaveBeenCalled();
  });

  it("while another action saves, «Ta imot» is locked", async () => {
    const user = userEvent.setup();
    const other = { type: "sell_moped" } as GameRequest["action"];
    render(
      <GiftMopedOffer
        view={VIEW}
        gift={GIFT_MOPED.available}
        pendingAction={{ action: other, request: {} as GameRequest, stillTrying: false }}
        offline={false}
      />,
    );
    expect(take()).toHaveAttribute("aria-disabled", "true");
    await user.click(take());
    expect(postAction).not.toHaveBeenCalled();
  });

  it("«Ta imot» sends take_gift_moped, announces it and moves focus to the status line", async () => {
    const user = userEvent.setup();
    const after: PlayerView = {
      ...withGift(HUB_VIEW, GIFT_MOPED.taken),
      state_version: VIEW.state_version + 1,
    };
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(after, { result: { result_id: null, replayed: false } }),
    });
    render(<Live />);
    await user.click(take());
    expect(postAction.mock.calls[0][0].action).toEqual({ type: "take_gift_moped" });
    await waitFor(() => expect(announce).toHaveBeenCalledWith(GIFT_MOPED_TAKEN_MESSAGE));
    await waitFor(() => expect(screen.getByText("Du tok imot mopeden.")).toHaveFocus());
    expect(screen.queryByRole("button")).toBeNull();
  });
});
