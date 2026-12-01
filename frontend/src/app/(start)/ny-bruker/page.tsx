// Surface 02, /ny-bruker (FR-1, UX-DR36). The entry check that sends a logged-in player on to
// /hjem comes with Story 1.4.
import type { Metadata } from "next";
import { SignUpForm } from "@/features/account/SignUpForm";
import { AppShell } from "@/shared/ui/AppShell/AppShell";
import { Icon } from "@/shared/ui/Icon/Icon";
import styles from "../page.module.css";

export const metadata: Metadata = { title: "Lag bruker" };

export default function NyBruker() {
  return (
    <AppShell>
      <div className={styles.wordmark}>
        <Icon name="logo" size="lg" />
        LifeMode
      </div>
      <SignUpForm />
    </AppShell>
  );
}
