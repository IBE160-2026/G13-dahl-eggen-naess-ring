import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ApiResult, GameApiResult } from "@/shared/api/client";
import { NONE_ENVELOPE } from "@/shared/test/fixtures/envelopes";
import { NewPasswordForm, tokenFromHash } from "./NewPasswordForm";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

const completeReset = vi.fn<(body: unknown) => Promise<ApiResult<undefined>>>();
const getGame = vi.fn<() => Promise<GameApiResult>>();
vi.mock("@/shared/api/client", () => ({
  completeReset: (body: unknown) => completeReset(body),
  getGame: () => getGame(),
}));

const reset = vi.fn<(options?: { recap?: boolean }) => void>();
vi.mock("@/shared/api/reset", () => ({
  reset: (options?: { recap?: boolean }) => reset(options),
}));

const announce = vi.fn();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({ announce: (m: string) => announce(m) }));

const TOKEN = "abc_DEF-123";

beforeEach(() => {
  for (const mock of [replace, completeReset, getGame, reset, announce]) mock.mockReset();
  window.history.replaceState(null, "", `/nytt-passord#token=${TOKEN}`);
});

afterEach(() => {
  window.history.replaceState(null, "", "/");
});

function gone(resetBy: "email" | "team"): ApiResult<undefined> {
  return {
    kind: "refused",
    status: 410,
    error: {
      code: "reset_link_invalid",
      message: "Lenken virker ikke lenger.",
      state: null,
      reset_by: resetBy,
    },
  };
}

async function typeAndSave(user: ReturnType<typeof userEvent.setup>, password = "nytt passord") {
  await user.type(screen.getByLabelText("Nytt passord"), password);
  await user.click(screen.getByRole("button", { name: "Lagre passordet" }));
}

describe("tokenFromHash", () => {
  it.each([
    ["#token=abc", "abc"],
    ["#token=a-b_c&x=1", "a-b_c"],
    ["", null],
    ["#", null],
    ["#token=", null],
    ["#other=abc", null],
  ])("%s gives %s", (hash, expected) => {
    expect(tokenFromHash(hash)).toBe(expected);
  });
});

describe("NewPasswordForm: the link", () => {
  it("reads the token, strips the fragment and fetches nothing on load", () => {
    render(<NewPasswordForm />);
    expect(window.location.hash).toBe("");
    expect(window.location.pathname).toBe("/nytt-passord");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Lag nytt passord");
    const field = screen.getByLabelText("Nytt passord");
    expect(field).toHaveAttribute("type", "password");
    expect(field).toHaveAttribute("autocomplete", "new-password");
    expect(field).toBeRequired();
    expect(completeReset).not.toHaveBeenCalled();
    expect(getGame).not.toHaveBeenCalled();
  });

  it("without a token shows only that the link is incomplete", () => {
    window.history.replaceState(null, "", "/nytt-passord");
    render(<NewPasswordForm />);
    expect(
      screen.getByText("Lenken er ikke hel. Åpne lenken på nytt fra meldingen du fikk."),
    ).toBeInTheDocument();
    expect(screen.queryByLabelText("Nytt passord")).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
  });
});

describe("NewPasswordForm: saving", () => {
  it("sends the token once, then resets, announces and goes to /hjem", async () => {
    const user = userEvent.setup();
    completeReset.mockResolvedValue({ kind: "ok", data: undefined });
    render(<NewPasswordForm />);
    await typeAndSave(user);

    expect(completeReset).toHaveBeenCalledExactlyOnceWith({
      token: TOKEN,
      password: "nytt passord",
    });
    // A completed reset logs in, so the game opens on the recap (Story 4.3).
    expect(reset).toHaveBeenCalledExactlyOnceWith({ recap: true });
    expect(announce).toHaveBeenCalledExactlyOnceWith("Passordet er endret.");
    expect(replace).toHaveBeenCalledExactlyOnceWith("/hjem");
    expect(reset.mock.invocationCallOrder[0]).toBeLessThan(replace.mock.invocationCallOrder[0]);
    // reset() empties the live region (Story 2.10), so the confirmation must come after it.
    expect(reset.mock.invocationCallOrder[0]).toBeLessThan(announce.mock.invocationCallOrder[0]);
  });

  it("is single-flight: a second press while pending sends nothing", async () => {
    const user = userEvent.setup();
    let resolve: (value: ApiResult<undefined>) => void = () => {};
    completeReset.mockReturnValue(new Promise((r) => (resolve = r)));
    render(<NewPasswordForm />);
    await typeAndSave(user);

    const submit = screen.getByRole("button", { name: "Lagre passordet" });
    expect(submit).toHaveAttribute("aria-disabled", "true");
    await user.click(submit);
    await user.dblClick(submit);
    expect(completeReset).toHaveBeenCalledOnce();

    await act(async () => resolve({ kind: "ok", data: undefined }));
    expect(replace).toHaveBeenCalledExactlyOnceWith("/hjem");
  });
});

