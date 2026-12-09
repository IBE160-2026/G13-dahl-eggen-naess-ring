// «Hvorfor?»'s lookups (FR-38, AD-13, Story 9.1): the engine's `explain` part holds one
// explanation per result and per bank row of the open month, keyed by the result's id and
// the row's `id`. These find it, and nothing else: no figure is computed here (NFR-4). A
// view with no part, or an id it lacks, gives no lines, so «Hvorfor?» doesn't show.
import type { PlayerView } from "@/shared/api/client";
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
