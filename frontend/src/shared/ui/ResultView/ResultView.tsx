// A choice's result (surface 13; mockup V.resultat): the timeline, the glad mirror with
// the option's marker in the player's look, the heading, the money chips and the list
// «Hva endret seg», then «Fortsett». «Meny» stays a live link over the gate, as on surfaces
// 05 and 07 (AD-17). Every text and amount comes from the engine. The chips get no
// `role="status"`: the gate change announces the heading in the one live region.
import Link from "next/link";
import type { components } from "@/shared/api/schema";
import { Button } from "@/shared/ui/Button/Button";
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
  /** The avatar's look id from the view (`life.look`); required so no caller forgets it. */
  look: string | undefined;
  onContinue: () => void;
};

export function ResultView({ result, calendar, look, onContinue }: ResultViewProps) {
  return (
    <div className={styles.result}>
      <header className={styles.top}>
        <span className={styles.wordmark}>
          <Icon name="logo" size="lg" />
          LifeMode
        </span>
        <Link href="/meny" className={styles.menu}>
          Meny
        </Link>
      </header>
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
