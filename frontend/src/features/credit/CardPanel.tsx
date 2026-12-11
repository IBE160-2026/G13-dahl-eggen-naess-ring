"use client";

// The card panel (FR-26, FR-45, UX-DR24, UX-DR44; DESIGN «Card panel»; EXPERIENCE «Credit
// card»; Story 7.1), on /penger after «Kontoene dine». Nothing before 18; from 18 the card
// offer (`CardOffer`) until the card is taken; then the panel, every text and figure from
// the view's `credit.card` (AD-13):
//
// - the card as an account row (the balance as a signed amount, «Grense 10 000 kr» under);
// - key-value rows: used of the limit, the yearly rate, this month's interest, and with a
//   balance how long and how much interest paying only the minimum takes;
// - with an overdue amount, «Ikke betalt» and a coral «Betal <beløp> nå», which pays it with
//   `pay_card` (locked with the engine's reason when the accounts hold less);
// - «Slik betaler du kortregningen»: a pick of the whole bill or the minimum sends
//   `set_card_payment` at once; the fixed amount opens the stepper (100 kr steps) and
//   «Bruk fast beløp» sends it. The engine's «Gjelder fra neste regning.» is under them;
// - «Betal ekstra»: the shared amount field with the engine's range and «Betal», which
//   sends `pay_card`; with no amount possible (nothing owed, no money) a locked «Betal»
//   with the engine's reason.
//
// Every send is a money action with the Saving state: the button sent reads «Lagrer …», the
// panel's other controls are locked meanwhile, and everything is locked offline (described
// by the offline bar). An amount refusal shows at the field it came from; any other refusal
// is the chrome line. Story 7.2 adds «Bruk kortet» (`UseSwitch`) between two hairlines
// before the payment choice: a press sends `set_card_use`, focus stays on the switch, and
// the engine's new sub line is announced. Picking «Fast beløp» while another mode is in use
// starts the stepper at the engine's lowest amount now, so a balance that grew during the
// visit (purchases on the card) never pre-fills an amount the server would refuse. Story
// 7.5: paying the overdue amount moves focus to the bank's crisis check when it is there
// (UX-DR26), so its new status is read; else to the panel's heading.
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import type { PlayerView } from "@/shared/api/client";
import { holdAmountField, sendAction, type PendingAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF, SAVING_MESSAGE } from "@/shared/api/messages";
import { getSnapshot } from "@/shared/api/store";
import { AccountRow, accountListClass } from "@/shared/ui/AccountRow/AccountRow";
import { AmountField, parseAmount } from "@/shared/ui/AmountField/AmountField";
import { Button } from "@/shared/ui/Button/Button";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { LockedButton } from "@/shared/ui/LockedButton/LockedButton";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { CardOffer } from "./CardOffer";
import { CRISIS_CHECK_ID } from "./CrisisBand";
import styles from "./Credit.module.css";
import { PAYMENT_HEADING, PaymentChoices, type PaymentMode } from "./PaymentChoices";
import { takeAmountRefusal } from "./refusal";
import { Stepper } from "./Stepper";
import { UseSwitch } from "./UseSwitch";

export const CARD_HEADING = "Kredittkort";
export const FIXED_LABEL = "Fast beløp hver måned";
export const USE_FIXED_LABEL = "Bruk fast beløp";
export const EXTRA_HEADING = "Betal ekstra";
export const EXTRA_LABEL = "Beløp å betale";
export const PAY_LABEL = "Betal";
/** Announced after a card payment when the newest bank row isn't that payment. */
export const PAID_MESSAGE = "Betalt på kortet.";

type CreditPart = NonNullable<PlayerView["credit"]>;
type CardData = NonNullable<CreditPart["card"]>;

/** «Betal 200 kr nå»: the engine's formatted amount in the chrome label. */
export function payOverdueLabel(amountText: string): string {
  return `Betal ${amountText} nå`;
}

type CardPanelProps = {
  view: PlayerView;
  credit: CreditPart;
  pendingAction: PendingAction | null;
  offline: boolean;
  /** Called before a send, so the bank's transfer field leaves the refusal to the card. */
  onSend?: () => void;
};

export function CardPanel({ view, credit, pendingAction, offline, onSend }: CardPanelProps) {
  if (credit.card) {
    return (
      <HeldCard
        view={view}
        card={credit.card}
        pendingAction={pendingAction}
        offline={offline}
        onSend={onSend}
      />
    );
  }
  if (credit.offer) {
    return (
      <CardOffer
        view={view}
        offer={credit.offer}
        pendingAction={pendingAction}
        offline={offline}
        headingId="bank-card"
        onSend={onSend}
        onTaken={() => document.getElementById("bank-card")?.focus()}
      />
    );
  }
  return null;
}

type HeldCardProps = {
  view: PlayerView;
  card: CardData;
  pendingAction: PendingAction | null;
  offline: boolean;
  onSend?: () => void;
};

