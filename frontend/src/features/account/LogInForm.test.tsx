import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ApiResult, GameApiResult } from "@/shared/api/client";
import { NONE_ENVELOPE } from "@/shared/test/fixtures/envelopes";
import { LogInForm } from "./LogInForm";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

const logIn = vi.fn<(body: unknown) => Promise<ApiResult<undefined>>>();
const getGame = vi.fn<() => Promise<GameApiResult>>();
vi.mock("@/shared/api/client", () => ({
  logIn: (body: unknown) => logIn(body),
  getGame: () => getGame(),
}));

const reset = vi.fn<(options?: { recap?: boolean }) => void>();
vi.mock("@/shared/api/reset", () => ({
  reset: (options?: { recap?: boolean }) => reset(options),
}));

const cancelEntryCheck = vi.fn();
vi.mock("./entryCheckRequest", () => ({ cancelEntryCheck: () => cancelEntryCheck() }));

const announce = vi.fn();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({ announce: (m: string) => announce(m) }));

beforeEach(() => {
  for (const mock of [replace, logIn, getGame, reset, cancelEntryCheck, announce]) {
    mock.mockReset();
  }
});

function refused(status: number, code: string, message = "Server message.") {
  return {
    kind: "refused",
    status,
    error: { code, message, state: null, fields: [] },
  } as ApiResult<undefined>;
}

async function fillAndSubmit(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText("E-post"), "Ola@Eksempel.no");
  await user.type(screen.getByLabelText("Passord"), "hemmelig1");
  await user.click(screen.getByRole("button", { name: "Logg inn" }));
}

