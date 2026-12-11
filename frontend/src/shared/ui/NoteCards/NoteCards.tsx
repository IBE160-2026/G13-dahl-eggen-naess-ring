// Note cards (DESIGN «Note card (dropped)», UX-DR15; Story 6.2): a list of quiet white cards,
// each with a round × icon, the engine's label («Ble ikke noe av») and its sentence («Kino
// ble ikke noe av. Du manglet 78 kr da mars var over.»). Hjem shows last month's under
// «Denne måneden», and the ending month 60's, since no month follows to show them. The icon
// is decorative; the label says what the note is. Every text comes from the view (AD-13).
import type { PlayerView } from "@/shared/api/client";
import { Icon } from "../Icon/Icon";
import styles from "./NoteCards.module.css";

export type Note = {
  /** A key unique in the list, such as the activity's id. */
  key: string;
  label: string;
  text: string;
};

type NoteCardsProps = {
  notes: Note[];
  /** The list's accessible name, read before the cards. */
  name: string;
  /** Spacing from the screen's layout. */
  className?: string;
};

export function NoteCards({ notes, name, className }: NoteCardsProps) {
  if (notes.length === 0) return null;
  return (
    <ul className={className ? `${styles.notes} ${className}` : styles.notes} aria-label={name}>
      {notes.map((note) => (
        <li key={note.key} className={styles.note}>
          <span className={styles.icon} aria-hidden="true">
            <Icon name="x" size="sm" />
          </span>
          <span className={styles.body}>
            <span className={styles.label}>{note.label}</span>
            <span>{note.text}</span>
          </span>
        </li>
      ))}
    </ul>
  );
}

/** The plan's «Ble ikke noe av» notes as note cards: last month's, or month 60's on a
 *  completed life (the engine picks the month). */
export function droppedNotes(view: PlayerView): Note[] {
  return (view.plan?.dropped ?? []).map((item) => ({
    key: item.activity,
    label: item.label,
    text: item.text,
  }));
}
