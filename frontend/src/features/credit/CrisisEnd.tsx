// The crisis end screen (FR-32c, UX-DR27; Story 7.7): a Hjem gate after the crisis step once
// the crisis ended (solved, ignored, or after its third step), before the year end. The
// timeline, the mirror, the ending's text as the h1, then what changed since the crisis
// opened: a line per figure that moved, each marked better, worse or the same with an icon
// and words (never colour alone), and a line per step taken. Every text comes from the
// engine's `crisis.ended` (AD-13). «Fortsett» closes it in the page session (AD-17), so the
// hub follows; nothing is sent. A reload may show it once more while the month is open.
import type { PlayerView } from "@/shared/api/client";
import { Button } from "@/shared/ui/Button/Button";
import { GateTop } from "@/shared/ui/GateTop/GateTop";
import { Icon } from "@/shared/ui/Icon/Icon";
import { Scene, type SceneRoom } from "@/shared/ui/Scene/Scene";
import { Timeline } from "@/shared/ui/Timeline/Timeline";
import styles from "./Crisis.module.css";

export type CrisisEndPart = NonNullable<NonNullable<PlayerView["crisis"]>["ended"]>;

const TONE_ICONS = { better: "check", worse: "down", same: "dash" } as const;

type CrisisEndProps = {
  view: PlayerView;
  ended: CrisisEndPart;
  /** The view's room (`view.room`), passed down by the route (FR-34); required, so a
   * surface that forgets it fails the type check rather than showing an empty room (#289). */
  room: SceneRoom | null;
  onContinue: () => void;
};

export function CrisisEnd({ view, ended, room, onContinue }: CrisisEndProps) {
  return (
    <div className={styles.screen}>
      <GateTop />
      {view.calendar && <Timeline calendar={view.calendar} inert />}
      <Scene
        art="selfie"
        alt={ended.scene_alt}
        marker={ended.marker}
        look={view.life?.look}
        room={room}
      />
      <p className={styles.counter}>{ended.title}</p>
      <h1 tabIndex={-1} className={styles.heading}>
        {ended.heading}
      </h1>
      {ended.lines.length > 0 && (
        <ul className={styles.lines}>
          {ended.lines.map((line, index) => (
            <li key={index} data-tone={line.tone}>
              <span className={styles.icon}>
                <Icon name={TONE_ICONS[line.tone]} size="sm" />
              </span>
              {line.text}
            </li>
          ))}
        </ul>
      )}
      <div className={styles.actions}>
        <Button variant="primary" block onClick={onContinue}>
          {ended.button}
          <Icon name="arrow" />
        </Button>
      </div>
    </div>
  );
}
