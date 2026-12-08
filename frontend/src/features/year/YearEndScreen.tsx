// Surface 23, the year end (FR-15, UX-DR35; mockup V.aarsslutt; Story 4.1). A Hjem gate
// after December's result, event or crisis step: the timeline, the glad mirror with its
// marker, the h1 («2026 er over»), the year's money chips with the engine's money lines
// under them (the expected BSU deduction, Story 3.2; the tax line with Story 6.5), «Hva
// endret seg i år» and the teaser, then «Fortsett» and «Ferdig for nå». Every text, figure and band comes from the
// engine's `year.end`; the frontend only lays them out (AD-13). The teaser's post-it is
// yellow and locked (DESIGN «Locked post-it»), with the name in Kalam and the age under it;
// the sentence and the price sit beside it. The ending teaser has no post-it. Both buttons
// close the gate in the page session (AD-17): «Fortsett» to the hub, where December goes on;
// «Ferdig for nå» to the hub with the line that everything is saved. Nothing here sends a
// request, so nothing locks the player out. The chips get no `role="status"`: the gate
// change announces the heading in the one live region.
import type { PlayerView } from "@/shared/api/client";
import { Button } from "@/shared/ui/Button/Button";
import { GateTop } from "@/shared/ui/GateTop/GateTop";
import { Icon } from "@/shared/ui/Icon/Icon";
import { Scene } from "@/shared/ui/Scene/Scene";
import { Timeline } from "@/shared/ui/Timeline/Timeline";
import styles from "./YearEndScreen.module.css";

export type YearEnd = NonNullable<NonNullable<PlayerView["year"]>["end"]>;

export const CHANGED_LABEL = "Hva endret seg i år";
export const NEXT_LABEL = "Neste";
export const PRICE_LABEL = "Pris";
export const CONTINUE_LABEL = "Fortsett";
export const DONE_LABEL = "Ferdig for nå";

const ROW_ICONS = { up: "check", down: "down", same: "dash" } as const;

type YearEndScreenProps = {
  view: PlayerView;
  end: YearEnd;
  onContinue: () => void;
  onDone: () => void;
};

export function YearEndScreen({ view, end, onContinue, onDone }: YearEndScreenProps) {
  const teaser = end.teaser;
  return (
    <div className={styles.yearEnd}>
      <GateTop />
      {view.calendar && <Timeline calendar={view.calendar} />}
      <Scene art="glad" alt={end.scene.alt} marker={end.scene.marker} look={view.life?.look} />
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
      {teaser && (
        <section className={styles.teaser} aria-label={NEXT_LABEL}>
          {teaser.name && (
            <div className={styles.postit}>
              <span className={styles.lock} aria-hidden="true">
                <Icon name="lock" size="sm" />
              </span>
              <h2 className={styles.postitName}>{teaser.name}</h2>
              {teaser.age_text && <p>{teaser.age_text}</p>}
            </div>
          )}
          <p className={styles.sentence}>
            {teaser.sentence}
            {teaser.price_text && (
              <>
                {" "}
                <span className={styles.price}>
                  {PRICE_LABEL}: <b>{teaser.price_text}</b>
                </span>
              </>
            )}
          </p>
        </section>
      )}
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
