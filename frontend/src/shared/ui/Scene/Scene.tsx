"use client";

// The mirror scene (UX-DR6, UX-DR7; mockup `.scene`). Inline SVG artwork whose colours
// are all `--sc-*` tokens, and the Kalam marker on the mirror's top right. Only the
// artwork wrapper is an image (`role="img"`), named by the engine's text alternative,
// which holds the whole marker text. The look (FR-10) recolours the figure's hoodie: the
// scene root sets `--sc-hoodie` and `--sc-hoodie-shade` from DESIGN's `scene-look-N-*`
// tokens, so two scenes on a page never fight; `--sc-hoodie-line` stays navy for every
// look. An unknown look id falls back to `look-1`. The room layers come with Epic 8.
// `dim` darkens the mirror for an event (DESIGN «Scene»; mockup `.scene.dim`): the wall
// behind the art turns `scene-dim`, the art drops to 55 % and the marker turns white.
// The stickers (UX-DR9, Story 2.6; mockup `.scene-stk` and `.stk`) sit over the scene as
// siblings of the image, never inside `role="img"`, as a list read after it. On the hub
// each is a real link with its count or state as text; only built areas get one, so the
// hub passes none until the first area exists. On the first screen (01) they are the
// mockup's plain-text teasers, since a logged-out player has no area to open. A sticker's
// icon sits in a coloured circle and is hidden from screen readers: the text names it.
import Link from "next/link";
import { useId, useRef, type CSSProperties } from "react";
import { Icon, type IconName } from "../Icon/Icon";
import { GladArt, SelfieArt } from "./art";
import styles from "./Scene.module.css";
import { useMarkerFit } from "./useMarkerFit";

export type SceneArt = "selfie" | "glad";

/** The circle behind a sticker's icon (mockup: `--in`, `--cobalt`, `--ink`). */
export type StickerTone = "money-in" | "cobalt" | "ink";

/**
 * A sticker: with `href`, a link to a built area, its text saying the count or state
 * («2 nye»); without, plain text (the teasers on 01).
 */
export type SceneSticker = {
  href?: string;
  text: string;
  icon?: { name: IconName; tone: StickerTone };
};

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
  /** Stickers over the scene, outside the image; on the hub none until an area is built. */
  stickers?: readonly SceneSticker[];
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

export function Scene({ art, alt, marker, look, dim = false, stickers = [] }: SceneProps) {
  const Art = ARTS[art];
  // useId gives «:r1:»-style ids; keep only what is safe inside url(#…).
  const glass = `sc-glass-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const markerRef = useRef<HTMLDivElement>(null);
  useMarkerFit(markerRef, marker, styles.markerSmall);

  return (
    <div
      className={[styles.scene, dim ? styles.dim : undefined].filter(Boolean).join(" ")}
      style={lookStyle(look)}
      data-testid="scene"
      data-dim={dim ? "true" : undefined}
    >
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
      {stickers.length > 0 && (
        // list-style: none drops the list in VoiceOver on Safari; the role keeps it a list.
        <ul className={styles.stickers} data-testid="scene-stickers" role="list">
          {stickers.map((sticker, index) => (
            <li key={`${index}:${sticker.href ?? sticker.text}`}>
              <StickerPill sticker={sticker} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function StickerPill({ sticker }: { sticker: SceneSticker }) {
  const className = [styles.sticker, sticker.icon ? styles.withIcon : undefined]
    .filter(Boolean)
    .join(" ");
  const content = (
    <>
      {sticker.icon && (
        <span
          className={styles.stickerIcon}
          data-tone={sticker.icon.tone}
          data-testid="sticker-icon"
          aria-hidden="true"
        >
          <Icon name={sticker.icon.name} size="sm" />
        </span>
      )}
      {sticker.text}
    </>
  );
  return sticker.href ? (
    <Link className={className} href={sticker.href}>
      {content}
    </Link>
  ) : (
    <span className={className}>{content}</span>
  );
}
