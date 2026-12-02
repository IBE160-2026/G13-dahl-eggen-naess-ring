// Surface 03, /logg-inn (FR-2, FR-5; mockup V.logginn). The entry check sends a logged-in
// player on to /hjem (AD-18). `?utlogget=1` shows that the player was logged out: after a 401
// on a game route or a logout everywhere. It never redirects on a 401 itself, so no loop.
import type { Metadata } from "next";
import { EntryCheck } from "@/features/account/EntryCheck";
import { LogInForm } from "@/features/account/LogInForm";
import { AppShell } from "@/shared/ui/AppShell/AppShell";
import { Icon } from "@/shared/ui/Icon/Icon";
import styles from "../page.module.css";

export const metadata: Metadata = { title: "Logg inn" };

type SearchParams = Record<string, string | string[] | undefined>;

/** True for `?utlogget=1`, also when the parameter is repeated. */
function isLoggedOut(params: SearchParams): boolean {
  const value = params.utlogget;
  return Array.isArray(value) ? value.includes("1") : value === "1";
}

export default async function LoggInn({ searchParams }: { searchParams: Promise<SearchParams> }) {
  const loggedOut = isLoggedOut(await searchParams);
  return (
    <AppShell>
      <EntryCheck />
      <div className={styles.wordmark}>
        <Icon name="logo" size="lg" />
        LifeMode
      </div>
      <LogInForm loggedOut={loggedOut} />
    </AppShell>
  );
}
