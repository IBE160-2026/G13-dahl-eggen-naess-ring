// The one gate function (AD-17): pure over the latest envelope and the page-session
// record. It reads `status` and `pending` from the view and never infers a step from the
// month. The result gate comes after setup, and only for a result the player hasn't closed
// that is still in the view's results. The event gate (Story 2.5) comes after the result:
// a result shown last is closed with «Fortsett» before the month's event. The hub is last.
// The ending, recap, crisis step and year end join the order with their stories.
import type { GameEnvelope } from "@/shared/api/client";
import type { PageSession } from "@/shared/api/store";

export type Gate = "start" | "setup" | "result" | "event" | "hub";

/** The gates that fill the screen (Story 3.1): no tabs while one is up, and /penger sends
 *  the player to /hjem. Under the result and event gates the bank stays reachable. */
export const FULL_SCREEN_GATES: ReadonlySet<Gate> = new Set<Gate>(["start", "setup"]);

export function gateFor(envelope: GameEnvelope, session: PageSession | null = null): Gate {
  const { status, pending, results } = envelope.state;
  if (status === "none" || status === "ended") return "start";
  if (pending === "setup_avatar" || pending === "setup_gift") return "setup";
  const shown = session?.shownResult;
  if (shown && results.some((result) => result.id === shown)) return "result";
  if (pending === "event") return "event";
  return "hub";
}

/** The result entry the result gate shows, if any. */
export function shownResultOf(envelope: GameEnvelope, session: PageSession | null) {
  const shown = session?.shownResult;
  return shown ? (envelope.state.results.find((result) => result.id === shown) ?? null) : null;
}
