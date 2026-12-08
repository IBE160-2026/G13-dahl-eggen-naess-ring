// The responsive shell (UX-DR3; DESIGN: Layout & Spacing), by CSS only:
//   below 768px   a bottom tab bar
//   768–1099px    a 220px rail
//   from 1100px   the rail plus a 400px right pane
// With no tabs it renders only the main column (the start screens, the error pages, and
// the game's full-screen gates). The main element keeps its place in the tree either way,
// so a gate that brings the tabs in or out never remounts the screen inside it (Story 3.1).
import Link from "next/link";
import type { ReactNode } from "react";
import { Icon, type IconName } from "../Icon/Icon";
import styles from "./AppShell.module.css";

/** Tab labels from EXPERIENCE's word table. */
export const TAB_LABELS = ["Hjem", "Plan", "Mobil", "Jobb", "Penger"] as const;
export type TabLabel = (typeof TAB_LABELS)[number];

export type ShellTab = { label: TabLabel; href: string; icon: IconName };

/** The built areas only (Story 3.1): Plan, Mobil and Jobb join with their epics, never as
 *  links to a page that isn't there. */
export const GAME_TABS: readonly ShellTab[] = [
  { label: "Hjem", href: "/hjem", icon: "home" },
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
  const shown = hasTabs ? tabs : [];
  const ariaCurrent = (label: TabLabel) => (label === current ? "page" : undefined);
  const frame = !hasTabs ? styles.plain : pane ? `${styles.app} ${styles.withPane}` : styles.app;

  // The same children order with and without tabs: only the main element is always there.
  return (
    <div className={frame}>
      {hasTabs && (
        <nav className={styles.rail} aria-label="Hovedmeny">
          <span className={styles.brand}>
            <Icon name="logo" size="lg" />
            LifeMode
          </span>
          {shown.map((tab) => (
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
      )}
      <main id="main" className={hasTabs ? styles.main : styles.plainMain} tabIndex={-1}>
        {children}
      </main>
      {hasTabs && pane && (
        <aside className={styles.pane} aria-label="Mobilen">
          {pane}
        </aside>
      )}
      {hasTabs && (
        <nav className={styles.tabbar} aria-label="Hovedmeny">
          {shown.map((tab) => (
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
      )}
    </div>
  );
}
