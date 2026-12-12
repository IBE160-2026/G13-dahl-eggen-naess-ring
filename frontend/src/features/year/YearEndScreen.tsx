// Surface 23, the year end (FR-15, UX-DR35; mockup V.aarsslutt; Story 4.1). A Hjem gate
// after December's result, event or crisis step: the timeline, the glad mirror with its
// marker, the h1 («2026 er over»), the year's money chips with the engine's money lines
// under them (the expected BSU deduction, Story 3.2; the tax line with Story 6.5), «Hva
// endret seg i år» and the teaser, then «Fortsett» and «Ferdig for nå». Every text, figure
// and band comes from the engine's `year.end`; the frontend only lays them out (AD-13). The
// teaser is `Teaser`, shared with the recap (Story 4.3). Both buttons close the gate in the
// page session (AD-17): «Fortsett» to the hub, where December goes on; «Ferdig for nå» to
// the hub with the line that everything is saved. Nothing here sends a request, so nothing
// locks the player out. The chips get no `role="status"`: the gate change announces the
// heading in the one live region. The timeline's «Året ›» and its month bar lead to /aaret
// (Story 4.2). The mirror shows the view's room (FR-34), as every Hjem scene does (#289).
import type { PlayerView } from "@/shared/api/client";
import { Button } from "@/shared/ui/Button/Button";
import { GateTop } from "@/shared/ui/GateTop/GateTop";
import { Icon } from "@/shared/ui/Icon/Icon";
import { Scene, type SceneRoom } from "@/shared/ui/Scene/Scene";
import { Timeline, YEAR_HREF } from "@/shared/ui/Timeline/Timeline";
import { Teaser } from "./Teaser";
import styles from "./YearEndScreen.module.css";

export type YearEnd = NonNullable<NonNullable<PlayerView["year"]>["end"]>;

export const CHANGED_LABEL = "Hva endret seg i år";
export const CONTINUE_LABEL = "Fortsett";
export const DONE_LABEL = "Ferdig for nå";

const ROW_ICONS = { up: "check", down: "down", same: "dash" } as const;

type YearEndScreenProps = {
  view: PlayerView;
  end: YearEnd;
  /** The view's room (`view.room`), passed down by the route (FR-34); required, so a
   * surface that forgets it fails the type check rather than showing an empty room (#289). */
  room: SceneRoom | null;
  onContinue: () => void;
  onDone: () => void;
};

export function YearEndScreen({ view, end, room, onContinue, onDone }: YearEndScreenProps) {
  const teaser = end.teaser;
  return (
    <div className={styles.yearEnd}>
      <GateTop />
      {view.calendar && <Timeline calendar={view.calendar} yearHref={YEAR_HREF} />}
      <Scene
        art="glad"
        alt={end.scene.alt}
        marker={end.scene.marker}
        look={view.life?.look}
        room={room}
      />
      <h1 tabIndex={-1} className={styles.heading}>
        {end.heading}
      </h1>
      <div className={styles.chips}>
        {end.chips.map((chip) => (
          <span key={chip.kind} className={styles.chip} data-kind={chip.kind}>
            <span className={styles.key} aria-hidden="true" />
            {chip.text}
          </span>
        ))}
      </div>
      {end.money_rows.length > 0 && (
        <div className={styles.moneyRows}>
          {end.money_rows.map((row) => (
            <p key={row.id}>{row.text}</p>
          ))}
        </div>
      )}
      {end.changed.length > 0 && (
        <ul className={styles.rows} aria-label={CHANGED_LABEL}>
          {end.changed.map((row) => (
            <li key={row.id} data-direction={row.direction} data-band={row.band ?? undefined}>
              <span className={styles.icon}>
                <Icon name={ROW_ICONS[row.direction]} size="sm" />
              </span>
              {row.text}
            </li>
          ))}
        </ul>
      )}
      {teaser && <Teaser teaser={teaser} />}
      <div className={styles.actions}>
        <Button variant="primary" block onClick={onContinue}>
          {CONTINUE_LABEL}
          <Icon name="arrow" />
        </Button>
        <Button variant="secondary" block onClick={onDone}>
          {DONE_LABEL}
        </Button>
      </div>
    </div>
  );
}
