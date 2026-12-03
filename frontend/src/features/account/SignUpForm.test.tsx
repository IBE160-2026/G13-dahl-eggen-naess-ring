import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ApiResult, GameApiResult } from "@/shared/api/client";
import { NONE_ENVELOPE } from "@/shared/test/fixtures/envelopes";
import { PRIVACY_ITEMS } from "./privacy";
import { SignUpForm } from "./SignUpForm";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

const signUp = vi.fn<() => Promise<ApiResult<undefined>>>();
const getGame = vi.fn<() => Promise<GameApiResult>>();
vi.mock("@/shared/api/client", () => ({
  signUp: (...args: unknown[]) => signUp(...(args as [])),
  getGame: () => getGame(),
}));

const reset = vi.fn();
vi.mock("@/shared/api/reset", () => ({ reset: () => reset() }));

beforeEach(() => {
  replace.mockReset();
  signUp.mockReset();
  getGame.mockReset();
  reset.mockReset();
});

function refused(status: number, code: string, fields?: { field: string; code: string }[]) {
  return {
    kind: "refused",
    status,
    error: { code, message: "Server message.", state: null, fields },
  } as ApiResult<undefined>;
}

async function fillAndContinue(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText("E-post"), "Ola@Eksempel.no");
  await user.type(screen.getByLabelText("Passord"), "hemmelig1");
  await user.type(screen.getByLabelText("Hva skal vi kalle deg?"), "Mak");
  await user.click(screen.getByRole("button", { name: "Fortsett" }));
}

