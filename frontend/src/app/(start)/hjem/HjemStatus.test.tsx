import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { TRANSPORT_MESSAGE } from "@/features/account/messages";
import type { GameApiResult, GameRequest, PlayerView } from "@/shared/api/client";
import { FIGURES_CHANGED_MESSAGE, OTHER_DEVICE_MESSAGE } from "@/shared/api/messages";
import {
  AVATAR_ENVELOPE,
  AVATAR_VIEW,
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

function hoodieOf(scene: HTMLElement): string {
  return scene.style.getPropertyValue("--sc-hoodie");
}

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

// The client's two game calls; getGame feeds the real store as the real one does.
const getGameAnswer = vi.fn<() => Promise<GameApiResult>>();
const postAction = vi.fn<(body: GameRequest) => Promise<GameApiResult>>();
vi.mock("@/shared/api/client", async () => {
  const store = await import("@/shared/api/store");
  return {
    getGame: async () => {
      const result = await getGameAnswer();
      if (result.kind === "ok") store.acceptEnvelope(result.data);
      return result;
    },
    postAction: (body: GameRequest) => postAction(body),
  };
});

const announce = vi.fn<(message: string) => void>();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
}));

const { HjemStatus } = await import("./HjemStatus");
const { reset } = await import("@/shared/api/reset");
const { acceptEnvelope, getSnapshot } = await import("@/shared/api/store");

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
  await user.click(screen.getByRole("button", { name: /Start som 15-åring/ }));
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

  it("after a confirmed goal: focus on the avatar heading, the title, an announcement", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: NONE_ENVELOPE });
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "Hei, Mak" });

    await user.click(screen.getByRole("radio", { name: /Spare til noe stort/ }));
    await user.click(screen.getByRole("button", { name: /Start som 15-åring/ }));
    expect(screen.getByRole("button", { name: "Lagrer …" })).toHaveFocus();

    await act(async () => answer({ kind: "ok", data: AVATAR_ENVELOPE }));
    const heading = await screen.findByRole("heading", { level: 1, name: AVATAR_HEADING });
    expect(heading).toHaveFocus();
    expect(document.title).toBe("Utseende · LifeMode");
    expect(announce).toHaveBeenLastCalledWith(AVATAR_HEADING);
    expect(screen.queryByText(/pengegave/i)).toBeNull();
  });

  it("the avatar step: one image named with the nickname, six toggles and «Videre»", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: AVATAR_ENVELOPE });
    render(<HjemStatus />);
    expect(await screen.findByRole("heading", { level: 1, name: AVATAR_HEADING })).toHaveFocus();
    expect(document.title).toBe("Utseende · LifeMode");
    const images = screen.getAllByRole("img");
    expect(images).toHaveLength(1);
    expect(images[0]).toHaveAccessibleName("Speilet: Mak prøver ut et nytt utseende.");
    const group = screen.getByRole("group", { name: "Utseende" });
    const looks = within(group).getAllByRole("button");
    expect(looks.map((look) => look.getAttribute("aria-label"))).toEqual(
      [1, 2, 3, 4, 5, 6].map((n) => `Genser ${n}`),
    );
    // Each swatch paints its own look's hoodie token.
    for (const [index, look] of looks.entries()) {
      const swatch = look.firstElementChild as HTMLElement;
      expect(swatch.style.background).toBe(`var(--sc-look-${index + 1}-hoodie)`);
    }
    // Only the six looks and «Videre» are buttons; nothing is typed.
    expect(screen.getAllByRole("button")).toHaveLength(7);
    expect(screen.getByRole("button", { name: /Videre/ })).toBeInTheDocument();
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
  });

  it("a swatch toggles the selection and recolours the mirror without remounting", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: AVATAR_ENVELOPE });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: AVATAR_HEADING });
    const scene = screen.getByTestId("scene");
    const first = screen.getByRole("button", { name: "Genser 1" });
    const third = screen.getByRole("button", { name: "Genser 3" });
    // The view's look (look-1 while none is picked) starts selected.
    expect(first).toHaveAttribute("aria-pressed", "true");
    expect(third).toHaveAttribute("aria-pressed", "false");
    expect(hoodieOf(scene)).toBe("var(--sc-look-1-hoodie)");

    await user.click(third);
    expect(third).toHaveAttribute("aria-pressed", "true");
    expect(first).toHaveAttribute("aria-pressed", "false");
    expect(screen.getAllByRole("button", { pressed: true })).toEqual([third]);
    expect(third).toHaveFocus();
    // The same nodes: the group and the scene were not remounted.
    expect(screen.getByRole("button", { name: "Genser 3" })).toBe(third);
    expect(screen.getByTestId("scene")).toBe(scene);
    expect(hoodieOf(scene)).toBe("var(--sc-look-3-hoodie)");
    expect(scene.style.getPropertyValue("--sc-hoodie-shade")).toBe("var(--sc-look-3-shade)");
    expect(postAction).not.toHaveBeenCalled();
  });

  it("«Videre»: one request on a double tap, «Lagrer …», then the gift with focus", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: AVATAR_ENVELOPE });
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: AVATAR_HEADING });

    await user.click(screen.getByRole("button", { name: "Genser 3" }));
    const next = screen.getByRole("button", { name: /Videre/ });
    await user.click(next);
    await user.click(next);
    expect(postAction).toHaveBeenCalledOnce();
    expect(postAction.mock.calls[0][0]).toMatchObject({
      playthrough_id: AVATAR_VIEW.playthrough_id,
      month: 1,
      action: { type: "avatar_choice", look: "look-3" },
    });
    expect(next).toHaveTextContent("Lagrer …");
    expect(next).toHaveFocus();
    for (const look of within(screen.getByRole("group", { name: "Utseende" })).getAllByRole(
      "button",
    )) {
      expect(look).toHaveAttribute("aria-disabled", "true");
    }
    // A swatch tapped while saving changes nothing.
    await user.click(screen.getByRole("button", { name: "Genser 5" }));
    expect(screen.getByRole("button", { name: "Genser 3" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );

    await act(async () => answer({ kind: "ok", data: SETUP_ENVELOPE }));
    const heading = await screen.findByRole("heading", { level: 1, name: GIFT_HEADING });
    expect(heading).toHaveFocus();
    expect(document.title).toBe("Pengegave · LifeMode");
    expect(announce).toHaveBeenLastCalledWith(GIFT_HEADING);
    // The gift's mirror wears the picked look.
    expect(hoodieOf(screen.getByTestId("scene"))).toBe("var(--sc-look-3-hoodie)");
  });

  it("the result's mirror wears the picked look", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    postAction.mockResolvedValue({ kind: "ok", data: RESULT_ENVELOPE });
    render(<HjemStatus />);
    await user.click(await screen.findByRole("button", { name: /Spar halvparten/ }));
    await screen.findByRole("heading", { level: 1, name: "Du sparte halvparten." });
    expect(hoodieOf(screen.getByTestId("scene"))).toBe("var(--sc-look-3-hoodie)");
  });

  it("falls back to the hub when the gift step comes without its part", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope({ ...SETUP_VIEW, gift: null }) });
    render(<HjemStatus />);
    await expectHub();
  });

  it("a refusal on 06 whose view has moved to the gift shows 07 with the server's line", async () => {
    // Another device picked the look first: the refusal carries the gift step's view.
    const message = "Du har allerede valgt her.";
    getGameAnswer.mockResolvedValue({ kind: "ok", data: AVATAR_ENVELOPE });
    postAction.mockResolvedValue({
      kind: "refused",
      status: 409,
      error: { code: "already_chosen", message, state: SETUP_VIEW },
    });
    render(<HjemStatus />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Videre/ }));
    const heading = await screen.findByRole("heading", { level: 1, name: GIFT_HEADING });
    expect(heading).toHaveFocus();
    expect(document.title).toBe("Pengegave · LifeMode");
    expect(screen.getByText(message)).toBeInTheDocument();
    expect(announce).toHaveBeenLastCalledWith(`${GIFT_HEADING}. ${message}`);
  });

  it("falls back to the hub when the avatar step comes without its part", async () => {
    getGameAnswer.mockResolvedValue({
      kind: "ok",
      data: envelope({ ...AVATAR_VIEW, avatar: null }),
    });
    render(<HjemStatus />);
    await expectHub();
  });

  it("goes straight to the gift after the look: one image, options as buttons", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    render(<HjemStatus />);
    expect(await screen.findByRole("heading", { level: 1, name: GIFT_HEADING })).toHaveFocus();
    expect(announce).not.toHaveBeenCalled();
    const images = screen.getAllByRole("img");
    expect(images).toHaveLength(1);
    expect(images[0]).toHaveAccessibleName("Speilet: Mak har fått en pengegave.");
    expect(screen.getByText(SETUP_VIEW.gift!.question)).toBeInTheDocument();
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

  it("a choice already made elsewhere lands on the hub with the server's message", async () => {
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
    expect(screen.getByText(message)).toBeInTheDocument();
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

  it("a 409 naming a life started elsewhere shows the avatar step with the device line", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: NONE_ENVELOPE });
    postAction.mockResolvedValue(gameChanged(AVATAR_VIEW));
    render(<HjemStatus />);
    await confirmGoal();

    const heading = await screen.findByRole("heading", { level: 1, name: AVATAR_HEADING });
    expect(heading).toHaveFocus();
    expect(screen.getByText(OTHER_DEVICE_MESSAGE)).toBeInTheDocument();
    expect(announce).toHaveBeenLastCalledWith(`${AVATAR_HEADING}. ${OTHER_DEVICE_MESSAGE}`);
  });

  it("a refusal on the avatar step shows the server's message by «Videre»", async () => {
    const message = "Det valget finnes ikke her. Velg et av alternativene du ser.";
    getGameAnswer.mockResolvedValue({ kind: "ok", data: AVATAR_ENVELOPE });
    postAction.mockResolvedValue({
      kind: "refused",
      status: 422,
      error: { code: "invalid_option", message, state: AVATAR_VIEW },
    });
    render(<HjemStatus />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Videre/ }));
    expect(await screen.findByText(message)).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: AVATAR_HEADING })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Videre/ })).toBeInTheDocument();
    expect(announce).toHaveBeenLastCalledWith(message);
  });

  it("a transport failure on the avatar step shows the network line and stays on 06", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: AVATAR_ENVELOPE });
    postAction.mockResolvedValue({ kind: "transport" });
    render(<HjemStatus />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Videre/ }));
    expect(await screen.findByText(TRANSPORT_MESSAGE)).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: AVATAR_HEADING })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Videre/ })).not.toHaveAttribute("aria-disabled");
  });

  it("a 401 on the avatar choice resets the client and goes to the login page", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: AVATAR_ENVELOPE });
    postAction.mockResolvedValue({
      kind: "refused",
      status: 401,
      error: { code: "not_logged_in", message: "" },
    });
    render(<HjemStatus />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Videre/ }));
    await vi.waitFor(() => expect(replace).toHaveBeenCalledWith("/logg-inn?utlogget=1"));
    expect(getSnapshot().envelope).toBeNull();
  });

  it("resets the client and goes to the login page with ?utlogget=1 on a 401", async () => {
    // A store left over from earlier in the page session; it must be gone before routing.
    acceptEnvelope(SETUP_ENVELOPE);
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

  it.each<[string, GameApiResult, string]>([
    ["the transport message on a transport failure", { kind: "transport" }, TRANSPORT_MESSAGE],
    [
      "the server's message on a refusal other than 401",
      {
        kind: "refused",
        status: 404,
        error: { code: "not_found", message: "Fant ikke siden.", state: null },
      },
      "Fant ikke siden.",
    ],
  ])("shows %s and stays", async (_, result, message) => {
    getGameAnswer.mockResolvedValue(result);
    render(<HjemStatus />);
    expect(await screen.findByText(message)).toBeInTheDocument();
    expect(replace).not.toHaveBeenCalled();
  });
});
