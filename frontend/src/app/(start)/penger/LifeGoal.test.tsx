// The life goal's card in the bank (Story 3.6, UX-DR23): the engine's heading, percentage,
// bar, rows and note, per goal, and the marking after the plan (Story 6.1).
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { BANK, GOAL_TEXTS, goalRow, pct, withGoal } from "@/shared/test/fixtures/envelopes";
import { LifeGoal } from "./LifeGoal";

type Card = NonNullable<typeof BANK.life_goal>;

function card(changes: Partial<Card> = {}): Card {
  return withGoal(BANK, changes).life_goal!;
}

/** Each row's label and amount, read from the terms and their definitions. */
function rows(): [string, string][] {
  return screen
    .getAllByRole("term")
    .map((term) => [term.textContent ?? "", term.nextElementSibling?.textContent ?? ""]);
}

describe("LifeGoal", () => {
  it("shows the dumped goal 1 card: heading, percentage beside it and the bar", () => {
    const dumped = BANK.life_goal!;
    render(<LifeGoal goal={dumped} />);
    const heading = screen.getByRole("heading", { level: 2, name: dumped.heading });
    expect(heading).toHaveTextContent(GOAL_TEXTS.heading("Spare til noe stort"));
    expect(heading.nextElementSibling?.textContent).toBe(dumped.percent_text);
    const bar = screen.getByRole("progressbar", { name: dumped.heading });
    expect(bar).toHaveAttribute("aria-valuenow", String(dumped.percent));
    expect(bar).toHaveAttribute("aria-valuemin", "0");
    expect(bar).toHaveAttribute("aria-valuemax", "100");
    expect(bar).toHaveAttribute("aria-valuetext", dumped.percent_text);
    expect(rows()).toEqual(dumped.rows.map((row) => [row.label, row.amount_text]));
  });

  it("shows 42 % with «Spart» and «Målet» for goal 1 at 42 000 kr", () => {
    render(
      <LifeGoal
        goal={card({
          percent: 42,
          percent_text: pct(42),
          rows: [goalRow(GOAL_TEXTS.saved, 42000), goalRow(GOAL_TEXTS.target, 100000)],
        })}
      />,
    );
    expect(screen.getByRole("heading", { level: 2 }).nextElementSibling?.textContent).toBe(pct(42));
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "42");
    // The fill's width is the engine's percent.
    const fill = screen.getByRole("progressbar").firstElementChild as HTMLElement;
    expect(fill.style.width).toBe("42%");
    expect(rows()).toEqual([
      ["Spart", "42 000 kr"],
      ["Målet", "100 000 kr"],
    ]);
  });

  it("shows goal 2's lowest month-end, its debt at 0 kr and the buffer rule", () => {
    const heading = GOAL_TEXTS.heading("Ingen gjeld og en buffer");
    render(
      <LifeGoal
        goal={card({
          goal: "debt_free",
          heading,
          percent: 66,
          percent_text: pct(66),
          rows: [
            goalRow(GOAL_TEXTS.lowest("januar"), 20000),
            goalRow(GOAL_TEXTS.target, 30000),
            goalRow(GOAL_TEXTS.debt, 0),
          ],
          note: GOAL_TEXTS.bufferRule("januar"),
        })}
      />,
    );
    expect(screen.getByRole("progressbar", { name: heading })).toHaveAttribute(
      "aria-valuenow",
      "66",
    );
    expect(rows()).toEqual([
      ["Lavest fra januar", "20 000 kr"],
      ["Målet", "30 000 kr"],
      ["Gjeld", "0 kr"],
    ]);
    expect(screen.getByText(GOAL_TEXTS.bufferRule("januar"))).toBeInTheDocument();
  });

  it("shows goal 3 after the purchase with available money alone and the bought note", () => {
    render(
      <LifeGoal
        goal={card({
          goal: "experience",
          heading: GOAL_TEXTS.heading("En stor opplevelse"),
          percent: 100,
          percent_text: pct(100),
          rows: [goalRow(GOAL_TEXTS.available, 1200)],
          note: GOAL_TEXTS.bought,
        })}
      />,
    );
    expect(rows()).toEqual([["Tilgjengelig", "1 200 kr"]]);
    expect(screen.getByText(GOAL_TEXTS.bought)).toBeInTheDocument();
  });

  it("marks a figure after the plan with the figure before it, and nothing otherwise", () => {
    const { rerender } = render(<LifeGoal goal={card()} />);
    expect(screen.queryByText(GOAL_TEXTS.afterPlan)).not.toBeInTheDocument();
    rerender(
      <LifeGoal
        goal={card({
          percent: 38,
          percent_text: pct(38),
          after_plan: GOAL_TEXTS.afterPlan,
          before_plan: GOAL_TEXTS.beforePlan(pct(40)),
        })}
      />,
    );
    const mark = screen.getByText(GOAL_TEXTS.afterPlan);
    expect(mark.closest("p")?.textContent).toBe(
      `${GOAL_TEXTS.afterPlan} ${GOAL_TEXTS.beforePlan(pct(40))}`,
    );
  });
});
