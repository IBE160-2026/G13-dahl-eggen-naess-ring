// The card's lines for a result (Story 7.2, FR-26): «Betalt med kortet.», or that the card
// declined a card-payable purchase and the accounts paid it. The route passes them to the
// result screen, which ends its outcome list with them; none without a card. Story 7.4 adds
// family's line for a choice that took family's money (FR-27), and family's answers under
// the open event's option it was asked about. Family's line comes first, since the card's
// can be «Resten ble betalt med kortet.» (#541).
import type { PlayerView } from "@/shared/api/client";

type CardResult = NonNullable<NonNullable<PlayerView["credit"]>["card"]>["results"][number];

export function cardOutcomesFor(view: PlayerView, resultId: string): CardResult["outcomes"] {
  const card = view.credit?.card?.results.find((entry) => entry.result_id === resultId);
  const family = view.credit?.family?.results.find((entry) => entry.result_id === resultId);
  return [...(family?.outcomes ?? []), ...(card?.outcomes ?? [])];
}

/** Family's answers for the open event `eventId`, by option index (Story 7.4). */
export function familyNotesFor(view: PlayerView, eventId: string): Record<number, string> {
  const notes: Record<number, string> = {};
  for (const answer of view.credit?.family?.answers ?? []) {
    if (answer.event_id === eventId) notes[answer.option] = answer.text;
  }
  return notes;
}
