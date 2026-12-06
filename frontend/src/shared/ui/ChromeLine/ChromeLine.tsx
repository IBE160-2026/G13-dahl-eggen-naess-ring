// The chrome line under a gate's controls (AD-17): a refusal or a network failure, in the
// meta style. While a save is still trying (Story 2.8) it carries «Prøv igjen», which sends
// the pending retry at once. Its placement belongs to the screen, so `className` carries
// only spacing.
import type { ReactNode } from "react";
import { RETRY_LABEL } from "@/shared/api/messages";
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
        <button type="button" className={styles.retry} onClick={onRetry}>
          {RETRY_LABEL}
        </button>
      )}
    </p>
  );
}
