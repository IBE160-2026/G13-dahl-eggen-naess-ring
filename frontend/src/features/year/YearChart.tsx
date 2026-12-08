"use client";

// «Pengene dine i år» on Året (surface 19, UX-DR30; DESIGN «Year chart»; EXPERIENCE «Year
// chart»; mockup V.aar; Story 4.2). A CSS row of twelve columns, no chart library: each
// month's income goes up and its spending down from an ink baseline, and the interest
// earned is its own small strip under the chart on its own scale (never a second axis).
// Up bars scale to the year's largest income, down bars to the largest spending, the strip
// to the largest interest: the raw ints are used for these lengths only, every amount shown
// is the engine's text (AD-13). A month with figures is a toggle button named «<Month>: inn
// …, ut …, rente …» by visually hidden text, not `aria-label`: its visible «jan» (or «j» on
// a narrow phone) is no word of that name, which axe flags (label-content-name-mismatch);
// a later month is inert and hidden; a month closed before the totals were kept reads
// «Ingen tall» and is inert. Under the chart the month name sits between
// two 44px arrows that step through the months with figures; they take the locked look at
// the first such month and at the open month and keep focus. The page opens on the open
// month (or the last month once the life is completed). Picking a month shows its three
// figures and reads them once through `announce()`; the detail has no `role="status"`
// (AD-19). Then the year so far (summed by the engine) and the same figures as a table.
// Money colours are marks only; the words beside them are ink (DESIGN «Money colours»).
import { useState } from "react";
import type { components } from "@/shared/api/schema";
import { Icon } from "@/shared/ui/Icon/Icon";
import { announce } from "@/shared/ui/LiveRegion/announce";
import styles from "./YearChart.module.css";

export type YearMonth = components["schemas"]["YearMonth"];
export type YearSoFar = components["schemas"]["YearSoFar"];
type Figures = components["schemas"]["YearFigures"];
type Figured = YearMonth & { figures: Figures };

export const MONEY_HEADING = "Pengene dine i år";
export const CHART_HINT = "Trykk på en måned, eller bla med pilene under";
export const CHART_LABEL = "Inn og ut per måned";
export const IN_LABEL = "Inn";
export const OUT_LABEL = "Ut";
export const RATE_LABEL = "Rente";
export const NO_FIGURES = "Ingen tall";
export const OPEN_NOW = "Åpent nå";
export const PREVIOUS_LABEL = "Forrige måned";
export const NEXT_LABEL = "Neste måned";
export const SO_FAR_LABEL = "Året så langt";
export const TABLE_LABEL = "Vis som tabell";
export const MONTH_LABEL = "Måned";

/** The heights of the chart's parts in px (mockup `.col` and `.rate-strip`). */
const UP_PX = 96;
const DOWN_PX = 72;
const RATE_PX = 40;
/** A bar above 0 stays visible however small it is. */
const MIN_PX = 3;

function barHeight(amount: number, max: number, px: number): number {
  if (amount <= 0 || max <= 0) return 0;
  return Math.max(MIN_PX, Math.round((amount / max) * px));
}

/** A money colour key, a mark beside the word it keys (DESIGN «Money colours»). */
function Key({ kind }: { kind: "in" | "out" | "rate" }) {
  return <i className={styles.key} data-kind={kind} aria-hidden="true" />;
}

function hasFigures(month: YearMonth | null): month is Figured {
  return month !== null && !month.unknown && month.figures !== null;
}

/** What a month's button is named and what picking it reads: «Mars: inn …, ut …, rente …». */
export function monthSummary(month: Figured): string {
  const { money_in, money_out, interest_earned } = month.figures;
  return `${month.name}: inn ${money_in.text}, ut ${money_out.text}, rente ${interest_earned.text}`;
}

/** The month the page opens on: the open month, else the last month with figures. */
function startIndex(months: (YearMonth | null)[], steps: number[]): number | null {
  const open = months.findIndex((month) => month?.open);
  if (open >= 0 && steps.includes(open)) return open;
  return steps.length > 0 ? steps[steps.length - 1] : null;
}

type YearChartProps = {
  months: (YearMonth | null)[];
  soFar: YearSoFar;
  /** The timeline's twelve labels, for the later months that have no entry. */
  labels: string[];
};

