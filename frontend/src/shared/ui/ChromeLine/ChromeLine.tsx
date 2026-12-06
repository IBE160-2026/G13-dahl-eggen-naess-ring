// The chrome line under a gate's controls (AD-17): a refusal or a network failure, in the
// meta style. While a save is still trying (Story 2.8) it carries «Prøv igjen», which sends
// the pending retry at once. If the button goes while it has focus and the gate stays, focus
// goes to the screen's h1 (`focusFallback`, #259). Its placement belongs to the screen, so
// `className` carries only spacing.
import type { ReactNode } from "react";
import { RETRY_LABEL } from "@/shared/api/messages";
import { focusFallback } from "@/shared/gates/focusFallback";
import styles from "./ChromeLine.module.css";

type ChromeLineProps = {
  children?: ReactNode;
  /** Spacing from the screen's layout, e.g. a top margin. */
  className?: string;
  /** Shows «Prøv igjen», which calls this. */
  onRetry?: () => void;
};

export function ChromeLine({ children, className, onRetry }: ChromeLineProps) {
  return (
    <p className={className ? `${styles.chrome} ${className}` : styles.chrome}>
      {children}
      {children && onRetry && " "}
      {onRetry && (
        <button type="button" className={styles.retry} onClick={onRetry} ref={focusFallback}>
          {RETRY_LABEL}
        </button>
      )}
    </p>
  );
}
