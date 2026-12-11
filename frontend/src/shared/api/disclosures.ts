// «Skjønner» on a «Forenklet» disclosure (FR-40, AD-18, Story 9.3). The one way a disclosure is
// marked as seen: `POST /api/disclosures/seen`, single-flight per id and never retried
// automatically. On a 204 the id goes into the page-session record (`seeDisclosure`), with no
// refetch. Offline, nothing is sent. After a lost answer one `GET /api/game` runs: the
// account's record may hold the id already, and then the view says so. A disclosure is never
// marked as seen on the device alone.
import { getGame, markDisclosureSeen, type PlayerView } from "./client";
import { sessionEnded } from "./game";
import { getSnapshot, seeDisclosure } from "./store";

/**
 * - `ok`: the server stored it; the page session has it.
 * - `offline`: no network, so nothing was sent.
 * - `transport`: no answer, after one `GET /api/game` that didn't show it as seen.
 * - `refused`: the server answered with a refusal other than `401`, to the seen call or, after
 *   a lost answer, to the one `GET /api/game`.
 * - `logged-out`: the session is gone; the screen's onLoggedOut listener goes to login.
 * - `aborted`: reset() ran while it was out, or the same id is already out; ignore it.
 */
export type AcknowledgeOutcome =
  "ok" | "offline" | "transport" | "refused" | "logged-out" | "aborted";

const out = new Set<string>();

/** Whether `view`'s record has disclosure `id` as seen. */
function seenInView(view: PlayerView, id: string): boolean {
  const items = view.explain?.disclosures ?? [];
  return items.some((item) => item.id === id && item.seen);
}

/** Marks disclosure `id` (`D1`-`D26`) as seen for the account. */
export async function acknowledgeDisclosure(id: string): Promise<AcknowledgeOutcome> {
  if (getSnapshot().offline) return "offline";
  if (out.has(id)) return "aborted";
  out.add(id);
  try {
    const result = await markDisclosureSeen({ disclosure_id: id });
    if (result.kind === "ok") {
      seeDisclosure(id);
      return "ok";
    }
    if (result.kind === "aborted") return "aborted";
    if (result.kind === "refused") {
      if (result.status === 401) {
        sessionEnded();
        return "logged-out";
      }
      return "refused";
    }
    // Stored with the answer lost, or never stored: the account's record decides.
    const game = await getGame();
    if (game.kind === "aborted") return "aborted";
    if (game.kind === "refused" && game.status === 401) {
      sessionEnded();
      return "logged-out";
    }
    // The refetched view decides, accepted or not; the page session then holds the id too,
    // so the screen agrees with the outcome even if the store kept a newer envelope.
    if (game.kind === "ok" && seenInView(game.data.state, id)) {
      seeDisclosure(id);
      return "ok";
    }
    // The check itself was refused (not a 401): say so, as for the seen call's own refusal.
    if (game.kind === "refused") return "refused";
    return "transport";
  } finally {
    out.delete(id);
  }
}
