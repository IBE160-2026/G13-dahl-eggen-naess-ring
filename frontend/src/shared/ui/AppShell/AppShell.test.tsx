import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { AppShell, GAME_TABS, TAB_LABELS } from "./AppShell";

describe("AppShell", () => {
  it("renders no tab bar or rail without tabs", () => {
    render(
      <AppShell>
        <h1>Gjør de dyre feilene her.</h1>
      </AppShell>,
    );
    expect(screen.getByRole("main")).toContainElement(screen.getByRole("heading"));
    expect(screen.queryByRole("navigation")).toBeNull();
    expect(screen.queryByRole("complementary")).toBeNull();
  });

  it("renders a rail and a tab bar with the word table's labels", () => {
    render(
      <AppShell tabs={GAME_TABS} current="Plan">
        <h1>Plan</h1>
      </AppShell>,
    );
    const navs = screen.getAllByRole("navigation", { name: "Hovedmeny" });
    expect(navs).toHaveLength(2);
    for (const nav of navs) {
      const links = within(nav).getAllByRole("link");
      expect(links.map((link) => link.textContent?.trim())).toEqual([...TAB_LABELS]);
      const current = links.filter((link) => link.getAttribute("aria-current") === "page");
      expect(current).toHaveLength(1);
      expect(current[0]).toHaveTextContent("Plan");
      expect(current[0]).toHaveAttribute("href", "/plan");
    }
  });

  it("renders the right pane only when given one", () => {
    const { rerender } = render(
      <AppShell tabs={GAME_TABS} current="Hjem">
        <h1>Hjem</h1>
      </AppShell>,
    );
    expect(screen.queryByRole("complementary")).toBeNull();
    rerender(
      <AppShell tabs={GAME_TABS} current="Hjem" pane={<p>Meldinger</p>}>
        <h1>Hjem</h1>
      </AppShell>,
    );
    expect(screen.getByRole("complementary", { name: "Mobilen" })).toHaveTextContent("Meldinger");
  });
});
