import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { CALENDAR, HUB_VIEW } from "@/shared/test/fixtures/envelopes";
import { ResultView } from "./ResultView";

const RESULT = HUB_VIEW.results[0];

describe("ResultView", () => {
  it("shows the heading, the chips without a live region, and the outcomes in engine order", () => {
    render(<ResultView result={RESULT} calendar={CALENDAR} onContinue={() => {}} />);
    expect(screen.getByRole("heading", { level: 1, name: RESULT.heading })).toBeInTheDocument();
    for (const chip of RESULT.chips) {
      expect(screen.getByText(chip.text, { normalizer: (text) => text })).toBeInTheDocument();
    }
    expect(screen.queryByRole("status")).toBeNull();
    const items = within(screen.getByRole("list", { name: "Hva endret seg" })).getAllByRole(
      "listitem",
    );
    expect(items.map((item) => item.textContent)).toEqual(RESULT.outcomes.map((o) => o.text));
    expect(
      items.map((item) => item.querySelector("[data-icon]")?.getAttribute("data-icon")),
    ).toEqual(["check", "down", "dash"]);
    expect(screen.getAllByRole("img")).toHaveLength(1);
    // «Meny» is the only link: the menu stays reachable over the gate (AD-17).
    expect(screen.getAllByRole("link")).toHaveLength(1);
    expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
    expect(screen.getByRole("img")).toHaveAccessibleName(RESULT.scene.alt);
  });

  it("«Fortsett» calls onContinue", async () => {
    const onContinue = vi.fn();
    render(<ResultView result={RESULT} calendar={null} onContinue={onContinue} />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Fortsett" }));
    expect(onContinue).toHaveBeenCalledOnce();
  });

  it("dresses the mirror figure in the view's look, and in look-1 without one", () => {
    const { unmount } = render(
      <ResultView result={RESULT} calendar={null} look="look-4" onContinue={() => {}} />,
    );
    expect(screen.getByTestId("scene").style.getPropertyValue("--sc-hoodie")).toBe(
      "var(--sc-look-4-hoodie)",
    );
    unmount();
    render(<ResultView result={RESULT} calendar={null} onContinue={() => {}} />);
    expect(screen.getByTestId("scene").style.getPropertyValue("--sc-hoodie")).toBe(
      "var(--sc-look-1-hoodie)",
    );
  });

  it("shows a received chip with its own colour key", () => {
    const received = {
      ...RESULT,
      chips: [{ kind: "received" as const, amount: 750, text: "750 kr inn på brukskontoen" }],
    };
    render(<ResultView result={received} calendar={CALENDAR} onContinue={() => {}} />);
    const chip = screen.getByText("750 kr inn på brukskontoen");
    expect(chip.querySelector("[data-key]")).toHaveAttribute("data-key", "in");
  });

  it("shows a wellbeing chip per non-zero part after the money chips, each with its own key", () => {
    const both = {
      ...RESULT,
      chips: [
        ...RESULT.chips.filter((chip) => chip.kind !== "social"),
        { kind: "stress" as const, amount: -2, text: "Stress \u22122" },
        { kind: "social" as const, amount: 4, text: "Sosialt +4" },
      ],
    };
    const errors: unknown[] = [];
    const spy = vi.spyOn(console, "error").mockImplementation((...args) => errors.push(args));
    render(<ResultView result={both} calendar={CALENDAR} onContinue={() => {}} />);
    spy.mockRestore();
    expect(errors).toEqual([]);
    const keys = Array.from(document.querySelectorAll("[data-key]"));
    const chips = keys.map((key) => [key.getAttribute("data-key"), key.parentElement?.textContent]);
    expect(chips).toEqual([
      ["neutral", RESULT.chips[0].text],
      ["out", RESULT.chips[1].text],
      ["neutral", "Stress \u22122"],
      ["neutral", "Sosialt +4"],
    ]);
  });
});