/** The current mode: the one in use. */
function modeInUse(card: CardData): PaymentMode {
  return (card.choices.find((c) => c.current) ?? card.choices[0]).mode;
}

function HeldCard({ view, card, pendingAction, offline, onSend }: HeldCardProps) {
  const router = useRouter();
  const [picked, setPicked] = useState<PaymentMode | null>(null);
  const [fixedValue, setFixedValue] = useState(String(card.fixed_amount ?? card.fixed.min));
  const [fixedError, setFixedError] = useState<string | null>(null);
  const [extraValue, setExtraValue] = useState("");
  const [extraError, setExtraError] = useState<string | null>(null);
  const [overdueError, setOverdueError] = useState<string | null>(null);
  // Which «Betal» sent the `pay_card` that is saving: the overdue one or «Betal ekstra».
  const [paying, setPaying] = useState<"overdue" | "extra" | null>(null);
  const fixedField = useRef<HTMLInputElement>(null);
  const extraField = useRef<HTMLInputElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const saving = pendingAction !== null;
  const sending = pendingAction?.action.type;
  const current = modeInUse(card);
  const checked = picked ?? current;
  const paymentLocked = card.payment_locked_reason;
  const describedBy = offline ? OFFLINE_BAR_ID : undefined;

  useEffect(() => holdAmountField(), []);

  /** Sends `action`; the outcome, after the logged-out redirect. */
  async function send(action: Parameters<typeof sendAction>[0]) {
    onSend?.();
    const outcome = await sendAction(action, view);
    if (outcome === "logged-out") router.replace(LOGGED_OUT_HREF);
    return outcome;
  }

  /** The newest bank row when it is a card payment of `amount`, for the announcement. */
  function announcePaid(amount: number) {
    const newest = getSnapshot().envelope?.state.bank?.entries[0];
    const ours = newest?.kind === "to_card" && newest.amount === amount;
    announce(ours ? `${newest.text}: ${newest.amount_text}` : PAID_MESSAGE);
  }

  async function pick(mode: PaymentMode) {
    if (saving || offline || paymentLocked) return;
    setPicked(mode);
    setFixedError(null);
    if (mode === "fixed") {
      // The lowest amount now, unless the card already pays a fixed amount (its own value).
      if (current !== "fixed") setFixedValue(String(card.fixed.min));
      return;
    }
    const outcome = await send({ type: "set_card_payment", payment: { mode } });
    setPicked(null);
    if (outcome !== "sent") return;
    const choice = card.choices.find((c) => c.mode === mode);
    announce(`${choice?.title ?? ""}. ${card.applies_text}`);
  }

  async function applyFixed(event: FormEvent) {
    event.preventDefault();
    if (saving || offline || paymentLocked) return;
    const parsed = parseAmount(fixedValue);
    if (!parsed.ok) {
      setFixedError(parsed.message);
      fixedField.current?.focus();
      return;
    }
    setFixedError(null);
    const outcome = await send({
      type: "set_card_payment",
      payment: { mode: "fixed", amount: parsed.amount },
    });
    if (outcome === "sent") {
      setPicked(null);
      const choice = card.choices.find((c) => c.mode === "fixed");
      announce(`${choice?.title ?? ""}. ${card.applies_text}`);
      return;
    }
    if (outcome === "refused") {
      const message = takeAmountRefusal(
        () => getSnapshot().envelope?.state.credit?.card?.fixed.range_error,
      );
      if (message) {
        setFixedError(message);
        fixedField.current?.focus();
      }
    }
  }

  async function toggleUse(on: boolean) {
    if (saving || offline) return;
    const outcome = await send({ type: "set_card_use", on });
    if (outcome !== "sent") return;
    // The new sub line, and the full note with it when the card has no room (the review
    // of Story 7.2: «on» alone would say purchases go on a card that takes none).
    const use = getSnapshot().envelope?.state.credit?.card?.use;
    const said = [use?.sub, on ? use?.full_note : null].filter(Boolean).join(" ");
    if (said) announce(said);
  }

  async function payOverdue() {
    if (saving || offline || card.overdue_locked_reason) return;
    const amount = card.overdue;
    setOverdueError(null);
    setPaying("overdue");
    const outcome = await send({ type: "pay_card", amount });
    setPaying(null);
    if (outcome === "sent") {
      announcePaid(amount);
      requestAnimationFrame(() => {
        const band = document.getElementById(CRISIS_CHECK_ID);
        (band ?? heading.current)?.focus();
      });
      return;
    }
    if (outcome === "refused") {
      // The amount moved on another device: say so here, the refused view's button follows.
      const message = takeAmountRefusal(() => null);
      if (message) {
        setOverdueError(message);
        announce(message);
      }
    }
  }

  async function payExtra(event: FormEvent) {
    event.preventDefault();
    if (saving || offline || card.extra.locked_reason) return;
    const parsed = parseAmount(extraValue);
    if (!parsed.ok) {
      setExtraError(parsed.message);
      extraField.current?.focus();
      return;
    }
    setExtraError(null);
    const sent = extraValue;
    setPaying("extra");
    const outcome = await send({ type: "pay_card", amount: parsed.amount });
    setPaying(null);
    if (outcome === "sent") {
      setExtraValue((now) => (now === sent ? "" : now));
      announcePaid(parsed.amount);
      // After the render that may have locked the field (nothing left to pay).
      requestAnimationFrame(() => {
        const input = extraField.current;
        if (input?.isConnected) input.focus();
        else heading.current?.focus();
      });
      return;
    }
    if (outcome === "refused") {
      const message = takeAmountRefusal(
        () => getSnapshot().envelope?.state.credit?.card?.extra.range.range_error,
      );
      if (message) {
        setExtraError(message);
        extraField.current?.focus();
      }
    }
  }

  const fixedSaving = sending === "set_card_payment" && checked === "fixed";
  const extraSaving = sending === "pay_card" && paying === "extra";
  const overdueSaving = sending === "pay_card" && paying === "overdue";

  return (
    <section className={styles.card} aria-labelledby="bank-card">
      <h2 id="bank-card" ref={heading} tabIndex={-1} className={styles.heading}>
        {CARD_HEADING}
      </h2>
      <ul className={accountListClass}>
        <AccountRow icon="card" title={card.name} sub={card.sub} amount={card.balance_text} />
      </ul>
      <ul className={styles.rows}>
        {card.rows.map((row) => (
          <li key={row.label} className={styles.row}>
            <span>{row.label}</span>
            <span className={styles.value}>{row.value}</span>
          </li>
        ))}
      </ul>

      {card.overdue_label && (
        <div className={styles.overdue}>
          <p>
            <strong>{card.overdue_label}</strong>: {card.overdue_text}
          </p>
          {card.overdue_locked_reason ? (
            <LockedButton variant="cta" block reason={card.overdue_locked_reason}>
              {payOverdueLabel(card.overdue_text)}
            </LockedButton>
          ) : (
            <Button
              variant="cta"
              block
              saving={overdueSaving}
              locked={offline || (saving && !overdueSaving)}
              aria-describedby={describedBy}
              onClick={() => void payOverdue()}
            >
              {overdueSaving ? SAVING_MESSAGE : payOverdueLabel(card.overdue_text)}
            </Button>
          )}
          {overdueError && <p className={styles.error}>{overdueError}</p>}
        </div>
      )}

      <UseSwitch
        use={card.use}
        saving={sending === "set_card_use"}
        locked={offline || (saving && sending !== "set_card_use")}
        describedBy={describedBy}
        onToggle={(on) => void toggleUse(on)}
      />

      <h3 className={styles.subheading}>{PAYMENT_HEADING}</h3>
      <PaymentChoices
        name="card-payment"
        choices={card.choices}
        checked={checked}
        locked={saving || offline || paymentLocked !== null}
        describedBy={describedBy ?? (paymentLocked ? "card-payment-reason" : undefined)}
        onPick={(mode) => void pick(mode)}
      />
      {checked === "fixed" && !paymentLocked && (
        <form className={styles.form} noValidate onSubmit={(event) => void applyFixed(event)}>
          <Stepper
            label={FIXED_LABEL}
            value={fixedValue}
            onChange={setFixedValue}
            range={card.fixed}
            error={fixedError}
            inputRef={fixedField}
            readOnly={saving}
          />
          <Button
            type="submit"
            variant="secondary"
            block
            saving={fixedSaving}
            locked={offline || (saving && !fixedSaving)}
            aria-describedby={describedBy}
          >
            {fixedSaving ? SAVING_MESSAGE : USE_FIXED_LABEL}
          </Button>
        </form>
      )}
      <p id="card-payment-reason" className={styles.meta}>
        {paymentLocked ?? card.applies_text}
      </p>

      <h3 className={styles.subheading}>{EXTRA_HEADING}</h3>
      {card.extra.locked_reason ? (
        <div className={styles.actions}>
          <LockedButton variant="primary" block reason={card.extra.locked_reason}>
            {PAY_LABEL}
          </LockedButton>
        </div>
      ) : (
        <form className={styles.form} noValidate onSubmit={(event) => void payExtra(event)}>
          <AmountField
            label={EXTRA_LABEL}
            value={extraValue}
            onChange={setExtraValue}
            hint={card.extra.range.range_hint}
            error={extraError}
            inputRef={extraField}
            readOnly={saving}
          />
          <Button
            type="submit"
            variant="primary"
            block
            saving={extraSaving}
            locked={offline || (saving && !extraSaving)}
            aria-describedby={describedBy}
          >
            {extraSaving ? SAVING_MESSAGE : PAY_LABEL}
          </Button>
        </form>
      )}
    </section>
  );
}
