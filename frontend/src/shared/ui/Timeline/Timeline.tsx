// The timeline (FR-46a, UX-DR20; mockup `.tl`): the month name and «15 år · 2026» from the
// engine's calendar, and twelve segments with the current month marked. A screen reader
// reads the engine's whole heading, «Januar · 15 år · 2026» (Story 2.6), in place of the
// two styled parts, which would run together without the dot. With `inert` it
// is out of the tab order and the accessibility tree (surface 07) and has no links. The
// year link, «Året», joins when the year view exists; until then it shows only with a
// `yearHref`.
import Link from "next/link";
import type { components } from "@/shared/api/schema";
import { Icon } from "@/shared/ui/Icon/Icon";
import styles from "./Timeline.module.css";

export type Calendar = components["schemas"]["Calendar"];

type TimelineProps = {
  calendar: Calendar;
  inert?: boolean;
  yearHref?: string;
};

export function Timeline({ calendar, inert = false, yearHref }: TimelineProps) {
  const current = calendar.calendar_month - 1;
  const link = !inert && yearHref !== undefined;
  return (
    <div className={styles.timeline} inert={inert || undefined} data-testid="timeline">
      <div className={styles.head}>
        <span className={styles.when}>
          <span className={styles.month} aria-hidden="true">
            {calendar.month_name}
          </span>
          <span className={styles.meta} aria-hidden="true">
            {calendar.meta}
          </span>
          <span className={styles.hidden}>{calendar.heading}</span>
        </span>
        {link && (
          <Link className={styles.go} href={yearHref} aria-label={`Året, ${calendar.heading}`}>
            Året
            <Icon name="chev" size="sm" />
          </Link>
        )}
      </div>
      <ol className={styles.bar}>
        {calendar.month_labels.map((label, index) => (
          <li
            key={label}
            className={index < current ? styles.past : index === current ? styles.now : styles.fut}
            aria-current={index === current ? "date" : undefined}
          >
            <i aria-hidden="true" />
            {label}
          </li>
        ))}
      </ol>
    </div>
  );
}
