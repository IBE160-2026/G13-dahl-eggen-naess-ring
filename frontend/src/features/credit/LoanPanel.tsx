"use client";

// The consumer loan in the bank (FR-25, FR-45, FR-48, UX-DR25, UX-DR44; rule 4; Story 7.3),
// on /penger after the family loan from 18. Every text and figure is the view's
// `credit.loan` or the engine's quote (AD-13); the labels are UI chrome.
//
// - No loan running (`offer`): the teaching point, «Du kan låne opptil …» and the tip, and
//   «Se hva et lån koster», which opens the loan sheet. When no loan can be taken (months
//   59-60, no steady wage, a cap below the smallest loan) the button is locked with the
//   engine's reason and the view carries no quotes.
// - The sheet: the config's terms as toggle buttons, the amount field (the engine's range,
//   the most to start with), «Se pris», and the engine's amount, rate, monthly payment, last
//   payment, total and cost. At the most the figures are the view's quotes; another amount
//   is asked with `GET /api/game/quote` when the player asks for its price, kept in the
//   sheet's own state, never in the store, and never retried (AD-18); its figures are
//   announced (the page's one live region). A term picked while a price is asked for asks
//   again for that amount. «Ta lånet» sends `take_loan` with the quote shown, and is locked
//   while a price is asked for or the field holds another amount. While it saves the sheet
//   can't be closed; on success the take is announced and focus moves to the loan's
//   heading. An amount refusal shows at the field; any other refusal closes the sheet for
//   the chrome line.
// - A loan running (`current`): the loan as an account row (what is left, signed), its rows,
//   the engine's note that what is left at 20 becomes debt when the instalments by month 60
//   don't pay it off (`rest_note`, T-795, rule 13, #493), and the engine's «Betal ned
//   forbrukslånet»: the amount field «Beløp å betale på forbrukslånet» (its own label beside
//   the family loan's) and «Betal», which sends `pay_loan` (no fee; the current account
//   first, then savings). With no money a locked «Betal» with the engine's reason.
//
// Sends are money actions with the Saving state, locked offline (described by the offline
// bar).
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { getLoanQuote, type LoanQuote, type PlayerView } from "@/shared/api/client";
import { holdAmountField, sendAction, sessionEnded, type PendingAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF, SAVING_MESSAGE, TRANSPORT_MESSAGE } from "@/shared/api/messages";
import { getSnapshot } from "@/shared/api/store";
import { AccountRow, accountListClass } from "@/shared/ui/AccountRow/AccountRow";
import { AmountField, parseAmount } from "@/shared/ui/AmountField/AmountField";
import { Button } from "@/shared/ui/Button/Button";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { LockedButton } from "@/shared/ui/LockedButton/LockedButton";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { Sheet } from "@/shared/ui/Sheet/Sheet";
import { PAY_LABEL } from "./CardPanel";
import styles from "./Credit.module.css";
import { takeAmountRefusal } from "./refusal";

export const LOAN_HEADING_ID = "bank-loan";
export const SEE_COST_LABEL = "Se hva et lån koster";
export const SHEET_TITLE = "Hva koster lånet?";
export const TERM_LABEL = "Nedbetalingstid";
export const AMOUNT_LABEL = "Beløp du vil låne";
export const SEE_PRICE_LABEL = "Se pris";
/** «Se pris» while the quote is asked for (a read, not a save). */
export const PRICING_LABEL = "Henter pris …";
export const TAKE_LABEL = "Ta lånet";
/** Its own label, apart from the family loan's «Beløp å betale» on the same page. */
export const PAYOFF_LABEL = "Beløp å betale på forbrukslånet";
/** The quote's rows, in the order UX-DR25 names them. */
export const QUOTE_LABELS = {
  amount: "Beløp",
  rate: "Rente per år",
  monthly: "Hver måned",
  last: "Siste avdrag",
  total: "Totalt å betale",
  cost: "Lånet koster",
} as const;
/** Announced after the loan is taken. */
export const TAKEN_MESSAGE = "Du har tatt opp et forbrukslån.";
/** Announced after a payment when the newest bank row isn't that payment. */
export const PAID_MESSAGE = "Betalt på lånet.";
/** The «Ta lånet» button's id: while it saves, it says why the sheet can't be closed. */
const TAKE_BUTTON_ID = "bank-loan-take";

