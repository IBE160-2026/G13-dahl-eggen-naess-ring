// The page session's epoch (AD-18). reset() aborts every request in flight and starts a new
// epoch, so no response to a request sent before it is used after it. Logout, deletion and a
// completed sign-up or reset call it, and so does a 401 on a game route. It clears the game
// store and the live region too, so nothing from an earlier player shows or is read out
// (Story 2.10). A caller announces its own message after reset(), never before.
import { clearAnnouncements } from "@/shared/ui/LiveRegion/announce";
import { clearStore } from "./store";

let epoch = 0;
const inFlight = new Set<AbortController>();

export type TrackedRequest = {
  signal: AbortSignal;
  /** True once reset() has run since the request started. */
  stale: () => boolean;
  /** Stops tracking the request; call it when the request settles. */
  done: () => void;
};

/** Registers a request with the current epoch. Only shared/api/ calls this. */
export function beginRequest(): TrackedRequest {
  const controller = new AbortController();
  const startedIn = epoch;
  inFlight.add(controller);
  return {
    signal: controller.signal,
    stale: () => startedIn !== epoch,
    done: () => {
      inFlight.delete(controller);
    },
  };
}

export function reset(): void {
  for (const controller of inFlight) controller.abort();
  inFlight.clear();
  epoch += 1;
  clearStore();
  clearAnnouncements();
}
