"use client";

// An event option (DESIGN: Event option; mockup `.ev-opt`): a button that shows the action
// and the engine-formatted kroner. While its choice is saving it reads «Lagrer …» in
// place of the amount and keeps focus; while any choice is saving, every option is
// aria-disabled (never `disabled`, so focus stays). The space between the two spans
// keeps them apart in the button's name; the flex layout doesn't render it.
//
// An option the engine says can't be chosen now (Story 2.5: the current account can't
// cover it) is `unavailable`: aria-disabled with a lock icon by the amount, and the
// engine's `reason` («Mangler 2 500 kr») as a meta line under it that the button's
// `aria-describedby` reads, as on a LockedButton. A tap on it does nothing.
//
// A save still out after `saving_notice_s` reads «Prøver fortsatt …» in the same place
// (Story 2.8). While offline every option is locked and `describedBy` names the offline
// bar, read together with the option's own reason.
import { useId, type ReactNode } from "react";
import { SAVING_MESSAGE, STILL_TRYING_MESSAGE } from "@/shared/api/messages";
import { Icon } from "@/shared/ui/Icon/Icon";
import styles from "./EventOption.module.css";

type EventOptionProps = {
  text: string;
  amountText: string;
  /** This option's choice is being saved. */
  saving: boolean;
  /** The save is still out after `saving_notice_s`: «Prøver fortsatt …». */
  stillTrying?: boolean;
  /** Some choice is being saved, or this option is unavailable: it can't be chosen. */
  locked: boolean;
  /** The engine says this option can't be chosen now: the lock icon shows. */
  unavailable?: boolean;
  /** Why it can't be chosen, from the engine; read through `aria-describedby`. */
  reason?: string | null;
  /** Another element that says why the option is locked, such as the offline bar. */
  describedBy?: string | null;
  onChoose: () => void;
};

export function EventOption({
  text,
  amountText,
  saving,
  stillTrying = false,
  locked,
  unavailable = false,
  reason = null,
  describedBy = null,
  onChoose,
}: EventOptionProps) {
  const reasonId = useId();
  const described = [reason ? reasonId : null, describedBy].filter(Boolean).join(" ");
  const button = (
    <button
      type="button"
      className={[styles.option, saving ? styles.saving : undefined].filter(Boolean).join(" ")}
      aria-disabled={locked || unavailable ? "true" : undefined}
      aria-describedby={described || undefined}
      onClick={() => {
        if (!locked && !unavailable) onChoose();
      }}
    >
      <span>{text}</span>{" "}
      <span className={styles.amount}>
        {unavailable && !saving && (
          <span className={styles.lock}>
            <Icon name="lock" size="sm" />
          </span>
        )}
        {saving ? (stillTrying ? STILL_TRYING_MESSAGE : SAVING_MESSAGE) : amountText}
      </span>
    </button>
  );
  if (!reason) return button;
  return (
    <div className={styles.item}>
      {button}
      <p id={reasonId} className={styles.reason}>
        {reason}
      </p>
    </div>
  );
}

/** The option list. */
export function EventOptions({ children }: { children: ReactNode }) {
  return <div className={styles.options}>{children}</div>;
}
