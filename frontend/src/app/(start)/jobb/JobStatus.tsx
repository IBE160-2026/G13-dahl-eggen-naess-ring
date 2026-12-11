"use client";

// /jobb, the job view's route (surface 16, AD-17, AD-18; Story 6.3), as the bank's
// (`BankStatus`). One GET /api/game on entry fills the game store. Under a full-screen gate
// (the start, a setup step or the recap) the job view isn't reachable, so the player is
// sent to /hjem; under the event and result gates and on the hub it shows with the tabs.
// While loading there are no tabs. The one focus manager gives the screen its title and
// focus on «Jobb»; a chrome line is read after it. A 401 resets the client and goes to
// /logg-inn?utlogget=1. Offline, the offline bar shows above the job view. A load the
// server keeps answering with `internal_error` shows the h1 and the transport line with
// «Prøv igjen» in place of «Laster …». The Mobil tab carries its count, and from 1100px the
// right pane shows the inbox.
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Inbox } from "@/features/phone/Inbox";
import { loadGame, onLoggedOut, retryNow, useGame } from "@/shared/api/game";
import { JOB_TITLE, LOGGED_OUT_HREF } from "@/shared/api/messages";
import { tabDots, unreadMessages } from "@/shared/api/store";
import { FocusManager } from "@/shared/gates/FocusManager";
import { FULL_SCREEN_GATES, gateFor } from "@/shared/gates/gateFor";
import { AppShell, GAME_TABS } from "@/shared/ui/AppShell/AppShell";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { OfflineBar } from "@/shared/ui/OfflineBar/OfflineBar";
import { Job } from "./Job";
import styles from "./Job.module.css";

/** Where the job view sends the player under a full-screen gate. */
export const HJEM_HREF = "/hjem";

export function JobStatus() {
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
  const away = view !== null && (FULL_SCREEN_GATES.has(gate!) || !view.job);

  useEffect(() => {
    if (away) router.replace(HJEM_HREF);
  }, [away, router]);

  const bar = offline && <OfflineBar onRetry={pendingAction ? undefined : retryNow} />;

  if (!view || away || !view.job) {
    return (
      <AppShell>
        <div className={styles.status}>
          {bar}
          {failure ? (
            <>
              <h1>{JOB_TITLE}</h1>
              <p>{failure}</p>
            </>
          ) : offline && !view ? (
            <h1>{JOB_TITLE}</h1>
          ) : chrome && !view ? (
            <>
              <h1>{JOB_TITLE}</h1>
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
      current="Jobb"
      pane={view.phone ? <Inbox phone={view.phone} session={session} inPane /> : null}
      badges={{ Mobil: unreadMessages(view, session).length }}
      dots={tabDots(view)}
    >
      {bar}
      <FocusManager gateKey="job" title={JOB_TITLE} message={chrome}>
        <Job
          view={view}
          job={view.job}
          pendingAction={pendingAction}
          offline={offline}
          chrome={chrome}
          session={session}
        />
      </FocusManager>
    </AppShell>
  );
}
