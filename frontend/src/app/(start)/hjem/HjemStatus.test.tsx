import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { TRANSPORT_MESSAGE } from "@/features/account/messages";
import type { ApiResult, GameView } from "@/shared/api/client";
import { HjemStatus } from "./HjemStatus";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

const getGame = vi.fn<() => Promise<ApiResult<GameView>>>();
vi.mock("@/shared/api/client", () => ({ getGame: () => getGame() }));

const reset = vi.fn();
vi.mock("@/shared/api/reset", () => ({ reset: () => reset() }));

beforeEach(() => {
  replace.mockReset();
  getGame.mockReset();
  reset.mockReset();
});

describe("/hjem in Epic 1", () => {
  it("asks GET /api/game once and says the player is logged in on a 200", async () => {
    getGame.mockResolvedValue({ kind: "ok", data: { status: "none", nickname: "Mak" } });
    render(<HjemStatus />);
    expect(screen.getByText("Laster …")).toBeInTheDocument();
    expect(await screen.findByRole("heading", { level: 1, name: "Hjem" })).toBeInTheDocument();
    expect(screen.getByText("Du er logget inn.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
    expect(getGame).toHaveBeenCalledOnce();
    expect(replace).not.toHaveBeenCalled();
  });

  it("resets the client and goes to the login page with ?utlogget=1 on a 401", async () => {
    getGame.mockResolvedValue({
      kind: "refused",
      status: 401,
      error: { code: "not_logged_in", message: "", state: null },
    });
    render(<HjemStatus />);
    await vi.waitFor(() => expect(replace).toHaveBeenCalledExactlyOnceWith("/logg-inn?utlogget=1"));
    expect(reset).toHaveBeenCalledOnce();
    expect(reset.mock.invocationCallOrder[0]).toBeLessThan(replace.mock.invocationCallOrder[0]);
    expect(screen.queryByText("Du er logget inn.")).toBeNull();
  });

  it.each<[string, ApiResult<GameView>, string]>([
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
    getGame.mockResolvedValue(result);
    render(<HjemStatus />);
    expect(await screen.findByText(message)).toBeInTheDocument();
    expect(screen.queryByText("Du er logget inn.")).toBeNull();
    expect(replace).not.toHaveBeenCalled();
    expect(reset).not.toHaveBeenCalled();
  });
});
