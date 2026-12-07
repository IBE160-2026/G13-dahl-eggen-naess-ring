// A choice's result (surface 13; mockup V.resultat): the timeline, the glad mirror with
// the option's marker, the heading, the money chips and the list «Hva endret seg», then
// «Fortsett». «Meny» stays a live link over the gate, as on surfaces 05 and 07 (AD-17).
// Every text and amount comes from the engine; the mirror figure wears the view's look.
// A chip's kind (saved, spent, received, and the wellbeing kinds stress and social) only
// picks its colour key; stress and social keep the neutral key on purpose (Story 2.7).
// The chips get no `role="status"`: the gate change announces the heading in the one
// live region.
import type { components } from "@/shared/api/schema";
import { Button } from "@/shared/ui/Button/Button";
import { GateTop } from "@/shared/ui/GateTop/GateTop";
import { Icon } from "@/shared/ui/Icon/Icon";
import { Scene } from "@/shared/ui/Scene/Scene";
import { Timeline, type Calendar } from "@/shared/ui/Timeline/Timeline";
import styles from "./ResultView.module.css";

export type ResultEntry = components["schemas"]["ResultView"];

export const CHANGES_LABEL = "Hva endret seg";
export const CONTINUE_LABEL = "Fortsett";

const OUTCOME_ICONS = { up: "check", down: "down", same: "dash" } as const;

type ResultViewProps = {
  result: ResultEntry;
  calendar: Calendar | null;
  /** The view's look (`view.life.look`); the scene falls back to `look-1`. */
  look?: string;
  onContinue: () => void;
};

export function ResultView({ result, calendar, look, onContinue }: ResultViewProps) {
  return (
    <div className={styles.result}>
      <GateTop />
      {calendar && <Timeline calendar={calendar} />}
      <Scene art="glad" alt={result.scene.alt} marker={result.scene.marker} look={look} />
      <h1 tabIndex={-1} className={styles.heading}>
        {result.heading}
      </h1>
      {result.chips.length > 0 && (
        <div className={styles.chips}>
          {result.chips.map((chip) => (
            <span key={chip.kind} className={styles.chip} data-kind={chip.kind}>
              <span className={styles.key} aria-hidden="true" />
              {chip.text}
            </span>
          ))}
        </div>
      )}
      <ul className={styles.outcomes} aria-label={CHANGES_LABEL}>
        {result.outcomes.map((outcome) => (
          <li key={outcome.text} data-direction={outcome.direction}>
            <span className={styles.icon}>
              <Icon name={OUTCOME_ICONS[outcome.direction]} size="sm" />
            </span>
            {outcome.text}
          </li>
        ))}
      </ul>
      <div className={styles.actions}>
        <Button variant="primary" block onClick={onContinue}>
          {CONTINUE_LABEL}
          <Icon name="arrow" />
        </Button>
      </div>
    </div>
  );
}
