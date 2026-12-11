"use client";

// /plan, the month plan's route (surface 15, AD-17, AD-18; Story 6.1), as the job view's
// (`JobStatus`). One GET /api/game on entry fills the game store. Under a full-screen gate
// (the start, a setup step or the recap) the plan isn't reachable, so the player is sent to
// /hjem; under the event and result gates and on the hub it shows with the tabs. While
// loading there are no tabs. The one focus manager gives the screen its title and focus on
// the h1; a chrome line is read after it. A 401 resets the client and goes to
// /logg-inn?utlogget=1. Offline, the offline bar shows above the plan. A load the server
// keeps answering with `internal_error` shows the h1 and the transport line with «Prøv
// igjen» in place of «Laster …». The Mobil tab carries its count, the Plan tab its dot, and
// from 1100px the right pane shows the inbox.
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Inbox } from "@/features/phone/Inbox";
import { loadGame, onLoggedOut, retryNow, useGame } from "@/shared/api/game";
import { LOGGED_OUT_HREF, PLAN_TITLE } from "@/shared/api/messages";
import { tabDots, unreadMessages } from "@/shared/api/store";
import { FocusManager } from "@/shared/gates/FocusManager";
import { FULL_SCREEN_GATES, gateFor } from "@/shared/gates/gateFor";
import { AppShell, GAME_TABS } from "@/shared/ui/AppShell/AppShell";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { OfflineBar } from "@/shared/ui/OfflineBar/OfflineBar";
import { Plan } from "./Plan";
import styles from "./Plan.module.css";

/** Where the plan sends the player under a full-screen gate. */
export const HJEM_HREF = "/hjem";

export function PlanStatus() {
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
  const away = view !== null && (FULL_SCREEN_GATES.has(gate!) || !view.plan);

  useEffect(() => {
    if (away) router.replace(HJEM_HREF);
  }, [away, router]);

  const bar = offline && <OfflineBar onRetry={pendingAction ? undefined : retryNow} />;

  if (!view || away || !view.plan) {
    return (
      <AppShell>
        <div className={styles.status}>
          {bar}
          {failure ? (
            <>
              <h1>{PLAN_TITLE}</h1>
              <p>{failure}</p>
            </>
          ) : offline && !view ? (
            <h1>{PLAN_TITLE}</h1>
          ) : chrome && !view ? (
            <>
              <h1>{PLAN_TITLE}</h1>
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
      current="Plan"
      pane={view.phone ? <Inbox phone={view.phone} session={session} inPane /> : null}
      badges={{ Mobil: unreadMessages(view, session).length }}
      dots={tabDots(view)}
    >
      {bar}
      <FocusManager gateKey="plan" title={PLAN_TITLE} message={chrome}>
        <Plan
          view={view}
          plan={view.plan}
          pendingAction={pendingAction}
          offline={offline}
          chrome={chrome}
          session={session}
        />
      </FocusManager>
    </AppShell>
  );
}
