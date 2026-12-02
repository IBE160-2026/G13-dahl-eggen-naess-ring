"use client";

// A control the player can't use now (DESIGN: Buttons; UX-DR5). It stays focusable and is
// never `disabled`: `aria-disabled` says it is locked, and `aria-describedby` reads the reason,
// which also shows as a meta line. A click or Enter does nothing, not even in a parent.
import { useId, type MouseEvent, type ReactNode } from "react";
import { buttonClassName, type ButtonVariant } from "../Button/Button";
import styles from "./LockedButton.module.css";

type LockedButtonProps = {
  children: ReactNode;
  /** Why it is locked, e.g. «Svar på tilbudet først.» */
  reason: ReactNode;
  variant?: Exclude<ButtonVariant, "ghost">;
  block?: boolean;
};

function swallow(event: MouseEvent<HTMLButtonElement>) {
  event.preventDefault();
  event.stopPropagation();
}

export function LockedButton({ children, reason, variant, block }: LockedButtonProps) {
  const reasonId = useId();
  return (
    <span className={block ? styles.blockWrap : styles.wrap}>
      <button
        type="button"
        aria-disabled="true"
        aria-describedby={reasonId}
        onClick={swallow}
        className={buttonClassName(variant, block, styles.locked)}
      >
        {children}
      </button>
      <span id={reasonId} className={styles.reason}>
        {reason}
      </span>
    </span>
  );
}
