import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ApiResult, GameApiResult, GameAction, PlayerView } from "@/shared/api/client";
import type { GameStoreState, SendOutcome } from "@/shared/api/game";
import { EMPTY_STORE } from "@/shared/api/store";
import {
  AVATAR_VIEW,
  COMPLETED_VIEW,
  HUB_VIEW,
  NONE_VIEW,
  SETUP_VIEW,
  envelope,
} from "@/shared/test/fixtures/envelopes";
import { MenuActions } from "./MenuActions";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

const getGame = vi.fn<() => Promise<GameApiResult>>();
const logOut = vi.fn<() => Promise<ApiResult<undefined>>>();
const logOutEverywhere = vi.fn<() => Promise<ApiResult<undefined>>>();
const changeNickname = vi.fn<(body: { nickname: string }) => Promise<ApiResult<undefined>>>();
const deleteAccount = vi.fn<(body: { password: string }) => Promise<ApiResult<undefined>>>();
type PasswordBody = { current_password: string; new_password: string };
const changePassword = vi.fn<(body: PasswordBody) => Promise<ApiResult<undefined>>>();
vi.mock("@/shared/api/client", () => ({
  getGame: () => getGame(),
  logOut: () => logOut(),
  logOutEverywhere: () => logOutEverywhere(),
  changeNickname: (body: { nickname: string }) => changeNickname(body),
  deleteAccount: (body: { password: string }) => deleteAccount(body),
  changePassword: (body: PasswordBody) => changePassword(body),
}));

const reset = vi.fn();
vi.mock("@/shared/api/reset", () => ({ reset: () => reset() }));

// The game store as the menu reads it (Story 4.6): `setGame` changes it and re-renders.
const gameStore = {
  state: EMPTY_STORE as GameStoreState,
  listeners: new Set<() => void>(),
};
function setGame(patch: Partial<GameStoreState>) {
  gameStore.state = { ...gameStore.state, ...patch };
  for (const listener of gameStore.listeners) listener();
}
const sendAction = vi.fn<(action: GameAction, shown: PlayerView) => Promise<SendOutcome>>();
const retryNow = vi.fn();
vi.mock("@/shared/api/game", async () => {
  const { useSyncExternalStore } = await import("react");
  const subscribe = (listener: () => void) => {
    gameStore.listeners.add(listener);
    return () => gameStore.listeners.delete(listener);
  };
  return {
    useGame: () => useSyncExternalStore(subscribe, () => gameStore.state),
    sendAction: (action: GameAction, shown: PlayerView) => sendAction(action, shown),
    retryNow: () => retryNow(),
  };
});
const playAgain = vi.fn();
vi.mock("@/shared/api/store", async (original) => ({
  ...(await original<typeof import("@/shared/api/store")>()),
  playAgain: () => playAgain(),
}));

const announce = vi.fn();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
}));

function game(nickname: string): GameApiResult {
  return { kind: "ok", data: envelope({ ...NONE_VIEW, nickname }) };
}

const OK_GAME = game("Mak");
const NOT_LOGGED_IN = {
  kind: "refused",
  status: 401,
  error: { code: "not_logged_in", message: "Du er ikke logget inn.", state: null },
} as const;
const TRANSPORT = "Fikk ikke kontakt med LifeMode. Sjekk nettet og prøv igjen.";
// The status line's copy (#210), written out so a changed text fails here.
const WAITING = "Venter på svar …";
const LOADING_NICKNAME = "Henter kallenavnet …";
const NICKNAME_FAILED = "Fikk ikke hentet kallenavnet. Last inn siden på nytt.";

beforeEach(() => {
  for (const mock of [
    replace,
    getGame,
    logOut,
    logOutEverywhere,
    changeNickname,
    deleteAccount,
    changePassword,
    reset,
    announce,
    sendAction,
    retryNow,
    playAgain,
  ]) {
    mock.mockReset();
  }
  getGame.mockResolvedValue(OK_GAME);
  gameStore.state = EMPTY_STORE;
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
  it("shows the back link, the heading, the nickname, password and information rows, both logouts and «Slett bruker»", async () => {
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
    ).toEqual(["Kallenavn Mak", "Endre passord", "Om tallene", "Dette lagrer vi"]);
    expect(screen.getByRole("link", { name: "Om tallene" })).toHaveAttribute("href", "/om-tallene");
    expect(
      within(lists[1])
        .getAllByRole("button")
        .map((b) => b.textContent),
    ).toEqual(["Logg ut", "Logg ut på alle enheter", "Slett bruker"]);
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
    expect(screen.queryByText(WAITING)).toBeNull();
    expect(here).not.toHaveAttribute("aria-describedby");
    await user.click(here);
    expect(here).toHaveAttribute("aria-disabled", "true");
    expect(everywhere).toHaveAttribute("aria-disabled", "true");
    const nickname = screen.getByRole("button", { name: "Kallenavn Mak" });
    expect(nickname).toHaveAttribute("aria-disabled", "true");
    // The visible reason, read by every locked control (#210).
    expect(screen.getByText(WAITING)).toBeVisible();
    for (const control of [
      here,
      everywhere,
      nickname,
      screen.getByRole("button", { name: "Endre passord" }),
      screen.getByRole("button", { name: "Slett bruker" }),
      screen.getByRole("link", { name: "Dette lagrer vi" }),
    ]) {
      expect(control).toHaveAccessibleDescription(WAITING);
    }
    await user.click(here);
    await user.click(everywhere);
    await user.click(nickname);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(logOut).toHaveBeenCalledOnce();
    await act(async () => resolve({ kind: "ok", data: undefined }));
    expect(replace).toHaveBeenCalledExactlyOnceWith("/");
  });

  it("takes the reason away again when a failed logout frees the rows", async () => {
    const user = userEvent.setup();
    let resolve: (value: ApiResult<undefined>) => void = () => {};
    logOut.mockReturnValue(new Promise((r) => (resolve = r)));
    await renderMenu();
    const here = screen.getByRole("button", { name: "Logg ut" });
    await user.click(here);
    expect(here).toHaveAccessibleDescription(WAITING);

    await act(async () =>
      resolve({
        kind: "refused",
        status: 500,
        error: { code: "internal_error", message: "Noe gikk galt.", state: null },
      } as unknown as ApiResult<undefined>),
    );
    expect(screen.queryByText(WAITING)).toBeNull();
    for (const control of [here, screen.getByRole("button", { name: "Prøv igjen" })]) {
      expect(control).not.toHaveAttribute("aria-disabled");
      expect(control).not.toHaveAttribute("aria-describedby");
    }
  });
});

