import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { COMPLETED_VIEW, ROOM_ALT } from "@/shared/test/fixtures/envelopes";
import { EndingScreen, PLAY_AGAIN_LOCKED, type Ending } from "./EndingScreen";

const NBSP = "\u00a0";
const kr = (amount: string) => `${amount.replace(" ", NBSP)}${NBSP}kr`;

// The real win of the AC, with v1's words (`backend/tests/test_ending.py` checks the engine
// writes them).
const REAL_WIN: Ending = {
  kind: "real_win",
  heading: "Du klarte målet",
  lead: "Du nådde livsmålet og har det bra.",
  scene: { alt: "Speilbildet smiler.", marker: "20 år" },
  scene_art: "glad",
  facts: [
    {
      id: "goal",
      label: "Spart",
      sub: `Livsmålet var ${kr("100 000")}`,
      text: kr("100 000"),
      band: null,
    },
    {
      id: "wellbeing",
      label: "Trivsel i snitt",
      sub: "Trivselsmålet var 50",
      text: "62 · Det gikk bra",
      band: "good",
    },
    { id: "debt", label: "Gjeld", sub: null, text: kr("0"), band: null },
  ],
  note: null,
};

function show(ending: Ending = COMPLETED_VIEW.year!.ending!) {
  render(<EndingScreen view={COMPLETED_VIEW} ending={ending} />);
}

describe("EndingScreen (surface 25)", () => {
  it("shows the real win: the glad mirror, the heading, its lead and the three facts", () => {
    show(REAL_WIN);
    expect(screen.getByRole("heading", { level: 1, name: "Du klarte målet" })).toBeInTheDocument();
    expect(screen.getByText("Du nådde livsmålet og har det bra.")).toBeInTheDocument();
    // The mirror with the player's look and room, and «20 år» as its marker.
    expect(screen.getByRole("img")).toHaveAccessibleName(`Speilbildet smiler. ${ROOM_ALT}`);
    expect(screen.getByTestId("scene-marker")).toHaveTextContent("20 år");
    const terms = screen.getAllByRole("term").map((term) => term.textContent);
    const values = screen.getAllByRole("definition").map((value) => value.textContent);
    expect(terms).toEqual([
      `Spart Livsmålet var ${kr("100 000")}`,
      "Trivsel i snitt Trivselsmålet var 50",
      "Gjeld",
    ]);
    expect(values).toEqual([kr("100 000"), "62 · Det gikk bra", kr("0")]);
    expect(screen.queryByText(/minus/)).toBeNull();
  });

  it("marks the wellbeing status with its band, the dot hidden and the word always there", () => {
    show(REAL_WIN);
    const pill = screen.getByText("62 · Det gikk bra");
    expect(pill).toHaveAttribute("data-band", "good");
    const dot = pill.querySelector("[aria-hidden='true']");
    expect(dot).toHaveAttribute("data-band", "good");
  });

  it("shows the engine's ending as dumped for the CI life (ci-ferdig)", () => {
    const ending = COMPLETED_VIEW.year!.ending!;
    show(ending);
    expect(screen.getByRole("heading", { level: 1, name: ending.heading })).toBeInTheDocument();
    expect(screen.getByText(ending.lead)).toBeInTheDocument();
    expect(screen.getByRole("img")).toHaveAccessibleName(`${ending.scene.alt} ${ROOM_ALT}`);
    // The mirror wears the player's stored look (FR-10; ci-ferdig has look-4).
    expect(screen.getByTestId("scene").style.getPropertyValue("--sc-hoodie")).toBe(
      "var(--sc-look-4-hoodie)",
    );
    const values = screen.getAllByRole("definition").map((value) => value.textContent);
    expect(values).toEqual(ending.facts.map((fact) => fact.text));
  });

  it("names a trigger first true in month 60 in its note", () => {
    show({ ...REAL_WIN, note: "Brukskontoen var i minus da du fylte 20." });
    expect(screen.getByText("Brukskontoen var i minus da du fylte 20.")).toBeInTheDocument();
  });

  it("has «Meny», no tabs, and one locked «Spill på nytt» that does nothing", async () => {
    const user = userEvent.setup();
    show(REAL_WIN);
    expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
    expect(screen.queryByRole("navigation")).toBeNull();
    const buttons = screen.getAllByRole("button");
    expect(buttons).toHaveLength(1);
    const again = screen.getByRole("button", { name: "Spill på nytt" });
    expect(again).toHaveAttribute("aria-disabled", "true");
    expect(again).toHaveAccessibleDescription(PLAY_AGAIN_LOCKED);
    await user.click(again);
    expect(again).toBeInTheDocument();
    expect(screen.queryByRole("status")).toBeNull();
  });
});
