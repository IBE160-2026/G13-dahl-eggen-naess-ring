// «Hva gikk pengene til?» (UX-DR29, FR-23; DESIGN «Month summary»; EXPERIENCE «Month
// summary»; Story 3.3): a closed row under «Denne måneden»'s chips on Hjem that expands in
// place, as the bank's «Hvorfor?» does: the button says whether it is open
// (`aria-expanded`) and names its panel (`aria-controls`), and focus stays on it. Open, it
// lists the engine's rows: the month's spending with the level's example purchases as a
// meta line, the fixed costs with their names, the month's automatic transfers from savings
// («Flyttet fra sparekontoen», Story 3.4), and, in the month the player turns 18, one line
// about the bills. Each row's mark follows the engine's `key`, as the bank's transaction
// rows do: money out is red, a move between the player's own accounts (the automatic
// transfer) is muted. Every text and amount is the engine's (AD-13). With no row there is
// nothing to say, so nothing shows.
import { useId, useState } from "react";
import type { PlayerView } from "@/shared/api/client";
import { Icon } from "@/shared/ui/Icon/Icon";
import styles from "./Hub.module.css";

export const SUMMARY_LABEL = "Hva gikk pengene til?";

type Row = NonNullable<PlayerView["hub"]>["month_summary"][number];

export function MonthSummary({ rows }: { rows: readonly Row[] }) {
  const [open, setOpen] = useState(false);
  const panelId = useId();
  if (rows.length === 0) return null;
  return (
    <div className={styles.summary}>
      <button
        type="button"
        className={styles.summaryToggle}
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((shown) => !shown)}
      >
        <span>{SUMMARY_LABEL}</span>
        <span className={styles.summaryChev} aria-hidden="true">
          <Icon name="chev" size="sm" />
        </span>
      </button>
      <div id={panelId} className={styles.summaryPanel} hidden={!open}>
        <ul className={styles.summaryRows}>
          {rows.map((row) =>
            row.amount_text === null ? (
              <li key={row.id} className={styles.summaryLine}>
                {row.title}
              </li>
            ) : (
              <li key={row.id} className={styles.summaryRow}>
                <div className={styles.summaryRowLine}>
                  <span className={styles.summaryKey} data-key={row.key} aria-hidden="true" />
                  <span className={styles.summaryTitle}>{row.title}</span>
                  <span className={styles.summaryAmount}>{row.amount_text}</span>
                </div>
                {row.meta && <p className={styles.summaryMeta}>{row.meta}</p>}
              </li>
            ),
          )}
        </ul>
      </div>
    </div>
  );
}
