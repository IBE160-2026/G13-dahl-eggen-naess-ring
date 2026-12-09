// The year chart (Story 4.2) on the dumped December (ci-aarsslutt: January-November closed,
// December open) and on a year upgraded mid-year, built from it.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CALENDAR, YEAR_END_VIEW } from "@/shared/test/fixtures/envelopes";
import type { YearMonth, YearSoFar } from "./YearChart";

const announce = vi.fn<(message: string) => void>();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
  clearAnnouncements: () => {},
}));

const { YearChart, monthSummary, NO_FIGURES, TABLE_LABEL } = await import("./YearChart");

const YEAR = YEAR_END_VIEW.year!;
const DECEMBER = YEAR.months[11]!;

afterEach(() => announce.mockReset());

function show(months: (YearMonth | null)[] = YEAR.months, soFar: YearSoFar = YEAR.so_far) {
  render(<YearChart months={months} soFar={soFar} labels={CALENDAR.month_labels} />);
}

const chart = () => screen.getByRole("group", { name: "Inn og ut per måned" });
const columns = () => within(chart()).getAllByRole("button");
const previous = () => screen.getByRole("button", { name: "Forrige måned" });
const next = () => screen.getByRole("button", { name: "Neste måned" });
const detail = () => screen.getByTestId("year-detail");
const label = (month: YearMonth) => monthSummary(month as Parameters<typeof monthSummary>[0]);

/** July of a year upgraded mid-year: only May closed with totals, July open, the rest later. */
function midYear(): (YearMonth | null)[] {
  const unknown = (index: number): YearMonth => ({
    ...YEAR.months[index]!,
    unknown: true,
    open: false,
    figures: null,
  });
  return [
    unknown(0),
    unknown(1),
    unknown(2),
    unknown(3),
    { ...YEAR.months[1]!, month: 5, name: "Mai", label: "mai" },
    unknown(5),
    { ...YEAR.months[0]!, month: 7, name: "Juli", label: "jul", open: true },
    ...Array<null>(5).fill(null),
  ];
}

