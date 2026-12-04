"use client";

// Surface 06, «Utseende» (FR-10, UX-DR37; mockup V.start's look picker). The setup gate's
// avatar step, between the goal and the pengegave: the engine's heading, the mirror with
// the nickname, six round swatches and one «Videre». Nothing is typed. Each swatch is a
// toggle button (`aria-pressed`) named by the engine («Genser 1» …); the selected one has
// the ink border and the coral ring, so selection never rests on colour alone. Picking one
// recolours the mirror's hoodie at once, and the group is never remounted, so focus stays
// on the swatch. The selection starts at the view's look (look-1 while none is picked).
// While the pick saves, «Videre» reads «Lagrer …» and keeps focus, and the swatches are
// aria-disabled. «Meny» stays a live link over the gate, as on surfaces 05 and 07 (AD-17).
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type CSSProperties } from "react";
import type { PlayerView } from "@/shared/api/client";
import { sendAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF, SAVING_MESSAGE } from "@/shared/api/messages";
import { Button } from "@/shared/ui/Button/Button";
import { Icon } from "@/shared/ui/Icon/Icon";
import { DEFAULT_LOOK, Scene, lookId } from "@/shared/ui/Scene/Scene";
import styles from "./AvatarScreen.module.css";

export const AVATAR_TITLE = "Utseende";
export const LOOKS_LABEL = "Utseende";
export const CONTINUE_LABEL = "Videre";

type AvatarPart = NonNullable<PlayerView["avatar"]>;

type AvatarScreenProps = {
  view: PlayerView;
  avatar: AvatarPart;
  pending: boolean;
  chrome: string | null;
};

/** The swatch's colour: the look's hoodie token, never a hex value (AD-19). */
function swatchStyle(look: string): CSSProperties {
  return { background: `var(--sc-${lookId(look)}-hoodie)` };
}

export function AvatarScreen({ view, avatar, pending, chrome }: AvatarScreenProps) {
  const router = useRouter();
  const [look, setLook] = useState(view.life?.look ?? DEFAULT_LOOK);

  async function confirm() {
    if (pending) return;
    const outcome = await sendAction({ type: "avatar_choice", look }, view);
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
      <div className={styles.layout}>
        <h1 tabIndex={-1} className={styles.heading}>
          {avatar.heading}
        </h1>
        <div className={styles.mirror}>
          <Scene art="selfie" alt={avatar.scene.alt} marker={avatar.scene.marker} look={look} />
        </div>
        <div className={styles.looks} role="group" aria-label={LOOKS_LABEL}>
          {avatar.looks.map((option) => (
            <button
              key={option.id}
              type="button"
              className={styles.look}
              aria-label={option.name}
              aria-pressed={look === option.id}
              aria-disabled={pending ? "true" : undefined}
              onClick={() => {
                if (!pending) setLook(option.id);
              }}
            >
              <i className={styles.swatch} style={swatchStyle(option.id)} />
            </button>
          ))}
        </div>
        <div className={styles.actions}>
          {chrome && <p className={styles.chrome}>{chrome}</p>}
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
                {CONTINUE_LABEL}
                <Icon name="arrow" />
              </>
            )}
          </Button>
        </div>
      </div>
    </div>
  );
}
