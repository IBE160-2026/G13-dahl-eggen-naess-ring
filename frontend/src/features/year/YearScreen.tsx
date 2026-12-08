"use client";

// Surface 19, «Året» (UX-DR30, FR-18; mockup V.aar; Story 4.2, tier Extension). From the
// top: a round back link to Hjem («Tilbake») and the h1, the calendar's «16 år · 2027»;
// «Hele livet i spillet», a bar for each age 15-19 filled by the months played at it,
// counting the open month; «Pengene dine i år», the year chart (`YearChart`); and «Låses
// opp etter hvert», the FR-18 rows for the player's goal as post-its: yellow and locked
// until the row's month has come, then white with an open lock (DESIGN «Locked post-it»),
// with the name, «fra 16 år» and the price when the row has one. Every figure and game
// text is the engine's `year` part (AD-13); the headings and labels here are chrome, a
// draft for the group (#291). A bar's fill and a post-it's lock also exist as text for a
// screen reader.
import Link from "next/link";
import type { PlayerView } from "@/shared/api/client";
import { Icon } from "@/shared/ui/Icon/Icon";
import type { Calendar } from "@/shared/ui/Timeline/Timeline";
import { YearChart } from "./YearChart";
import styles from "./YearScreen.module.css";

export type YearPart = NonNullable<PlayerView["year"]>;

export const YEAR_TITLE = "Året";
export const BACK_LABEL = "Tilbake";
export const LIFE_HEADING = "Hele livet i spillet";
export const UNLOCKS_HEADING = "Låses opp etter hvert";
export const PRICE_LABEL = "Pris";
/** A post-it's state for a screen reader, beside its lock icon. */
export const LOCKED_TEXT = "Låst";
export const OPEN_TEXT = "Åpen";

type YearScreenProps = {
  year: YearPart;
  calendar: Calendar;
};

export function YearScreen({ year, calendar }: YearScreenProps) {
  return (
    <div className={styles.year}>
      <div className={styles.head}>
        <Link href="/hjem" className={styles.back} aria-label={BACK_LABEL}>
          <Icon name="back" />
        </Link>
        <h1 tabIndex={-1}>{calendar.meta}</h1>
      </div>

      <section className={styles.card} aria-labelledby="year-life">
        <h2 id="year-life" className={styles.heading}>
          {LIFE_HEADING}
        </h2>
        <ol className={styles.life} role="list">
          {year.life.map((age) => (
            <li key={age.age} data-current={age.current || undefined}>
              <span className={styles.lifeBar} aria-hidden="true">
                <b style={{ width: `${(age.months / 12) * 100}%` }} />
              </span>
              {age.label}
              <span className={styles.hidden}>: {age.months_text}</span>
            </li>
          ))}
        </ol>
      </section>

      <YearChart months={year.months} soFar={year.so_far} labels={calendar.month_labels} />

      <section className={styles.unlocks} aria-labelledby="year-unlocks">
        <h2 id="year-unlocks" className={styles.heading}>
          {UNLOCKS_HEADING}
        </h2>
        <ul className={styles.notes} role="list">
          {year.unlocks.map((row) => (
            <li
              key={row.option}
              className={styles.postit}
              data-open={row.open || undefined}
              data-testid="year-unlock"
            >
              <span className={styles.lock}>
                <Icon name={row.open ? "unlock" : "lock"} size="sm" />
                <span className={styles.hidden}>{row.open ? OPEN_TEXT : LOCKED_TEXT}</span>
              </span>
              <h3 className={styles.name}>{row.name}</h3>
              <p>{row.age_text}</p>
              {row.price_text && (
                <p className={styles.price}>
                  {PRICE_LABEL}: {row.price_text}
                </p>
              )}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