describe("/meny: «Logg ut på alle enheter»", () => {
  it("asks first, and «Avbryt» sends nothing", async () => {
    const user = userEvent.setup();
    await renderMenu();
    await user.click(screen.getByRole("button", { name: "Logg ut på alle enheter" }));
    const sheet = screen.getByRole("dialog", { name: "Logge ut på alle enheter?" });
    expect(within(sheet).getByText("Du må logge inn igjen overalt, også her.")).toBeVisible();
    expect(sheet).toHaveAccessibleDescription("Du må logge inn igjen overalt, også her.");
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
    let answer: (value: GameApiResult) => void = () => {};
    getGame.mockReturnValue(new Promise((resolve) => (answer = resolve)));
    render(<MenuActions />);
    const row = nicknameRow();
    expect(row).toHaveAccessibleName("Kallenavn");
    expect(row).toHaveAttribute("aria-disabled", "true");
    expect(screen.getByText(LOADING_NICKNAME)).toBeVisible();
    expect(row).toHaveAccessibleDescription(LOADING_NICKNAME);
    // Only the nickname row waits for the GET; the others are free.
    expect(screen.getByRole("button", { name: "Logg ut" })).not.toHaveAttribute("aria-describedby");
    await user.click(row);
    expect(screen.queryByRole("dialog")).toBeNull();

    await act(async () => answer(OK_GAME));
    expect(row).toHaveAccessibleName("Kallenavn Mak");
    expect(row).not.toHaveAttribute("aria-disabled");
    expect(row).not.toHaveAttribute("aria-describedby");
    expect(screen.queryByText(LOADING_NICKNAME)).toBeNull();
  });
});

describe("/meny: a failed first GET /api/game", () => {
  it.each([
    ["a transport failure", { kind: "transport" }],
    ["an abort", { kind: "aborted" }],
    [
      "a refusal other than 401",
      {
        kind: "refused",
        status: 500,
        error: { code: "internal_error", message: "Noe gikk galt.", state: null },
      },
    ],
  ])("after %s, the locked «Kallenavn» row says why", async (_name, result) => {
    getGame.mockResolvedValue(result as unknown as GameApiResult);
    await renderMenu();
    const row = nicknameRow();
    expect(screen.queryByText(LOADING_NICKNAME)).toBeNull();
    expect(screen.getByText(NICKNAME_FAILED)).toBeVisible();
    expect(row).toHaveAttribute("aria-disabled", "true");
    expect(row).toHaveAccessibleDescription(NICKNAME_FAILED);
    // The other rows are free and point at nothing.
    expect(screen.getByRole("button", { name: "Logg ut" })).not.toHaveAttribute("aria-describedby");
    expect(replace).not.toHaveBeenCalled();
  });

  it("lets the menu's flight's «Venter på svar …» win while it is pending", async () => {
    const user = userEvent.setup();
    getGame.mockResolvedValue({ kind: "transport" } as unknown as GameApiResult);
    logOut.mockReturnValue(new Promise(() => {}));
    await renderMenu();
    await user.click(screen.getByRole("button", { name: "Logg ut" }));
    expect(screen.queryByText(NICKNAME_FAILED)).toBeNull();
    expect(nicknameRow()).toHaveAccessibleDescription(WAITING);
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
    const lagre = within(sheet).getByRole("button", { name: "Lagre" });
    expect(lagre).toHaveAttribute("type", "submit");
    // Idle: no status line, and the free submit points at nothing (#210).
    expect(within(sheet).queryByText(WAITING)).toBeNull();
    expect(lagre).not.toHaveAttribute("aria-describedby");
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
    expect(within(sheet).getByText(WAITING)).toBeVisible();
    expect(button).toHaveAccessibleDescription(WAITING);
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
    const lagre = within(sheet).getByRole("button", { name: "Lagre" });
    expect(lagre).not.toHaveAttribute("aria-disabled");
    expect(lagre).not.toHaveAttribute("aria-describedby");
    expect(within(sheet).queryByText(WAITING)).toBeNull();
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
    changeNickname.mockResolvedValue(refused(409, "game_changed"));
    await renderMenu();
    const sheet = await openNickname(user);
    await save(user, sheet, "Kari");
    expect(within(sheet).getByText("Melding fra serveren.")).toBeInTheDocument();
    expect(within(sheet).queryByText(WAITING)).toBeNull();
    expect(within(sheet).getByRole("button", { name: "Lagre" })).not.toHaveAttribute(
      "aria-describedby",
    );
    expect(screen.getByRole("dialog", { name: "Kallenavn" })).toBe(sheet);
    expect(getGame).toHaveBeenCalledOnce();
  });
});

// --- «Slett bruker» (Story 1.7) ------------------------------------------------------------

const OK = { kind: "ok", data: undefined } as const;
const WRONG = refused(403, "wrong_password", [{ field: "password", code: "wrong_password" }]);

/** The row, not the sheet's submit of the same name. */
function deleteRow() {
  const rows = screen
    .getAllByRole("button", { name: "Slett bruker" })
    .filter((button) => button.getAttribute("aria-haspopup") === "dialog");
  expect(rows).toHaveLength(1);
  return rows[0];
}

async function openDelete(user: ReturnType<typeof userEvent.setup>) {
  await user.click(deleteRow());
  return screen.getByRole("dialog", { name: "Slette brukeren?" });
}

function passwordField(sheet: HTMLElement) {
  return within(sheet).getByLabelText("Passordet ditt");
}

function submit(sheet: HTMLElement, name = "Slett bruker") {
  return within(sheet).getByRole("button", { name });
}

async function confirmDelete(
  user: ReturnType<typeof userEvent.setup>,
  sheet: HTMLElement,
  password = "riktig hest",
  name = "Slett bruker",
) {
  const field = passwordField(sheet);
  await user.clear(field);
  await user.type(field, password);
  await user.click(submit(sheet, name));
}

describe("/meny: the «Slett bruker» row", () => {
  it("is last in the second group, in danger text, and opens a dialog", async () => {
    await renderMenu();
    const row = deleteRow();
    expect(row).toHaveAttribute("aria-haspopup", "dialog");
    expect(row.className).toMatch(/danger/);
    expect(row).not.toHaveAttribute("aria-disabled");
    const second = screen.getAllByRole("list")[1];
    expect(within(second).getAllByRole("button").at(-1)).toBe(row);
  });
});

