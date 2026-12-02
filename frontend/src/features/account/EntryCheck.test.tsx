import { act, render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ApiResult, GameView } from "@/shared/api/client";
import { EntryCheck } from "./EntryCheck";
import { LogInForm } from "./LogInForm";
import { SignUpForm } from "./SignUpForm";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

// getGame honours its signal like the real client: an aborted check answers `aborted`.
const answers: ((result: ApiResult<GameView>) => void)[] = [];
const getGame = vi.fn(
  (signal?: AbortSignal) =>
    new Promise<ApiResult<GameView>>((resolve) => {
      answers.push((result) => resolve(signal?.aborted ? { kind: "aborted" } : result));
    }),
);
const logIn = vi.fn<() => Promise<ApiResult<undefined>>>();
vi.mock("@/shared/api/client", () => ({
  getGame: (signal?: AbortSignal) => getGame(signal),
  logIn: () => logIn(),
  signUp: vi.fn(),
}));
vi.mock("@/shared/api/reset", () => ({ reset: vi.fn() }));

beforeEach(() => {
  replace.mockReset();
  getGame.mockClear();
  logIn.mockReset();
  answers.length = 0;
});

async function answer(result: ApiResult<GameView>) {
  await act(async () => answers.at(-1)!(result));
}

describe("the entry check", () => {
  it("asks GET /api/game once, and a 200 replaces the route with /hjem", async () => {
    render(<EntryCheck />);
    expect(getGame).toHaveBeenCalledOnce();
    expect(getGame.mock.calls[0][0]).toBeInstanceOf(AbortSignal);
    await answer({ kind: "ok", data: { status: "none", nickname: "Mak" } });
    expect(replace).toHaveBeenCalledExactlyOnceWith("/hjem");
  });

  it.each<[string, ApiResult<GameView>]>([
    [
      "a 401",
      { kind: "refused", status: 401, error: { code: "not_logged_in", message: "", state: null } },
    ],
    ["a transport failure", { kind: "transport" }],
  ])("stays on %s, with no retry", async (_, result) => {
    render(<EntryCheck />);
    await answer(result);
    expect(replace).not.toHaveBeenCalled();
    expect(getGame).toHaveBeenCalledOnce();
  });

  it("is cancelled when the login form is submitted, and its late 200 does nothing", async () => {
    const user = userEvent.setup();
    logIn.mockReturnValue(new Promise(() => {}));
    const { getByLabelText, getByRole } = render(
      <>
        <EntryCheck />
        <LogInForm />
      </>,
    );
    const check = getGame.mock.calls[0][0]!;
    await user.type(getByLabelText("E-post"), "ola@eks.no");
    await user.type(getByLabelText("Passord"), "hemmelig1");
    await user.click(getByRole("button", { name: "Logg inn" }));

    expect(check.aborted).toBe(true);
    await answer({ kind: "ok", data: { status: "none", nickname: "Mak" } });
    expect(replace).not.toHaveBeenCalled();
  });

  it("is cancelled when the sign-up form is submitted", async () => {
    const user = userEvent.setup();
    const { getByLabelText, getByRole } = render(
      <>
        <EntryCheck />
        <SignUpForm />
      </>,
    );
    const check = getGame.mock.calls[0][0]!;
    await user.type(getByLabelText("E-post"), "ola@eks.no");
    await user.type(getByLabelText("Passord"), "hemmelig1");
    await user.type(getByLabelText("Hva skal vi kalle deg?"), "Mak");
    await user.click(getByRole("button", { name: "Fortsett" }));

    expect(check.aborted).toBe(true);
    await answer({ kind: "ok", data: { status: "none", nickname: "Mak" } });
    expect(replace).not.toHaveBeenCalled();
  });
});
