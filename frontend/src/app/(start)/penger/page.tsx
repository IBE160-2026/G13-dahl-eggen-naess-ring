// /penger: the bank (surface 17, Story 3.1). BankStatus loads the game with GET /api/game,
// sends the player to /hjem under a full-screen gate, and renders the shell with the tabs.
import type { Metadata } from "next";
import { BankStatus } from "./BankStatus";

export const metadata: Metadata = { title: "Banken" };

export default function Penger() {
  return <BankStatus />;
}
