"use client";

// The running everyday costs event options started (FR-23, rule 14; EXPERIENCE «Bank»;
// Story 3.3): each named by the event that started it, with the engine's kroner a month
// and «Stopp». A cost with binding left has its «Stopp» locked with the engine's reason
// («Bindingstiden varer ut mars.»), and so does every cost on a finished life or during
// the setup. A tap sends `stop_cost`; on success the cost leaves the list, focus goes to
// the section's heading (or the transactions' when the list is gone) and «<title> er
// stoppet.» is announced. A refusal is the chrome line. Hidden with no running cost.
import { useRouter } from "next/navigation";
import { useRef } from "react";
import type { PlayerView } from "@/shared/api/client";
import { sendAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF, costStoppedMessage } from "@/shared/api/messages";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { Button } from "@/shared/ui/Button/Button";
import { LockedButton } from "@/shared/ui/LockedButton/LockedButton";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import styles from "./Bank.module.css";

export const COSTS_HEADING = "Utgifter hver måned";
export const STOP_LABEL = "Stopp";
/** After the amount: the cost is per month. */
export const PER_MONTH = "i måneden";

type Cost = NonNullable<PlayerView["bank"]>["everyday_costs"][number];

type EverydayCostsProps = {
  view: PlayerView;
  costs: Cost[];
  saving: boolean;
  offline: boolean;
  savingId?: string;
  /** Where focus goes when the last cost leaves the list. */
  onEmptied?: () => void;
};

export function EverydayCosts({
  view,
  costs,
  saving,
  offline,
  savingId,
  onEmptied,
}: EverydayCostsProps) {
  const router = useRouter();
  const heading = useRef<HTMLHeadingElement>(null);

  async function stop(cost: Cost) {
    if (saving || offline || cost.stop_locked_reason) return;
    const outcome = await sendAction({ type: "stop_cost", cost: cost.id }, view);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome !== "sent") return;
    announce(costStoppedMessage(cost.title));
    // The row and its button are gone after the render: focus the heading, or, with no
    // cost left, the place the caller names.
    requestAnimationFrame(() => {
      if (heading.current?.isConnected) heading.current.focus();
      else onEmptied?.();
    });
  }

  if (costs.length === 0) return null;
  return (
    <section className={styles.card} aria-labelledby="bank-costs">
      <h2 id="bank-costs" ref={heading} tabIndex={-1} className={styles.heading}>
        {COSTS_HEADING}
      </h2>
      <ul className={styles.costs}>
        {costs.map((cost) => (
          <li key={cost.id} className={styles.cost}>
            <div className={styles.costLine}>
              <span className={styles.costTitle}>{cost.title}</span>
              <span className={styles.costAmount}>
                {cost.amount_text} {PER_MONTH}
              </span>
            </div>
            <div className={styles.costStop}>
              {cost.stop_locked_reason ? (
                <LockedButton variant="secondary" reason={cost.stop_locked_reason}>
                  {STOP_LABEL} <span className={styles.hidden}>{cost.title}</span>
                </LockedButton>
              ) : (
                <Button
                  variant="secondary"
                  locked={offline || saving}
                  aria-describedby={offline ? OFFLINE_BAR_ID : saving ? savingId : undefined}
                  onClick={() => void stop(cost)}
                >
                  {STOP_LABEL} <span className={styles.hidden}>{cost.title}</span>
                </Button>
              )}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
