// The life goal's progress in the bank (FR-9c, rule 13, UX-DR23; DESIGN «Progress»;
// Story 3.6), after the accounts card: the heading «Livsmål: <goal>» with the percentage
// at its right, a 10px ink fill on a hairline-soft track, the rows («Spart», «Målet»,
// «Gjeld», ...) and the engine's note. Every figure and text is the engine's (AD-13): the
// bar's width and `aria-valuenow` are the view's `percent`, the shown figure its
// `percent_text`. When planned payments change the figure (Story 6.1), the view marks it
// «Etter planlagte aktiviteter» with the figure before the plan beside it.
import type { PlayerView } from "@/shared/api/client";
import styles from "./Bank.module.css";

export const GOAL_HEADING_ID = "bank-goal";

type Goal = NonNullable<NonNullable<PlayerView["bank"]>["life_goal"]>;

export function LifeGoal({ goal }: { goal: Goal }) {
  return (
    <section className={styles.card} aria-labelledby={GOAL_HEADING_ID}>
      <div className={styles.goalHead}>
        <h2 id={GOAL_HEADING_ID} className={styles.heading}>
          {goal.heading}
        </h2>
        <b className={styles.goalPercent}>{goal.percent_text}</b>
      </div>
      <div
        className={styles.progress}
        role="progressbar"
        aria-labelledby={GOAL_HEADING_ID}
        aria-valuenow={goal.percent}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuetext={goal.percent_text}
      >
        <span className={styles.progressFill} style={{ width: `${goal.percent}%` }} />
      </div>
      {goal.after_plan && (
        <p className={styles.note}>
          <b className={styles.planMark}>{goal.after_plan}</b>
          {goal.before_plan && <> {goal.before_plan}</>}
        </p>
      )}
      <dl className={styles.goalRows}>
        {goal.rows.map((row) => (
          <div key={row.label} className={styles.goalRow}>
            <dt>{row.label}</dt>
            <dd>{row.amount_text}</dd>
          </div>
        ))}
      </dl>
      {goal.note && <p className={styles.note}>{goal.note}</p>}
    </section>
  );
}
