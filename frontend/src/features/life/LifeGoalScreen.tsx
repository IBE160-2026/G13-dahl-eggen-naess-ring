"use client";

// Surface 05, «Livsmål» (FR-9, UX-DR37; mockup V.start). A full-screen gate: the three
// goals as option radio cards with the engine's texts and targets, and one confirm. The
// confirm is locked until a goal is picked; while the start is saving, it reads «Lagrer …»
// and keeps focus, and every game control is aria-disabled; «Meny» stays live (UX-DR21).
// Only this screen sends the start (AD-17). The look is its own step after it (surface 06,
// Story 2.4), so the confirm names what comes next.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { PlayerView } from "@/shared/api/client";
import { sendAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF, SAVING_MESSAGE } from "@/shared/api/messages";
import { Button } from "@/shared/ui/Button/Button";
import { Icon } from "@/shared/ui/Icon/Icon";
import { LockedButton } from "@/shared/ui/LockedButton/LockedButton";
import { OptionRadio, OptionRadioGroup } from "@/shared/ui/OptionRadio/OptionRadio";
import styles from "./LifeGoalScreen.module.css";

export const LIFE_GOAL_TITLE = "Livsmål";
export const CONFIRM_LABEL = "Velg utseende";
export const PICK_FIRST = "Velg et livsmål først.";

type StartPart = NonNullable<PlayerView["start"]>;
type GoalId = StartPart["goals"][number]["id"];

type LifeGoalScreenProps = {
  view: PlayerView;
  start: StartPart;
  pending: boolean;
  chrome: string | null;
};

export function LifeGoalScreen({ view, start, pending, chrome }: LifeGoalScreenProps) {
  const router = useRouter();
  const [goal, setGoal] = useState<GoalId | null>(null);

  async function confirm() {
    if (pending || goal === null) return;
    const outcome = await sendAction(
      { type: "start", life_goal: goal, library_version: start.library_version },
      view,
    );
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
      <h1 tabIndex={-1}>{start.heading}</h1>
      <p className={styles.question}>{start.question}</p>
      <OptionRadioGroup legend={LIFE_GOAL_TITLE} hideLegend>
        {start.goals.map((option) => (
          <OptionRadio
            key={option.id}
            name="life_goal"
            value={option.id}
            checked={goal === option.id}
            title={option.name}
            amount={option.target_text}
            meaning={option.meaning}
            locked={pending}
            onSelect={(value) => setGoal(value as GoalId)}
          />
        ))}
      </OptionRadioGroup>
      <div className={styles.actions}>
        {chrome && <p className={styles.chrome}>{chrome}</p>}
        {goal === null ? (
          <LockedButton reason={PICK_FIRST} variant="primary" block>
            {CONFIRM_LABEL}
          </LockedButton>
        ) : (
          <Button
            variant="primary"
            block
            aria-disabled={pending ? "true" : undefined}
            className={pending ? styles.saving : undefined}
            onClick={confirm}
          >
            {pending ? (
              SAVING_MESSAGE
            ) : (
              <>
                {CONFIRM_LABEL}
                <Icon name="arrow" />
              </>
            )}
          </Button>
        )}
      </div>
    </div>
  );
}
