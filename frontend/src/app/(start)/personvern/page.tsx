// /personvern: the full player information (NFR-3, #125). Static, reachable before any account
// exists, and fetches nothing (AD-18). Same source as the short version on /ny-bruker.
import type { Metadata } from "next";
import { PRIVACY_ITEMS } from "@/features/account/privacy";
import { AppShell } from "@/shared/ui/AppShell/AppShell";
import { Button } from "@/shared/ui/Button/Button";
import styles from "./page.module.css";

export const metadata: Metadata = { title: "Personvern" };

export default function Personvern() {
  return (
    <AppShell>
      <article className={styles.page}>
        <h1>Personvern</h1>
        <p className={styles.lead}>Slik bruker LifeMode dataene dine.</p>
        {PRIVACY_ITEMS.map((item) => (
          <section key={item.title} className={styles.item}>
            <h2>{item.title}</h2>
            <p>{item.short}</p>
            {item.more && <p>{item.more}</p>}
          </section>
        ))}
        <div className={styles.actions}>
          <Button href="/" variant="secondary">
            Til forsiden
          </Button>
        </div>
      </article>
    </AppShell>
  );
}
