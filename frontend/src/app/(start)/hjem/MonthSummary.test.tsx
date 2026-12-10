// «Hva gikk pengene til?» (Story 3.3, UX-DR29): closed under the chips, opened in place,
// hidden with no row. The rows are the engine's; month 37's are the spec's AC 1.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { PlayerView } from "@/shared/api/client";
import { HUB_VIEW } from "@/shared/test/fixtures/envelopes";
import { Hub } from "./Hub";
import { MonthSummary, SUMMARY_LABEL } from "./MonthSummary";

vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn() }) }));
vi.mock("@/shared/api/game", () => ({ sendAction: vi.fn(), retryNow: vi.fn() }));

type Row = NonNullable<PlayerView["hub"]>["month_summary"][number];

const MONTH_37: Row[] = [
  {
    id: "money.costs",
    title: "Faste utgifter",
    amount: -537,
    amount_text: "−537 kr",
    meta: "Mobilabonnement, Månedskort",
    key: "out",
  },
  {
    id: "money.bills",
    title: "Fra nå betaler du mobilen og månedskortet selv. Før betalte foreldrene dine dem.",
    amount: null,
    amount_text: null,
    meta: null,
    key: "out",
  },
];

const SPENDING: Row = {
  id: "money.spending",
  title: "Hverdagsforbruk",
  amount: -9500,
  amount_text: "−9 500 kr",
  meta: "Takeaway, nye klær ofte og mye snacks og brus.",
  key: "out",
};

// Story 3.4: the month's automatic transfers from savings, summed, a move.
const COVER: Row = {
  id: "money.cover",
  title: "Flyttet fra sparekontoen",
  amount: 675,
  amount_text: "675 kr",
  meta: "Brukskontoen hadde ikke nok.",
  key: "move",
};

describe("MonthSummary", () => {
  it("is closed, and opens in place to the costs row and the bills line (month 37)", async () => {
    render(<MonthSummary rows={MONTH_37} />);
    const toggle = screen.getByRole("button", { name: SUMMARY_LABEL });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("Faste utgifter")).not.toBeVisible();
    await userEvent.setup().click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(toggle).toHaveFocus();
    const panel = document.getElementById(toggle.getAttribute("aria-controls")!)!;
    const rows = within(panel).getAllByRole("listitem");
    expect(rows).toHaveLength(2);
    expect(rows[0]).toHaveTextContent("Faste utgifter");
    expect(rows[0].textContent).toContain(MONTH_37[0].amount_text);
    expect(rows[0]).toHaveTextContent("Mobilabonnement, Månedskort");
    expect(rows[1]).toHaveTextContent(MONTH_37[1].title);
    await userEvent.setup().click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "false");
  });

  it("shows the spending with the level's examples and no amount of their own", async () => {
    render(<MonthSummary rows={[SPENDING]} />);
    await userEvent.setup().click(screen.getByRole("button", { name: SUMMARY_LABEL }));
    const row = screen.getByRole("listitem");
    expect(row).toHaveTextContent("Hverdagsforbruk");
    expect(within(row).getByText(SPENDING.meta!)).toBeVisible();
    expect(row.textContent!.match(/kr/g)).toHaveLength(1);
  });

  it("shows the automatic transfer from savings as a move, after the costs", async () => {
    const [costs, bills] = MONTH_37;
    render(<MonthSummary rows={[costs, COVER, bills]} />);
    await userEvent.setup().click(screen.getByRole("button", { name: SUMMARY_LABEL }));
    const rows = screen.getAllByRole("listitem");
    expect(rows).toHaveLength(3);
    expect(rows[1]).toHaveTextContent("Flyttet fra sparekontoen");
    expect(rows[1].textContent).toContain(COVER.amount_text);
    expect(within(rows[1]).getByText("Brukskontoen hadde ikke nok.")).toBeVisible();
    // The mark says what kind of money it is: a move, not money out.
    expect(rows[1].querySelector("[data-key]")).toHaveAttribute("data-key", "move");
    expect(rows[0].querySelector("[data-key]")).toHaveAttribute("data-key", "out");
  });

  it("is hidden with no row", () => {
    const { container } = render(<MonthSummary rows={[]} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("sits under the chips in «Denne måneden» on Hjem, only when it has rows", () => {
    const hub = { ...HUB_VIEW.hub!, month_summary: MONTH_37 };
    const { rerender } = render(
      <Hub view={HUB_VIEW} hub={hub} pendingAction={null} offline={false} chrome={null} />,
    );
    const month = screen.getByRole("region", { name: "Denne måneden" });
    expect(within(month).getByRole("button", { name: SUMMARY_LABEL })).toBeInTheDocument();
    rerender(
      <Hub
        view={HUB_VIEW}
        hub={{ ...hub, month_summary: [] }}
        pendingAction={null}
        offline={false}
        chrome={null}
      />,
    );
    expect(screen.queryByRole("button", { name: SUMMARY_LABEL })).toBeNull();
  });

  it("starts closed again when the month changes without Hjem remounting", async () => {
    const hub = { ...HUB_VIEW.hub!, month_summary: MONTH_37 };
    const { rerender } = render(
      <Hub view={HUB_VIEW} hub={hub} pendingAction={null} offline={false} chrome={null} />,
    );
    await userEvent.setup().click(screen.getByRole("button", { name: SUMMARY_LABEL }));
    expect(screen.getByRole("button", { name: SUMMARY_LABEL })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
    const calendar = HUB_VIEW.calendar!;
    const next: PlayerView = { ...HUB_VIEW, calendar: { ...calendar, month: calendar.month + 1 } };
    rerender(<Hub view={next} hub={hub} pendingAction={null} offline={false} chrome={null} />);
    expect(screen.getByRole("button", { name: SUMMARY_LABEL })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
  });
});
