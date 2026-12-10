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
      expect(links.map((link) => link.textContent?.trim())).toEqual([
        "Hjem",
        "Plan",
        "Mobil",
        "Jobb",
        "Penger",
      ]);
      // Never a link to an area that isn't built (Story 3.1); Mobil came with Story 5.1,
      // Jobb with Story 6.3 and Plan, between Hjem and Mobil, with Story 6.1.
      expect(links.find((link) => link.textContent?.trim() === "Plan")).toHaveAttribute(
        "href",
        "/plan",
      );
      expect(links.find((link) => link.textContent?.trim() === "Jobb")).toHaveAttribute(
        "href",
        "/jobb",
      );
      const current = links.filter((link) => link.getAttribute("aria-current") === "page");
      expect(current).toHaveLength(1);
      expect(current[0]).toHaveTextContent("Penger");
      expect(current[0]).toHaveAttribute("href", "/penger");
    }
  });

  it("a count on the Mobil tab: a badge hidden from screen readers, «Mobil, 2 nye» read", () => {
    const { rerender } = render(
      <AppShell tabs={GAME_TABS} current="Hjem" badges={{ Mobil: 2 }}>
        <h1>Hjem</h1>
      </AppShell>,
    );
    for (const nav of screen.getAllByRole("navigation", { name: "Hovedmeny" })) {
      const mobil = within(nav).getByRole("link", { name: "Mobil, 2 nye" });
      expect(mobil).toHaveAttribute("href", "/mobil");
      const badge = mobil.querySelector("[data-count]");
      expect(badge).toHaveAttribute("data-count", "2");
      expect(badge).toHaveAttribute("aria-hidden", "true");
    }
    rerender(
      <AppShell tabs={GAME_TABS} current="Hjem" badges={{ Mobil: 1 }}>
        <h1>Hjem</h1>
      </AppShell>,
    );
    expect(screen.getAllByRole("link", { name: "Mobil, 1 ny" })).toHaveLength(2);
    rerender(
      <AppShell tabs={GAME_TABS} current="Hjem" badges={{ Mobil: 0 }}>
        <h1>Hjem</h1>
      </AppShell>,
    );
    expect(screen.getAllByRole("link", { name: "Mobil" })).toHaveLength(2);
  });

  it("a dot on the Plan tab: bare, hidden from screen readers, «Plan, noe nytt» read", () => {
    const { rerender } = render(
      <AppShell tabs={GAME_TABS} current="Hjem" dots={{ Plan: true }}>
        <h1>Hjem</h1>
      </AppShell>,
    );
    for (const nav of screen.getAllByRole("navigation", { name: "Hovedmeny" })) {
      const plan = within(nav).getByRole("link", { name: "Plan, noe nytt" });
      expect(plan).toHaveAttribute("href", "/plan");
      // The text stays «Plan» (WCAG 2.5.3): the dot has no number and no text.
      expect(plan).toHaveTextContent(/^Plan$/);
      const dot = plan.querySelector("[data-dot]");
      expect(dot).toHaveAttribute("aria-hidden", "true");
      expect(dot).toBeEmptyDOMElement();
    }
    rerender(
      <AppShell tabs={GAME_TABS} current="Hjem" dots={{ Plan: false }}>
        <h1>Hjem</h1>
      </AppShell>,
    );
    expect(screen.getAllByRole("link", { name: "Plan" })).toHaveLength(2);
    expect(document.querySelector("[data-dot]")).toBeNull();
    // A count wins over a dot on the same tab.
    rerender(
      <AppShell tabs={GAME_TABS} current="Hjem" badges={{ Mobil: 2 }} dots={{ Mobil: true }}>
        <h1>Hjem</h1>
      </AppShell>,
    );
    expect(screen.getAllByRole("link", { name: "Mobil, 2 nye" })).toHaveLength(2);
    expect(document.querySelector("[data-dot]")).toBeNull();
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
