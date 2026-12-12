// The payment plan panel (Story 7.8, FR-32b, FR-45, UX-DR24, UX-DR44): nothing without a
// plan, what it shows from the view's `payment_plan`, what «Betal» sends, the locked state
// with no money and an amount refusal at the field. The sends are mocked.
import { render, screen, waitFor } from "@testing-library/react";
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
  AMOUNT_REFUSALS: new Set(["amount_not_whole", "amount_not_positive", "amount_out_of_range"]),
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

const { PaymentPlanPanel, PLAN_HEADING, PAYOFF_LABEL, PAID_MESSAGE } =
  await import("./PaymentPlanPanel");

const NBSP = " ";
const BASE = ciSiste as PlayerView;
type Plan = NonNullable<PlayerView["payment_plan"]>;

const RANGE_ERROR = `Velg et beløp fra 1${NBSP}kr til 2${NBSP}000${NBSP}kr.`;
const PLAN: Plan = {
  name: "Nedbetalingsplan",
  sub: "Kortet er sperret til planen er betalt",
  left: 4000,
  left_text: `−4${NBSP}000${NBSP}kr`,
  rows: [
    { label: "Rente per år", value: `22,6${NBSP}%` },
    { label: "Neste avdrag", value: `376${NBSP}kr` },
    { label: "Avdrag igjen", value: "12" },
    { label: "Rente denne måneden", value: `0${NBSP}kr` },
  ],
  payoff_label: "Betal ned planen",
  payoff: {
    range: {
      min: 1,
      max: 2000,
      step: 1,
      min_text: `1${NBSP}kr`,
      max_text: `2${NBSP}000${NBSP}kr`,
      range_hint: `Fra 1${NBSP}kr til 2${NBSP}000${NBSP}kr`,
      range_error: RANGE_ERROR,
    },
    locked_reason: null,
  },
};

function viewWith(plan: Plan | null): PlayerView {
  return { ...BASE, payment_plan: plan };
}

function show(plan: Plan | null = PLAN) {
  const view = viewWith(plan);
  render(<PaymentPlanPanel view={view} pendingAction={null} offline={false} />);
  return view;
}

afterEach(() => {
  sendAction.mockReset();
  dismissRefusal.mockReset();
  announce.mockReset();
  replace.mockReset();
  snapshot = { refusal: null, envelope: null };
});

describe("the payment plan panel", () => {
  it("shows nothing without a plan", () => {
    show(null);
    expect(screen.queryByRole("heading", { name: PLAN_HEADING })).toBeNull();
  });

  it("shows the plan, what is left and its rows", () => {
    show();
    expect(screen.getByRole("heading", { level: 2, name: PLAN_HEADING })).toBeInTheDocument();
    expect(screen.getByText("Nedbetalingsplan")).toBeInTheDocument();
    expect(screen.getByText(PLAN.sub)).toBeInTheDocument();
    expect(screen.getByText(PLAN.left_text)).toBeInTheDocument();
    expect(screen.getByText("Neste avdrag").nextSibling).toHaveTextContent(`376${NBSP}kr`);
    expect(screen.getByText("Avdrag igjen").nextSibling).toHaveTextContent("12");
    expect(screen.getByRole("heading", { level: 3, name: "Betal ned planen" })).toBeInTheDocument();
  });

  it("sends pay_payment_plan with the amount and announces the bank row", async () => {
    sendAction.mockImplementation(async () => {
      snapshot = {
        refusal: null,
        envelope: {
          state: {
            bank: {
              entries: [
                {
                  kind: "to_plan",
                  amount: 500,
                  text: "Betalt på nedbetalingsplanen",
                  amount_text: `500${NBSP}kr`,
                },
              ],
            },
          },
        },
      };
      return "sent";
    });
    const view = show();
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(PAYOFF_LABEL), "500");
    await user.click(screen.getByRole("button", { name: "Betal" }));
    expect(sendAction).toHaveBeenCalledWith({ type: "pay_payment_plan", amount: 500 }, view);
    await waitFor(() =>
      expect(announce).toHaveBeenCalledWith(`Betalt på nedbetalingsplanen: 500${NBSP}kr`),
    );
    await waitFor(() => expect(screen.getByLabelText(PAYOFF_LABEL)).toHaveValue(""));
  });

  it("announces a short line when the newest bank row isn't the payment", async () => {
    sendAction.mockImplementation(async () => {
      snapshot = { refusal: null, envelope: { state: { bank: { entries: [] } } } };
      return "sent";
    });
    show();
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(PAYOFF_LABEL), "4000");
    await user.click(screen.getByRole("button", { name: "Betal" }));
    await waitFor(() => expect(announce).toHaveBeenCalledWith(PAID_MESSAGE));
  });

  it("moves focus to the plan's heading when the payment locks «Betal»", async () => {
    const locked: Plan = {
      ...PLAN,
      payoff: { ...PLAN.payoff, locked_reason: "Du har ingen penger å betale med." },
    };
    let rerenderLocked = () => {};
    sendAction.mockImplementation(async () => {
      snapshot = { refusal: null, envelope: { state: { bank: { entries: [] } } } };
      // The accounts are at 0 after the payment: the next view locks «Betal».
      rerenderLocked();
      return "sent";
    });
    const { rerender } = render(
      <PaymentPlanPanel view={viewWith(PLAN)} pendingAction={null} offline={false} />,
    );
    rerenderLocked = () =>
      rerender(<PaymentPlanPanel view={viewWith(locked)} pendingAction={null} offline={false} />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(PAYOFF_LABEL), "2000");
    await user.click(screen.getByRole("button", { name: "Betal" }));
    const heading = screen.getByRole("heading", { level: 2, name: PLAN_HEADING });
    await waitFor(() => expect(heading).toHaveFocus());
  });

  it("shows an amount refusal at the field with the refused view's range", async () => {
    sendAction.mockImplementation(async () => {
      snapshot = {
        refusal: { code: "amount_out_of_range", message: "Utenfor." },
        envelope: { state: { payment_plan: PLAN } },
      };
      return "refused";
    });
    show();
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(PAYOFF_LABEL), "9000");
    await user.click(screen.getByRole("button", { name: "Betal" }));
    await waitFor(() => expect(dismissRefusal).toHaveBeenCalled());
    expect(await screen.findByText(RANGE_ERROR)).toBeInTheDocument();
  });

  it("locks «Betal» with the engine's reason when the accounts hold nothing", async () => {
    show({
      ...PLAN,
      payoff: { ...PLAN.payoff, locked_reason: "Du har ingen penger å betale med." },
    });
    expect(screen.queryByLabelText(PAYOFF_LABEL)).toBeNull();
    const button = screen.getByRole("button", { name: /Betal/ });
    expect(button).toHaveAttribute("aria-disabled", "true");
    await userEvent.setup().click(button);
    expect(sendAction).not.toHaveBeenCalled();
  });
});
