// Surface 27, /om-tallene (FR-40, UX-DR39; Story 9.3): every simplification the game discloses,
// opened from the menu. No tabs, so it is reachable over a full-screen gate (the recap, the
// ending, the setup steps); the page itself reads `GET /api/disclosures` (AboutNumbers).
import type { Metadata } from "next";
import { AboutNumbers } from "@/features/explain/AboutNumbers";
import { ABOUT_NUMBERS_TITLE } from "@/shared/api/messages";
import { AppShell } from "@/shared/ui/AppShell/AppShell";

export const metadata: Metadata = { title: ABOUT_NUMBERS_TITLE };

export default function OmTallene() {
  return (
    <AppShell>
      <AboutNumbers />
    </AppShell>
  );
}
