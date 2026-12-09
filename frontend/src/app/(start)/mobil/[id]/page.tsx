// /mobil/[id]: one message (surface 11, Story 5.1). The id is the row's key in the view
// (`m4-0`, `e4-E-002`); PhoneStatus finds it in the loaded view, and an unknown key shows
// the not-found text without another request.
import type { Metadata } from "next";
import { MESSAGES_TITLE } from "@/shared/api/messages";
import { PhoneStatus } from "../PhoneStatus";

export const metadata: Metadata = { title: MESSAGES_TITLE };

export default async function Melding({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <PhoneStatus messageKey={decodeURIComponent(id)} />;
}
