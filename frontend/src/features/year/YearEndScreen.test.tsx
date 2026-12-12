import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import {
  LAST_MONTH_VIEW,
  ROOM,
  ROOM_ALT,
  YEAR_END,
  YEAR_END_VIEW,
} from "@/shared/test/fixtures/envelopes";
import { CHANGED_LABEL, YearEndScreen, type YearEnd } from "./YearEndScreen";

function show(end: YearEnd = YEAR_END, view = YEAR_END_VIEW) {
  const onContinue = vi.fn();
  const onDone = vi.fn();
  render(
    <YearEndScreen view={view} end={end} room={null} onContinue={onContinue} onDone={onDone} />,
  );
  return { onContinue, onDone };
}

describe("YearEndScreen (surface 23)", () => {
  it("shows the view's room in the mirror, its alt after the scene's own (FR-34, issue 289)", () => {
    render(
      <YearEndScreen
        view={YEAR_END_VIEW}
        end={YEAR_END}
        room={ROOM}
        onContinue={vi.fn()}
        onDone={vi.fn()}
      />,
    );
    const name = screen.getByRole("img").getAttribute("aria-label") ?? "";
    expect(name.startsWith(YEAR_END.scene.alt)).toBe(true);
    expect(name.endsWith(` ${ROOM_ALT}`)).toBe(true);
  });

  it("shows the heading, the year's chips, what changed and the moped licence teaser (ci-aarsslutt)", () => {
    show();
    expect(screen.getByRole("heading", { level: 1, name: "2026 er over" })).toBeInTheDocument();
    expect(screen.getByRole("img")).toHaveAccessibleName(YEAR_END.scene.alt);
    expect(screen.getByTestId("scene-marker")).toHaveTextContent(YEAR_END.scene.marker);
    for (const chip of YEAR_END.chips) {
      expect(screen.getByText(chip.text, { normalizer: (text) => text })).toBeInTheDocument();
    }
    // The seed saved its gift, so the savings earned interest (Story 3.1).
    expect(YEAR_END.chips.map((chip) => chip.kind)).toEqual(["in", "out", "interest"]);
    const rows = within(screen.getByRole("list", { name: CHANGED_LABEL })).getAllByRole("listitem");
    expect(rows.map((row) => row.textContent)).toEqual(YEAR_END.changed.map((row) => row.text));
    expect(rows[0]).toHaveAttribute("data-band", YEAR_END.changed[0].band);
    // The teaser: the post-it's name and age, then the sentence with the price, all from the view.
    const teaser = screen.getByRole("region", { name: "Neste" });
    expect(within(teaser).getByRole("heading", { level: 2, name: "Mopedlappen" })).toBeVisible();
    expect(teaser).toHaveTextContent("fra 16 år");
    expect(teaser).toHaveTextContent(YEAR_END.teaser!.sentence);
    expect(teaser).toHaveTextContent("Pris:");
    const price = within(teaser).getByText(YEAR_END.teaser!.price_text!, { normalizer: (t) => t });
    expect(price.tagName).toBe("B");
    expect(screen.queryByRole("status")).toBeNull();
    expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
    // The timeline's «Året ›» leads to the year (Story 4.2).
    expect(screen.getByRole("link", { name: /^Året, / })).toHaveAttribute("href", "/aaret");
  });

  it("points to the ending in month 60, with no post-it and no price (ci-siste)", () => {
    const end = LAST_MONTH_VIEW.year!.end!;
    show(end, LAST_MONTH_VIEW);
    const teaser = screen.getByRole("region", { name: "Neste" });
    expect(within(teaser).queryByRole("heading")).toBeNull();
    expect(teaser).toHaveTextContent(end.teaser!.sentence);
    expect(teaser).not.toHaveTextContent("Pris");
  });

  it("hints at a waiting follow-up with a sentence only: no post-it, name, age or price (Story 5.5)", () => {
    const sentence = "Noe du valgte tidligere kan komme tilbake til deg.";
    show({
      ...YEAR_END,
      teaser: {
        kind: "boomerang",
        option: null,
        name: null,
        age: null,
        age_text: null,
        sentence,
        price: null,
        price_text: null,
      },
    });
    const teaser = screen.getByRole("region", { name: "Neste" });
    // Yellow means locked (UX-DR31): the hint has no post-it and names nothing to come.
    expect(within(teaser).queryByRole("heading")).toBeNull();
    expect(teaser).toHaveTextContent(sentence);
    expect(teaser).not.toHaveTextContent("Pris");
    expect(teaser).not.toHaveTextContent("fra ");
  });

  it("shows the interest chip when the view has one, and no list or teaser when empty", () => {
    show({
      ...YEAR_END,
      chips: [...YEAR_END.chips, { kind: "interest", amount: 57, text: "+57 kr i rente" }],
      changed: [],
      teaser: null,
    });
    expect(screen.getByText("+57 kr i rente", { normalizer: (t) => t })).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: CHANGED_LABEL })).toBeNull();
    expect(screen.queryByRole("region", { name: "Neste" })).toBeNull();
  });

  it("shows the engine's money lines under the chips: the tax line, then the BSU line (Stories 6.5, 3.2)", () => {
    // ci-aarsslutt has no wage and no BSU, so only the tax line, which says there is no tax.
    const [tax] = YEAR_END.money_rows;
    expect(YEAR_END.money_rows).toEqual([
      { id: "work.tax", text: "Ingen skatt i år: du har ikke hatt lønn." },
    ]);
    const line =
      "Forventet BSU-fradrag: 0\u00a0kr. Du har ingen skatt å redusere, men BSU-en lønner seg likevel med høyere rente: 5,61\u00a0% mot 2,87\u00a0% på sparekontoen.";
    const { container } = render(
      <YearEndScreen
        view={YEAR_END_VIEW}
        end={{ ...YEAR_END, money_rows: [tax, { id: "money.bsu_deduction", text: line }] }}
        room={null}
        onContinue={vi.fn()}
        onDone={vi.fn()}
      />,
    );
    const paragraphs = [...container.querySelectorAll("p")].map((p) => p.textContent);
    expect(paragraphs).toContain(tax.text);
    expect(paragraphs).toContain(line);
    expect(paragraphs.indexOf(tax.text)).toBeLessThan(paragraphs.indexOf(line));
    // Under the chips, before «Hva endret seg i år».
    const text = container.textContent ?? "";
    expect(text.indexOf(line)).toBeGreaterThan(text.indexOf(YEAR_END.chips.at(-1)!.text));
    expect(text.indexOf(line)).toBeLessThan(text.indexOf(YEAR_END.changed[0].text));
  });

  it("«Fortsett» and «Ferdig for nå» call their handlers and send nothing", async () => {
    const user = userEvent.setup();
    const { onContinue, onDone } = show();
    await user.click(screen.getByRole("button", { name: "Fortsett" }));
    expect(onContinue).toHaveBeenCalledOnce();
    await user.click(screen.getByRole("button", { name: "Ferdig for nå" }));
    expect(onDone).toHaveBeenCalledOnce();
  });
});
