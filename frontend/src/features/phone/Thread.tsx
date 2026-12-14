"use client";

// Surface 11, one message (FR-54; DESIGN «Phone, bank and job»; mockup `thread()`; Story
// 5.1). Read-only: a round back link to the inbox, the sender as the h1 with the avatar,
// the month it arrived and the text as a bubble. The player can't answer (FR-54);
// invitations and offers bring their buttons with their stories. Showing the thread opens
// the row in this page only (`openMessage`): its dot and bold text go, and the counts drop
// by one. Nothing is sent to the server, so a reload shows the mark again.
//
// Story 5.4: an offer's thread shows its open option under the bubble (`OptionCard`, the
// same view as the bank's row) with the tip and the engine's button; «Kjøp» sends
// `take_option`, and after it the card shows the status «Kjøpt.» and takes focus. An
// expired offer shows its status line instead of a button. #382: a paid option's button
// opens its confirm sheet first, and only the sheet's button sends. #549: the card gets no
// `savingId`, since a tap that sends with no sheet says «Lagrer …» on its own button; in the
// setup or a finished life «Kjøp» is locked with the engine's reason.
//
// A key the view doesn't hold (`/mobil/ukjent`, or a message from another life) shows
// the not-found text with a link back to the inbox, and sends no request.
//
// Story 6.3: a job's offer is taken with `take_job`, not `take_option`, so for a job the
// route passes what answers it under the bubble (`answer`, the job view's offer with «Ta
// jobben», or a line saying why not) in place of the option card, since the phone slice
// never imports another slice (AD-21).
import Link from "next/link";
import { useEffect, useRef, type ReactNode } from "react";
import type { PlayerView } from "@/shared/api/client";
import {
  BACK_TO_MESSAGES,
  MESSAGE_NOT_FOUND,
  MESSAGE_NOT_FOUND_TITLE,
  TO_MESSAGES,
} from "@/shared/api/messages";
import { openMessage, type MessageRow as Row } from "@/shared/api/store";
import { Icon } from "@/shared/ui/Icon/Icon";
import { SenderAvatar } from "./MessageRow";
import { OptionCard } from "./OptionCard";
import styles from "./Phone.module.css";

export const INBOX_HREF = "/mobil";

/** «I mars · 16 år»: the month the message arrived and the player's age then (issue 348),
 *  from the view's month name and age label. */
export function arrivedText(row: Row): string {
  return `I ${row.month_name} · ${row.age_label}`;
}

type ThreadProps = {
  row: Row | null;
  /** The view the option's action is sent from (Story 5.4). */
  view: PlayerView;
  saving: boolean;
  offline: boolean;
  /** The pending action has gone past its first try: a purchase's confirm sheet (#382)
   *  shows «Prøv igjen». */
  stillTrying?: boolean;
  /** What answers a job's offer or an invitation, in place of the option card (Stories 6.3
   *  and 6.2). */
  answer?: ReactNode;
};

export function Thread({ row, view, saving, offline, stillTrying, answer }: ThreadProps) {
  const key = row?.key ?? null;
  const optionRef = useRef<HTMLDivElement>(null);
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
      {answer ? (
        <div className={styles.answer}>{answer}</div>
      ) : (
        row.option && (
          <div ref={optionRef} tabIndex={-1} className={styles.option}>
            <OptionCard
              view={view}
              option={row.option}
              variant="card"
              saving={saving}
              offline={offline}
              stillTrying={stillTrying}
              onTaken={() => optionRef.current?.focus()}
            />
          </div>
        )
      )}
    </div>
  );
}
