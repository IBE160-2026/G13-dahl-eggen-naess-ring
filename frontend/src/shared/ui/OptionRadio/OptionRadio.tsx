// Option radio cards (DESIGN: Option radio card; UX-DR37). Native radios in one fieldset,
// so arrow keys and the legend work as the platform does. The title and the amount sit on
// one line, with the meaning below; selected is a 2px ink border and a coral dot inside an
// ink ring. Changing the value never re-renders the group's nodes, so focus stays put.
import type { ChangeEvent, ReactNode } from "react";
import styles from "./OptionRadio.module.css";

type GroupProps = {
  legend: string;
  /** The legend is read by screen readers but not shown (the heading above says it). */
  hideLegend?: boolean;
  children: ReactNode;
};

export function OptionRadioGroup({ legend, hideLegend = false, children }: GroupProps) {
  return (
    <fieldset className={styles.group}>
      <legend className={hideLegend ? styles.hidden : styles.legend}>{legend}</legend>
      <div className={styles.cards}>{children}</div>
    </fieldset>
  );
}

type OptionProps = {
  name: string;
  value: string;
  checked: boolean;
  title: ReactNode;
  /** Formatted by the engine; the frontend never formats an amount (AD-13). */
  amount?: ReactNode;
  meaning?: ReactNode;
  /** Locked while a request is out: still focusable, changes are ignored by the owner. */
  locked?: boolean;
  /** An element that says why it is locked, such as the offline bar (Story 2.8). */
  describedBy?: string;
  onSelect: (value: string) => void;
};

export function OptionRadio({
  name,
  value,
  checked,
  title,
  amount,
  meaning,
  locked = false,
  describedBy,
  onSelect,
}: OptionProps) {
  function onChange(event: ChangeEvent<HTMLInputElement>) {
    if (!locked) onSelect(event.target.value);
  }
  return (
    <label className={styles.card}>
      <input
        className={styles.input}
        type="radio"
        name={name}
        value={value}
        checked={checked}
        aria-disabled={locked ? "true" : undefined}
        aria-describedby={describedBy}
        onChange={onChange}
      />
      <span className={styles.body}>
        <span className={styles.titleLine}>
          <span>{title}</span>
          {amount !== undefined && <span className={styles.amount}>{amount}</span>}
        </span>
        {meaning !== undefined && <span className={styles.meaning}>{meaning}</span>}
      </span>
    </label>
  );
}
