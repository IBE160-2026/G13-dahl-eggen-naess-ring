// The responsive shell (UX-DR3; DESIGN: Layout & Spacing), by CSS only:
//   below 768px   a bottom tab bar
//   768–1099px    a 220px rail
//   from 1100px   the rail plus a 400px right pane
// With no tabs it renders only the main column (the start screens, the error pages, and
// the game's full-screen gates). The main element keeps its place in the tree either way,
// so a gate that brings the tabs in or out never remounts the screen inside it (Story 3.1).
// A tab may carry a count (Story 5.1, UX-DR40): the Mobil tab's new messages show as a
// coral badge with an ink ring, hidden from screen readers, and the tab is named
// «Mobil, 2 nye».
import Link from "next/link";
import type { ReactNode } from "react";
import { newCountText } from "@/shared/api/messages";
import { Icon, type IconName } from "../Icon/Icon";
import styles from "./AppShell.module.css";

/** Tab labels from EXPERIENCE's word table. */
export const TAB_LABELS = ["Hjem", "Plan", "Mobil", "Jobb", "Penger"] as const;
export type TabLabel = (typeof TAB_LABELS)[number];

export type ShellTab = { label: TabLabel; href: string; icon: IconName };

/** The built areas only (Story 3.1), in the tab bar's order: Plan joins with its epic,
 *  never as a link to a page that isn't there. Mobil came with Story 5.1, Jobb with 6.3. */
export const GAME_TABS: readonly ShellTab[] = [
  { label: "Hjem", href: "/hjem", icon: "home" },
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
  /** A count on a tab, such as the Mobil tab's new messages; 0 shows none. */
  badges?: Partial<Record<TabLabel, number>>;
};

/** The tab's accessible name with its count, «Mobil, 2 nye»; none without a count, so the
 *  text names it. A label rather than hidden text: browsers put a space before a hidden,
 *  absolutely placed span, which would read «Mobil , 2 nye». */
function tabName(label: TabLabel, count: number | undefined): string | undefined {
  return count ? `${label}, ${newCountText(count)}` : undefined;
}

/** The visible count, hidden from screen readers (the name says it). The number is drawn
 *  from `data-count` by CSS, so the link's text stays «Mobil» and matches the start of its
 *  name (WCAG 2.5.3, axe `label-content-name-mismatch`). */
function Badge({ count, className }: { count: number | undefined; className: string }) {
  if (!count) return null;
  return <span className={className} data-count={count} aria-hidden="true" />;
}

export function AppShell({ children, tabs, current, pane, badges = {} }: AppShellProps) {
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
              aria-label={tabName(tab.label, badges[tab.label])}
            >
              <Icon name={tab.icon} />
              {tab.label}
              <Badge count={badges[tab.label]} className={styles.railCount} />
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
              aria-label={tabName(tab.label, badges[tab.label])}
            >
              <span className={styles.tabIcon}>
                <Icon name={tab.icon} />
              </span>
              {tab.label}
              <Badge count={badges[tab.label]} className={styles.tabCount} />
            </Link>
          ))}
        </nav>
      )}
    </div>
  );
}
