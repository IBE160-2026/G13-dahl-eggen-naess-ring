// The past-choice note (DESIGN «Past-choice note», `components.past-choice-note`, UX-DR15;
// mockup `.note`; Story 9.2): «Tidligere valg» on an effect that traces back to an earlier
// choice. A paper card with a round cobalt history icon, the cobalt label and the engine's
// one sentence («Du valgte «Låne Jonas pengene» i mai.»). The result (surface 13) and the
// event gate (surface 12) show the card; a bank row (surface 17) shows the `compact` form,
// a small inline line with no card, since the row already sits on a white card. The icon
// is decorative; the «: » between the label and the sentence (visually hidden on the card,
// shown in the compact form, where both share a line) makes a screen reader read
// «Tidligere valg: <sentence>». The note has no live region: it is part of the
// screen it sits on. Both texts come from the view (AD-13); with no note nothing renders.
import type { components } from "@/shared/api/schema";
import { Icon } from "@/shared/ui/Icon/Icon";
import styles from "./PastChoiceNote.module.css";

/** The note as the view sends it: the label and the sentence. */
export type PastChoice = components["schemas"]["ExplainNote"];

type PastChoiceNoteProps = {
  note: PastChoice | null | undefined;
  /** The bank row's small inline form. */
  compact?: boolean;
  /** Spacing from the screen's layout. */
  className?: string;
};

export function PastChoiceNote({ note, compact = false, className }: PastChoiceNoteProps) {
  if (!note) return null;
  const classes = [styles.note, compact && styles.compact, className].filter(Boolean).join(" ");
  return (
    <p className={classes} data-note="past-choice">
      <span className={styles.icon} aria-hidden="true">
        <Icon name="past" size="sm" />
      </span>
      <span className={styles.body}>
        <span className={styles.label}>{note.label}</span>
        <span className={styles.hidden}>: </span>
        <span className={styles.text}>{note.text}</span>
      </span>
    </p>
  );
}
