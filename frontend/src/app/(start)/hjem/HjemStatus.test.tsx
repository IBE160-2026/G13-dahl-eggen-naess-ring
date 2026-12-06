import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { GameApiResult, GameRequest, PlayerView } from "@/shared/api/client";
import {
  FIGURES_CHANGED_MESSAGE,
  OFFLINE_MESSAGE,
  OTHER_DEVICE_MESSAGE,
  STILL_TRYING_MESSAGE,
} from "@/shared/api/messages";
import {
  AVATAR_ENVELOPE,
  AVATAR_VIEW,
  EVENT_DONE_VIEW,
  EVENT_ENVELOPE,
  EVENT_RESULT_ENVELOPE,
  EVENT_TITLE,
  EVENT_VIEW,
  HUB_VIEW,
  NONE_ENVELOPE,
  NONE_VIEW,
  RESULT_ENVELOPE,
  SETUP_ENVELOPE,
  SETUP_VIEW,
  envelope,
} from "@/shared/test/fixtures/envelopes";

const GIFT_HEADING = "Du har fått 18\u00a0000\u00a0kr";
const AVATAR_HEADING = "Hvordan ser du ut?";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

// The client's game calls, numbered as the real ones are; getGame waits for an action and
// feeds the real store as the real one does.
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
      // As the real one: a GET waits while an action is out.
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

const { HjemStatus } = await import("./HjemStatus");
const { reset } = await import("@/shared/api/reset");
const { acceptEnvelope, getSnapshot, nextSeq } = await import("@/shared/api/store");

function gameChanged(state: PlayerView): GameApiResult {
  return {
    kind: "refused",
    status: 409,
    error: { code: "game_changed", message: "", state },
  };
}

async function confirmGoal(): Promise<void> {
  const user = userEvent.setup();
  await screen.findByRole("heading", { level: 1, name: "Hei, Mak" });
  await user.click(screen.getByRole("radio", { name: /Spare til noe stort/ }));
  await user.click(screen.getByRole("button", { name: /Velg utseende/ }));
}

beforeEach(() => {
  document.title = "";
});

afterEach(() => {
  reset();
  replace.mockReset();
  getGameAnswer.mockReset();
  postAction.mockReset();
  announce.mockReset();
});

