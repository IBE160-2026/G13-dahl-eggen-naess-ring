import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { NEW_COPY } from "@/shared/test/fixtures/envelopes";
import { Toast } from "./Toast";

describe("Toast (surface 09)", () => {
  it("links the sender, the name and one line to the thread, and never takes focus", () => {
    render(<Toast row={NEW_COPY} more={0} onClose={vi.fn()} />);
    const link = screen.getByRole("link");
    expect(link).toHaveAttribute("href", `/mobil/${NEW_COPY.key}`);
    expect(link).toHaveTextContent(NEW_COPY.sender_name);
    expect(link).toHaveTextContent(NEW_COPY.text);
    // A hidden «Ny melding fra» first, so the link says what it is after a reload too.
    expect(link).toHaveAccessibleName(
      expect.stringMatching(new RegExp(String.raw`^Ny melding fra\s*${NEW_COPY.sender_name}`)),
    );
    expect(screen.queryByText(/til$/)).toBeNull();
    expect(document.activeElement).toBe(document.body);
  });

  it("says how many more are new", () => {
    render(<Toast row={NEW_COPY} more={2} onClose={vi.fn()} />);
    expect(screen.getByText("og 2 til")).toBeInTheDocument();
  });

  it("× closes it", async () => {
    const onClose = vi.fn();
    render(<Toast row={NEW_COPY} more={0} onClose={onClose} />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Lukk varselet" }));
    expect(onClose).toHaveBeenCalledOnce();
  });

  it("Esc closes it only while focus is inside it", async () => {
    const onClose = vi.fn();
    const user = userEvent.setup();
    render(<Toast row={NEW_COPY} more={0} onClose={onClose} />);
    await user.keyboard("{Escape}");
    expect(onClose).not.toHaveBeenCalled();
    screen.getByRole("link").focus();
    await user.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalledOnce();
  });
});
