// The card's lines for a result (Story 7.2, FR-26): «Betalt med kortet.», or that the card
// declined a card-payable purchase and the accounts paid it. The route passes them to the
// result screen, which ends its outcome list with them; none without a card.
import type { PlayerView } from "@/shared/api/client";

type CardResult = NonNullable<NonNullable<PlayerView["credit"]>["card"]>["results"][number];

export function cardOutcomesFor(view: PlayerView, resultId: string): CardResult["outcomes"] {
  return view.credit?.card?.results.find((entry) => entry.result_id === resultId)?.outcomes ?? [];
}
