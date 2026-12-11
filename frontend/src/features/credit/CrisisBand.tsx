// The crisis check (FR-32a, FR-49, UX-DR26; DESIGN «Crisis check», `status-row`; EXPERIENCE
// «Crisis check»; Story 7.5): a soft band in the status colour with a 10px dot, the
// engine's bold line («Ingen krise på vei», «Krise i <måned> hvis du fortsetter nå», …) and
// its one sentence, from the view's `crisis.check`. The words carry the meaning and the
// colour (`tone`) repeats it. The bank shows it under its heading row, and Hjem above the
// CTA when a trigger is true. It takes focus by its id (`tabIndex=-1`): paying what is
// overdue on the card moves focus here, so the new status is read.
import type { PlayerView } from "@/shared/api/client";
import styles from "./CrisisBand.module.css";

/** The band's id: the card's overdue payment moves focus to it. */
export const CRISIS_CHECK_ID = "crisis-check";

export type CrisisCheck = NonNullable<NonNullable<PlayerView["crisis"]>["check"]>;

/** Whether Hjem repeats the band: only when something would start a crisis. */
export function showsOnHub(check: CrisisCheck | null | undefined): check is CrisisCheck {
  return !!check && check.status !== "none" && check.status !== "paid";
}

type CrisisBandProps = {
  check: CrisisCheck;
  className?: string;
};

export function CrisisBand({ check, className }: CrisisBandProps) {
  return (
    <div
      id={CRISIS_CHECK_ID}
      tabIndex={-1}
      className={[styles.band, className].filter(Boolean).join(" ")}
      data-tone={check.tone}
    >
      <span className={styles.dot} aria-hidden="true" />
      <p className={styles.text}>
        <strong className={styles.heading}>{check.heading}</strong> {check.sentence}
      </p>
    </div>
  );
}
