// The chrome line under a gate's controls (AD-17): a refusal or a network failure, in the
// meta style. Its placement belongs to the screen, so `className` carries only spacing.
import type { ReactNode } from "react";
import styles from "./ChromeLine.module.css";

type ChromeLineProps = {
  children: ReactNode;
  /** Spacing from the screen's layout, e.g. a top margin. */
  className?: string;
};

export function ChromeLine({ children, className }: ChromeLineProps) {
  return <p className={className ? `${styles.chrome} ${className}` : styles.chrome}>{children}</p>;
}
