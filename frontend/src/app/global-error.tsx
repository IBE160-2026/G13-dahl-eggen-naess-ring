"use client";

// A render error in the root layout itself: replaces it, so it brings its own <html>, fonts
// and styles (AD-17). Nothing is sent to a third party.
import { bricolage, kalam } from "@/shared/fonts/fonts";
import "@/shared/styles/tokens.css";
import "@/shared/styles/global.css";
import { AppShell } from "@/shared/ui/AppShell/AppShell";
import { Button } from "@/shared/ui/Button/Button";
import { LiveRegion } from "@/shared/ui/LiveRegion/LiveRegion";
import { ErrorView } from "./ErrorView";

export default function GlobalError({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <html lang="nb" className={`${bricolage.variable} ${kalam.variable}`}>
      <head>
        <title>Noe gikk galt · LifeMode</title>
      </head>
      <body>
        <AppShell>
          <ErrorView title="Noe gikk galt.">
            <Button variant="primary" onClick={() => reset()}>
              Prøv igjen
            </Button>
            <Button href="/" variant="secondary">
              Til forsiden
            </Button>
          </ErrorView>
        </AppShell>
        {/* It replaces the root layout, so it mounts the one live region itself. */}
        <LiveRegion />
      </body>
    </html>
  );
}