type LoanPart = NonNullable<NonNullable<PlayerView["credit"]>["loan"]>;
type Offer = NonNullable<LoanPart["offer"]>;
type Current = NonNullable<LoanPart["current"]>;

type LoanPanelProps = {
  view: PlayerView;
  loan: LoanPart;
  pendingAction: PendingAction | null;
  offline: boolean;
  /** Called before a send, so the bank's transfer field leaves the refusal to this panel. */
  onSend?: () => void;
};

function focusHeading() {
  requestAnimationFrame(() => document.getElementById(LOAN_HEADING_ID)?.focus());
}

export function LoanPanel({ view, loan, pendingAction, offline, onSend }: LoanPanelProps) {
  return (
    <section className={styles.card} aria-labelledby={LOAN_HEADING_ID}>
      <h2 id={LOAN_HEADING_ID} tabIndex={-1} className={styles.heading}>
        {loan.name}
      </h2>
      {loan.current ? (
        <RunningLoan
          view={view}
          name={loan.name}
          current={loan.current}
          pendingAction={pendingAction}
          offline={offline}
          onSend={onSend}
        />
      ) : (
        loan.offer && (
          <LoanOffer
            view={view}
            offer={loan.offer}
            pendingAction={pendingAction}
            offline={offline}
            onSend={onSend}
          />
        )
      )}
    </section>
  );
}

type OfferProps = {
  view: PlayerView;
  offer: Offer;
  pendingAction: PendingAction | null;
  offline: boolean;
  onSend?: () => void;
};

function LoanOffer({ view, offer, pendingAction, offline, onSend }: OfferProps) {
  const [open, setOpen] = useState(false);
  // A new sheet each time it opens: the most, the first term and no asked quote.
  const [opened, setOpened] = useState(0);
  return (
    <>
      <p className={styles.text}>{offer.teaching}</p>
      {offer.max_text && (
        <ul className={styles.rows}>
          <li className={styles.row}>
            <span>{offer.max_label}</span>
            <span className={styles.value}>{offer.max_text}</span>
          </li>
        </ul>
      )}
      <p className={styles.tip}>{offer.tip}</p>
      <div className={styles.actions}>
        {offer.locked_reason ? (
          <LockedButton variant="secondary" block reason={offer.locked_reason}>
            {SEE_COST_LABEL}
          </LockedButton>
        ) : (
          <Button
            variant="secondary"
            block
            aria-haspopup="dialog"
            onClick={() => {
              setOpened((n) => n + 1);
              setOpen(true);
            }}
          >
            {SEE_COST_LABEL}
          </Button>
        )}
      </div>
      {!offer.locked_reason && opened > 0 && (
        <LoanSheet
          key={opened}
          open={open}
          onClose={() => setOpen(false)}
          view={view}
          offer={offer}
          pendingAction={pendingAction}
          offline={offline}
          onSend={onSend}
        />
      )}
    </>
  );
}

type SheetProps = OfferProps & { open: boolean; onClose: () => void };

/** The quote's figures with their labels, as the sheet lists them. */
function quoteRows(quote: LoanQuote): [string, string][] {
  return [
    [QUOTE_LABELS.amount, quote.amount_text],
    [QUOTE_LABELS.rate, quote.rate_text],
    [QUOTE_LABELS.monthly, quote.monthly_text],
    [QUOTE_LABELS.last, quote.last_text],
    [QUOTE_LABELS.total, quote.total_text],
    [QUOTE_LABELS.cost, quote.cost_text],
  ];
}

