// Surface 04, /glemt-passord (FR-3, NFR-11; mockup V.glemt). No entry check: the answer is the
// same for every address, and asking for a link changes nothing until the link is used.
import type { Metadata } from "next";
import { ForgotPasswordForm } from "@/features/account/ForgotPasswordForm";
import { AppShell } from "@/shared/ui/AppShell/AppShell";
import { Icon } from "@/shared/ui/Icon/Icon";
import styles from "../page.module.css";

export const metadata: Metadata = { title: "Glemt passordet?" };

export default function GlemtPassord() {
  return (
    <AppShell>
      <div className={styles.wordmark}>
        <Icon name="logo" size="lg" />
        LifeMode
      </div>
      <ForgotPasswordForm />
    </AppShell>
  );
}