describe("NewPasswordForm: refusals", () => {
  it("a gone link with reset_by email says so, focused, with a link to a new one", async () => {
    const user = userEvent.setup();
    completeReset.mockResolvedValue(gone("email"));
    render(<NewPasswordForm />);
    await typeAndSave(user);

    const message = screen.getByText(
      "Lenken virker ikke lenger. Den er brukt, for gammel eller byttet ut med en nyere lenke.",
    );
    expect(message).toHaveFocus();
    expect(screen.getByRole("link", { name: "Få en ny lenke" })).toHaveAttribute(
      "href",
      "/glemt-passord",
    );
    expect(screen.queryByLabelText("Nytt passord")).toBeNull();
    expect(replace).not.toHaveBeenCalled();
    expect(reset).not.toHaveBeenCalled();
  });

  it("a gone link with reset_by team points to the team, with no link", async () => {
    const user = userEvent.setup();
    completeReset.mockResolvedValue(gone("team"));
    render(<NewPasswordForm />);
    await typeAndSave(user);

    const message = screen.getByText(
      "Lenken virker ikke lenger. Ta kontakt med teamet for ny lenke.",
    );
    expect(message).toHaveFocus();
    expect(screen.queryByRole("link", { name: "Få en ny lenke" })).toBeNull();
  });

  it.each([
    ["too_short", "Passordet må ha minst 8 tegn."],
    ["too_long", "Passordet kan ha høyst 128 tegn."],
  ] as const)("a 422 %s marks the field and focuses it", async (code, text) => {
    const user = userEvent.setup();
    completeReset.mockResolvedValue({
      kind: "refused",
      status: 422,
      error: {
        code: "invalid_input",
        message: "Noe i forespørselen mangler eller er feil.",
        state: null,
        fields: [{ field: "password", code }],
      },
    });
    render(<NewPasswordForm />);
    await typeAndSave(user, "kort");

    const field = screen.getByLabelText("Nytt passord");
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(field).toHaveAccessibleDescription(`Minst 8 tegn. ${text}`);
    expect(field).toHaveFocus();
    expect(screen.getByRole("button", { name: "Lagre passordet" })).not.toHaveAttribute(
      "aria-disabled",
    );
  });

  it("a 410 without reset_by falls back to the email text and its link", async () => {
    const user = userEvent.setup();
    const result = gone("email");
    if (result.kind === "refused") delete result.error.reset_by;
    completeReset.mockResolvedValue(result);
    render(<NewPasswordForm />);
    await typeAndSave(user);

    expect(
      screen.getByText(
        "Lenken virker ikke lenger. Den er brukt, for gammel eller byttet ut med en nyere lenke.",
      ),
    ).toHaveFocus();
    expect(screen.getByRole("link", { name: "Få en ny lenke" })).toBeInTheDocument();
  });

  it("another refusal shows the envelope's message and keeps the form", async () => {
    const user = userEvent.setup();
    completeReset.mockResolvedValue({
      kind: "refused",
      status: 500,
      error: { code: "internal_error", message: "Noe gikk galt hos oss.", state: null },
    });
    render(<NewPasswordForm />);
    await typeAndSave(user);

    expect(screen.getByText("Noe gikk galt hos oss.")).toBeInTheDocument();
    expect(announce).toHaveBeenCalledWith("Noe gikk galt hos oss.");
    expect(screen.getByLabelText("Nytt passord")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Lagre passordet" })).not.toHaveAttribute(
      "aria-disabled",
    );
    expect(replace).not.toHaveBeenCalled();
    expect(reset).not.toHaveBeenCalled();
  });

  it("an aborted request shows nothing and frees the button", async () => {
    const user = userEvent.setup();
    completeReset.mockResolvedValue({ kind: "aborted" });
    render(<NewPasswordForm />);
    await typeAndSave(user);

    expect(announce).not.toHaveBeenCalled();
    expect(getGame).not.toHaveBeenCalled();
    expect(replace).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Lagre passordet" })).not.toHaveAttribute(
      "aria-disabled",
    );
  });
});

describe("NewPasswordForm: a lost response", () => {
  it("asks GET /api/game once, and a 200 means the reset worked", async () => {
    const user = userEvent.setup();
    completeReset.mockResolvedValue({ kind: "transport" });
    getGame.mockResolvedValue({ kind: "ok", data: NONE_ENVELOPE });
    render(<NewPasswordForm />);
    await typeAndSave(user);

    expect(completeReset).toHaveBeenCalledOnce();
    expect(getGame).toHaveBeenCalledOnce();
    expect(reset).toHaveBeenCalledOnce();
    expect(announce).toHaveBeenCalledWith("Passordet er endret.");
    expect(replace).toHaveBeenCalledExactlyOnceWith("/hjem");
  });

  it("otherwise shows the transport message and sends nothing more", async () => {
    const user = userEvent.setup();
    completeReset.mockResolvedValue({ kind: "transport" });
    getGame.mockResolvedValue({
      kind: "refused",
      status: 401,
      error: { code: "not_logged_in", message: "", state: null },
    });
    render(<NewPasswordForm />);
    await typeAndSave(user);

    expect(
      screen.getByText("Fikk ikke kontakt med LifeMode. Sjekk nettet og prøv igjen."),
    ).toBeInTheDocument();
    expect(completeReset).toHaveBeenCalledOnce();
    expect(getGame).toHaveBeenCalledOnce();
    expect(replace).not.toHaveBeenCalled();
  });
});
