// The card offer and the card panel (Story 7.1, FR-26, UX-DR24, UX-DR44): what they show
// from the view's `credit` part, what each control sends, the stepper, and the amount
// refusals at their own fields. The sends are mocked; the bank's wiring is BankStatus's.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { GameAction, PlayerView } from "@/shared/api/client";
import ciSiste from "@/shared/test/fixtures/views/ci-siste.json";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

type Outcome = "sent" | "refused" | "logged-out";
const sendAction = vi.fn<(action: GameAction, view: PlayerView) => Promise<Outcome>>();
const dismissRefusal = vi.fn();
vi.mock("@/shared/api/game", () => ({
  AMOUNT_REFUSALS: new Set([
    "amount_not_whole",
    "amount_not_positive",
    "amount_out_of_range",
    "amount_not_in_steps",
  ]),
  dismissRefusal: () => dismissRefusal(),
  holdAmountField: () => () => {},
  sendAction: (action: GameAction, view: PlayerView) => sendAction(action, view),
}));

let snapshot: { refusal: { code: string; message: string } | null; envelope: unknown } = {
  refusal: null,
  envelope: null,
};
vi.mock("@/shared/api/store", () => ({ getSnapshot: () => snapshot }));

const announce = vi.fn<(message: string) => void>();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
  clearAnnouncements: () => {},
}));

const { CardPanel, payOverdueLabel } = await import("./CardPanel");
const { CardOffer, TAKEN_MESSAGE } = await import("./CardOffer");
const { stepped } = await import("./Stepper");

const NBSP = " ";
const VIEW = ciSiste as PlayerView;
type CreditPart = NonNullable<PlayerView["credit"]>;
type CardData = NonNullable<CreditPart["card"]>;
/** The dumped offer (ci-siste, month 60, test-v1: no item, so the teaser's name). That life
 *  has no job, so the engine locks it; unlocked here, as with a steady wage. */
const DUMPED = VIEW.credit!.offer!;
const OFFER = { ...DUMPED, locked_reason: null };

function range(min: number, max: number, step: number) {
  const minText = `${min}${NBSP}kr`;
  const maxText = `${max}${NBSP}kr`;
  return {
    min,
    max,
    step,
    min_text: minText,
    max_text: maxText,
    range_hint: `Fra ${minText} til ${maxText}`,
    range_error: `Velg et beløp fra ${minText} til ${maxText}.`,
  };
}

const CARD: CardData = {
  name: "Kredittkort",
  sub: `Grense 10${NBSP}000${NBSP}kr`,
  balance: 2960,
  balance_text: `−2${NBSP}960${NBSP}kr`,
  limit: 10000,
  rows: [
    { label: "Brukt av grensen", value: `2${NBSP}960${NBSP}kr av 10${NBSP}000${NBSP}kr` },
    { label: "Rente per år", value: `22,6${NBSP}%` },
    { label: "Rente denne måneden", value: `60${NBSP}kr` },
  ],
  overdue: 0,
  overdue_text: `0${NBSP}kr`,
  overdue_label: null,
  overdue_locked_reason: null,
  choices: OFFER.choices.map((choice) => ({ ...choice, current: choice.mode === "full" })),
  fixed: range(200, 10000, 100),
  fixed_amount: null,
  applies_text: "Gjelder fra neste regning.",
  payment_locked_reason: null,
  extra: { range: range(1, 2960, 1), locked_reason: null },
  use: {
    label: "Bruk kortet",
    on: false,
    sub: "Kjøp betales fra kontoene dine.",
    full_note: null,
    locked_reason: null,
  },
  results: [],
};
const USE_ON = "Kjøp som kan betales med kort, går på kortet når det er plass under grensen.";

const credit = (card: Partial<CardData> = {}): CreditPart => ({
  offer: null,
  card: { ...CARD, ...card },
});

function showCard(card: Partial<CardData> = {}) {
  render(<CardPanel view={VIEW} credit={credit(card)} pendingAction={null} offline={false} />);
}

afterEach(() => {
  sendAction.mockReset();
  dismissRefusal.mockReset();
  announce.mockReset();
  snapshot = { refusal: null, envelope: null };
});

describe("the stepper's step", () => {
  it("moves one step, snapped to the step and within the range", () => {
    const r = { min: 400, max: 1000, step: 100, range_hint: "" };
    expect(stepped("400", r, 1)).toBe(500);
    expect(stepped("450", r, 1)).toBe(500);
    expect(stepped("450", r, -1)).toBe(400);
    expect(stepped("400", r, -1)).toBe(400);
    expect(stepped("1000", r, 1)).toBe(1000);
    expect(stepped("tull", r, 1)).toBe(400);
  });
});

