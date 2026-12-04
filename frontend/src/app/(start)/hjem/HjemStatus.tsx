"use client";

// The game root on /hjem (AD-17, AD-18). One GET /api/game on entry fills the game store;
// gateFor picks the screen from the latest envelope, and the one focus manager handles
// focus, the title and the announcement when the gate changes. The setup gate shows the
// step `pending` names, the avatar (06) or the gift (07), and each step counts as its own
// gate for focus and the title. The start, setup and result
// gates are full-screen; the hub keeps Epic 1's body until Story 2.6. «Fortsett» on a
// result closes it in the store, which leads to the gate behind it. A 401 resets the client
// and goes to /logg-inn?utlogget=1. Another refusal shows the server's own message; only a
// transport failure asks the player to check the network. A refusal that lands on the hub
// (a choice already made in another tab) shows its line there.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { AvatarScreen, AVATAR_TITLE } from "@/features/life/AvatarScreen";
import { GiftScreen, GIFT_TITLE } from "@/features/life/GiftScreen";
import { LifeGoalScreen, LIFE_GOAL_TITLE } from "@/features/life/LifeGoalScreen";
import { getGame } from "@/shared/api/client";
import { useGame } from "@/shared/api/game";
import { LOGGED_OUT_HREF, TRANSPORT_MESSAGE } from "@/shared/api/messages";
import { reset } from "@/shared/api/reset";
import { closeResult } from "@/shared/api/store";
import { FocusManager } from "@/shared/gates/FocusManager";
import { gateFor, shownResultOf, type Gate } from "@/shared/gates/gateFor";
import { ResultView } from "@/shared/ui/ResultView/ResultView";
import styles from "./HjemStatus.module.css";

// The result gate's title is its heading, and the setup gate's its step's, set below.
const TITLES: Record<Exclude<Gate, "result" | "setup">, string> = {
  start: LIFE_GOAL_TITLE,
  hub: "Hjem",
};

export function HjemStatus() {
  const router = useRouter();
  const { envelope, session, pending, chrome } = useGame();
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
  let gate = gateFor(envelope, session);
  // A start gate needs the start texts and a setup step its part (the avatar or the gift);
  // the server always sends them with it.
  const avatar = view.pending === "setup_avatar" ? view.avatar : null;
  const gift = view.pending === "setup_gift" ? view.gift : null;
  if (gate === "start" && !view.start) gate = "hub";
  if (gate === "setup" && !avatar && !gift) gate = "hub";
  const result = gate === "result" ? shownResultOf(envelope, session) : null;
  const title = result
    ? result.heading
    : gate === "setup"
      ? avatar
        ? AVATAR_TITLE
        : GIFT_TITLE
      : TITLES[gate === "result" ? "hub" : gate];
  const gateKey = result
    ? `result:${result.id}`
    : gate === "setup"
      ? `setup:${view.pending}`
      : gate;

  return (
    <FocusManager gateKey={gateKey} title={title} message={chrome}>
      {gate === "start" && view.start ? (
        <LifeGoalScreen view={view} start={view.start} pending={pending} chrome={chrome} />
      ) : gate === "setup" && avatar ? (
        <AvatarScreen view={view} avatar={avatar} pending={pending} chrome={chrome} />
      ) : gate === "setup" && gift ? (
        <GiftScreen view={view} gift={gift} pending={pending} chrome={chrome} />
      ) : result ? (
        <ResultView
          result={result}
          calendar={view.calendar}
          look={view.life?.look}
          onContinue={closeResult}
        />
      ) : (
        <div className={styles.view}>
          <h1 tabIndex={-1}>Hjem</h1>
          <p>Du er logget inn.</p>
          {chrome && <p>{chrome}</p>}
          <p>
            <Link href="/meny">Meny</Link>
          </p>
        </div>
      )}
    </FocusManager>
  );
}
