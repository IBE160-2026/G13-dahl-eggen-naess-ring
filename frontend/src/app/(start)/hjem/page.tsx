// /hjem: the game root (spec 2.2, AD-17). HjemStatus loads the game with GET /api/game and
// shows the gate gateFor picks: the start, a setup step, or the hub (Story 2.6). It renders
// the shell itself, since the tabs show only when no full-screen gate is up (Story 3.1).
import type { Metadata } from "next";
import { HjemStatus } from "./HjemStatus";

export const metadata: Metadata = { title: "Hjem" };

export default function Hjem() {
  return <HjemStatus />;
}
