import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { TRANSPORT_MESSAGE } from "@/features/account/messages";
import type { GameApiResult, GameRequest, PlayerView } from "@/shared/api/client";
import { FIGURES_CHANGED_MESSAGE, OTHER_DEVICE_MESSAGE } from "@/shared/api/messages";
import {
  HUB_VIEW,
  NONE_ENVELOPE,
  NONE_VIEW,
  SETUP_ENVELOPE,
  SETUP_VIEW,
  envelope,
} from "@/shared/test/fixtures/envelopes";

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

  it("after a confirmed goal: focus on «Livet ditt har startet», the title, an announcement", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: NONE_ENVELOPE });
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "Hei, Mak" });

    await user.click(screen.getByRole("radio", { name: /Spare til noe stort/ }));
    await user.click(screen.getByRole("button", { name: /Start som 15-åring/ }));
    expect(screen.getByRole("button", { name: "Lagrer …" })).toHaveFocus();

    await act(async () => answer({ kind: "ok", data: SETUP_ENVELOPE }));
    const heading = await screen.findByRole("heading", {
      level: 1,
      name: "Livet ditt har startet",
    });
    expect(heading).toHaveFocus();
    expect(document.title).toBe("Livet ditt har startet · LifeMode");
    expect(announce).toHaveBeenLastCalledWith("Livet ditt har startet");
    expect(screen.getByText("Spare til noe stort")).toBeInTheDocument();
    expect(screen.getByText("Pengegaven kommer i neste versjon.")).toBeInTheDocument();
  });

  it("goes straight to the setup gate for a started life", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    render(<HjemStatus />);
    expect(
      await screen.findByRole("heading", { level: 1, name: "Livet ditt har startet" }),
    ).toHaveFocus();
    expect(announce).not.toHaveBeenCalled();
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

  it("a 409 naming a life started elsewhere shows the setup gate with the device line", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: NONE_ENVELOPE });
    postAction.mockResolvedValue(gameChanged(SETUP_VIEW));
    render(<HjemStatus />);
    await confirmGoal();

    const heading = await screen.findByRole("heading", {
      level: 1,
      name: "Livet ditt har startet",
    });
    expect(heading).toHaveFocus();
    expect(screen.getByText(OTHER_DEVICE_MESSAGE)).toBeInTheDocument();
    expect(announce).toHaveBeenLastCalledWith(`Livet ditt har startet. ${OTHER_DEVICE_MESSAGE}`);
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