describe("/meny: the «Slett bruker» sheet", () => {
  it("asks, holds the password field, the danger submit and «Avbryt», with no client checks", async () => {
    const user = userEvent.setup();
    await renderMenu();
    const sheet = await openDelete(user);
    expect(
      within(sheet).getByText("E-posten og hele spillet ditt slettes. Det kan ikke angres."),
    ).toBeVisible();
    expect(sheet).toHaveAccessibleDescription(
      "E-posten og hele spillet ditt slettes. Det kan ikke angres.",
    );
    const field = passwordField(sheet);
    expect(field).toHaveAttribute("name", "password");
    expect(field).toHaveAttribute("type", "password");
    expect(field).toHaveAttribute("autocomplete", "current-password");
    expect(field).toBeRequired();
    expect(field).not.toHaveAttribute("minlength");
    expect(field).not.toHaveAttribute("maxlength");
    expect(field).not.toHaveAttribute("pattern");
    expect(field).not.toHaveAttribute("onpaste");
    expect(submit(sheet)).toHaveAttribute("type", "submit");
    expect(submit(sheet).className).toMatch(/danger/);

    await user.click(within(sheet).getByRole("button", { name: "Avbryt" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(deleteAccount).not.toHaveBeenCalled();
  });

  it("accepts a pasted password and sends what is typed", async () => {
    const user = userEvent.setup();
    deleteAccount.mockResolvedValue(OK);
    await renderMenu();
    const sheet = await openDelete(user);
    passwordField(sheet).focus();
    await user.paste("limt inn passord");
    await user.click(submit(sheet));
    expect(deleteAccount).toHaveBeenCalledExactlyOnceWith({ password: "limt inn passord" });
  });

  it("a 204 announces «Brukeren er slettet.», resets and goes to the first screen", async () => {
    const user = userEvent.setup();
    deleteAccount.mockResolvedValue(OK);
    await renderMenu();
    await confirmDelete(user, await openDelete(user));
    expect(deleteAccount).toHaveBeenCalledExactlyOnceWith({ password: "riktig hest" });
    expect(announce).toHaveBeenCalledExactlyOnceWith("Brukeren er slettet.");
    expect(reset).toHaveBeenCalledOnce();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/");
    expect(reset.mock.invocationCallOrder[0]).toBeLessThan(replace.mock.invocationCallOrder[0]);
    // reset() empties the live region, so the confirmation must come after it (Story 2.10).
    expect(reset.mock.invocationCallOrder[0]).toBeLessThan(announce.mock.invocationCallOrder[0]);
  });

  it("a 403 wrong_password shows «Feil passord.» on the field, focuses it and keeps the sheet", async () => {
    const user = userEvent.setup();
    deleteAccount.mockResolvedValue(WRONG);
    await renderMenu();
    const sheet = await openDelete(user);
    await confirmDelete(user, sheet, "feil");

    const field = passwordField(sheet);
    expect(screen.getByRole("dialog", { name: "Slette brukeren?" })).toBe(sheet);
    expect(within(sheet).getByText("Feil passord.")).toBeInTheDocument();
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(field).toHaveAccessibleDescription("Feil passord.");
    expect(field).toHaveFocus();
    expect(announce).not.toHaveBeenCalled();
    expect(reset).not.toHaveBeenCalled();
    expect(submit(sheet)).not.toHaveAttribute("aria-disabled");
  });

  it("opens again with an empty field and no error", async () => {
    const user = userEvent.setup();
    deleteAccount.mockResolvedValue(WRONG);
    await renderMenu();
    const sheet = await openDelete(user);
    await confirmDelete(user, sheet, "feil");
    await user.click(within(sheet).getByRole("button", { name: "Avbryt" }));
    const again = await openDelete(user);
    expect(passwordField(again)).toHaveValue("");
    expect(passwordField(again)).not.toHaveAttribute("aria-invalid");
    expect(within(again).queryByText("Feil passord.")).toBeNull();
  });

  it("a wrong password that arrives after the sheet was closed is announced", async () => {
    const user = userEvent.setup();
    let resolve: (value: ApiResult<undefined>) => void = () => {};
    deleteAccount.mockReturnValue(new Promise((r) => (resolve = r)));
    await renderMenu();
    const sheet = await openDelete(user);
    await confirmDelete(user, sheet, "feil");
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
    await act(async () => resolve(WRONG));
    expect(announce).toHaveBeenCalledExactlyOnceWith("Feil passord.");
  });

  it("a 401 resets and goes to the login page", async () => {
    const user = userEvent.setup();
    deleteAccount.mockResolvedValue(NOT_LOGGED_IN);
    await renderMenu();
    await confirmDelete(user, await openDelete(user));
    expect(reset).toHaveBeenCalledOnce();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/logg-inn?utlogget=1");
  });

  it("is single-flight: two presses send one request, and every row is locked", async () => {
    const user = userEvent.setup();
    let resolve: (value: ApiResult<undefined>) => void = () => {};
    deleteAccount.mockReturnValue(new Promise((r) => (resolve = r)));
    await renderMenu();
    const sheet = await openDelete(user);
    expect(submit(sheet)).not.toHaveAttribute("aria-describedby");
    await confirmDelete(user, sheet);
    expect(submit(sheet)).toHaveAttribute("aria-disabled", "true");
    expect(within(sheet).getByText(WAITING)).toBeVisible();
    expect(submit(sheet)).toHaveAccessibleDescription(WAITING);
    await user.click(submit(sheet));
    await user.type(passwordField(sheet), "{Enter}");
    expect(deleteAccount).toHaveBeenCalledOnce();

    await user.keyboard("{Escape}");
    for (const name of [/^Kallenavn/, "Logg ut", "Logg ut på alle enheter", "Slett bruker"]) {
      const row = screen.getByRole("button", { name });
      expect(row).toHaveAttribute("aria-disabled", "true");
      expect(row).toHaveAccessibleDescription(WAITING);
      await user.click(row);
    }
    const link = screen.getByRole("link", { name: "Dette lagrer vi" });
    expect(link).toHaveAttribute("aria-disabled", "true");
    expect(link).toHaveAccessibleDescription(WAITING);
    // The link goes nowhere while the delete is pending (an idle click is not prevented).
    const click = new MouseEvent("click", { bubbles: true, cancelable: true });
    link.dispatchEvent(click);
    expect(click.defaultPrevented).toBe(true);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(logOut).not.toHaveBeenCalled();
    expect(logOutEverywhere).not.toHaveBeenCalled();

    await act(async () => resolve(OK));
    expect(deleteAccount).toHaveBeenCalledOnce();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/");
  });

  it("can't be sent while a logout is pending", async () => {
    const user = userEvent.setup();
    let resolve: (value: ApiResult<undefined>) => void = () => {};
    logOut.mockReturnValue(new Promise((r) => (resolve = r)));
    await renderMenu();
    await user.click(screen.getByRole("button", { name: "Logg ut" }));
    expect(deleteRow()).toHaveAttribute("aria-disabled", "true");
    await user.click(deleteRow());
    expect(screen.queryByRole("dialog")).toBeNull();
    await act(async () => resolve(OK));
    expect(deleteAccount).not.toHaveBeenCalled();
  });

  it("an aborted delete only unlocks", async () => {
    const user = userEvent.setup();
    deleteAccount.mockResolvedValue({ kind: "aborted" });
    await renderMenu();
    const sheet = await openDelete(user);
    await confirmDelete(user, sheet);
    expect(getGame).toHaveBeenCalledOnce();
    expect(announce).not.toHaveBeenCalled();
    expect(replace).not.toHaveBeenCalled();
    expect(submit(sheet)).not.toHaveAttribute("aria-disabled");
    expect(deleteRow()).not.toHaveAttribute("aria-disabled");
  });

  it("a lost delete whose GET /api/game is a 401 resets and goes to / with no message", async () => {
    const user = userEvent.setup();
    deleteAccount.mockResolvedValue({ kind: "transport" });
    await renderMenu();
    getGame.mockResolvedValue(NOT_LOGGED_IN);
    await confirmDelete(user, await openDelete(user));
    expect(getGame).toHaveBeenCalledTimes(2);
    expect(deleteAccount).toHaveBeenCalledOnce();
    expect(reset).toHaveBeenCalledOnce();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/");
    expect(announce).not.toHaveBeenCalled();
  });

  it("otherwise a lost delete shows the transport message and «Prøv igjen», never re-sending", async () => {
    const user = userEvent.setup();
    deleteAccount.mockResolvedValue({ kind: "transport" });
    await renderMenu();
    const sheet = await openDelete(user);
    await confirmDelete(user, sheet);

    expect(deleteAccount).toHaveBeenCalledOnce();
    expect(getGame).toHaveBeenCalledTimes(2);
    expect(within(sheet).getByText(TRANSPORT)).toBeInTheDocument();
    expect(announce).toHaveBeenCalledExactlyOnceWith(TRANSPORT);
    expect(submit(sheet, "Prøv igjen")).not.toHaveAttribute("aria-disabled");
    expect(within(sheet).queryByRole("button", { name: "Slett bruker" })).toBeNull();
    expect(replace).not.toHaveBeenCalled();

    // Still «Prøv igjen» after closing and opening the sheet again.
    await user.click(within(sheet).getByRole("button", { name: "Avbryt" }));
    const again = await openDelete(user);
    expect(submit(again, "Prøv igjen")).toBeInTheDocument();
  });

  it.each([
    ["transport", { kind: "transport" }],
    ["another refusal", refused(503, "unavailable")],
  ])(
    "after a lost delete whose check couldn't decide (%s), a 401 on «Prøv igjen» means it was done: / with no message",
    async (_, check) => {
      const user = userEvent.setup();
      deleteAccount.mockResolvedValueOnce({ kind: "transport" });
      await renderMenu();
      getGame.mockResolvedValueOnce(check as unknown as GameApiResult);
      const sheet = await openDelete(user);
      await confirmDelete(user, sheet);
      expect(within(sheet).getByText(TRANSPORT)).toBeInTheDocument();
      deleteAccount.mockResolvedValueOnce(NOT_LOGGED_IN);
      await confirmDelete(user, sheet, "riktig hest", "Prøv igjen");
      expect(deleteAccount).toHaveBeenCalledTimes(2);
      expect(reset).toHaveBeenCalledOnce();
      expect(replace).toHaveBeenCalledExactlyOnceWith("/");
      expect(announce).toHaveBeenCalledExactlyOnceWith(TRANSPORT);
    },
  );

  it("after a lost delete whose check got 200, a 401 on «Prøv igjen» is a logout (retro R1)", async () => {
    const user = userEvent.setup();
    deleteAccount.mockResolvedValueOnce({ kind: "transport" });
    await renderMenu();
    const sheet = await openDelete(user);
    await confirmDelete(user, sheet);
    // The menu's default GET /api/game answers 200: the user was not deleted.
    expect(getGame).toHaveBeenCalledTimes(2);
    expect(within(sheet).getByText(TRANSPORT)).toBeInTheDocument();
    deleteAccount.mockResolvedValueOnce(NOT_LOGGED_IN);
    await confirmDelete(user, sheet, "riktig hest", "Prøv igjen");
    expect(deleteAccount).toHaveBeenCalledTimes(2);
    expect(reset).toHaveBeenCalledOnce();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/logg-inn?utlogget=1");
    expect(announce).toHaveBeenCalledExactlyOnceWith(TRANSPORT);
  });

  it("a 401 after a lost delete and then a wrong password goes to the login page", async () => {
    const user = userEvent.setup();
    deleteAccount.mockResolvedValueOnce({ kind: "transport" });
    await renderMenu();
    // An undecided check keeps the flag, so only the wrong password in between can clear it.
    getGame.mockResolvedValueOnce({ kind: "transport" });
    const sheet = await openDelete(user);
    await confirmDelete(user, sheet);
    deleteAccount.mockResolvedValueOnce(WRONG);
    await confirmDelete(user, sheet, "feil", "Prøv igjen");
    deleteAccount.mockResolvedValueOnce(NOT_LOGGED_IN);
    await confirmDelete(user, sheet, "feil", "Prøv igjen");
    expect(reset).toHaveBeenCalledOnce();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/logg-inn?utlogget=1");
  });

  it("a lost delete whose check is aborted shows nothing", async () => {
    const user = userEvent.setup();
    deleteAccount.mockResolvedValue({ kind: "transport" });
    await renderMenu();
    getGame.mockResolvedValue({ kind: "aborted" });
    const sheet = await openDelete(user);
    await confirmDelete(user, sheet);
    expect(within(sheet).queryByText(TRANSPORT)).toBeNull();
    expect(announce).not.toHaveBeenCalled();
    expect(submit(sheet)).not.toHaveAttribute("aria-disabled");
  });

  it("any other refusal shows the envelope's message in the sheet", async () => {
    const user = userEvent.setup();
    deleteAccount.mockResolvedValue(refused(409, "game_changed"));
    await renderMenu();
    const sheet = await openDelete(user);
    await confirmDelete(user, sheet);
    expect(within(sheet).getByText("Melding fra serveren.")).toBeInTheDocument();
    expect(passwordField(sheet)).not.toHaveAttribute("aria-invalid");
    expect(getGame).toHaveBeenCalledOnce();

    // Opening again clears it (only a transport failure's message stays).
    await user.click(within(sheet).getByRole("button", { name: "Avbryt" }));
    const again = await openDelete(user);
    expect(within(again).queryByText("Melding fra serveren.")).toBeNull();
  });

  it("a paused deletion (429, issue 246) shows the message and stays logged in", async () => {
    const user = userEvent.setup();
    deleteAccount.mockResolvedValue(refused(429, "rate_limited"));
    await renderMenu();
    const sheet = await openDelete(user);
    await confirmDelete(user, sheet);
    expect(within(sheet).getByText("Melding fra serveren.")).toBeInTheDocument();
    expect(passwordField(sheet)).not.toHaveAttribute("aria-invalid");
    expect(screen.getByRole("dialog", { name: "Slette brukeren?" })).toBe(sheet);
    expect(replace).not.toHaveBeenCalled();
  });

  it("after a lost delete, a later refusal's message is still cleared on reopening", async () => {
    const user = userEvent.setup();
    deleteAccount.mockResolvedValueOnce({ kind: "transport" });
    await renderMenu();
    const sheet = await openDelete(user);
    await confirmDelete(user, sheet);
    deleteAccount.mockResolvedValueOnce(refused(500, "internal_error"));
    await confirmDelete(user, sheet, "riktig hest", "Prøv igjen");
    expect(within(sheet).getByText("Melding fra serveren.")).toBeInTheDocument();

    await user.click(within(sheet).getByRole("button", { name: "Avbryt" }));
    const again = await openDelete(user);
    expect(within(again).queryByText("Melding fra serveren.")).toBeNull();
    expect(submit(again, "Prøv igjen")).toBeInTheDocument();
  });
});

// --- «Endre passord» (Story 1.10) ----------------------------------------------------------

const WRONG_CURRENT = refused(403, "wrong_password", [
  { field: "current_password", code: "wrong_password" },
]);

/** The row, not the sheet's submit of the same name. */
function passwordRow() {
  const rows = screen
    .getAllByRole("button", { name: "Endre passord" })
    .filter((button) => button.getAttribute("aria-haspopup") === "dialog");
  expect(rows).toHaveLength(1);
  return rows[0];
}

async function openPassword(user: ReturnType<typeof userEvent.setup>) {
  await user.click(passwordRow());
  return screen.getByRole("dialog", { name: "Endre passord" });
}

function currentField(sheet: HTMLElement) {
  return within(sheet).getByLabelText("Passordet du har nå");
}

function newField(sheet: HTMLElement) {
  return within(sheet).getByLabelText("Nytt passord");
}

function changeSubmit(sheet: HTMLElement) {
  return within(sheet).getByRole("button", { name: "Endre passord" });
}

async function change(
  user: ReturnType<typeof userEvent.setup>,
  sheet: HTMLElement,
  current = "riktig hest",
  next = "nytt passord",
) {
  await user.clear(currentField(sheet));
  await user.type(currentField(sheet), current);
  await user.clear(newField(sheet));
  await user.type(newField(sheet), next);
  await user.click(changeSubmit(sheet));
}

describe("/meny: the «Endre passord» row", () => {
  it("comes right after «Kallenavn», with the lock icon and a chevron, and opens a dialog", async () => {
    await renderMenu();
    const row = passwordRow();
    expect(row).toHaveAttribute("aria-haspopup", "dialog");
    expect(row).not.toHaveAttribute("aria-disabled");
    expect(row.querySelector('[data-icon="lock"]')).not.toBeNull();
    expect(row.querySelector('[data-icon="chev"]')).not.toBeNull();
    const first = screen.getAllByRole("list")[0];
    const items = within(first).getAllByRole("listitem");
    expect(items[1]).toContainElement(row);
  });

  it("is locked while a logout is pending", async () => {
    const user = userEvent.setup();
    let resolve: (value: ApiResult<undefined>) => void = () => {};
    logOut.mockReturnValue(new Promise((r) => (resolve = r)));
    await renderMenu();
    await user.click(screen.getByRole("button", { name: "Logg ut" }));
    expect(passwordRow()).toHaveAttribute("aria-disabled", "true");
    await user.click(passwordRow());
    expect(screen.queryByRole("dialog")).toBeNull();
    await act(async () => resolve(OK));
    expect(changePassword).not.toHaveBeenCalled();
  });
});

describe("/meny: the «Endre passord» sheet", () => {
  it("holds both password fields, the hint, the submit and «Avbryt», with no client checks", async () => {
    const user = userEvent.setup();
    await renderMenu();
    const sheet = await openPassword(user);
    const current = currentField(sheet);
    expect(current).toHaveAttribute("name", "current_password");
    expect(current).toHaveAttribute("type", "password");
    expect(current).toHaveAttribute("autocomplete", "current-password");
    expect(current).toBeRequired();
    const next = newField(sheet);
    expect(next).toHaveAttribute("name", "new_password");
    expect(next).toHaveAttribute("type", "password");
    expect(next).toHaveAttribute("autocomplete", "new-password");
    expect(next).toBeRequired();
    expect(next).toHaveAccessibleDescription("Minst 8 tegn. Andre enheter logges ut.");
    for (const field of [current, next]) {
      expect(field).not.toHaveAttribute("minlength");
      expect(field).not.toHaveAttribute("maxlength");
      expect(field).not.toHaveAttribute("pattern");
    }
    expect(within(sheet).queryByLabelText(/gjenta|bekreft/i)).toBeNull();
    expect(changeSubmit(sheet)).toHaveAttribute("type", "submit");
    expect(changeSubmit(sheet).className).toMatch(/primary/);
    // Idle: no status line, and the free submit points at nothing (#210).
    expect(within(sheet).queryByText(WAITING)).toBeNull();
    expect(changeSubmit(sheet)).not.toHaveAttribute("aria-describedby");

    await user.click(within(sheet).getByRole("button", { name: "Avbryt" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(changePassword).not.toHaveBeenCalled();
  });

  it("accepts pasted passwords and sends what is typed, also a short one", async () => {
    const user = userEvent.setup();
    changePassword.mockResolvedValue(OK);
    await renderMenu();
    const sheet = await openPassword(user);
    currentField(sheet).focus();
    await user.paste("limt inn gammelt");
    newField(sheet).focus();
    await user.paste("kort");
    await user.click(changeSubmit(sheet));
    expect(changePassword).toHaveBeenCalledExactlyOnceWith({
      current_password: "limt inn gammelt",
      new_password: "kort",
    });
  });

  it("a 204 closes the sheet, announces «Passordet er endret.» and stays on /meny", async () => {
    const user = userEvent.setup();
    changePassword.mockResolvedValue(OK);
    await renderMenu();
    await change(user, await openPassword(user));
    expect(changePassword).toHaveBeenCalledExactlyOnceWith({
      current_password: "riktig hest",
      new_password: "nytt passord",
    });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(announce).toHaveBeenCalledExactlyOnceWith("Passordet er endret.");
    expect(reset).not.toHaveBeenCalled();
    expect(replace).not.toHaveBeenCalled();
    expect(getGame).toHaveBeenCalledOnce();
    expect(passwordRow()).not.toHaveAttribute("aria-disabled");
  });

  it("a 403 wrong_password shows «Feil passord.» on the current field and focuses it", async () => {
    const user = userEvent.setup();
    changePassword.mockResolvedValue(WRONG_CURRENT);
    await renderMenu();
    const sheet = await openPassword(user);
    await change(user, sheet, "feil");

    const current = currentField(sheet);
    expect(screen.getByRole("dialog", { name: "Endre passord" })).toBe(sheet);
    expect(current).toHaveAttribute("aria-invalid", "true");
    expect(current).toHaveAccessibleDescription("Feil passord.");
    expect(current).toHaveFocus();
    expect(newField(sheet)).not.toHaveAttribute("aria-invalid");
    expect(newField(sheet)).toHaveValue("nytt passord");
    expect(announce).not.toHaveBeenCalled();
    expect(changeSubmit(sheet)).not.toHaveAttribute("aria-disabled");
  });

  it.each([
    ["too_short", "Passordet må ha minst 8 tegn."],
    ["too_long", "Passordet kan ha høyst 128 tegn."],
  ])("a 422 %s shows its message on the new field and focuses it", async (code, message) => {
    const user = userEvent.setup();
    changePassword.mockResolvedValue(
      refused(422, "invalid_input", [{ field: "new_password", code }]),
    );
    await renderMenu();
    const sheet = await openPassword(user);
    await change(user, sheet);
    const next = newField(sheet);
    expect(next).toHaveAttribute("aria-invalid", "true");
    expect(next).toHaveAccessibleDescription(`Minst 8 tegn. Andre enheter logges ut. ${message}`);
    expect(next).toHaveFocus();
    expect(currentField(sheet)).not.toHaveAttribute("aria-invalid");
  });

  it("a 422 on both fields marks both and focuses the first", async () => {
    const user = userEvent.setup();
    changePassword.mockResolvedValue(
      refused(422, "invalid_input", [
        { field: "new_password", code: "wrong_type" },
        { field: "current_password", code: "missing" },
      ]),
    );
    await renderMenu();
    const sheet = await openPassword(user);
    await change(user, sheet);
    expect(currentField(sheet)).toHaveAccessibleDescription("Fyll ut dette feltet.");
    expect(currentField(sheet)).toHaveFocus();
    expect(newField(sheet)).toHaveAttribute("aria-invalid", "true");
  });

  it("errors that arrive after the sheet was closed are announced", async () => {
    const user = userEvent.setup();
    let resolve: (value: ApiResult<undefined>) => void = () => {};
    changePassword.mockReturnValue(new Promise((r) => (resolve = r)));
    await renderMenu();
    await change(user, await openPassword(user), "feil");
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
    await act(async () => resolve(WRONG_CURRENT));
    expect(announce).toHaveBeenCalledExactlyOnceWith("Feil passord.");
  });

  it("a 204 that arrives after the sheet was closed is still announced", async () => {
    const user = userEvent.setup();
    let resolve: (value: ApiResult<undefined>) => void = () => {};
    changePassword.mockReturnValue(new Promise((r) => (resolve = r)));
    await renderMenu();
    await change(user, await openPassword(user));
    await user.keyboard("{Escape}");
    await act(async () => resolve(OK));
    expect(announce).toHaveBeenCalledExactlyOnceWith("Passordet er endret.");
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("opens again with empty fields and no error", async () => {
    const user = userEvent.setup();
    changePassword.mockResolvedValue(WRONG_CURRENT);
    await renderMenu();
    const sheet = await openPassword(user);
    await change(user, sheet, "feil");
    await user.click(within(sheet).getByRole("button", { name: "Avbryt" }));
    const again = await openPassword(user);
    expect(currentField(again)).toHaveValue("");
    expect(newField(again)).toHaveValue("");
    expect(currentField(again)).not.toHaveAttribute("aria-invalid");
    expect(within(again).queryByText("Feil passord.")).toBeNull();
  });

  it("a 401 resets and goes to the login page", async () => {
    const user = userEvent.setup();
    changePassword.mockResolvedValue(NOT_LOGGED_IN);
    await renderMenu();
    await change(user, await openPassword(user));
    expect(reset).toHaveBeenCalledOnce();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/logg-inn?utlogget=1");
  });

  it("a lost change shows only the transport message, keeps the fields and never re-sends", async () => {
    const user = userEvent.setup();
    changePassword.mockResolvedValue({ kind: "transport" });
    await renderMenu();
    const sheet = await openPassword(user);
    await change(user, sheet);
    expect(changePassword).toHaveBeenCalledOnce();
    expect(getGame).toHaveBeenCalledOnce();
    expect(within(sheet).getByText(TRANSPORT)).toBeInTheDocument();
    expect(announce).toHaveBeenCalledExactlyOnceWith(TRANSPORT);
    expect(currentField(sheet)).toHaveValue("riktig hest");
    expect(newField(sheet)).toHaveValue("nytt passord");
    expect(currentField(sheet)).not.toHaveAttribute("aria-invalid");
    expect(changeSubmit(sheet)).not.toHaveAttribute("aria-disabled");
    expect(screen.getByRole("dialog", { name: "Endre passord" })).toBe(sheet);
    expect(replace).not.toHaveBeenCalled();
    expect(reset).not.toHaveBeenCalled();
  });

  it("an aborted change only unlocks", async () => {
    const user = userEvent.setup();
    changePassword.mockResolvedValue({ kind: "aborted" });
    await renderMenu();
    const sheet = await openPassword(user);
    await change(user, sheet);
    expect(announce).not.toHaveBeenCalled();
    expect(within(sheet).queryByText(TRANSPORT)).toBeNull();
    expect(changeSubmit(sheet)).not.toHaveAttribute("aria-disabled");
    expect(changeSubmit(sheet)).not.toHaveAttribute("aria-describedby");
    expect(within(sheet).queryByText(WAITING)).toBeNull();
    expect(passwordRow()).not.toHaveAttribute("aria-disabled");
    expect(screen.getByRole("dialog", { name: "Endre passord" })).toBe(sheet);
  });

  it("any other refusal shows the envelope's message in the sheet", async () => {
    const user = userEvent.setup();
    changePassword.mockResolvedValue(refused(409, "game_changed"));
    await renderMenu();
    const sheet = await openPassword(user);
    await change(user, sheet);
    expect(within(sheet).getByText("Melding fra serveren.")).toBeInTheDocument();
    expect(announce).toHaveBeenCalledExactlyOnceWith("Melding fra serveren.");
    expect(currentField(sheet)).not.toHaveAttribute("aria-invalid");
    expect(within(sheet).queryByText(WAITING)).toBeNull();
    expect(changeSubmit(sheet)).not.toHaveAttribute("aria-describedby");
  });

  it("a paused change (429, issue 246) shows the message and stays logged in", async () => {
    const user = userEvent.setup();
    changePassword.mockResolvedValue(refused(429, "rate_limited"));
    await renderMenu();
    const sheet = await openPassword(user);
    await change(user, sheet);
    expect(within(sheet).getByText("Melding fra serveren.")).toBeInTheDocument();
    expect(currentField(sheet)).not.toHaveAttribute("aria-invalid");
    expect(screen.getByRole("dialog", { name: "Endre passord" })).toBe(sheet);
    expect(replace).not.toHaveBeenCalled();
  });

  it("is single-flight: two presses send one request, and every row is locked", async () => {
    const user = userEvent.setup();
    let resolve: (value: ApiResult<undefined>) => void = () => {};
    changePassword.mockReturnValue(new Promise((r) => (resolve = r)));
    await renderMenu();
    const sheet = await openPassword(user);
    await change(user, sheet);
    expect(changeSubmit(sheet)).toHaveAttribute("aria-disabled", "true");
    expect(within(sheet).getByText(WAITING)).toBeVisible();
    expect(changeSubmit(sheet)).toHaveAccessibleDescription(WAITING);
    await user.click(changeSubmit(sheet));
    await user.type(newField(sheet), "{Enter}");
    expect(changePassword).toHaveBeenCalledOnce();

    await user.keyboard("{Escape}");
    for (const name of ["Logg ut", "Logg ut på alle enheter"]) {
      const row = screen.getByRole("button", { name });
      expect(row).toHaveAttribute("aria-disabled", "true");
      await user.click(row);
    }
    expect(passwordRow()).toHaveAttribute("aria-disabled", "true");
    expect(deleteRow()).toHaveAttribute("aria-disabled", "true");
    await user.click(deleteRow());
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(logOut).not.toHaveBeenCalled();
    expect(logOutEverywhere).not.toHaveBeenCalled();

    await act(async () => resolve(OK));
    expect(changePassword).toHaveBeenCalledOnce();
    expect(passwordRow()).not.toHaveAttribute("aria-disabled");
    expect(passwordRow()).not.toHaveAttribute("aria-describedby");
    expect(screen.queryByText(WAITING)).toBeNull();
  });

  it("can't be sent while a logout is pending, and a logout can't start during a change", async () => {
    const user = userEvent.setup();
    let resolve: (value: ApiResult<undefined>) => void = () => {};
    changePassword.mockReturnValue(new Promise((r) => (resolve = r)));
    await renderMenu();
    await change(user, await openPassword(user));
    await user.keyboard("{Escape}");
    await user.click(screen.getByRole("button", { name: "Logg ut" }));
    expect(logOut).not.toHaveBeenCalled();
    await act(async () => resolve(OK));

    let resolveLogout: (value: ApiResult<undefined>) => void = () => {};
    logOut.mockReturnValue(new Promise((r) => (resolveLogout = r)));
    await user.click(screen.getByRole("button", { name: "Logg ut" }));
    expect(logOut).toHaveBeenCalledOnce();
    await user.click(passwordRow());
    expect(screen.queryByRole("dialog")).toBeNull();
    await act(async () => resolveLogout(OK));
    expect(changePassword).toHaveBeenCalledOnce();
  });
});

describe("/meny: «Start et nytt liv» (Story 4.6)", () => {
  const newLifeRow = () => screen.getByRole("button", { name: "Start et nytt liv" });

  function holding(view: PlayerView) {
    gameStore.state = { ...EMPTY_STORE, envelope: envelope(view) };
  }

  async function openSheet(user: ReturnType<typeof userEvent.setup>) {
    await user.click(newLifeRow());
    return screen.getByRole("dialog", { name: "Starte et nytt liv?" });
  }

  it("is hidden with no life and during the setup steps", async () => {
    for (const view of [null, NONE_VIEW, AVATAR_VIEW, SETUP_VIEW]) {
      gameStore.state = view ? { ...EMPTY_STORE, envelope: envelope(view) } : EMPTY_STORE;
      const { unmount } = render(<MenuActions />);
      await act(async () => {});
      expect(screen.queryByRole("button", { name: "Start et nytt liv" })).toBeNull();
      unmount();
    }
  });

  it("comes after «Dette lagrer vi» on an active life, with the past icon, and opens a dialog", async () => {
    holding(HUB_VIEW);
    await renderMenu();
    const [first] = screen.getAllByRole("list");
    expect(
      within(first)
        .getAllByRole("listitem")
        .map((item) => item.textContent),
    ).toEqual([
      "Kallenavn Mak",
      "Endre passord",
      "Om tallene",
      "Dette lagrer vi",
      "Start et nytt liv",
    ]);
    expect(newLifeRow()).toHaveAttribute("aria-haspopup", "dialog");
    expect(newLifeRow().querySelector("[data-icon='past']")).not.toBeNull();
    expect(newLifeRow()).not.toHaveAttribute("aria-disabled");
  });

  it("asks first: the mockup's sheet, «Start på nytt» before «Avbryt», and «Avbryt» sends nothing", async () => {
    const user = userEvent.setup();
    holding(HUB_VIEW);
    await renderMenu();
    const sheet = await openSheet(user);
    expect(sheet).toHaveAccessibleDescription(
      "Livet du har nå, slettes og kan ikke hentes tilbake.",
    );
    expect(
      within(sheet)
        .getAllByRole("button")
        .map((button) => button.textContent)
        .filter((text) => text !== ""),
    ).toEqual(["Start på nytt", "Avbryt"]);
    await user.click(within(sheet).getByRole("button", { name: "Avbryt" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("«Start på nytt» ends the life early, reads «Lagrer …» while it saves, and goes to /hjem", async () => {
    const user = userEvent.setup();
    holding(HUB_VIEW);
    let resolve: (outcome: SendOutcome) => void = () => {};
    sendAction.mockImplementation((action) => {
      setGame({ pendingAction: { action, request: {} as never, stillTrying: false } });
      return new Promise((r) => (resolve = r));
    });
    await renderMenu();
    const sheet = await openSheet(user);
    await user.click(within(sheet).getByRole("button", { name: "Start på nytt" }));
    expect(sendAction).toHaveBeenCalledExactlyOnceWith({ type: "end_early" }, HUB_VIEW);
    const saving = within(sheet).getByRole("button", { name: "Lagrer …" });
    expect(saving).toHaveAttribute("aria-disabled", "true");
    await user.click(saving);
    expect(sendAction).toHaveBeenCalledOnce();
    // The sheet can't be closed while it saves.
    await user.keyboard("{Escape}");
    expect(screen.getByRole("dialog", { name: "Starte et nytt liv?" })).toBeInTheDocument();

    await act(async () => {
      setGame({ pendingAction: null });
      resolve("sent");
    });
    expect(replace).toHaveBeenCalledExactlyOnceWith("/hjem");
    expect(playAgain).not.toHaveBeenCalled();
  });

  it("a refusal keeps the sheet open with the client's line", async () => {
    const user = userEvent.setup();
    holding(HUB_VIEW);
    sendAction.mockImplementation(async () => {
      setGame({ chrome: "Spillet er over." });
      return "refused";
    });
    await renderMenu();
    const sheet = await openSheet(user);
    await user.click(within(sheet).getByRole("button", { name: "Start på nytt" }));
    expect(within(sheet).getByText("Spillet er over.")).toBeInTheDocument();
    expect(replace).not.toHaveBeenCalled();
  });

  it.each([
    ["completed", COMPLETED_VIEW],
    ["ended", { ...HUB_VIEW, status: "ended" as const }],
  ])("on a %s life only sets play again and goes to /hjem, with no sheet", async (_, view) => {
    const user = userEvent.setup();
    holding(view);
    await renderMenu();
    expect(newLifeRow()).not.toHaveAttribute("aria-haspopup");
    await user.click(newLifeRow());
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(playAgain).toHaveBeenCalledOnce();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/hjem");
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("closes the sheet once the held life is no longer active past setup, so it never sends twice", async () => {
    const user = userEvent.setup();
    holding(HUB_VIEW);
    await renderMenu();
    await openSheet(user);
    act(() => setGame({ envelope: envelope({ ...HUB_VIEW, status: "ended" }) }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("a logged-out outcome goes to the login page", async () => {
    const user = userEvent.setup();
    holding(HUB_VIEW);
    sendAction.mockResolvedValue("logged-out");
    await renderMenu();
    const sheet = await openSheet(user);
    await user.click(within(sheet).getByRole("button", { name: "Start på nytt" }));
    expect(replace).toHaveBeenCalledExactlyOnceWith("/logg-inn?utlogget=1");
  });

  // Review after merge (2026-12-10): a dropped end-early said nothing; the store's chrome
  // line has the reason.
  it("a dropped end-early keeps the sheet open with the client's line", async () => {
    const user = userEvent.setup();
    holding(HUB_VIEW);
    sendAction.mockImplementation(async () => {
      setGame({ chrome: "Spillet ble endret på en annen enhet." });
      return "dropped";
    });
    await renderMenu();
    const sheet = await openSheet(user);
    await user.click(within(sheet).getByRole("button", { name: "Start på nytt" }));
    expect(within(sheet).getByText("Spillet ble endret på en annen enhet.")).toBeInTheDocument();
    expect(replace).not.toHaveBeenCalled();
  });

  it("a dropped end-early whose life ended elsewhere closes the sheet, and the status line says why", async () => {
    const user = userEvent.setup();
    holding(HUB_VIEW);
    sendAction.mockImplementation(async () => {
      setGame({
        envelope: envelope({ ...HUB_VIEW, status: "ended" }),
        chrome: "Spillet ble endret på en annen enhet.",
      });
      return "dropped";
    });
    await renderMenu();
    const sheet = await openSheet(user);
    await user.click(within(sheet).getByRole("button", { name: "Start på nytt" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    // The menu's status line, outside the closed sheet.
    const lines = screen.getAllByText("Spillet ble endret på en annen enhet.");
    expect(lines.filter((line) => line.closest("dialog") === null)).toHaveLength(1);
    expect(replace).not.toHaveBeenCalled();
  });

  // Review of #380: a dropped end-early with no chrome line (recap raised, or the check
  // couldn't reach the server) has nothing to say, so the sheet closes as before.
  it("a dropped end-early with no line closes the sheet", async () => {
    const user = userEvent.setup();
    holding(HUB_VIEW);
    sendAction.mockResolvedValue("dropped");
    await renderMenu();
    const sheet = await openSheet(user);
    await user.click(within(sheet).getByRole("button", { name: "Start på nytt" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(replace).not.toHaveBeenCalled();
  });

  // Review of #380: the moved line belongs to the life that failed; a new life drops it.
  it("the status line drops the failed life's line once another life is in view", async () => {
    const user = userEvent.setup();
    holding(HUB_VIEW);
    sendAction.mockImplementation(async () => {
      setGame({
        envelope: envelope({ ...HUB_VIEW, status: "ended" }),
        chrome: "Spillet ble endret på en annen enhet.",
      });
      return "dropped";
    });
    await renderMenu();
    const sheet = await openSheet(user);
    await user.click(within(sheet).getByRole("button", { name: "Start på nytt" }));
    const outside = () =>
      screen
        .queryAllByText("Spillet ble endret på en annen enhet.")
        .filter((line) => line.closest("dialog") === null);
    expect(outside()).toHaveLength(1);
    act(() => setGame({ envelope: envelope({ ...SETUP_VIEW, playthrough_id: "another-life" }) }));
    expect(outside()).toHaveLength(0);
  });

  // Review after merge (2026-12-10): the sheet was only hidden while `newLifeOpen` stayed
  // true, so it came back by itself once a life was active past setup again.
  it("a sheet closed by the life changing doesn't open by itself when a life is active again", async () => {
    const user = userEvent.setup();
    holding(HUB_VIEW);
    await renderMenu();
    await openSheet(user);
    act(() => setGame({ envelope: envelope({ ...HUB_VIEW, status: "ended" }) }));
    expect(screen.queryByRole("dialog")).toBeNull();
    act(() => setGame({ envelope: envelope(SETUP_VIEW) }));
    act(() => setGame({ envelope: envelope(HUB_VIEW) }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("still trying, the button says so and «Prøv igjen» retries now", async () => {
    const user = userEvent.setup();
    holding(HUB_VIEW);
    sendAction.mockImplementation((action) => {
      setGame({ pendingAction: { action, request: {} as never, stillTrying: false } });
      return new Promise(() => {});
    });
    await renderMenu();
    const sheet = await openSheet(user);
    await user.click(within(sheet).getByRole("button", { name: "Start på nytt" }));
    act(() =>
      setGame({
        pendingAction: { action: { type: "end_early" }, request: {} as never, stillTrying: true },
      }),
    );
    expect(within(sheet).getByRole("button", { name: "Prøver fortsatt …" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    await user.click(within(sheet).getByRole("button", { name: "Prøv igjen" }));
    expect(retryNow).toHaveBeenCalledOnce();
  });

  it("never shows a chrome line that was in the store before the sheet opened", async () => {
    const user = userEvent.setup();
    holding(HUB_VIEW);
    gameStore.state = { ...gameStore.state, chrome: "En gammel linje." };
    await renderMenu();
    const sheet = await openSheet(user);
    expect(within(sheet).queryByText("En gammel linje.")).toBeNull();
  });

  it("on a completed life works offline: it sends nothing", async () => {
    const user = userEvent.setup();
    holding(COMPLETED_VIEW);
    gameStore.state = { ...gameStore.state, offline: true };
    await renderMenu();
    expect(newLifeRow()).not.toHaveAttribute("aria-disabled");
    await user.click(newLifeRow());
    expect(playAgain).toHaveBeenCalledOnce();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/hjem");
  });

  it("is locked while offline, and the status line says why", async () => {
    const user = userEvent.setup();
    holding(HUB_VIEW);
    gameStore.state = { ...gameStore.state, offline: true };
    await renderMenu();
    expect(newLifeRow()).toHaveAttribute("aria-disabled", "true");
    expect(newLifeRow()).toHaveAccessibleDescription(
      "Ingen nett. Du kan se, men ikke velge, før du er på nett igjen.",
    );
    await user.click(newLifeRow());
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("is locked while a game action or a logout is out", async () => {
    const user = userEvent.setup();
    holding(COMPLETED_VIEW);
    gameStore.state = {
      ...gameStore.state,
      pendingAction: { action: { type: "end_early" }, request: {} as never, stillTrying: false },
    };
    await renderMenu();
    expect(newLifeRow()).toHaveAttribute("aria-disabled", "true");
    expect(newLifeRow()).toHaveAccessibleDescription(WAITING);
    await user.click(newLifeRow());
    expect(playAgain).not.toHaveBeenCalled();

    act(() => setGame({ pendingAction: null }));
    logOut.mockReturnValue(new Promise(() => {}));
    await user.click(screen.getByRole("button", { name: "Logg ut" }));
    expect(newLifeRow()).toHaveAttribute("aria-disabled", "true");
    await user.click(newLifeRow());
    expect(playAgain).not.toHaveBeenCalled();
  });
});
