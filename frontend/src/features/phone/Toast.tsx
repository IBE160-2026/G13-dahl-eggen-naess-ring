"use client";

// Surface 09, the message toast (FR-54, UX-DR18; DESIGN «Toast»; mockup `showToast()`;
// Story 5.1). Below 1100px a white card at the top of Hjem, first in reading order: the
// sender's initial, the name, one line of the text and, when more are new, «og 2 til». The
// card is a link to the thread, its name starting with a hidden «Ny melding fra», so it
// says what it is after a reload too. A 44px × closes it, and so does Esc while focus is inside
// it; the page then moves focus to «Denne måneden» (`onClose`). It never takes focus, never
// closes by itself, and has no live region of its own: the hub's gate announcement carries
// its sentence once (`arrivalSentence`). From 1100px the CSS hides it, since the pane shows
// the inbox there.
import Link from "next/link";
import type { KeyboardEvent } from "react";
import { CLOSE_TOAST, moreText, NEW_MESSAGE_FROM } from "@/shared/api/messages";
import type { MessageRow as Row } from "@/shared/api/store";
import { Icon } from "@/shared/ui/Icon/Icon";
import { SenderAvatar, threadHref } from "./MessageRow";
import styles from "./Phone.module.css";

type ToastProps = {
  row: Row;
  /** How many more new messages there are. */
  more: number;
  onClose: () => void;
};

export function Toast({ row, more, onClose }: ToastProps) {
  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key !== "Escape") return;
    event.preventDefault();
    onClose();
  }

  return (
    <div className={styles.toast} onKeyDown={onKeyDown} data-testid="message-toast">
      <Link href={threadHref(row.key)} className={styles.toastLink}>
        <SenderAvatar row={row} size="sm" />
        <span className={styles.toastBody}>
          <span className={styles.toastName}>
            <span className={styles.hidden}>{NEW_MESSAGE_FROM} </span>
            {row.sender_name}
          </span>
          <span className={styles.toastText}>{row.text}</span>
          {more > 0 && <span className={styles.toastMore}>{moreText(more)}</span>}
        </span>
      </Link>
      <button type="button" className={styles.close} aria-label={CLOSE_TOAST} onClick={onClose}>
        <Icon name="x" />
      </button>
    </div>
  );
}
