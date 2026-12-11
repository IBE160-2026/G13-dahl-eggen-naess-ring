// The one gate function (AD-17): pure over the latest envelope and the page-session
// record. It reads `status` and `pending` from the view and never infers a step from the
// month. The result gate comes after setup, and only for a result the player hasn't closed
// that is still in the view's results. The event gate (Story 2.5) comes after the result:
// a result shown last is closed with «Fortsett» before the month's event. The year end
// (Story 4.1) comes after the event: the view's `year_end` is true in December once nothing
// is pending, and the gate shows until the page session closed it for that month. The hub
// is last. The recap (Story 4.3) comes right after setup: the page-session record's
// `recapDue` puts it up, and it fills the screen. The ending (Story 4.4) comes right after the
// start screens: a `completed` life shows it, full-screen, before anything else. The start
// screens show with no life, for an `ended` one, and for a `completed` one once the page
// session's `playAgain` is set («Spill på nytt», Story 4.6). The crisis step (Story 7.7) comes
// before the event: `pending` `crisis_step` (a crisis month has no event of its own). Its end
// screen comes after the event and before the year end: the view's `crisis.ended` shows until
// the page session closed it for that month. Neither fills the screen.
import type { GameEnvelope } from "@/shared/api/client";
import type { PageSession } from "@/shared/api/store";

export type Gate =
  | "start"
  | "ending"
  | "setup"
  | "recap"
  | "result"
  | "crisis"
  | "event"
  | "crisisEnd"
  | "yearEnd"
  | "hub";

/** The gates that fill the screen (Story 3.1): no tabs while one is up, and /penger and
 *  /aaret send the player to /hjem. Under the result and event gates the bank stays
 *  reachable. The recap fills the screen too (Story 4.3), and so does the ending (Story 4.4):
 *  only the menu stays reachable from it. */
export const FULL_SCREEN_GATES: ReadonlySet<Gate> = new Set<Gate>([
  "start",
  "ending",
  "setup",
  "recap",
]);

export function gateFor(envelope: GameEnvelope, session: PageSession | null = null): Gate {
  const { status, pending, results } = envelope.state;
  if (status === "none" || status === "ended") return "start";
  if (status === "completed" && session?.playAgain) return "start";
  if (status === "completed") return "ending";
  if (pending === "setup_avatar" || pending === "setup_gift") return "setup";
  if (session?.recapDue) return "recap";
  const shown = session?.shownResult;
  if (shown && results.some((result) => result.id === shown)) return "result";
  if (pending === "crisis_step") return "crisis";
  if (pending === "event") return "event";
  if (envelope.state.crisis?.ended && !crisisEndClosed(envelope, session)) return "crisisEnd";
  if (envelope.state.year_end && !yearEndClosed(envelope, session)) return "yearEnd";
  return "hub";
}

/** The result entry the result gate shows, if any. */
export function shownResultOf(envelope: GameEnvelope, session: PageSession | null) {
  const shown = session?.shownResult;
  return shown ? (envelope.state.results.find((result) => result.id === shown) ?? null) : null;
}

/** The open month's year end was closed in this page session (Story 4.1). */
export function yearEndClosed(envelope: GameEnvelope, session: PageSession | null): boolean {
  const month = envelope.state.calendar?.month;
  return month !== undefined && session?.closedYearEnd === month;
}

/** The open month's crisis end was closed in this page session (Story 7.7). */
export function crisisEndClosed(envelope: GameEnvelope, session: PageSession | null): boolean {
  const month = envelope.state.crisis?.ended?.month;
  return month !== undefined && session?.closedCrisisEnd === month;
}

/** The hub's saved line shows: «Ferdig for nå» closed the open month's year end, and the
 *  life can still continue (a completed month 60 never says so). */
export function savedLineShown(envelope: GameEnvelope, session: PageSession | null): boolean {
  const month = envelope.state.calendar?.month;
  return envelope.state.status === "active" && month !== undefined && session?.savedMonth === month;
}
