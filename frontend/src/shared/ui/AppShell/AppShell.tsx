// The responsive shell (UX-DR3; DESIGN: Layout & Spacing), by CSS only:
//   below 768px   a bottom tab bar
//   768–1099px    a 220px rail
//   from 1100px   the rail plus a 400px right pane
// With no tabs it renders only the main column (the start screens, the error pages).
import Link from "next/link";
import type { ReactNode } from "react";
import { Icon, type IconName } from "../Icon/Icon";
import styles from "./AppShell.module.css";

/** Tab labels from EXPERIENCE's word table. */
export const TAB_LABELS = ["Hjem", "Plan", "Mobil", "Jobb", "Penger"] as const;
export type TabLabel = (typeof TAB_LABELS)[number];

export type ShellTab = { label: TabLabel; href: string; icon: IconName };

export const GAME_TABS: readonly ShellTab[] = [
  { label: "Hjem", href: "/hjem", icon: "home" },
  { label: "Plan", href: "/plan", icon: "cal" },
  { label: "Mobil", href: "/mobil", icon: "phone" },
  { label: "Jobb", href: "/jobb", icon: "job" },
  { label: "Penger", href: "/penger", icon: "wallet" },
];

type AppShellProps = {
  children: ReactNode;
  tabs?: readonly ShellTab[];
  /** The tab marked as the current page. */
  current?: TabLabel;
  /** Content of the right pane from 1100px (the phone). */
  pane?: ReactNode;
};

export function AppShell({ children, tabs, current, pane }: AppShellProps) {
  const hasTabs = tabs !== undefined && tabs.length > 0;
  if (!hasTabs) {
    return (
      <div className={styles.plain}>
        <main id="main" className={styles.plainMain} tabIndex={-1}>
          {children}
        </main>
      </div>
    );
  }

  const ariaCurrent = (label: TabLabel) => (label === current ? "page" : undefined);

  return (
    <div className={pane ? `${styles.app} ${styles.withPane}` : styles.app}>
      <nav className={styles.rail} aria-label="Hovedmeny">
        <span className={styles.brand}>
          <Icon name="logo" size="lg" />
          LifeMode
        </span>
        {tabs.map((tab) => (
          <Link
            key={tab.href}
            href={tab.href}
            className={styles.railLink}
            aria-current={ariaCurrent(tab.label)}
          >
            <Icon name={tab.icon} />
            {tab.label}
          </Link>
        ))}
      </nav>
      <main id="main" className={styles.main} tabIndex={-1}>
        {children}
      </main>
      {pane && (
        <aside className={styles.pane} aria-label="Mobilen">
          {pane}
        </aside>
      )}
      <nav className={styles.tabbar} aria-label="Hovedmeny">
        {tabs.map((tab) => (
          <Link
            key={tab.href}
            href={tab.href}
            className={styles.tab}
            aria-current={ariaCurrent(tab.label)}
          >
            <span className={styles.tabIcon}>
              <Icon name={tab.icon} />
            </span>
            {tab.label}
          </Link>
        ))}
      </nav>
    </div>
  );
}
