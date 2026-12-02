// Surface 29, /nytt-passord (FR-3, UX-DR45; not mocked, laid out as /logg-inn). The form is a
// client component: it reads the token from the link's fragment, which never reaches the
// server (AD-12). No entry check: the page fetches nothing before the button is pressed.
import type { Metadata } from "next";
import { NewPasswordForm } from "@/features/account/NewPasswordForm";
import { AppShell } from "@/shared/ui/AppShell/AppShell";
import { Icon } from "@/shared/ui/Icon/Icon";
import styles from "../page.module.css";

export const metadata: Metadata = { title: "Nytt passord" };

export default function NyttPassord() {
  return (
    <AppShell>
      <div className={styles.wordmark}>
        <Icon name="logo" size="lg" />
        LifeMode
      </div>
      <NewPasswordForm />
    </AppShell>
  );
}
