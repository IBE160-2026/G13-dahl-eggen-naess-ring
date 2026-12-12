// The wellbeing status pill and its dot (DESIGN `status-pill`, «Wellbeing tile»; #383): the
// band's soft fill behind muted ink in the pill font, an 8px dot in the band's colour before
// the word. Used by the hub's wellbeing tile (Story 2.7), whose bars carry the bare dot, and by
// the ending's facts card (Story 4.4), so it lives here (AD-21). The band always comes from
// the view (AD-13); the dot is hidden from screen readers and the word is always there, so
// colour is never the only signal. The status colours belong to wellbeing only (DESIGN).
// Its placement belongs to the screen, so `className` carries only layout.
import type { ReactNode } from "react";
import type { PlayerView } from "@/shared/api/client";
import styles from "./StatusPill.module.css";

/** A wellbeing band, as the view gives it. */
export type StatusBand = NonNullable<PlayerView["wellbeing"]>["score"]["band"];

/** The band's dot, hidden from screen readers. */
export function StatusDot({ band }: { band: StatusBand }) {
  return <span className={styles.dot} data-band={band} aria-hidden="true" />;
}

type StatusPillProps = {
  band: StatusBand;
  /** The band's word, from the view. */
  children: ReactNode;
  /** Layout from the screen, e.g. its alignment in a row. */
  className?: string;
};

export function StatusPill({ band, children, className }: StatusPillProps) {
  return (
    <span className={className ? `${styles.pill} ${className}` : styles.pill} data-band={band}>
      <StatusDot band={band} />
      {children}
    </span>
  );
}
