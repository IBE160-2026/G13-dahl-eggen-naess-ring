// The savings target and «Aktiviteter i år» in the bank (Story 9.5, FR-57, FR-49, UX-DR23):
// what the card shows from the view's `explain.savings_target` (pinned, after the plan, none
// pinned, cleared, locked), what «Velg» in «Bytt sparemål»'s sheet sends and where focus
// goes, and the closed row with the year's activity spend. The sends are mocked.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { GameAction, PlayerView } from "@/shared/api/client";
import ciStille from "@/shared/test/fixtures/views/ci-stille.json";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

type Outcome = "sent" | "refused" | "logged-out" | "busy";
const sendAction = vi.fn<(action: GameAction, view: PlayerView) => Promise<Outcome>>();
vi.mock("@/shared/api/game", () => ({
  retryNow: () => {},
  sendAction: (action: GameAction, view: PlayerView) => sendAction(action, view),
}));

let snapshot: { envelope: unknown } = { envelope: null };
vi.mock("@/shared/api/store", () => ({ getSnapshot: () => snapshot }));

const announce = vi.fn<(message: string) => void>();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
  clearAnnouncements: () => {},
}));

const { ACTIVITIES_LABEL, CHANGE_LABEL, CHOOSE_LABEL, PICK_LABEL, SHEET_TITLE, SavingsPanel } =
  await import("./SavingsPanel");

const NBSP = " ";
const kr = (digits: string) => `${digits}${NBSP}kr`;
const pct = (text: string) => `${text}${NBSP}%`;

type Explain = NonNullable<PlayerView["explain"]>;
type Target = NonNullable<Explain["savings_target"]>;
type Spend = Explain["activity_spend"];

const CHOICES: Target["choices"] = [
  {
    key: "moped_licence",
    name: "Mopedlappen",
    price: 12000,
    price_text: kr(`12${NBSP}000`),
    status: "open",
    status_text: "Kan kjøpes nå.",
    pinned: false,
  },
  {
    key: "car_licence",
    name: "Billappen",
    price: 32500,
    price_text: kr(`32${NBSP}500`),
    status: "locked",
    status_text: "Kan kjøpes fra januar.",
    pinned: true,
  },
];

// Worked example 25: the car licence pinned in November, 79,8 % when the month opens.
const PINNED: Target = {
  heading: "Sparemål: Billappen",
  target: "car_licence",
  tenths: 798,
  percent_text: pct("79,8"),
  rows: [
    { label: "Pris", amount: 32500, amount_text: kr(`32${NBSP}500`) },
    { label: "Brukskonto og sparekonto", amount: 25920, amount_text: kr(`25${NBSP}920`) },
    { label: "Mangler", amount: 6580, amount_text: kr(`6${NBSP}580`) },
  ],
  status_text: "Kan kjøpes fra januar.",
  after_plan: null,
  before_plan: null,
  empty: null,
  cleared: null,
  sheet_intro: "Sparemålet viser hvor langt du har kommet. Det flytter ingen penger.",
  choices: CHOICES,
  locked: false,
};

const NONE: Target = {
  ...PINNED,
  heading: "Sparemål",
  target: null,
  tenths: null,
  percent_text: null,
  rows: [],
  status_text: null,
  empty: "Velg noe du vil spare til, så ser du hvor langt du har kommet.",
  choices: CHOICES.map((choice) => ({ ...choice, pinned: false })),
};

const SPEND: Spend = {
  rows: [
    { kind: "friends", name: "Venner", amount: 169, amount_text: kr("169") },
    { kind: "concerts", name: "Konserter og arrangementer", amount: 750, amount_text: kr("750") },
  ],
  total: 919,
  total_text: kr("919"),
  total_label: "Sum i år",
  empty: null,
  note: "Aktivitetene i en måned kommer med når måneden er over.",
  last_year: null,
  last_year_total: null,
};

const BASE = ciStille as PlayerView;

function viewWith(target: Target | null, spend: Spend = SPEND): PlayerView {
  return {
    ...BASE,
    explain: { ...BASE.explain!, savings_target: target, activity_spend: spend },
  };
}

function show(target: Target | null, spend: Spend = SPEND) {
  const view = viewWith(target, spend);
  render(<SavingsPanel view={view} pendingAction={null} offline={false} />);
  return view;
}