describe("LogInForm: the form", () => {
  it("shows the fields with autocomplete, native checks only and both links", () => {
    render(<LogInForm />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Logg inn");

    const email = screen.getByLabelText("E-post");
    expect(email).toHaveAttribute("type", "email");
    expect(email).toHaveAttribute("autocomplete", "email");
    expect(email).toBeRequired();
    const password = screen.getByLabelText("Passord");
    expect(password).toHaveAttribute("type", "password");
    expect(password).toHaveAttribute("autocomplete", "current-password");
    expect(password).toBeRequired();
    for (const input of [email, password]) {
      for (const attribute of ["maxlength", "minlength", "pattern"]) {
        expect(input).not.toHaveAttribute(attribute);
      }
      expect(input).not.toHaveAttribute("aria-invalid");
    }
    expect(screen.getByLabelText("Forbli innlogget på denne enheten")).not.toBeChecked();
    expect(screen.getByRole("link", { name: "Glemt passordet?" })).toHaveAttribute(
      "href",
      "/glemt-passord",
    );
    expect(screen.getByRole("link", { name: "Ny her? Lag bruker" })).toHaveAttribute(
      "href",
      "/ny-bruker",
    );
    expect(screen.queryByText("Du ble logget ut. Logg inn igjen for å spille videre.")).toBeNull();
  });

  it("says the player was logged out, above the form, after ?utlogget=1", () => {
    const { container } = render(<LogInForm loggedOut />);
    const note = screen.getByText("Du ble logget ut. Logg inn igjen for å spille videre.");
    const form = container.querySelector("form")!;
    expect(note.compareDocumentPosition(form) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
});

describe("LogInForm: logging in", () => {
  it("logs in, then resets the client for the recap before going to /hjem", async () => {
    const user = userEvent.setup();
    logIn.mockResolvedValue({ kind: "ok", data: undefined });
    render(<LogInForm />);
    await user.click(screen.getByLabelText("Forbli innlogget på denne enheten"));
    await fillAndSubmit(user);

    expect(cancelEntryCheck).toHaveBeenCalledOnce();
    expect(logIn).toHaveBeenCalledExactlyOnceWith({
      email: "Ola@Eksempel.no",
      password: "hemmelig1",
      stay_logged_in: true,
    });
    // The first envelope after it raises the recap (Story 4.3).
    expect(reset).toHaveBeenCalledExactlyOnceWith({ recap: true });
    expect(replace).toHaveBeenCalledExactlyOnceWith("/hjem");
    expect(reset.mock.invocationCallOrder[0]).toBeLessThan(replace.mock.invocationCallOrder[0]);
  });

  it("is single-flight: a second press while pending sends nothing", async () => {
    const user = userEvent.setup();
    let resolve: (value: ApiResult<undefined>) => void = () => {};
    logIn.mockReturnValue(new Promise((r) => (resolve = r)));
    render(<LogInForm />);
    await fillAndSubmit(user);

    const submit = screen.getByRole("button", { name: "Logg inn" });
    expect(submit).toHaveAttribute("aria-disabled", "true");
    await user.click(submit);
    await user.dblClick(submit);
    expect(logIn).toHaveBeenCalledOnce();

    await act(async () => resolve({ kind: "ok", data: undefined }));
    expect(replace).toHaveBeenCalledExactlyOnceWith("/hjem");
  });
});

describe("LogInForm: refusals", () => {
  it("shows a failed login once for both fields, keeps the email and clears the password", async () => {
    const user = userEvent.setup();
    logIn.mockResolvedValue(refused(401, "login_failed"));
    render(<LogInForm />);
    await fillAndSubmit(user);

    const email = screen.getByLabelText("E-post");
    const password = screen.getByLabelText("Passord");
    expect(screen.getAllByText("Feil e-post eller passord.")).toHaveLength(1);
    for (const input of [email, password]) {
      expect(input).toHaveAttribute("aria-invalid", "true");
      expect(input).toHaveAccessibleDescription("Feil e-post eller passord.");
    }
    expect(email).toHaveFocus();
    expect(email).toHaveValue("Ola@Eksempel.no");
    expect(password).toHaveValue("");
    expect(screen.getByRole("button", { name: "Logg inn" })).not.toHaveAttribute("aria-disabled");
    expect(replace).not.toHaveBeenCalled();
    expect(reset).not.toHaveBeenCalled();
  });

  it("says logins are paused on a 429, without marking the fields", async () => {
    const user = userEvent.setup();
    logIn.mockResolvedValue(refused(429, "rate_limited"));
    render(<LogInForm />);
    await fillAndSubmit(user);
    expect(screen.getByText("Prøv igjen om en stund, eller lag nytt passord.")).toBeInTheDocument();
    expect(announce).toHaveBeenCalledWith("Prøv igjen om en stund, eller lag nytt passord.");
    expect(screen.getByLabelText("E-post")).not.toHaveAttribute("aria-invalid");
  });

  it("shows the envelope's message for any other refusal", async () => {
    const user = userEvent.setup();
    logIn.mockResolvedValue(refused(422, "invalid_input", "Noe i forespørselen mangler."));
    render(<LogInForm />);
    await fillAndSubmit(user);
    expect(screen.getByText("Noe i forespørselen mangler.")).toBeInTheDocument();
  });
});

describe("LogInForm: a lost response", () => {
  it("asks GET /api/game once, and a 200 means the login worked", async () => {
    const user = userEvent.setup();
    logIn.mockResolvedValue({ kind: "transport" });
    getGame.mockResolvedValue({ kind: "ok", data: NONE_ENVELOPE });
    render(<LogInForm />);
    await fillAndSubmit(user);

    expect(logIn).toHaveBeenCalledOnce();
    expect(getGame).toHaveBeenCalledOnce();
    expect(reset).toHaveBeenCalledExactlyOnceWith({ recap: true });
    expect(replace).toHaveBeenCalledExactlyOnceWith("/hjem");
  });

  it("otherwise shows the transport message and sends nothing more", async () => {
    const user = userEvent.setup();
    logIn.mockResolvedValue({ kind: "transport" });
    getGame.mockResolvedValue({
      kind: "refused",
      status: 401,
      error: { code: "not_logged_in", message: "", state: null },
    });
    render(<LogInForm />);
    await fillAndSubmit(user);

    expect(
      screen.getByText("Fikk ikke kontakt med LifeMode. Sjekk nettet og prøv igjen."),
    ).toBeInTheDocument();
    expect(logIn).toHaveBeenCalledOnce();
    expect(getGame).toHaveBeenCalledOnce();
    expect(replace).not.toHaveBeenCalled();
  });
});
