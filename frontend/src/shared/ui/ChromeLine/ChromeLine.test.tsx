import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ChromeLine } from "./ChromeLine";

describe("ChromeLine", () => {
  it("renders its line as a paragraph", () => {
    render(<ChromeLine>Sjekk nettet og prøv igjen.</ChromeLine>);
    expect(screen.getByText("Sjekk nettet og prøv igjen.").tagName).toBe("P");
  });

  it("adds the screen's spacing class to its own", () => {
    render(<ChromeLine className="spaced">Linja</ChromeLine>);
    const line = screen.getByText("Linja");
    expect(line).toHaveClass("spaced");
    expect(line.classList.length).toBe(2);
  });
});

describe("ChromeLine with «Prøv igjen»", () => {
  it("shows the button, alone or after the text, and calls onRetry", async () => {
    const { default: userEvent } = await import("@testing-library/user-event");
    const onRetry = vi.fn();
    const { rerender } = render(<ChromeLine onRetry={onRetry} />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Prøv igjen" }));
    expect(onRetry).toHaveBeenCalledOnce();
    rerender(<ChromeLine onRetry={onRetry}>Linja</ChromeLine>);
    expect(screen.getByText(/Linja/)).toContainElement(screen.getByRole("button"));
  });

  it("a focused «Prøv igjen» swapped for the plain line hands focus to the h1 (issue 259)", async () => {
    const gate = (retry?: () => void, line?: string) => (
      <>
        <h1>Du har fått 3 000 kr</h1>
        <ChromeLine onRetry={retry}>{line}</ChromeLine>
      </>
    );
    const { rerender } = render(gate(() => {}));
    screen.getByRole("button", { name: "Prøv igjen" }).focus();
    rerender(gate(undefined, "Fikk ikke kontakt med serveren."));
    await waitFor(() => expect(screen.getByRole("heading", { level: 1 })).toHaveFocus());
    expect(screen.getByRole("heading", { level: 1 })).toHaveAttribute("tabindex", "-1");
  });
});