afterEach(() => {
  sendAction.mockReset();
  announce.mockReset();
  replace.mockReset();
  snapshot = { envelope: null };
});

describe("the savings target", () => {
  it("shows the pinned target's heading, percentage, bar, rows and when it opens", () => {
    show(PINNED);
    const heading = screen.getByRole("heading", { level: 2, name: PINNED.heading });
    expect(heading.nextElementSibling?.textContent).toBe(pct("79,8"));
    const bar = screen.getByRole("progressbar", { name: PINNED.heading });
    expect(bar).toHaveAttribute("aria-valuenow", "798");
    expect(bar).toHaveAttribute("aria-valuemax", "1000");
    expect(bar).toHaveAttribute("aria-valuetext", pct("79,8"));
    expect((bar.firstElementChild as HTMLElement).style.width).toBe("79.8%");
    const terms = screen.getAllByRole("term").map((term) => term.textContent);
    expect(terms).toEqual(["Pris", "Brukskonto og sparekonto", "Mangler"]);
    expect(screen.getByText("Kan kjøpes fra januar.", { selector: "p" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: CHANGE_LABEL })).toBeInTheDocument();
  });

  it("marks the figure after the planned activities with the figure before the plan", () => {
    show({
      ...PINNED,
      tenths: 769,
      percent_text: pct("76,9"),
      after_plan: "Etter planlagte aktiviteter",
      before_plan: `Før planen: ${pct("79,8")}.`,
    });
    const mark = screen.getByText("Etter planlagte aktiviteter");
    expect(mark.closest("p")?.textContent).toBe(
      `Etter planlagte aktiviteter Før planen: ${pct("79,8")}.`,
    );
  });

  it("with none pinned shows the engine's line and «Velg sparemål»", () => {
    show(NONE);
    expect(screen.getByRole("heading", { level: 2, name: "Sparemål" })).toBeInTheDocument();
    expect(screen.queryByRole("progressbar")).toBeNull();
    expect(screen.getByText(NONE.empty!)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: PICK_LABEL })).toBeInTheDocument();
  });

  it("shows the note of a target cleared since the last pin", () => {
    const cleared = "Du har Billappen nå, så sparemålet er fjernet.";
    show({ ...NONE, cleared });
    expect(screen.getByText(cleared)).toBeInTheDocument();
  });

  it("has no button while the view says it is locked", () => {
    show({ ...PINNED, locked: true });
    expect(screen.queryByRole("button", { name: CHANGE_LABEL })).toBeNull();
  });

  it("lists the targets in the sheet and «Velg» pins the one picked, then focus goes home", async () => {
    const view = show(PINNED);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: CHANGE_LABEL }));
    const sheet = screen.getByRole("dialog", { name: SHEET_TITLE });
    const radios = within(sheet).getAllByRole("radio");
    expect(radios.map((radio) => (radio as HTMLInputElement).value)).toEqual([
      "moped_licence",
      "car_licence",
    ]);
    // The one pinned starts checked.
    expect(within(sheet).getByRole("radio", { name: /Billappen/ })).toBeChecked();
    expect(within(sheet).getByText("Kan kjøpes nå.")).toBeInTheDocument();
    sendAction.mockImplementation(async () => {
      snapshot = {
        envelope: { state: { explain: { savings_target: { heading: "Sparemål: Mopedlappen" } } } },
      };
      return "sent";
    });
    await user.click(within(sheet).getByRole("radio", { name: /Mopedlappen/ }));
    await user.click(within(sheet).getByRole("button", { name: CHOOSE_LABEL }));
    expect(sendAction).toHaveBeenCalledWith(
      { type: "pin_savings_target", target: "moped_licence" },
      view,
    );
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.getByRole("heading", { level: 2, name: PINNED.heading })).toHaveFocus();
    expect(announce).toHaveBeenCalledWith("Sparemål: Mopedlappen");
  });

  it("keeps «Velg» locked while the target pinned now is the one picked", async () => {
    show(PINNED);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: CHANGE_LABEL }));
    const sheet = screen.getByRole("dialog", { name: SHEET_TITLE });
    const choose = within(sheet).getByRole("button", { name: CHOOSE_LABEL });
    expect(choose).toHaveAttribute("aria-disabled", "true");
    await user.click(choose);
    expect(sendAction).not.toHaveBeenCalled();
    await user.click(within(sheet).getByRole("radio", { name: /Mopedlappen/ }));
    expect(choose).not.toHaveAttribute("aria-disabled");
  });

  it("falls back to the pinned target when the pick leaves the list", async () => {
    const { rerender } = render(
      <SavingsPanel view={viewWith(PINNED)} pendingAction={null} offline={false} />,
    );
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: CHANGE_LABEL }));
    await user.click(screen.getByRole("radio", { name: /Mopedlappen/ }));
    // The view refreshes with the moped licence taken: it is no longer a choice.
    const left = { ...PINNED, choices: CHOICES.filter((c) => c.key !== "moped_licence") };
    rerender(<SavingsPanel view={viewWith(left)} pendingAction={null} offline={false} />);
    const sheet = screen.getByRole("dialog", { name: SHEET_TITLE });
    expect(within(sheet).getByRole("radio", { name: /Billappen/ })).toBeChecked();
    await user.click(within(sheet).getByRole("button", { name: CHOOSE_LABEL }));
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("closes the sheet to the heading on a refusal, announcing nothing", async () => {
    show(NONE);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: PICK_LABEL }));
    sendAction.mockResolvedValue("refused");
    const sheet = screen.getByRole("dialog", { name: SHEET_TITLE });
    await user.click(within(sheet).getByRole("button", { name: CHOOSE_LABEL }));
    expect(sendAction).toHaveBeenCalledWith(
      { type: "pin_savings_target", target: "moped_licence" },
      expect.anything(),
    );
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.getByRole("heading", { level: 2, name: "Sparemål" })).toHaveFocus();
    expect(announce).not.toHaveBeenCalled();
  });

  it("shows nothing for the target when the view has none to pin", () => {
    show(null);
    expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
    expect(screen.getByRole("button", { name: ACTIVITIES_LABEL })).toBeInTheDocument();
  });
});

