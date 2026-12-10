"use client";

// «Hvor mye bruker du i måneden?» (FR-23, rule 16, UX-DR23; DESIGN «Option radio card»;
// EXPERIENCE «Option radio card»; Story 3.3). Three radio cards, Lite / Vanlig / Mye, each
// with the engine's kroner for this month's wage and its example purchases. The level in
// use is marked «Dette bruker du nå»; a level picked for next month shows the engine's
// «Gjelder fra <måned>». A pick sends `set_spending_level`; the radio shows the pick while
// it saves, and the answer is announced. The group is never re-rendered by a change: the
// cards are keyed by level, so arrow keys keep working. Locked (radios `aria-disabled`)
// while saving, offline, or with the engine's reason (a finished life, the setup), which
// shows under the cards. With no wage the engine's note says nothing is spent.
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { PlayerView } from "@/shared/api/client";
import { sendAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF } from "@/shared/api/messages";
import { getSnapshot } from "@/shared/api/store";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { OptionRadio, OptionRadioGroup } from "@/shared/ui/OptionRadio/OptionRadio";
import styles from "./Bank.module.css";

export const SPENDING_HEADING = "Hvor mye bruker du i måneden?";
/** The mark on the level in use (EXPERIENCE «Option radio card»). */
export const CURRENT_LEVEL = "Dette bruker du nå";

type Spending = NonNullable<PlayerView["bank"]>["spending"];
type Level = Spending["levels"][number]["level"];

type SpendingProps = {
  view: PlayerView;
  spending: Spending;
  /** Another action is saving: the cards are locked. */
  saving: boolean;
  offline: boolean;
  /** The element that says why the bank is locked while it saves. */
  savingId?: string;
};

/** The level whose radio is checked: the one picked for next month, else the one in use. */
function checkedLevel(spending: Spending): Level {
  const levels = spending.levels;
  return (levels.find((l) => l.chosen) ?? levels.find((l) => l.current) ?? levels[1]).level;
}

export function SpendingLevels({ view, spending, saving, offline, savingId }: SpendingProps) {
  const router = useRouter();
  // The level being sent, shown checked until the answer comes.
  const [picking, setPicking] = useState<Level | null>(null);
  const reason = spending.locked_reason;
  const locked = saving || offline || reason !== null || picking !== null;
  const checked = picking ?? checkedLevel(spending);
  const reasonId = "bank-spending-reason";
  const describedBy = offline
    ? OFFLINE_BAR_ID
    : reason
      ? reasonId
      : saving && savingId
        ? savingId
        : undefined;

  async function pick(value: string) {
    const level = value as Level;
    if (locked || level === checked) return;
    setPicking(level);
    const outcome = await sendAction({ type: "set_spending_level", level }, view);
    setPicking(null);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome !== "sent") return;
    const shown = getSnapshot().envelope?.state.bank?.spending;
    const picked = shown?.levels.find((l) => l.level === level);
    if (!shown || !picked) return;
    announce(`${picked.name}. ${shown.applies_from ?? CURRENT_LEVEL}.`);
  }

  return (
    <section className={styles.card} aria-labelledby="bank-spending">
      <h2 id="bank-spending" className={styles.heading}>
        {SPENDING_HEADING}
      </h2>
      <div className={styles.spending}>
        <OptionRadioGroup legend={SPENDING_HEADING} hideLegend>
          {spending.levels.map((level) => (
            <OptionRadio
              key={level.level}
              name="spending-level"
              value={level.level}
              checked={checked === level.level}
              title={level.name}
              amount={level.amount_text}
              meaning={
                <>
                  {level.examples}
                  {level.current && <span className={styles.mark}>{CURRENT_LEVEL}</span>}
                  {level.chosen && spending.applies_from && (
                    <span className={styles.mark}>{spending.applies_from}</span>
                  )}
                </>
              }
              locked={locked}
              describedBy={describedBy}
              onSelect={(value) => void pick(value)}
            />
          ))}
        </OptionRadioGroup>
      </div>
      {spending.note && <p className={styles.note}>{spending.note}</p>}
      {reason && (
        <p id={reasonId} className={styles.note}>
          {reason}
        </p>
      )}
    </section>
  );
}
