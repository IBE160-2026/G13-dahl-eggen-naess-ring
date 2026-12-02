"use client";

// The game root on /hjem (AD-17, AD-18). One GET /api/game on entry fills the game store;
// gateFor picks the screen from the latest envelope, and the one focus manager handles
// focus, the title and the announcement when the gate changes. The start and setup gates
// are full-screen; the hub keeps Epic 1's body until Story 2.6. A 401 resets the client
// and goes to /logg-inn?utlogget=1. Another refusal shows the server's own message; only a
// transport failure asks the player to check the network.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { LifeGoalScreen, LIFE_GOAL_TITLE } from "@/features/life/LifeGoalScreen";
import { SetupPlaceholder, SETUP_TITLE } from "@/features/life/SetupPlaceholder";
import { getGame } from "@/shared/api/client";
import { useGame } from "@/shared/api/game";
import { LOGGED_OUT_HREF, TRANSPORT_MESSAGE } from "@/shared/api/messages";
import { reset } from "@/shared/api/reset";
import { FocusManager } from "@/shared/gates/FocusManager";
import { gateFor, type Gate } from "@/shared/gates/gateFor";
import styles from "./HjemStatus.module.css";

const TITLES: Record<Gate, string> = {
  start: LIFE_GOAL_TITLE,
  setup: SETUP_TITLE,
  hub: "Hjem",
};

export function HjemStatus() {
  const router = useRouter();
  const { envelope, pending, chrome } = useGame();
  const [failure, setFailure] = useState<string | null>(null);
  const started = useRef(false);

  useEffect(() => {
    // Once per page, also under React's development double effects.
    if (started.current) return;
    started.current = true;
    void getGame().then((result) => {
      if (result.kind === "refused" && result.status === 401) {
        reset();
        router.replace(LOGGED_OUT_HREF);
      } else if (result.kind === "refused") setFailure(result.error.message);
      else if (result.kind === "transport") setFailure(TRANSPORT_MESSAGE);
    });
  }, [router]);

  if (!envelope) {
    if (failure) {
      return (
        <div className={styles.view}>
          <h1>Hjem</h1>
          <p>{failure}</p>
        </div>
      );
    }
    return <p className={styles.view}>Laster …</p>;
  }

  const view = envelope.state;
  let gate = gateFor(envelope);
  // A start gate needs the start texts; the server always sends them with it.
  if (gate === "start" && !view.start) gate = "hub";

  return (
    <FocusManager gateKey={gate} title={TITLES[gate]} message={chrome}>
      {gate === "start" && view.start ? (
        <LifeGoalScreen view={view} start={view.start} pending={pending} chrome={chrome} />
      ) : gate === "setup" ? (
        <SetupPlaceholder view={view} chrome={chrome} />
      ) : (
        <div className={styles.view}>
          <h1 tabIndex={-1}>Hjem</h1>
          <p>Du er logget inn.</p>
          <p>
            <Link href="/meny">Meny</Link>
          </p>
        </div>
      )}
    </FocusManager>
  );
}
