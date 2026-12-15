// Surface 01, the first screen (UX-DR3; mockup V.landing). The hero's text and buttons on
// the left, and the mirror-selfie scene on the right (Story 2.6; UX-DR6, UX-DR7), with no
// marker and the mockup's three teaser stickers (UX-DR9). The teasers are plain text, not
// links: a logged-out player has no area to open (SE, 2026-12-06).
// It sits in the (start) route group because the root layout's title template applies only
// to child segments: a page beside layout.tsx would get the bare «Velkommen».
// The entry check sends a logged-in player on to /hjem (AD-18, Story 1.4).
import type { Metadata } from "next";
import { EntryCheck } from "@/features/account/EntryCheck";
import { AppShell } from "@/shared/ui/AppShell/AppShell";
import { Button } from "@/shared/ui/Button/Button";
import { Icon } from "@/shared/ui/Icon/Icon";
import { Scene, type SceneSticker } from "@/shared/ui/Scene/Scene";
import styles from "./page.module.css";

export const metadata: Metadata = { title: "Velkommen" };

const SCENE_ALT = "En ungdom tar speilselfie på rommet sitt.";

const TEASERS: readonly SceneSticker[] = [
  { text: "Første jobb", icon: { name: "job", tone: "money-in" } },
  { text: "Konsert lørdag?", icon: { name: "msg", tone: "cobalt" } },
  { text: "Kredittkort fra 18", icon: { name: "card", tone: "ink" } },
];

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
          <h1 className={styles.title}>Gjør de kostbare feilene her.</h1>
          <p className={styles.lead}>
            Lev livet fra du er 15 år til du fyller 20 år, én måned om gangen. Alt koster tid eller
            penger, og du ser alltid hvorfor.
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
        <Scene art="selfie" alt={SCENE_ALT} marker="" stickers={TEASERS} />
      </div>
    </AppShell>
  );
}
