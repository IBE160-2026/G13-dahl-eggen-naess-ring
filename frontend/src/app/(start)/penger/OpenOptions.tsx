"use client";

// «Kan kjøpes eller selges» (FR-48, FR-18; EXPERIENCE «Open options»; Story 5.4): the
// player's open options from the view's `phone.options`, each the same `OptionCard` its
// offer's thread shows, so the name, price, status and button agree. A locked one shows its
// age («fra 18 år»), one the player can't pay yet «Mangler … kr», a blocked one the
// engine's reason; taken and expired ones aren't listed. «Kjøp» sends `take_option`; on
// success the option leaves the list and focus goes to the section's heading (or, with no
// option left, the place the caller names). Hidden with no option. Selling (FR-29) comes
// with the moped's story.
import { useRef } from "react";
import type { OpenOption } from "@/features/phone/OptionCard";
import { OptionCard } from "@/features/phone/OptionCard";
import type { PlayerView } from "@/shared/api/client";
import { OPEN_OPTIONS_HEADING } from "@/shared/api/messages";
import styles from "./Bank.module.css";

type OpenOptionsProps = {
  view: PlayerView;
  options: OpenOption[];
  saving: boolean;
  offline: boolean;
  savingId?: string;
  /** Where focus goes when the last option leaves the list. */
  onEmptied?: () => void;
};

export function OpenOptions({
  view,
  options,
  saving,
  offline,
  savingId,
  onEmptied,
}: OpenOptionsProps) {
  const heading = useRef<HTMLHeadingElement>(null);

  if (options.length === 0) return null;
  return (
    <section className={styles.card} aria-labelledby="bank-options">
      <h2 id="bank-options" ref={heading} tabIndex={-1} className={styles.heading}>
        {OPEN_OPTIONS_HEADING}
      </h2>
      <ul className={styles.options}>
        {options.map((option) => (
          <OptionCard
            key={option.option}
            view={view}
            option={option}
            variant="row"
            saving={saving}
            offline={offline}
            savingId={savingId}
            onTaken={() => {
              if (heading.current?.isConnected) heading.current.focus();
              else onEmptied?.();
            }}
          />
        ))}
      </ul>
    </section>
  );
}
