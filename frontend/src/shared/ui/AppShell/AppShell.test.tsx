import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { AppShell, GAME_TABS } from "./AppShell";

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

  it("renders a rail and a tab bar with only the built areas", () => {
    render(
      <AppShell tabs={GAME_TABS} current="Penger">
        <h1>Banken</h1>
      </AppShell>,
    );
    const navs = screen.getAllByRole("navigation", { name: "Hovedmeny" });
    expect(navs).toHaveLength(2);
    for (const nav of navs) {
      const links = within(nav).getAllByRole("link");
      expect(links.map((link) => link.textContent?.trim())).toEqual(["Hjem", "Penger"]);
      // Never a link to an area that isn't built (Story 3.1).
      for (const href of ["/plan", "/mobil", "/jobb"]) {
        expect(links.some((link) => link.getAttribute("href") === href)).toBe(false);
      }
      const current = links.filter((link) => link.getAttribute("aria-current") === "page");
      expect(current).toHaveLength(1);
      expect(current[0]).toHaveTextContent("Penger");
      expect(current[0]).toHaveAttribute("href", "/penger");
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

  it("keeps the screen mounted when the tabs come in or go", () => {
    const { rerender } = render(
      <AppShell>
        <input aria-label="Felt" defaultValue="beholdt" />
      </AppShell>,
    );
    const field = screen.getByRole("textbox");
    rerender(
      <AppShell tabs={GAME_TABS} current="Hjem">
        <input aria-label="Felt" defaultValue="beholdt" />
      </AppShell>,
    );
    expect(screen.getByRole("textbox")).toBe(field);
    expect(screen.getAllByRole("navigation")).toHaveLength(2);
  });
});
