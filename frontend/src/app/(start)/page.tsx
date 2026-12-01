// Surface 01, the first screen (UX-DR3; mockup V.landing). Text-only hero for now: the
// mirror scene and its stickers join with the shared scene primitive (Epic 8).
// It sits in the (start) route group because the root layout's title template applies only
// to child segments: a page beside layout.tsx would get the bare «Velkommen».
// The entry check sends a logged-in player on to /hjem (AD-18, Story 1.4).
import type { Metadata } from "next";
import { EntryCheck } from "@/features/account/EntryCheck";
import { AppShell } from "@/shared/ui/AppShell/AppShell";
import { Button } from "@/shared/ui/Button/Button";
import { Icon } from "@/shared/ui/Icon/Icon";
import styles from "./page.module.css";

export const metadata: Metadata = { title: "Velkommen" };

export default function Velkommen() {
  return (
    <AppShell>
      <EntryCheck />
      <div className={styles.hero}>
        <div>
          <div className={styles.wordmark}>
            <Icon name="logo" size="lg" />
            LifeMode
          </div>
          <h1 className={styles.title}>Gjør de dyre feilene her.</h1>
          <p className={styles.lead}>
            Lev fra 15 til 20, én måned om gangen. Alt koster tid eller penger, og du ser alltid
            hvorfor.
          </p>
          <div className={styles.buttons}>
            <Button href="/ny-bruker" variant="primary">
              Lag bruker
              <Icon name="arrow" />
            </Button>
            <Button href="/logg-inn" variant="secondary">
              Logg inn
            </Button>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
