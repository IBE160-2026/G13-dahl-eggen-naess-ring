// The entry check on /, /logg-inn and /ny-bruker (AD-18): one GET /api/game when the page is
// entered, with its own AbortController. Submitting an account form cancels it, so a check
// that answers after the submit does nothing. reset() can't be used for that: it would also
// abort the form's own request.
import { getGame, type ApiResult, type GameView } from "@/shared/api/client";

let current: AbortController | null = null;

/** Starts the check, cancelling any earlier one. */
export function startEntryCheck(): Promise<ApiResult<GameView>> {
  current?.abort();
  const controller = new AbortController();
  current = controller;
  return getGame(controller.signal).finally(() => {
    if (current === controller) current = null;
  });
}

/** Cancels the check in flight, if any. Called when an account form is submitted. */
export function cancelEntryCheck(): void {
  current?.abort();
  current = null;
}
