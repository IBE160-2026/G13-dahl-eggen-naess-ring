// The offline bar (DESIGN: Offline bar, `offline-bar`; EXPERIENCE: State Patterns → Offline;
// FR-8). Ink with paper text and an icon, at the top of the content. Its text has a fixed id,
// so every locked game control can name it in `aria-describedby`; there is one bar on a
// page. It is never a live region: the game client announces going offline once through
// announce() (AD-19). «Prøv igjen», when given, fetches the game again (AD-18); if the bar goes
// while it has focus, focus goes to the screen's h1 (`focusFallback`, #259).
import { OFFLINE_MESSAGE, RETRY_LABEL } from "@/shared/api/messages";
import { focusFallback } from "@/shared/gates/focusFallback";
import { Icon } from "../Icon/Icon";
import styles from "./OfflineBar.module.css";

/** The bar text's id, for `aria-describedby` on locked controls. */
export const OFFLINE_BAR_ID = "offline-bar";

type OfflineBarProps = {
  /** Shows «Prøv igjen», which calls this. */
  onRetry?: () => void;
};

export function OfflineBar({ onRetry }: OfflineBarProps) {
  return (
    <div className={styles.bar} data-testid="offline-bar">
      <Icon name="off" />
      <p id={OFFLINE_BAR_ID} className={styles.text}>
        {OFFLINE_MESSAGE}
      </p>
      {onRetry && (
        <button type="button" className={styles.retry} onClick={onRetry} ref={focusFallback}>
          {RETRY_LABEL}
        </button>
      )}
    </div>
  );
}
