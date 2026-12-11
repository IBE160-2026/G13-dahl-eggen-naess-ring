// «Forenklet»'s lookup (FR-40, AD-13, Story 9.3): the engine's `explain.disclosures` lists every
// disclosure whose mechanism is on screen now, each with its screen and the account's `seen`.
// This picks a screen's: the first one not seen (by the account, or in this page after
// «Skjønner», the page session's `seenDisclosures`) is the note, one at a time, in the
// engine's order; the next shows after «Skjønner». The seen ones stay behind the (i). A view
// with no part gives neither.
import type { PlayerView } from "@/shared/api/client";
import type { PageSession } from "@/shared/api/store";
import type {
  Disclosure,
  DisclosureScreen,
  ScreenDisclosures,
} from "@/shared/ui/Disclosure/Disclosure";

/** The note and the seen disclosures of `screen`. */
export function disclosuresFor(
  view: PlayerView,
  session: PageSession | null | undefined,
  screen: DisclosureScreen,
): ScreenDisclosures {
  const marked = session?.seenDisclosures ?? [];
  const items = (view.explain?.disclosures ?? []).filter((item) => item.screen === screen);
  const isSeen = (item: Disclosure) => item.seen || marked.includes(item.id);
  return {
    screen,
    note: items.find((item) => !isSeen(item)) ?? null,
    seen: items.filter(isSeen),
  };
}
