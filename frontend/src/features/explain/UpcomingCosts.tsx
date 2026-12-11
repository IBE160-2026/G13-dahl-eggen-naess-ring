// «Hva kommer neste måned» (FR-57, FR-49, UX-DR23; DESIGN «Month summary»; EXPERIENCE «What
// comes next»; Story 9.4): the bank's closed row with next month's known costs, after the
// card panel. It opens in place (the shared `ClosedRow`: `aria-expanded`, focus stays on the
// button). Open, it lists the engine's rows from the view's `explain.upcoming`: each charge
// with its text and its signed amount at the right, the money-out key beside it, then the
// total («Sum neste måned») under a full-strength hairline with no visible key (it is no
// charge; the key's column stays for alignment), then any row the engine marks as a debt's
// current balance (the card, Epic 7) with the muted key and no sign, which the total leaves
// out, and, when next month pays a wage, the note that spending comes on top. With no row it
// holds the engine's one line: no known cost, nothing more in month 60 (FR-49), or a life
// ended early. Every text and amount is the
// engine's (AD-13); nothing here adds or formats a figure (NFR-4). Shown with a playthrough,
// i.e. whenever the view has an `explain` part.
import type { components } from "@/shared/api/schema";
import { ClosedRow, closedRowClasses as line } from "@/shared/ui/ClosedRow/ClosedRow";
import styles from "./UpcomingCosts.module.css";

export const UPCOMING_LABEL = "Hva kommer neste måned";

type Upcoming = components["schemas"]["ExplainUpcoming"];
type Row = components["schemas"]["UpcomingRow"];

/** A charge is money out; a debt's balance is no charge (muted); the total has no key. */
type LineKey = "out" | "move" | "none";

function Line({ title, amount, mark }: { title: string; amount: string; mark: LineKey }) {
  return (
    <li className={mark === "none" ? `${line.item} ${line.total}` : line.item}>
      <div className={line.line}>
        <span className={line.key} data-key={mark} aria-hidden="true" />
        <span className={line.title}>{title}</span>
        <span className={line.amount}>{amount}</span>
      </div>
    </li>
  );
}

function rowLine(row: Row) {
  return (
    <Line
      key={row.key}
      title={row.text}
      amount={row.amount_text}
      mark={row.balance ? "move" : "out"}
    />
  );
}

export function UpcomingCosts({ upcoming }: { upcoming: Upcoming }) {
  const charges = upcoming.rows.filter((row) => !row.balance);
  const balances = upcoming.rows.filter((row) => row.balance);
  return (
    <ClosedRow label={UPCOMING_LABEL}>
      {upcoming.empty !== null ? (
        <p className={line.text}>{upcoming.empty}</p>
      ) : (
        <ul className={line.list}>
          {charges.map(rowLine)}
          {upcoming.total_text !== null && (
            <Line title={upcoming.total_label} amount={upcoming.total_text} mark="none" />
          )}
          {balances.map(rowLine)}
        </ul>
      )}
      {upcoming.note && <p className={styles.note}>{upcoming.note}</p>}
    </ClosedRow>
  );
}