describe("the card offer", () => {
  it("shows the engine's texts and takes the card with the whole bill", async () => {
    const user = userEvent.setup();
    sendAction.mockResolvedValue("sent");
    render(
      <CardOffer view={VIEW} offer={OFFER} pendingAction={null} offline={false} headingId="o" />,
    );
    const card = within(screen.getByRole("region", { name: OFFER.name }));
    expect(card.getByText(OFFER.teaching)).toBeInTheDocument();
    expect(card.getAllByRole("listitem").map((row) => row.textContent)).toEqual([
      `${OFFER.limit_label}${OFFER.limit_text}`,
      `${OFFER.rate_label}${OFFER.rate_text}`,
      `${OFFER.cost_label}${OFFER.cost_text}`,
    ]);
    expect(card.getAllByRole("radio")).toHaveLength(3);
    expect(card.getByRole("radio", { name: new RegExp(OFFER.choices[0].title) })).toBeChecked();
    await user.click(card.getByRole("button", { name: OFFER.action_label }));
    expect(sendAction).toHaveBeenCalledWith({ type: "take_card", payment: { mode: "full" } }, VIEW);
    await waitFor(() => expect(announce).toHaveBeenCalledWith(TAKEN_MESSAGE));
  });

  it("opens the stepper for a fixed amount, from the engine's lowest value", async () => {
    const user = userEvent.setup();
    sendAction.mockResolvedValue("sent");
    render(
      <CardOffer view={VIEW} offer={OFFER} pendingAction={null} offline={false} headingId="o" />,
    );
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
    await user.click(screen.getByRole("radio", { name: new RegExp(OFFER.choices[2].title) }));
    const field = screen.getByRole("textbox", { name: "Fast beløp hver måned" });
    expect(field).toHaveValue(String(OFFER.fixed.min));
    expect(field).toHaveAccessibleDescription(OFFER.fixed.range_hint);
    // At the lowest value «Mindre» is locked; «Mer» adds one step.
    expect(screen.getByRole("button", { name: "Mindre" })).toHaveAttribute("aria-disabled", "true");
    await user.click(screen.getByRole("button", { name: "Mer" }));
    expect(field).toHaveValue(String(OFFER.fixed.min + OFFER.fixed.step));
    await user.click(screen.getByRole("button", { name: OFFER.action_label }));
    expect(sendAction).toHaveBeenCalledWith(
      {
        type: "take_card",
        payment: { mode: "fixed", amount: OFFER.fixed.min + OFFER.fixed.step },
      },
      VIEW,
    );
  });

  it("shows a fixed amount's refusal at the stepper", async () => {
    const user = userEvent.setup();
    sendAction.mockResolvedValue("refused");
    snapshot = {
      refusal: { code: "amount_not_in_steps", message: "Velg et beløp i hele hundrelapper." },
      envelope: null,
    };
    render(
      <CardOffer view={VIEW} offer={OFFER} pendingAction={null} offline={false} headingId="o" />,
    );
    await user.click(screen.getByRole("radio", { name: new RegExp(OFFER.choices[2].title) }));
    const field = screen.getByRole("textbox", { name: "Fast beløp hver måned" });
    await user.clear(field);
    await user.type(field, "150");
    await user.click(screen.getByRole("button", { name: OFFER.action_label }));
    expect(await screen.findByText("Velg et beløp i hele hundrelapper.")).toBeInTheDocument();
    expect(field).toHaveFocus();
    await waitFor(() => expect(dismissRefusal).toHaveBeenCalled());
  });

  it("is a locked button with the engine's reason, and sends nothing", async () => {
    const user = userEvent.setup();
    // The dumped life has no steady wage (rule 8).
    const reason = DUMPED.locked_reason!;
    expect(reason).toBeTruthy();
    render(
      <CardOffer view={VIEW} offer={DUMPED} pendingAction={null} offline={false} headingId="o" />,
    );
    const take = screen.getByRole("button", { name: OFFER.action_label });
    expect(take).toHaveAttribute("aria-disabled", "true");
    expect(take).toHaveAccessibleDescription(reason);
    await user.click(take);
    expect(sendAction).not.toHaveBeenCalled();
  });
});

