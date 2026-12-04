// The top bar of the full-screen gates (surfaces 05, 06, 07 and 13; mockup V.start): the
// wordmark, and «Meny» as a live link over the gate, also while a choice saves (AD-17,
// UX-DR21). The gates have no tab bar, so this is their way to the menu.
import Link from "next/link";
import { Icon } from "../Icon/Icon";
import styles from "./GateTop.module.css";

export const MENU_HREF = "/meny";

export function GateTop() {
  return (
    <header className={styles.top}>
      <span className={styles.wordmark}>
        <Icon name="logo" size="lg" />
        LifeMode
      </span>
      <Link href={MENU_HREF} className={styles.menu}>
        Meny
      </Link>
    </header>
  );
}
