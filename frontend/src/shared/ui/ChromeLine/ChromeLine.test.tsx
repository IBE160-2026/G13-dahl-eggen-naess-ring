import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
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
