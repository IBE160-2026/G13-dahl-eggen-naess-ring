import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ApiResult, GameApiResult } from "@/shared/api/client";
import { NONE_ENVELOPE } from "@/shared/test/fixtures/envelopes";
import { MenuActions } from "./MenuActions";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

const getGame = vi.fn<() => Promise<GameApiResult>>();
const logOut = vi.fn<() => Promise<ApiResult<undefined>>>();
const logOutEverywhere = vi.fn<() => Promise<ApiResult<undefined>>>();
vi.mock("@/shared/api/client", () => ({
  getGame: () => getGame(),
  logOut: () => logOut(),
  logOutEverywhere: () => logOutEverywhere(),
}));

const reset = vi.fn();
vi.mock("@/shared/api/reset", () => ({ reset: () => reset() }));

const OK_GAME: GameApiResult = { kind: "ok", data: NONE_ENVELOPE };
const NOT_LOGGED_IN = {
  kind: "refused",
  status: 401,
  error: { code: "not_logged_in", message: "Du er ikke logget inn.", state: null },
} as const;
const TRANSPORT = "Fikk ikke kontakt med LifeMode. Sjekk nettet og prøv igjen.";

beforeEach(() => {
  for (const mock of [replace, getGame, logOut, logOutEverywhere, reset]) mock.mockReset();
  getGame.mockResolvedValue(OK_GAME);
});

async function renderMenu() {
  render(<MenuActions />);
  await act(async () => {});
}

async function confirmEverywhere(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByRole("button", { name: "Logg ut på alle enheter" }));
  const sheet = screen.getByRole("dialog", { name: "Logge ut på alle enheter?" });
  await user.click(within(sheet).getByRole("button", { name: "Logg ut overalt" }));
}

describe("/meny: the page", () => {
  it("shows the back link, the heading, the information row and both logouts", async () => {
    await renderMenu();
    expect(screen.getByRole("link", { name: "Tilbake" })).toHaveAttribute("href", "/hjem");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Meny");
    expect(screen.getByRole("link", { name: "Dette lagrer vi" })).toHaveAttribute(
      "href",
      "/personvern",
    );
    const lists = screen.getAllByRole("list");
    expect(lists).toHaveLength(2);
    expect(
      within(lists[1])
        .getAllByRole("button")
        .map((b) => b.textContent),
    ).toEqual(["Logg ut", "Logg ut på alle enheter"]);
    expect(screen.getByRole("button", { name: "Logg ut på alle enheter" })).toHaveAttribute(
      "aria-haspopup",
      "dialog",
    );
    expect(getGame).toHaveBeenCalledOnce();
    expect(replace).not.toHaveBeenCalled();
  });

  it("checks the session on load, and a 401 resets and goes to the login page", async () => {
    getGame.mockResolvedValue(NOT_LOGGED_IN);
    await renderMenu();
    expect(reset).toHaveBeenCalledOnce();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/logg-inn?utlogget=1");
  });
});

describe("/meny: «Logg ut»", () => {
  it("logs this device out, resets, and goes to the first screen", async () => {
    const user = userEvent.setup();
    logOut.mockResolvedValue({ kind: "ok", data: undefined });
    await renderMenu();
    await user.click(screen.getByRole("button", { name: "Logg ut" }));
    expect(logOut).toHaveBeenCalledOnce();
    expect(logOutEverywhere).not.toHaveBeenCalled();
    expect(reset).toHaveBeenCalledOnce();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/");
    expect(reset.mock.invocationCallOrder[0]).toBeLessThan(replace.mock.invocationCallOrder[0]);
  });

  it("counts a 401 as done", async () => {
    const user = userEvent.setup();
    logOut.mockResolvedValue(NOT_LOGGED_IN);
    await renderMenu();
    await user.click(screen.getByRole("button", { name: "Logg ut" }));
    expect(reset).toHaveBeenCalledOnce();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/");
  });

  it("is single-flight: both logouts are locked while one is pending", async () => {
    const user = userEvent.setup();
    let resolve: (value: ApiResult<undefined>) => void = () => {};
    logOut.mockReturnValue(new Promise((r) => (resolve = r)));
    await renderMenu();
    const here = screen.getByRole("button", { name: "Logg ut" });
    const everywhere = screen.getByRole("button", { name: "Logg ut på alle enheter" });
    await user.click(here);
    expect(here).toHaveAttribute("aria-disabled", "true");
    expect(everywhere).toHaveAttribute("aria-disabled", "true");
    await user.click(here);
    await user.click(everywhere);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(logOut).toHaveBeenCalledOnce();
    await act(async () => resolve({ kind: "ok", data: undefined }));
    expect(replace).toHaveBeenCalledExactlyOnceWith("/");
  });
});