function LoanSheet({ open, onClose, view, offer, pendingAction, offline, onSend }: SheetProps) {
  const router = useRouter();
  const [term, setTerm] = useState(offer.terms[0]?.term ?? 0);
  const [value, setValue] = useState(offer.max !== null ? String(offer.max) : "");
  // Which figures show: the view's quotes at the most, a quote asked for another amount,
  // or none after a price the server didn't give.
  const [asked, setAsked] = useState<LoanQuote | "view" | null>("view");
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const field = useRef<HTMLInputElement>(null);
  const out = useRef<AbortController | null>(null);
  // The amount of the price asked for now, so a term picked meanwhile asks again for it.
  const pending = useRef<number | null>(null);
  const saving = pendingAction !== null;
  const taking = pendingAction?.action.type === "take_loan";
  // The most the view offered when the sheet last rendered. A refetch that moves it while the
  // view's quotes show (`asked` is "view") moves the field with it, so the field matches the
  // figures shown and «Ta lånet» isn't locked with no reason (#429 review).
  const [shownMax, setShownMax] = useState(offer.max);
  if (offer.max !== shownMax) {
    setShownMax(offer.max);
    if (asked === "view" && offer.max !== null) setValue(String(offer.max));
  }

  useEffect(() => holdAmountField(), []);
  useEffect(() => () => out.current?.abort(), []);

  const viewQuote = offer.quotes.find((quote) => quote.term === term) ?? null;
  const shown = asked === "view" ? viewQuote : asked !== null && asked.term === term ? asked : null;
  const typed = parseAmount(value);
  // «Ta lånet» takes only the quote shown, for the amount in the field, once it has come.
  const takeable = shown !== null && !asking && typed.ok && typed.amount === shown.amount;

  async function price(amount: number, forTerm: number) {
    out.current?.abort();
    const controller = new AbortController();
    out.current = controller;
    pending.current = amount;
    setAsking(true);
    setError(null);
    const result = await getLoanQuote(amount, forTerm, controller.signal);
    if (out.current !== controller) return;
    out.current = null;
    pending.current = null;
    setAsking(false);
    if (result.kind === "aborted") return;
    if (result.kind === "ok") {
      const answer = result.data.quote;
      setAsked(answer);
      announce(
        quoteRows(answer)
          .map(([label, figure]) => `${label}: ${figure}`)
          .join(". "),
      );
      return;
    }
    setAsked(null);
    if (result.kind === "refused") {
      if (result.status === 401) {
        sessionEnded();
        router.replace(LOGGED_OUT_HREF);
        return;
      }
      setError(
        result.error.code === "invalid_input"
          ? (offer.range?.range_error ?? result.error.message)
          : result.error.message,
      );
    } else {
      setError(TRANSPORT_MESSAGE);
    }
    field.current?.focus();
  }

  function askPrice(event: FormEvent) {
    event.preventDefault();
    if (asking) return;
    const parsed = parseAmount(value);
    if (!parsed.ok) {
      setError(parsed.message);
      field.current?.focus();
      return;
    }
    if (parsed.amount === offer.max) {
      // The view's quotes are at the most: no request.
      out.current?.abort();
      out.current = null;
      pending.current = null;
      setAsking(false);
      setAsked("view");
      setError(null);
      return;
    }
    void price(parsed.amount, term);
  }

  function pickTerm(next: number) {
    if (saving || next === term) return;
    setTerm(next);
    if (pending.current !== null) void price(pending.current, next);
    else if (asked !== null && asked !== "view") void price(asked.amount, next);
  }

  async function take() {
    if (saving || offline || !takeable || !shown) return;
    onSend?.();
    const outcome = await sendAction(
      { type: "take_loan", amount: shown.amount, term: shown.term },
      view,
    );
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome === "sent") {
      announce(TAKEN_MESSAGE);
      onClose();
      focusHeading();
      return;
    }
    if (outcome === "refused") {
      const message = takeAmountRefusal(
        () => getSnapshot().envelope?.state.credit?.loan?.offer?.range?.range_error,
      );
      if (message) {
        setError(message);
        field.current?.focus();
      } else {
        onClose();
      }
    }
  }

  const rows = shown ? quoteRows(shown) : [];

  return (
    <Sheet
      open={open}
      onClose={onClose}
      title={SHEET_TITLE}
      lockedBy={taking && !offline ? TAKE_BUTTON_ID : undefined}
    >
      <h3 className={styles.subheading}>{TERM_LABEL}</h3>
      <div className={styles.segmented} role="group" aria-label={TERM_LABEL}>
        {offer.terms.map((option) => (
          <button
            key={option.term}
            type="button"
            className={styles.toggle}
            aria-pressed={option.term === term}
            aria-disabled={saving ? "true" : undefined}
            onClick={() => pickTerm(option.term)}
          >
            {option.text}
          </button>
        ))}
      </div>
      <form className={styles.form} noValidate onSubmit={askPrice}>
        <AmountField
          label={AMOUNT_LABEL}
          value={value}
          onChange={setValue}
          hint={offer.range?.range_hint ?? ""}
          error={error}
          inputRef={field}
          readOnly={saving}
        />
        <Button type="submit" variant="secondary" block saving={asking} locked={saving}>
          {asking ? PRICING_LABEL : SEE_PRICE_LABEL}
        </Button>
      </form>
      <ul className={styles.rows}>
        {rows.map(([label, figure]) => (
          <li key={label} className={styles.row}>
            <span>{label}</span>
            <span className={styles.value}>{figure}</span>
          </li>
        ))}
      </ul>
      <div className={styles.actions}>
        <Button
          id={TAKE_BUTTON_ID}
          variant="primary"
          block
          saving={taking}
          locked={offline || !takeable || (saving && !taking)}
          aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
          onClick={() => void take()}
        >
          {taking ? SAVING_MESSAGE : TAKE_LABEL}
        </Button>
      </div>
    </Sheet>
  );
}

