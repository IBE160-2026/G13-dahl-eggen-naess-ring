import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ApiResult, GameView } from "@/shared/api/client";
import { MenuActions } from "./MenuActions";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

const getGame = vi.fn<() => Promise<ApiResult<GameView>>>();
const logOut = vi.fn<() => Promise<ApiResult<undefined>>>();
const logOutEverywhere = vi.fn<() => Promise<ApiResult<undefined>>>();
const changeNickname = vi.fn<(body: { nickname: string }) => Promise<ApiResult<undefined>>>();
vi.mock("@/shared/api/client", () => ({
  getGame: () => getGame(),
  logOut: () => logOut(),
  logOutEverywhere: () => logOutEverywhere(),
  changeNickname: (body: { nickname: string }) => changeNickname(body),
}));

const reset = vi.fn();
vi.mock("@/shared/api/reset", () => ({ reset: () => reset() }));

const announce = vi.fn();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
}));

function game(nickname: string): ApiResult<GameView> {
  return { kind: "ok", data: { status: "none", nickname } };
}

const OK_GAME = game("Mak");
const NOT_LOGGED_IN = {
  kind: "refused",
  status: 401,
  error: { code: "not_logged_in", message: "Du er ikke logget inn.", state: null },
} as const;
const TRANSPORT = "Fikk ikke kontakt med LifeMode. Sjekk nettet og prøv igjen.";