describe("SignUpForm: the form", () => {
  it("shows the fields with autocomplete and native checks only", () => {
    render(<SignUpForm />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Lag bruker");

    const email = screen.getByLabelText("E-post");
    expect(email).toHaveAttribute("type", "email");
    expect(email).toHaveAttribute("autocomplete", "email");
    expect(email).toBeRequired();

    const password = screen.getByLabelText("Passord");
    expect(password).toHaveAttribute("type", "password");
    expect(password).toHaveAttribute("autocomplete", "new-password");
    expect(password).toHaveAccessibleDescription("Minst 8 tegn.");

    const nickname = screen.getByLabelText("Hva skal vi kalle deg?");
    expect(nickname).toHaveAttribute("autocomplete", "nickname");
    expect(nickname).toHaveAccessibleDescription(
      "2–16 tegn. Trenger ikke være ditt ekte navn. Bare du ser det.",
    );

    for (const input of [email, password, nickname]) {
      for (const attribute of ["maxlength", "minlength", "pattern"]) {
        expect(input).not.toHaveAttribute(attribute);
      }
    }
    expect(screen.getByLabelText("Forbli innlogget på denne enheten")).not.toBeChecked();
    expect(screen.getByRole("link", { name: "Har du bruker? Logg inn" })).toHaveAttribute(
      "href",
      "/logg-inn",
    );
  });

  it("shows the short player information above «Fortsett», from the one source", () => {
    render(<SignUpForm />);
    const box = screen.getByRole("region", { name: "Dette lagrer vi" });
    for (const item of PRIVACY_ITEMS) {
      expect(within(box).getByText(item.short)).toBeInTheDocument();
    }
    expect(within(box).getByRole("link", { name: /personvern/i })).toHaveAttribute(
      "href",
      "/personvern",
    );
    const submit = screen.getByRole("button", { name: "Fortsett" });
    expect(box.compareDocumentPosition(submit) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("previews the nickname as typed, trimmed, and «…» when empty", async () => {
    const user = userEvent.setup();
    const { container } = render(<SignUpForm />);
    const preview = container.querySelector('[aria-hidden="true"]')!;
    expect(preview).toHaveTextContent("Slik ser det ut i spillet");
    expect(preview).toHaveTextContent("Hei …! Konsert lørdag? Billetten er 750 kr.");
    await user.type(screen.getByLabelText("Hva skal vi kalle deg?"), "  Mak ");
    expect(preview).toHaveTextContent("Hei Mak! Konsert lørdag?");
  });
});

describe("SignUpForm: the email check step", () => {
  it("shows the address back with focus on its heading, and «Endre e-post» keeps every value", async () => {
    const user = userEvent.setup();
    render(<SignUpForm />);
    await user.click(screen.getByLabelText("Forbli innlogget på denne enheten"));
    await fillAndContinue(user);

    const heading = screen.getByRole("heading", { level: 1 });
    expect(heading).toHaveTextContent("Sjekk at e-posten er riktig");
    expect(heading).toHaveFocus();
    expect(screen.getByText("Ola@Eksempel.no")).toBeInTheDocument();
    expect(signUp).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "Endre e-post" }));
    expect(screen.getByLabelText("E-post")).toHaveValue("Ola@Eksempel.no");
    expect(screen.getByLabelText("E-post")).toHaveFocus();
    expect(screen.getByLabelText("Passord")).toHaveValue("hemmelig1");
    expect(screen.getByLabelText("Hva skal vi kalle deg?")).toHaveValue("Mak");
    expect(screen.getByLabelText("Forbli innlogget på denne enheten")).toBeChecked();
  });

  it("creates the user, then resets the store before going to /hjem", async () => {
    const user = userEvent.setup();
    signUp.mockResolvedValue({ kind: "ok", data: undefined });
    render(<SignUpForm />);
    await fillAndContinue(user);
    await user.click(screen.getByRole("button", { name: "Lag bruker" }));

    expect(signUp).toHaveBeenCalledExactlyOnceWith({
      email: "Ola@Eksempel.no",
      password: "hemmelig1",
      nickname: "Mak",
      stay_logged_in: false,
    });
    expect(replace).toHaveBeenCalledExactlyOnceWith("/hjem");
    expect(reset).toHaveBeenCalledOnce();
    expect(reset.mock.invocationCallOrder[0]).toBeLessThan(replace.mock.invocationCallOrder[0]);
  });

  it("sends stay_logged_in: true when «Forbli innlogget» is ticked", async () => {
    const user = userEvent.setup();
    signUp.mockResolvedValue({ kind: "ok", data: undefined });
    render(<SignUpForm />);
    await user.click(screen.getByLabelText("Forbli innlogget på denne enheten"));
    await fillAndContinue(user);
    await user.click(screen.getByRole("button", { name: "Lag bruker" }));

    expect(signUp).toHaveBeenCalledExactlyOnceWith({
      email: "Ola@Eksempel.no",
      password: "hemmelig1",
      nickname: "Mak",
      stay_logged_in: true,
    });
  });

  it("is single-flight: a second press while pending sends nothing", async () => {
    const user = userEvent.setup();
    let resolve: (value: ApiResult<undefined>) => void = () => {};
    signUp.mockReturnValue(new Promise((r) => (resolve = r)));
    render(<SignUpForm />);
    await fillAndContinue(user);

    const confirm = screen.getByRole("button", { name: "Lag bruker" });
    await user.click(confirm);
    expect(confirm).toHaveAttribute("aria-disabled", "true");
    await user.click(confirm);
    await user.dblClick(confirm);
    expect(signUp).toHaveBeenCalledOnce();

    await act(async () => resolve({ kind: "ok", data: undefined }));
    expect(replace).toHaveBeenCalledExactlyOnceWith("/hjem");
  });
});

describe("SignUpForm: refusals", () => {
  it("shows every field error at once, linked after the hint, with focus on the first", async () => {
    const user = userEvent.setup();
    signUp.mockResolvedValue(
      refused(422, "invalid_input", [
        { field: "email", code: "invalid_email" },
        { field: "password", code: "too_short" },
        { field: "nickname", code: "invalid_chars" },
      ]),
    );
    render(<SignUpForm />);
    await fillAndContinue(user);
    await user.click(screen.getByRole("button", { name: "Lag bruker" }));

    const email = screen.getByLabelText("E-post");
    const password = screen.getByLabelText("Passord");
    const nickname = screen.getByLabelText("Hva skal vi kalle deg?");
    expect(email).toHaveFocus();
    for (const input of [email, password, nickname]) {
      expect(input).toHaveAttribute("aria-invalid", "true");
    }
    expect(email).toHaveAccessibleDescription("Skriv en hel e-postadresse, som navn@eksempel.no.");
    expect(password).toHaveAccessibleDescription("Minst 8 tegn. Passordet må ha minst 8 tegn.");
    expect(nickname).toHaveAccessibleDescription(
      "2–16 tegn. Trenger ikke være ditt ekte navn. Bare du ser det. " +
        "Bruk bare bokstaver, tall, mellomrom og bindestrek.",
    );
    expect(password).toHaveValue("hemmelig1");
    expect(replace).not.toHaveBeenCalled();
  });

  it.each([
    ["password", "too_long", "Passordet kan ha høyst 128 tegn."],
    ["nickname", "too_short", "Kallenavnet må ha minst 2 tegn."],
    ["nickname", "too_long", "Kallenavnet kan ha høyst 16 tegn."],
  ])("words %s %s as in EXPERIENCE", async (field, code, message) => {
    const user = userEvent.setup();
    signUp.mockResolvedValue(refused(422, "invalid_input", [{ field, code }]));
    render(<SignUpForm />);
    await fillAndContinue(user);
    await user.click(screen.getByRole("button", { name: "Lag bruker" }));
    expect(screen.getByText(message)).toBeInTheDocument();
    const label = field === "password" ? "Passord" : "Hva skal vi kalle deg?";
    expect(screen.getByLabelText(label)).toHaveFocus();
  });

  it("marks the email in use, with links to log in and to a new password", async () => {
    const user = userEvent.setup();
    signUp.mockResolvedValue(
      refused(409, "email_in_use", [{ field: "email", code: "email_in_use" }]),
    );
    render(<SignUpForm />);
    await fillAndContinue(user);
    await user.click(screen.getByRole("button", { name: "Lag bruker" }));

    const email = screen.getByLabelText("E-post");
    expect(email).toHaveFocus();
    expect(email).toHaveAttribute("aria-invalid", "true");
    expect(email).toHaveAccessibleDescription(
      "Det finnes allerede en bruker med denne e-posten. Logg inn eller lag nytt passord.",
    );
    expect(screen.getByRole("link", { name: "Logg inn" })).toHaveAttribute("href", "/logg-inn");
    expect(screen.getByRole("link", { name: "lag nytt passord" })).toHaveAttribute(
      "href",
      "/glemt-passord",
    );
  });

  it("says the playtest is closed to this address on the email field, with no links", async () => {
    const user = userEvent.setup();
    signUp.mockResolvedValue(
      refused(403, "sign_up_closed", [{ field: "email", code: "sign_up_closed" }]),
    );
    render(<SignUpForm />);
    await fillAndContinue(user);
    await user.click(screen.getByRole("button", { name: "Lag bruker" }));

    const email = screen.getByLabelText("E-post");
    expect(email).toHaveFocus();
    expect(email).toHaveAttribute("aria-invalid", "true");
    expect(email).toHaveAccessibleDescription(
      "Påmeldingen er bare for inviterte testere. Bruk e-postadressen invitasjonen ble sendt til, eller ta kontakt med teamet.",
    );
    expect(email).toHaveValue("Ola@Eksempel.no");
    const error = screen.getByText(/^Påmeldingen er bare for inviterte testere\./);
    expect(within(error).queryAllByRole("link")).toHaveLength(0);
    expect(replace).not.toHaveBeenCalled();
  });

  it("says when there are too many attempts from this network", async () => {
    const user = userEvent.setup();
    signUp.mockResolvedValue(refused(429, "rate_limited", []));
    render(<SignUpForm />);
    await fillAndContinue(user);
    await user.click(screen.getByRole("button", { name: "Lag bruker" }));
    expect(
      screen.getByText("For mange forsøk herfra. Prøv igjen om en stund."),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Lag bruker" })).not.toHaveAttribute("aria-disabled");
  });
});

describe("SignUpForm: a lost response", () => {
  it("asks GET /api/game once, and a 200 means the user was made", async () => {
    const user = userEvent.setup();
    signUp.mockResolvedValue({ kind: "transport" });
    getGame.mockResolvedValue({ kind: "ok", data: NONE_ENVELOPE });
    render(<SignUpForm />);
    await fillAndContinue(user);
    await user.click(screen.getByRole("button", { name: "Lag bruker" }));

    expect(signUp).toHaveBeenCalledOnce();
    expect(getGame).toHaveBeenCalledOnce();
    expect(reset).toHaveBeenCalledOnce();
    expect(replace).toHaveBeenCalledExactlyOnceWith("/hjem");
  });

  it("otherwise shows the transport message and sends nothing more", async () => {
    const user = userEvent.setup();
    signUp.mockResolvedValue({ kind: "transport" });
    getGame.mockResolvedValue({
      kind: "refused",
      status: 401,
      error: { code: "not_logged_in", message: "", state: null },
    });
    render(<SignUpForm />);
    await fillAndContinue(user);
    await user.click(screen.getByRole("button", { name: "Lag bruker" }));

    expect(
      screen.getByText("Fikk ikke kontakt med LifeMode. Sjekk nettet og prøv igjen."),
    ).toBeInTheDocument();
    expect(signUp).toHaveBeenCalledOnce();
    expect(getGame).toHaveBeenCalledOnce();
    expect(replace).not.toHaveBeenCalled();
    expect(reset).not.toHaveBeenCalled();
  });
});
