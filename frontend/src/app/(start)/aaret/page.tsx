// /aaret: Året (surface 19, Story 4.2). YearStatus loads the game with GET /api/game,
// sends the player to /hjem under a full-screen gate, and renders the shell with the tabs.
import type { Metadata } from "next";
import { YearStatus } from "./YearStatus";

export const metadata: Metadata = { title: "Året" };

export default function Aaret() {
  return <YearStatus />;
}