describe("/meny: «Logg ut på alle enheter»", () => {
  it("asks first, and «Avbryt» sends nothing", async () => {
    const user = userEvent.setup();
    await renderMenu();
    await user.click(screen.getByRole("button", { name: "Logg ut på alle enheter" }));
    const sheet = screen.getByRole("dialog", { name: "Logge ut på alle enheter?" });
    expect(within(sheet).getByText("Du må logge inn igjen overalt, også her.")).toBeVisible();
    await user.click(within(sheet).getByRole("button", { name: "Avbryt" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(logOutEverywhere).not.toHaveBeenCalled();
  });

  it("logs every device out, resets, and goes to the login page", async () => {
    const user = userEvent.setup();
    logOutEverywhere.mockResolvedValue({ kind: "ok", data: undefined });
    await renderMenu();
    await confirmEverywhere(user);
    expect(logOutEverywhere).toHaveBeenCalledOnce();
    expect(logOut).not.toHaveBeenCalled();
    expect(reset).toHaveBeenCalledOnce();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/logg-inn?utlogget=1");
  });
});

describe("/meny: a lost logout", () => {
  it("asks GET /api/game once, and a 401 means it was done", async () => {
    const user = userEvent.setup();
    logOutEverywhere.mockResolvedValue({ kind: "transport" });
    await renderMenu();
    getGame.mockResolvedValue(NOT_LOGGED_IN);
    await confirmEverywhere(user);
    expect(getGame).toHaveBeenCalledTimes(2); // the load check, then the one after the loss
    expect(logOutEverywhere).toHaveBeenCalledOnce();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/logg-inn?utlogget=1");
  });

  it("otherwise stays with the message and «Prøv igjen», which sends the same logout", async () => {
    const user = userEvent.setup();
    logOut.mockResolvedValueOnce({ kind: "transport" });
    await renderMenu();
    await user.click(screen.getByRole("button", { name: "Logg ut" }));

    expect(screen.getByText(TRANSPORT)).toBeInTheDocument();
    expect(replace).not.toHaveBeenCalled();
    expect(reset).not.toHaveBeenCalled();
    expect(logOut).toHaveBeenCalledOnce();

    logOut.mockResolvedValueOnce({ kind: "ok", data: undefined });
    await user.click(screen.getByRole("button", { name: "Prøv igjen" }));
    expect(logOut).toHaveBeenCalledTimes(2);
    expect(logOutEverywhere).not.toHaveBeenCalled();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/");
  });

  it("«Prøv igjen» after a lost logout everywhere sends logout everywhere again", async () => {
    const user = userEvent.setup();
    logOutEverywhere.mockResolvedValueOnce({ kind: "transport" });
    await renderMenu();
    await confirmEverywhere(user);
    expect(screen.getByText(TRANSPORT)).toBeInTheDocument();

    logOutEverywhere.mockResolvedValueOnce({ kind: "ok", data: undefined });
    await user.click(screen.getByRole("button", { name: "Prøv igjen" }));
    expect(logOutEverywhere).toHaveBeenCalledTimes(2);
    expect(replace).toHaveBeenCalledExactlyOnceWith("/logg-inn?utlogget=1");
  });
});