async function expectHub(): Promise<void> {
  const heading = await screen.findByRole("heading", { level: 1, name: "Hjem" });
  expect(heading).toHaveFocus();
  expect(document.title).toBe("Hjem · LifeMode");
  expect(screen.getByText("Du er logget inn.")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
}

describe("/hjem, the game root", () => {
  it("keeps Epic 1's hub body until Story 2.6: «Hjem» with focus and title, and Meny", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(HUB_VIEW) });
    render(<HjemStatus />);
    await expectHub();
  });

  it("falls back to the hub when a start view comes without the start texts", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope({ ...NONE_VIEW, start: null }) });
    render(<HjemStatus />);
    await expectHub();
    expect(screen.queryByRole("group", { name: "Livsmål" })).not.toBeInTheDocument();
  });

  it("shows «Laster …», then the life-goal gate with title and focus, unannounced", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: NONE_ENVELOPE });
    render(<HjemStatus />);
    expect(screen.getByText("Laster …")).toBeInTheDocument();
    const heading = await screen.findByRole("heading", { level: 1, name: "Hei, Mak" });
    expect(heading).toHaveFocus();
    expect(document.title).toBe("Livsmål · LifeMode");
    expect(announce).not.toHaveBeenCalled();
    expect(getGameAnswer).toHaveBeenCalledOnce();
  });

  it("after a confirmed goal: focus on the look heading, the title, an announcement", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: NONE_ENVELOPE });
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "Hei, Mak" });

    await user.click(screen.getByRole("radio", { name: /Spare til noe stort/ }));
    await user.click(screen.getByRole("button", { name: /Velg utseende/ }));
    expect(screen.getByRole("button", { name: "Lagrer …" })).toHaveFocus();

    await act(async () => answer({ kind: "ok", data: AVATAR_ENVELOPE }));
    const heading = await screen.findByRole("heading", { level: 1, name: AVATAR_HEADING });
    expect(heading).toHaveFocus();
    expect(document.title).toBe("Utseende · LifeMode");
    expect(announce).toHaveBeenLastCalledWith(AVATAR_HEADING);
    expect(screen.getByRole("group", { name: "Utseende" })).toBeInTheDocument();
  });

  it("resumes on the look step with no recap, the goal not asked, «Blå genser» checked", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(AVATAR_VIEW) });
    render(<HjemStatus />);
    expect(await screen.findByRole("heading", { level: 1, name: AVATAR_HEADING })).toHaveFocus();
    expect(document.title).toBe("Utseende · LifeMode");
    expect(announce).not.toHaveBeenCalled();
    expect(screen.queryByRole("group", { name: "Livsmål" })).toBeNull();
    expect(screen.getByRole("radio", { name: "Blå genser" })).toBeChecked();
    expect(screen.queryByTestId("timeline")).toBeNull();
    expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
  });

  it("after a confirmed look: focus on the gift heading, the title, one announcement", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: AVATAR_ENVELOPE });
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: AVATAR_HEADING });

    await user.click(screen.getByRole("radio", { name: "Lilla genser" }));
    await user.click(screen.getByRole("button", { name: /Start som 15-åring/ }));
    expect(postAction.mock.calls[0][0]).toMatchObject({
      month: 1,
      action: { type: "avatar_choice", look: "look-4" },
    });
    expect(screen.getByRole("button", { name: "Lagrer …" })).toHaveFocus();

    await act(async () => answer({ kind: "ok", data: SETUP_ENVELOPE }));
    const heading = await screen.findByRole("heading", { level: 1, name: GIFT_HEADING });
    expect(heading).toHaveFocus();
    expect(document.title).toBe("Pengegave · LifeMode");
    expect(announce).toHaveBeenLastCalledWith(GIFT_HEADING);
    expect(announce.mock.calls.filter(([m]) => m === GIFT_HEADING)).toHaveLength(1);
    expect(screen.getByText("Hva gjør du med pengegaven?")).toBeInTheDocument();
    // The gift's mirror wears the stored look.
    expect(screen.getByTestId("scene").style.getPropertyValue("--sc-hoodie")).toBe(
      "var(--sc-look-4-hoodie)",
    );
  });

  it.each([
    ["the look step without the looks", { ...AVATAR_VIEW, avatar: null }],
    ["the gift step without the gift", { ...SETUP_VIEW, gift: null }],
  ])("falls back to the hub for %s", async (_, view) => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(view) });
    render(<HjemStatus />);
    await expectHub();
    expect(screen.queryByRole("group", { name: "Utseende" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: GIFT_HEADING })).not.toBeInTheDocument();
  });

  it("goes straight to the gift for a started life: one image, options as buttons", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    render(<HjemStatus />);
    expect(await screen.findByRole("heading", { level: 1, name: GIFT_HEADING })).toHaveFocus();
    expect(announce).not.toHaveBeenCalled();
    const images = screen.getAllByRole("img");
    expect(images).toHaveLength(1);
    expect(images[0]).toHaveAccessibleName("Speilet: Mak har fått en pengegave.");
    expect(screen.getAllByRole("button")).toHaveLength(4);
    expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
    expect(
      screen.getByRole("button", { name: /Sett alt på sparekontoen.*18\u00a0000\u00a0kr spart/ }),
    ).toBeInTheDocument();
    // The timeline is inert: nothing in it is focusable, and «Meny» is the only link.
    expect(screen.getByTestId("timeline")).toHaveAttribute("inert");
    expect(screen.getAllByRole("link")).toHaveLength(1);
  });

  it("a choice: one request on a double tap, «Lagrer …», then the result with focus", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: GIFT_HEADING });

    const half = screen.getByRole("button", { name: /Spar halvparten/ });
    await user.click(half);
    await user.click(half);
    expect(postAction).toHaveBeenCalledOnce();
    expect(postAction.mock.calls[0][0]).toMatchObject({
      month: 1,
      action: { type: "gift_choice", option: 1 },
    });
    expect(half).toHaveTextContent("Lagrer …");
    expect(half).toHaveFocus();
    for (const button of screen.getAllByRole("button")) {
      expect(button).toHaveAttribute("aria-disabled", "true");
    }
    // Only the chosen option reads «Lagrer …»; the others keep their amount.
    expect(screen.getByRole("button", { name: /Sett alt på sparekontoen/ })).toHaveTextContent(
      /18.000.kr spart/,
    );
    expect(screen.getAllByText("Lagrer …")).toHaveLength(1);

    // No render shows the hub between the choice and the result: no node holding the
    // hub's line is ever added, also not one that the next render removes again.
    const hubSeen = vi.fn();
    const look = (records: MutationRecord[]) => {
      for (const record of records) {
        for (const node of record.addedNodes) {
          if (node.textContent?.includes("Du er logget inn.")) hubSeen();
        }
      }
    };
    const observer = new MutationObserver(look);
    observer.observe(document.body, { childList: true, subtree: true });
    await act(async () => answer({ kind: "ok", data: RESULT_ENVELOPE }));
    look(observer.takeRecords());
    observer.disconnect();
    const heading = await screen.findByRole("heading", { level: 1, name: "Du sparte halvparten." });
    expect(heading).toHaveFocus();
    expect(document.title).toBe("Du sparte halvparten. · LifeMode");
    expect(announce).toHaveBeenLastCalledWith("Du sparte halvparten.");
    expect(announce.mock.calls.filter(([m]) => m === "Du sparte halvparten.")).toHaveLength(1);
    expect(hubSeen).not.toHaveBeenCalled();
    expect(screen.queryByText("Du er logget inn.")).toBeNull();
    const changes = screen.getByRole("list", { name: "Hva endret seg" });
    expect(changes.querySelectorAll("li")).toHaveLength(3);
    // The result's mirror wears the view's look.
    expect(screen.getByTestId("scene").style.getPropertyValue("--sc-hoodie")).toBe(
      "var(--sc-look-4-hoodie)",
    );

    await user.click(screen.getByRole("button", { name: "Fortsett" }));
    await expectHub();
    expect(announce).toHaveBeenLastCalledWith("Hjem");
  });

  it("a refusal on the gift shows the server's message under the options", async () => {
    const message = "Det valget finnes ikke her. Velg et av alternativene du ser.";
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    postAction.mockResolvedValue({
      kind: "refused",
      status: 422,
      error: { code: "invalid_option", message, state: SETUP_VIEW },
    });
    render(<HjemStatus />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Spar halvparten/ }));
    expect(await screen.findByText(message)).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: GIFT_HEADING })).toBeInTheDocument();
    expect(announce).toHaveBeenLastCalledWith(message);
  });

  it("a choice already made elsewhere lands on the hub with the other-device line", async () => {
    const message = "Du har allerede valgt her.";
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    postAction.mockResolvedValue({
      kind: "refused",
      status: 409,
      error: { code: "already_chosen", message, state: HUB_VIEW },
    });
    render(<HjemStatus />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Spar halvparten/ }));
    expect(await screen.findByRole("heading", { level: 1, name: "Hjem" })).toHaveFocus();
    expect(screen.getByText(OTHER_DEVICE_MESSAGE)).toBeInTheDocument();
    expect(screen.queryByText(message)).toBeNull();
  });

  it("a 401 on the gift choice resets the client and goes to the login page", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    postAction.mockResolvedValue({
      kind: "refused",
      status: 401,
      error: { code: "not_logged_in", message: "" },
    });
    render(<HjemStatus />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Spar halvparten/ }));
    await vi.waitFor(() => expect(replace).toHaveBeenCalledWith("/logg-inn?utlogget=1"));
    expect(getSnapshot().envelope).toBeNull();
  });

  it("opens the month's event: focus on «Hva gjør du?», the event's title, unannounced", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: EVENT_ENVELOPE });
    render(<HjemStatus />);
    expect(await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" })).toHaveFocus();
    expect(document.title).toBe(`${EVENT_TITLE} · LifeMode`);
    expect(announce).not.toHaveBeenCalled();
    expect(screen.getByTestId("scene")).toHaveAttribute("data-dim", "true");
    expect(
      screen.getByRole("button", { name: /Reparere skjermen nå/ }),
    ).toHaveAccessibleDescription("Mangler 2 500 kr");
    expect(screen.getAllByRole("link")).toHaveLength(1);
  });

  it("closes the gift's result first, then shows the event with focus and one announcement", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    // The gift's answer names its result; the month's event is already stored with it.
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(EVENT_VIEW, { result: { result_id: "1-1", replayed: false } }),
    });
    render(<HjemStatus />);
    await user.click(await screen.findByRole("button", { name: /Spar halvparten/ }));
    expect(
      await screen.findByRole("heading", { level: 1, name: "Du sparte halvparten." }),
    ).toHaveFocus();
    await user.click(screen.getByRole("button", { name: "Fortsett" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" })).toHaveFocus();
    expect(document.title).toBe(`${EVENT_TITLE} · LifeMode`);
    expect(announce).toHaveBeenLastCalledWith("Hva gjør du?");
    expect(announce.mock.calls.filter(([m]) => m === "Hva gjør du?")).toHaveLength(1);
  });

  it("an event choice: one request on a double tap, «Lagrer …», then its result, then the hub", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: EVENT_ENVELOPE });
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" });

    const live = screen.getByRole("button", { name: /Leve med sprekkene/ });
    await user.click(live);
    await user.click(live);
    expect(postAction).toHaveBeenCalledOnce();
    expect(postAction.mock.calls[0][0]).toMatchObject({
      month: 1,
      action: { type: "event_choice", option: 1 },
    });
    expect(live).toHaveTextContent("Lagrer …");
    expect(live).toHaveFocus();
    for (const button of screen.getAllByRole("button")) {
      expect(button).toHaveAttribute("aria-disabled", "true");
    }
    expect(screen.getAllByText("Lagrer …")).toHaveLength(1);

    await act(async () => answer({ kind: "ok", data: EVENT_RESULT_ENVELOPE }));
    const heading = await screen.findByRole("heading", {
      level: 1,
      name: "Du lever med sprekkene.",
    });
    expect(heading).toHaveFocus();
    expect(document.title).toBe("Du lever med sprekkene. · LifeMode");
    expect(announce).toHaveBeenLastCalledWith("Du lever med sprekkene.");
    await user.click(screen.getByRole("button", { name: "Fortsett" }));
    await expectHub();
  });

  it("a refusal on the event shows the server's message under the options", async () => {
    const message = "Det valget finnes ikke her. Velg et av alternativene du ser.";
    getGameAnswer.mockResolvedValue({ kind: "ok", data: EVENT_ENVELOPE });
    postAction.mockResolvedValue({
      kind: "refused",
      status: 422,
      error: { code: "invalid_option", message, state: EVENT_VIEW },
    });
    render(<HjemStatus />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Leve med sprekkene/ }));
    expect(await screen.findByText(message)).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: "Hva gjør du?" })).toBeInTheDocument();
    expect(announce).toHaveBeenLastCalledWith(message);
  });

  it("a reload after the event choice shows the hub, no result gate", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(EVENT_DONE_VIEW) });
    render(<HjemStatus />);
    await expectHub();
  });

  it("a reload after the choice shows no result gate", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(HUB_VIEW) });
    render(<HjemStatus />);
    await expectHub();
  });

  it("a 409 for newer figures keeps the start gate and shows the figures line", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: NONE_ENVELOPE });
    const newer = { ...NONE_VIEW, start: { ...NONE_VIEW.start!, library_version: "v2" } };
    postAction.mockResolvedValue(gameChanged(newer));
    render(<HjemStatus />);
    await confirmGoal();

    expect(await screen.findByText(FIGURES_CHANGED_MESSAGE)).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: "Hei, Mak" })).toBeInTheDocument();
    expect(getSnapshot().envelope?.state.start?.library_version).toBe("v2");
    expect(announce).toHaveBeenLastCalledWith(FIGURES_CHANGED_MESSAGE);
  });

  it("a 409 naming a life started elsewhere shows the look step with the device line", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: NONE_ENVELOPE });
    postAction.mockResolvedValue(gameChanged(AVATAR_VIEW));
    render(<HjemStatus />);
    await confirmGoal();

    const heading = await screen.findByRole("heading", { level: 1, name: AVATAR_HEADING });
    expect(heading).toHaveFocus();
    expect(screen.getByText(OTHER_DEVICE_MESSAGE)).toBeInTheDocument();
    expect(announce).toHaveBeenLastCalledWith(`${AVATAR_HEADING}. ${OTHER_DEVICE_MESSAGE}`);
  });

  it("a gift sent before the look shows the look step with the other-device line", async () => {
    // Another tab still showed the gift while this game is on the look step. The server's
    // view is the current one, so its state_version is the newer.
    const message = "Det steget er ikke åpent ennå.";
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    postAction.mockResolvedValue({
      kind: "refused",
      status: 409,
      error: { code: "wrong_step", message, state: { ...AVATAR_VIEW, state_version: 4 } },
    });
    render(<HjemStatus />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Spar halvparten/ }));
    expect(await screen.findByRole("heading", { level: 1, name: AVATAR_HEADING })).toHaveFocus();
    expect(screen.getByText(OTHER_DEVICE_MESSAGE)).toBeInTheDocument();
    expect(screen.queryByText(message)).toBeNull();
  });

  it("resets the client and goes to the login page with ?utlogget=1 on a 401", async () => {
    // A store left over from earlier in the page session; it must be gone before routing.
    acceptEnvelope(SETUP_ENVELOPE, nextSeq());
    let envelopeAtRoute: unknown = "not routed";
    replace.mockImplementation(() => (envelopeAtRoute = getSnapshot().envelope));
    getGameAnswer.mockResolvedValue({
      kind: "refused",
      status: 401,
      error: { code: "not_logged_in", message: "", state: null },
    });
    render(<HjemStatus />);
    await vi.waitFor(() => expect(replace).toHaveBeenCalledExactlyOnceWith("/logg-inn?utlogget=1"));
    expect(envelopeAtRoute).toBeNull();
    expect(getSnapshot().envelope).toBeNull();
    expect(screen.queryByRole("heading", { level: 1 })).toBeNull();
  });

  it("shows the server's message on a refusal other than 401, and stays", async () => {
    getGameAnswer.mockResolvedValue({
      kind: "refused",
      status: 404,
      error: { code: "not_found", message: "Fant ikke siden.", state: null },
    });
    render(<HjemStatus />);
    expect(await screen.findByText("Fant ikke siden.")).toBeInTheDocument();
    expect(replace).not.toHaveBeenCalled();
  });
});

