// The closed row (DESIGN «Month summary», EXPERIENCE «What comes next»; Stories 3.3 and 9.4):
// a white card whose one button opens its panel in place. The button says whether it is
// open (`aria-expanded`) and names its panel (`aria-controls`), and focus stays on it when it
// toggles, as «Hvorfor?» does. It has no live region: the player opened it and reads on.
// Hjem's «Hva gikk pengene til?» and the bank's «Hva kommer neste måned» use it (the rule of
// two moved it here from Hjem). The panel's lines are the callers' own, in the shared line
// style (`closedRowClasses`): a money colour key, the engine's text, the engine's amount at
// the right, and an optional meta line under it.
import { useId, useState, type ReactNode } from "react";
import { Icon } from "@/shared/ui/Icon/Icon";
import styles from "./ClosedRow.module.css";

type ClosedRowProps = {
  /** The button's text, the row's name (UI chrome). */
  label: string;
  children: ReactNode;
  /** Spacing from the surface the row sits on. */
  className?: string;
};

export function ClosedRow({ label, children, className }: ClosedRowProps) {
  const [open, setOpen] = useState(false);
  const panelId = useId();
  return (
    <div className={className ? `${styles.row} ${className}` : styles.row}>
      <button
        type="button"
        className={styles.toggle}
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((shown) => !shown)}
      >
        <span>{label}</span>
        <span className={styles.chev} aria-hidden="true">
          <Icon name="chev" size="sm" />
        </span>
      </button>
      <div id={panelId} className={styles.panel} hidden={!open}>
        {children}
      </div>
    </div>
  );
}

/** The panel's line style: the list, a line item (`item`, or `text` for a line with no
 *  amount), its row (`line`), the key (`key`, `data-key` «out», «move», or «none» for no
 *  visible key), the title, the amount, a meta line under it, and a strong `total` line. */
export const closedRowClasses = {
  list: styles.list,
  item: styles.item,
  text: styles.text,
  line: styles.line,
  key: styles.key,
  title: styles.title,
  amount: styles.amount,
  meta: styles.meta,
  total: styles.total,
};
