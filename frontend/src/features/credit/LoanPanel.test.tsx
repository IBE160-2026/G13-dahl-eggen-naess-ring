// The consumer loan panel (Story 7.3, FR-25, FR-45, UX-DR25, UX-DR44): the offer from the
// view's `credit.loan.offer`, the locked offer, the loan sheet (term toggles, the view's
// quotes at the most, another amount's quote from `GET /api/game/quote` kept in the sheet),
// «Ta lånet» and its refusals, and the running loan with «Betal ned forbrukslånet». The sends and the quote are mocked.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { GameAction, LoanQuote, PlayerView } from "@/shared/api/client";
import ciSiste from "@/shared/test/fixtures/views/ci-siste.json";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

type Outcome = "sent" | "refused" | "logged-out";
const sendAction = vi.fn<(action: GameAction, view: PlayerView) => Promise<Outcome>>();
const dismissRefusal = vi.fn();
const sessionEnded = vi.fn();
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
  sessionEnded: () => sessionEnded(),
}));

type QuoteResult =
  | { kind: "ok"; data: { quote: LoanQuote; server_time: string } }
  | { kind: "refused"; status: number; error: { code: string; message: string } }
  | { kind: "transport" };
const getLoanQuote = vi.fn<(amount: number, term: number) => Promise<QuoteResult>>();
vi.mock("@/shared/api/client", () => ({
  getLoanQuote: (amount: number, term: number) => getLoanQuote(amount, term),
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

const {
  AMOUNT_LABEL,
  LoanPanel,
  PAYOFF_LABEL,
  QUOTE_LABELS,
  SEE_COST_LABEL,
  SEE_PRICE_LABEL,
  SHEET_TITLE,
  TAKE_LABEL,
  TAKEN_MESSAGE,
  TERM_LABEL,
} = await import("./LoanPanel");

const NBSP = " ";
const VIEW = ciSiste as PlayerView;
type LoanPart = NonNullable<NonNullable<PlayerView["credit"]>["loan"]>;
type Offer = NonNullable<LoanPart["offer"]>;
type Current = NonNullable<LoanPart["current"]>;

function quote(amount: number, term: number, monthly: number, last: number): LoanQuote {
  const total = monthly * (term - 1) + last;
  return {
    amount,
    amount_text: `${amount} a`,
    term,
    term_text: `${term} måneder`,
    rate_text: `15${NBSP}%`,
    monthly,
    monthly_text: `${monthly} m`,
    last,
    last_text: `${last} l`,
    total,
    total_text: `${total} t`,
    cost: total - amount,
    cost_text: `${total - amount} c`,
  };
}

const AT_MAX = [
  quote(21000, 12, 1895, 1900),
  quote(21000, 24, 1018, 1020),
  quote(21000, 36, 728, 730),
];
const RANGE_ERROR = `Velg et beløp fra 5${NBSP}000${NBSP}kr til 21${NBSP}000${NBSP}kr, i steg på 1${NBSP}000${NBSP}kr.`;
const OFFER: Offer = {
  teaching: "Et forbrukslån betaler du tilbake med like store avdrag.",
  tip: "Lån bare til noe du trenger.",
  max_label: "Du kan låne opptil",
  max: 21000,
  max_text: `21${NBSP}000${NBSP}kr`,
  rate_text: `15${NBSP}%`,
  terms: [
    { term: 12, text: "12 måneder" },
    { term: 24, text: "24 måneder" },
    { term: 36, text: "36 måneder" },
  ],
  quotes: AT_MAX,
  range: {
    min: 5000,
    max: 21000,
    step: 1000,
    min_text: `5${NBSP}000${NBSP}kr`,
    max_text: `21${NBSP}000${NBSP}kr`,
    range_hint: `Fra 5${NBSP}000${NBSP}kr til 21${NBSP}000${NBSP}kr, i steg på 1${NBSP}000${NBSP}kr`,
    range_error: RANGE_ERROR,
  },
  locked_reason: null,
};
const CURRENT: Current = {
  sub: "Avdrag hver måned",
  left: 20000,
  left_text: `−20${NBSP}000${NBSP}kr`,
  rows: [
    { label: "Rente per år", value: `15${NBSP}%` },
    { label: "Neste avdrag", value: `1${NBSP}805${NBSP}kr` },
    { label: "Avdrag igjen", value: "12" },
    { label: "Rente denne måneden", value: `0${NBSP}kr` },
  ],
  payoff_label: "Betal ned forbrukslånet",
  payoff: {
    range: {
      min: 1,
      max: 20000,
      step: 1,
      min_text: `1${NBSP}kr`,
      max_text: `20${NBSP}000${NBSP}kr`,
      range_hint: `Fra 1${NBSP}kr til 20${NBSP}000${NBSP}kr`,
      range_error: `Velg et beløp fra 1${NBSP}kr til 20${NBSP}000${NBSP}kr.`,
    },
    locked_reason: null,
  },
  rest_note: null,
};
const REST_NOTE = "Det som er igjen når du fyller 20, blir gjeld.";

function show(loan: Partial<LoanPart> = {}) {
  const part: LoanPart = { name: "Forbrukslån", offer: OFFER, current: null, ...loan };
  return render(<LoanPanel view={VIEW} loan={part} pendingAction={null} offline={false} />);
}

async function openSheet() {
  const user = userEvent.setup();
  await user.click(screen.getByRole("button", { name: SEE_COST_LABEL }));
  return { user, sheet: screen.getByRole("dialog", { name: SHEET_TITLE }) };
}

function figure(sheet: HTMLElement, label: string) {
  return within(sheet).getByText(label).nextSibling;
}

afterEach(() => {
  sendAction.mockReset();
  dismissRefusal.mockReset();
  sessionEnded.mockReset();
  getLoanQuote.mockReset();
  announce.mockReset();
  replace.mockReset();
  snapshot = { refusal: null, envelope: null };
});

describe("the loan offer", () => {
  it("shows what can be borrowed, the teaching point and the tip", () => {
    show();
    expect(screen.getByRole("heading", { level: 2, name: "Forbrukslån" })).toBeInTheDocument();
    expect(screen.getByText("Du kan låne opptil").nextSibling).toHaveTextContent(OFFER.max_text!);
    expect(screen.getByText(OFFER.teaching)).toBeInTheDocument();
    expect(screen.getByText(OFFER.tip)).toBeInTheDocument();
  });

  it("locks «Se hva et lån koster» with the engine's reason", async () => {
    show({
      offer: {
        ...OFFER,
        max: null,
        max_text: null,
        quotes: [],
        range: null,
        locked_reason: "Du kan ikke ta opp lån de to siste månedene.",
      },
    });
    expect(screen.queryByText("Du kan låne opptil")).toBeNull();
    const button = screen.getByRole("button", { name: new RegExp(SEE_COST_LABEL) });
    expect(button).toHaveAttribute("aria-disabled", "true");
    await userEvent.setup().click(button);
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});

describe("the loan sheet", () => {
  it("shows three term toggles and the view's quote at the most", async () => {
    show();
    const { user, sheet } = await openSheet();
    const toggles = within(within(sheet).getByRole("group", { name: TERM_LABEL })).getAllByRole(
      "button",
    );
    expect(toggles.map((t) => t.textContent)).toEqual(["12 måneder", "24 måneder", "36 måneder"]);
    expect(toggles[0]).toHaveAttribute("aria-pressed", "true");
    expect(within(sheet).getByLabelText(AMOUNT_LABEL)).toHaveValue("21000");
    expect(figure(sheet, QUOTE_LABELS.amount)).toHaveTextContent(AT_MAX[0].amount_text);
    expect(figure(sheet, QUOTE_LABELS.rate)).toHaveTextContent(`15${NBSP}%`);
    expect(figure(sheet, QUOTE_LABELS.monthly)).toHaveTextContent("1895 m");
    expect(figure(sheet, QUOTE_LABELS.last)).toHaveTextContent("1900 l");
    expect(figure(sheet, QUOTE_LABELS.total)).toHaveTextContent(AT_MAX[0].total_text);
    expect(figure(sheet, QUOTE_LABELS.cost)).toHaveTextContent(AT_MAX[0].cost_text);
    await user.click(toggles[2]);
    expect(toggles[2]).toHaveAttribute("aria-pressed", "true");
    expect(figure(sheet, QUOTE_LABELS.monthly)).toHaveTextContent("728 m");
    // The view's quotes need no request.
    expect(getLoanQuote).not.toHaveBeenCalled();
  });

  it("asks the server for another amount's price and keeps it in the sheet", async () => {
    const asked = quote(20000, 12, 1805, 1808);
    getLoanQuote.mockResolvedValue({
      kind: "ok",
      data: { quote: asked, server_time: "2026-12-11T12:00:00Z" },
    });
    show();
    const { user, sheet } = await openSheet();
    const field = within(sheet).getByLabelText(AMOUNT_LABEL);
    await user.clear(field);
    await user.type(field, "20000");
    await user.click(within(sheet).getByRole("button", { name: SEE_PRICE_LABEL }));
    expect(getLoanQuote).toHaveBeenCalledWith(20000, 12);
    await waitFor(() => expect(figure(sheet, QUOTE_LABELS.monthly)).toHaveTextContent("1805 m"));
    expect(figure(sheet, QUOTE_LABELS.last)).toHaveTextContent("1808 l");
    // Another term asks again for the same amount.
    getLoanQuote.mockResolvedValue({
      kind: "ok",
      data: { quote: quote(20000, 24, 970, 975), server_time: "2026-12-11T12:00:00Z" },
    });
    await user.click(within(sheet).getByRole("button", { name: "24 måneder" }));
    expect(getLoanQuote).toHaveBeenLastCalledWith(20000, 24);
    await waitFor(() => expect(figure(sheet, QUOTE_LABELS.monthly)).toHaveTextContent("970 m"));
    // «Ta lånet» takes the quote shown.
    sendAction.mockResolvedValue("sent");
    await user.click(within(sheet).getByRole("button", { name: TAKE_LABEL }));
    expect(sendAction).toHaveBeenCalledWith({ type: "take_loan", amount: 20000, term: 24 }, VIEW);
    await waitFor(() => expect(announce).toHaveBeenCalledWith(TAKEN_MESSAGE));
  });

  it("announces an asked price's figures, with no live region of its own", async () => {
    const asked = quote(20000, 12, 1805, 1808);
    getLoanQuote.mockResolvedValue({
      kind: "ok",
      data: { quote: asked, server_time: "2026-12-11T12:00:00Z" },
    });
    show();
    const { user, sheet } = await openSheet();
    const field = within(sheet).getByLabelText(AMOUNT_LABEL);
    await user.clear(field);
    await user.type(field, "20000");
    await user.click(within(sheet).getByRole("button", { name: SEE_PRICE_LABEL }));
    await waitFor(() =>
      expect(announce).toHaveBeenCalledWith(
        expect.stringContaining(`${QUOTE_LABELS.monthly}: 1805 m`),
      ),
    );
    expect(sheet.querySelector("[aria-live]")).toBeNull();
  });

  it("asks again with the new term when one is picked while a price is coming", async () => {
    let answer: (result: QuoteResult) => void = () => {};
    getLoanQuote.mockImplementationOnce(
      () =>
        new Promise<QuoteResult>((resolve) => {
          answer = resolve;
        }),
    );
    getLoanQuote.mockResolvedValueOnce({
      kind: "ok",
      data: { quote: quote(6000, 24, 291, 290), server_time: "2026-12-11T12:00:00Z" },
    });
    show();
    const { user, sheet } = await openSheet();
    const field = within(sheet).getByLabelText(AMOUNT_LABEL);
    await user.clear(field);
    await user.type(field, "6000");
    await user.click(within(sheet).getByRole("button", { name: SEE_PRICE_LABEL }));
    await user.click(within(sheet).getByRole("button", { name: "24 måneder" }));
    expect(getLoanQuote).toHaveBeenLastCalledWith(6000, 24);
    // The old term's answer lands late and is dropped.
    answer({
      kind: "ok",
      data: { quote: quote(6000, 12, 541, 540), server_time: "2026-12-11T12:00:00Z" },
    });
    expect(await within(sheet).findByText("291 m")).toBeInTheDocument();
    expect(within(sheet).getByRole("button", { name: TAKE_LABEL })).not.toHaveAttribute(
      "aria-disabled",
    );
  });

  it("locks «Ta lånet» while the field holds another amount than the price shown", async () => {
    show();
    const { user, sheet } = await openSheet();
    const take = within(sheet).getByRole("button", { name: TAKE_LABEL });
    expect(take).not.toHaveAttribute("aria-disabled");
    const field = within(sheet).getByLabelText(AMOUNT_LABEL);
    await user.clear(field);
    await user.type(field, "6000");
    expect(take).toHaveAttribute("aria-disabled", "true");
    await user.click(take);
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("moves the field to a new most when a refetch changes it while the view's price shows", async () => {
    const { rerender } = show();
    const { sheet } = await openSheet();
    const lower: Offer = {
      ...OFFER,
      max: 15000,
      max_text: `15${NBSP}000${NBSP}kr`,
      quotes: [
        quote(15000, 12, 1354, 1356),
        quote(15000, 24, 727, 730),
        quote(15000, 36, 520, 523),
      ],
      range: { ...OFFER.range!, max: 15000, max_text: `15${NBSP}000${NBSP}kr` },
    };
    rerender(
      <LoanPanel
        view={VIEW}
        loan={{ name: "Forbrukslån", offer: lower, current: null }}
        pendingAction={null}
        offline={false}
      />,
    );
    expect(within(sheet).getByLabelText(AMOUNT_LABEL)).toHaveValue("15000");
    expect(figure(sheet, QUOTE_LABELS.monthly)).toHaveTextContent("1354 m");
    expect(within(sheet).getByRole("button", { name: TAKE_LABEL })).not.toHaveAttribute(
      "aria-disabled",
    );
  });

  it("keeps the sheet open on an amount refusal, with the refused view's range", async () => {
    const refusedRange = `Velg et beløp fra 5${NBSP}000${NBSP}kr til 15${NBSP}000${NBSP}kr.`;
    sendAction.mockImplementation(async () => {
      snapshot = {
        refusal: { code: "amount_out_of_range", message: "Utenfor." },
        envelope: {
          state: {
            credit: {
              loan: { offer: { ...OFFER, range: { ...OFFER.range, range_error: refusedRange } } },
            },
          },
        },
      };
      return "refused";
    });
    show();
    const { user, sheet } = await openSheet();
    await user.click(within(sheet).getByRole("button", { name: TAKE_LABEL }));
    expect(sendAction).toHaveBeenCalledWith({ type: "take_loan", amount: 21000, term: 12 }, VIEW);
    await waitFor(() => expect(dismissRefusal).toHaveBeenCalled());
    expect(screen.getByRole("dialog", { name: SHEET_TITLE })).toBeInTheDocument();
    expect(await within(sheet).findByText(refusedRange)).toBeInTheDocument();
  });

  it("closes the sheet on any other refusal, for the chrome line", async () => {
    sendAction.mockImplementation(async () => {
      snapshot = {
        refusal: { code: "loan_held", message: "Du har allerede et forbrukslån." },
        envelope: null,
      };
      return "refused";
    });
    show();
    const { user, sheet } = await openSheet();
    await user.click(within(sheet).getByRole("button", { name: TAKE_LABEL }));
    await waitFor(() => expect(screen.queryByRole("dialog", { name: SHEET_TITLE })).toBeNull());
    expect(dismissRefusal).not.toHaveBeenCalled();
  });

  it("shows a refused price at the field with the engine's range", async () => {
    getLoanQuote.mockResolvedValue({
      kind: "refused",
      status: 422,
      error: { code: "invalid_input", message: "Noe i forespørselen mangler eller er feil." },
    });
    show();
    const { user, sheet } = await openSheet();
    const field = within(sheet).getByLabelText(AMOUNT_LABEL);
    await user.clear(field);
    await user.type(field, "5500");
    await user.click(within(sheet).getByRole("button", { name: SEE_PRICE_LABEL }));
    expect(await within(sheet).findByText(RANGE_ERROR)).toBeInTheDocument();
    // No figures for a price that wasn't given, so «Ta lånet» is locked.
    expect(within(sheet).queryByText(QUOTE_LABELS.monthly)).toBeNull();
    expect(within(sheet).getByRole("button", { name: TAKE_LABEL })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
  });

  it("never sends a typed amount that isn't whole kroner", async () => {
    show();
    const { user, sheet } = await openSheet();
    const field = within(sheet).getByLabelText(AMOUNT_LABEL);
    await user.clear(field);
    await user.type(field, "5000,5");
    await user.click(within(sheet).getByRole("button", { name: SEE_PRICE_LABEL }));
    expect(getLoanQuote).not.toHaveBeenCalled();
    expect(field).toHaveAttribute("aria-invalid", "true");
  });

  it("goes to login when the session is gone", async () => {
    getLoanQuote.mockResolvedValue({
      kind: "refused",
      status: 401,
      error: { code: "not_logged_in", message: "Du er ikke logget inn." },
    });
    show();
    const { user, sheet } = await openSheet();
    const field = within(sheet).getByLabelText(AMOUNT_LABEL);
    await user.clear(field);
    await user.type(field, "6000");
    await user.click(within(sheet).getByRole("button", { name: SEE_PRICE_LABEL }));
    await waitFor(() => expect(sessionEnded).toHaveBeenCalled());
    expect(replace).toHaveBeenCalled();
  });
});

describe("the running loan", () => {
  it("shows what is left and its rows, and sends pay_loan", async () => {
    sendAction.mockImplementation(async () => {
      snapshot = {
        refusal: null,
        envelope: {
          state: {
            bank: {
              entries: [
                {
                  kind: "to_loan",
                  amount: 1000,
                  text: "Betalt på forbrukslånet",
                  amount_text: `−1${NBSP}000${NBSP}kr`,
                },
              ],
            },
          },
        },
      };
      return "sent";
    });
    show({ offer: null, current: CURRENT });
    expect(screen.getByText(CURRENT.left_text)).toBeInTheDocument();
    expect(screen.getByText("Neste avdrag").nextSibling).toHaveTextContent(`1${NBSP}805${NBSP}kr`);
    expect(screen.queryByRole("button", { name: SEE_COST_LABEL })).toBeNull();
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(PAYOFF_LABEL), "1000");
    await user.click(screen.getByRole("button", { name: "Betal" }));
    expect(sendAction).toHaveBeenCalledWith({ type: "pay_loan", amount: 1000 }, VIEW);
    await waitFor(() =>
      expect(announce).toHaveBeenCalledWith(`Betalt på forbrukslånet: −1${NBSP}000${NBSP}kr`),
    );
  });

  it("shows no rest note when the view has none", () => {
    show({ offer: null, current: CURRENT });
    expect(screen.queryByText(REST_NOTE)).toBeNull();
  });

  it("says the rest becomes debt at 20 under the rows when the engine says so (rule 13)", () => {
    show({ offer: null, current: { ...CURRENT, rest_note: REST_NOTE } });
    const note = screen.getByText(REST_NOTE);
    expect(note.tagName).toBe("P");
    // After the loan's rows, before «Betal ned forbrukslånet».
    const rows = screen.getByText("Avdrag igjen").closest("ul");
    const payoff = screen.getByRole("heading", { name: CURRENT.payoff_label });
    expect(rows?.compareDocumentPosition(note)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    expect(note.compareDocumentPosition(payoff)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
  });

  it("shows an amount refusal at the field with the refused view's range", async () => {
    sendAction.mockImplementation(async () => {
      snapshot = {
        refusal: { code: "amount_out_of_range", message: "Utenfor." },
        envelope: { state: { credit: { loan: { current: CURRENT } } } },
      };
      return "refused";
    });
    show({ offer: null, current: CURRENT });
    const user = userEvent.setup();
    await user.type(screen.getByLabelText(PAYOFF_LABEL), "90000");
    await user.click(screen.getByRole("button", { name: "Betal" }));
    await waitFor(() => expect(dismissRefusal).toHaveBeenCalled());
    expect(await screen.findByText(CURRENT.payoff.range.range_error)).toBeInTheDocument();
  });
});