export function YearChart({ months, soFar, labels }: YearChartProps) {
  const steps = months.flatMap((month, index) => (hasFigures(month) ? [index] : []));
  const [picked, setPicked] = useState<number | null>(null);
  const selected = picked !== null && steps.includes(picked) ? picked : startIndex(months, steps);
  const figured = months.filter(hasFigures);
  const maxUp = Math.max(0, ...figured.map((m) => m.figures.money_in.amount));
  const maxDown = Math.max(0, ...figured.map((m) => -m.figures.money_out.amount));
  const maxRate = Math.max(0, ...figured.map((m) => m.figures.interest_earned.amount));
  const at = selected === null ? -1 : steps.indexOf(selected);
  const shown = selected === null ? null : months[selected];

  function pick(index: number) {
    const month = months[index];
    if (!hasFigures(month)) return;
    setPicked(index);
    announce(monthSummary(month));
  }

  function step(by: -1 | 1) {
    const next = steps[at + by];
    if (at < 0 || next === undefined) return;
    pick(next);
  }

  const from = soFar.from_month_name;
  const total = soFar.figures;

  return (
    <section className={styles.card} aria-labelledby="year-money">
      <h2 id="year-money" className={styles.heading}>
        {MONEY_HEADING}
      </h2>
      <p className={styles.meta}>{CHART_HINT}</p>
      <div className={styles.legend} aria-hidden="true">
        <span>
          <i className={styles.key} data-kind="in" />
          {IN_LABEL}
        </span>
        <span>
          <i className={styles.key} data-kind="out" />
          {OUT_LABEL}
        </span>
        <span>
          <i className={styles.key} data-kind="rate" />
          {RATE_LABEL}
        </span>
      </div>
      <div className={styles.chart} role="group" aria-label={CHART_LABEL}>
        {months.map((month, index) => {
          const label = month?.label ?? labels[index] ?? "";
          const name = (
            <span className={styles.month} aria-hidden="true">
              {label.slice(0, 1)}
              <i>{label.slice(1)}</i>
            </span>
          );
          if (month === null) {
            return (
              <div key={index} className={styles.col} data-state="later" aria-hidden="true">
                <span />
                <span className={styles.base} />
                <span />
                {name}
              </div>
            );
          }
          if (!hasFigures(month)) {
            return (
              <div
                key={index}
                className={styles.col}
                data-state="unknown"
                role="img"
                aria-label={`${month.name}: ${NO_FIGURES}`}
              >
                <span className={styles.none}>{NO_FIGURES}</span>
                <span className={styles.base} />
                <span />
                {name}
              </div>
            );
          }
          const { money_in, money_out } = month.figures;
          return (
            <button
              key={index}
              type="button"
              className={styles.col}
              data-state={month.open ? "open" : "closed"}
              aria-pressed={index === selected}
              onClick={() => pick(index)}
            >
              <span className={styles.hidden}>{monthSummary(month)}</span>
              <span
                className={styles.up}
                style={{ height: `${barHeight(money_in.amount, maxUp, UP_PX)}px` }}
              />
              <span className={styles.base} />
              <span
                className={styles.down}
                style={{ height: `${barHeight(-money_out.amount, maxDown, DOWN_PX)}px` }}
              />
              {name}
            </button>
          );
        })}
      </div>
      <p className={styles.rateLabel} aria-hidden="true">
        {RATE_LABEL}
      </p>
      <div className={styles.rateStrip} aria-hidden="true">
        {months.map((month, index) => (
          <i
            key={index}
            style={{
              height: `${hasFigures(month) ? barHeight(month.figures.interest_earned.amount, maxRate, RATE_PX) : 0}px`,
            }}
          />
        ))}
      </div>
      {hasFigures(shown) && (
        <>
          <div className={styles.step}>
            <button
              type="button"
              className={styles.round}
              aria-label={PREVIOUS_LABEL}
              aria-disabled={at <= 0 ? "true" : undefined}
              onClick={() => step(-1)}
            >
              <Icon name="back" />
            </button>
            <h3 className={styles.stepName}>
              {shown.name}
              {shown.open && (
                <>
                  {" · "}
                  <span className={styles.note}>{OPEN_NOW}</span>
                </>
              )}
            </h3>
            <button
              type="button"
              className={styles.round}
              aria-label={NEXT_LABEL}
              aria-disabled={at >= steps.length - 1 ? "true" : undefined}
              onClick={() => step(1)}
            >
              <Icon name="chev" />
            </button>
          </div>
          <div className={styles.detail} data-testid="year-detail">
            <div>
              <span>
                <Key kind="in" />
                {IN_LABEL}
              </span>
              <b>{shown.figures.money_in.text}</b>
            </div>
            <div>
              <span>
                <Key kind="out" />
                {OUT_LABEL}
              </span>
              <b>{shown.figures.money_out.text}</b>
            </div>
            <div>
              <span>
                <Key kind="rate" />
                {RATE_LABEL}
              </span>
              <b>{shown.figures.interest_earned.text}</b>
            </div>
          </div>
        </>
      )}
      <p className={styles.soFar} data-testid="year-so-far">
        {SO_FAR_LABEL}
        {from ? `, fra ${from}` : ""}: <Key kind="in" />
        inn <b>{total.money_in.text}</b>, <Key kind="out" />
        ut <b>{total.money_out.text}</b>, <Key kind="rate" />
        rente <b>{total.interest_earned.text}</b>
      </p>
      <details className={styles.table}>
        <summary>{TABLE_LABEL}</summary>
        {/* A wide table scrolls here on a narrow phone, never the page. */}
        <div className={styles.tableScroll}>
          <table>
            <thead>
              <tr>
                <th scope="col">{MONTH_LABEL}</th>
                <th scope="col">
                  <Key kind="in" />
                  {IN_LABEL}
                </th>
                <th scope="col">
                  <Key kind="out" />
                  {OUT_LABEL}
                </th>
                <th scope="col">
                  <Key kind="rate" />
                  {RATE_LABEL}
                </th>
              </tr>
            </thead>
            <tbody>
              {figured.map((month) => (
                <tr key={month.month}>
                  <th scope="row">
                    {month.name}
                    {month.open && <span className={styles.note}> · {OPEN_NOW}</span>}
                  </th>
                  <td>{month.figures.money_in.text}</td>
                  <td>{month.figures.money_out.text}</td>
                  <td>{month.figures.interest_earned.text}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </section>
  );
}
