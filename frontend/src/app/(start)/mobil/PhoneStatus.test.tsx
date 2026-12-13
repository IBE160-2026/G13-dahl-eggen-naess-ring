// /mobil through the real game store (Story 5.1): the inbox under the event and result
// gates, and the full-screen gates that send the player to /hjem. The client's calls are
// mocked as in BankStatus.test.tsx. Story 6.2: an invitation's thread.
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { GameApiResult, GameRequest, PlayerView } from "@/shared/api/client";
import {
  GIFT_MOPED_TAKEN_MESSAGE,
  optionTakenMessage,
  STILL_TRYING_MESSAGE,
} from "@/shared/api/messages";
import {
  APRIL_DONE_VIEW,
  COMPLETED_VIEW,
  EVENT_ENVELOPE,
  EVENT_RESULT_ENVELOPE,
  EXPERIENCE,
  GIFT_MOPED,
  HUB_VIEW,
  NONE_ENVELOPE,
  SETUP_ENVELOPE,
  envelope,
  withGift,
  withOption,
} from "@/shared/test/fixtures/envelopes";
import ciSiste from "@/shared/test/fixtures/views/ci-siste.json";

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
  it("«Kjøp opplevelsen» asks in a sheet that sends take_option, then the card shows «Kjøpt.» and takes focus", async () => {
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
    await user.click(
      await screen.findByRole("button", { name: "Kjøp opplevelsen Den store opplevelsen" }),
    );
    // #382: the purchase asks once in its sheet; only the sheet's button sends.
    expect(postAction).not.toHaveBeenCalled();
    const sheet = within(screen.getByRole("dialog", { name: "Vil du kjøpe dette?" }));
    await user.click(sheet.getByRole("button", { name: "Kjøp opplevelsen" }));
    expect(postAction.mock.calls[0][0]).toMatchObject({
      action: { type: "take_option", option: "experience" },
    });
    await waitFor(() => expect(screen.getByText("Kjøpt.")).toBeInTheDocument());
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.queryByRole("button", { name: /Kjøp/ })).toBeNull();
    expect(announce).toHaveBeenCalledWith(optionTakenMessage("Den store opplevelsen"));
    await waitFor(() =>
      expect(screen.getByText("Kjøpt.").closest("[tabindex='-1']")).toHaveFocus(),
    );
  });
});

describe("/mobil/[id], a slow purchase in the thread (issue 382)", () => {
  it("reads «Prøver fortsatt …» in its sheet, whose «Prøv igjen» resends take_option", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      getGameAnswer.mockResolvedValue({
        kind: "ok",
        data: envelope(withOption(HUB_VIEW, EXPERIENCE.available)),
      });
      postAction.mockReturnValue(new Promise(() => {}));
      render(<PhoneStatus messageKey="m44-0" />);
      await user.click(
        await screen.findByRole("button", { name: "Kjøp opplevelsen Den store opplevelsen" }),
      );
      const sheet = within(screen.getByRole("dialog", { name: "Vil du kjøpe dette?" }));
      await user.click(sheet.getByRole("button", { name: "Kjøp opplevelsen" }));
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5000);
      });
      expect(sheet.getByRole("button", { name: STILL_TRYING_MESSAGE })).toBeInTheDocument();
      await user.click(sheet.getByRole("button", { name: "Prøv igjen" }));
      await waitFor(() => expect(postAction).toHaveBeenCalledTimes(2));
      expect(postAction.mock.calls[1][0].action).toEqual({
        type: "take_option",
        option: "experience",
      });
    } finally {
      vi.useRealTimers();
    }
  });
});

