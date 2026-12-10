"use client";

// /mobil and /mobil/[id], the phone's routes (surfaces 10 and 11, AD-17, AD-18; Story
// 5.1). One GET /api/game on entry fills the game store, as on /hjem and /penger. Under a
// full-screen gate (the start, a setup step or the recap, Story 4.3) the phone isn't
// reachable, so the player is sent to /hjem, like the bank; under the event and result gates and on the hub it shows
// with the tabs. While loading there are no tabs. The routes work the same at every width:
// the thread opens in the centre column, and there is no pane beside them (opening area
// routes in the pane is deferred, as for the bank). The one focus manager gives each
// screen its title and focus on its h1: «Meldinger», the sender's name with the month
// («Mamma, mars», so two threads from one sender differ), or the not-found heading. Its
// key holds the open month, so a newer view that opens another month while the phone is
// on screen counts as a screen change. A 401 resets the client and goes to /logg-inn?utlogget=1. Offline, the offline
// bar shows above the phone; reading needs no network once the view is here. Story 5.4: an
// offer's thread sends `take_option` from its open option, locked offline and while an
// action saves.
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Inbox } from "@/features/phone/Inbox";
import { Thread } from "@/features/phone/Thread";
import { loadGame, onLoggedOut, retryNow, useGame } from "@/shared/api/game";
import { LOGGED_OUT_HREF, MESSAGE_NOT_FOUND_TITLE, MESSAGES_TITLE } from "@/shared/api/messages";
import { unreadMessages } from "@/shared/api/store";
import { FocusManager } from "@/shared/gates/FocusManager";
import { FULL_SCREEN_GATES, gateFor } from "@/shared/gates/gateFor";
import { AppShell, GAME_TABS } from "@/shared/ui/AppShell/AppShell";
import { OfflineBar } from "@/shared/ui/OfflineBar/OfflineBar";
import styles from "./PhoneStatus.module.css";

/** Where the phone sends the player under a full-screen gate. */
export const HJEM_HREF = "/hjem";

type PhoneStatusProps = {
  /** The row key of /mobil/[id]; left out on /mobil. */
  messageKey?: string;
};

export function PhoneStatus({ messageKey }: PhoneStatusProps) {
  const router = useRouter();
  const { envelope, session, pendingAction, offline, chrome } = useGame();
  const [failure, setFailure] = useState<string | null>(null);
  const started = useRef(false);

  useEffect(() => onLoggedOut(() => router.replace(LOGGED_OUT_HREF)), [router]);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    void loadGame().then((result) => {
      if (result.kind === "refused" && result.status !== 401) setFailure(result.error.message);
    });
  }, []);

  const view = envelope?.state ?? null;
  const gate = envelope ? gateFor(envelope, session) : null;
  const away = view !== null && (FULL_SCREEN_GATES.has(gate!) || !view.phone);

  useEffect(() => {
    if (away) router.replace(HJEM_HREF);
  }, [away, router]);

  const bar = offline && <OfflineBar onRetry={pendingAction ? undefined : retryNow} />;

  if (!view || away || !view.phone) {
    return (
      <AppShell>
        <div className={styles.status}>
          {bar}
          {failure ? (
            <>
              <h1>{MESSAGES_TITLE}</h1>
              <p>{failure}</p>
            </>
          ) : offline && !view ? (
            <h1>{MESSAGES_TITLE}</h1>
          ) : (
            <p>Laster …</p>
          )}
        </div>
      </AppShell>
    );
  }

  const phone = view.phone;
  const row =
    messageKey === undefined ? null : (phone.rows.find((r) => r.key === messageKey) ?? null);
  const title =
    messageKey === undefined
      ? MESSAGES_TITLE
      : row
        ? `${row.sender_name}, ${row.month_name}`
        : MESSAGE_NOT_FOUND_TITLE;
  const month = view.calendar?.month ?? 0;
  return (
    <AppShell
      tabs={GAME_TABS}
      current="Mobil"
      badges={{ Mobil: unreadMessages(view, session).length }}
    >
      {bar}
      <FocusManager gateKey={`phone:${month}:${messageKey ?? ""}`} title={title} message={chrome}>
        {messageKey === undefined ? (
          <Inbox phone={phone} session={session} />
        ) : (
          <Thread row={row} view={view} saving={pendingAction !== null} offline={offline} />
        )}
      </FocusManager>
    </AppShell>
  );
}
