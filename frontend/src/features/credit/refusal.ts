// The card's amount refusals (Story 7.1): an amount field on the card shows them itself.
// After a refused send, the store's refusal is read and dismissed, so the bank's transfer
// field never shows a card refusal; `amount_out_of_range` reads the refused view's range.
import { AMOUNT_REFUSALS, dismissRefusal } from "@/shared/api/game";
import { getSnapshot } from "@/shared/api/store";

/** The message for the card field after a refused send, or null when it isn't an amount
 *  refusal (then it is the chrome line). */
export function takeAmountRefusal(rangeError: () => string | null | undefined): string | null {
  const shown = getSnapshot().refusal;
  if (!shown || !AMOUNT_REFUSALS.has(shown.code)) return null;
  dismissRefusal();
  return shown.code === "amount_out_of_range" ? (rangeError() ?? shown.message) : shown.message;
}