describe("the card panel", () => {
  it("shows nothing before 18", () => {
    const { container } = render(
      <CardPanel
        view={VIEW}
        credit={{ offer: null, card: null }}
        pendingAction={null}
        offline={false}
      />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("shows the card row and its key-value rows", () => {
    showCard();
    const panel = within(screen.getByRole("region", { name: "Kredittkort" }));
    expect(panel.getAllByRole("listitem").map((row) => row.textContent)).toEqual([
      `${CARD.name}${CARD.sub}${CARD.balance_text}`,
      ...CARD.rows.map((row) => `${row.label}${row.value}`),
    ]);
    expect(panel.getByText(CARD.applies_text)).toBeInTheDocument();
  });

  it("sends a pick of the minimum at once and announces when it applies", async () => {
    const user = userEvent.setup();
    sendAction.mockResolvedValue("sent");
    showCard();
    await user.click(screen.getByRole("radio", { name: new RegExp(CARD.choices[1].title) }));
    expect(sendAction).toHaveBeenCalledWith(
      { type: "set_card_payment", payment: { mode: "minimum" } },
      VIEW,
    );
    await waitFor(() =>
      expect(announce).toHaveBeenCalledWith(`${CARD.choices[1].title}. ${CARD.applies_text}`),
    );
  });

  it("sends a fixed amount with «Bruk fast beløp»", async () => {
    const user = userEvent.setup();
    sendAction.mockResolvedValue("sent");
    showCard();
    await user.click(screen.getByRole("radio", { name: new RegExp(CARD.choices[2].title) }));
    expect(sendAction).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Mer" }));
    await user.click(screen.getByRole("button", { name: "Bruk fast beløp" }));
    expect(sendAction).toHaveBeenCalledWith(
      { type: "set_card_payment", payment: { mode: "fixed", amount: 300 } },
      VIEW,
    );
  });

  it("pays the overdue amount with «Betal … nå»", async () => {
    const user = userEvent.setup();
    sendAction.mockResolvedValue("sent");
    const overdue = { overdue: 200, overdue_text: `200${NBSP}kr`, overdue_label: "Ikke betalt" };
    showCard(overdue);
    expect(screen.getByText("Ikke betalt")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: payOverdueLabel(overdue.overdue_text) }));
    expect(sendAction).toHaveBeenCalledWith({ type: "pay_card", amount: 200 }, VIEW);
  });

  it("moves focus to the crisis check after paying the overdue amount (Story 7.5)", async () => {
    const user = userEvent.setup();
    sendAction.mockResolvedValue("sent");
    const overdue = { overdue: 200, overdue_text: `200${NBSP}kr`, overdue_label: "Ikke betalt" };
    render(
      <>
        <div id="crisis-check" tabIndex={-1}>
          Kortet er betalt
        </div>
        <CardPanel view={VIEW} credit={credit(overdue)} pendingAction={null} offline={false} />
      </>,
    );
    await user.click(screen.getByRole("button", { name: payOverdueLabel(overdue.overdue_text) }));
    await vi.waitFor(() => expect(document.getElementById("crisis-check")).toHaveFocus());
  });

  it("pays extra, and shows an out-of-range refusal with the refused view's range", async () => {
    const user = userEvent.setup();
    sendAction.mockResolvedValue("refused");
    const after = range(1, 2000, 1);
    snapshot = {
      refusal: { code: "amount_out_of_range", message: "Fra serveren." },
      envelope: { state: { credit: credit({ extra: { range: after, locked_reason: null } }) } },
    };
    showCard();
    const field = screen.getByRole("textbox", { name: "Beløp å betale" });
    expect(field).toHaveAccessibleDescription(CARD.extra.range.range_hint);
    await user.type(field, "2500");
    await user.click(screen.getByRole("button", { name: "Betal" }));
    expect(sendAction).toHaveBeenCalledWith({ type: "pay_card", amount: 2500 }, VIEW);
    expect(await screen.findByText(after.range_error)).toBeInTheDocument();
    expect(field).toHaveValue("2500");
  });

  it("locks «Betal» with the engine's reason when nothing is owed", () => {
    showCard({
      extra: { range: range(1, 1, 1), locked_reason: "Du skylder ingenting på kortet." },
    });
    const pay = screen.getByRole("button", { name: "Betal" });
    expect(pay).toHaveAttribute("aria-disabled", "true");
    expect(pay).toHaveAccessibleDescription("Du skylder ingenting på kortet.");
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  });

  it("starts a new fixed amount at the engine's lowest value now, after the balance grew", async () => {
    const user = userEvent.setup();
    const { rerender } = render(
      <CardPanel view={VIEW} credit={credit()} pendingAction={null} offline={false} />,
    );
    // Purchases on the card in the same visit raise the lowest fixed amount to 400 kr.
    rerender(
      <CardPanel
        view={VIEW}
        credit={credit({ fixed: range(400, 10000, 100) })}
        pendingAction={null}
        offline={false}
      />,
    );
    await user.click(screen.getByRole("radio", { name: new RegExp(CARD.choices[2].title) }));
    expect(screen.getByRole("textbox", { name: "Fast beløp hver måned" })).toHaveValue("400");
  });

  it("keeps the fixed amount in use when the card already pays one", () => {
    showCard({
      choices: CARD.choices.map((choice) => ({ ...choice, current: choice.mode === "fixed" })),
      fixed_amount: 700,
    });
    expect(screen.getByRole("textbox", { name: "Fast beløp hver måned" })).toHaveValue("700");
  });
});

describe("«Bruk kortet»", () => {
  it("is a switch with the engine's sub line, sends the other state and keeps focus", async () => {
    const user = userEvent.setup();
    sendAction.mockResolvedValue("sent");
    snapshot = {
      refusal: null,
      envelope: { state: { credit: credit({ use: { ...CARD.use, on: true, sub: USE_ON } }) } },
    };
    showCard();
    const toggle = screen.getByRole("switch", { name: /Bruk kortet/ });
    expect(toggle).not.toBeChecked();
    expect(toggle).toHaveAccessibleDescription(CARD.use.sub);
    await user.click(toggle);
    expect(sendAction).toHaveBeenCalledWith({ type: "set_card_use", on: true }, VIEW);
    await waitFor(() => expect(announce).toHaveBeenCalledWith(USE_ON));
    expect(toggle).toHaveFocus();
  });

  it("turns card use off when it is on", async () => {
    const user = userEvent.setup();
    sendAction.mockResolvedValue("sent");
    showCard({ use: { ...CARD.use, on: true, sub: USE_ON } });
    const toggle = screen.getByRole("switch", { name: /Bruk kortet/ });
    expect(toggle).toBeChecked();
    await user.click(toggle);
    expect(sendAction).toHaveBeenCalledWith({ type: "set_card_use", on: false }, VIEW);
  });

  it("is locked with the engine's reason and sends nothing", async () => {
    const user = userEvent.setup();
    const reason = "Spillet er avsluttet, så du kan ikke gjøre endringer på kortet.";
    showCard({ use: { ...CARD.use, locked_reason: reason } });
    const toggle = screen.getByRole("switch", { name: /Bruk kortet/ });
    expect(toggle).toHaveAttribute("aria-disabled", "true");
    expect(toggle).toHaveAccessibleDescription(`${CARD.use.sub} ${reason}`);
    await user.click(toggle);
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("is locked offline", async () => {
    const user = userEvent.setup();
    render(<CardPanel view={VIEW} credit={credit()} pendingAction={null} offline />);
    await user.click(screen.getByRole("switch", { name: /Bruk kortet/ }));
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("shows the engine's note when the card has no room left and describes the switch", () => {
    const note = "Kortet er fullt. Det tar ingen kjøp før du har betalt ned så det er plass.";
    showCard({ use: { ...CARD.use, on: true, sub: USE_ON, full_note: note } });
    expect(screen.getByText(note)).toBeInTheDocument();
    expect(screen.getByRole("switch", { name: /Bruk kortet/ })).toHaveAccessibleDescription(
      `${USE_ON} ${note}`,
    );
  });

  it("announces the full note with the sub line when turned on with a full card", async () => {
    const user = userEvent.setup();
    const note = "Kortet er fullt. Det tar ingen kjøp før du har betalt ned så det er plass.";
    sendAction.mockResolvedValue("sent");
    snapshot = {
      refusal: null,
      envelope: {
        state: { credit: credit({ use: { ...CARD.use, on: true, sub: USE_ON, full_note: note } }) },
      },
    };
    showCard({ use: { ...CARD.use, full_note: note } });
    await user.click(screen.getByRole("switch", { name: /Bruk kortet/ }));
    await waitFor(() => expect(announce).toHaveBeenCalledWith(`${USE_ON} ${note}`));
  });
});
