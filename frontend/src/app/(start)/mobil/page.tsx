// /mobil: the inbox (surface 10, Story 5.1). PhoneStatus loads the game with GET /api/game,
// sends the player to /hjem under a full-screen gate, and renders the shell with the tabs.
import type { Metadata } from "next";
import { MESSAGES_TITLE } from "@/shared/api/messages";
import { PhoneStatus } from "./PhoneStatus";

export const metadata: Metadata = { title: MESSAGES_TITLE };

export default function Mobil() {
  return <PhoneStatus />;
}
