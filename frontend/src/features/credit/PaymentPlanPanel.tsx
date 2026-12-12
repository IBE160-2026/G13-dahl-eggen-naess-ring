"use client";

// The payment plan in the bank (FR-32b, FR-45, UX-DR24, UX-DR44; rule 15; Story 7.8), on
// /penger after the consumer loan while a plan runs (the card balance split into monthly
// instalments in a crisis month). Nothing shows without one. Every text and figure is the
// view's `payment_plan` (AD-13):
//
// - the plan as an account row: «Nedbetalingsplan», the engine's sub line (the card is
//   blocked until it is paid), what is left as a signed amount;
// - key-value rows: the yearly rate, the next instalment, how many are left and this
//   month's interest;
// - «Betal ned planen»: the shared amount field with the engine's range and «Betal», which
//   sends `pay_payment_plan` (no fee; the current account first, then savings). With no
//   money a locked «Betal» with the engine's reason.
//
// The send is a money action with the Saving state, locked offline (described by the
// offline bar); an amount refusal shows at the field, any other refusal is the chrome line.
// After a payment focus stays on the amount field. When the field is gone it moves to the
// plan's heading (a payment that leaves the accounts at 0 locks «Betal» while the plan still
// shows) or, once the payment ended the plan and the panel went away (the card no longer
// blocked), to the card heading or, with no card, to the accounts.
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

export const PLAN_HEADING = "Kortgjelda delt opp";
export const PLAN_HEADING_ID = "bank-payment-plan";
export const PAYOFF_LABEL = "Beløp å betale på planen";
/** Announced after a payment when the newest bank row isn't that payment. */
export const PAID_MESSAGE = "Betalt på planen.";

type PaymentPlanPanelProps = {
  view: PlayerView;
  pendingAction: PendingAction | null;
  offline: boolean;
  /** Called before a send, so the bank's transfer field leaves the refusal to this field. */
  onSend?: () => void;
};

export function PaymentPlanPanel({ view, ...rest }: PaymentPlanPanelProps) {
  if (!view.payment_plan) return null;
  return <RunningPlan view={view} plan={view.payment_plan} {...rest} />;
}

type Plan = NonNullable<PlayerView["payment_plan"]>;

function RunningPlan({
  view,
  plan,
  pendingAction,
  offline,
  onSend,
}: PaymentPlanPanelProps & { plan: Plan }) {
  const router = useRouter();
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);
  const field = useRef<HTMLInputElement>(null);
  const saving = pendingAction !== null;
  const paying = pendingAction?.action.type === "pay_payment_plan";
  const describedBy = offline ? OFFLINE_BAR_ID : undefined;

  useEffect(() => holdAmountField(), []);

  async function pay(event: FormEvent) {
    event.preventDefault();
    if (saving || offline || plan.payoff.locked_reason) return;
    const parsed = parseAmount(value);
    if (!parsed.ok) {
      setError(parsed.message);
      field.current?.focus();
      return;
    }
    setError(null);
    onSend?.();
    const sent = value;
    const outcome = await sendAction({ type: "pay_payment_plan", amount: parsed.amount }, view);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome === "sent") {
      setValue((now) => (now === sent ? "" : now));
      const newest = getSnapshot().envelope?.state.bank?.entries[0];
      const ours = newest?.kind === "to_plan" && newest.amount === parsed.amount;
      announce(ours ? `${newest.text}: ${newest.amount_text}` : PAID_MESSAGE);
      // After the render that may have removed the panel (the plan paid off).
      requestAnimationFrame(() => {
        const input = field.current;
        if (input?.isConnected) input.focus();
        else
          (
            document.getElementById(PLAN_HEADING_ID) ??
            document.getElementById("bank-card") ??
            document.getElementById("bank-accounts")
          )?.focus();
      });
      return;
    }
    if (outcome === "refused") {
      const message = takeAmountRefusal(
        () => getSnapshot().envelope?.state.payment_plan?.payoff.range.range_error,
      );
      if (message) {
        setError(message);
        field.current?.focus();
      }
    }
  }

  return (
    <section className={styles.card} aria-labelledby={PLAN_HEADING_ID}>
      <h2 id={PLAN_HEADING_ID} tabIndex={-1} className={styles.heading}>
        {PLAN_HEADING}
      </h2>
      <ul className={accountListClass}>
        <AccountRow icon="card" title={plan.name} sub={plan.sub} amount={plan.left_text} />
      </ul>
      <ul className={styles.rows}>
        {plan.rows.map((row) => (
          <li key={row.label} className={styles.row}>
            <span>{row.label}</span>
            <span className={styles.value}>{row.value}</span>
          </li>
        ))}
      </ul>

      <h3 className={styles.subheading}>{plan.payoff_label}</h3>
      {plan.payoff.locked_reason ? (
        <div className={styles.actions}>
          <LockedButton variant="primary" block reason={plan.payoff.locked_reason}>
            {PAY_LABEL}
          </LockedButton>
        </div>
      ) : (
        <form className={styles.form} noValidate onSubmit={(event) => void pay(event)}>
          <AmountField
            label={PAYOFF_LABEL}
            value={value}
            onChange={setValue}
            hint={plan.payoff.range.range_hint}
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
