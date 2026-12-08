// Året (surface 19, Story 4.2) on the dumped December (ci-aarsslutt) and the completed life
// (ci-ferdig).
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { COMPLETED_VIEW, YEAR_END_VIEW } from "@/shared/test/fixtures/envelopes";
import { YearScreen } from "./YearScreen";

function show(view = YEAR_END_VIEW) {
  render(<YearScreen year={view.year!} calendar={view.calendar!} />);
}

describe("YearScreen (surface 19)", () => {
  it("shows the h1 from the calendar, «Tilbake» to Hjem, the life bar and the unlocks", () => {
    show();
    expect(screen.getByRole("heading", { level: 1, name: "15 år · 2026" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Tilbake" })).toHaveAttribute("href", "/hjem");
    const life = within(screen.getByRole("region", { name: "Hele livet i spillet" }));
    const ages = life.getAllByRole("listitem");
    expect(ages.map((age) => age.textContent)).toEqual([
      "15 år: 12 av 12 måneder",
      "16 år: 0 av 12 måneder",
      "17 år: 0 av 12 måneder",
      "18 år: 0 av 12 måneder",
      "19 år: 0 av 12 måneder",
    ]);
    expect(ages[0]).toHaveAttribute("data-current", "true");
    // Each bar is filled by its months played out of twelve.
    const fill = (age: HTMLElement) => age.querySelector("b")!.style.width;
    expect(ages.map(fill)).toEqual(["100%", "0%", "0%", "0%", "0%"]);
    const unlocks = within(screen.getByRole("region", { name: "Låses opp etter hvert" }));
    const notes = unlocks.getAllByTestId("year-unlock");
    const rows = YEAR_END_VIEW.year!.unlocks;
    expect(notes).toHaveLength(rows.length);
    // The save-big goal has no experience row.
    expect(rows.map((row) => row.option)).not.toContain("experience");
    const moped = notes[rows.findIndex((row) => row.option === "moped_licence")];
    expect(within(moped).getByRole("heading", { level: 3 })).toHaveTextContent("Mopedlappen");
    expect(moped).toHaveTextContent("Låst");
    expect(moped).toHaveTextContent("fra 16 år");
    expect(moped.textContent).toContain(`Pris: ${rows[2].price_text}`);
    expect(moped.querySelector("[data-icon]")).toHaveAttribute("data-icon", "lock");
    const bsu = notes[0];
    expect(bsu).toHaveAttribute("data-open", "true");
    expect(bsu).toHaveTextContent("Åpen");
    expect(bsu).not.toHaveTextContent("Pris");
    expect(bsu.querySelector("[data-icon]")).toHaveAttribute("data-icon", "unlock");
    expect(screen.getByRole("region", { name: "Pengene dine i år" })).toBeInTheDocument();
  });

  it("a bar part way through an age is filled by the months played out of twelve", () => {
    const year = YEAR_END_VIEW.year!;
    const life = year.life.map((age, index) => ({
      ...age,
      months: [12, 3, 0, 0, 0][index],
      current: index === 1,
    }));
    render(<YearScreen year={{ ...year, life }} calendar={YEAR_END_VIEW.calendar!} />);
    const ages = within(screen.getByRole("region", { name: "Hele livet i spillet" })).getAllByRole(
      "listitem",
    );
    expect(ages.map((age) => age.querySelector("b")!.style.width)).toEqual([
      "100%",
      "25%",
      "0%",
      "0%",
      "0%",
    ]);
  });

  it("a completed life shows its last year with a full life bar and every row open", () => {
    show(COMPLETED_VIEW);
    expect(screen.getByRole("heading", { level: 1, name: "19 år · 2030" })).toBeInTheDocument();
    const ages = within(screen.getByRole("region", { name: "Hele livet i spillet" })).getAllByRole(
      "listitem",
    );
    expect(ages.every((age) => age.textContent?.endsWith("12 av 12 måneder"))).toBe(true);
    expect(ages.every((age) => age.querySelector("b")!.style.width === "100%")).toBe(true);
    for (const note of screen.getAllByTestId("year-unlock")) {
      expect(note).toHaveAttribute("data-open", "true");
    }
    // No open month: the chart opens on December, the last month with figures.
    expect(screen.getByRole("heading", { level: 3, name: "Desember" })).toBeInTheDocument();
  });
});