describe("/hjem on a bad connection (Story 2.8)", () => {
  it("a failed load shows the offline bar with «Prøv igjen» in place of «Laster …»", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValueOnce({ kind: "transport" });
    getGameAnswer.mockResolvedValueOnce({ kind: "ok", data: NONE_ENVELOPE });
    render(<HjemStatus />);
    expect(await screen.findByText(OFFLINE_MESSAGE)).toBeInTheDocument();
    expect(screen.queryByText("Laster …")).toBeNull();
    expect(announce).toHaveBeenCalledWith(OFFLINE_MESSAGE);
    await user.click(screen.getByRole("button", { name: "Prøv igjen" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Hei, Mak" })).toBeInTheDocument();
    expect(screen.queryByText(OFFLINE_MESSAGE)).toBeNull();
    expect(replace).not.toHaveBeenCalled();
  });

  it("offline: the bar above the gate, every option locked and described by it", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: GIFT_HEADING });
    let online = true;
    const onLine = vi.spyOn(navigator, "onLine", "get").mockImplementation(() => online);
    try {
      online = false;
      act(() => {
        window.dispatchEvent(new Event("offline"));
      });
      const bar = screen.getByTestId("offline-bar");
      // Above the gate: the bar comes before the gate's heading.
      expect(
        bar.compareDocumentPosition(screen.getByRole("heading", { level: 1 })) &
          Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
      const options = screen.getAllByRole("button", { name: /kr/ });
      expect(options).toHaveLength(4);
      for (const option of options) {
        expect(option).toHaveAttribute("aria-disabled", "true");
        expect(option).toHaveAccessibleDescription(OFFLINE_MESSAGE);
      }
      await user.click(options[1]);
      expect(postAction).not.toHaveBeenCalled();
      // The screen stays readable.
      expect(screen.getByText("Hva gjør du med pengegaven?")).toBeVisible();

      online = true;
      act(() => {
        window.dispatchEvent(new Event("online"));
      });
      expect(screen.queryByTestId("offline-bar")).toBeNull();
      expect(options[1]).not.toHaveAttribute("aria-disabled");
    } finally {
      onLine.mockRestore();
    }
  });

  it("a slow save reads «Prøver fortsatt …» with «Prøv igjen» in the chrome line", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
      postAction.mockReturnValueOnce(new Promise(() => {}));
      postAction.mockResolvedValueOnce({ kind: "ok", data: RESULT_ENVELOPE });
      render(<HjemStatus />);
      const half = await screen.findByRole("button", { name: /Spar halvparten/ });
      await user.click(half);
      expect(half).toHaveTextContent("Lagrer …");
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5000);
      });
      expect(half).toHaveTextContent(STILL_TRYING_MESSAGE);
      expect(announce).toHaveBeenCalledWith(STILL_TRYING_MESSAGE);
      await user.click(screen.getByRole("button", { name: "Prøv igjen" }));
      expect(
        await screen.findByRole("heading", { level: 1, name: "Du sparte halvparten." }),
      ).toHaveFocus();
      expect(postAction).toHaveBeenCalledTimes(2);
      expect(postAction.mock.calls[1][0]).toEqual(postAction.mock.calls[0][0]);
    } finally {
      vi.useRealTimers();
    }
  });

  it("a screen that remounts mid-save shows «Lagrer …» on the chosen option", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    const first = render(<HjemStatus />);
    await user.click(await screen.findByRole("button", { name: /Spar halvparten/ }));
    first.unmount();

    // Back from «Meny»: a new page instance, while the choice is still out.
    render(<HjemStatus />);
    const half = await screen.findByRole("button", { name: /Spar halvparten/ });
    expect(half).toHaveTextContent("Lagrer …");
    expect(screen.getAllByText("Lagrer …")).toHaveLength(1);
    for (const button of screen.getAllByRole("button")) {
      expect(button).toHaveAttribute("aria-disabled", "true");
    }
    await act(async () => answer({ kind: "ok", data: RESULT_ENVELOPE }));
    expect(
      await screen.findByRole("heading", { level: 1, name: "Du sparte halvparten." }),
    ).toBeInTheDocument();
    expect(postAction).toHaveBeenCalledOnce();
  });
});
