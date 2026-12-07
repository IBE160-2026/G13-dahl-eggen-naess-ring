// The transaction row (DESIGN «Transaction row», `components.transaction-row`; mockup `.tx`;
// Story 3.1): a 10px money colour key, the text, and the signed amount at the right. The
// key is square for money in and out, round for interest, and muted for a move between the
// player's own accounts, which has no sign. The text and the amount come from the engine;
// the key only repeats them. It is a list item: the caller owns the list.
import styles from "./TransactionRow.module.css";

export type EntryKey = "in" | "out" | "rate" | "move";

type TransactionRowProps = {
  entryKey: EntryKey;
  text: string;
  /** The engine's amount: signed («+12 kr», «−250 kr»), or plain for a move. */
  amount: string;
};

export function TransactionRow({ entryKey, text, amount }: TransactionRowProps) {
  return (
    <li className={styles.row}>
      <span className={styles.key} data-key={entryKey} aria-hidden="true" />
      <span className={styles.text}>{text}</span>
      <span className={styles.amount}>{amount}</span>
    </li>
  );
}

/** The list the rows sit in. */
export const transactionListClass = styles.list;
