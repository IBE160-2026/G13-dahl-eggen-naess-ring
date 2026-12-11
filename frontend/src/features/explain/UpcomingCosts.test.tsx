// «Hva kommer neste måned» (Story 9.4, FR-57, UX-DR23): closed in the bank, opened in place
// with the engine's rows, the total and the note; one line when empty or in month 60.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { components } from "@/shared/api/schema";
import { UpcomingCosts, UPCOMING_LABEL } from "./UpcomingCosts";

type Upcoming = components["schemas"]["ExplainUpcoming"];

const NBSP = " ";

// Month 36 on v1 with a job and a moped: next month's tax, the mobile and the insurance.
const MONTH_36: Upcoming = {
  rows: [
    { key: "work.tax", text: "Skatt", amount: -412, amount_text: `−412${NBSP}kr`, balance: false },
    {
      key: "money.cost_mobile",
      text: "Mobilabonnement",
      amount: -299,
      amount_text: `−299${NBSP}kr`,
      balance: false,
    },
    {
      key: "belongings.moped_insurance",
      text: "Mopedforsikring",
      amount: -250,
      amount_text: `−250${NBSP}kr`,
      balance: false,
    },
    // Epic 7's card: its current balance, out of the total.
    {
      key: "credit.card",
      text: "Kortet skylder nå",
      amount: -1200,
      amount_text: `−1${NBSP}200${NBSP}kr`,
      balance: true,
    },
  ],
  total: -961,
  total_text: `−961${NBSP}kr`,
  total_label: "Sum neste måned",
  note: "Hverdagsforbruket kommer i tillegg. Det er en del av lønna di.",
  empty: null,
};

const EMPTY: Upcoming = {
  rows: [],
  total: null,
  total_text: null,
  total_label: "Sum neste måned",
  note: null,
  empty: "Ingen kjente kostnader neste måned.",
};

const LAST: Upcoming = {
  ...EMPTY,
  empty: "Dette er siste måned. Det kommer ingen flere kostnader.",
};

function panelOf(toggle: HTMLElement): HTMLElement {
  return document.getElementById(toggle.getAttribute("aria-controls")!)!;
}

describe("UpcomingCosts", () => {
  it("is closed, opens in place with focus kept, and closes again", async () => {
    const user = userEvent.setup();
    render(<UpcomingCosts upcoming={MONTH_36} />);
    const toggle = screen.getByRole("button", { name: UPCOMING_LABEL });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(panelOf(toggle)).not.toBeVisible();
    await user.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(toggle).toHaveFocus();
    expect(panelOf(toggle)).toBeVisible();
    await user.keyboard("{Enter}");
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(toggle).toHaveFocus();
  });

  it("lists the charges, then the total, then the balance, then the note", async () => {
    render(<UpcomingCosts upcoming={MONTH_36} />);
    const toggle = screen.getByRole("button", { name: UPCOMING_LABEL });
    await userEvent.setup().click(toggle);
    const items = within(panelOf(toggle)).getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual([
      `Skatt−412${NBSP}kr`,
      `Mobilabonnement−299${NBSP}kr`,
      `Mopedforsikring−250${NBSP}kr`,
      `Sum neste måned−961${NBSP}kr`,
      `Kortet skylder nå−1${NBSP}200${NBSP}kr`,
    ]);
    expect(within(panelOf(toggle)).getByText(MONTH_36.note!)).toBeVisible();
    // Charges are money out, the total has no key, the balance is muted (no charge).
    const keys = items.map((item) => item.querySelector("[data-key]")?.getAttribute("data-key"));
    expect(keys).toEqual(["out", "out", "out", "none", "move"]);
  });

  it("shows the engine's line when nothing is known, with no list", async () => {
    render(<UpcomingCosts upcoming={EMPTY} />);
    const toggle = screen.getByRole("button", { name: UPCOMING_LABEL });
    await userEvent.setup().click(toggle);
    const panel = panelOf(toggle);
    expect(within(panel).getByText(EMPTY.empty!)).toBeVisible();
    expect(within(panel).queryByRole("list")).toBeNull();
  });

  it("says in month 60 that nothing more comes, with no note", async () => {
    render(<UpcomingCosts upcoming={LAST} />);
    const toggle = screen.getByRole("button", { name: UPCOMING_LABEL });
    await userEvent.setup().click(toggle);
    expect(within(panelOf(toggle)).getByText(LAST.empty!)).toBeVisible();
    expect(screen.queryByText(/Hverdagsforbruket/)).toBeNull();
  });
});
