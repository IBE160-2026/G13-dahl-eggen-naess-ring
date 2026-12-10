// /plan: the month plan (surface 15, Story 6.1). PlanStatus loads the game with GET /api/game,
// sends the player to /hjem under a full-screen gate, and renders the shell with the tabs.
import type { Metadata } from "next";
import { PlanStatus } from "./PlanStatus";

export const metadata: Metadata = { title: "Plan" };

export default function PlanPage() {
  return <PlanStatus />;
}
