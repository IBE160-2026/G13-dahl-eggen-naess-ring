import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { CALENDAR } from "@/shared/test/fixtures/envelopes";
import { Timeline } from "./Timeline";

describe("Timeline", () => {
  it("shows the engine's month and meta, and twelve segments with the current one marked", () => {
    render(
      <Timeline calendar={{ ...CALENDAR, month: 4, calendar_month: 4, month_name: "April" }} />,
    );
    expect(screen.getByText("April")).toHaveAttribute("aria-hidden", "true");
    expect(screen.getByText("15 år · 2026")).toHaveAttribute("aria-hidden", "true");
    // A screen reader gets the engine's whole heading in one piece.
    expect(screen.getByText(CALENDAR.heading)).not.toHaveAttribute("aria-hidden");
    const items = within(screen.getByRole("list")).getAllByRole("listitem");
    expect(items).toHaveLength(12);
    expect(items.map((item) => item.textContent)).toEqual(CALENDAR.month_labels);
    const current = items.filter((item) => item.hasAttribute("aria-current"));
    expect(current).toEqual([items[3]]);
    expect(items[3].className).toMatch(/now/);
    expect(items[2].className).toMatch(/past/);
    expect(items[4].className).toMatch(/fut/);
  });

  it("inert: no links even with a year link, and the inert attribute set", () => {
    render(<Timeline calendar={CALENDAR} inert yearHref="/aar" />);
    expect(screen.getByTestId("timeline")).toHaveAttribute("inert");
    expect(screen.queryByRole("link")).toBeNull();
  });

  it("not inert with a year link: «Året» links to it", () => {
    render(<Timeline calendar={CALENDAR} yearHref="/aar" />);
    expect(screen.getByRole("link", { name: "Året, Januar · 15 år · 2026" })).toHaveAttribute(
      "href",
      "/aar",
    );
  });
});