beforeEach(() => {
  for (const mock of [
    replace,
    getGame,
    logOut,
    logOutEverywhere,
    changeNickname,
    reset,
    announce,
  ]) {
    mock.mockReset();
  }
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
  it("shows the back link, the heading, the nickname and information rows and both logouts", async () => {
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
      within(lists[0])
        .getAllByRole("listitem")
        .map((item) => item.textContent),
    ).toEqual(["Kallenavn Mak", "Dette lagrer vi"]);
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
    const nickname = screen.getByRole("button", { name: "Kallenavn Mak" });
    expect(nickname).toHaveAttribute("aria-disabled", "true");
    await user.click(here);
    await user.click(everywhere);
    await user.click(nickname);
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

// --- «Kallenavn» (Story 1.6) ---------------------------------------------------------------

const CHANGED = "Kallenavnet er endret.";

function nicknameRow() {
  return screen.getByRole("button", { name: /^Kallenavn/ });
}

async function openNickname(user: ReturnType<typeof userEvent.setup>) {
  await user.click(nicknameRow());
  return screen.getByRole("dialog", { name: "Kallenavn" });
}

async function save(user: ReturnType<typeof userEvent.setup>, sheet: HTMLElement, typed: string) {
  const field = within(sheet).getByLabelText("Hva skal vi kalle deg?");
  await user.clear(field);
  await user.type(field, typed);
  await user.click(within(sheet).getByRole("button", { name: "Lagre" }));
}

function refused(status: number, code: string, fields?: { field: string; code: string }[]) {
  return {
    kind: "refused",
    status,
    error: { code, message: "Melding fra serveren.", state: null, fields },
  } as ApiResult<undefined>;
}

describe("/meny: the «Kallenavn» row", () => {
  it("shows the nickname from the load-time GET /api/game and opens a sheet", async () => {
    await renderMenu();
    const row = nicknameRow();
    expect(row).toHaveAccessibleName("Kallenavn Mak");
    expect(row).toHaveAttribute("aria-haspopup", "dialog");
    expect(row).not.toHaveAttribute("aria-disabled");
    expect(row.querySelector('[data-icon="user"]')).not.toBeNull();
    expect(getGame).toHaveBeenCalledOnce();
  });

  it("has no value and can't be opened until GET /api/game answers", async () => {
    const user = userEvent.setup();
    let answer: (value: ApiResult<GameView>) => void = () => {};
    getGame.mockReturnValue(new Promise((resolve) => (answer = resolve)));
    render(<MenuActions />);
    const row = nicknameRow();
    expect(row).toHaveAccessibleName("Kallenavn");
    expect(row).toHaveAttribute("aria-disabled", "true");
    await user.click(row);
    expect(screen.queryByRole("dialog")).toBeNull();

    await act(async () => answer(OK_GAME));
    expect(row).toHaveAccessibleName("Kallenavn Mak");
    expect(row).not.toHaveAttribute("aria-disabled");
  });
});

describe("/meny: the «Kallenavn» sheet", () => {
  it("holds one prefilled field with its hint and «Lagre», and no client-side limits", async () => {
    const user = userEvent.setup();
    await renderMenu();
    const sheet = await openNickname(user);
    const field = within(sheet).getByLabelText("Hva skal vi kalle deg?");
    expect(field).toHaveValue("Mak");
    expect(field).toHaveAttribute("name", "nickname");
    expect(field).toHaveAttribute("autocomplete", "nickname");
    expect(field).toBeRequired();
    expect(field).not.toHaveAttribute("maxlength");
    expect(field).not.toHaveAttribute("minlength");
    expect(field).not.toHaveAttribute("pattern");
    expect(field).toHaveAccessibleDescription("2–16 tegn. Bare du ser det.");
    expect(within(sheet).getByRole("button", { name: "Lagre" })).toHaveAttribute("type", "submit");
  });

  it("saves, closes, announces, and the next GET /api/game updates the row", async () => {
    const user = userEvent.setup();
    changeNickname.mockResolvedValue({ kind: "ok", data: undefined });
    await renderMenu();
    getGame.mockResolvedValue(game("Kari"));
    const sheet = await openNickname(user);
    await save(user, sheet, " Kari ");

    expect(changeNickname).toHaveBeenCalledExactlyOnceWith({ nickname: " Kari " });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(announce).toHaveBeenCalledExactlyOnceWith(CHANGED);
    expect(getGame).toHaveBeenCalledTimes(2); // the load, then the one after the change
    expect(nicknameRow()).toHaveAccessibleName("Kallenavn Kari");
    expect(nicknameRow()).toHaveFocus();
    expect(replace).not.toHaveBeenCalled();
  });

  it("sends what is typed, also what the server will refuse", async () => {
    const user = userEvent.setup();
    changeNickname.mockResolvedValue(
      refused(422, "invalid_input", [{ field: "nickname", code: "too_short" }]),
    );
    await renderMenu();
    await save(user, await openNickname(user), "M");
    expect(changeNickname).toHaveBeenCalledExactlyOnceWith({ nickname: "M" });
  });

  it.each([
    ["too_short", "Kallenavnet må ha minst 2 tegn."],
    ["too_long", "Kallenavnet kan ha høyst 16 tegn."],
    ["invalid_chars", "Bruk bare bokstaver, tall, mellomrom og bindestrek."],
  ])("a 422 %s shows its message on the field and keeps the sheet open", async (code, text) => {
    const user = userEvent.setup();
    changeNickname.mockResolvedValue(refused(422, "invalid_input", [{ field: "nickname", code }]));
    await renderMenu();
    const sheet = await openNickname(user);
    await save(user, sheet, "M");

    const field = within(sheet).getByLabelText("Hva skal vi kalle deg?");
    expect(screen.getByRole("dialog", { name: "Kallenavn" })).toBe(sheet);
    expect(within(sheet).getByText(text)).toBeInTheDocument();
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(field).toHaveAccessibleDescription(`2–16 tegn. Bare du ser det. ${text}`);
    expect(field).toHaveFocus();
    expect(field).toHaveValue("M");
    expect(nicknameRow()).toHaveAccessibleName("Kallenavn Mak");
    // Focus reads the message; announcing it too would say it twice.
    expect(announce).not.toHaveBeenCalled();
    expect(getGame).toHaveBeenCalledOnce();
  });

  it("opens again with the current nickname and no error", async () => {
    const user = userEvent.setup();
    changeNickname.mockResolvedValue(
      refused(422, "invalid_input", [{ field: "nickname", code: "invalid_chars" }]),
    );
    await renderMenu();
    const sheet = await openNickname(user);
    await save(user, sheet, "Mak!");
    await user.click(within(sheet).getByRole("button", { name: "Lukk" }));
    expect(screen.queryByRole("dialog")).toBeNull();

    const again = await openNickname(user);
    const field = within(again).getByLabelText("Hva skal vi kalle deg?");
    expect(field).toHaveValue("Mak");
    expect(field).not.toHaveAttribute("aria-invalid");
    expect(within(again).queryByText(/Bruk bare bokstaver/)).toBeNull();
  });

  it("is single-flight: «Lagre» is locked while pending, and a second press sends nothing", async () => {
    const user = userEvent.setup();
    let resolve: (value: ApiResult<undefined>) => void = () => {};
    changeNickname.mockReturnValue(new Promise((r) => (resolve = r)));
    await renderMenu();
    const sheet = await openNickname(user);
    await save(user, sheet, "Kari");
    const button = within(sheet).getByRole("button", { name: "Lagre" });
    expect(button).toHaveAttribute("aria-disabled", "true");
    await user.click(button);
    await user.type(within(sheet).getByLabelText("Hva skal vi kalle deg?"), "{Enter}");
    expect(changeNickname).toHaveBeenCalledOnce();

    getGame.mockResolvedValue(game("Kari"));
    await act(async () => resolve({ kind: "ok", data: undefined }));
    expect(changeNickname).toHaveBeenCalledOnce();
    expect(nicknameRow()).toHaveAccessibleName("Kallenavn Kari");
  });

  it("stays single-flight when the sheet is closed and opened again while pending", async () => {
    const user = userEvent.setup();
    let resolve: (value: ApiResult<undefined>) => void = () => {};
    changeNickname.mockReturnValue(new Promise((r) => (resolve = r)));
    await renderMenu();
    const sheet = await openNickname(user);
    await save(user, sheet, "Kari");
    await user.click(within(sheet).getByRole("button", { name: "Lukk" }));
    expect(screen.queryByRole("dialog")).toBeNull();

    const again = await openNickname(user);
    const button = within(again).getByRole("button", { name: "Lagre" });
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(within(again).getByLabelText("Hva skal vi kalle deg?")).toHaveValue("Kari");
    await user.click(button);
    expect(changeNickname).toHaveBeenCalledOnce();

    getGame.mockResolvedValue(game("Kari"));
    await act(async () => resolve({ kind: "ok", data: undefined }));
    expect(changeNickname).toHaveBeenCalledOnce();
  });

  it("a 422 that arrives after the sheet was closed is still announced", async () => {
    const user = userEvent.setup();
    let resolve: (value: ApiResult<undefined>) => void = () => {};
    changeNickname.mockReturnValue(new Promise((r) => (resolve = r)));
    await renderMenu();
    const sheet = await openNickname(user);
    await save(user, sheet, "M");
    await user.click(within(sheet).getByRole("button", { name: "Lukk" }));

    await act(async () =>
      resolve(refused(422, "invalid_input", [{ field: "nickname", code: "too_short" }])),
    );
    expect(announce).toHaveBeenCalledExactlyOnceWith("Kallenavnet må ha minst 2 tegn.");
    expect(nicknameRow()).toHaveAccessibleName("Kallenavn Mak");
  });

  it("after a 204 the row shows the saved nickname even if the refetch fails", async () => {
    const user = userEvent.setup();
    changeNickname.mockResolvedValue({ kind: "ok", data: undefined });
    await renderMenu();
    getGame.mockResolvedValue({ kind: "transport" });
    await save(user, await openNickname(user), " Kari ");

    expect(getGame).toHaveBeenCalledTimes(2);
    expect(announce).toHaveBeenCalledExactlyOnceWith(CHANGED);
    expect(nicknameRow()).toHaveAccessibleName("Kallenavn Kari");
  });

  it("a 401 on the GET /api/game after a 204 resets and goes to the login page", async () => {
    const user = userEvent.setup();
    changeNickname.mockResolvedValue({ kind: "ok", data: undefined });
    await renderMenu();
    getGame.mockResolvedValue(NOT_LOGGED_IN);
    await save(user, await openNickname(user), "Kari");

    expect(getGame).toHaveBeenCalledTimes(2);
    expect(reset).toHaveBeenCalledOnce();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/logg-inn?utlogget=1");
  });

  it("an aborted save shows nothing and frees «Lagre»", async () => {
    const user = userEvent.setup();
    changeNickname.mockResolvedValue({ kind: "aborted" });
    await renderMenu();
    const sheet = await openNickname(user);
    await save(user, sheet, "Kari");

    expect(getGame).toHaveBeenCalledOnce(); // only the load
    expect(announce).not.toHaveBeenCalled();
    expect(replace).not.toHaveBeenCalled();
    expect(within(sheet).queryByText(TRANSPORT)).toBeNull();
    expect(nicknameRow()).toHaveAccessibleName("Kallenavn Mak");
    expect(within(sheet).getByRole("button", { name: "Lagre" })).not.toHaveAttribute(
      "aria-disabled",
    );
  });

  it("a lost save whose check is aborted by reset() shows nothing", async () => {
    const user = userEvent.setup();
    changeNickname.mockResolvedValue({ kind: "transport" });
    await renderMenu();
    getGame.mockResolvedValue({ kind: "aborted" });
    const sheet = await openNickname(user);
    await save(user, sheet, "Kari");

    expect(within(sheet).queryByText(TRANSPORT)).toBeNull();
    expect(announce).not.toHaveBeenCalled();
    expect(within(sheet).getByRole("button", { name: "Lagre" })).not.toHaveAttribute(
      "aria-disabled",
    );
  });

  it("a 401 on save resets and goes to the login page", async () => {
    const user = userEvent.setup();
    changeNickname.mockResolvedValue(NOT_LOGGED_IN);
    await renderMenu();
    await save(user, await openNickname(user), "Kari");
    expect(reset).toHaveBeenCalledOnce();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/logg-inn?utlogget=1");
  });

  it("a lost save whose GET /api/game shows the typed nickname counts as saved", async () => {
    const user = userEvent.setup();
    changeNickname.mockResolvedValue({ kind: "transport" });
    await renderMenu();
    getGame.mockResolvedValue(game("åse"));
    // «å» typed as a + combining ring (an escape, so no editor can normalise it), with spaces
    // around: the server stores NFC, trimmed.
    await save(user, await openNickname(user), " a\u030ase ");

    expect(changeNickname).toHaveBeenCalledOnce();
    expect(getGame).toHaveBeenCalledTimes(2); // the load, then the one check after the loss
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(announce).toHaveBeenCalledExactlyOnceWith(CHANGED);
    expect(nicknameRow()).toHaveAccessibleName("Kallenavn åse");
  });

  it("otherwise a lost save keeps the sheet open with the transport message", async () => {
    const user = userEvent.setup();
    changeNickname.mockResolvedValue({ kind: "transport" });
    await renderMenu();
    const sheet = await openNickname(user);
    await save(user, sheet, "Kari"); // the check still says «Mak»

    expect(changeNickname).toHaveBeenCalledOnce();
    expect(getGame).toHaveBeenCalledTimes(2);
    expect(screen.getByRole("dialog", { name: "Kallenavn" })).toBe(sheet);
    expect(within(sheet).getByText(TRANSPORT)).toBeInTheDocument();
    expect(announce).toHaveBeenCalledExactlyOnceWith(TRANSPORT);
    expect(nicknameRow()).toHaveAccessibleName("Kallenavn Mak");
    expect(within(sheet).getByRole("button", { name: "Lagre" })).not.toHaveAttribute(
      "aria-disabled",
    );
  });

  it("a lost save whose check is a 401 resets and goes to the login page", async () => {
    const user = userEvent.setup();
    changeNickname.mockResolvedValue({ kind: "transport" });
    await renderMenu();
    getGame.mockResolvedValue(NOT_LOGGED_IN);
    await save(user, await openNickname(user), "Kari");
    expect(reset).toHaveBeenCalledOnce();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/logg-inn?utlogget=1");
  });

  it("any other refusal shows the envelope's message in the sheet", async () => {
    const user = userEvent.setup();
    changeNickname.mockResolvedValue(refused(403, "origin_refused"));
    await renderMenu();
    const sheet = await openNickname(user);
    await save(user, sheet, "Kari");
    expect(within(sheet).getByText("Melding fra serveren.")).toBeInTheDocument();
    expect(screen.getByRole("dialog", { name: "Kallenavn" })).toBe(sheet);
    expect(getGame).toHaveBeenCalledOnce();
  });
});