type RunningProps = {
  view: PlayerView;
  name: string;
  current: Current;
  pendingAction: PendingAction | null;
  offline: boolean;
  onSend?: () => void;
};

function RunningLoan({ view, name, current, pendingAction, offline, onSend }: RunningProps) {
  const router = useRouter();
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);
  const field = useRef<HTMLInputElement>(null);
  const saving = pendingAction !== null;
  const paying = pendingAction?.action.type === "pay_loan";

  useEffect(() => holdAmountField(), []);

  async function pay(event: FormEvent) {
    event.preventDefault();
    if (saving || offline || current.payoff.locked_reason) return;
    const parsed = parseAmount(value);
    if (!parsed.ok) {
      setError(parsed.message);
      field.current?.focus();
      return;
    }
    setError(null);
    onSend?.();
    const sent = value;
    const outcome = await sendAction({ type: "pay_loan", amount: parsed.amount }, view);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome === "sent") {
      setValue((now) => (now === sent ? "" : now));
      const newest = getSnapshot().envelope?.state.bank?.entries[0];
      const ours = newest?.kind === "to_loan" && newest.amount === parsed.amount;
      announce(ours ? `${newest.text}: ${newest.amount_text}` : PAID_MESSAGE);
      // After the render that may have removed the field (the loan paid off).
      requestAnimationFrame(() => {
        const input = field.current;
        if (input?.isConnected) input.focus();
        else document.getElementById(LOAN_HEADING_ID)?.focus();
      });
      return;
    }
    if (outcome === "refused") {
      const message = takeAmountRefusal(
        () => getSnapshot().envelope?.state.credit?.loan?.current?.payoff.range.range_error,
      );
      if (message) {
        setError(message);
        field.current?.focus();
      }
    }
  }

  return (
    <>
      <ul className={accountListClass}>
        <AccountRow icon="wallet" title={name} sub={current.sub} amount={current.left_text} />
      </ul>
      <ul className={styles.rows}>
        {current.rows.map((row) => (
          <li key={row.label} className={styles.row}>
            <span>{row.label}</span>
            <span className={styles.value}>{row.value}</span>
          </li>
        ))}
      </ul>
      {current.rest_note && <p className={styles.note}>{current.rest_note}</p>}

      <h3 className={styles.subheading}>{current.payoff_label}</h3>
      {current.payoff.locked_reason ? (
        <div className={styles.actions}>
          <LockedButton variant="primary" block reason={current.payoff.locked_reason}>
            {PAY_LABEL}
          </LockedButton>
        </div>
      ) : (
        <form className={styles.form} noValidate onSubmit={(event) => void pay(event)}>
          <AmountField
            label={PAYOFF_LABEL}
            value={value}
            onChange={setValue}
            hint={current.payoff.range.range_hint}
            error={error}
            inputRef={field}
            readOnly={saving}
          />
          <Button
            type="submit"
            variant="primary"
            block
            saving={paying}
            locked={offline || (saving && !paying)}
            aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
          >
            {paying ? SAVING_MESSAGE : PAY_LABEL}
          </Button>
        </form>
      )}
    </>
  );
}
