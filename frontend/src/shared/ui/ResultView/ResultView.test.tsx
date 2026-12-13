import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { CALENDAR, HUB_VIEW, ROOM, ROOM_ALT, ROOM_SAME } from "@/shared/test/fixtures/envelopes";
import { ResultView } from "./ResultView";

const RESULT = HUB_VIEW.results[0];
const NOTE = { label: "Tidligere valg", text: "Du valgte «Låne Jonas pengene» i mai." };
const NOTE_READ = "Tidligere valg: Du valgte «Låne Jonas pengene» i mai.";

describe("ResultView", () => {
  it("shows the heading, the chips without a live region, and the outcomes in engine order", () => {
    render(<ResultView result={RESULT} calendar={CALENDAR} room={ROOM} onContinue={() => {}} />);
    expect(screen.getByRole("heading", { level: 1, name: RESULT.heading })).toBeInTheDocument();
    for (const chip of RESULT.chips) {
      expect(screen.getByText(chip.text, { normalizer: (text) => text })).toBeInTheDocument();
    }
    expect(screen.queryByRole("status")).toBeNull();
    const items = within(screen.getByRole("list", { name: "Hva endret seg" })).getAllByRole(
      "listitem",
    );
    // The engine's outcomes, then the room's line (Story 8.1).
    expect(items.map((item) => item.textContent)).toEqual([
      ...RESULT.outcomes.map((o) => o.text),
      ROOM_SAME,
    ]);
    expect(
      items.map((item) => item.querySelector("[data-icon]")?.getAttribute("data-icon")),
    ).toEqual(["check", "down", "dash"]);
    expect(screen.getAllByRole("img")).toHaveLength(1);
    // «Meny» stays reachable over the gate (AD-17), and the timeline's «Året» leads to the
    // year (Story 4.2): the only links.
    expect(screen.getAllByRole("link")).toHaveLength(2);
    expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
    expect(screen.getByRole("link", { name: /^Året, / })).toHaveAttribute("href", "/aaret");
    expect(screen.getByRole("img")).toHaveAccessibleName(`${RESULT.scene.alt}. ${ROOM_ALT}`);
  });

  it("names a changed belonging first in the alt and ends the outcomes with its line", () => {
    const changed = "Mobilen er sprukket nå.";
    // The dumped default room names a whole phone; the cracked room swaps that sentence.
    expect(ROOM_ALT).toContain("Mobilen er hel.");
    const alt = `${changed} ${ROOM_ALT.replace("Mobilen er hel.", "Mobilen er sprukket.")}`;
    const room = {
      layers: ROOM.layers.map((l) =>
        l.layer === "phone"
          ? { layer: "phone", state: "cracked", picture: "phone_cracked" as const }
          : l,
      ),
      alt: ROOM_ALT.replace("Mobilen er hel.", "Mobilen er sprukket."),
      results: [
        { result_id: RESULT.id, outcomes: [{ direction: "same" as const, text: changed }], alt },
      ],
    };
    render(<ResultView result={RESULT} calendar={null} room={room} onContinue={() => {}} />);
    const image = screen.getByRole("img");
    expect(image).toHaveAccessibleName(`${RESULT.scene.alt}. ${alt}`);
    expect(image.getAttribute("aria-label")).toMatch(
      /^Speilbildet smiler: Litt av begge\. Mobilen er sprukket nå\. /,
    );
    const items = within(screen.getByRole("list", { name: "Hva endret seg" })).getAllByRole(
      "listitem",
    );
    expect(items.at(-1)).toHaveTextContent(changed);
    expect(items.at(-1)).toHaveAttribute("data-direction", "same");
    expect(screen.getByTestId("scene").style.getPropertyValue("--lag-sprekk")).toBe("inline");
  });

  it("without a room shows only the engine's outcomes and the scene's own alt", () => {
    render(<ResultView result={RESULT} calendar={null} room={null} onContinue={() => {}} />);
    expect(screen.getByRole("img")).toHaveAccessibleName(RESULT.scene.alt);
    expect(
      within(screen.getByRole("list", { name: "Hva endret seg" })).getAllByRole("listitem"),
    ).toHaveLength(RESULT.outcomes.length);
  });

  it("puts «Hvorfor?» between the chips and the outcomes, closed, with the engine's lines", async () => {
    const user = userEvent.setup();
    const why = HUB_VIEW.explain!.results.find((entry) => entry.result_id === RESULT.id)!.lines;
    render(
      <ResultView
        result={RESULT}
        calendar={CALENDAR}
        room={null}
        why={why}
        onContinue={() => {}}
      />,
    );
    const button = screen.getByRole("button", { name: "Hvorfor?" });
    const outcomes = screen.getByRole("list", { name: "Hva endret seg" });
    const chip = screen.getByText(RESULT.chips[0].text, { normalizer: (text) => text });
    expect(chip.compareDocumentPosition(button) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(
      button.compareDocumentPosition(outcomes) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(button).toHaveAttribute("aria-expanded", "false");
    await user.click(button);
    expect(button).toHaveFocus();
    const panel = document.getElementById(button.getAttribute("aria-controls")!)!;
    // The choice, the accounts with the engine's amounts, and the wellbeing line.
    expect(
      within(panel)
        .getAllByRole("listitem")
        .map((item) => item.textContent),
    ).toEqual(
      why.map((line) => (line.amount_text ? `${line.text}, ${line.amount_text}` : line.text)),
    );
    expect(panel).not.toHaveAttribute("aria-live");
  });

  it("puts «Tidligere valg» between the chips and «Hvorfor?», read as one sentence", () => {
    const why = HUB_VIEW.explain!.results[0].lines;
    const { container } = render(
      <ResultView
        result={RESULT}
        calendar={null}
        room={null}
        why={why}
        earlier={NOTE}
        onContinue={() => {}}
      />,
    );
    const note = container.querySelector("[data-note='past-choice']")!;
    expect(note.textContent).toBe(NOTE_READ);
    expect(
      note.querySelector("[data-icon='past']")?.closest("[aria-hidden='true']"),
    ).not.toBeNull();
    const button = screen.getByRole("button", { name: "Hvorfor?" });
    const chip = screen.getByText(RESULT.chips[0].text, { normalizer: (text) => text });
    expect(chip.compareDocumentPosition(note) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(note.compareDocumentPosition(button) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(note.closest("[aria-live]")).toBeNull();
  });

  it("shows no «Tidligere valg» when the engine sent none", () => {
    const { container } = render(
      <ResultView
        result={RESULT}
        calendar={null}
        room={null}
        earlier={null}
        onContinue={() => {}}
      />,
    );
    expect(container.querySelector("[data-note='past-choice']")).toBeNull();
    expect(screen.queryByText("Tidligere valg")).toBeNull();
  });

  it("shows no «Hvorfor?» without an explanation", () => {
    render(
      <ResultView result={RESULT} calendar={null} room={null} why={[]} onContinue={() => {}} />,
    );
    expect(screen.queryByRole("button", { name: "Hvorfor?" })).toBeNull();
  });

  it("«Fortsett» calls onContinue", async () => {
    const onContinue = vi.fn();
    render(<ResultView result={RESULT} calendar={null} room={null} onContinue={onContinue} />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Fortsett" }));
    expect(onContinue).toHaveBeenCalledOnce();
  });

  it("dresses the mirror figure in the view's look, and in look-1 without one", () => {
    const { unmount } = render(
      <ResultView
        result={RESULT}
        calendar={null}
        room={null}
        look="look-4"
        onContinue={() => {}}
      />,
    );
    expect(screen.getByTestId("scene").style.getPropertyValue("--sc-hoodie")).toBe(
      "var(--sc-look-4-hoodie)",
    );
    unmount();
    render(<ResultView result={RESULT} calendar={null} room={null} onContinue={() => {}} />);
    expect(screen.getByTestId("scene").style.getPropertyValue("--sc-hoodie")).toBe(
      "var(--sc-look-1-hoodie)",
    );
  });

  it("shows a received chip with its own colour key", () => {
    const received = {
      ...RESULT,
      chips: [{ kind: "received" as const, amount: 750, text: "750 kr inn på brukskontoen" }],
    };
    render(<ResultView result={received} calendar={CALENDAR} room={null} onContinue={() => {}} />);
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
    render(<ResultView result={both} calendar={CALENDAR} room={null} onContinue={() => {}} />);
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
