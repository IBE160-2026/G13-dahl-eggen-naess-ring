"use client";

// /penger, the bank's route (surface 17, AD-17, AD-18; Story 3.1). One GET /api/game on
// entry fills the game store, as on /hjem. Under a full-screen gate (the start or a setup
// step) the bank isn't reachable, so the player is sent to /hjem; under the result and
// event gates and on the hub it shows with the tabs, because an event option is paid from
// the current account and the player may move savings there first. While loading there
// are no tabs. The one focus manager gives the screen its title and focus on «Banken»; a
// chrome line (a refusal that isn't an amount refusal) is read after it. A 401 resets the
// client and goes to /logg-inn?utlogget=1. Offline, the offline bar shows above the bank.
// A load the server keeps answering with `internal_error` shows the h1 and the transport
// line with «Prøv igjen» in place of «Laster …» (herding 6), as /hjem does.
// Story 5.1: the Mobil tab carries its count, and from 1100px the right pane shows the
// inbox.
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Inbox } from "@/features/phone/Inbox";
import { loadGame, onLoggedOut, retryNow, useGame } from "@/shared/api/game";
import { LOGGED_OUT_HREF } from "@/shared/api/messages";
import { tabDots, unreadMessages } from "@/shared/api/store";
import { FocusManager } from "@/shared/gates/FocusManager";
import { FULL_SCREEN_GATES, gateFor } from "@/shared/gates/gateFor";
import { AppShell, GAME_TABS } from "@/shared/ui/AppShell/AppShell";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { OfflineBar } from "@/shared/ui/OfflineBar/OfflineBar";
import { Bank, BANK_TITLE } from "./Bank";
import styles from "./Bank.module.css";

/** Where the bank sends the player under a full-screen gate. */
export const HJEM_HREF = "/hjem";

export function BankStatus() {
  const router = useRouter();
  const { envelope, session, pendingAction, offline, chrome, refusal } = useGame();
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
  const away = view !== null && (FULL_SCREEN_GATES.has(gate!) || !view.bank || !view.calendar);

  useEffect(() => {
    if (away) router.replace(HJEM_HREF);
  }, [away, router]);

  const bar = offline && <OfflineBar onRetry={pendingAction ? undefined : retryNow} />;

  if (!view || away || !view.bank || !view.calendar) {
    return (
      <AppShell>
        <div className={styles.status}>
          {bar}
          {failure ? (
            <>
              <h1>{BANK_TITLE}</h1>
              <p>{failure}</p>
            </>
          ) : offline && !view ? (
            <h1>{BANK_TITLE}</h1>
          ) : chrome && !view ? (
            <>
              <h1>{BANK_TITLE}</h1>
              <ChromeLine onRetry={retryNow}>{chrome}</ChromeLine>
            </>
          ) : (
            <p>Laster …</p>
          )}
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell
      tabs={GAME_TABS}
      current="Penger"
      pane={view.phone ? <Inbox phone={view.phone} session={session} inPane /> : null}
      badges={{ Mobil: unreadMessages(view, session).length }}
      dots={tabDots(view)}
    >
      {bar}
      <FocusManager gateKey="bank" title={BANK_TITLE} message={chrome}>
        <Bank
          view={view}
          bank={view.bank}
          monthName={view.calendar.month_name}
          pendingAction={pendingAction}
          offline={offline}
          chrome={chrome}
          refusal={refusal}
          session={session}
        />
      </FocusManager>
    </AppShell>
  );
}
