// An event option (DESIGN: Event option; mockup `.ev-opt`): a button that shows the action
// and the engine-formatted kroner. While its choice is saving it reads «Lagrer …» in
// place of the amount and keeps focus; while any choice is saving, every option is
// aria-disabled (never `disabled`, so focus stays). The space between the two spans
// keeps them apart in the button's name; the flex layout doesn't render it.
import type { ReactNode } from "react";
import { SAVING_MESSAGE } from "@/shared/api/messages";
import styles from "./EventOption.module.css";

type EventOptionProps = {
  text: string;
  amountText: string;
  /** This option's choice is being saved. */
  saving: boolean;
  /** Some choice is being saved: the option can't be chosen. */
  locked: boolean;
  onChoose: () => void;
};

export function EventOption({ text, amountText, saving, locked, onChoose }: EventOptionProps) {
  return (
    <button
      type="button"
      className={[styles.option, saving ? styles.saving : undefined].filter(Boolean).join(" ")}
      aria-disabled={locked ? "true" : undefined}
      onClick={() => {
        if (!locked) onChoose();
      }}
    >
      <span>{text}</span>{" "}
      <span className={styles.amount}>{saving ? SAVING_MESSAGE : amountText}</span>
    </button>
  );
}

/** The option list. */
export function EventOptions({ children }: { children: ReactNode }) {
  return <div className={styles.options}>{children}</div>;
}
