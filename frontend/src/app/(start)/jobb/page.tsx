// /jobb: the job view (surface 16, Story 6.3). JobStatus loads the game with GET /api/game,
// sends the player to /hjem under a full-screen gate, and renders the shell with the tabs.
import type { Metadata } from "next";
import { JobStatus } from "./JobStatus";

export const metadata: Metadata = { title: "Jobb" };

export default function Jobb() {
  return <JobStatus />;
}
