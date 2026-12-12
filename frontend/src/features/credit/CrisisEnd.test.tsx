// The crisis end screen (Story 7.7, FR-32c, UX-DR27): the ending's text as the heading, the
// outcome lines with their tone in words and icon, and «Fortsett».
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { QUIET_VIEW } from "@/shared/test/fixtures/envelopes";
import { CrisisEnd, type CrisisEndPart } from "./CrisisEnd";

const ENDED: CrisisEndPart = {
  month: 10,
  outcome: "solved",
  title: "Brukskontoen er i minus",
  heading: "Brukskontoen er over null igjen. Godt jobbet.",
  lines: [
    { text: "Brukskontoen: −1 234 kr → 766 kr", tone: "better" },
    { text: "Kortgjelden: 0 kr → 500 kr", tone: "worse" },
    { text: "Du valgte: Ta ut pengene fra BSU-en", tone: "same" },
  ],
  button: "Fortsett",
  scene_alt: "Speilet: Mak.",
  marker: "Mak",
};

describe("the crisis end screen", () => {
  it("shows the ending as the heading and a line for each change and step", () => {
    render(<CrisisEnd view={QUIET_VIEW} room={null} ended={ENDED} onContinue={() => {}} />);
    expect(screen.getByRole("heading", { level: 1, name: ENDED.heading })).toBeVisible();
    expect(screen.getByText(ENDED.title)).toBeVisible();
    const items = screen.getAllByRole("listitem").filter((item) => item.dataset.tone);
    expect(items.map((item) => item.textContent)).toEqual(ENDED.lines.map((line) => line.text));
    expect(items.map((item) => item.dataset.tone)).toEqual(["better", "worse", "same"]);
    expect(screen.getByTestId("scene")).not.toHaveAttribute("data-dim", "true");
  });

  it("«Fortsett» closes it", async () => {
    const onContinue = vi.fn();
    render(<CrisisEnd view={QUIET_VIEW} room={null} ended={ENDED} onContinue={onContinue} />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Fortsett" }));
    expect(onContinue).toHaveBeenCalledOnce();
  });

  it("with no lines it shows no list", () => {
    render(
      <CrisisEnd
        view={QUIET_VIEW}
        room={null}
        ended={{ ...ENDED, lines: [] }}
        onContinue={() => {}}
      />,
    );
    const tones = screen.queryAllByRole("listitem").filter((item) => item.dataset.tone);
    expect(tones).toEqual([]);
  });
});
