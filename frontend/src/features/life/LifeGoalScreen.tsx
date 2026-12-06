"use client";

// Surface 05, «Livsmål» (FR-9, UX-DR37; mockup V.start). A full-screen gate: the three
// goals as option radio cards with the engine's texts and targets, and one confirm. The
// confirm is locked until a goal is picked; while the start is saving, it reads «Lagrer …»
// and keeps focus, and every game control is aria-disabled; «Meny» stays live (UX-DR21).
// Only this screen sends the start (AD-17). The look is its own step after it (surface 06,
// Story 2.4), so the confirm names what comes next. The goal being saved comes from the
// store's pending action, so a screen that remounts mid-save shows it checked and the
// confirm reading «Lagrer …» (Story 2.8); after `saving_notice_s` it reads «Prøver
// fortsatt …» and «Prøv igjen» shows in the chrome line. Offline, the goals and the confirm
// are locked and described by the offline bar.
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { PlayerView } from "@/shared/api/client";
import { retryNow, sendAction, type PendingAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF, SAVING_MESSAGE, STILL_TRYING_MESSAGE } from "@/shared/api/messages";
import { Button } from "@/shared/ui/Button/Button";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { GateTop } from "@/shared/ui/GateTop/GateTop";
import { Icon } from "@/shared/ui/Icon/Icon";
import { LockedButton } from "@/shared/ui/LockedButton/LockedButton";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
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
  pendingAction: PendingAction | null;
  offline: boolean;
  chrome: string | null;
};

export function LifeGoalScreen({
  view,
  start,
  pendingAction,
  offline,
  chrome,
}: LifeGoalScreenProps) {
  const router = useRouter();
  const [picked, setGoal] = useState<GoalId | null>(null);
  const action = pendingAction?.action;
  const saving = pendingAction !== null;
  const stillTrying = pendingAction?.stillTrying ?? false;
  const locked = saving || offline;
  const goal = action?.type === "start" ? action.life_goal : picked;
  const describedBy = offline ? OFFLINE_BAR_ID : undefined;

  async function confirm() {
    if (locked || goal === null) return;
    const outcome = await sendAction(
      { type: "start", life_goal: goal, library_version: start.library_version },
      view,
    );
    if (outcome === "logged-out") router.replace(LOGGED_OUT_HREF);
  }

  return (
    <div className={styles.screen}>
      <GateTop />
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
            locked={locked}
            describedBy={describedBy}
            onSelect={(value) => setGoal(value as GoalId)}
          />
        ))}
      </OptionRadioGroup>
      <div className={styles.actions}>
        {(chrome || stillTrying) && (
          <ChromeLine onRetry={stillTrying ? retryNow : undefined}>{chrome}</ChromeLine>
        )}
        {goal === null ? (
          <LockedButton reason={PICK_FIRST} variant="primary" block describedBy={describedBy}>
            {CONFIRM_LABEL}
          </LockedButton>
        ) : (
          <Button
            variant="primary"
            block
            saving={saving}
            locked={offline}
            aria-describedby={describedBy}
            onClick={confirm}
          >
            {saving ? (
              stillTrying ? (
                STILL_TRYING_MESSAGE
              ) : (
                SAVING_MESSAGE
              )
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
