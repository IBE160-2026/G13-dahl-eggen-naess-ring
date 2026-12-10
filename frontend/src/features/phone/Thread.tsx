"use client";

// Surface 11, one message (FR-54; DESIGN «Phone, bank and job»; mockup `thread()`; Story
// 5.1). Read-only: a round back link to the inbox, the sender as the h1 with the avatar,
// the month it arrived and the text as a bubble. The player can't answer (FR-54);
// invitations and offers bring their buttons with their stories. Showing the thread opens
// the row in this page only (`openMessage`): its dot and bold text go, and the counts drop
// by one. Nothing is sent to the server, so a reload shows the mark again.
//
// A key the view doesn't hold (`/mobil/ukjent`, or a message from another life) shows
// the not-found text with a link back to the inbox, and sends no request.
//
// Story 6.3: an offer row names its option (`row.option`); the route passes what answers
// it under the bubble (`answer`, the job view's offer with «Ta jobben», or «Tilbudet er
// ikke åpent nå.»), since the phone slice never imports another slice (AD-21).
import Link from "next/link";
import { useEffect, type ReactNode } from "react";
import {
  BACK_TO_MESSAGES,
  MESSAGE_NOT_FOUND,
  MESSAGE_NOT_FOUND_TITLE,
  TO_MESSAGES,
} from "@/shared/api/messages";
import { openMessage, type MessageRow as Row } from "@/shared/api/store";
import { Icon } from "@/shared/ui/Icon/Icon";
import { SenderAvatar } from "./MessageRow";
import styles from "./Phone.module.css";

export const INBOX_HREF = "/mobil";

/** «I mars»: the month the message arrived, from the view's month name. */
export function arrivedText(row: Row): string {
  return `I ${row.month_name}`;
}

type ThreadProps = {
  row: Row | null;
  /** What answers an offer, under the bubble (Story 6.3). */
  answer?: ReactNode;
};

export function Thread({ row, answer }: ThreadProps) {
  const key = row?.key ?? null;
  useEffect(() => {
    if (key !== null) openMessage(key);
  }, [key]);

  if (!row) {
    return (
      <div className={styles.thread}>
        <h1 tabIndex={-1} className={styles.title}>
          {MESSAGE_NOT_FOUND_TITLE}
        </h1>
        <p>{MESSAGE_NOT_FOUND}</p>
        <p>
          <Link href={INBOX_HREF} className={styles.textLink}>
            {TO_MESSAGES}
          </Link>
        </p>
      </div>
    );
  }

  return (
    <div className={styles.thread}>
      <div className={styles.threadHead}>
        <Link href={INBOX_HREF} className={styles.back} aria-label={BACK_TO_MESSAGES}>
          <Icon name="back" />
        </Link>
        <SenderAvatar row={row} />
        <h1 tabIndex={-1} className={styles.title}>
          {row.sender_name}
        </h1>
      </div>
      <p className={styles.day}>{arrivedText(row)}</p>
      <p className={styles.bubble}>{row.text}</p>
      {answer && <div className={styles.answer}>{answer}</div>}
    </div>
  );
}
