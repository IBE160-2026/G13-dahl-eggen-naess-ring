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
// after the scene's own, so the image names every belonging. The picture keys are one
// list, the backend's `ROOM_PICTURES` (#288): the API types `picture` as `RoomPicture`, so
// tsc wants `PICTURES` to have exactly those keys, and the content check refuses any other
// key in a room state. An unknown key (an older or newer backend) still draws nothing.
// `dim` darkens the mirror for an event (DESIGN «Scene»; mockup `.scene.dim`): the wall
// behind the art turns `scene-dim`, the art drops to 55 % and the marker turns white.
// The stickers (UX-DR9, Story 2.6; mockup `.scene-stk` and `.stk`) sit over the scene as
// siblings of the image, never inside `role="img"`, as a list read after it. A sticker
// with `href` is a real link, its text saying the count or state; one without is plain
// text. The page decides which. A sticker with blank text is left out, since nothing
// would name it. Its icon sits in a coloured circle and is hidden from screen readers.
// (Story 5.1) A link sticker may carry an accessible name that holds its text («2 nye» is
// named «2 nye meldinger», UX-DR40), and a coral dot with an ink ring on its icon for
// something new; the dot is decoration, since the name says it.
import Link from "next/link";
import { useId, useRef, type CSSProperties } from "react";
import type { components } from "@/shared/api/schema";
import { Icon, type IconName } from "../Icon/Icon";
import { GladArt, SelfieArt } from "./art";
import styles from "./Scene.module.css";
import { useMarkerFit } from "./useMarkerFit";

export type SceneArt = "selfie" | "glad";

export type RoomLayer = components["schemas"]["RoomLayerView"];
/** A picture key the scene draws: the backend's `ROOM_PICTURES`, through the API (#288). */
export type RoomPicture = RoomLayer["picture"];
/** The room the scene shows: the view's layers and the text alternative for them. */
export type SceneRoom = { layers: RoomLayer[]; alt: string };

/** The circle behind a sticker's icon (mockup: `--in`, `--cobalt`, `--ink`). */
export type StickerTone = "money-in" | "cobalt" | "ink";

/**
 * A sticker: with `href`, a link to a built area, its text saying the count or state
 * («2 nye»); without, plain text.
 */
export type SceneSticker = {
  href?: string;
  text: string;
  /** The link's accessible name when the text alone is too short; it starts with the text. */
  label?: string;
  icon?: { name: IconName; tone: StickerTone };
  /** The coral «new» dot on the icon (UX-DR40). */
  newDot?: boolean;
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
  /** The room from the view (`view.room`); an empty room when left out. */
  room?: SceneRoom | null;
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

const SHOWN = "inline";

/**
 * What each picture key (the view's `RoomLayerView.picture`) puts on the scene root. The
 * map lives here, in `shared/ui/Scene`, beside the drawing it switches, not in
 * `features/belongings`: the scene draws every belonging's layer on every screen that shows
 * the mirror. Typed by `RoomPicture`, so a missing or extra key fails the typecheck (#288).
 * `none` (no belonging) and `phone` (the whole coral phone) draw nothing.
 */
export const PICTURES: Readonly<Record<RoomPicture, Readonly<Record<string, string>>>> = {
  none: {},
  moped: { "--lag-moped": SHOWN },
  card: { "--lag-lapp": SHOWN },
  phone: {},
  phone_cracked: { "--lag-sprekk": SHOWN },
  phone_used: {
    "--sc-phone": "var(--sc-phone-used)",
    "--sc-phone-shade": "var(--sc-phone-used-shade)",
  },
};

/** A sentence's end, also inside a closing quote or bracket (`«Hei!»`, `(sprukket.)`). */
const SENTENCE_END = /[.!?…]["'»”’›)\]]*$/;

/** The scene's own text alternative, then the room's. A scene alt with no closing
 * punctuation (the result's «Speilbildet smiler: {marker}») gets a full stop first, so a
 * screen reader doesn't read the two as one sentence (NFR-2). A closing quote or bracket
 * with no sentence end inside it (`«Kino»`) still gets one after it; one with a sentence
 * end inside it (`«Hei!»`) gets none (#289). */
export function sceneAlt(alt: string, room: SceneRoom | null | undefined): string {
  if (!room?.alt) return alt;
  const head = SENTENCE_END.test(alt) ? alt : `${alt}.`;
  return alt ? `${head} ${room.alt}` : room.alt;
}

/** The custom properties that put the room's layers in the scene. */
export function roomStyle(layers: RoomLayer[] | undefined): CSSProperties {
  const style: Record<string, string> = {};
  for (const layer of layers ?? []) Object.assign(style, PICTURES[layer.picture]);
  return style as CSSProperties;
}

export function Scene({ art, alt, marker, look, dim = false, room, stickers = [] }: SceneProps) {
  const Art = ARTS[art];
  // useId gives «:r1:»-style ids; keep only what is safe inside url(#…).
  const glass = `sc-glass-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const markerRef = useRef<HTMLDivElement>(null);
  useMarkerFit(markerRef, marker, styles.markerSmall);
  const shown = stickers.filter((sticker) => sticker.text.trim() !== "");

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
      {shown.length > 0 && (
        // list-style: none drops the list in VoiceOver on Safari; the role keeps it a list.
        <ul className={styles.stickers} data-testid="scene-stickers" role="list">
          {shown.map((sticker, index) => (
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
          {sticker.newDot && <span className={styles.newDot} data-testid="sticker-new" />}
        </span>
      )}
      {sticker.text}
    </>
  );
  return sticker.href ? (
    <Link className={className} href={sticker.href} aria-label={sticker.label}>
      {content}
    </Link>
  ) : (
    <span className={className}>{content}</span>
  );
}
