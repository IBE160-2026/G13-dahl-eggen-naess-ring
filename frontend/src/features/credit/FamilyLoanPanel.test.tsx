// The family loan panel (Story 7.4, FR-27, FR-45, UX-DR44): what it shows from the view's
// `credit.family.loan`, what «Betal» sends, the locked state with no money and an amount
// refusal at the field. The sends are mocked.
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

const { FamilyLoanPanel, LOAN_HEADING, PAYOFF_LABEL } = await import("./FamilyLoanPanel");

const NBSP = " ";
const VIEW = ciSiste as PlayerView;
type LoanData = NonNullable<NonNullable<NonNullable<PlayerView["credit"]>["family"]>["loan"]>;

const RANGE_ERROR = `Velg et beløp fra 1${NBSP}kr til 2${NBSP}500${NBSP}kr.`;
const LOAN: LoanData = {
  name: "Lån fra mamma",
  sub: "Ingen rente",
  left: 2500,
  left_text: `−2${NBSP}500${NBSP}kr`,
  rows: [
    { label: "Neste avdrag", value: `417${NBSP}kr` },
    { label: "Avdrag igjen", value: "6" },
  ],
  payoff_label: "Betal ned lånet",
  payoff: {
    range: {
      min: 1,
      max: 2500,
      step: 1,
      min_text: `1${NBSP}kr`,
      max_text: `2${NBSP}500${NBSP}kr`,
      range_hint: `Fra 1${NBSP}kr til 2${NBSP}500${NBSP}kr`,
      range_error: RANGE_ERROR,
    },
    locked_reason: null,
  },
};

function show(loan: LoanData = LOAN) {
  return render(<FamilyLoanPanel view={VIEW} loan={loan} pendingAction={null} offline={false} />);
}

afterEach(() => {
  sendAction.mockReset();
  dismissRefusal.mockReset();
  announce.mockReset();
  replace.mockReset();
  snapshot = { refusal: null, envelope: null };
});

describe("the family loan panel", () => {
  it("shows the loan, what is left and its rows", () => {
    show();
    expect(screen.getByRole("heading", { level: 2, name: LOAN_HEADING })).toBeInTheDocument();
    expect(screen.getByText("Lån fra mamma")).toBeInTheDocument();
    expect(screen.getByText("Ingen rente")).toBeInTheDocument();
    expect(screen.getByText(LOAN.left_text)).toBeInTheDocument();
    expect(screen.getByText("Neste avdrag").nextSibling).toHaveTextContent(`417${NBSP}kr`);
    expect(screen.getByRole("heading", { level: 3, name: "Betal ned lånet" })).toBeInTheDocument();
  });

  it("sends pay_family_loan with the amount and announces the bank row", async () => {
    sendAction.mockImplementation(async () => {
      snapshot = {
        refusal: null,
        envelope: {
          state: {
            bank: {
              entries: [
                {
                  kind: "to_family",
                  amount: 500,
                  text: "Betalt tilbake til mamma",
                  amount_text: `−500${NBSP}kr`,
                },
              ],
            },
          },
        },
      };
      return "sent";
    });
    show();
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(PAYOFF_LABEL), "500");
    await user.click(screen.getByRole("button", { name: "Betal" }));
    expect(sendAction).toHaveBeenCalledWith({ type: "pay_family_loan", amount: 500 }, VIEW);
    await waitFor(() =>
      expect(announce).toHaveBeenCalledWith(`Betalt tilbake til mamma: −500${NBSP}kr`),
    );
    await waitFor(() => expect(screen.getByLabelText(PAYOFF_LABEL)).toHaveValue(""));
  });

  it("shows an amount refusal at the field with the refused view's range", async () => {
    sendAction.mockImplementation(async () => {
      snapshot = {
        refusal: { code: "amount_out_of_range", message: "Utenfor." },
        envelope: { state: { credit: { family: { loan: LOAN } } } },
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
      ...LOAN,
      payoff: { ...LOAN.payoff, locked_reason: "Du har ingen penger å betale med." },
    });
    expect(screen.queryByLabelText(PAYOFF_LABEL)).toBeNull();
    const button = screen.getByRole("button", { name: /Betal/ });
    expect(button).toHaveAttribute("aria-disabled", "true");
    await userEvent.setup().click(button);
    expect(sendAction).not.toHaveBeenCalled();
  });
});
