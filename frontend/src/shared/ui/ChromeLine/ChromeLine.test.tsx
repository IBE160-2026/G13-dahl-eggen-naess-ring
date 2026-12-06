import { render, screen } from "@testing-library/react";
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
});
