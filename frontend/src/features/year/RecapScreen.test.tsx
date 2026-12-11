import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { HUB_VIEW, ROOM_ALT, YEAR_END_VIEW } from "@/shared/test/fixtures/envelopes";
import { RecapScreen, type Recap } from "./RecapScreen";

function show(view = HUB_VIEW, recap: Recap = view.year!.recap!) {
  const onContinue = vi.fn();
  render(<RecapScreen view={view} recap={recap} onContinue={onContinue} />);
  return onContinue;
}

describe("RecapScreen (surface 24)", () => {
  it("shows the heading, the lead, the mirror with the nickname and the facts (ci-resultat)", () => {
    show();
    const recap = HUB_VIEW.year!.recap!;
    expect(screen.getByRole("heading", { level: 1, name: "Hei igjen, Mak" })).toBeInTheDocument();
    expect(screen.getByText("Alt er som da du gikk.")).toBeInTheDocument();
    // The mirror as the player left it: the room's alt follows the recap's own.
    expect(screen.getByRole("img")).toHaveAccessibleName(`${recap.scene.alt} ${ROOM_ALT}`);
    expect(screen.getByTestId("scene-marker")).toHaveTextContent("Mak");
    const terms = screen.getAllByRole("term").map((term) => term.textContent);
    const values = screen.getAllByRole("definition").map((value) => value.textContent);
    // «Nye meldinger» (Story 5.2): January gets no message, so it reads 0. «Planlagt»
    // (Story 6.1): nothing is planned yet in January's free evenings.
    expect(terms).toEqual(["Du er her", "Brukskonto", "Nye meldinger", "Planlagt"]);
    expect(values).toEqual(recap.facts.map((fact) => fact.text));
    // «Du er her» reads the calendar's heading, as «Året ›» does.
    expect(values[0]).toBe(HUB_VIEW.calendar!.heading);
    // January's teaser has no price, so no «Du har».
    const teaser = screen.getByRole("region", { name: "Neste" });
    expect(teaser).not.toHaveTextContent("Pris:");
    expect(teaser).not.toHaveTextContent("Du har:");
    expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
    expect(screen.queryByRole("navigation")).toBeNull();
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("a priced teaser shows the price against what the player has (ci-aarsslutt)", () => {
    const recap = YEAR_END_VIEW.year!.recap!;
    show(YEAR_END_VIEW);
    const teaser = screen.getByRole("region", { name: "Neste" });
    expect(within(teaser).getByRole("heading", { level: 2, name: "Mopedlappen" })).toBeVisible();
    expect(teaser).toHaveTextContent("Pris:");
    expect(teaser).toHaveTextContent("Du har:");
    const price = within(teaser).getByText(recap.teaser!.price_text!, { normalizer: (t) => t });
    const have = within(teaser).getByText(recap.have!.text, { normalizer: (t) => t });
    expect(price.tagName).toBe("B");
    expect(have.tagName).toBe("B");
  });

  it("one button, «Fortsett i <month>», closes it and sends nothing", async () => {
    const user = userEvent.setup();
    const onContinue = show();
    const buttons = screen.getAllByRole("button");
    expect(buttons.map((button) => button.textContent)).toEqual(["Fortsett i januar"]);
    await user.click(buttons[0]);
    expect(onContinue).toHaveBeenCalledOnce();
  });

  it("leaves out an empty facts card and a missing teaser", () => {
    const recap = { ...HUB_VIEW.year!.recap!, facts: [], teaser: null, have: null };
    show(HUB_VIEW, recap);
    expect(screen.queryByRole("term")).toBeNull();
    expect(screen.queryByRole("region", { name: "Neste" })).toBeNull();
  });
});

describe("RecapScreen, «Forenklet» (Story 9.3)", () => {
  const item = HUB_VIEW.explain!.disclosures.find((d) => d.id === "D14")!;

  it("shows D14 as a note under the lead when /hjem passes it, with no (i)", () => {
    render(
      <RecapScreen
        view={HUB_VIEW}
        recap={HUB_VIEW.year!.recap!}
        onContinue={vi.fn()}
        disclosures={{ screen: item.screen, note: item, seen: [] }}
      />,
    );
    const note = screen.getByRole("note", { name: "Forenklet" });
    expect(note).toHaveTextContent(item.text);
    expect(screen.queryByRole("button", { name: /^Forenklet:/ })).toBeNull();
  });

  it("once seen, D14 is behind the (i) beside the h1", () => {
    render(
      <RecapScreen
        view={HUB_VIEW}
        recap={HUB_VIEW.year!.recap!}
        onContinue={vi.fn()}
        disclosures={{ screen: item.screen, note: null, seen: [{ ...item, seen: true }] }}
      />,
    );
    const h1 = screen.getByRole("heading", { level: 1 });
    const info = screen.getByRole("button", { name: `Forenklet: ${item.title}` });
    expect(info.parentElement).toBe(h1.parentElement);
    expect(screen.queryByRole("note", { name: "Forenklet" })).toBeNull();
  });

  it("shows neither when left out", () => {
    render(<RecapScreen view={HUB_VIEW} recap={HUB_VIEW.year!.recap!} onContinue={vi.fn()} />);
    expect(screen.queryByRole("note", { name: "Forenklet" })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Forenklet:/ })).toBeNull();
  });
});
