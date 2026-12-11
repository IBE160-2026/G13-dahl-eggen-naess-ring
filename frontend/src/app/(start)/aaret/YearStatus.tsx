"use client";

// /aaret, Året's route (surface 19, AD-17, AD-18; Story 4.2), on the bank's pattern
// (`/penger`). One GET /api/game on entry fills the game store, as on /hjem. Under a
// full-screen gate (the start or a setup step) Året isn't reachable, so the player is sent
// to /hjem; under the result, event and year-end gates and on the hub it shows, counted as
// Hjem in the tabs (EXPERIENCE «Navigation»). While loading there are no tabs. The one focus
// manager gives the screen its title, «Året», and focus on the h1; a chrome line is read
// after it. A 401 resets the client and goes to /logg-inn?utlogget=1. Offline, the offline
// bar shows above the page; Året sends nothing, so it stays usable.
// A load the server keeps answering with `internal_error` shows the h1 and the transport
// line with «Prøv igjen» in place of «Laster …» (herding 6), as /hjem does.
// bar shows above the page; Året sends nothing, so it stays usable. The Mobil tab carries
// its count of new messages here too (Story 5.1).
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { YearScreen, YEAR_TITLE } from "@/features/year/YearScreen";
import { loadGame, onLoggedOut, retryNow, useGame } from "@/shared/api/game";
import { LOGGED_OUT_HREF } from "@/shared/api/messages";
import { tabDots, unreadMessages } from "@/shared/api/store";
import { FocusManager } from "@/shared/gates/FocusManager";
import { FULL_SCREEN_GATES, gateFor } from "@/shared/gates/gateFor";
import { AppShell, GAME_TABS } from "@/shared/ui/AppShell/AppShell";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { OfflineBar } from "@/shared/ui/OfflineBar/OfflineBar";
import styles from "./YearStatus.module.css";

/** Where Året sends the player under a full-screen gate. */
export const HJEM_HREF = "/hjem";

export function YearStatus() {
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
  const away = view !== null && (FULL_SCREEN_GATES.has(gate!) || !view.year || !view.calendar);

  useEffect(() => {
    if (away) router.replace(HJEM_HREF);
  }, [away, router]);

  const bar = offline && <OfflineBar onRetry={pendingAction ? undefined : retryNow} />;

  if (!view || away || !view.year || !view.calendar) {
    return (
      <AppShell>
        <div className={styles.status}>
          {bar}
          {failure ? (
            <>
              <h1>{YEAR_TITLE}</h1>
              <p>{failure}</p>
            </>
          ) : offline && !view ? (
            <h1>{YEAR_TITLE}</h1>
          ) : chrome && !view ? (
            <>
              <h1>{YEAR_TITLE}</h1>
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
      current="Hjem"
      badges={{ Mobil: unreadMessages(view, session).length }}
      dots={tabDots(view)}
    >
      {bar}
      <FocusManager gateKey="year" title={YEAR_TITLE} message={chrome}>
        <YearScreen year={view.year} calendar={view.calendar} />
      </FocusManager>
    </AppShell>
  );
}
