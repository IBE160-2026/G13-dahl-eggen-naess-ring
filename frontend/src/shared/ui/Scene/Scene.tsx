"use client";

// The mirror scene (UX-DR6, UX-DR7; mockup `.scene`). Inline SVG artwork whose colours
// are all `--sc-*` tokens, and the Kalam marker on the mirror's top right. Only the
// artwork wrapper is an image (`role="img"`), named by the engine's text alternative,
// which holds the whole marker text. The room layers come with Epic 8.
import { useId, useRef } from "react";
import { GladArt, SelfieArt } from "./art";
import styles from "./Scene.module.css";
import { useMarkerFit } from "./useMarkerFit";

export type SceneArt = "selfie" | "glad";

type SceneProps = {
  art: SceneArt;
  /** The engine's text alternative. */
  alt: string;
  /** The Kalam word on the mirror: the nickname, or an option's marker. */
  marker: string;
};

const ARTS = { selfie: SelfieArt, glad: GladArt } as const;

export function Scene({ art, alt, marker }: SceneProps) {
  const Art = ARTS[art];
  // useId gives «:r1:»-style ids; keep only what is safe inside url(#…).
  const glass = `sc-glass-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const markerRef = useRef<HTMLDivElement>(null);
  useMarkerFit(markerRef, marker, styles.markerSmall);

  return (
    <div className={styles.scene}>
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
