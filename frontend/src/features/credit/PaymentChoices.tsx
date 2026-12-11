"use client";

// «Slik betaler du kortregningen» (FR-26, UX-DR24; DESIGN «Option radio card»; Story 7.1):
// the three ways to pay the card's bill as option radio cards, from the view's `choices`
// (the whole bill, the minimum with how long and how much interest paying only it takes,
// and a fixed amount). The one in use is marked; the caller sends the pick. Locked radios
// stay focusable and are described by what locks them.
import { OptionRadio, OptionRadioGroup } from "@/shared/ui/OptionRadio/OptionRadio";
import type { PlayerView } from "@/shared/api/client";
import styles from "./Credit.module.css";

export const PAYMENT_HEADING = "Slik betaler du kortregningen";
/** The mark on the payment choice in use. */
export const CURRENT_PAYMENT = "Dette bruker du nå";

type CreditPart = NonNullable<PlayerView["credit"]>;
export type PaymentChoice = NonNullable<CreditPart["offer"]>["choices"][number];
export type PaymentMode = PaymentChoice["mode"];
export type AmountRange = NonNullable<CreditPart["offer"]>["fixed"];

type PaymentChoicesProps = {
  /** Names the radios, unique on the page. */
  name: string;
  choices: PaymentChoice[];
  checked: PaymentMode;
  locked: boolean;
  describedBy?: string;
  onPick: (mode: PaymentMode) => void;
};

export function PaymentChoices({
  name,
  choices,
  checked,
  locked,
  describedBy,
  onPick,
}: PaymentChoicesProps) {
  return (
    <div className={styles.choices}>
      <OptionRadioGroup legend={PAYMENT_HEADING} hideLegend>
        {choices.map((choice) => (
          <OptionRadio
            key={choice.mode}
            name={name}
            value={choice.mode}
            checked={checked === choice.mode}
            title={choice.title}
            meaning={
              <>
                {choice.meaning}
                {choice.figures && <span className={styles.mark}>{choice.figures}</span>}
                {choice.current && <span className={styles.mark}>{CURRENT_PAYMENT}</span>}
              </>
            }
            locked={locked}
            describedBy={describedBy}
            onSelect={(value) => onPick(value as PaymentMode)}
          />
        ))}
      </OptionRadioGroup>
    </div>
  );
}
