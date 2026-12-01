"use client";

// A render error inside the root layout (AD-17). Nothing is sent to a third party.
import { AppShell } from "@/shared/ui/AppShell/AppShell";
import { Button } from "@/shared/ui/Button/Button";
import { ErrorView } from "./ErrorView";

export default function ErrorPage({
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <AppShell>
      {/* React 19 hoists this into <head>, so the tab doesn't keep the last page's title. */}
      <title>Noe gikk galt · LifeMode</title>
      <ErrorView title="Noe gikk galt.">
        <Button variant="primary" onClick={() => reset()}>
          Prøv igjen
        </Button>
        <Button href="/" variant="secondary">
          Til forsiden
        </Button>
      </ErrorView>
    </AppShell>
  );
}
