"use client";

// The card offer (FR-19, FR-26, FR-55, NFR-4; EXPERIENCE «Credit card», «Offer card»; Story
// 7.1), in the bank from 18 and under M-070 in its thread on /mobil. Every text and figure
// comes from the view's `credit.offer` (AD-13): the name and description, the teaching
// point, the limit, the yearly rate, what a full limit costs paid only at the minimum
// («51 måneder, 5 508 kr i renter»), the item's tip, and the three payment choices. A fixed
// amount opens the stepper (100 kr steps from the engine's `min`), starting at `min`.
// «Ta kortet» sends `take_card` with the choice; while it saves it reads «Lagrer …», offline
// it is locked and described by the offline bar, and with the engine's `locked_reason` (no
// steady wage, the setup, a finished life) it is a locked button with that reason. On
// success the take is announced and `onTaken` says where focus goes. An amount refusal shows
// at the stepper's field; any other refusal is the chrome line.
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import type { PlayerView } from "@/shared/api/client";
import { holdAmountField, sendAction, type PendingAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF, SAVING_MESSAGE } from "@/shared/api/messages";
import { getSnapshot } from "@/shared/api/store";
import { parseAmount } from "@/shared/ui/AmountField/AmountField";
import { Button } from "@/shared/ui/Button/Button";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { LockedButton } from "@/shared/ui/LockedButton/LockedButton";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import styles from "./Credit.module.css";
import { PAYMENT_HEADING, PaymentChoices, type PaymentMode } from "./PaymentChoices";
import { takeAmountRefusal } from "./refusal";
import { Stepper } from "./Stepper";

export const LIMIT_LABEL = "Grense";
export const RATE_LABEL = "Rente per år";
export const FIXED_LABEL = "Fast beløp hver måned";
/** Announced after the card is taken. */
export const TAKEN_MESSAGE = "Du har fått kredittkort.";

type CreditPart = NonNullable<PlayerView["credit"]>;
export type CardOfferData = NonNullable<CreditPart["offer"]>;

type CardOfferProps = {
  view: PlayerView;
  offer: CardOfferData;
  pendingAction: PendingAction | null;
  offline: boolean;
  /** The title's id, which names the card. */
  headingId: string;
  /** The title's level: h2 in the bank and in a thread. */
  level?: 2 | 3;
  /** Called before a send, so the bank's transfer field leaves the refusal to the card. */
  onSend?: () => void;
  /** Called after a take the server accepted, to move focus. */
  onTaken?: () => void;
};

export function CardOffer({
  view,
  offer,
  pendingAction,
  offline,
  headingId,
  level = 2,
  onSend,
  onTaken,
}: CardOfferProps) {
  const Title = level === 2 ? "h2" : "h3";
  const router = useRouter();
  const [mode, setMode] = useState<PaymentMode>("full");
  const [value, setValue] = useState(String(offer.fixed.min));
  const [error, setError] = useState<string | null>(null);
  const field = useRef<HTMLInputElement>(null);
  const saving = pendingAction !== null;
  const taking = pendingAction?.action.type === "take_card";
  const locked = offer.locked_reason;

  // The stepper's refusals land at its field, also in a thread.
  useEffect(() => holdAmountField(), []);

  async function take() {
    if (saving || offline || locked) return;
    let payment;
    if (mode === "fixed") {
      const parsed = parseAmount(value);
      if (!parsed.ok) {
        setError(parsed.message);
        field.current?.focus();
        return;
      }
      payment = { mode, amount: parsed.amount } as const;
    } else {
      payment = { mode } as const;
    }
    setError(null);
    onSend?.();
    const outcome = await sendAction({ type: "take_card", payment }, view);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome === "sent") {
      announce(TAKEN_MESSAGE);
      requestAnimationFrame(() => onTaken?.());
      return;
    }
    if (outcome === "refused") {
      const message = takeAmountRefusal(
        () => getSnapshot().envelope?.state.credit?.offer?.fixed.range_error,
      );
      if (message && mode === "fixed") {
        setError(message);
        field.current?.focus();
      }
    }
  }

  return (
    <section className={styles.card} aria-labelledby={headingId}>
      <Title id={headingId} className={styles.heading}>
        {offer.name}
      </Title>
      {offer.description && <p className={styles.text}>{offer.description}</p>}
      <p className={styles.text}>{offer.teaching}</p>
      <ul className={styles.rows}>
        <li className={styles.row}>
          <span>{LIMIT_LABEL}</span>
          <span className={styles.value}>{offer.limit_text}</span>
        </li>
        <li className={styles.row}>
          <span>{RATE_LABEL}</span>
          <span className={styles.value}>{offer.rate_text}</span>
        </li>
        <li className={styles.row}>
          <span>{offer.cost_label}</span>
          <span className={styles.value}>{offer.cost_text}</span>
        </li>
      </ul>
      {offer.tip && <p className={styles.tip}>{offer.tip}</p>}
      <h3 className={styles.subheading}>{PAYMENT_HEADING}</h3>
      <PaymentChoices
        name={`${headingId}-payment`}
        choices={offer.choices}
        checked={mode}
        locked={saving}
        describedBy={offline ? OFFLINE_BAR_ID : undefined}
        onPick={(next) => {
          if (saving) return;
          setMode(next);
          setError(null);
        }}
      />
      {mode === "fixed" && (
        <div className={styles.form}>
          <Stepper
            label={FIXED_LABEL}
            value={value}
            onChange={setValue}
            range={offer.fixed}
            error={error}
            inputRef={field}
            readOnly={saving}
          />
        </div>
      )}
      <div className={styles.actions}>
        {locked ? (
          <LockedButton variant="primary" block reason={locked}>
            {offer.action_label}
          </LockedButton>
        ) : (
          <Button
            variant="primary"
            block
            saving={taking}
            locked={offline || (saving && !taking)}
            aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
            onClick={() => void take()}
          >
            {taking ? SAVING_MESSAGE : offer.action_label}
          </Button>
        )}
      </div>
    </section>
  );
}
