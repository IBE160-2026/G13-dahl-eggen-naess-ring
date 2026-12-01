// Surface 02, /ny-bruker (FR-1, UX-DR36). The entry check sends a logged-in player on to /hjem
// (AD-18, Story 1.4).
import type { Metadata } from "next";
import { EntryCheck } from "@/features/account/EntryCheck";
import { SignUpForm } from "@/features/account/SignUpForm";
import { AppShell } from "@/shared/ui/AppShell/AppShell";
import { Icon } from "@/shared/ui/Icon/Icon";
import styles from "../page.module.css";

export const metadata: Metadata = { title: "Lag bruker" };

export default function NyBruker() {
  return (
    <AppShell>
      <EntryCheck />
      <div className={styles.wordmark}>
        <Icon name="logo" size="lg" />
        LifeMode
      </div>
      <SignUpForm />
    </AppShell>
  );
}
