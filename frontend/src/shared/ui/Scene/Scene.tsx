"use client";

// The mirror scene (UX-DR6, UX-DR7; mockup `.scene`). Inline SVG artwork whose colours
// are all `--sc-*` tokens, and the Kalam marker on the mirror's top right. Only the
// artwork wrapper is an image (`role="img"`), named by the engine's text alternative,
// which holds the whole marker text. The avatar's look (Story 2.4) sets the hoodie's two
// colours on the root from the look tokens; anything but look-1 to look-6 takes look-1.
// The room layers come with Epic 8.
import { useId, useRef, type CSSProperties } from "react";
import { GladArt, SelfieArt } from "./art";
import styles from "./Scene.module.css";
import { useMarkerFit } from "./useMarkerFit";

export type SceneArt = "selfie" | "glad";

export const LOOKS = ["look-1", "look-2", "look-3", "look-4", "look-5", "look-6"] as const;
export type LookId = (typeof LOOKS)[number];
export const DEFAULT_LOOK: LookId = "look-1";

/** The one look rule: a known look id as it is, anything else the default look-1. */
export function lookId(look: string | undefined): LookId {
  return (LOOKS as readonly string[]).includes(look ?? "") ? (look as LookId) : DEFAULT_LOOK;
}

/** The hoodie's two scene variables for a look id, through the look tokens (DESIGN). */
export function lookStyle(look: string | undefined): CSSProperties {
  const id = lookId(look);
  return {
    "--sc-hoodie": `var(--sc-${id}-hoodie)`,
    "--sc-hoodie-shade": `var(--sc-${id}-shade)`,
  } as CSSProperties;
}

type SceneProps = {
  art: SceneArt;
  /** The engine's text alternative. */
  alt: string;
  /** The Kalam word on the mirror: the nickname, or an option's marker. */
  marker: string;
  /** The avatar's look id from the view (required, so no caller forgets it); look-1 when
   *  undefined or unknown. */
  look: string | undefined;
};

const ARTS = { selfie: SelfieArt, glad: GladArt } as const;

export function Scene({ art, alt, marker, look }: SceneProps) {
  const Art = ARTS[art];
  // useId gives «:r1:»-style ids; keep only what is safe inside url(#…).
  const glass = `sc-glass-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const markerRef = useRef<HTMLDivElement>(null);
  useMarkerFit(markerRef, marker, styles.markerSmall);

  return (
    <div className={styles.scene} style={lookStyle(look)} data-testid="scene">
      <div className={styles.inner} role="img" aria-label={alt}>
        <svg
          className={styles.art}
          viewBox="14 140 362 470"
          preserveAspectRatio="xMidYMid meet"
          aria-hidden="true"
          focusable="false"
        >
          <Art glass={glass} />
        </svg>
        {marker && (
          <div ref={markerRef} className={styles.marker} data-testid="scene-marker">
            {marker}
          </div>
        )}
      </div>
    </div>
  );
}
