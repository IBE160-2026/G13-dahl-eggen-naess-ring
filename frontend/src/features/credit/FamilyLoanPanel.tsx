"use client";

// The family loan in the bank (FR-27, FR-45, UX-DR24, UX-DR44; rule 4; Story 7.4), on
// /penger after the card panel while a loan from family runs. Every text and figure is the
// view's `credit.family.loan` (AD-13):
//
// - the loan as an account row: «Lån fra mamma», «Ingen rente» under, what is left as a
//   signed amount;
// - key-value rows: the next instalment and how many are left;
// - «Betal ned lånet»: the shared amount field with the engine's range and «Betal», which
//   sends `pay_family_loan` (no fee; the current account first, then savings). With no
//   money a locked «Betal» with the engine's reason.
//
// The send is a money action with the Saving state, locked offline (described by the
// offline bar); an amount refusal shows at the field, any other refusal is the chrome line.
// When the payment ends the loan the panel goes away, so focus moves to the card heading
// or, with no card, to the accounts.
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
import { PAY_LABEL } from "./CardPanel";
import styles from "./Credit.module.css";
import { takeAmountRefusal } from "./refusal";

export const LOAN_HEADING = "Lån fra familien";
export const PAYOFF_LABEL = "Beløp å betale";
/** Announced after a payment when the newest bank row isn't that payment. */
export const PAID_BACK_MESSAGE = "Betalt tilbake.";

type LoanData = NonNullable<NonNullable<NonNullable<PlayerView["credit"]>["family"]>["loan"]>;

type FamilyLoanPanelProps = {
  view: PlayerView;
  loan: LoanData;
  pendingAction: PendingAction | null;
  offline: boolean;
  /** Called before a send, so the bank's transfer field leaves the refusal to this field. */
  onSend?: () => void;
};

export function FamilyLoanPanel({
  view,
  loan,
  pendingAction,
  offline,
  onSend,
}: FamilyLoanPanelProps) {
  const router = useRouter();
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);
  const field = useRef<HTMLInputElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const saving = pendingAction !== null;
  const paying = pendingAction?.action.type === "pay_family_loan";
  const describedBy = offline ? OFFLINE_BAR_ID : undefined;

  useEffect(() => holdAmountField(), []);

  async function pay(event: FormEvent) {
    event.preventDefault();
    if (saving || offline || loan.payoff.locked_reason) return;
    const parsed = parseAmount(value);
    if (!parsed.ok) {
      setError(parsed.message);
      field.current?.focus();
      return;
    }
    setError(null);
    onSend?.();
    const sent = value;
    const outcome = await sendAction({ type: "pay_family_loan", amount: parsed.amount }, view);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome === "sent") {
      setValue((now) => (now === sent ? "" : now));
      const newest = getSnapshot().envelope?.state.bank?.entries[0];
      const ours = newest?.kind === "to_family" && newest.amount === parsed.amount;
      announce(ours ? `${newest.text}: ${newest.amount_text}` : PAID_BACK_MESSAGE);
      // After the render that may have removed the panel (the loan paid off).
      requestAnimationFrame(() => {
        const input = field.current;
        if (input?.isConnected) input.focus();
        else
          (
            document.getElementById("bank-card") ?? document.getElementById("bank-accounts")
          )?.focus();
      });
      return;
    }
    if (outcome === "refused") {
      const message = takeAmountRefusal(
        () => getSnapshot().envelope?.state.credit?.family?.loan?.payoff.range.range_error,
      );
      if (message) {
        setError(message);
        field.current?.focus();
      }
    }
  }

  return (
    <section className={styles.card} aria-labelledby="bank-family-loan">
      <h2 id="bank-family-loan" ref={heading} tabIndex={-1} className={styles.heading}>
        {LOAN_HEADING}
      </h2>
      <ul className={accountListClass}>
        <AccountRow icon="user" title={loan.name} sub={loan.sub} amount={loan.left_text} />
      </ul>
      <ul className={styles.rows}>
        {loan.rows.map((row) => (
          <li key={row.label} className={styles.row}>
            <span>{row.label}</span>
            <span className={styles.value}>{row.value}</span>
          </li>
        ))}
      </ul>

      <h3 className={styles.subheading}>{loan.payoff_label}</h3>
      {loan.payoff.locked_reason ? (
        <div className={styles.actions}>
          <LockedButton variant="primary" block reason={loan.payoff.locked_reason}>
            {PAY_LABEL}
          </LockedButton>
        </div>
      ) : (
        <form className={styles.form} noValidate onSubmit={(event) => void pay(event)}>
          <AmountField
            label={PAYOFF_LABEL}
            value={value}
            onChange={setValue}
            hint={loan.payoff.range.range_hint}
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
            aria-describedby={describedBy}
          >
            {paying ? SAVING_MESSAGE : PAY_LABEL}
          </Button>
        </form>
      )}
    </section>
  );
}
