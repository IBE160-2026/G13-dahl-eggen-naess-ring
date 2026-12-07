// The money chip (DESIGN «Money chip», UX-DR10; Story 3.1): a white pill with a 10px colour
// key and the engine's text. The key is square for money in and out and round for interest;
// `neutral` (the muted key) is for a saved amount and the wellbeing chips. The key only
// repeats what the text says: the text carries the sign and the word, never the colour.
// With `onInfo` the chip is a button with a cobalt (i) that opens a sheet (the interest
// chip); without it the chip is read-only text.
import { Icon } from "../Icon/Icon";
import styles from "./MoneyChip.module.css";

export type MoneyKey = "in" | "out" | "rate" | "neutral";

type MoneyChipProps = {
  moneyKey: MoneyKey;
  text: string;
  /** Opens the chip's sheet; the chip then becomes a button with an (i). */
  onInfo?: () => void;
};

export function MoneyChip({ moneyKey, text, onInfo }: MoneyChipProps) {
  const key = <span className={styles.key} data-key={moneyKey} aria-hidden="true" />;
  if (!onInfo) {
    return (
      <span className={styles.chip}>
        {key}
        {text}
      </span>
    );
  }
  return (
    <button
      type="button"
      className={`${styles.chip} ${styles.button}`}
      aria-haspopup="dialog"
      onClick={onInfo}
    >
      {key}
      {text}
      <span className={styles.info} aria-hidden="true">
        <Icon name="info" size="sm" />
      </span>
    </button>
  );
}
