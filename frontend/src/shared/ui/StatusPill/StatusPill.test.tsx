// The shared wellbeing status pill (#383, AD-21): the band from the view on pill and dot.
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { StatusDot, StatusPill } from "./StatusPill";

describe("StatusPill", () => {
  it("carries the band on the pill and its hidden dot, then the word", () => {
    render(<StatusPill band="warn">Det går greit</StatusPill>);
    const pill = screen.getByText("Det går greit");
    expect(pill.tagName).toBe("SPAN");
    expect(pill).toHaveAttribute("data-band", "warn");
    expect(pill.textContent).toBe("Det går greit");
    const dot = pill.firstElementChild!;
    expect(dot.tagName).toBe("SPAN");
    expect(dot).toHaveAttribute("data-band", "warn");
    expect(dot).toHaveAttribute("aria-hidden", "true");
    expect(dot.textContent).toBe("");
  });

  it("adds the screen's layout class to its own", () => {
    render(
      <StatusPill band="good" className="centred">
        Det går bra
      </StatusPill>,
    );
    const pill = screen.getByText("Det går bra");
    expect(pill).toHaveClass("centred");
    expect(pill.classList.length).toBe(2);
  });
});

describe("StatusDot", () => {
  it("is a hidden dot with the band", () => {
    const { container } = render(<StatusDot band="bad" />);
    const dot = container.firstElementChild!;
    expect(dot).toHaveAttribute("data-band", "bad");
    expect(dot).toHaveAttribute("aria-hidden", "true");
  });
});
