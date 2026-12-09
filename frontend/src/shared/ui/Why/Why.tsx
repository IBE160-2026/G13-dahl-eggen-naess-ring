// «Hvorfor?» (surface 14, UX-DR20, FR-38; mockup `[data-why]` and `.why`; Story 9.1): a
// button with the `q` icon that expands the engine's explanation in place, under it. The
// button says whether the panel is open (`aria-expanded`) and names it (`aria-controls`),
// and focus stays on the button when it toggles. The panel is a list of lines, each a text
// with the engine's amount beside it; nothing here computes a figure (NFR-4). It has no
// live region: the player opened it and reads on. With no lines there is nothing to
// explain, so nothing shows. `compact` is the bank row's form: a small text button over a
// soft panel, since the row already sits on a white card.
import { useId, useState } from "react";
import type { components } from "@/shared/api/schema";
import { buttonClassName } from "@/shared/ui/Button/Button";
import { Icon } from "@/shared/ui/Icon/Icon";
import styles from "./Why.module.css";

export const WHY_LABEL = "Hvorfor?";

/** One line of an explanation, as the view sends it: the text and the engine's amount. */
export type WhyLine = Pick<components["schemas"]["ExplainLine"], "text" | "amount_text">;

type WhyProps = {
  lines: readonly WhyLine[];
  /** The bank row's small form. */
  compact?: boolean;
};

export function Why({ lines, compact = false }: WhyProps) {
  const [open, setOpen] = useState(false);
  const panelId = useId();
  if (lines.length === 0) return null;
  const toggle = compact
    ? `${styles.toggle} ${styles.compactToggle}`
    : buttonClassName("secondary", false, styles.toggle);
  return (
    <div className={compact ? `${styles.why} ${styles.compact}` : styles.why}>
      <button
        type="button"
        className={toggle}
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((shown) => !shown)}
      >
        <Icon name="q" size="sm" />
        {WHY_LABEL}
      </button>
      <div id={panelId} className={styles.panel} hidden={!open}>
        <ul className={styles.lines}>
          {lines.map((line, index) => (
            <li key={`${index}:${line.text}`}>
              <span className={styles.text}>{line.text}</span>
              {line.amount_text !== null && (
                <span className={styles.amount}>{line.amount_text}</span>
              )}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
