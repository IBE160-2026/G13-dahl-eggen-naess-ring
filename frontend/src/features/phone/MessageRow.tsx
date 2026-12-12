// One row of the inbox (surface 10; DESIGN «Message», «Senders»; mockup `.item.msg`). A
// link to the thread at /mobil/[key]: the sender's initial in a round avatar in the
// sender's colour, the name, one line of the text, and the month on the right (its short
// «mar» hidden from screen readers, which hear «mars»). An earlier month's row has the
// player's age that month under the month, «16 år» (issue 348), so March of year 1 and
// March of year 3 differ. A row new this month never shows the age: it is this month, so
// its age is the calendar heading's. A new row not opened in this page (UX-DR40) has the coral dot with an ink ring and bold text;
// the dot is hidden from screen readers, which hear «Ny» after the text instead, so the
// mark never rests on colour. Every word but «Ny» comes from the view (AD-13).
import Link from "next/link";
import { UNREAD_LABEL } from "@/shared/api/messages";
import type { MessageRow as Row } from "@/shared/api/store";
import styles from "./Phone.module.css";

export function threadHref(key: string): string {
  return `/mobil/${encodeURIComponent(key)}`;
}

/** The round avatar with the sender's initial (DESIGN «Senders»). */
export function SenderAvatar({ row, size = "md" }: { row: Row; size?: "sm" | "md" }) {
  return (
    <span
      className={size === "sm" ? `${styles.avatar} ${styles.avatarSmall}` : styles.avatar}
      data-colour={row.sender_colour}
      aria-hidden="true"
    >
      {row.sender_initial}
    </span>
  );
}

type MessageRowProps = {
  row: Row;
  /** New this month and not opened in this page. */
  unread: boolean;
};

export function MessageRow({ row, unread }: MessageRowProps) {
  return (
    <li>
      <Link
        href={threadHref(row.key)}
        className={styles.row}
        data-unread={unread ? "true" : undefined}
        data-testid="message-row"
      >
        <SenderAvatar row={row} />
        <span className={styles.rowBody}>
          <span className={styles.rowName}>{row.sender_name}</span>
          <span className={styles.rowText}>{row.text}</span>
        </span>
        <span className={styles.rowSide}>
          <span className={styles.rowMonth} aria-hidden="true">
            {row.month_label}
          </span>
          <span className={styles.hidden}>{row.month_name}</span>
          {!row.new && (
            <span className={styles.rowAge} data-testid="message-age">
              {row.age_label}
            </span>
          )}
          {unread && (
            <>
              <span className={styles.dot} data-testid="unread-dot" aria-hidden="true" />
              <span className={styles.hidden}>{UNREAD_LABEL}</span>
            </>
          )}
        </span>
      </Link>
    </li>
  );
}
