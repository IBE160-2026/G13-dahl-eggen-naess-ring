// The progress bar (DESIGN «Progress», `components.progress`; Stories 3.6 and 9.5): a 10px ink
// fill on a hairline-soft track, a `progressbar` named by its card's heading. The value and
// its text are the engine's (AD-13): the fill's width is `value` of `max`, and a screen
// reader reads `valueText` («79,8 %»). The life goal's card and the savings target use it
// (the rule of two moved it here from the bank).
import styles from "./Progress.module.css";

type ProgressProps = {
  /** The id of the heading that names the bar. */
  labelledBy: string;
  /** The engine's figure, from 0 to `max`. */
  value: number;
  /** 100 for whole per cent, 1000 for tenths of a per cent. */
  max?: number;
  /** The engine's text for the figure. */
  valueText: string;
};

export function Progress({ labelledBy, value, max = 100, valueText }: ProgressProps) {
  return (
    <div
      className={styles.track}
      role="progressbar"
      aria-labelledby={labelledBy}
      aria-valuenow={value}
      aria-valuemin={0}
      aria-valuemax={max}
      aria-valuetext={valueText}
    >
      <span className={styles.fill} style={{ width: `${(value * 100) / max}%` }} />
    </div>
  );
}