describe("«Aktiviteter i år»", () => {
  it("comes directly after the savings target card", () => {
    show(PINNED);
    const heading = screen.getByRole("heading", { level: 2, name: PINNED.heading });
    const card = heading.closest("section")!;
    const toggle = screen.getByRole("button", { name: ACTIVITIES_LABEL });
    expect(card.nextElementSibling).not.toBeNull();
    expect(card.nextElementSibling!.contains(toggle)).toBe(true);
  });

  it("opens in place with each kind's spend and the year's sum", async () => {
    show(null);
    const user = userEvent.setup();
    const toggle = screen.getByRole("button", { name: ACTIVITIES_LABEL });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    await user.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(toggle).toHaveFocus();
    const items = screen.getAllByRole("listitem").map((item) => item.textContent);
    expect(items).toEqual([
      `Venner${kr("169")}`,
      `Konserter og arrangementer${kr("750")}`,
      `Sum i år${kr("919")}`,
    ]);
    expect(screen.getByText(SPEND.note)).toBeInTheDocument();
  });

  it("shows last year's line under the row, without opening it, when the view has one", () => {
    const line = `I fjor brukte du ${kr(`1${NBSP}234`)} på aktiviteter.`;
    show(null, { ...SPEND, last_year: line, last_year_total: 1234 });
    const toggle = screen.getByRole("button", { name: ACTIVITIES_LABEL });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    const shown = screen.getByText(line);
    expect(shown).toBeVisible();
    expect(toggle.parentElement!.nextElementSibling).toBe(shown);
  });

  it("shows no last year's line when the view has none", () => {
    show(null);
    expect(screen.queryByText(/I fjor/)).toBeNull();
  });

  it("holds the engine's one line with no paid activity", async () => {
    const empty: Spend = {
      ...SPEND,
      rows: [],
      total: null,
      total_text: null,
      empty: "Du har ikke betalt for noen aktiviteter i år ennå.",
    };
    show(null, empty);
    await userEvent.setup().click(screen.getByRole("button", { name: ACTIVITIES_LABEL }));
    expect(screen.queryByRole("list")).toBeNull();
    expect(screen.getByText(empty.empty!)).toBeInTheDocument();
  });
});
