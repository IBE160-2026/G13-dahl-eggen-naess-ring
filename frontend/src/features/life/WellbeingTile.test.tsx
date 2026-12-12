// The hub's wellbeing tile (Story 2.7, UX-DR13): every figure, band and word from the view.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { WELLBEING, WELLBEING_LATE } from "@/shared/test/fixtures/envelopes";
import { SHEET_OK, WellbeingTile } from "./WellbeingTile";

function tile() {
  return screen.getByRole("region", { name: "Trivsel" });
}

describe("WellbeingTile", () => {
  it("shows the score out of 100 with its pill word, and «Trivsel» as the h2", () => {
    render(<WellbeingTile wellbeing={WELLBEING} />);
    expect(screen.getByRole("heading", { level: 2, name: "Trivsel" })).toBeInTheDocument();
    const score = within(tile()).getByText("Det går bra").closest("p")!;
    expect(score.textContent).toBe("81/100 Det går bra");
    expect(within(tile()).getByText("Det går bra")).toHaveAttribute("data-band", "good");
  });

  it("shows the three parts with value and word, the dots hidden and the tracks decorative", () => {
    render(<WellbeingTile wellbeing={WELLBEING_LATE} />);
    const items = within(tile()).getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual([
      "Stress 45 middels",
      "Fritid 76 bra",
      "Sosialt 38 lite",
    ]);
    expect(
      items.map((item) =>
        Array.from(item.querySelectorAll("span[aria-hidden='true'][data-band]")).map(
          (dot) => (dot as HTMLElement).dataset.band,
        ),
      ),
    ).toEqual([["warn"], ["good"], ["bad"]]);
    for (const dot of tile().querySelectorAll("[data-band]:not([style])")) {
      if (!dot.textContent) expect(dot).toHaveAttribute("aria-hidden", "true");
    }
    const fills = Array.from(tile().querySelectorAll<HTMLElement>("[style]"));
    expect(fills.map((fill) => [fill.style.width, fill.dataset.band])).toEqual([
      ["45%", "warn"],
      ["76%", "good"],
      ["38%", "bad"],
    ]);
    expect(fills.every((fill) => fill.parentElement?.getAttribute("aria-hidden") === "true")).toBe(
      true,
    );
  });

  it("the footer: the trivselsmål alone, and with the average in front once month 19 is closed", () => {
    const { unmount } = render(<WellbeingTile wellbeing={WELLBEING} />);
    expect(within(tile()).getByText("Trivselsmålet er 50.")).toBeInTheDocument();
    unmount();
    render(<WellbeingTile wellbeing={WELLBEING_LATE} />);
    expect(
      within(tile()).getByText("Snittet ditt er 61. Trivselsmålet er 50."),
    ).toBeInTheDocument();
  });

  it("the (i) opens the sheet on the trivselsmål, and focus returns to it on close", async () => {
    const user = userEvent.setup();
    render(<WellbeingTile wellbeing={WELLBEING} />);
    const info = screen.getByRole("button", { name: "Hva er trivselsmålet?" });
    expect(info).toHaveAttribute("aria-haspopup", "dialog");
    await user.click(info);
    const dialog = document.querySelector("dialog")!;
    expect(dialog.open).toBe(true);
    expect(dialog).toHaveAccessibleName("Trivselsmålet");
    expect(within(dialog).getByText(WELLBEING.info_body)).toBeInTheDocument();
    expect(dialog).toHaveAccessibleDescription(WELLBEING.info_body);
    await user.click(within(dialog).getByRole("button", { name: SHEET_OK }));
    expect(dialog.open).toBe(false);
    expect(info).toHaveFocus();
  });

  it("«Vanligvis n» sits under stress and social life when the plan moves them (Story 6.2)", () => {
    render(
      <WellbeingTile
        wellbeing={{
          ...WELLBEING_LATE,
          stress: { ...WELLBEING_LATE.stress, value: 40, usual_text: "Vanligvis 45" },
          social: { ...WELLBEING_LATE.social, value: 46, usual_text: "Vanligvis 38" },
        }}
      />,
    );
    const items = within(tile()).getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual([
      "Stress 40 middelsVanligvis 45",
      "Fritid 76 bra",
      "Sosialt 46 liteVanligvis 38",
    ]);
  });

  it("is not a link", () => {
    render(<WellbeingTile wellbeing={WELLBEING} />);
    expect(screen.queryByRole("link")).toBeNull();
  });
});
