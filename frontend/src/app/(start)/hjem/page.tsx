// /hjem: a placeholder in Epic 1 (spec 1.3). It checks the session once with GET /api/game;
// Story 2.2 builds the real month hub here.
import type { Metadata } from "next";
import { AppShell } from "@/shared/ui/AppShell/AppShell";
import { HjemStatus } from "./HjemStatus";

export const metadata: Metadata = { title: "Hjem" };

export default function Hjem() {
  return (
    <AppShell>
      <HjemStatus />
    </AppShell>
  );
}