describe("YearChart (surface 19)", () => {
  it("opens on the open month: twelve toggle buttons, December pressed, its figures shown", () => {
    show();
    expect(columns()).toHaveLength(12);
    expect(columns().map((c) => c.textContent)).toEqual(
      YEAR.months.map((m) => `${label(m!)}${m!.label}`),
    );
    YEAR.months.forEach((m, index) => expect(columns()[index]).toHaveAccessibleName(label(m!)));
    expect(columns()[11]).toHaveAttribute("aria-pressed", "true");
    expect(columns().filter((c) => c.getAttribute("aria-pressed") === "true")).toHaveLength(1);
    expect(screen.getByRole("heading", { level: 3 })).toHaveTextContent("Desember · Åpent nå");
    const { money_in, money_out, interest_earned } = DECEMBER.figures!;
    expect(detail().textContent).toBe(
      `Inn${money_in.text}Ut${money_out.text}Rente${interest_earned.text}`,
    );
    // Nothing is read on opening, and no element is a second live region (AD-19).
    expect(announce).not.toHaveBeenCalled();
    expect(screen.queryByRole("status")).toBeNull();
    // The open month is the last one with figures: «Neste» has the locked look.
    expect(next()).toHaveAttribute("aria-disabled", "true");
    expect(previous()).not.toHaveAttribute("aria-disabled");
  });

  it("scales the up bars to the largest income, the down bars to the largest spending, the strip to its own max", () => {
    show();
    const months = YEAR.months.map((m) => m!.figures!);
    // A button's children: its hidden name, the up bar, the baseline, the down bar, the label.
    const up = columns().map((c) => (c.children[1] as HTMLElement).style.height);
    const down = columns().map((c) => (c.children[3] as HTMLElement).style.height);
    const strip = chart().nextElementSibling!.nextElementSibling!;
    const rate = [...strip.querySelectorAll("i")].map((i) => i.style.height);
    const most = (values: number[]) => values.indexOf(Math.max(...values));
    expect(up[most(months.map((f) => f.money_in.amount))]).toBe("96px");
    expect(down[most(months.map((f) => -f.money_out.amount))]).toBe("72px");
    months.forEach((f, index) => {
      if (f.money_out.amount !== 0) expect(down[index]).not.toBe("0px");
      if (f.interest_earned.amount > 0) expect(rate[index]).not.toBe("0px");
    });
    expect(months.some((f) => f.money_out.amount !== 0)).toBe(true);
    expect(months.some((f) => f.interest_earned.amount > 0)).toBe(true);
  });

  it("scales each bar to its own max, with a 3px floor for a small amount above 0", () => {
    const figure = (amount: number) => ({ amount, text: `${amount} kr` });
    const month = (index: number, money: [number, number, number]): YearMonth => ({
      ...YEAR.months[index]!,
      open: false,
      figures: {
        ...YEAR.months[index]!.figures!,
        money_in: figure(money[0]),
        money_out: figure(-money[1]),
        interest_earned: figure(money[2]),
      },
    });
    show([
      month(0, [20000, 8000, 40]),
      month(1, [10000, 2000, 10]),
      month(2, [50, 16000, 0]),
      month(3, [0, 0, 0]),
      ...Array<null>(8).fill(null),
    ]);
    const up = columns().map((c) => (c.children[1] as HTMLElement).style.height);
    const down = columns().map((c) => (c.children[3] as HTMLElement).style.height);
    const strip = chart().nextElementSibling!.nextElementSibling!;
    const rate = [...strip.querySelectorAll("i")].map((i) => i.style.height);
    expect(up).toEqual(["96px", "48px", "3px", "0px"]);
    expect(down).toEqual(["36px", "9px", "72px", "0px"]);
    expect(rate.slice(0, 4)).toEqual(["40px", "10px", "0px", "0px"]);
  });

  it("a month's button shows its three figures and announces them once", async () => {
    const user = userEvent.setup();
    show();
    await user.click(columns()[0]);
    const january = YEAR.months[0]!;
    expect(columns()[0]).toHaveAttribute("aria-pressed", "true");
    expect(announce).toHaveBeenCalledOnce();
    expect(announce).toHaveBeenCalledWith(
      `Januar: inn ${january.figures!.money_in.text}, ut ${january.figures!.money_out.text}, rente ${january.figures!.interest_earned.text}`,
    );
    for (const figure of [january.figures!.money_in, january.figures!.money_out]) {
      expect(within(detail()).getByText(figure.text, { normalizer: (t) => t })).toBeVisible();
    }
    // January is the first month with figures: «Forrige» is locked and does nothing.
    expect(previous()).toHaveAttribute("aria-disabled", "true");
    await user.click(previous());
    expect(announce).toHaveBeenCalledOnce();
    expect(previous()).toHaveFocus();
  });

  it("the arrows step through the months and keep focus", async () => {
    const user = userEvent.setup();
    show();
    await user.click(previous());
    expect(previous()).toHaveFocus();
    expect(columns()[10]).toHaveAttribute("aria-pressed", "true");
    expect(announce).toHaveBeenLastCalledWith(label(YEAR.months[10]!));
    expect(screen.getByRole("heading", { level: 3 })).toHaveTextContent("November");
    await user.click(next());
    expect(columns()[11]).toHaveAttribute("aria-pressed", "true");
    expect(announce).toHaveBeenCalledTimes(2);
  });

  it("a later month is no button, and an unknown month reads «Ingen tall» and is inert", async () => {
    const user = userEvent.setup();
    const months = midYear();
    show(months, { ...YEAR.so_far, from_month_name: "mai" });
    // Only May and July have figures.
    expect(columns()).toHaveLength(2);
    expect(columns()[0]).toHaveAccessibleName(/^Mai: inn /);
    expect(columns()[1]).toHaveAttribute("aria-pressed", "true");
    const unknown = within(chart()).getAllByRole("img");
    expect(unknown).toHaveLength(5);
    expect(unknown[0]).toHaveAccessibleName(`Januar: ${NO_FIGURES}`);
    // The later months are hidden: no button, nothing to pick.
    const later = chart().querySelectorAll('[data-state="later"]');
    expect(later).toHaveLength(5);
    for (const column of later) expect(column).toHaveAttribute("aria-hidden", "true");
    // They have no entry, so their labels come from the calendar's twelve.
    expect([...later].map((column) => column.textContent)).toEqual(CALENDAR.month_labels.slice(7));
    // The arrows skip the unknown June.
    await user.click(previous());
    expect(columns()[0]).toHaveAttribute("aria-pressed", "true");
    expect(previous()).toHaveAttribute("aria-disabled", "true");
    expect(screen.getByTestId("year-so-far")).toHaveTextContent(/^Året så langt, fra mai: inn /);
    // The table lists the months with figures only.
    const rows = within(screen.getByRole("table")).getAllByRole("row");
    expect(rows).toHaveLength(3);
  });

  it("the year so far and the table show the engine's figures for every month with figures", async () => {
    const user = userEvent.setup();
    show();
    const soFar = screen.getByTestId("year-so-far");
    expect(soFar.textContent).toBe(
      `Året så langt: inn ${YEAR.so_far.figures.money_in.text}, ut ${YEAR.so_far.figures.money_out.text}, rente ${YEAR.so_far.figures.interest_earned.text}`,
    );
    const table = screen.getByRole("table", { hidden: true });
    expect(table).not.toBeVisible();
    await user.click(screen.getByText(TABLE_LABEL));
    expect(table).toBeVisible();
    const rows = within(table).getAllByRole("row").slice(1);
    expect(rows).toHaveLength(12);
    expect(rows.map((row) => row.textContent)).toEqual(
      YEAR.months.map(
        (m) =>
          `${m!.name}${m!.open ? " · Åpent nå" : ""}${m!.figures!.money_in.text}${m!.figures!.money_out.text}${m!.figures!.interest_earned.text}`,
      ),
    );
  });
});
