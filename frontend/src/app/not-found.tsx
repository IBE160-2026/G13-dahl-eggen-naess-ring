import type { Metadata } from "next";
import { AppShell } from "@/shared/ui/AppShell/AppShell";
import { Button } from "@/shared/ui/Button/Button";
import { ErrorView } from "./ErrorView";

export const metadata: Metadata = { title: "Fant ikke siden" };

// «Til forsiden» goes to `/`: `/hjem` comes with Story 1.4, and `/` will forward a logged-in
// player there once the entry check lands (spec 1.2, Decisions).
export default function NotFound() {
  return (
    <AppShell>
      <ErrorView title="Denne siden finnes ikke.">
        <Button href="/" variant="primary">
          Til forsiden
        </Button>
      </ErrorView>
    </AppShell>
  );
}
