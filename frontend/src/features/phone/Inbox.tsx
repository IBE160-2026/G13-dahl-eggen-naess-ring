// Surface 10, «Meldinger» (FR-54, UX-DR17, UX-DR40; DESIGN «Message», «Phone, bank and
// job»; mockup `inbox()`; Story 5.1). The read-only inbox: the engine's «Nye i <måned>»
// over this month's rows and «Tidligere» over the earlier months', each group left out
// when it has no rows, or «Ingen meldinger ennå.» with none at all. A row opens the
// thread at /mobil/[key]. The unread marks are the page session's: a new row the player
// hasn't opened here has the dot and bold text.
//
// Two looks of the one inbox: on /mobil it is a screen (an h1 and the rows on a white
// card), and from 1100px on Hjem and Penger it sits in the right pane inside the device
// frame (a notch, a sticky app bar and flat rows, so it reads like a real phone app),
// where its title is an h2 under the page's h1. The screen has the bank's round back link
// to Hjem below 768px, where it is a full screen; from 768px the rail takes over. The pane is hidden below 1100px by the
// shell, so the inbox is never in the page twice for a screen reader.
import Link from "next/link";
import { BACK_TO_HOME, MESSAGES_TITLE, NO_MESSAGES } from "@/shared/api/messages";
import type { PlayerView } from "@/shared/api/client";
import type { MessageRow as Row, PageSession } from "@/shared/api/store";
import { Icon } from "@/shared/ui/Icon/Icon";
import { MessageRow } from "./MessageRow";
import styles from "./Phone.module.css";

export type PhonePart = NonNullable<PlayerView["phone"]>;

type InboxProps = {
  phone: PhonePart;
  session: PageSession | null;
  /** In the right pane's device frame, under the page's own h1. */
  inPane?: boolean;
};

function isUnread(row: Row, session: PageSession | null): boolean {
  return row.new && !(session?.openedMessages ?? []).includes(row.key);
}

export function Inbox({ phone, session, inPane = false }: InboxProps) {
  const fresh = phone.rows.filter((row) => row.new);
  const earlier = phone.rows.filter((row) => !row.new);
  const Title = inPane ? "h2" : "h1";
  const Group = inPane ? "h3" : "h2";
  const id = inPane ? "phone-pane" : "phone";
  const groups = [
    { key: "new", heading: phone.new_heading, rows: fresh },
    { key: "earlier", heading: phone.earlier_heading, rows: earlier },
  ].filter((group) => group.rows.length > 0);

  const body = (
    <>
      {groups.length === 0 && <p className={styles.empty}>{NO_MESSAGES}</p>}
      {groups.map((group) => (
        <section
          key={group.key}
          className={styles.group}
          aria-labelledby={`${id}-${group.key}`}
          data-testid={`inbox-${group.key}`}
        >
          <Group id={`${id}-${group.key}`} className={styles.groupHeading}>
            {group.heading}
          </Group>
          <ul className={styles.list} role="list">
            {group.rows.map((row) => (
              <MessageRow key={row.key} row={row} unread={isUnread(row, session)} />
            ))}
          </ul>
        </section>
      ))}
    </>
  );

  if (inPane) {
    return (
      <div className={styles.device} data-testid="phone-pane">
        <div className={styles.screen}>
          <div className={styles.notch} aria-hidden="true" />
          <div className={styles.appBar}>
            <Title className={styles.appTitle}>{MESSAGES_TITLE}</Title>
          </div>
          <div className={styles.appBody}>{body}</div>
        </div>
      </div>
    );
  }
  return (
    <div className={styles.inbox}>
      <div className={styles.threadHead}>
        <Link
          href="/hjem"
          className={`${styles.back} ${styles.backHome}`}
          aria-label={BACK_TO_HOME}
        >
          <Icon name="back" />
        </Link>
        <Title tabIndex={-1} className={styles.title}>
          {MESSAGES_TITLE}
        </Title>
      </div>
      {body}
    </div>
  );
}