describe("/mobil/[id], the card offer's thread (Story 7.1)", () => {
  type Credit = NonNullable<PlayerView["credit"]>;
  // The engine's offer (ci-siste), unlocked as with a steady wage.
  const OFFER = { ...(ciSiste as PlayerView).credit!.offer!, locked_reason: null };
  const CARD_OPTION = {
    ...EXPERIENCE.available,
    option: "credit_card",
    name: "Kredittkort",
  } as typeof EXPERIENCE.available;
  const withCredit = (credit: Credit): PlayerView => ({
    ...withOption(HUB_VIEW, CARD_OPTION, []),
    credit,
  });

  it("answers M-070 with the card offer, and «Ta kortet» sends take_card", async () => {
    const user = userEvent.setup();
    const before = withCredit({ offer: OFFER, card: null });
    const after = {
      ...withCredit({ offer: null, card: {} as NonNullable<Credit["card"]> }),
      state_version: before.state_version + 1,
    };
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(before) });
    postAction.mockResolvedValue({ kind: "ok", data: envelope(after) });
    render(<PhoneStatus messageKey="m44-0" />);
    expect(await screen.findByText(OFFER.teaching)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: OFFER.action_label }));
    expect(postAction.mock.calls[0][0]).toMatchObject({
      action: { type: "take_card", payment: { mode: "full" } },
    });
    await waitFor(() =>
      expect(screen.getByText("Du har kredittkort.").closest("[tabindex='-1']")).toHaveFocus(),
    );
  });

  it("says the offer isn't open before 18", async () => {
    getGameAnswer.mockResolvedValue({
      kind: "ok",
      data: envelope(withCredit({ offer: null, card: null })),
    });
    render(<PhoneStatus messageKey="m44-0" />);
    expect(await screen.findByText("Tilbudet er ikke åpent nå.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: OFFER.action_label })).toBeNull();
  });
});

describe("/mobil/[id], the gift moped's thread (Story 8.4)", () => {
  it("answers M-081 with the gift card, and «Ta imot» sends take_gift_moped", async () => {
    const user = userEvent.setup();
    const before = withGift(HUB_VIEW, GIFT_MOPED.available);
    const after = {
      ...withGift(HUB_VIEW, GIFT_MOPED.taken),
      state_version: before.state_version + 1,
    };
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(before) });
    postAction.mockResolvedValue({ kind: "ok", data: envelope(after) });
    render(<PhoneStatus messageKey="m17-0" />);
    expect(await screen.findByText(GIFT_MOPED.available.description)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Ta imot Brukt moped i gave" }));
    expect(postAction.mock.calls[0][0]).toMatchObject({ action: { type: "take_gift_moped" } });
    expect(announce).toHaveBeenCalledWith(GIFT_MOPED_TAKEN_MESSAGE);
    await waitFor(() => expect(screen.getByText("Du tok imot mopeden.")).toHaveFocus());
  });

  it("after its month the card says when it ran out", async () => {
    getGameAnswer.mockResolvedValue({
      kind: "ok",
      data: envelope(withGift(HUB_VIEW, GIFT_MOPED.expired)),
    });
    render(<PhoneStatus messageKey="m17-0" />);
    expect(await screen.findByText("Tilbudet varte ut mai.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Ta imot/ })).toBeNull();
  });

  it("with no gift in the view it says the offer isn't open", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(withGift(HUB_VIEW, null)) });
    render(<PhoneStatus messageKey="m17-0" />);
    expect(await screen.findByText("Tilbudet er ikke åpent nå.")).toBeInTheDocument();
  });
});

