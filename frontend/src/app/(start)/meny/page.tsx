// Surface 26, /meny (FR-5, UX-DR33; mockup V.meny). A route, so its sheets stay one level deep
// (AD-17). In Epic 1 it holds the information row and the two logouts.
import type { Metadata } from "next";
import { MenuActions } from "@/features/account/MenuActions";
import { AppShell } from "@/shared/ui/AppShell/AppShell";

export const metadata: Metadata = { title: "Meny" };

export default function Meny() {
  return (
    <AppShell>
      <MenuActions />
    </AppShell>
  );
}
