"use client";

// The mirror scene (UX-DR6, UX-DR7; mockup `.scene`). Inline SVG artwork whose colours
// are all `--sc-*` tokens, and the Kalam marker on the mirror's top right. Only the
// artwork wrapper is an image (`role="img"`), named by the engine's text alternative,
// which holds the whole marker text. The look (FR-10) recolours the figure's hoodie: the
// scene root sets `--sc-hoodie` and `--sc-hoodie-shade` from DESIGN's `scene-look-N-*`
// tokens, so two scenes on a page never fight; `--sc-hoodie-line` stays navy for every
// look. An unknown look id falls back to `look-1`. The room (FR-34, Story 8.1) comes from
// the view's `room` part, which the route passes down: each layer's picture key turns its
// named groups on (`--lag-moped`, `--lag-lapp`, `--lag-sprekk`) or puts the used phone's
// colours on `--sc-phone` and `--sc-phone-shade`, and the room's text alternative is added
// after the scene's own, so the image names every belonging. An unknown key draws nothing.
// `dim` darkens the mirror for an event (DESIGN «Scene»; mockup `.scene.dim`): the wall
// behind the art turns `scene-dim`, the art drops to 55 % and the marker turns white.
import { useId, useRef, type CSSProperties } from "react";
import type { components } from "@/shared/api/schema";
import { GladArt, SelfieArt } from "./art";
import styles from "./Scene.module.css";
import { useMarkerFit } from "./useMarkerFit";

export type SceneArt = "selfie" | "glad";

export type RoomLayer = components["schemas"]["RoomLayerView"];
/** The room the scene shows: the view's layers and the text alternative for them. */
export type SceneRoom = { layers: RoomLayer[]; alt: string };

type SceneProps = {
  art: SceneArt;
  /** The engine's text alternative. */
  alt: string;
  /** The Kalam word on the mirror: the nickname, or an option's marker. */
  marker: string;
  /** The look id from the view (`look-1`..`look-6`); `look-1` when unknown or left out. */
  look?: string;
  /** The dimmed mirror of an event (surface 12). */
  dim?: boolean;
  /** The room from the view (`view.room`); an empty room when left out. */
  room?: SceneRoom | null;
};

const ARTS = { selfie: SelfieArt, glad: GladArt } as const;

export const DEFAULT_LOOK = "look-1";
const KNOWN_LOOK = /^look-[1-6]$/;

/** The custom properties that put look `look` on the figure. */
export function lookStyle(look: string | undefined): CSSProperties {
  const id = look !== undefined && KNOWN_LOOK.test(look) ? look : DEFAULT_LOOK;
  return {
    "--sc-hoodie": `var(--sc-${id}-hoodie)`,
    "--sc-hoodie-shade": `var(--sc-${id}-shade)`,
  } as CSSProperties;
}

const SHOWN = "inline";

/** What each picture key (the view's `RoomLayerView.picture`) puts on the scene root. */
const PICTURES: Record<string, Record<string, string>> = {
  moped: { "--lag-moped": SHOWN },
  card: { "--lag-lapp": SHOWN },
  phone_cracked: { "--lag-sprekk": SHOWN },
  phone_used: {
    "--sc-phone": "var(--sc-phone-used)",
    "--sc-phone-shade": "var(--sc-phone-used-shade)",
  },
};

/** The scene's own text alternative, then the room's. */
export function sceneAlt(alt: string, room: SceneRoom | null | undefined): string {
  return [alt, room?.alt].filter(Boolean).join(" ");
}

/** The custom properties that put the room's layers in the scene. */
export function roomStyle(layers: RoomLayer[] | undefined): CSSProperties {
  const style: Record<string, string> = {};
  for (const layer of layers ?? []) Object.assign(style, PICTURES[layer.picture]);
  return style as CSSProperties;
}

export function Scene({ art, alt, marker, look, dim = false, room }: SceneProps) {
  const Art = ARTS[art];
  // useId gives «:r1:»-style ids; keep only what is safe inside url(#…).
  const glass = `sc-glass-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const markerRef = useRef<HTMLDivElement>(null);
  useMarkerFit(markerRef, marker, styles.markerSmall);

  return (
    <div
      className={[styles.scene, dim ? styles.dim : undefined].filter(Boolean).join(" ")}
      style={{ ...lookStyle(look), ...roomStyle(room?.layers) }}
      data-testid="scene"
      data-dim={dim ? "true" : undefined}
    >
      <div className={styles.inner} role="img" aria-label={sceneAlt(alt, room)}>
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
