// «Hvorfor?»'s lookups (FR-38, AD-13, Story 9.1): the engine's `explain` part holds one
// explanation per result and per bank row of the open month, keyed by the result's id and
// the row's `id`. These find it, and nothing else: no figure is computed here (NFR-4). A
// view with no part, or an id it lacks, gives no lines, so «Hvorfor?» doesn't show.
// «Tidligere valg» (FR-37, Story 9.2) is in the same part: a note on a result, a bank row
// or the event gate, or null; the `earlierFor…` lookups find it, and an id the part lacks
// gives none, so no note shows.
import type { PlayerView } from "@/shared/api/client";
import type { PastChoice } from "@/shared/ui/PastChoiceNote/PastChoiceNote";
import type { WhyLine } from "@/shared/ui/Why/Why";

const NONE: readonly WhyLine[] = [];

/** The explanation of result `resultId` (surface 13). */
export function whyForResult(view: PlayerView, resultId: string): readonly WhyLine[] {
  return view.explain?.results.find((entry) => entry.result_id === resultId)?.lines ?? NONE;
}

/** The explanation of bank row `entryId` (surface 17). */
export function whyForEntry(view: PlayerView, entryId: string): readonly WhyLine[] {
  return view.explain?.entries.find((entry) => entry.entry_id === entryId)?.lines ?? NONE;
}

/** The «Tidligere valg» note of result `resultId` (surface 13), or null. */
export function earlierForResult(view: PlayerView, resultId: string): PastChoice | null {
  return view.explain?.results.find((entry) => entry.result_id === resultId)?.earlier ?? null;
}

/** The «Tidligere valg» note of bank row `entryId` (surface 17), or null. */
export function earlierForEntry(view: PlayerView, entryId: string): PastChoice | null {
  return view.explain?.entries.find((entry) => entry.entry_id === entryId)?.earlier ?? null;
}

/** The «Tidligere valg» note of the month's event `eventId` on its gate (surface 12), or null. */
export function earlierForEvent(view: PlayerView, eventId: string): PastChoice | null {
  const event = view.explain?.event;
  return event && event.event_id === eventId ? event.earlier : null;
}
