import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ApiResult, ResetRequested } from "@/shared/api/client";
import { ForgotPasswordForm } from "./ForgotPasswordForm";

const requestReset = vi.fn<(body: unknown) => Promise<ApiResult<ResetRequested>>>();
vi.mock("@/shared/api/client", () => ({
  requestReset: (body: unknown) => requestReset(body),
}));

const announce = vi.fn();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({ announce: (m: string) => announce(m) }));

beforeEach(() => {
  requestReset.mockReset();
  announce.mockReset();
});

async function fillAndSubmit(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText("E-post"), "Ola@Eksempel.no");
  await user.click(screen.getByRole("button", { name: "Send lenke" }));
}

describe("ForgotPasswordForm", () => {
  it("shows the email field with native checks only and the way back", () => {
    render(<ForgotPasswordForm />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Glemt passordet?");
    const email = screen.getByLabelText("E-post");
    expect(email).toHaveAttribute("type", "email");
    expect(email).toHaveAttribute("autocomplete", "email");
    expect(email).toBeRequired();
    for (const attribute of ["maxlength", "minlength", "pattern"]) {
      expect(email).not.toHaveAttribute(attribute);
    }
    expect(screen.getByRole("link", { name: "Tilbake til innlogging" })).toHaveAttribute(
      "href",
      "/logg-inn",
    );
  });

  it("gives way to «Sjekk e-posten din» for reset_by email, focused", async () => {
    const user = userEvent.setup();
    requestReset.mockResolvedValue({ kind: "ok", data: { reset_by: "email" } });
    render(<ForgotPasswordForm />);
    await fillAndSubmit(user);

    expect(requestReset).toHaveBeenCalledExactlyOnceWith({ email: "Ola@Eksempel.no" });
    const heading = screen.getByRole("heading", { level: 1 });
    expect(heading).toHaveTextContent("Sjekk e-posten din");
    expect(heading).toHaveFocus();
    expect(
      screen.getByText(
        "Har du bruker med denne e-posten, har vi sendt deg en lenke. Den virker én gang, i 60 minutter.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Til innlogging" })).toHaveAttribute(
      "href",
      "/logg-inn",
    );
    expect(screen.queryByLabelText("E-post")).toBeNull();
  });

  it("gives way to «Ta kontakt med teamet» for reset_by team", async () => {
    const user = userEvent.setup();
    requestReset.mockResolvedValue({ kind: "ok", data: { reset_by: "team" } });
    render(<ForgotPasswordForm />);
    await fillAndSubmit(user);

    const heading = screen.getByRole("heading", { level: 1 });
    expect(heading).toHaveTextContent("Ta kontakt med teamet");
    expect(heading).toHaveFocus();
    expect(
      screen.getByText(
        "I testperioden sender vi ikke e-post. Ta kontakt med teamet, så får du en ny lenke på samme måte som du fikk invitasjonen.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Til innlogging" })).toHaveAttribute(
      "href",
      "/logg-inn",
    );
  });

  it("is single-flight: a second press while pending sends nothing", async () => {
    const user = userEvent.setup();
    let resolve: (value: ApiResult<ResetRequested>) => void = () => {};
    requestReset.mockReturnValue(new Promise((r) => (resolve = r)));
    render(<ForgotPasswordForm />);
    await fillAndSubmit(user);

    const submit = screen.getByRole("button", { name: "Send lenke" });
    expect(submit).toHaveAttribute("aria-disabled", "true");
    await user.click(submit);
    await user.dblClick(submit);
    expect(requestReset).toHaveBeenCalledOnce();

    await act(async () => resolve({ kind: "ok", data: { reset_by: "email" } }));
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Sjekk e-posten din");
  });

  it("shows the transport message on a lost answer and never retries", async () => {
    const user = userEvent.setup();
    requestReset.mockResolvedValue({ kind: "transport" });
    render(<ForgotPasswordForm />);
    await fillAndSubmit(user);

    const message = "Fikk ikke kontakt med LifeMode. Sjekk nettet og prøv igjen.";
    expect(screen.getByText(message)).toBeInTheDocument();
    expect(announce).toHaveBeenCalledWith(message);
    expect(requestReset).toHaveBeenCalledOnce();
    expect(screen.getByRole("button", { name: "Send lenke" })).not.toHaveAttribute("aria-disabled");
  });

  it("shows the envelope's message for a refusal", async () => {
    const user = userEvent.setup();
    requestReset.mockResolvedValue({
      kind: "refused",
      status: 422,
      error: { code: "invalid_input", message: "Noe i forespørselen mangler.", state: null },
    });
    render(<ForgotPasswordForm />);
    await fillAndSubmit(user);
    expect(screen.getByText("Noe i forespørselen mangler.")).toBeInTheDocument();
    expect(screen.getByLabelText("E-post")).toHaveValue("Ola@Eksempel.no");
  });
});
