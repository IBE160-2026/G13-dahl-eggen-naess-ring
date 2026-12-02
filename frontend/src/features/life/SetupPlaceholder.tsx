// The setup gate until Story 2.3 (decided 2026-12-02): a full-screen gate that confirms the
// life has started and names the goal from the view. Story 2.3 replaces only its body
// with the pengegave. A refusal that lands here (a start made on another device) shows
// its chrome line under the heading.
import Link from "next/link";
import type { PlayerView } from "@/shared/api/client";
import { Icon } from "@/shared/ui/Icon/Icon";
import styles from "./LifeGoalScreen.module.css";

export const SETUP_TITLE = "Livet ditt har startet";
export const GIFT_LATER = "Pengegaven kommer i neste versjon.";

type SetupPlaceholderProps = {
  view: PlayerView;
  /** The refusal or network line from the store, if any. */
  chrome: string | null;
};

export function SetupPlaceholder({ view, chrome }: SetupPlaceholderProps) {
  const goal = view.life?.goal;
  return (
    <div className={styles.screen}>
      <header className={styles.top}>
        <span className={styles.wordmark}>
          <Icon name="logo" size="lg" />
          LifeMode
        </span>
        <Link href="/meny" className={styles.menu}>
          Meny
        </Link>
      </header>
      <h1 tabIndex={-1}>{SETUP_TITLE}</h1>
      {chrome && <p className={styles.chrome}>{chrome}</p>}
      {goal && (
        <p className={styles.question}>
          Livsmålet ditt: <strong>{goal.name}</strong>
        </p>
      )}
      <p>{GIFT_LATER}</p>
    </div>
  );
}
