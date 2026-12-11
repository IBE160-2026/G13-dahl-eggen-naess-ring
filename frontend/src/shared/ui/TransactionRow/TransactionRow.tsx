// The transaction row (DESIGN «Transaction row», `components.transaction-row`; mockup `.tx`;
// Story 3.1): a 10px money colour key, the text, and the signed amount at the right. The
// key is square for money in and out, round for interest, and muted for a move between the
// player's own accounts, which has no sign. The text and the amount come from the engine;
// the key only repeats them. It is a list item: the caller owns the list. With `why` (Story
// 9.1) the row's «Hvorfor?» sits under it, in its compact form, described by the row's text.
// With `earlier` (Story 9.2) the compact «Tidligere valg» note sits between the line and the
// «Hvorfor?».
import { useId } from "react";
import { PastChoiceNote, type PastChoice } from "@/shared/ui/PastChoiceNote/PastChoiceNote";
import { Why, type WhyLine } from "@/shared/ui/Why/Why";
import styles from "./TransactionRow.module.css";

export type EntryKey = "in" | "out" | "rate" | "move";

type TransactionRowProps = {
  entryKey: EntryKey;
  text: string;
  /** The engine's amount: signed («+12 kr», «−250 kr»), or plain for a move. */
  amount: string;
  /** «Hvorfor?»'s lines for this row (the view's `explain` part); none shows no button. */
  why?: readonly WhyLine[];
  /** The «Tidligere valg» note for this row (the view's `explain` part), or none. */
  earlier?: PastChoice | null;
};

export function TransactionRow({ entryKey, text, amount, why, earlier }: TransactionRowProps) {
  const textId = useId();
  return (
    <li className={styles.row}>
      <div className={styles.line}>
        <span className={styles.key} data-key={entryKey} aria-hidden="true" />
        <span id={textId} className={styles.text}>
          {text}
        </span>
        <span className={styles.amount}>{amount}</span>
      </div>
      <PastChoiceNote note={earlier} compact />
      {why && <Why lines={why} compact describedBy={textId} />}
    </li>
  );
}

/** The list the rows sit in. */
export const transactionListClass = styles.list;