describe("/mobil/[id], an invitation's thread (Story 6.2)", () => {
  const KINO = {
    ...APRIL_DONE_VIEW.plan!.activities.find((a) => a.id === "A-005")!,
    id: "A-008",
    title: "Kino",
    meta: "−143 kr · Sosialt +4 · Stress −2",
    description: "En film på kino.",
    invitation: "Invitasjon fra Ida",
  };
  const ROW = {
    ...APRIL_DONE_VIEW.phone!.rows[0],
    key: "m4-0",
    kind: "invitation" as const,
    sender_name: "Ida",
    text: "Det kommer en ny film på kino denne måneden. Blir du med?",
    activity: "A-008",
  };

  /** April with Ida's invitation in the inbox and Kino in the plan's list. */
  function invited(month = 4, activity: Partial<typeof KINO> = {}): PlayerView {
    const plan = APRIL_DONE_VIEW.plan!;
    return {
      ...APRIL_DONE_VIEW,
      phone: {
        ...APRIL_DONE_VIEW.phone!,
        rows: [
          { ...ROW, month, month_name: month === 4 ? "april" : "mars" },
          ...APRIL_DONE_VIEW.phone!.rows,
        ],
      },
      plan: {
        ...plan,
        activities: month === 4 ? [...plan.activities, { ...KINO, ...activity }] : plan.activities,
      },
    };
  }

  it("«Legg i planen» places it on the first free evening; then «Lagt i planen.» takes focus", async () => {
    const user = userEvent.setup();
    const before = invited();
    const plan = before.plan!;
    const after: PlayerView = {
      ...before,
      state_version: before.state_version + 1,
      plan_version: before.plan_version + 1,
      plan: {
        ...plan,
        evenings: plan.evenings.map((e) =>
          e.slot === 1 ? { ...e, activity: "A-008", title: "Kino", meta: KINO.meta } : e,
        ),
        activities: plan.activities.map((a) => (a.id === "A-008" ? { ...a, placed: true } : a)),
      },
    };
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(before) });
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(after, { result: { result_id: null, replayed: false } }),
    });
    render(<PhoneStatus messageKey="m4-0" />);
    expect(await screen.findByRole("heading", { level: 2, name: "Kino" })).toBeInTheDocument();
    expect(screen.getByText("Invitasjon fra Ida")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Legg i planen" }));
    expect(postAction.mock.calls[0][0]).toMatchObject({
      action: {
        type: "place_activity",
        activity: "A-008",
        slot: null,
        plan_version: before.plan_version,
      },
    });
    const line = await screen.findByText("Lagt i planen.");
    expect(screen.queryByRole("button", { name: "Legg i planen" })).toBeNull();
    expect(announce).toHaveBeenCalledWith("Kino er lagt på Kveld 1.");
    await waitFor(() => expect(line).toHaveFocus());
  });

  it("«Nei takk» goes back to the inbox and sends nothing", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(invited()) });
    render(<PhoneStatus messageKey="m4-0" />);
    const no = await screen.findByRole("link", { name: "Nei takk" });
    expect(no).toHaveAttribute("href", "/mobil");
    expect(postAction).not.toHaveBeenCalled();
  });

  it("«Legg i planen» is locked with the plan's reason", async () => {
    const full = "Alle de frie kveldene er fylt opp. Fjern en aktivitet først.";
    getGameAnswer.mockResolvedValue({
      kind: "ok",
      data: envelope(invited(4, { locked_reason: full })),
    });
    render(<PhoneStatus messageKey="m4-0" />);
    const place = await screen.findByRole("button", { name: "Legg i planen", description: full });
    expect(place).toHaveAttribute("aria-disabled", "true");
  });

  it("an invitation that is already placed reads «Lagt i planen.»", async () => {
    getGameAnswer.mockResolvedValue({
      kind: "ok",
      data: envelope(invited(4, { placed: true })),
    });
    render(<PhoneStatus messageKey="m4-0" />);
    expect(await screen.findByText("Lagt i planen.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Legg i planen" })).toBeNull();
  });

  it("after its month the invitation says it was only for that month", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(invited(3)) });
    render(<PhoneStatus messageKey="m4-0" />);
    expect(await screen.findByText("Invitasjonen gjaldt bare i mars.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Legg i planen" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Nei takk" })).toBeNull();
  });

  it("in its own month with the activity not in the list it never says the month is over", async () => {
    // Review of #389: a flag changed since it arrived, so Kino isn't in April's list.
    const view = invited();
    const plan = view.plan!;
    const missing = {
      ...view,
      plan: { ...plan, activities: plan.activities.filter((a) => a.id !== "A-008") },
    };
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(missing) });
    const { unmount } = render(<PhoneStatus messageKey="m4-0" />);
    expect(await screen.findByText("Du kan ikke legge denne i planen nå.")).toBeInTheDocument();
    expect(screen.queryByText(/gjaldt bare/)).toBeNull();
    expect(screen.queryByRole("button", { name: "Legg i planen" })).toBeNull();
    unmount();
    // The plan's own reason, when it has one, says why.
    const turn = "Bli ferdig med månedens valg først.";
    getGameAnswer.mockResolvedValue({
      kind: "ok",
      data: envelope({ ...missing, plan: { ...missing.plan, locked_reason: turn } }),
    });
    render(<PhoneStatus messageKey="m4-0" />);
    expect(await screen.findByText(turn)).toBeInTheDocument();
    expect(screen.queryByText(/gjaldt bare/)).toBeNull();
  });
});
