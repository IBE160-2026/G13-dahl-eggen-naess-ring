// /hjem: the game root (spec 2.2, AD-17). HjemStatus loads the game with GET /api/game and
// shows the gate gateFor picks: the start, a setup step, or the hub (Story 2.6).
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
