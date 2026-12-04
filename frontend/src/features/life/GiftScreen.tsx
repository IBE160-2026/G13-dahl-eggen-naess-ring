"use client";

// Surface 07, «Pengegave» (FR-11, UX-DR37; mockup V.gave). The setup gate's gift step:
// the timeline (inert, no links), the mirror with the nickname in the picked look (Story
// 2.4), the drawn amount and the options the engine found eligible, each with its
// engine-formatted kroner. Every option is shown unlocked; a tap sends the choice once.
// While it saves, the chosen option reads «Lagrer …» and keeps focus, and every option is
// aria-disabled. A refusal or a network failure shows its chrome line under the options.
// «Meny» stays a live link over the gate, also while saving (AD-17, UX-DR21), as on
// surface 05.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { PlayerView } from "@/shared/api/client";
import { sendAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF } from "@/shared/api/messages";
import { EventOption, EventOptions } from "@/shared/ui/EventOption/EventOption";
import { Icon } from "@/shared/ui/Icon/Icon";
import { Scene } from "@/shared/ui/Scene/Scene";
import { Timeline } from "@/shared/ui/Timeline/Timeline";
import styles from "./GiftScreen.module.css";

export const GIFT_TITLE = "Pengegave";

type GiftPart = NonNullable<PlayerView["gift"]>;

type GiftScreenProps = {
  view: PlayerView;
  gift: GiftPart;
  pending: boolean;
  chrome: string | null;
};

export function GiftScreen({ view, gift, pending, chrome }: GiftScreenProps) {
  const router = useRouter();
  const [chosen, setChosen] = useState<number | null>(null);

  async function choose(option: number) {
    if (pending) return;
    setChosen(option);
    const outcome = await sendAction({ type: "gift_choice", option }, view);
    if (outcome === "logged-out") router.replace(LOGGED_OUT_HREF);
  }

  return (
    <div className={styles.screen}>
      <header className={styles.top}>
        <span className={styles.wordmark}>
          <Icon name="logo" size="lg" />
          LifeMode
        </span>
        <Link href="/meny" className={styles.menu}>
          Meny
        </Link>
      </header>
      {view.calendar && <Timeline calendar={view.calendar} inert />}
      <Scene art="selfie" alt={gift.scene.alt} marker={gift.scene.marker} look={view.life?.look} />
      <h1 tabIndex={-1} className={styles.heading}>
        {gift.heading}
      </h1>
      <p className={styles.question}>{gift.question}</p>
      <EventOptions>
        {gift.options.map((option) => (
          <EventOption
            key={option.option}
            text={option.text}
            amountText={option.amount_text}
            saving={pending && chosen === option.option}
            locked={pending}
            onChoose={() => void choose(option.option)}
          />
        ))}
      </EventOptions>
      {chrome && <p className={styles.chrome}>{chrome}</p>}
    </div>
  );
}
