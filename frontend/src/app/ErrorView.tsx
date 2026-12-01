// The chrome shared by the Norwegian error pages (AD-17): a heading and the ways out.
import type { ReactNode } from "react";
import styles from "./ErrorView.module.css";

export function ErrorView({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className={styles.view}>
      <h1 className={styles.title}>{title}</h1>
      <div className={styles.actions}>{children}</div>
    </div>
  );
}
