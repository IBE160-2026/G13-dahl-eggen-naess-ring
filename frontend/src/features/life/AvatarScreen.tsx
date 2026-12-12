"use client";

// Surface 06, «Utseende» (FR-10, UX-DR7, UX-DR21, UX-DR37). The setup gate's look step,
// after the goal and before the pengegave: the surface-05 top bar with «Meny», no
// timeline, the mirror with the nickname, «Hvordan ser du ut?», the six preset looks as one
// radio group and one confirm. Nothing is typed. Picking a look recolours the mirror at
// once; that is presentation only, and the look is stored when the confirm sends
// `avatar_choice` (AD-4). The picked look's name shows under the swatches, so the pick
// never rests on colour alone. While it saves, the confirm reads «Lagrer …» and keeps
// focus, and every look is aria-disabled with changes ignored; «Meny» stays live (AD-17).
// The look being saved comes from the store's pending action, so a screen that remounts
// mid-save shows it (Story 2.8); after `saving_notice_s` the confirm reads «Prøver fortsatt
// …» and «Prøv igjen» shows in the chrome line. Offline, the looks and the confirm are
// locked and described by the offline bar.
import { useRouter } from "next/navigation";
import { useState, type ChangeEvent } from "react";
import type { PlayerView } from "@/shared/api/client";
import { retryNow, sendAction, type PendingAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF, SAVING_MESSAGE, STILL_TRYING_MESSAGE } from "@/shared/api/messages";
import { Button } from "@/shared/ui/Button/Button";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { GateTop } from "@/shared/ui/GateTop/GateTop";
import { Icon } from "@/shared/ui/Icon/Icon";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { Scene, type SceneRoom } from "@/shared/ui/Scene/Scene";
import styles from "./AvatarScreen.module.css";

export const AVATAR_TITLE = "Utseende";
export const AVATAR_CONFIRM_LABEL = "Start som 15-åring";

type AvatarPart = NonNullable<PlayerView["avatar"]>;

type AvatarScreenProps = {
  view: PlayerView;
  avatar: AvatarPart;
  /** The view's room (`view.room`), passed down by the route (FR-34); required, so a
   * surface that forgets it fails the type check rather than showing an empty room (#289). */
  room: SceneRoom | null;
  pendingAction: PendingAction | null;
  offline: boolean;
  chrome: string | null;
};

export function AvatarScreen({
  view,
  avatar,
  room,
  pendingAction,
  offline,
  chrome,
}: AvatarScreenProps) {
  const router = useRouter();
  const ids = avatar.looks.map((option) => option.id);
  // Local preview state, limited to the looks the engine sent.
  const [preview, setLook] = useState<string>(() =>
    ids.includes(avatar.selected) ? avatar.selected : (ids[0] ?? avatar.selected),
  );
  const action = pendingAction?.action;
  const saving = pendingAction !== null;
  const stillTrying = pendingAction?.stillTrying ?? false;
  const locked = saving || offline;
  const look = action?.type === "avatar_choice" ? action.look : preview;
  const picked = avatar.looks.find((option) => option.id === look);
  const describedBy = offline ? OFFLINE_BAR_ID : undefined;

  function onChange(event: ChangeEvent<HTMLInputElement>) {
    if (locked) return;
    const value = event.target.value;
    if (ids.includes(value)) setLook(value);
  }

  async function confirm() {
    if (locked) return;
    const outcome = await sendAction({ type: "avatar_choice", look }, view);
    if (outcome === "logged-out") router.replace(LOGGED_OUT_HREF);
  }

  return (
    <div className={styles.screen}>
      <GateTop />
      <Scene
        art="selfie"
        alt={avatar.scene.alt}
        marker={avatar.scene.marker}
        look={look}
        room={room}
      />
      <h1 tabIndex={-1} className={styles.heading}>
        {avatar.heading}
      </h1>
      <fieldset className={styles.group}>
        <legend className={styles.hidden}>{AVATAR_TITLE}</legend>
        <div className={styles.looks}>
          {avatar.looks.map((option) => (
            <label key={option.id} className={styles.look}>
              <input
                className={styles.input}
                type="radio"
                name="look"
                value={option.id}
                checked={look === option.id}
                aria-disabled={locked ? "true" : undefined}
                aria-describedby={describedBy}
                onChange={onChange}
              />
              <span className={styles.swatch} data-look={option.id} aria-hidden="true" />
              <span className={styles.tick} aria-hidden="true">
                <Icon name="check" size="sm" />
              </span>
              <span className={styles.hidden}>{option.name}</span>
            </label>
          ))}
        </div>
        {picked && (
          <p className={styles.name} data-testid="look-name">
            {picked.name}
          </p>
        )}
      </fieldset>
      <div className={styles.actions}>
        {(chrome || stillTrying) && (
          <ChromeLine onRetry={stillTrying ? retryNow : undefined}>{chrome}</ChromeLine>
        )}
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
              {AVATAR_CONFIRM_LABEL}
              <Icon name="arrow" />
            </>
          )}
        </Button>
      </div>
    </div>
  );
}
