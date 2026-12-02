// The one gate function (AD-17): pure over the latest envelope. It reads `status` and
// `pending` from the view and never infers a step from the month. The ending, recap,
// result, event, crisis step and year end join the order with their stories.
import type { GameEnvelope } from "@/shared/api/client";

export type Gate = "start" | "setup" | "hub";

export function gateFor(envelope: GameEnvelope): Gate {
  const { status, pending } = envelope.state;
  if (status === "none" || status === "ended") return "start";
  if (pending === "setup_avatar" || pending === "setup_gift") return "setup";
  return "hub";
}
